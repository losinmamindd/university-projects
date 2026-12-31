"""İskelet dizilerini temizleme ve normalize etme.

Neden normalizasyon?
    Aynı hareketi uzun boylu biri kameraya yakın, kısa boylu biri uzakta
    yapabilir. Ham koordinatlarda bu iki hareket çok farklı görünür. Her kareyi
    kalça merkezine taşıyıp gövde boyuna bölerek model, kişinin boyundan ve
    kameraya uzaklığından bağımsız hale gelir.

Birim: normalize edilmiş koordinatlarda 1.0 = kişinin gövde boyu
(omuz ortası ile kalça ortası arası mesafe).
"""

from __future__ import annotations

import numpy as np

from .landmarks import L_HIP, L_SHOULDER, R_HIP, R_SHOULDER


def to_aspect(xy: np.ndarray, width: float, height: float) -> np.ndarray:
    """x'i en-boy oranıyla çarpar; böylece x ve y aynı birimde (görüntü yüksekliği) olur."""
    out = np.array(xy, dtype=np.float32, copy=True)
    out[..., 0] *= float(width) / float(height)
    return out


def mask_low_visibility(pose: np.ndarray, thr: float = 0.5) -> np.ndarray:
    """Görünürlüğü eşiğin altındaki noktaları NaN yapar (ör. masanın arkasında kalan bacak)."""
    out = np.array(pose, dtype=np.float32, copy=True)
    low = out[..., 3] < thr
    out[low, :3] = np.nan
    return out


def interpolate_gaps(arr: np.ndarray, max_gap: int = 5) -> np.ndarray:
    """Zaman ekseninde kısa boşlukları (<= max_gap kare) doğrusal olarak doldurur.

    Uzun boşluklar NaN kalır: uydurma veri üretmektense "bilinmiyor" demek daha dürüsttür.
    """
    a = np.array(arr, dtype=np.float32, copy=True)
    T = a.shape[0]
    flat = a.reshape(T, -1)
    idx = np.arange(T)
    for c in range(flat.shape[1]):
        col = flat[:, c]
        nan = np.isnan(col)
        if nan.all() or not nan.any():
            continue
        good = ~nan
        filled = np.interp(idx, idx[good], col[good])
        # boşluk uzunluklarını bul, sadece kısa olanları doldur
        start = None
        for i in range(T + 1):
            is_nan = i < T and nan[i]
            if is_nan and start is None:
                start = i
            elif not is_nan and start is not None:
                inside = start > 0 and i < T          # iki ucu da bilinen boşluk
                if inside and (i - start) <= max_gap:
                    col[start:i] = filled[start:i]
                start = None
        flat[:, c] = col
    return flat.reshape(a.shape)


def smooth(arr: np.ndarray, window: int = 3) -> np.ndarray:
    """Ortalanmış hareketli ortalama (NaN'ları yok sayar). Titreşimi (jitter) azaltır."""
    if window <= 1:
        return np.array(arr, dtype=np.float32, copy=True)
    a = np.asarray(arr, dtype=np.float32)
    T = a.shape[0]
    flat = a.reshape(T, -1)
    out = np.full_like(flat, np.nan)
    h = window // 2
    for i in range(T):
        seg = flat[max(0, i - h): i + h + 1]
        valid = ~np.isnan(seg)
        cnt = valid.sum(0)
        s = np.where(valid, seg, 0).sum(0)
        with np.errstate(invalid="ignore", divide="ignore"):
            out[i] = np.where(cnt > 0, s / np.maximum(cnt, 1), np.nan)
        out[i][np.isnan(flat[i])] = np.nan          # orijinalde yoksa uydurma
    return out.reshape(a.shape)


def mid(a: np.ndarray, i: int, j: int) -> np.ndarray:
    return (a[:, i] + a[:, j]) / 2.0


def body_scale(pose_xy: np.ndarray) -> float:
    """Klip boyunca medyan gövde boyu (omuz ortası - kalça ortası)."""
    torso = np.linalg.norm(mid(pose_xy, L_SHOULDER, R_SHOULDER) - mid(pose_xy, L_HIP, R_HIP), axis=-1)
    torso = torso[~np.isnan(torso)]
    if torso.size == 0:
        return float("nan")
    return float(np.median(torso))


def normalize(seq: dict[str, np.ndarray], vis_thr: float = 0.5, max_gap: int = 5,
              smooth_window: int = 3) -> dict[str, np.ndarray]:
    """Ham diziyi (landmarks.extract_video çıktısı) modele hazır hale getirir.

    Dönen sözlük:
        body       (T, 33, 2)  her karede kalça merkezli, gövde boyuyla ölçeklenmiş vücut
        hand_left  (T, 21, 2)  aynı çerçevede sol el
        hand_right (T, 21, 2)  aynı çerçevede sağ el
        hip        (T, 2)      kalça merkezinin sahnedeki yolu (ilk karedeki konuma göre, gövde boyu biriminde)
        t          (T,)        zaman (s)
        scale      ()          gövde boyu (görüntü yüksekliği biriminde)
        valid      (T,)        o karede vücut bulundu mu
    """
    W, H = float(seq["width"]), float(seq["height"])
    pose = mask_low_visibility(seq["pose"], vis_thr)
    xy = to_aspect(pose[..., :2], W, H)
    xy = smooth(interpolate_gaps(xy, max_gap), smooth_window)

    hands = {}
    for side in ("hand_left", "hand_right"):
        h = to_aspect(seq[side][..., :2], W, H)
        hands[side] = smooth(interpolate_gaps(h, max_gap), smooth_window)

    scale = body_scale(xy)
    hip = mid(xy, L_HIP, R_HIP)                        # (T, 2)
    valid = ~np.isnan(hip).any(-1)

    if not np.isfinite(scale) or scale <= 0 or not valid.any():
        nanT = lambda *s: np.full((xy.shape[0], *s), np.nan, np.float32)
        return {"body": nanT(33, 2), "hand_left": nanT(21, 2), "hand_right": nanT(21, 2),
                "hip": nanT(2), "t": np.asarray(seq["t"], np.float32),
                "scale": np.float32(np.nan), "valid": valid}

    body = (xy - hip[:, None, :]) / scale
    hl = (hands["hand_left"] - hip[:, None, :]) / scale
    hr = (hands["hand_right"] - hip[:, None, :]) / scale
    first = hip[np.argmax(valid)]
    hip_path = (hip - first) / scale

    return {"body": body.astype(np.float32), "hand_left": hl.astype(np.float32),
            "hand_right": hr.astype(np.float32), "hip": hip_path.astype(np.float32),
            "t": np.asarray(seq["t"], np.float32), "scale": np.float32(scale), "valid": valid}

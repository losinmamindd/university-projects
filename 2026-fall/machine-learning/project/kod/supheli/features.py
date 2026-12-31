"""Makro ve mikro beden dili özellikleri.

Her klip, sabit uzunlukta bir sayı vektörüne dönüştürülür. Özellik adları
grubunu belirten bir önekle başlar:

    mak_ : MAKRO  -> tüm bedenin hareketi (yer değiştirme, hız, eğilme, kadrajdan çıkış)
    mik_ : MİKRO  -> el/bilek, parmak ve baş hareketleri (cebe yaklaşma, avuç kapanması, etrafa bakınma)

Bu ayrım ablasyon deneyinin (sadece makro / sadece mikro / ikisi) temelidir.

Eller için özellikler "iki elden en uç değer" olarak özetlenir (ör. iki bilekten
cebe en yakın olanı). Böylece hareketin sağ ya da sol elle yapılması sonucu
değiştirmez; protokolde ikinci turun diğer elle çekilmesinin sebebi budur.

Koordinat sistemi (preprocess.normalize): köken kalça merkezi, birim gövde boyu,
y ekseni aşağı doğru (görüntü koordinatı).
"""

from __future__ import annotations

import warnings

import numpy as np

from .landmarks import (H_FINGERTIPS, H_MIDDLE_MCP, H_WRIST, L_HIP, L_SHOULDER, L_WRIST, NOSE,
                        R_HIP, R_SHOULDER, R_WRIST)

# Eşikler (gövde boyu biriminde). Gerçek veriyle ayarlanacak; karar kayıtlarında tutulur.
POCKET_RADIUS = 0.20      # bilek, kalçaya bu kadar yakınsa "cep bölgesinde" (önceden sabitlendi, veriyle ayarlanmadı; KARARLAR)
TORSO_RADIUS = 0.20       # bilek, gövde merkezine bu kadar yakınsa "montun içinde" (önceden sabitlendi)
STILL_SPEED = 0.15        # kalça hızı bunun altındaysa kişi "yerinde duruyor" (gövde/sn)
GLANCE_MIN_AMPLITUDE = 0.15  # baş dönüşünün "bakınma" sayılması için en küçük genlik
END_FRACTION = 0.15       # "hareketin sonu" = klibin son %15'i


def _nan(f, x, default=np.nan):
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    if x.size == 0:
        return default
    return float(f(x))


def _speed(xy: np.ndarray, t: np.ndarray) -> np.ndarray:
    """(T, 2) konumdan (T-1,) hız (birim/sn)."""
    if len(xy) < 2:
        return np.array([], dtype=float)
    dt = np.diff(t)
    dt[dt <= 0] = np.nan
    return np.linalg.norm(np.diff(xy, axis=0), axis=-1) / dt


def _inside_hysteresis(dist: np.ndarray, radius: float, exit_factor: float = 1.3) -> np.ndarray:
    """Mesafe -> "bölgede mi?" dizisi. Girmek için < radius, çıkmak için > radius*exit_factor.

    Histerezis, eşik sınırındaki titreşimin sahte giriş-çıkışlar üretmesini engeller.
    """
    d = np.nan_to_num(np.asarray(dist, dtype=float), nan=np.inf)
    out = np.zeros(d.shape, dtype=bool)
    inside = False
    for i, v in enumerate(d):
        inside = v < radius if not inside else v <= radius * exit_factor
        out[i] = inside
    return out


def _entries(inside: np.ndarray) -> int:
    """Bir bölgeye kaç kez GİRİLDİĞİ (dışarıdan içeriye geçiş sayısı)."""
    ins = np.asarray(inside, dtype=bool)
    if ins.size == 0:
        return 0
    return int(ins[0]) + int(np.sum(~ins[:-1] & ins[1:]))


def _longest_dwell(inside: np.ndarray, t: np.ndarray) -> float:
    """Bölgede kesintisiz kalınan en uzun süre (sn).

    Elin masaya uzanırken cebin yanından GEÇMESİ kısa sürer; cebe bir şey
    BIRAKMASI ise elin orada bir süre kalmasını gerektirir.
    """
    best, start = 0.0, None
    for i, v in enumerate(np.append(np.asarray(inside, bool), False)):
        if v and start is None:
            start = i
        elif not v and start is not None:
            best = max(best, float(t[i - 1] - t[start]))
            start = None
    return best


def _direction_changes(signal: np.ndarray, min_amp: float) -> int:
    """Sinyalin en az min_amp genlikle kaç kez yön değiştirdiği (ör. sağa-sola bakınma)."""
    s = np.asarray(signal, dtype=float)
    s = s[~np.isnan(s)]
    if s.size < 3:
        return 0
    changes, direction = 0, 0
    lo = hi = ext = s[0]
    for v in s[1:]:
        if direction == 0:                      # henüz yön belli değil
            lo, hi = min(lo, v), max(hi, v)
            if v - lo >= min_amp:
                direction, ext = 1, v
            elif hi - v >= min_amp:
                direction, ext = -1, v
        elif direction == 1:                    # yukarı gidiyor
            if v > ext:
                ext = v
            elif ext - v >= min_amp:
                changes, direction, ext = changes + 1, -1, v
        else:                                   # aşağı gidiyor
            if v < ext:
                ext = v
            elif v - ext >= min_amp:
                changes, direction, ext = changes + 1, 1, v
    return changes


def _truncate(norm: dict, upto: float | None) -> dict:
    if upto is None or upto >= 1.0:
        return norm
    t = norm["t"]
    if t.size == 0:
        return norm
    cut = t[0] + (t[-1] - t[0]) * upto
    k = max(2, int(np.searchsorted(t, cut, side="right")))
    return {key: (v[:k] if isinstance(v, np.ndarray) and v.ndim >= 1 and v.shape[0] == t.shape[0] else v)
            for key, v in norm.items()}


def hand_openness(hand: np.ndarray) -> np.ndarray:
    """(T, 21, 2) el -> (T,) açıklık: parmak uçlarının bileğe ortalama uzaklığı / avuç boyu.

    Açık el ~2, yumruk (avuçta bir şey saklarken) ~1 civarındadır. Oran olduğu için
    elin kameraya uzaklığından bağımsızdır.
    """
    wrist = hand[:, H_WRIST]
    palm = np.linalg.norm(hand[:, H_MIDDLE_MCP] - wrist, axis=-1)
    tips = np.linalg.norm(hand[:, H_FINGERTIPS] - wrist[:, None], axis=-1).mean(-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(palm > 1e-6, tips / palm, np.nan)


def extract_features(norm: dict, upto: float | None = None) -> dict[str, float]:
    """Normalize edilmiş bir klipten özellik sözlüğü üretir.

    upto: 0–1 arası verilirse klibin yalnızca ilk kısmı kullanılır
    (erken tahmin deneyi: "hareketin %50'si görüldüğünde model ne diyor?").
    """
    n = _truncate(norm, upto)
    body, t, hip = n["body"], n["t"], n["hip"]
    valid = n["valid"]
    T = len(t)
    f: dict[str, float] = {}

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)

        # ------------------------------------------------------------ MAKRO
        vt = t[valid]
        f["mak_sure"] = float(vt[-1] - vt[0]) if vt.size >= 2 else 0.0
        steps = np.linalg.norm(np.diff(hip, axis=0), axis=-1) if T >= 2 else np.array([])
        f["mak_yol_toplam"] = _nan(np.sum, steps, 0.0)
        vi = np.flatnonzero(valid)
        f["mak_net_yer_degistirme"] = (float(np.linalg.norm(hip[vi[-1]] - hip[vi[0]]))
                                        if vi.size >= 2 else 0.0)
        sp = _speed(hip, t)
        f["mak_hiz_ort"] = _nan(np.mean, sp)
        f["mak_hiz_maks"] = _nan(np.max, sp)
        f["mak_ivme_maks"] = _nan(np.max, np.abs(np.diff(sp)) / np.maximum(np.diff(t)[1:], 1e-6)) \
            if sp.size >= 2 else np.nan
        f["mak_hareketsizlik_orani"] = _nan(np.mean, (sp < STILL_SPEED).astype(float)[~np.isnan(sp)]) \
            if sp.size else np.nan

        sh = (body[:, L_SHOULDER] + body[:, R_SHOULDER]) / 2.0          # kalça köken olduğundan gövde vektörü
        lean = np.degrees(np.arctan2(np.abs(sh[:, 0]), -sh[:, 1]))     # dikeyden sapma (derece)
        f["mak_egilme_ort"] = _nan(np.mean, lean)
        f["mak_egilme_maks"] = _nan(np.max, lean)
        f["mak_egilme_std"] = _nan(np.std, lean)
        f["mak_bas_yukseklik_aralik"] = _nan(np.ptp, body[:, NOSE, 1])

        k_end = max(1, int(round(T * END_FRACTION)))
        f["mak_kadrajdan_cikis"] = float(1.0 - valid[-k_end:].mean()) if T else np.nan

        # ------------------------------------------------------------ MİKRO: bilek
        center = sh / 2.0                                              # gövde merkezi (kalça-omuz ortası)
        wrists = {"L": (body[:, L_WRIST], body[:, L_HIP]), "R": (body[:, R_WRIST], body[:, R_HIP])}
        d_pocket, d_torso, w_speed, end_pocket = [], [], [], []
        entries, dwell_pocket, dwell_torso = 0, 0.0, 0.0
        for w, h in wrists.values():
            dp = np.linalg.norm(w - h, axis=-1)
            dt_ = np.linalg.norm(w - center, axis=-1)
            d_pocket.append(dp); d_torso.append(dt_)
            w_speed.append(_speed(w, t))
            end_pocket.append(_nan(np.mean, dp[-k_end:]))
            in_pocket = _inside_hysteresis(dp, POCKET_RADIUS)
            entries += _entries(in_pocket)
            dwell_pocket = max(dwell_pocket, _longest_dwell(in_pocket, t))
            dwell_torso = max(dwell_torso, _longest_dwell(_inside_hysteresis(dt_, TORSO_RADIUS), t))
        dp_min = np.fmin(*d_pocket)                                     # her karede cebe en yakın bilek
        dt_min = np.fmin(*d_torso)
        ws_max = np.fmax(*w_speed) if all(s.size for s in w_speed) else np.array([])

        f["mik_bilek_hiz_maks"] = _nan(np.max, ws_max)
        f["mik_bilek_hiz_ort"] = _nan(np.mean, ws_max)
        f["mik_bilek_kalca_min"] = _nan(np.min, dp_min)
        f["mik_bilek_kalca_yakin_orani"] = _nan(np.mean, (dp_min < POCKET_RADIUS).astype(float)[~np.isnan(dp_min)]) \
            if (~np.isnan(dp_min)).any() else np.nan
        f["mik_cebe_yaklasma_sayisi"] = float(entries)
        f["mik_cep_bekleme_maks"] = dwell_pocket
        f["mik_son_bilek_kalca"] = _nan(np.min, end_pocket)
        f["mik_bilek_govde_min"] = _nan(np.min, dt_min)
        f["mik_govde_bekleme_maks"] = dwell_torso
        f["mik_bilek_govde_yakin_orani"] = _nan(np.mean, (dt_min < TORSO_RADIUS).astype(float)[~np.isnan(dt_min)]) \
            if (~np.isnan(dt_min)).any() else np.nan

        # ------------------------------------------------------------ MİKRO: baş
        sw = np.linalg.norm(body[:, L_SHOULDER] - body[:, R_SHOULDER], axis=-1)
        with np.errstate(invalid="ignore", divide="ignore"):
            yaw = (body[:, NOSE, 0] - sh[:, 0]) / sw                    # burnun omuz ortasına göre yatay sapması
            pitch = (body[:, NOSE, 1] - sh[:, 1]) / np.linalg.norm(sh, axis=-1)
        f["mik_bas_yaw_std"] = _nan(np.std, yaw)
        f["mik_bas_yaw_aralik"] = _nan(np.ptp, yaw)
        f["mik_bas_donus_sayisi"] = float(_direction_changes(yaw, GLANCE_MIN_AMPLITUDE))
        yaw_sp = np.abs(np.diff(yaw)) / np.maximum(np.diff(t), 1e-6) if T >= 2 else np.array([])
        f["mik_bas_yaw_hiz_maks"] = _nan(np.max, yaw_sp)
        f["mik_bas_egim_ort"] = _nan(np.mean, pitch)

        # ------------------------------------------------------------ MİKRO: el şekli
        op = [hand_openness(n["hand_left"]), hand_openness(n["hand_right"])]
        seen = np.stack([~np.isnan(o) for o in op])
        f["mik_el_gorunurluk"] = float(seen.any(0).mean()) if T else 0.0
        op_min = np.fmin(*op)                                           # her karede daha kapalı el
        f["mik_el_aciklik_ort"] = _nan(np.mean, np.fmax(*op))
        f["mik_el_aciklik_min"] = _nan(np.min, op_min)
        f["mik_el_kapanma"] = _nan(np.max, [_nan(np.ptp, o) for o in op])

    return f


def feature_groups(columns) -> dict[str, list[str]]:
    """Ablasyon için özellik grupları."""
    cols = list(columns)
    makro = [c for c in cols if c.startswith("mak_")]
    mikro = [c for c in cols if c.startswith("mik_")]
    return {"makro": makro, "mikro": mikro, "makro+mikro": makro + mikro}

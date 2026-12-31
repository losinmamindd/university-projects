"""Uçtan uca yardımcılar: toplu iskelet çıkarma, veri kalite özeti, yeni videoyu test etme.

Notebook'u kısa tutmak için tekrar eden işler burada. Hepsi diğer modüllerin
fonksiyonlarını sırayla çağırır; yeni bir algoritma içermez.
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

from .dataset import NAME_RE, parse_name
from .features import extract_features
from .landmarks import extract_video, load_sequence, save_sequence
from .preprocess import normalize

VIDEO_EXT = (".mp4", ".mov", ".avi", ".mkv", ".m4v", ".3gp")


def list_videos(video_dir: str | Path) -> list[Path]:
    return sorted(p for p in Path(video_dir).iterdir() if p.suffix.lower() in VIDEO_EXT)


def batch_extract(video_dir: str | Path, npz_dir: str | Path, model_paths: dict[str, str],
                  target_fps: float = 15.0, overwrite: bool = False) -> pd.DataFrame:
    """videolar/ klasöründeki her videoyu iskelete çevirir (daha önce işlenmişleri atlar).

    Adı kurala uymayan videolar da işlenir ama uyarı verilir: etiketleri okunamayacağı için
    deneye girmezler. Dönen tablo her video için kare sayısı ve kişi/el bulunma oranıdır.
    """
    npz_dir = Path(npz_dir)
    npz_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for v in list_videos(video_dir):
        hedef = npz_dir / (v.stem + ".npz")
        if not NAME_RE.match(v.stem):
            print(f"! Ad kurala uymuyor, deneye girmeyecek: {v.name}")
        if hedef.exists() and not overwrite:
            rows.append({"video": v.name, "durum": "zaten vardı"})
            continue
        t0 = time.time()
        try:
            seq = extract_video(str(v), model_paths, target_fps=target_fps)
        except Exception as e:                      # bozuk video tüm işi durdurmasın
            print(f"✗ {v.name}: {e}")
            rows.append({"video": v.name, "durum": f"HATA: {e}"})
            continue
        save_sequence(hedef, seq)
        rows.append({"video": v.name, "durum": "işlendi", "sure_sn": round(time.time() - t0, 1),
                     **_quality(seq)})
        print(f"✔ {v.name} ({time.time() - t0:.0f} sn)")
    return pd.DataFrame(rows)


def _quality(seq: dict) -> dict:
    T = len(seq["t"])
    if T == 0:
        return {"kare": 0, "kisi_bulunma": 0.0, "el_bulunma": 0.0}
    kisi = ~np.isnan(seq["pose"][:, 0, 0])
    el = ~np.isnan(seq["hand_left"][:, 0, 0]) | ~np.isnan(seq["hand_right"][:, 0, 0])
    return {"kare": T, "video_sn": float(seq["t"][-1]) if T else 0.0,
            "kisi_bulunma": float(kisi.mean()), "el_bulunma": float(el.mean())}


def veri_ozeti(npz_dir: str | Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """İskelet klasörünün kalite tablosu ve kişi x hareket klip sayısı tablosu.

    Kalite tablosunda kisi_bulunma < 0.8 olan klipler kontrol edilmeli
    (kişi kadrajdan çıkmış, ışık kötü veya kamera çok uzak olabilir).
    """
    rows = []
    for p in sorted(Path(npz_dir).glob("*.npz")):
        try:
            meta = parse_name(p)
        except ValueError:
            continue
        rows.append({**meta, **_quality(load_sequence(p))})
    kalite = pd.DataFrame(rows)
    if kalite.empty:
        return kalite, kalite
    sayim = kalite.pivot_table(index="kisi", columns="hareket", values="dosya", aggfunc="count", fill_value=0)
    sayim["TOPLAM"] = sayim.sum(axis=1)
    return kalite, sayim


def features_for_video(video_path: str | Path, model_paths: dict[str, str], target_fps: float = 15.0,
                       seq: dict | None = None) -> tuple[dict, dict]:
    """Tek bir videodan (veya hazır diziden) normalize dizi ve özellik sözlüğü."""
    if seq is None:
        seq = extract_video(str(video_path), model_paths, target_fps=target_fps)
    norm = normalize(seq)
    return seq, extract_features(norm)


def predict_clip(model, cols: list[str], feats: dict) -> tuple[int, float]:
    """Eğitilmiş model + tek klibin özellikleri -> (tahmin, şüpheli olasılığı)."""
    x = np.array([[feats.get(c, np.nan) for c in cols]], dtype=float)
    p = float(model.predict_proba(x)[0, 1]) if hasattr(model, "predict_proba") else float("nan")
    return int(model.predict(x)[0]), p


def predict_sliding(model, cols: list[str], seq: dict, window_s: float = 6.0,
                    step_s: float = 1.0) -> pd.DataFrame:
    """Uzun bir test videosunda kayan pencere: her pencere ayrı bir klip gibi değerlendirilir.

    Eğitim klipleri ~5–10 sn olduğundan pencere de benzer uzunlukta seçilmeli.
    Sonuç: pencerenin başlangıç/bitiş saniyesi ve şüpheli olasılığı (zaman çizelgesi grafiği için).
    """
    t = np.asarray(seq["t"], dtype=float)
    rows = []
    if t.size == 0:
        return pd.DataFrame(rows)
    start = t[0]
    while start + window_s <= t[-1] + 1e-6 or not rows:
        m = (t >= start) & (t < start + window_s)
        if m.sum() >= 5:
            part = {k: (v[m] if isinstance(v, np.ndarray) and v.ndim >= 1 and v.shape[0] == t.shape[0] else v)
                    for k, v in seq.items()}
            feats = extract_features(normalize(part))
            pred, p = predict_clip(model, cols, feats)
            rows.append({"baslangic_sn": round(start, 2), "bitis_sn": round(start + window_s, 2),
                         "tahmin": pred, "supheli_olasiligi": p})
        start += step_s
        if start > t[-1]:
            break
    return pd.DataFrame(rows)

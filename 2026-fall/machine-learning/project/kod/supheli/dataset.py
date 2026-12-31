"""Dosya adından etiket okuma ve özellik tablosu oluşturma.

Dosya adı kuralı (docs/cekim_protokolu.md):

    kisiNN_HAREKET_tT[_kK].(mp4|npz)

    kisi01_S1_t2.mp4      -> 1 numaralı kişi, S1 hareketi, 2. tekrar
    kisi07_Z2_t1_k2.npz   -> 7 numaralı kişi, 2. zor negatif, 1. tekrar, 2. kamera

Hareket kodları:
    N1–N4 : normal
    S1–S4 : şüpheli
    Z1–Z9 : zor negatif (şüpheliye benzeyen ama NORMAL hareket)
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

NAME_RE = re.compile(r"^kisi(?P<kisi>\d+)_(?P<hareket>[NSZ]\d)_t(?P<tekrar>\d+)(?:_k(?P<kamera>\d+))?$",
                     re.IGNORECASE)

LABELS = {"N": 0, "Z": 0, "S": 1}
LABEL_NAMES = {0: "normal", 1: "supheli"}


def parse_name(path: str | Path) -> dict:
    """Dosya adından meta bilgiyi çıkarır; kurala uymuyorsa ValueError fırlatır."""
    stem = Path(path).stem
    m = NAME_RE.match(stem)
    if not m:
        raise ValueError(f"Dosya adı kurala uymuyor: {stem!r} (beklenen ör. kisi01_S1_t2)")
    hareket = m["hareket"].upper()
    return {
        "dosya": stem,
        "kisi": f"kisi{int(m['kisi']):02d}",
        "hareket": hareket,
        "tekrar": int(m["tekrar"]),
        "kamera": int(m["kamera"]) if m["kamera"] else 1,
        "etiket": LABELS[hareket[0]],
    }


def build_feature_table(npz_dir: str | Path, upto: float | None = None, **norm_kwargs) -> pd.DataFrame:
    """Bir klasördeki tüm .npz iskelet dosyalarından özellik tablosu oluşturur.

    Her satır bir klip; meta sütunlar (kisi, hareket, etiket, ...) + mak_* ve mik_* özellikleri.
    Kurala uymayan dosyalar atlanır ve uyarı verilir.
    """
    from .features import extract_features
    from .landmarks import load_sequence
    from .preprocess import normalize

    rows, skipped = [], []
    for p in sorted(Path(npz_dir).glob("*.npz")):
        try:
            meta = parse_name(p)
        except ValueError:
            skipped.append(p.name)
            continue
        norm = normalize(load_sequence(p), **norm_kwargs)
        rows.append({**meta, **extract_features(norm, upto=upto)})
    if skipped:
        print(f"Uyarı: adı kurala uymayan {len(skipped)} dosya atlandı: {skipped[:5]}")
    return pd.DataFrame(rows)

"""Sonuç tablolarını LaTeX'e çevirme ve özet sayıları yazma.

Notebook, deney bittiğinde sonuclar/ klasörüne .tex parçaları yazar. Rapor
(rapor/rapor.tex) bu dosyalar varsa onları otomatik içerir; yoksa yer tutucu gösterir.
Böylece sayılar elle kopyalanmaz, kopyalama hatası olmaz.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

_ESC = {"&": r"\&", "%": r"\%", "_": r"\_", "#": r"\#", "$": r"\$"}


def _esc(s) -> str:
    s = str(s)
    for a, b in _ESC.items():
        s = s.replace(a, b)
    return s


def _fmt(v, nd=3) -> str:
    if isinstance(v, (float, np.floating)):
        return "--" if np.isnan(v) else f"{v:.{nd}f}".replace(".", ",")   # Türkçe ondalık virgül
    return _esc(v)


def latex_tablo(df: pd.DataFrame, sutunlar: dict[str, str], baslik: str, etiket: str, nd: int = 3) -> str:
    """df -> booktabs'siz, şablona uygun basit tablo ortamı (başlık tablonun ÜSTÜNDE)."""
    cols = list(sutunlar)
    lines = [r"\begin{table}[htbp]", r"\centering", rf"\caption{{{baslik}}}", rf"\label{{{etiket}}}",
             r"\small\setlength{\tabcolsep}{4pt}", r"\begin{tabular}{l" + "c" * (len(cols) - 1) + "}", r"\hline",
             " & ".join(rf"\textbf{{{_esc(sutunlar[c])}}}" for c in cols) + r" \\", r"\hline"]
    for _, r in df.iterrows():
        lines.append(" & ".join(_fmt(r[c], nd) for c in cols) + r" \\")
    lines += [r"\hline", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines) + "\n"


def yaz(path: str | Path, metin: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(metin, encoding="utf-8")


def latex_makro(ad: str, deger) -> str:
    """Rapor metninde kullanılacak tek sayı, ör. \\newcommand{\\EnIyiModel}{SVM}."""
    return rf"\newcommand{{\{ad}}}{{{_fmt(deger)}}}" + "\n"

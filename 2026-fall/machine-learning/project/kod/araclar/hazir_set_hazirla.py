"""Hazır set: MNNIT Shoplifting Dataset (Mendeley, 2023) videolarını projenin adlandırmasına uydurur.

    python kod/araclar/hazir_set_hazirla.py NORMAL_KLASORU HIRSIZLIK_KLASORU [--grup 5]

Videolar veri/hazir_mnnit/videolar/ altına kisiGG_N0_tI / kisiGG_S0_tI adlarıyla bağlanır (kopyalanmaz).
Kişi kimliği olmadığı için gruplar rastgeledir (gruplu k-kat, LOSO değil). Sonra:
    python kod/araclar/cikar.py --veri hazir_mnnit
FİNAL teslimde bu veri kullanılmaz.
"""
import argparse

import _yol
from supheli.veri_araclari import hazir_set_hazirla, veri_klasorleri

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("normal")
    ap.add_argument("hirsizlik")
    ap.add_argument("--grup", type=int, default=5)
    ap.add_argument("--kopyala", action="store_true")
    a = ap.parse_args()
    d = veri_klasorleri(_yol.PROJE, "hazir_mnnit")
    t = hazir_set_hazirla(a.normal, a.hirsizlik, d["videolar"], n_grup=a.grup, kopyala=a.kopyala)
    print(t.groupby(["grup", "sinif"]).size().unstack(fill_value=0))
    print(f"{len(t)} video hazır -> {d['videolar']}")

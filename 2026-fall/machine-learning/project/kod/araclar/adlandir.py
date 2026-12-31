"""Telefondan aktarılan bir kişinin 40 videosunu çekim sırasına göre adlandırır.

    python kod/araclar/adlandir.py KLASOR KISI_NO          # önce sadece planı gösterir
    python kod/araclar/adlandir.py KLASOR KISI_NO --uygula # gerçekten yeniden adlandırır

Örnek: python kod/araclar/adlandir.py veri/kendi/videolar/kisi01 1 --uygula
Sıra: N1 x5, N2 x5, N3 x5, N4 x5, S1 x5, S2 x5, S3 x5, S4 x5 (çekim talimatındaki sıra).
Telefon dosyaları çekim zamanıyla adlandırdığı için ada göre sıralanır; olmazsa --zaman ekle.
"""
import argparse

import _yol  # noqa: F401
from supheli.veri_araclari import adlandir_plan, adlandir_uygula

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("klasor")
    ap.add_argument("kisi", type=int)
    ap.add_argument("--uygula", action="store_true")
    ap.add_argument("--zaman", action="store_true", help="dosya adı yerine değiştirilme zamanına göre sırala")
    a = ap.parse_args()
    plan = adlandir_plan(a.klasor, a.kisi, siralama="zaman" if a.zaman else "ad")
    print(plan.to_string(index=False))
    if a.uygula:
        adlandir_uygula(a.klasor, plan)
        print(f"\n{len(plan)} dosya yeniden adlandırıldı (geri almak için adlandirma_kaydi.csv).")
    else:
        print("\nSadece plan gösterildi. Doğruysa aynı komutu --uygula ile çalıştır.")

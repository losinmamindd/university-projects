"""İNTERNETSİZ: videolardan iskelet (landmark) çıkarır, özellik CSV'si ve gönderilecek küçük paketi yapar.

    python kod/araclar/cikar.py                 # varsayılan: veri/kendi/videolar
    python kod/araclar/cikar.py --veri kendi --fps 15

Girdi : veri/<veri>/videolar/  (alt klasörler dahil, adlar kisi01_S1_t1.mp4 biçiminde)
Çıktı : veri/<veri>/iskeletler/*.npz          (her video için iskelet; video GÖNDERİLMEZ)
        veri/<veri>/ozellikler.csv             (klip başına 31 özellik + kişi/hareket/etiket)
        veri/<veri>/kalite.csv                 (kişi/el bulunma oranları)
        veri/<veri>/<veri>_paket.zip           (npz + CSV; kütüphaneden gönderilecek tek dosya)
İkinci çalıştırmada daha önce işlenen videolar atlanır.
"""
import argparse
import time
from pathlib import Path

import _yol
from supheli import dataset, pipeline
from supheli.veri_araclari import paket_yap, veri_klasorleri

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--veri", default="kendi")
    ap.add_argument("--fps", type=float, default=15.0)
    a = ap.parse_args()

    d = veri_klasorleri(_yol.PROJE, a.veri)
    modeller = {"pose": str(d["modeller"] / "pose_landmarker_full.task"),
                "hand": str(d["modeller"] / "hand_landmarker.task")}
    for yol in modeller.values():
        if not Path(yol).exists():
            raise SystemExit(f"Model dosyası yok: {yol}\nKütüphanede: python kod/araclar/modelleri_indir.py")

    # alt klasörlerdeki videoları da işle (kisi01/, kisi02/ ...)
    klasorler = [d["videolar"]] + sorted(p for p in d["videolar"].rglob("*") if p.is_dir())
    t0 = time.time()
    for k in klasorler:
        if pipeline.list_videos(k):
            print(f"== {k}")
            pipeline.batch_extract(k, d["iskeletler"], modeller, target_fps=a.fps)

    kalite, sayim = pipeline.veri_ozeti(d["iskeletler"])
    taban = d["iskeletler"].parent
    kalite.to_csv(taban / "kalite.csv", index=False)
    df = dataset.build_feature_table(d["iskeletler"])
    df.to_csv(taban / "ozellikler.csv", index=False)
    print("\nKişi x hareket sayımı:\n", sayim.to_string())
    dusuk = kalite[kalite["kisi_bulunma"] < 0.8]
    if len(dusuk):
        print(f"\n! {len(dusuk)} klipte kişi bulunma oranı 0,8'in altında; bu videoları izle:")
        print(dusuk[["dosya", "kisi_bulunma", "el_bulunma"]].to_string(index=False))
    paket_yap(d["iskeletler"], [taban / "ozellikler.csv", taban / "kalite.csv"],
              taban / f"{a.veri}_paket.zip")
    print(f"Bitti ({time.time() - t0:.0f} sn). Kütüphanede yalnızca zip dosyasını gönder.")

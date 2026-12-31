"""KÜTÜPHANEDE (internet varken) bir kez çalıştır: MediaPipe model dosyalarını models/ klasörüne indirir.

    python kod/araclar/modelleri_indir.py

Sonra internet gerekmez. İki dosya iner (toplam ~15 MB, tahmini):
    models/pose_landmarker_full.task   models/hand_landmarker.task
"""
import _yol
from supheli.landmarks import download_models

if __name__ == "__main__":
    yollar = download_models(_yol.PROJE / "models")
    for ad, yol in yollar.items():
        print(f"{ad:5s} -> {yol}")
    print("Tamam. Şimdi: python kod/araclar/kurulum_kontrol.py")

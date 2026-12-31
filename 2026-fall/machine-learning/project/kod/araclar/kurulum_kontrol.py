"""Kurulumun İNTERNETSİZ çalışacağını kontrol eder. Kütüphanede kurulumdan sonra ve yurtta bir kez çalıştır.

    python kod/araclar/kurulum_kontrol.py

Her satır [TAMAM] ya da [EKSİK] yazar. Sonunda "HAZIR" yazıyorsa yurtta internetsiz çalışabilirsin.
"""
import importlib
import platform
import sys

import _yol

eksik = 0


def satir(ok, metin):
    global eksik
    eksik += 0 if ok else 1
    print(("[TAMAM] " if ok else "[EKSİK] ") + metin)


v = sys.version_info
satir((3, 9) <= (v.major, v.minor),
      f"Python {platform.python_version()} (asıl ölçüt: aşağıda mediapipe yüklenip model çalışıyor mu)")

for paket in ["numpy", "pandas", "scipy", "sklearn", "matplotlib", "joblib", "cv2", "mediapipe"]:
    try:
        m = importlib.import_module(paket)
        satir(True, f"{paket} {getattr(m, '__version__', '')}")
    except Exception as e:  # noqa: BLE001
        satir(False, f"{paket} yüklenemedi: {e}  ->  pip install -r kod/requirements_cikarim.txt")

modeller = {"pose": _yol.PROJE / "models" / "pose_landmarker_full.task",
            "hand": _yol.PROJE / "models" / "hand_landmarker.task"}
for ad, yol in modeller.items():
    satir(yol.exists() and yol.stat().st_size > 1_000_000,
          f"model dosyası {yol.name}" + ("" if yol.exists() else "  ->  python kod/araclar/modelleri_indir.py"))

if eksik == 0:
    try:
        import numpy as np
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision
        import mediapipe as mp
        base = mp_python.BaseOptions(model_asset_path=str(modeller["pose"]))
        opts = vision.PoseLandmarkerOptions(base_options=base, running_mode=vision.RunningMode.IMAGE)
        with vision.PoseLandmarker.create_from_options(opts) as lm:
            lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.zeros((240, 320, 3), np.uint8)))
        satir(True, "MediaPipe modeli internetsiz açıldı ve boş bir kare üzerinde çalıştı")
    except Exception as e:  # noqa: BLE001
        satir(False, f"MediaPipe modeli açılamadı: {e}")

print()
print("HAZIR: yurtta internetsiz çalışabilirsin." if eksik == 0 else f"{eksik} eksik var; yukarıdaki okları izle.")

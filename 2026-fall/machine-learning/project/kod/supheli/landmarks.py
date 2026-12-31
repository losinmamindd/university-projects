"""Videodan iskelet (vücut + el) noktalarını çıkarma.

Bu modül MediaPipe Tasks API'sini kullanır ve **Colab'da** çalıştırılmak üzere
tasarlanmıştır (model dosyaları internetten indirilir). Diğer modüller
(preprocess, features, evaluate) yalnızca NumPy dizileriyle çalışır; bu sayede
MediaPipe olmadan da test edilebilir.

Çıktı biçimi (``.npz``)
-----------------------
pose        : (T, 33, 4) float32  -> x, y, z, görünürlük   (kişi yoksa NaN)
hand_left   : (T, 21, 3) float32  -> kişinin SOL eli        (el yoksa NaN)
hand_right  : (T, 21, 3) float32  -> kişinin SAĞ eli        (el yoksa NaN)
t           : (T,)       float32  -> kare zamanı (saniye)
width, height, fps : video bilgileri

x ve y, görüntü genişliği/yüksekliğine göre 0–1 aralığındadır.
"""

from __future__ import annotations

import os
import urllib.request
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------------------
# Vücut noktası indeksleri (MediaPipe Pose, 33 nokta)
# "SOL/SAĞ" her zaman kişinin kendi sol/sağıdır (görüntünün değil).
# ---------------------------------------------------------------------------
NOSE = 0
L_EAR, R_EAR = 7, 8
L_SHOULDER, R_SHOULDER = 11, 12
L_ELBOW, R_ELBOW = 13, 14
L_WRIST, R_WRIST = 15, 16
L_HIP, R_HIP = 23, 24
L_KNEE, R_KNEE = 25, 26
L_ANKLE, R_ANKLE = 27, 28

POSE_NAMES = [
    "burun", "sol_goz_ic", "sol_goz", "sol_goz_dis", "sag_goz_ic", "sag_goz", "sag_goz_dis",
    "sol_kulak", "sag_kulak", "agiz_sol", "agiz_sag",
    "sol_omuz", "sag_omuz", "sol_dirsek", "sag_dirsek", "sol_bilek", "sag_bilek",
    "sol_serce", "sag_serce", "sol_isaret", "sag_isaret", "sol_basparmak", "sag_basparmak",
    "sol_kalca", "sag_kalca", "sol_diz", "sag_diz", "sol_ayak_bilegi", "sag_ayak_bilegi",
    "sol_topuk", "sag_topuk", "sol_ayak_ucu", "sag_ayak_ucu",
]

# El noktası indeksleri (MediaPipe Hand, 21 nokta)
H_WRIST = 0
H_MIDDLE_MCP = 9          # orta parmak kökü -> avuç boyu referansı
H_FINGERTIPS = [4, 8, 12, 16, 20]

N_POSE, N_HAND = 33, 21

MODEL_URLS = {
    "pose": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
            "pose_landmarker_full/float16/latest/pose_landmarker_full.task",
    "hand": "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
            "hand_landmarker/float16/latest/hand_landmarker.task",
}


def download_models(model_dir: str | os.PathLike = "models") -> dict[str, str]:
    """Poz ve el modellerini (yoksa) indirir, dosya yollarını döndürür."""
    model_dir = Path(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, url in MODEL_URLS.items():
        path = model_dir / url.rsplit("/", 1)[-1]
        if not path.exists():
            urllib.request.urlretrieve(url, path)
        paths[name] = str(path)
    return paths


def assign_hands(hands: list[np.ndarray], pose_frame: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Bulunan elleri, kişinin sol/sağ bileğine uzaklığa göre eşleştirir.

    MediaPipe'ın el modelinin verdiği "Left/Right" etiketi ayna görüntüsü
    varsayar ve kamera açısına göre ters çıkabilir. Bu yüzden etikete değil,
    el bileğinin vücut modelindeki sol/sağ bileğe yakınlığına bakıyoruz.
    """
    left = np.full((N_HAND, 3), np.nan, dtype=np.float32)
    right = np.full((N_HAND, 3), np.nan, dtype=np.float32)
    if not hands:
        return left, right

    lw, rw = pose_frame[L_WRIST, :2], pose_frame[R_WRIST, :2]
    if np.isnan(lw).any() or np.isnan(rw).any():
        # Vücut bulunamadıysa eşleştiremeyiz; elleri kullanma.
        return left, right

    def d(hand, wrist):
        return float(np.linalg.norm(hand[H_WRIST, :2] - wrist))

    if len(hands) == 1:
        h = hands[0]
        (left if d(h, lw) <= d(h, rw) else right)[:] = h
    else:
        a, b = hands[0], hands[1]
        if d(a, lw) + d(b, rw) <= d(a, rw) + d(b, lw):
            left[:], right[:] = a, b
        else:
            left[:], right[:] = b, a
    return left, right


def extract_video(video_path: str, model_paths: dict[str, str], target_fps: float = 15.0,
                  with_hands: bool = True) -> dict[str, np.ndarray]:
    """Bir videodan kare kare vücut ve el noktalarını çıkarır.

    target_fps: saniyede kaç kare işleneceği. 30 fps bir videoda 15 seçmek her
    ikinci kareyi işler; hız ve doğruluk arasında iyi bir dengedir.
    """
    import cv2
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision

    RunningMode = vision.RunningMode

    pose_lm = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=model_paths["pose"]),
        running_mode=RunningMode.VIDEO, num_poses=1,
    ))
    hand_lm = None
    if with_hands:
        hand_lm = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=model_paths["hand"]),
            running_mode=RunningMode.VIDEO, num_hands=2,
        ))

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise IOError(f"Video açılamadı: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    step = max(1, round(fps / target_fps))

    poses, lefts, rights, times = [], [], [], []
    i = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if i % step == 0:
                ts_ms = int(round(i * 1000.0 / fps))
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

                p = np.full((N_POSE, 4), np.nan, dtype=np.float32)
                res = pose_lm.detect_for_video(image, ts_ms)
                if res.pose_landmarks:
                    p[:] = [[lm.x, lm.y, lm.z,
                             lm.visibility if lm.visibility is not None else 1.0]
                            for lm in res.pose_landmarks[0]]

                hands = []
                if hand_lm is not None:
                    hres = hand_lm.detect_for_video(image, ts_ms)
                    hands = [np.array([[lm.x, lm.y, lm.z] for lm in h], dtype=np.float32)
                             for h in hres.hand_landmarks]
                hl, hr = assign_hands(hands, p)

                poses.append(p); lefts.append(hl); rights.append(hr)
                times.append(i / fps)
            i += 1
    finally:
        cap.release()
        pose_lm.close()
        if hand_lm is not None:
            hand_lm.close()

    return {
        "pose": np.stack(poses) if poses else np.zeros((0, N_POSE, 4), np.float32),
        "hand_left": np.stack(lefts) if lefts else np.zeros((0, N_HAND, 3), np.float32),
        "hand_right": np.stack(rights) if rights else np.zeros((0, N_HAND, 3), np.float32),
        "t": np.asarray(times, dtype=np.float32),
        "width": np.int32(width), "height": np.int32(height), "fps": np.float32(fps),
    }


def save_sequence(path: str | os.PathLike, seq: dict[str, np.ndarray]) -> None:
    np.savez_compressed(path, **seq)


def load_sequence(path: str | os.PathLike) -> dict[str, np.ndarray]:
    with np.load(path) as z:
        return {k: z[k] for k in z.files}

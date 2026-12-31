"""SENTETİK iskelet üreteci: yalnızca YAZILIM TESTİ içindir.

Gerçek video yokken boru hattının (normalize -> özellik -> LOSO) uçtan uca
çalıştığını ve hatasız olduğunu göstermek için, her hareket kodu için
"çubuk adam" iskelet dizileri üretir. Bu dizilerden çıkan başarı sayıları
PROJE SONUCU DEĞİLDİR ve rapora sonuç olarak yazılmamalıdır.

Koordinatlar MediaPipe çıktısıyla aynı biçimdedir: x, y görüntü boyutuna göre
0–1, pose (T, 33, 4), eller (T, 21, 3), kişi yoksa NaN.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

# Kişinin kendi koordinatında (kalça merkezi köken, birim = gövde boyu, y aşağı) dinlenme pozu.
# Kamera karşısında duran kişi: kişinin SOLU görüntünün SAĞINDA (+x).
_REST = {
    0: (0.0, -1.45),                       # burun
    1: (0.04, -1.50), 2: (0.06, -1.50), 3: (0.08, -1.50),
    4: (-0.04, -1.50), 5: (-0.06, -1.50), 6: (-0.08, -1.50),
    7: (0.12, -1.45), 8: (-0.12, -1.45),   # kulaklar
    9: (0.03, -1.36), 10: (-0.03, -1.36),  # ağız
    11: (0.35, -1.0), 12: (-0.35, -1.0),   # omuzlar
    13: (0.45, -0.5), 14: (-0.45, -0.5),   # dirsekler
    15: (0.5, 0.1), 16: (-0.5, 0.1),       # bilekler (dinlenme)
    17: (0.52, 0.2), 18: (-0.52, 0.2), 19: (0.5, 0.22), 20: (-0.5, 0.22), 21: (0.47, 0.17), 22: (-0.47, 0.17),
    23: (0.2, 0.0), 24: (-0.2, 0.0),       # kalçalar
    25: (0.2, 0.9), 26: (-0.2, 0.9),
    27: (0.2, 1.8), 28: (-0.2, 1.8),
    29: (0.2, 1.85), 30: (-0.2, 1.85), 31: (0.25, 1.9), 32: (-0.25, 1.9),
}
REST_WRIST = np.array([0.5, 0.1])
POCKET = np.array([0.25, 0.05])
TORSO_IN = np.array([0.05, -0.55])
REACH = np.array([0.45, -0.75])
CHEST = np.array([0.15, -0.78])
PHONE = np.array([0.12, -0.88])

HAREKETLER = ["N1", "N2", "N3", "N4", "S1", "S2", "S3", "S4", "Z1", "Z2"]


def make_person(rng: np.random.Generator) -> dict:
    """Kişiye özgü farklılıklar: boy/kameraya uzaklık, sahnedeki yer, hız, titreklik."""
    return {
        "scale": rng.uniform(0.17, 0.25),        # gövde boyu (görüntü yüksekliği biriminde)
        "x0": rng.uniform(0.3, 0.6),             # sahnedeki yatay konum (0-1, en-boy düzeltmesiz)
        "y0": rng.uniform(0.45, 0.55),           # kalça yüksekliği
        "speed": rng.uniform(0.8, 1.25),
        "noise": rng.uniform(0.005, 0.02),       # gövde boyu biriminde titreşim
        "yaw_bias": rng.uniform(-0.1, 0.1),
        "glance_amp": rng.uniform(0.25, 0.6),
    }


def _track(T: int, keys: list[tuple[float, np.ndarray]]) -> np.ndarray:
    """(oran, konum) anahtar karelerinden yumuşak (smoothstep) yörünge."""
    u = np.linspace(0, 1, T)
    out = np.zeros((T, len(keys[0][1])))
    fr = np.array([k[0] for k in keys])
    vals = np.array([k[1] for k in keys], dtype=float)
    for i, x in enumerate(u):
        j = int(np.clip(np.searchsorted(fr, x, side="right") - 1, 0, len(keys) - 2))
        a, b = fr[j], fr[j + 1]
        s = 0.0 if b <= a else np.clip((x - a) / (b - a), 0, 1)
        s = s * s * (3 - 2 * s)
        out[i] = vals[j] * (1 - s) + vals[j + 1] * s
    return out


def _hand(wrist: np.ndarray, elbow: np.ndarray, openness: float) -> np.ndarray:
    """Bilek konumundan 21 noktalı el (kişi koordinatında). openness ~2 açık, ~1 yumruk."""
    d = wrist - elbow
    n = np.linalg.norm(d) or 1.0
    d = d / n
    perp = np.array([-d[1], d[0]])
    palm = 0.12
    pts = np.zeros((21, 2))
    pts[0] = wrist
    for f, ang in enumerate(np.linspace(-0.5, 0.5, 5)):
        base = wrist + palm * (d * np.cos(ang * 0.4) + perp * np.sin(ang * 0.4))
        tip = wrist + openness * palm * (d * np.cos(ang) + perp * np.sin(ang))
        for k in range(4):                    # 4 eklem: kök, 2 ara, uç
            pts[1 + f * 4 + k] = base + (tip - base) * (k / 3)
    pts[9] = wrist + palm * d                 # orta parmak kökü = avuç boyu referansı
    return pts


def make_clip(code: str, rng: np.random.Generator, person: dict | None = None,
              fps: float = 15.0, width: int = 1280, height: int = 720) -> dict:
    """Bir hareket kodu için ham (MediaPipe biçiminde) iskelet dizisi üretir."""
    person = person or make_person(rng)
    dur = rng.uniform(6, 9) / person["speed"]
    T = int(dur * fps)
    side = rng.choice([1, -1])                 # hareketi yapan el (+1 sol, -1 sağ)
    S = np.array([side, 1.0])
    rest = REST_WRIST * S
    o_open, o_closed = 2.0, 1.05

    # varsayılan: eller iki yanda, baş düz, yer değiştirme yok
    act = [(0, rest), (1, rest)]
    other = [(0, REST_WRIST * np.array([-side, 1])), (1, REST_WRIST * np.array([-side, 1]))]
    open_k = [(0, np.array([o_open])), (1, np.array([o_open]))]
    hide_k = [(0, np.array([0.0])), (1, np.array([0.0]))]
    hip_k = [(0, np.zeros(2)), (1, np.zeros(2))]
    lean_k = [(0, np.zeros(1)), (1, np.zeros(1))]
    pitch_k = [(0, np.zeros(1)), (1, np.zeros(1))]
    glance = 0.05

    j = lambda: rng.uniform(-0.05, 0.05)       # zamanlama oynaması
    c = code.upper()
    if c == "N1":
        act = [(0, rest), (0.15 + j(), REACH * S), (0.55 + j(), REACH * S), (0.8 + j(), rest), (1, rest)]
        open_k = [(0, [2.0]), (0.3, [2.0]), (0.4, [1.5]), (0.5, [1.5]), (0.6, [2.0]), (1, [2.0])]
    elif c == "N2":
        act = [(0, rest), (0.2 + j(), CHEST * S), (0.7 + j(), CHEST * S), (0.9, rest), (1, rest)]
        other = [(0, other[0][1]), (0.2 + j(), CHEST * np.array([-side, 1])),
                 (0.7 + j(), CHEST * np.array([-side, 1])), (0.9, other[0][1]), (1, other[0][1])]
    elif c == "N3":
        lean_k = [(0, [0]), (0.2, [0.35]), (0.5, [0.35]), (0.6, [0]), (1, [0])]
        pitch_k = [(0, [0]), (0.2, [0.25]), (0.5, [0.25]), (0.6, [0]), (1, [0])]
        hip_k = [(0, np.zeros(2)), (0.6, np.zeros(2)), (1, np.array([1.2 * side, 0]))]
    elif c == "N4":
        act = [(0, PHONE * S), (1, PHONE * S)]
        other = [(0, PHONE * np.array([-side, 1])), (1, PHONE * np.array([-side, 1]))]
        pitch_k = [(0, [0.3]), (1, [0.3])]
        open_k = [(0, [1.6]), (1, [1.6])]
    elif c == "S1":
        a, b = 0.15 + j(), 0.5 + j()
        act = [(0, rest), (a, REACH * S), (a + 0.12, REACH * S), (b, POCKET * S), (0.82, POCKET * S),
               (0.95, rest), (1, rest)]
        open_k = [(0, [2.0]), (a + 0.05, [2.0]), (a + 0.12, [1.05]), (1, [1.3])]
        hide_k = [(0, [0]), (b, [0]), (b + 0.02, [1]), (0.82, [1]), (0.85, [0]), (1, [0])]
        glance = 0.25
    elif c == "S2":
        act = [(0, rest), (0.15 + j(), CHEST * S), (0.5 + j(), CHEST * S), (0.6, rest), (1, rest)]
        other = [(0, other[0][1]), (0.15, CHEST * np.array([-side, 1])), (0.5, CHEST * np.array([-side, 1])),
                 (0.6, other[0][1]), (1, other[0][1])]
        hip_k = [(0, np.zeros(2)), (0.55, np.zeros(2)), (1, np.array([6.0 * side, 0]))]   # kadrajdan çıkar
        glance = 0.2
    elif c == "S3":
        a = 0.2 + j()
        act = [(0, rest), (a, REACH * S), (a + 0.15, REACH * S), (a + 0.35, np.array([0.45, 0.0]) * S),
               (1, np.array([0.45, 0.0]) * S)]
        open_k = [(0, [2.0]), (a + 0.1, [2.0]), (a + 0.18, [1.0]), (1, [1.0])]
        glance = person["glance_amp"] + 0.2
    elif c == "S4":
        a, b = 0.15 + j(), 0.45 + j()
        act = [(0, rest), (a, REACH * S), (a + 0.12, REACH * S), (b, TORSO_IN * S), (0.8, TORSO_IN * S),
               (0.95, rest), (1, rest)]
        open_k = [(0, [2.0]), (a + 0.05, [2.0]), (a + 0.12, [1.05]), (1, [1.3])]
        hide_k = [(0, [0]), (b, [0]), (b + 0.02, [1]), (0.8, [1]), (0.83, [0]), (1, [0])]
        glance = 0.15
    elif c == "Z1":                            # kendi telefonunu cebine koyar
        b = 0.5 + j()
        act = [(0, PHONE * S), (0.35 + j(), PHONE * S), (b, POCKET * S), (0.75, POCKET * S), (0.9, rest), (1, rest)]
        pitch_k = [(0, [0.3]), (0.35, [0.3]), (0.5, [0]), (1, [0])]
        open_k = [(0, [1.5]), (0.6, [1.2]), (0.8, [2.0]), (1, [2.0])]
        hide_k = [(0, [0]), (b, [0]), (b + 0.02, [1]), (0.75, [1]), (0.78, [0]), (1, [0])]
    elif c == "Z2":                            # elini cebine sokup bekler / kaşınır
        b = 0.25 + j()
        act = [(0, rest), (b, POCKET * S), (1, POCKET * S)]
        hide_k = [(0, [0]), (b, [0]), (b + 0.02, [1]), (1, [1])]
    else:
        raise ValueError(f"Bilinmeyen hareket kodu: {code}")

    tr = lambda k: _track(T, [(f, np.asarray(v, float)) for f, v in k])
    w_act, w_oth = tr(act), tr(other)
    opn, hide = tr(open_k)[:, 0], tr(hide_k)[:, 0] > 0.5
    hip, lean, pitch = tr(hip_k), tr(lean_k)[:, 0], tr(pitch_k)[:, 0]
    t = np.arange(T) / fps
    yaw = person["yaw_bias"] + glance * np.sin(2 * np.pi * t * rng.uniform(0.4, 0.7) + rng.uniform(0, 6)) \
        + 0.03 * rng.standard_normal(T)

    pose = np.full((T, 33, 4), np.nan, np.float32)
    hl = np.full((T, 21, 3), np.nan, np.float32)
    hr = np.full((T, 21, 3), np.nan, np.float32)
    aspect = width / height
    for i in range(T):
        P = {k: np.array(v, float) for k, v in _REST.items()}
        a_w, a_e = (15, 13) if side == 1 else (16, 14)
        o_w, o_e = (16, 14) if side == 1 else (15, 13)
        P[a_w] = w_act[i]; P[o_w] = w_oth[i]
        P[a_e] = (P[11 if side == 1 else 12] + w_act[i]) / 2 + np.array([0.08 * side, 0.05])
        P[o_e] = (P[12 if side == 1 else 11] + w_oth[i]) / 2 + np.array([-0.08 * side, 0.05])
        for k in range(17, 23):                 # parmak noktalarını bileğe taşı
            w = 15 if k % 2 == 1 else 16
            P[k] = P[w] + (np.array(_REST[k]) - np.array(_REST[w]))
        for k in range(0, 13):                  # eğilme: üst gövde öne-aşağı
            P[k] = P[k] + np.array([-0.3 * lean[i], 0.15 * lean[i]])
        for k in range(0, 11):                  # baş: yaw ve eğim
            P[k] = P[k] + np.array([yaw[i] * 0.35, pitch[i] * 0.25])
        pts = np.array([P[k] for k in range(33)]) + person["noise"] * rng.standard_normal((33, 2))
        pts = pts + hip[i]
        img = np.empty_like(pts)
        img[:, 0] = (person["x0"] * aspect + pts[:, 0] * person["scale"]) / aspect
        img[:, 1] = person["y0"] + pts[:, 1] * person["scale"]
        hip_x = img[23:25, 0].mean()
        if not (0.0 <= hip_x <= 1.0):          # kadraj dışı: MediaPipe kişiyi bulamaz
            continue
        pose[i, :, :2] = img
        pose[i, :, 2] = 0.0
        pose[i, :, 3] = rng.uniform(0.85, 1.0, 33)
        for hand_arr, w_idx, e_idx, is_act in ((hl, 15, 13, side == 1), (hr, 16, 14, side == -1)):
            if (is_act and hide[i]) or rng.random() < 0.1:     # cepte/montta el görünmez; %10 kayıp
                continue
            o = opn[i] if is_act else 2.0
            h = _hand(P[w_idx] + hip[i], P[e_idx] + hip[i], o) + 0.003 * rng.standard_normal((21, 2))
            hand_arr[i, :, 0] = (person["x0"] * aspect + h[:, 0] * person["scale"]) / aspect
            hand_arr[i, :, 1] = person["y0"] + h[:, 1] * person["scale"]
            hand_arr[i, :, 2] = 0.0
    return {"pose": pose, "hand_left": hl, "hand_right": hr, "t": t.astype(np.float32),
            "width": np.int32(width), "height": np.int32(height), "fps": np.float32(fps)}


def write_dataset(out_dir: str | Path, n_persons: int = 6, reps: int = 2, seed: int = 0,
                  codes: list[str] | None = None) -> list[Path]:
    """kisiNN_KOD_tT.npz dosyaları yazar (gerçek veriyle aynı adlandırma)."""
    from supheli.landmarks import save_sequence

    rng = np.random.default_rng(seed)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for k in range(1, n_persons + 1):
        person = make_person(rng)
        for code in codes or HAREKETLER:
            for r in range(1, reps + 1):
                p = out / f"kisi{k:02d}_{code}_t{r}.npz"
                save_sequence(p, make_clip(code, rng, person))
                paths.append(p)
    return paths

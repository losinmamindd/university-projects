"""
multiwall_model.py - Sansürlü (Tobit) çok duvarlı yol kaybı modeli
BM408 Kablosuz Ağ Teknolojileri - Zehra MENEKŞE

Model (her bant için ayrı):
    RSSI = A(AP, gün) - 10 n log10(d) - Np*Lp - Nk*Lk - Nn*Ln + X_sigma
  A(AP, gün): her erişim noktası ve ölçüm günü için ayrı sabit (bilinmeyen ve RRM ile
              değişen iletim gücünü yutar)
  Np, Nk, Nn: AP-nokta doğrusunun kestiği perde beton, kolon ve normal duvar sayısı
  Algılanamayan AP'ler "RSSI < algılama sınırı" bilgisi olarak modele girer (Tobit).

Kullanım:
    python analiz/multiwall_model.py                       (varsayılan data/ dosyaları)
    python analiz/multiwall_model.py --bootstrap 150 --sinir -92 --cikti sonuclar

Girdiler (data/):
    kat_plani_olcum.csv       harita_olcum.py çıktısı (BSSID'ler anonimleştirilmiş)
    kat_plani_aplar.csv       ap_id, x_px, y_px, bssid_kok[, bssid_kok_2]
    kat_plani_olcek.json      {"px_per_m": ...}
    kat_plani_duvar_turleri.png  kırmızı = betonarme (perde + kolon), mavi = normal duvar
"""

import argparse
import json
import os

import numpy as np
import pandas as pd
from PIL import Image
from scipy import ndimage
from scipy.optimize import minimize
from scipy.stats import norm

H_FARK = 2.0        # AP (tavan) ile ölçüm cihazı arasındaki düşey fark, m (varsayım)
MIN_D = 1.5         # bundan yakın bağlantılar modele alınmaz (yakın alan / tavan)
KOLON_PX_M = 1.2    # betonarme katmanında bu boyuttan küçük kare elemanlar kolon sayılır


def maskeler(yol, ppm):
    a = np.array(Image.open(yol).convert("RGB")).astype(int)
    kirmizi = (abs(a[..., 0] - 192) < 30) & (abs(a[..., 1] - 57) < 30) & (abs(a[..., 2] - 43) < 30)
    mavi = (abs(a[..., 0] - 31) < 30) & (abs(a[..., 1] - 78) < 30) & (abs(a[..., 2] - 156) < 30)
    lab, _ = ndimage.label(kirmizi, structure=np.ones((3, 3)))
    esik = KOLON_PX_M * ppm
    kolon_id = [i + 1 for i, s in enumerate(ndimage.find_objects(lab))
                if max(s[0].stop - s[0].start, s[1].stop - s[1].start) <= esik]
    kolon = np.isin(lab, kolon_id)
    return kirmizi & ~kolon, kolon, mavi


def duvar_say(p, q, masks, bosluk=14, kenar=12):
    """p-q doğrusunun kestiği eleman sayıları (çift çizgili duvarlar birleştirilir)."""
    L = int(np.hypot(q[0] - p[0], q[1] - p[1]))
    if L < 2:
        return [0] * len(masks)
    t = np.linspace(0, 1, L + 1)
    xs = np.round(p[0] + t * (q[0] - p[0])).astype(int)
    ys = np.round(p[1] + t * (q[1] - p[1])).astype(int)
    lab = np.zeros(len(xs), int)
    for i, m in enumerate(masks, 1):
        lab = np.where((lab == 0) & m[ys, xs], i, lab)
    lab[:kenar] = 0
    lab[-kenar:] = 0
    kos, i = [], 0
    while i < len(lab):
        if lab[i]:
            j = i
            while j < len(lab) and lab[j]:
                j += 1
            kos.append([i, j, np.bincount(lab[i:j], minlength=len(masks) + 1)])
            i = j
        else:
            i += 1
    bir = []
    for k in kos:
        if bir and k[0] - bir[-1][1] < bosluk:
            bir[-1][1] = k[1]
            bir[-1][2] = bir[-1][2] + k[2]
        else:
            bir.append(k)
    out = [0] * len(masks)
    for k in bir:
        out[int(np.argmax(k[2][1:]))] += 1
    return out


def baglantilar(olcum, aplar, masks, ppm, bant, sinir):
    d = olcum[olcum["ssid"] == "eduroam"].copy()
    kok2ap = {}
    for r in aplar.itertuples():
        for c in ("bssid_kok", "bssid_kok_2"):
            v = getattr(r, c, "")
            if isinstance(v, str) and v:
                kok2ap[v] = r.ap_id
    d["ap"] = d["bssid"].str[3:-1].map(kok2ap)
    d["gun"] = d["zaman"].astype(str).str[:10]
    d["bandf"] = pd.to_numeric(d["band"], errors="coerce")
    P = d.groupby(["nokta_no", "gun"]).agg(x=("x_px", "first"), y=("y_px", "first")).reset_index()
    obs = d[d["ap"].notna()].groupby(["nokta_no", "gun", "ap", "bandf"])["rssi_dbm"].mean()
    rec = []
    for r in P.itertuples():
        for a in aplar.itertuples():
            d3 = np.hypot(np.hypot(r.x - a.x_px, r.y - a.y_px) / ppm, H_FARK)
            if d3 < MIN_D:
                continue
            Np, Nk, Nn = duvar_say((a.x_px, a.y_px), (r.x, r.y), masks)
            key = (r.nokta_no, r.gun, a.ap_id, bant)
            gor = key in obs.index
            rec.append((r.nokta_no, a.ap_id, r.gun, d3, Np, Nk, Nn,
                        float(obs[key]) if gor else sinir, 0 if gor else 1))
    return pd.DataFrame(rec, columns=["nokta", "ap", "gun", "d", "Np", "Nk", "Nn", "y", "sansur"])


def uydur(s, sinir, kolonlar=("Np", "Nk", "Nn")):
    G = pd.get_dummies(s["ap"] + "_" + s["gun"].astype(str)).astype(float).values
    X = np.c_[-10 * np.log10(s["d"]), -s[list(kolonlar)].values, G]
    y = s["y"].values.copy()
    c = s["sansur"].values == 1
    y[c] = sinir
    b0, *_ = np.linalg.lstsq(X[~c], y[~c], rcond=None)

    def nll(th):
        mu = X @ th[:-1]
        sg = np.exp(th[-1])
        return -(norm.logpdf(y[~c], mu[~c], sg).sum() + norm.logcdf((sinir - mu[c]) / sg).sum())

    r = minimize(nll, np.r_[b0, np.log(7.0)], method="L-BFGS-B")
    return r.x[:1 + len(kolonlar)], float(np.exp(r.x[-1])), float(r.fun)


def main():
    ap = argparse.ArgumentParser(description="Sansürlü çok duvarlı yol kaybı modeli")
    ap.add_argument("--veri", default="data")
    ap.add_argument("--sinir", type=float, default=-92.0, help="algılama sınırı (dBm)")
    ap.add_argument("--bootstrap", type=int, default=0, help="bootstrap tekrar sayısı (örn. 150)")
    ap.add_argument("--cikti", default="sonuclar")
    a = ap.parse_args()
    os.makedirs(a.cikti, exist_ok=True)
    olcum = pd.read_csv(os.path.join(a.veri, "kat_plani_olcum.csv"))
    aplar = pd.read_csv(os.path.join(a.veri, "kat_plani_aplar.csv")).fillna("")
    with open(os.path.join(a.veri, "kat_plani_olcek.json"), encoding="utf-8") as f:
        ppm = float(json.load(f)["px_per_m"])
    masks = maskeler(os.path.join(a.veri, "kat_plani_duvar_turleri.png"), ppm)
    rng = np.random.default_rng(1)
    sonuc = {}
    for bant in (2.4, 5.0):
        s = baglantilar(olcum, aplar, masks, ppm, bant, a.sinir)
        s.to_csv(os.path.join(a.cikti, f"baglantilar_{bant}.csv"), index=False)
        be, sg, f = uydur(s, a.sinir)
        _, _, f2 = uydur(s, a.sinir, ("Np", "Nn"))
        r = dict(n=be[0], L_perde=be[1], L_kolon=be[2], L_normal=be[3], sigma=sg,
                 kolon_LR_chi2=2 * (f2 - f), algilanan=int((s.sansur == 0).sum()),
                 algilanamayan=int((s.sansur == 1).sum()))
        if a.bootstrap:
            pts = s["nokta"].unique()
            bs = np.array([uydur(pd.concat([s[s.nokta == p] for p in rng.choice(pts, len(pts))]),
                                 a.sinir)[0] for _ in range(a.bootstrap)])
            lo, hi = np.percentile(bs, [2.5, 97.5], axis=0)
            for k, i in (("n", 0), ("L_perde", 1), ("L_kolon", 2), ("L_normal", 3)):
                r[k + "_GA95"] = [round(lo[i], 2), round(hi[i], 2)]
        sonuc[f"{bant:g} GHz"] = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()}
        print(f"{bant:g} GHz:", sonuc[f"{bant:g} GHz"])
    with open(os.path.join(a.cikti, "model_sonuclari.json"), "w", encoding="utf-8") as f:
        json.dump(sonuc, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

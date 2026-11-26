"""
isi_haritasi.py  -  harita_olcum.py verisinden kat planı üzerinde Wi-Fi ısı haritası (v2.0)
BM408 Kablosuz Ağ Teknolojileri - Zehra MENEKŞE

Kurulum (bir kere):  pip install numpy scipy matplotlib pillow pandas
Kullanım:
    python isi_haritasi.py kat_plani.png                  (2.4 + 5 GHz, en güçlü AP)
    python isi_haritasi.py kat_plani.png --bant 5
    python isi_haritasi.py kat_plani.png --ap AP1         (yalnızca AP1'in kapsaması)
    python isi_haritasi.py kat_plani.png --tur tekrar     (yalnızca bir tur)
    python isi_haritasi.py kat_plani.png --yontem dogrusal  (eski v1 yöntemi)

Yöntem (v2):
 1) Günler arası düzeltme: Erişim noktaları kanal ve güçlerini günden güne değiştirebiliyor
    (RRM). Bu yüzden her nokta için EN SON ölçüm gününün verisi kullanılır. Yalnızca eski bir
    günde ölçülmüş noktalar, iki günde de ölçülen ortak noktalardan hesaplanan
    (BSSID kökü, bant) başına medyan farkla en son güne taşınır (en az 3 ortak nokta).
 2) Her noktada her BSSID'nin ortalaması alınır, noktadaki en güçlü değer kullanılır.
 3) Yüzey: thin-plate spline ile düzgünleştirilmiş enterpolasyon (ölçüm gürültüsünü izlemez,
    genel eğilimi gösterir). Yalnızca ölçüm noktalarının oluşturduğu alanın içi boyanır.
Not: Enterpolasyon duvarları bilmez; duvar etkisi yalnızca ölçülen değerlerde vardır.

Çıktı: <plan_adı>_isi_<bant>[_ap][_tur]_YYYYMMDD_HHMM.png ve <plan_adı>_isi_katman.png
Bu dosyalar bilgisayarında kalır (kat planı gizli).
"""

import argparse
import json
import os
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from PIL import Image  # noqa: E402
from scipy.interpolate import RBFInterpolator, griddata  # noqa: E402
from scipy.ndimage import gaussian_filter  # noqa: E402
from scipy.spatial import Delaunay  # noqa: E402

MIN_DBM, MAX_DBM = -85, -40   # renk aralığı: programdaki nokta renkleriyle uyumlu
RENK_HARITASI = "RdYlGn"      # kırmızı = zayıf, yeşil = güçlü
YUMUSATMA_RBF = 30.0          # thin-plate spline düzgünleştirme (çapraz doğrulamayla seçildi)
MIN_ORTAK = 3                 # gün düzeltmesi için gereken en az ortak nokta


def bssid_kok(b):
    """Aynı fiziksel AP'nin sanal BSSID'leri ilk bayt ve son hane hariç ortaktır."""
    return str(b)[3:-1]


def _hazirla(df, bant, ap_kok):
    d = df.copy()
    d["gun"] = d["zaman"].astype(str).str[:10]
    d["bandf"] = pd.to_numeric(d["band"], errors="coerce")
    d["kok"] = d["bssid"].map(bssid_kok)
    d["rssi_dbm"] = pd.to_numeric(d["rssi_dbm"], errors="coerce")
    if bant != "hepsi":
        d = d[d["bandf"] == float(bant)]
    if ap_kok:
        d = d[d["kok"] == ap_kok]
    return d.dropna(subset=["rssi_dbm"])


def gun_farklari(d):
    """{(gun, kok, bant): eski günden en son güne eklenecek dB} ve özet bilgi."""
    gunler = sorted(d["gun"].unique())
    if len(gunler) < 2:
        return {}, gunler[-1] if gunler else None
    ref = gunler[-1]
    m = d.groupby(["nokta_no", "kok", "bandf", "gun"])["rssi_dbm"].mean().unstack("gun")
    fark = {}
    for g in gunler[:-1]:
        if g not in m.columns or ref not in m.columns:
            continue
        o = m[[g, ref]].dropna()
        if o.empty:
            continue
        f = (o[ref] - o[g]).groupby(level=["kok", "bandf"]).agg(["median", "count"])
        for (k, b), r in f.iterrows():
            if r["count"] >= MIN_ORTAK:
                fark[(g, k, b)] = float(r["median"])
    return fark, ref


def nokta_tablosu(df, bant="hepsi", ap_kok="", duzelt=True):
    """Her nokta için (x, y, dbm, kaynak). dbm = noktadaki en güçlü BSSID'nin ortalaması.
    duzelt=True: en son gün kullanılır, yalnızca eski günde ölçülen noktalar düzeltilir."""
    d = _hazirla(df, bant, ap_kok)
    if d.empty:
        return pd.DataFrame(columns=["nokta_no", "x_px", "y_px", "dbm", "kaynak"])
    fark, ref = gun_farklari(d) if duzelt else ({}, None)
    satir = []
    for no, s in d.groupby("nokta_no"):
        if duzelt:
            son = s["gun"].max()
            s = s[s["gun"] == son]
            m = s.groupby(["bssid", "kok", "bandf"])["rssi_dbm"].mean()
            if ref is not None and son != ref:
                m = m + np.array([fark.get((son, k, b), 0.0) for _, k, b in m.index])
                kaynak = "duzeltildi"
            else:
                kaynak = "son_gun"
        else:
            m = s.groupby("bssid")["rssi_dbm"].mean()
            kaynak = "ham"
        satir.append(dict(nokta_no=no, x_px=float(s["x_px"].iloc[0]), y_px=float(s["y_px"].iloc[0]),
                          dbm=float(m.max()), kaynak=kaynak))
    return pd.DataFrame(satir)


def _yuzey(pts, W, H, step, yontem, yumusatma, ppm):
    gx, gy = np.mgrid[0:W:step, 0:H:step]
    xy = pts[["x_px", "y_px"]].to_numpy(float)
    z = pts["dbm"].to_numpy(float)
    if yontem == "dogrusal":
        g = griddata(xy, z, (gx, gy), method="linear")
        valid = np.isfinite(g)
        s = yumusatma / step
        num = gaussian_filter(np.nan_to_num(g), s)
        den = gaussian_filter(valid.astype(float), s)
        g = np.divide(num, den, out=np.full_like(num, np.nan), where=den > 0.01)
        return g, valid
    f = RBFInterpolator(xy / ppm, z, kernel="thin_plate_spline", smoothing=YUMUSATMA_RBF)
    q = np.c_[gx.ravel(), gy.ravel()]
    inside = Delaunay(xy).find_simplex(q) >= 0
    g = np.full(len(q), np.nan)
    g[inside] = f(q[inside] / ppm)
    g = np.clip(g, MIN_DBM - 10, MAX_DBM + 10)
    return g.reshape(gx.shape), inside.reshape(gx.shape)


def uret(plan_yolu, bant="hepsi", ap="", tur="", ssid="eduroam", yumusatma=2.0, saydamlik=0.6,
         dpi=150, yontem="duzgun"):
    """Isı haritası PNG'sini üretir; (çıktı_yolu, nokta_sayısı, min_dbm, max_dbm) döndürür."""
    kok = os.path.splitext(plan_yolu)[0]
    df = pd.read_csv(kok + "_olcum.csv")
    df = df[df["ssid"] == ssid]
    df["tur"] = df["tur"].astype(str).str.replace(",", "").str.strip()
    if tur:
        df = df[df["tur"] == tur]
    ap_kok = ap
    apf = kok + "_aplar.csv"
    apl = pd.read_csv(apf) if os.path.exists(apf) else None
    if ap and apl is not None and "bssid_kok" in apl.columns and ap in set(apl["ap_id"]):
        ap_kok = str(apl.loc[apl["ap_id"] == ap, "bssid_kok"].iloc[0])
    pts = nokta_tablosu(df, bant, ap_kok, duzelt=(yontem != "dogrusal"))
    if len(pts) < 4:
        raise ValueError(f"Isı haritası için en az 4 nokta gerekir (bulunan: {len(pts)}).")
    ppm = 30.0
    of = kok + "_olcek.json"
    if os.path.exists(of):
        with open(of, encoding="utf-8") as f:
            ppm = float(json.load(f).get("px_per_m", 30.0))

    plan = Image.open(plan_yolu).convert("RGBA")
    W, H = plan.size
    step = max(2, int(max(W, H) / 900))
    z, valid = _yuzey(pts, W, H, step, yontem, yumusatma, ppm)

    norm = np.clip((z - MIN_DBM) / (MAX_DBM - MIN_DBM), 0, 1)
    rgba = plt.get_cmap(RENK_HARITASI)(np.nan_to_num(norm))
    rgba[..., 3] = np.where(valid & np.isfinite(z), saydamlik, 0)
    over = Image.fromarray((np.transpose(rgba, (1, 0, 2)) * 255).astype(np.uint8), "RGBA")
    over = over.resize((W, H), Image.BILINEAR)
    sonuc = Image.alpha_composite(plan, over)
    over.save(kok + "_isi_katman.png")   # ölçüm programında plan üstüne bindirilen saydam katman

    fig_w = 12
    fig, axh = plt.subplots(figsize=(fig_w, fig_w * H / W + 0.8))
    axh.imshow(sonuc)
    cm = plt.get_cmap(RENK_HARITASI)
    nrm = plt.Normalize(MIN_DBM, MAX_DBM)
    for kay, mk in [("son_gun", "o"), ("ham", "o"), ("duzeltildi", "s")]:
        s = pts[pts["kaynak"] == kay]
        if len(s):
            axh.scatter(s["x_px"], s["y_px"], s=26, c=cm(nrm(s["dbm"])), marker=mk,
                        edgecolors="black", linewidths=0.7, zorder=3)
    if apl is not None and len(apl):
        axh.scatter(apl["x_px"], apl["y_px"], marker="^", s=70, c="#1565c0", edgecolors="white", zorder=4)
        for r in apl.itertuples():
            axh.annotate(r.ap_id, (r.x_px, r.y_px), xytext=(0, -14), textcoords="offset points",
                         ha="center", fontsize=7, color="#1565c0", fontweight="bold")
    axh.set_axis_off()
    sm = plt.cm.ScalarMappable(cmap=RENK_HARITASI, norm=nrm)
    cb = fig.colorbar(sm, ax=axh, fraction=0.03, pad=0.01)
    cb.set_label("RSSI (dBm)")
    ad = "gün düzeltmeli, düzgünleştirilmiş" if yontem != "dogrusal" else "doğrusal (v1)"
    baslik = (f"Wi-Fi sinyal düzeyi · {'2.4 + 5' if bant == 'hepsi' else bant} GHz · "
              f"{'AP ' + ap if ap else 'en güçlü AP'} · {ad}")
    axh.set_title(baslik + (f" · {tur}" if tur else "") + f" · {len(pts)} nokta", fontsize=10)
    if (pts["kaynak"] == "duzeltildi").any():
        axh.text(0.0, -0.02, "■ kare: önceki günün ölçümü, ortak noktalardan hesaplanan günlük farkla düzeltildi",
                 transform=axh.transAxes, fontsize=7, va="top")
    ek = "_" + "".join(c for c in ap if c.isalnum()) if ap else ""  # Windows: ":" olmaz
    ek += f"_{tur}" if tur else ""
    damga = datetime.now().strftime("%Y%m%d_%H%M%S")   # her harita ayrı kaydedilir, eskiler silinmez
    cikti = f"{kok}_isi_{bant.replace('.', '')}{ek}_{damga}.png"
    fig.savefig(cikti, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return cikti, len(pts), float(pts["dbm"].min()), float(pts["dbm"].max())


def main():
    ap = argparse.ArgumentParser(description="Kat planı üzerinde Wi-Fi ısı haritası")
    ap.add_argument("plan", help="Kat planı PNG")
    ap.add_argument("--bant", default="hepsi", choices=["2.4", "5", "hepsi"])
    ap.add_argument("--ap", default="", help="AP adı (aplar.csv'de bssid_kok varsa) ya da BSSID kökü")
    ap.add_argument("--tur", default="", help="Yalnızca bu tur (örn. tekrar)")
    ap.add_argument("--ssid", default="eduroam", help="Kullanılacak SSID (varsayılan eduroam)")
    ap.add_argument("--yontem", default="duzgun", choices=["duzgun", "dogrusal"])
    ap.add_argument("--yumusatma", type=float, default=2.0, help="yalnızca doğrusal yöntemde")
    ap.add_argument("--saydamlik", type=float, default=0.6)
    a = ap.parse_args()
    try:
        cikti, n, lo, hi = uret(a.plan, a.bant, a.ap, a.tur, a.ssid, a.yumusatma, a.saydamlik,
                                yontem=a.yontem)
    except ValueError as e:
        raise SystemExit(str(e))
    print(f"[OK] {cikti}  ({n} nokta, {lo:.0f} … {hi:.0f} dBm)")
    print(f"[KATMAN] {os.path.splitext(a.plan)[0]}_isi_katman.png")


if __name__ == "__main__":
    main()

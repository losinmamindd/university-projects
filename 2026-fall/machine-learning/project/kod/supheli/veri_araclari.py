"""Veri klasörü yardımcıları: telefondan gelen videoları adlandırma, hazır seti
projenin adlandırma kuralına uydurma ve gönderilecek küçük paketi hazırlama.

Hepsi internetsiz çalışır; MediaPipe gerektirmez.

Klasör düzeni (VERI adı değişince her şey ona göre çalışır):

    veri/<VERI>/videolar/     -> ham videolar (bilgisayarında kalır, gönderilmez)
    veri/<VERI>/iskeletler/   -> .npz iskelet dosyaları (küçük, gönderilebilir)
    sonuclar/<VERI>/          -> tablolar, şekiller, rapor parçaları

VERI = "kendi"       : kendi çekimin (FİNAL)
VERI = "hazir_mnnit" : geçici hazır-set taban çizgisi (baseline), finalde kullanılmaz
"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from .dataset import NAME_RE

VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".m4v", ".3gp"}

# Minimal çekim protokolü: 4 normal + 4 şüpheli, blok sırası (önce N1'in 5 tekrarı, sonra N2 ...)
CEKIM_SIRASI = ["N1", "N2", "N3", "N4", "S1", "S2", "S3", "S4"]
TEKRAR = 5


def veri_klasorleri(proje: str | Path, veri: str) -> dict[str, Path]:
    """VERI adına göre klasör yollarını döndürür (yoksa oluşturur)."""
    proje = Path(proje)
    d = {
        "videolar": proje / "veri" / veri / "videolar",
        "iskeletler": proje / "veri" / veri / "iskeletler",
        "sonuclar": proje / "sonuclar" / veri,
        "modeller": proje / "models",
    }
    for p in d.values():
        p.mkdir(parents=True, exist_ok=True)
    return d


def _videolar(klasor: str | Path) -> list[Path]:
    return [p for p in Path(klasor).iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXT]


# ---------------------------------------------------------------------------
# 1) Telefondan gelen videoları kurala göre adlandırma
# ---------------------------------------------------------------------------
def adlandir_plan(klasor: str | Path, kisi: int, sira: list[str] | None = None,
                  tekrar: int = TEKRAR, siralama: str = "ad") -> pd.DataFrame:
    """Bir kişinin klasöründeki videoları çekim sırasına göre yeni adlarla eşler.

    Telefonlar dosyayı çekim zamanıyla adlandırır (ör. VID_20261215_141502.mp4); bu yüzden
    ada göre sıralamak çekim sırasını verir. siralama="zaman" dosya değiştirilme zamanını kullanır.
    Video sayısı (hareket sayısı x tekrar) değilse hata verir: eksik ya da fazla çekim var demektir.
    """
    sira = sira or CEKIM_SIRASI
    vids = _videolar(klasor)
    key = (lambda p: p.stat().st_mtime) if siralama == "zaman" else (lambda p: p.name)
    vids.sort(key=key)
    beklenen = len(sira) * tekrar
    if len(vids) != beklenen:
        raise ValueError(f"{klasor}: {len(vids)} video var, {beklenen} bekleniyordu "
                         f"({len(sira)} hareket x {tekrar} tekrar). Bozuk çekimleri sil, eksikleri tamamla.")
    rows = []
    i = 0
    for kod in sira:
        for t in range(1, tekrar + 1):
            v = vids[i]
            rows.append({"eski": v.name, "yeni": f"kisi{kisi:02d}_{kod}_t{t}{v.suffix.lower()}"})
            i += 1
    return pd.DataFrame(rows)


def adlandir_uygula(klasor: str | Path, plan: pd.DataFrame) -> None:
    """Planı uygular ve geri almak için adlandirma_kaydi.csv yazar."""
    klasor = Path(klasor)
    for r in plan.itertuples():
        if (klasor / r.yeni).exists() and r.eski != r.yeni:
            raise FileExistsError(f"{r.yeni} zaten var; işlem yapılmadı.")
    for r in plan.itertuples():
        (klasor / r.eski).rename(klasor / r.yeni)
    kayit = klasor / "adlandirma_kaydi.csv"
    plan.to_csv(kayit, index=False, mode="a", header=not kayit.exists())


# ---------------------------------------------------------------------------
# 2) Hazır seti (geçici baseline) projenin adlandırmasına uydurma
# ---------------------------------------------------------------------------
def hazir_set_hazirla(normal_dir: str | Path, supheli_dir: str | Path, hedef: str | Path,
                      n_grup: int = 5, seed: int = 42, kopyala: bool = False) -> pd.DataFrame:
    """Normal / hırsızlık klasörlerindeki videoları kisiGG_N0_tI / kisiGG_S0_tI adlarıyla hedefe koyar.

    Hazır sette kişi kimliği yoktur. Bu yüzden klipler her sınıftan dengeli olacak şekilde rastgele
    n_grup "sahte kişi" grubuna bölünür; değerlendirme LOSO değil, gruplu k-katlı çapraz doğrulama olur.
    Aynı oyuncu birden çok grupta bulunabilir; bu, başarıyı olduğundan yüksek gösterebilir (raporda yazılır).
    Hareket kodu N0/S0'dır (alt hareket bilinmiyor). Eşleşme eslesme.csv dosyasına yazılır.
    """
    rng = np.random.default_rng(seed)
    hedef = Path(hedef)
    hedef.mkdir(parents=True, exist_ok=True)
    rows = []
    for kod, kaynak in (("N0", normal_dir), ("S0", supheli_dir)):
        vids = sorted(_videolar(kaynak), key=lambda p: p.name)
        if not vids:
            raise FileNotFoundError(f"{kaynak} içinde video yok.")
        idx = rng.permutation(len(vids))
        sayac: dict[int, int] = {}
        for j, k in enumerate(idx):
            g = j % n_grup + 1
            sayac[g] = sayac.get(g, 0) + 1
            v = vids[k]
            yeni = hedef / f"kisi{g:02d}_{kod}_t{sayac[g]}{v.suffix.lower()}"
            if yeni.exists() or yeni.is_symlink():
                yeni.unlink()
            if kopyala:
                shutil.copy2(v, yeni)
            else:
                try:
                    yeni.symlink_to(v.resolve())
                except OSError:            # Windows'ta sembolik bağ izni yoksa kopyala
                    shutil.copy2(v, yeni)
            rows.append({"kaynak": str(v), "yeni": yeni.name, "grup": g, "sinif": kod})
    tablo = pd.DataFrame(rows)
    tablo.to_csv(hedef / "eslesme.csv", index=False)
    return tablo


# ---------------------------------------------------------------------------
# 3) Gönderilecek küçük paket
# ---------------------------------------------------------------------------
def paket_yap(iskelet_dir: str | Path, ek_dosyalar: list[str | Path], cikti_zip: str | Path) -> Path:
    """iskeletler/*.npz + CSV'leri tek zip yapar (videolar GİRMEZ). Boyutu MB olarak yazdırır."""
    iskelet_dir = Path(iskelet_dir)
    cikti_zip = Path(cikti_zip)
    npzler = sorted(p for p in iskelet_dir.glob("*.npz") if NAME_RE.match(p.stem))
    if not npzler:
        raise FileNotFoundError(f"{iskelet_dir} içinde kurala uygun .npz yok.")
    with zipfile.ZipFile(cikti_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for p in npzler:
            z.write(p, f"iskeletler/{p.name}")
        for e in ek_dosyalar:
            e = Path(e)
            if e.exists():
                z.write(e, e.name)
    print(f"Paket: {cikti_zip}  ({cikti_zip.stat().st_size / 1e6:.1f} MB, {len(npzler)} klip)")
    return cikti_zip


def paket_ac(zip_yolu: str | Path, iskelet_dir: str | Path) -> int:
    """Gelen paketi iskeletler/ klasörüne açar; kaç .npz açıldığını döndürür."""
    iskelet_dir = Path(iskelet_dir)
    iskelet_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    with zipfile.ZipFile(zip_yolu) as z:
        for ad in z.namelist():
            if ad.startswith("iskeletler/") and ad.endswith(".npz") and "/" not in ad[len("iskeletler/"):]:
                hedef = iskelet_dir / Path(ad).name
                with z.open(ad) as kaynak, open(hedef, "wb") as f:
                    shutil.copyfileobj(kaynak, f)
                n += 1
    return n

"""
harita_olcum.py  -  Kat planı üzerinde tıklayarak Wi-Fi ölçümü (v1.14)
BM408 Kablosuz Ağ Teknolojileri - Zehra MENEKŞE

Kullanım:
    python harita_olcum.py               (açılışta kat planı PNG'sini seçtirir)
    python harita_olcum.py kat_plani.png

v1.14: nokta yazısı "#91" biçiminde (dBm ile karışmasın); "Nokta yazısı: dBm" seçeneği.
v1.13: nokta renkleri ısı haritasıyla aynı (en son gün + günlük düzeltme); aynı yere
  tıklayınca Evet/Hayır/İptal; tur/etiket kutularındaki virgüller temizlenir.

Çalışma mantığı:
  * Kat planı ekranda açılır. "Ölçüm" modunda durduğun yere tıklarsın.
  * Program o noktada N kez tarar (wifi_survey.py'deki tarama fonksiyonları),
    yalnızca eduroam yayınlarını kaydeder (eduroam-destek vb. kaydedilmez).
  * Her satır: zaman, tur, nokta_no, etiket, x_px, y_px, not, tarama, ssid,
    bssid, freq_mhz, channel, band, phy, rssi_dbm, taze
    -> <plan_adı>_olcum.csv   (koordinatlar PNG pikseli, sol üst köşe = 0,0)
  * "AP işaretle" modu: AP'nin yerine tıkla, adını yaz -> <plan_adı>_aplar.csv
  * Sağdaki tablo NetSpot gibi tüm yayınları gösterir (SSID, BSSID, bant, kanal, MHz, dBm).
    "Canlı tarama" işaretlenirse birkaç saniyede bir yenilenir (kaydedilmez).
    AP sütunu, REF_APx etiketli ölçümlerden otomatik eşleşir.
  * Etiket boşken bir AP işaretinin ~1 m yakınına tıklarsan etiket otomatik o AP olur.
  * Var olan bir noktanın 1 m yakınına tıklarsan yeni nokta açılmaz; "aynı noktaya ölçüm
    eklensin mi?" diye sorar. Farenin imlecini bir dairenin üstüne getirince kaç ölçüm olduğu görünür.
  * Üstteki renkli bant ne olduğunu söyler: ÖLÇÜLÜYOR (turuncu) / ÖLÇÜM BİTTİ (yeşil, sesli).
  * "Isı haritası göster" düğmesi haritayı planın üstüne saydam katman olarak bindirir; fareyle
    noktaların üstüne gelince değerler görünür. Tekrar basınca gizlenir (isi_haritasi.py gerekir).
  * "Sil" modu: hangi noktaya / AP'ye tıklarsan onu siler (onay sorar).
    Ya da herhangi bir modda noktaya SAĞ TIKLA -> bilgi + "sil".
  * "Ölçek" modu: planda uzunluğunu bildiğin iki noktaya tıkla, gerçek
    uzunluğu (m) yaz -> <plan_adı>_olcek.json  (piksel -> metre dönüşümü)

Kurallar: Wi-Fi AÇIK ama hiçbir ağa BAĞLI DEĞİL olmalı. Kişisel ağlar kaydedilmez.
Kat planı dosyası bilgisayarından çıkmaz; program internete hiçbir şey göndermez.
"""

import csv
import ctypes
import json
import re
import os
import statistics
import sys
import threading
import tkinter as tk
from collections import defaultdict
from ctypes import wintypes
from datetime import datetime
from tkinter import filedialog, messagebox, simpledialog, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wifi_survey as ws  # noqa: E402  (aynı klasörde olmalı)

FIELDS = ["zaman", "tur", "nokta_no", "etiket", "x_px", "y_px", "not", "tarama", "ssid",
          "bssid", "freq_mhz", "channel", "band", "phy", "rssi_dbm", "taze"]
AP_FIELDS = ["ap_id", "x_px", "y_px", "not"]
ZOOMS = [0.25, 1 / 3, 0.5, 1.0, 2.0]
BIRLESME_M = 1.0            # iki ayrı nokta arası en az 1 m (daireler kesişmesin)
SSID_FILTRE = {"eduroam"}   # Bilgi İşlem isteği: eduroam-destek ve diğerleri kaydedilmez


def temiz(metin, kimlik=False):
    """Kutulara yanlışlıkla girilen virgül/boşlukları temizler (CSV ve analiz için).
    kimlik=True: tur ve etiket için yalnızca harf, rakam, _ ve - bırakılır."""
    metin = str(metin).replace(",", " ").replace(";", " ").strip()
    if kimlik:
        metin = re.sub(r"[^\w\-]+", "_", metin).strip("_")
    return metin


def renk(dbm):
    """En güçlü sinyale göre nokta rengi."""
    if dbm is None:
        return "#888888"
    if dbm >= -55:
        return "#1a9850"   # çok iyi
    if dbm >= -65:
        return "#91cf60"   # iyi
    if dbm >= -72:
        return "#fee08b"   # orta
    if dbm >= -80:
        return "#fc8d59"   # zayıf
    return "#d73027"       # çok zayıf


class WlanTarayici:
    """wifi_survey.py fonksiyonlarını hata yakalayarak saran küçük sınıf."""

    def olc(self, n_scan, wait_s, ilerleme):
        neg, handle = wintypes.DWORD(), wintypes.HANDLE()
        try:
            ws.check(ws.wlanapi.WlanOpenHandle(2, None, ctypes.byref(neg), ctypes.byref(handle)),
                     "WlanOpenHandle")
            guid, _desc, state = ws.get_interface(handle)
            if state == ws.WLAN_STATE_CONNECTED:
                raise RuntimeError("Laptop bir Wi-Fi ağına BAĞLI.\n"
                                   "Wi-Fi simgesinden 'Bağlantıyı kes' deyip tekrar dene.")
            onceki, satirlar = {}, []
            for k in range(1, n_scan + 1):
                ts = datetime.now().isoformat(timespec="seconds")
                for r in ws.scan_once(handle, guid, wait_s):
                    if r["ssid"] not in SSID_FILTRE:
                        continue  # yalnızca eduroam (gizlilik + aynı radyonun kopyaları elenir)
                    r["taze"] = int(onceki.get(r["bssid"]) != r["host_ts"])
                    onceki[r["bssid"]] = r["host_ts"]
                    r["zaman"], r["tarama"] = ts, k
                    satirlar.append(r)
                ilerleme(k, n_scan)
            return satirlar
        except SystemExit as e:  # ws.check() hata durumunda sys.exit çağırır
            msg = str(e)
            if "2150899714" in msg:
                msg = "Wi-Fi kapalı görünüyor (radyo kapalı). Wi-Fi'ı aç ama bağlanma."
            raise RuntimeError(msg)
        finally:
            if handle:
                ws.wlanapi.WlanCloseHandle(handle, None)


class Uygulama:
    def __init__(self, root, plan_yolu, tarayici=None):
        self.root, self.plan_yolu = root, plan_yolu
        self.tarayici = tarayici or WlanTarayici()
        kok = os.path.splitext(plan_yolu)[0]
        self.csv_yolu, self.ap_yolu, self.olcek_yolu = (kok + "_olcum.csv", kok + "_aplar.csv",
                                                        kok + "_olcek.json")
        self.orj = tk.PhotoImage(file=plan_yolu)
        self.zoom_i, self.mesgul = 2, False
        self.kilit = threading.Lock()      # canlı tarama ile ölçüm aynı anda kartı kullanmasın
        self.noktalar = {}      # nokta_no -> dict(x, y, etiket, tur, best)
        self.aplar = {}         # ap_id -> (x, y)
        self.olcek, self.olcek_tik = None, []
        self.katman_orj, self.katman_acik = None, False   # ısı haritası katmanı
        root.title(f"Wi-Fi Harita Ölçümü - {os.path.basename(plan_yolu)}")
        self._arayuz()
        self._yukle()
        self._durum_yaz()   # v1.12: yükleme sonrası durum satırını güncelle
        self._ciz()

    # ---------------- arayüz ----------------
    def _arayuz(self):
        sol = ttk.Frame(self.root)
        sol.pack(side="left", fill="both", expand=True)
        self.cv = tk.Canvas(sol, bg="#ffffff", cursor="crosshair")
        hs = ttk.Scrollbar(sol, orient="horizontal", command=self.cv.xview)
        vs = ttk.Scrollbar(sol, orient="vertical", command=self.cv.yview)
        self.cv.configure(xscrollcommand=hs.set, yscrollcommand=vs.set)
        vs.pack(side="right", fill="y")
        hs.pack(side="bottom", fill="x")
        self.cv.pack(side="left", fill="both", expand=True)
        self.cv.bind("<Button-1>", self._tik)
        self.cv.bind("<Button-3>", self._sag_tik)      # sağ tık: noktayı / AP'yi sil
        self.cv.bind("<Motion>", self._uzerinde)       # fare noktanın üstündeyken bilgi
        self.cv.bind("<Leave>", lambda e: self.cv.delete("ipucu"))
        self.cv.bind("<MouseWheel>", lambda e: self._tekerlek(e, "y"))
        self.cv.bind("<Shift-MouseWheel>", lambda e: self._tekerlek(e, "x"))
        self.cv.bind("<Control-MouseWheel>", self._zoom_tekerlek)

        sag = ttk.Frame(self.root, padding=8)
        sag.pack(side="right", fill="y")
        self.bant_lbl = tk.Label(sag, text="HAZIR · ölçmek için planda durduğun yere tıkla",
                                 bg="#e3f2fd", fg="#0d47a1", font=("Segoe UI", 11, "bold"),
                                 wraplength=330, justify="left", padx=8, pady=6)
        self.bant_lbl.pack(fill="x", pady=(0, 6))
        self.mod = tk.StringVar(value="olcum")
        ttk.Label(sag, text="Mod", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        for metin, deger in [("Ölçüm", "olcum"), ("AP işaretle", "ap"), ("Ölçek (2 nokta)", "olcek"),
                             ("Sil (noktaya / AP'ye tıkla)", "sil")]:
            ttk.Radiobutton(sag, text=metin, value=deger, variable=self.mod,
                            command=lambda: self.olcek_tik.clear()).pack(anchor="w")
        ttk.Separator(sag).pack(fill="x", pady=6)

        def alan(etiket, var, gen=16):
            ttk.Label(sag, text=etiket).pack(anchor="w")
            ttk.Entry(sag, textvariable=var, width=gen).pack(anchor="w", pady=(0, 4))

        self.tur = tk.StringVar(value="tur1")
        self.etiket = tk.StringVar()
        self.notv = tk.StringVar()
        self.n_scan = tk.IntVar(value=3)
        alan("Tur", self.tur)
        alan("Etiket (isteğe bağlı, örn. P1_ON)", self.etiket)
        alan("Not (örn. kapı açık)", self.notv, 24)
        ttk.Label(sag, text="Tarama sayısı").pack(anchor="w")
        ttk.Spinbox(sag, from_=1, to=10, textvariable=self.n_scan, width=5).pack(anchor="w")
        ttk.Separator(sag).pack(fill="x", pady=6)

        zf = ttk.Frame(sag)
        zf.pack(anchor="w")
        ttk.Button(zf, text="−", width=3, command=lambda: self._zoom(-1)).pack(side="left")
        ttk.Button(zf, text="+", width=3, command=lambda: self._zoom(+1)).pack(side="left")
        self.zoom_lbl = ttk.Label(zf, text="")
        self.zoom_lbl.pack(side="left", padx=6)
        ttk.Button(sag, text="Son ölçümü geri al", command=self._geri_al).pack(anchor="w", pady=4)
        hf = ttk.Frame(sag)
        hf.pack(anchor="w", pady=(2, 0))
        self.bant = tk.StringVar(value="hepsi")
        self.isi_btn = ttk.Button(hf, text="Isı haritası göster", command=self._isi_dugme)
        self.isi_btn.pack(side="left")
        ttk.Combobox(hf, textvariable=self.bant, values=["hepsi", "2.4", "5"], width=6,
                     state="readonly").pack(side="left", padx=4)
        ttk.Label(hf, text="GHz").pack(side="left")
        ttk.Separator(sag).pack(fill="x", pady=6)

        self.durum = ttk.Label(sag, text="", wraplength=230, foreground="#0b5394")
        self.durum.pack(anchor="w")
        bas = ttk.Frame(sag)
        bas.pack(anchor="w", fill="x", pady=(8, 0))
        self.tablo_baslik = ttk.Label(bas, text="Son ölçüm:")
        self.tablo_baslik.pack(side="left")
        self.canli = tk.BooleanVar(value=False)
        ttk.Checkbutton(bas, text="Canlı tarama", variable=self.canli,
                        command=self._canli_degisti).pack(side="right")
        kol = [("ap", "AP", 42), ("ssid", "SSID", 92), ("bssid", "BSSID (MAC)", 140),
               ("bant", "Bant", 38), ("kanal", "Kanal", 46), ("dbm", "dBm", 56)]
        self.tablo = ttk.Treeview(sag, columns=[k for k, _, _ in kol], show="headings", height=12)
        for k, t, w in kol:
            self.tablo.heading(k, text=t)
            self.tablo.column(k, width=w, anchor="w", stretch=False)
        self.tablo.pack(anchor="w")
        yf = ttk.Frame(sag)
        yf.pack(anchor="w", pady=(8, 0))
        ttk.Label(yf, text="Nokta yazısı:").pack(side="left")
        self.yazi_modu = tk.StringVar(value="numara")
        cb = ttk.Combobox(yf, textvariable=self.yazi_modu, values=["numara", "dBm"], width=8,
                          state="readonly")
        cb.pack(side="left", padx=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self._ciz())
        lej = ttk.Frame(sag)
        lej.pack(anchor="w", pady=8)
        for d, t in [(-50, "≥ −55"), (-60, "−65"), (-70, "−72"), (-78, "−80"), (-90, "< −80")]:
            tk.Label(lej, text="  ", bg=renk(d)).pack(side="left")
            ttk.Label(lej, text=t + "  ").pack(side="left")
        self._durum_yaz()

    def _bant(self, metin, tur="hazir"):
        renkler = {"hazir": ("#e3f2fd", "#0d47a1"), "olcuyor": ("#fff3e0", "#e65100"),
                   "bitti": ("#e8f5e9", "#1b5e20"), "hata": ("#ffebee", "#b71c1c")}
        bg, fg = renkler[tur]
        self.bant_lbl.config(text=metin, bg=bg, fg=fg)

    def _durum_yaz(self, ek=""):
        o = f"Ölçek: {self.olcek['px_per_m']:.1f} px/m" if self.olcek else "Ölçek: yok (Ölçek modu)"
        self.durum.config(text=f"{len(self.noktalar)} nokta · {len(self.aplar)} AP\n{o}\n"
                               f"Kayıt: {os.path.basename(self.csv_yolu)}\n{ek}")

    # ---------------- dosyalar ----------------
    def _yukle(self):
        if os.path.exists(self.csv_yolu):
            with open(self.csv_yolu, encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            if rows and list(rows[0].keys()) != FIELDS:
                messagebox.showerror("Dosya biçimi", f"{self.csv_yolu} başka bir biçimde. "
                                                     "Adını değiştirip programı tekrar aç.")
                self.root.destroy()
                return
            rows = self._cakisanlari_birlestir(rows)
            self._noktalari_kur(rows)
        if os.path.exists(self.ap_yolu):
            with open(self.ap_yolu, encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    self.aplar[r["ap_id"]] = (float(r["x_px"]), float(r["y_px"]))
        if os.path.exists(self.olcek_yolu):
            with open(self.olcek_yolu, encoding="utf-8") as f:
                self.olcek = json.load(f)

    def _ppm(self):
        return self.olcek["px_per_m"] if self.olcek else 30.0

    def _noktalari_kur(self, rows):
        self.noktalar = {}
        grup = defaultdict(list)
        for r in rows:
            grup[int(r["nokta_no"])].append(r)
        for no, rs in grup.items():
            et = next((r["etiket"] for r in rs if r["etiket"]), "")
            son = max(str(r["zaman"])[:10] for r in rs)          # en son ölçüm günü
            rs_son = [r for r in rs if str(r["zaman"])[:10] == son]
            self.noktalar[no] = dict(x=float(rs[0]["x_px"]), y=float(rs[0]["y_px"]), etiket=et,
                                     tur=rs[0]["tur"], best=self._en_guclu(rs_son),
                                     n=self._olcum_sayisi(rs))
        # Nokta renkleri ısı haritasıyla aynı yöntemle: en son gün + eski günlerin günlük farkla
        # düzeltilmesi (AP'ler kanal/güç değiştirebiliyor). pandas yoksa ham değer kalır.
        try:
            import pandas as pd
            from isi_haritasi import nokta_tablosu
            df = pd.DataFrame(rows)
            t = nokta_tablosu(df[df["ssid"] == "eduroam"])
            for r in t.itertuples():
                k = int(r.nokta_no)
                if k in self.noktalar:
                    self.noktalar[k]["best"] = float(r.dbm)
                    self.noktalar[k]["duzeltildi"] = r.kaynak == "duzeltildi"
        except Exception:  # noqa: BLE001
            pass

    @staticmethod
    def _olcum_sayisi(rows):
        """Bir noktadaki ölçüm sayısı = 1. taramaların farklı zaman damgası sayısı."""
        return max(1, len({r["zaman"] for r in rows if str(r["tarama"]) == "1"}))

    def _cakisanlari_birlestir(self, rows):
        """1 m'den yakın noktaları tek noktada toplar (eski dosyalar için, bir kerelik)."""
        if os.path.exists(self.olcek_yolu):
            with open(self.olcek_yolu, encoding="utf-8") as f:
                self.olcek = json.load(f)
        esik = BIRLESME_M * self._ppm()
        merkez, eslesme = {}, {}
        for r in rows:
            no = int(r["nokta_no"])
            if no in eslesme or no in merkez:
                continue
            x, y = float(r["x_px"]), float(r["y_px"])
            hedef = next((m for m, (mx, my) in merkez.items()
                          if ((x - mx) ** 2 + (y - my) ** 2) ** 0.5 < esik), None)
            if hedef is None:
                merkez[no] = (x, y)
            else:
                eslesme[no] = hedef
        if not eslesme:
            return rows
        import shutil
        shutil.copy(self.csv_yolu, os.path.splitext(self.csv_yolu)[0] + "_birlesme_oncesi.csv")
        for r in rows:
            no = int(r["nokta_no"])
            if no in eslesme:
                h = eslesme[no]
                r["nokta_no"], r["x_px"], r["y_px"] = str(h), f"{merkez[h][0]:.1f}", f"{merkez[h][1]:.1f}"
        with open(self.csv_yolu, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)
        self.root.after(300, lambda: messagebox.showinfo(
            "Noktalar birleştirildi",
            f"Üst üste binen {len(eslesme)} nokta, yakınındaki noktayla tek dairede birleştirildi "
            "(ölçümler silinmedi). Eski hâli: ..._birlesme_oncesi.csv"))
        return rows

    @staticmethod
    def _en_guclu(rows):
        by = defaultdict(list)
        for r in rows:
            by[r["bssid"]].append(float(r["rssi_dbm"]))
        return max((statistics.mean(v) for v in by.values()), default=None)

    def _csv_ekle(self, rows):
        yeni = not os.path.exists(self.csv_yolu)
        with open(self.csv_yolu, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            if yeni:
                w.writeheader()
            w.writerows(rows)

    # ---------------- çizim ----------------
    def _s(self):
        return ZOOMS[self.zoom_i]

    def _ciz(self):
        z = self._s()
        if z >= 1:
            self.img = self.orj.zoom(int(z))
        else:
            self.img = self.orj.subsample(int(round(1 / z)))
        self.cv.delete("all")
        self.cv.create_image(0, 0, image=self.img, anchor="nw")
        if self.katman_acik and self.katman_orj is not None:
            self.kimg = (self.katman_orj.zoom(int(z)) if z >= 1
                         else self.katman_orj.subsample(int(round(1 / z))))
            self.cv.create_image(0, 0, image=self.kimg, anchor="nw")
        self.cv.configure(scrollregion=(0, 0, self.img.width(), self.img.height()))
        self.zoom_lbl.config(text=f"{z:.2f}x")
        if self.olcek:
            (x1, y1), (x2, y2) = self.olcek["p1"], self.olcek["p2"]
            self.cv.create_line(x1 * z, y1 * z, x2 * z, y2 * z, fill="#7b1fa2", width=2, dash=(4, 3))
        for ap, (x, y) in self.aplar.items():
            self._ap_ciz(ap, x, y)
        for no, p in self.noktalar.items():
            self._nokta_ciz(no, p)

    def _nokta_ciz(self, no, p):
        z, r = self._s(), 7
        x, y = p["x"] * z, p["y"] * z
        self.cv.create_oval(x - r, y - r, x + r, y + r, fill=renk(p["best"]), outline="black",
                            tags=(f"n{no}",))
        # Nokta numarası "#91" biçiminde yazılır ki dBm değeriyle karıştırılmasın (v1.14).
        if getattr(self, "yazi_modu", None) is not None and self.yazi_modu.get() == "dBm":
            yazi = f"{p['best']:.0f} dBm" if p.get("best") is not None else f"#{no}"
        else:
            yazi = p["etiket"] or f"#{no}"
        self.cv.create_text(x + 9, y - 9, text=yazi, anchor="w",
                            font=("Segoe UI", 9, "bold" if p["etiket"] else "normal"),
                            fill="#000000" if p["etiket"] else "#444444", tags=(f"n{no}",))

    def _ap_ciz(self, ap, x, y):
        z = self._s()
        x, y = x * z, y * z
        self.cv.create_polygon(x, y - 10, x - 9, y + 7, x + 9, y + 7, fill="#1565c0", outline="white")
        self.cv.create_text(x, y + 16, text=ap, fill="#1565c0", font=("Segoe UI", 9, "bold"))

    def _uzerinde(self, e):
        self.cv.delete("ipucu")
        sx, sy = self.cv.canvasx(e.x), self.cv.canvasy(e.y)
        bul = self._en_yakin(sx, sy)
        if not bul:
            return
        _, tur, kim = bul
        if tur == "nokta":
            p = self.noktalar[kim]
            metin = (f"Nokta {kim}" + (f" ({p['etiket']})" if p["etiket"] else "")
                     + f"\n{p['n']} ölçüm · en güçlü {p['best']:.0f} dBm"
                     + ("\n(önceki gün, günlük farkla düzeltildi)" if p.get("duzeltildi") else ""))
        else:
            metin = kim
        t = self.cv.create_text(sx + 14, sy + 14, text=metin, anchor="nw",
                                font=("Segoe UI", 9), tags=("ipucu",))
        x1, y1, x2, y2 = self.cv.bbox(t)
        r = self.cv.create_rectangle(x1 - 4, y1 - 3, x2 + 4, y2 + 3, fill="#fffde7",
                                     outline="#9e9e9e", tags=("ipucu",))
        self.cv.tag_raise(t, r)

    def _zoom(self, d):
        self.zoom_i = max(0, min(len(ZOOMS) - 1, self.zoom_i + d))
        self._ciz()

    def _zoom_tekerlek(self, e):
        self._zoom(1 if e.delta > 0 else -1)

    def _tekerlek(self, e, eksen):
        adim = -1 if e.delta > 0 else 1
        (self.cv.yview_scroll if eksen == "y" else self.cv.xview_scroll)(adim * 3, "units")

    # ---------------- tıklama ----------------
    def _tik(self, e):
        if self.mesgul:
            return
        z = self._s()
        x, y = self.cv.canvasx(e.x) / z, self.cv.canvasy(e.y) / z
        if not (0 <= x < self.orj.width() and 0 <= y < self.orj.height()):
            return
        m = self.mod.get()
        if m == "sil":
            bul = self._en_yakin(self.cv.canvasx(e.x), self.cv.canvasy(e.y))
            if not bul:
                self._durum_yaz("Silmek için bir noktanın ya da AP'nin üstüne tıkla.")
            elif bul[1] == "nokta":
                self._nokta_sil(bul[2])
            else:
                self._ap_sil(bul[2])
            return
        if m == "ap":
            self._ap_ekle(x, y)
        elif m == "olcek":
            self._olcek_tik(x, y)
        else:
            self._olc(x, y)

    def _ap_ekle(self, x, y):
        ad = simpledialog.askstring("AP işaretle", "AP adı (örn. AP1):", parent=self.root)
        if not ad:
            return
        ad = ad.strip()
        self.aplar[ad] = (x, y)
        with open(self.ap_yolu, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=AP_FIELDS)
            w.writeheader()
            for k, (ax, ay) in self.aplar.items():
                w.writerow({"ap_id": k, "x_px": f"{ax:.1f}", "y_px": f"{ay:.1f}", "not": ""})
        self._ciz()
        self._durum_yaz(f"{ad} kaydedildi.")

    def _olcek_tik(self, x, y):
        self.olcek_tik.append((x, y))
        z = self._s()
        self.cv.create_oval(x * z - 4, y * z - 4, x * z + 4, y * z + 4, fill="#7b1fa2")
        if len(self.olcek_tik) < 2:
            self._durum_yaz("Ölçek: ikinci noktaya tıkla.")
            return
        (x1, y1), (x2, y2) = self.olcek_tik
        self.olcek_tik = []
        m = simpledialog.askfloat("Ölçek", "Bu iki nokta arası gerçek uzunluk (metre):",
                                  parent=self.root, minvalue=0.1)
        if not m:
            self._ciz()
            return
        px = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        self.olcek = {"px_per_m": px / m, "p1": [x1, y1], "p2": [x2, y2], "metre": m}
        with open(self.olcek_yolu, "w", encoding="utf-8") as f:
            json.dump(self.olcek, f, indent=2)
        self._ciz()
        self._durum_yaz(f"Ölçek kaydedildi: {px / m:.1f} piksel = 1 m")

    def _olc(self, x, y):
        esik = BIRLESME_M * self._ppm()
        yakin = min(((((p["x"] - x) ** 2 + (p["y"] - y) ** 2) ** 0.5, k)
                     for k, p in self.noktalar.items()), default=None)
        mevcut = None
        if yakin and yakin[0] < esik:
            mevcut = yakin[1]
            p = self.noktalar[mevcut]
            ad = f"Nokta {mevcut}" + (f" ({p['etiket']})" if p["etiket"] else "")
            cevap = messagebox.askyesnocancel(
                "Bu noktada zaten ölçüm var",
                f"{ad}: {p['n']} ölçüm var, en güçlü sinyal {p['best']:.0f} dBm.\n\n"
                "EVET  → ölçümü bu noktaya ekle (aynı nokta numarası)\n"
                "HAYIR → aynı yerde AYRI yeni bir nokta olarak kaydet\n"
                "İPTAL → ölçüm yapma")
            if cevap is None:
                return
            if cevap:
                x, y = p["x"], p["y"]
            else:
                mevcut = None
        no = mevcut if mevcut is not None else max(self.noktalar, default=0) + 1
        z, r = self._s(), 9
        self.cv.create_oval(x * z - r, y * z - r, x * z + r, y * z + r, outline="#ff6f00", width=3,
                            tags=("bekle",))
        self.mesgul = True
        self.cv.config(cursor="watch")
        n, tur, et, nt = self.n_scan.get(), temiz(self.tur.get(), True), temiz(self.etiket.get(), True), \
            temiz(self.notv.get())
        self.tur.set(tur or "tur1")
        tur = tur or "tur1"
        if mevcut is not None and not et:
            et = self.noktalar[mevcut]["etiket"]
        if not et and self.aplar:
            # AP işaretinin ~1 m yakınına tıklandıysa etiketi otomatik ver (elle yazmaya gerek yok)
            ppm = self.olcek["px_per_m"] if self.olcek else 30.0
            d, ap = min((((x - ax) ** 2 + (y - ay) ** 2) ** 0.5, k) for k, (ax, ay) in self.aplar.items())
            if d <= 1.0 * ppm:
                et = ap
        self._durum_yaz(f"Nokta {no} ölçülüyor... SABİT DUR")
        self._bant(f"⏳ ÖLÇÜLÜYOR · Nokta {no} · SABİT DUR (tarama 0/{n})", "olcuyor")

        def ilerleme(k, top):
            self.root.after(0, lambda: (self._durum_yaz(f"Nokta {no}: tarama {k}/{top} - SABİT DUR"),
                                        self._bant(f"⏳ ÖLÇÜLÜYOR · Nokta {no} · SABİT DUR "
                                                   f"(tarama {k}/{top})", "olcuyor")))

        def is_parcacigi():
            try:
                with self.kilit:
                    rows = self.tarayici.olc(n, 4.0, ilerleme)
                self.root.after(0, lambda: self._olcum_bitti(no, x, y, tur, et, nt, rows, None))
            except Exception as ex:  # noqa: BLE001
                hata = str(ex)
                self.root.after(0, lambda: self._olcum_bitti(no, x, y, tur, et, nt, None, hata))

        threading.Thread(target=is_parcacigi, daemon=True).start()

    def _olcum_bitti(self, no, x, y, tur, et, nt, rows, hata):
        self.mesgul = False
        self.cv.config(cursor="crosshair")
        self.cv.delete("bekle")
        if hata:
            self._bant("✖ ÖLÇÜM KAYDEDİLMEDİ · uyarıyı oku", "hata")
            messagebox.showwarning("Ölçüm yapılamadı", hata)
            self._durum_yaz("Ölçüm kaydedilmedi.")
            return
        if not rows:
            self._bant("✖ ÖLÇÜM KAYDEDİLMEDİ · eduroam görülmedi", "hata")
            messagebox.showwarning("Ölçüm", "Hiç eduroam yayını görülmedi. Nokta kaydedilmedi.")
            self._durum_yaz("Ölçüm kaydedilmedi.")
            return
        kayit = [{"zaman": r["zaman"], "tur": tur, "nokta_no": no, "etiket": et,
                  "x_px": f"{x:.1f}", "y_px": f"{y:.1f}", "not": nt, "tarama": r["tarama"],
                  **{k: r[k] for k in ("ssid", "bssid", "freq_mhz", "channel", "band", "phy",
                                       "rssi_dbm", "taze")}} for r in rows]
        self._csv_ekle(kayit)
        best = self._en_guclu(kayit)
        with open(self.csv_yolu, encoding="utf-8") as f:
            self._noktalari_kur(list(csv.DictReader(f)))
        self._ciz()
        by = defaultdict(list)
        info = {}
        for r in kayit:
            by[r["bssid"]].append(float(r["rssi_dbm"]))
            info[r["bssid"]] = r
        self._tablo_doldur(kayit, f"Son ölçüm: nokta {no}" + (f" ({et})" if et else ""))
        self.etiket.set("")   # etiket her nokta için ayrı girilsin
        n = self.noktalar[no]["n"]
        self._bant(f"✔ ÖLÇÜM BİTTİ · Nokta {no}" + (f" ({et})" if et else "")
                   + f" kaydedildi · {best:.0f} dBm" + (f" · {n}. ölçüm" if n > 1 else "")
                   + "\nSıradaki noktaya geçebilirsin.", "bitti")
        self.root.bell()   # kısa uyarı sesi
        self._durum_yaz(f"[OK] Nokta {no} kaydedildi ({best:.0f} dBm)" + (f" · bu noktada {n} ölçüm" if n > 1 else "."))

    # ---------------- ısı haritası ----------------
    def _isi_dugme(self):
        if self.katman_acik:                       # açıksa kapat
            self.katman_acik = False
            self.isi_btn.config(text="Isı haritası göster")
            self._ciz()
            self._bant("HAZIR · ölçmek için planda durduğun yere tıkla", "hazir")
            return
        self._isi_haritasi()

    def _isi_haritasi(self):
        """Isı haritasını AYRI bir Python sürecinde üretir (çökerse ana program etkilenmez)."""
        import subprocess
        bant = self.bant.get()
        self._durum_yaz(f"Isı haritası hazırlanıyor ({bant})...")
        self._bant(f"⏳ ISI HARİTASI HAZIRLANIYOR ({bant}) · birkaç saniye", "olcuyor")

        def is_parcacigi():
            try:
                betik = os.path.join(HERE, "isi_haritasi.py")
                sonuc = subprocess.run([sys.executable, betik, self.plan_yolu, "--bant", bant],
                                       capture_output=True, text=True, encoding="utf-8",
                                       errors="replace", timeout=180)
                cikti = next((ln for ln in sonuc.stdout.splitlines() if ln.startswith("[OK]")), "")
                if sonuc.returncode != 0 or not cikti:
                    hata = (sonuc.stderr or sonuc.stdout or "bilinmeyen hata").strip()
                    if "ModuleNotFoundError" in hata:
                        hata = ("Eksik kütüphane. PowerShell'de çalıştır:\n"
                                "pip install numpy scipy matplotlib pillow pandas\n\n" + hata[-300:])
                    raise RuntimeError(hata[-800:])
                yol = cikti[len("[OK] "):].split("  (")[0].strip()
                kat = next((ln[len("[KATMAN] "):].strip() for ln in sonuc.stdout.splitlines()
                            if ln.startswith("[KATMAN]")), "")
                self.root.after(0, lambda: self._isi_goster(yol, bant, kat))
            except Exception as ex:  # noqa: BLE001
                hata = str(ex)
                self.root.after(0, lambda: (self._bant("✖ ISI HARİTASI OLUŞTURULAMADI", "hata"),
                                            messagebox.showwarning("Isı haritası", hata)))

        threading.Thread(target=is_parcacigi, daemon=True).start()

    def _isi_goster(self, yol, bant, kat=""):
        """Isı haritasını planın ÜSTÜNE saydam katman olarak bindirir; noktaların üstüne
        gelince bilgi kutusu yine çalışır. Renk çubuklu tam görsel ayrıca kaydedilir."""
        taban = os.path.dirname(os.path.abspath(self.plan_yolu))
        if kat and not os.path.isabs(kat):
            kat = os.path.join(taban, os.path.basename(kat))
        if not kat or not os.path.exists(kat):
            kat = os.path.splitext(os.path.abspath(self.plan_yolu))[0] + "_isi_katman.png"
        self.katman_orj = tk.PhotoImage(file=kat)
        self.katman_acik = True
        self.isi_btn.config(text="Isı haritasını gizle")
        self._ciz()
        self._bant(f"✔ ISI HARİTASI ({bant}) · plan üstünde · noktaların üstüne gelince değer görünür"
                   f"\nKırmızı = zayıf (−85 dBm) · yeşil = güçlü (−40 dBm)", "bitti")
        self._durum_yaz(f"Görsel kaydedildi: {os.path.basename(yol)}")

    # ---------------- AP eşleştirme + tablo ----------------
    def _ap_eslesme(self):
        """REF_APx etiketli noktalarda en güçlü BSSID kökü -> APx."""
        es = {}
        if not os.path.exists(self.csv_yolu):
            return es
        with open(self.csv_yolu, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        grup = defaultdict(lambda: defaultdict(list))
        for r in rows:
            # kabul edilen etiketler: AP1, REF_AP1, REFAP1, AP1_SON, ref_ap1 ...
            m = re.match(r"^(?:REF_?)?(AP\d+)(?:_?SON)?$", r["etiket"].strip().upper())
            if not m:
                continue
            grup[m.group(1)][r["bssid"][3:-1]].append(float(r["rssi_dbm"]))
        for ap, kokler in grup.items():
            kok = max(kokler, key=lambda k: statistics.mean(kokler[k]))
            es.setdefault(kok, ap)
        return es

    def _tablo_doldur(self, rows, baslik):
        es = self._ap_eslesme()
        by, info = defaultdict(list), {}
        for r in rows:
            by[r["bssid"]].append(float(r["rssi_dbm"]))
            info[r["bssid"]] = r
        self.tablo.delete(*self.tablo.get_children())
        for m, b in sorted(((statistics.mean(v), b) for b, v in by.items()), reverse=True):
            i = info[b]
            self.tablo.insert("", "end", values=(es.get(b[3:-1], "?"), i["ssid"], b, i["band"],
                                                 i["channel"], f"{m:.1f}"))
        self.tablo_baslik.config(text=f"{baslik}  ({len(by)} yayın)")

    def _canli_degisti(self):
        if self.canli.get():
            threading.Thread(target=self._canli_dongu, daemon=True).start()

    def _canli_dongu(self):
        while self.canli.get():
            if self.mesgul:
                threading.Event().wait(0.5)
                continue
            try:
                with self.kilit:
                    rows = self.tarayici.olc(1, 2.5, lambda k, t: None)
                saat = datetime.now().strftime("%H:%M:%S")
                self.root.after(0, lambda r=rows, s=saat: self.canli.get() and not self.mesgul
                                and self._tablo_doldur(r, f"CANLI {s} (kaydedilmez)"))
            except Exception as ex:  # noqa: BLE001
                hata = str(ex)
                self.root.after(0, lambda: (self.canli.set(False),
                                            messagebox.showwarning("Canlı tarama", hata)))
                return

    def _geri_al(self):
        """Dosyadaki en son ölçümü (son tıklamayı) geri alır."""
        if self.mesgul or not os.path.exists(self.csv_yolu):
            return
        with open(self.csv_yolu, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        if not rows:
            return
        son_no = rows[-1]["nokta_no"]
        i = len(rows) - 1
        while i > 0 and rows[i - 1]["nokta_no"] == son_no and not (
                str(rows[i]["tarama"]) == "1" and str(rows[i - 1]["tarama"]) != "1"):
            i -= 1
        if not messagebox.askyesno("Geri al", f"Nokta {son_no} için yapılan son ölçüm silinsin mi?"):
            return
        rows = rows[:i]
        with open(self.csv_yolu, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)
        self._noktalari_kur(rows)
        self._ciz()
        self._durum_yaz(f"Nokta {son_no}: son ölçüm geri alındı.")

    def _en_yakin(self, sx, sy):
        """Ekranda tıklanan yere en yakın nokta ya da AP (15 piksel içinde)."""
        z = self._s()
        aday = [(((p["x"] * z - sx) ** 2 + (p["y"] * z - sy) ** 2) ** 0.5, "nokta", no)
                for no, p in self.noktalar.items()]
        aday += [(((x * z - sx) ** 2 + (y * z - sy) ** 2) ** 0.5, "ap", ap)
                 for ap, (x, y) in self.aplar.items()]
        aday = [a for a in aday if a[0] <= 15]
        return min(aday) if aday else None

    def _sag_tik(self, e):
        if self.mesgul:
            return
        bul = self._en_yakin(self.cv.canvasx(e.x), self.cv.canvasy(e.y))
        if not bul:
            return
        _, tur, kim = bul
        m = tk.Menu(self.root, tearoff=0)
        if tur == "nokta":
            p = self.noktalar[kim]
            ad = f"Nokta {kim}" + (f" ({p['etiket']})" if p["etiket"] else "")
            m.add_command(label=f"{ad}  ·  {p['n']} ölçüm  ·  ort. {p['best']:.0f} dBm", state="disabled")
            m.add_command(label="Bu noktayı sil", command=lambda: self._nokta_sil(kim))
        else:
            m.add_command(label=kim, state="disabled")
            m.add_command(label="Bu AP'yi sil", command=lambda: self._ap_sil(kim))
        m.tk_popup(e.x_root, e.y_root)

    def _ap_sil(self, ap):
        if not messagebox.askyesno("Sil", f"{ap} silinsin mi?"):
            return
        del self.aplar[ap]
        with open(self.ap_yolu, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=AP_FIELDS)
            w.writeheader()
            for k, (ax, ay) in self.aplar.items():
                w.writerow({"ap_id": k, "x_px": f"{ax:.1f}", "y_px": f"{ay:.1f}", "not": ""})
        self._ciz()
        self._durum_yaz(f"{ap} silindi.")

    def _nokta_sil(self, no):
        p = self.noktalar[no]
        ad = f"Nokta {no}" + (f" ({p['etiket']})" if p["etiket"] else "")
        if not messagebox.askyesno("Sil", f"{ad} ve içindeki {p.get('n', 1)} ölçüm silinsin mi?"):
            return
        with open(self.csv_yolu, encoding="utf-8") as f:
            rows = [r for r in csv.DictReader(f) if int(r["nokta_no"]) != no]
        with open(self.csv_yolu, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)
        del self.noktalar[no]
        self._ciz()
        self._durum_yaz(f"Nokta {no} silindi.")


def main():
    root = tk.Tk()
    root.geometry("1450x850")
    yol = sys.argv[1] if len(sys.argv) > 1 else filedialog.askopenfilename(
        title="Kat planı PNG'sini seç", filetypes=[("PNG", "*.png")])
    if not yol:
        return
    Uygulama(root, yol)
    root.mainloop()


if __name__ == "__main__":
    main()

# Kendi verime geçiş

> **12 Ara güncellemesi:** Final veri MNNIT hazır setidir (KARARLAR T-31). Bu belge **isteğe bağlı gelecek çalışma** içindir: vakit kalırsa kendi videonla aynı deneyi çalıştırmak için.

Kod aynı kalır. Yalnızca **veri klasörü** ve **iki ayar** değişir.

## Klasör düzeni

```
ml-projesi/
  veri/
    kendi/          videolar/  iskeletler/  kendi_paket.zip       <- İSTEĞE BAĞLI
    hazir_mnnit/    videolar/  iskeletler/                        <- FİNAL (MNNIT)
  sonuclar/
    kendi/          tablolar, şekiller, sayilar.tex
    hazir_mnnit/
```

İki veri birbirine karışmaz. Her biri kendi `sonuclar/<ad>/` klasörüne yazılır.

## Geçiş adımları (3 adım)

1. **Veriyi koy.** Yurtta `python kod/araclar/cikar.py` ile oluşan `veri/kendi/kendi_paket.zip` dosyasını aynı yere koy. Videolar gerekmez. Paket yoksa videoları `veri/kendi/videolar/` içine koymak da çalışır.
2. **Notebook:** `notebooks/04_tam_deney.ipynb`, Hücre 0 → `VERI = 'kendi'`. Baştan sona çalıştır. Değerlendirme kendiliğinden **LOSO** olur.
3. **Rapor:** `rapor/rapor.tex` başındaki VERİ ANAHTARI:
   ```
   \newcommand{\VeriAdi}{kendi}
   \GeciciBaselinefalse
   ```
   Sonra derle: `pdflatex rapor && bibtex rapor && pdflatex rapor && pdflatex rapor`

Bundan sonra tablolar, şekiller ve sayılar (`\KlipSayisi`, `\KisiSayisi`, `\EnIyiModel` ...) kendi verinden gelir.
**Dikkat:** 12 Ara final sürümünde metin MNNIT'e göre yazıldı; bu bölümler elle yeniden yazılmalı.

## Geçişten sonra elle yeniden yazılacaklar

- Özet / Abstract: veri, değerlendirme (LOSO) ve sayılar.
- Bölüm 3 "Veri Seti": MNNIT anlatımı yerine kendi çekimin (Ek A'daki protokol, kişi sayısı, çekim tarihleri, çözünürlük/fps); MNNIT'i karşılaştırma olarak bırakabilirsin.
- Bölüm 3 "Gruplu 5-Katlı Çapraz Doğrulama" → LOSO (kişi bazında test).
- Bölüm 4 "Gerçek Veriyle Çalıştırma": çekim ve işleme süreci.
- Bölüm 5: her tablonun altındaki yorumlar (en iyi yöntem, McNemar, hata analizi, ablasyon, erken tahmin) ve sınırlılıklar.
- Bölüm 6: ana bulgular.
- Sunum slayt 3, 7, 8, 9 ve savunma özeti.

## Kontrol listesi (teslimden önce)

- [ ] Raporda `\GeciciBaselinefalse` ve `\VeriAdi{kendi}` mi?
- [ ] PDF'te "[KONTROL" ya da "MNNIT" geçen ve artık doğru olmayan yer kaldı mı? (PDF'te ara)
- [ ] `\KisiSayisi` 3-4 mü (5 ise hâlâ hazır setin grupları gösteriliyordur)?

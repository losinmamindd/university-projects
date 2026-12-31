---
title: "Minimal çekim talimatı ve internetsiz iskelet çıkarma"
subtitle: "BM421 · Mikro-makro beden diliyle şüpheli hareket tespiti · isteğe bağlı gelecek çalışma"
---

> **12 Ara güncellemesi:** Final veri MNNIT hazır setidir (KARARLAR T-31). Bu talimat **isteğe bağlı gelecek çalışma** içindir (rapor Ek A).

Bu talimat repodaki ayrıntılı çekim protokolünün **minimal sürümüdür**: evde, sen + 2-3 kişi, telefon kamerası, kişi başı ~15 dakika. Çekim, adlandırma ve iskelet çıkarma **tamamen internetsiz** yapılır; kütüphanede yalnızca kurulum (bir kez) ve küçük paketi göndermek gerekir. Bu adımlar sende; "yapıldı" sayılmaz. ⚠ işaretli yerler varsayımdır, pilot çekimde kontrol et.

# 1. Kütüphanede (internet varken, bir kez, ~20 dk)

1. Bilgisayarına **Python 3.11** kur (python.org). Kurulumda "Add Python to PATH" kutusunu işaretle. ⚠ MediaPipe'ın o gün desteklediği Python aralığını pypi.org/project/mediapipe sayfasından kontrol et.
2. Proje klasörünü (`ml-projesi/`) bilgisayarına aç. Komut satırını bu klasörde aç.
3. Paketleri kur: `pip install -r kod/requirements_cikarim.txt`
4. Model dosyalarını indir (~15 MB, tahmini): `python kod/araclar/modelleri_indir.py`
5. Kontrol et: `python kod/araclar/kurulum_kontrol.py`. Sonunda **HAZIR** yazmalı. Yazmıyorsa [EKSİK] satırındaki oku izle, kütüphaneden çıkmadan düzelt.

Bundan sonra internet gerekmez.

# 2. Ortam ve kamera (yurtta / evde)

- **Tezgâh:** bel hizasında bir masa ya da komodin. Üstüne 2-3 küçük nesne koy (bileklik, saat, kolye gibi; yoksa anahtarlık).
- **Kamera:** telefon **yatay**, sabit (kitap yığını veya tripod), kişiden **2-2,5 m** uzakta, **göğüs hizasında**, kişiyi önden **30-45° çaprazdan** görecek şekilde. Kadrajda **baştan dizlere kadar** görünmeli; kalçalar ve iki el her an görünür olmalı.
- **Çözünürlük:** 720p (veya 1080p) ve 30 fps. 720p depolama için yeterli.
- **Işık:** ışık kaynağı kameranın arkasında ya da yanında olsun; arkada pencere olmasın.
- **Kıyafet:** cepli pantolon ve **önü açık** mont ya da hırka (S1 ve S4 için gerekli). Kişi tüm çekim boyunca aynı kıyafeti giysin.
- **Maske:** cerrahi maske (ağız ve burun) yeterli. **Gözler açık kalsın**; güneş gözlüğü takma. ⚠ MediaPipe kişiyi bulurken yüz bölgesine de bakar. Pilotta kişi bulunma oranı düşerse maskeyi değiştir. Videolar zaten bilgisayarından çıkmaz; gönderilen pakette yalnızca iskelet sayıları vardır.
- **Onam:** her katılımcıdan kısa yazılı onam al (örnek: raporun Ek A'sı).

# 3. Sekiz hareket

Her klip **tek hareket, 6-8 saniye** sürer. Kişi tezgâhın önünde durur, eller iki yanda başlar, hareket biter ve eller tekrar yanda biter. Kayıt tuşuna kişi hazır olunca bas, hareket bitince 1 saniye sonra durdur.

| Kod | Tür | Hareket (ne yapılacak) |
|---|---|---|
| N1 | normal | Nesneyi al, iki elle 3-4 sn incele, **tezgâha geri koy**. |
| N2 | normal | Nesneyi bileğine/parmağına **dener gibi** tut (2-3 sn), çıkar, **tezgâha bırak**. |
| N3 | normal | Tezgâha **eğilip bak**, hiçbir şeye dokunmadan doğrul, yarım adım geri çekil. |
| N4 | normal | **Telefon zaten elinde** başla: ekrana bak ya da kulağına götür, sonra eli yana indir (cebe koyma). |
| S1 | şüpheli | Nesneyi al, kısa bak, **pantolon ya da mont cebine koy**, eli cepten çıkar. |
| S2 | şüpheli | Nesneyi bileğine **takar gibi** yap, **çıkarmadan** kolunu indir, yarım adım geri çekil. |
| S3 | şüpheli | Önce başını **sağa-sola çevirip bakın**, nesneyi al, **avucunu kapatıp** kolu yanına indir, 2 sn bekle. |
| S4 | şüpheli | Nesneyi al, **mont/hırkanın içine** (göğüs hizası) sok, eli çıkar. |

Doğal ama **abartmadan** yap. Her tekrarda nesneyi ve kullanılan eli değiştirmek serbest (çeşitlilik iyidir).

# 4. Kaç tekrar, ne kadar süre

- **Kişi sayısı:** sen + 2-3 kişi → **3-4 kişi**.
- **Tekrar:** her hareketten **5**. Kişi başı **8 × 5 = 40 klip**.
- **Sıra (önemli):** blok halinde çek: N1'in 5 tekrarı, sonra N2'nin 5 tekrarı, ..., en son S4'ün 5 tekrarı. Adlandırma betiği bu sıraya göre çalışır.
- **Bozuk çekim:** kişi kadrajdan çıktıysa ya da hareketi yanlış yaptıysa o klibi **hemen telefondan sil** ve tekrar çek. Sonunda klasörde tam 40 video olmalı.
- **Süre:** klip başına ~8 sn + aradaki ~10 sn hazırlık → kişi başı **~12-15 dk**. 4 kişi toplam **~1 saat**.
- **Depolama:** 720p'de klip başına ~5-10 MB (tahmini) → 160 klip ~1-1,5 GB. Videolar sende kalır.

# 5. Pilot (5 dakika, asıl çekimden önce)

1. Kendinle N1 ve S1'den birer klip çek.
2. Bilgisayara aktar, `veri/kendi/videolar/pilot/` klasörüne koy ve adlarını `kisi01_N1_t1.mp4`, `kisi01_S1_t1.mp4` yap.
3. `python kod/araclar/cikar.py` çalıştır. Çıktıda **kisi_bulunma ≥ 0,9** ve S1'de **el_bulunma ≥ 0,5** görmelisin.
4. Düşükse: kamerayı yaklaştır, ışığı artır, maskeyi değiştir. Sonra pilot klasörünü sil (asıl çekime karışmasın).

# 6. Aktarma ve adlandırma

1. Her kişinin videolarını telefondan USB kablosuyla ayrı klasöre aktar: `veri/kendi/videolar/kisi01/`, `kisi02/`, ...
2. Önce planı gör: `python kod/araclar/adlandir.py veri/kendi/videolar/kisi01 1`
3. İlk ve son birkaç satırı videoyu açıp kontrol et (ilk klip N1, son klip S4 olmalı). Doğruysa uygula: aynı komutun sonuna `--uygula` ekle.
4. Dosya adları `kisi01_N1_t1.mp4` ... `kisi01_S4_t5.mp4` olur. Sıra yanlış çıkarsa komuta `--zaman` ekle (dosya tarihine göre sıralar).

# 7. İnternetsiz iskelet çıkarma ve küçük paket

```
python kod/araclar/cikar.py
```

- Her videodan iskelet çıkarır (`veri/kendi/iskeletler/*.npz`), özellik tablosu (`ozellikler.csv`) ve kalite tablosu (`kalite.csv`) yazar.
- Sonunda **`veri/kendi/kendi_paket.zip`** oluşur. İçinde video yoktur, sadece sayılar vardır. Boyut tahmini **~10-20 MB**.
- Süre bilgisayarına göre değişir; kabaca video süresinin birkaç katı. ⚠ İlk çalıştırmada süreyi not et.
- Yarıda kalırsa tekrar çalıştır; işlenmiş videoları atlar.

# 8. Kütüphanede

Yalnızca **`kendi_paket.zip`** dosyasını ilet. Ben `veri/kendi/` içine koyup notebook'u `VERI = 'kendi'` ile çalıştırırım: 7 sınıflandırıcı + kural tabanlı taban çizgisi, LOSO, McNemar, ablasyon, erken tahmin. Rapordaki tablolar kendiliğinden dolar. Ayrıntı: `KENDI_VERIME_GECIS.md`.

# 9. Test videosu (isteğe bağlı, demo için)

Eğitimde olmayan biriyle (ya da farklı kıyafetle kendinle) 30-60 sn'lik tek bir video çek: arka arkaya birkaç normal ve bir şüpheli hareket. Adı serbest (ör. `test1.mp4`). `veri/kendi/test/` içine koy. Notebook'ta `TEST_VIDEOSU` olarak verilir ve zaman çizelgesi çıkar.

# Bilinen sınırlılık (raporda yazılı)

3-4 kişiyle LOSO her turda tek kişiyi test eder. Sonuçların kişiden kişiye değişkenliği yüksektir ve McNemar testinin gücü düşüktür. Hareketler oyunculu ve ev ortamında çekilmiştir; gerçek mağazaya genellenebilirlik sınırlıdır.

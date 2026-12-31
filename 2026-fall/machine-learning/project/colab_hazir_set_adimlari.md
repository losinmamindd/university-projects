---
title: "Hazır set (MNNIT) Colab adımları"
subtitle: "Kütüphanede bugün, yaklaşık 1 saat · laptopuna video inmez"
---

> **12 Ara güncellemesi:** MNNIT artık projenin final verisi (KARARLAR T-31). Bu adımları 12 Ara'da çalıştırdın; yeniden çalıştırmak gerekirse aynı adımlar geçerli.
Set: MNNIT Shoplifting 2022 (Mendeley, CC BY 4.0), tek dosya `Dataset.zip`, **760 MB**.
Bu dosya Colab'ın kendi geçici diskine iner; senin laptopuna ve Drive'ına video inmez.
Drive'a yalnızca küçük sonuç dosyaları yazılır (tahmini 10–40 MB).

# Laptopuna inecek tek şey

`05_colab_hazir_set_paket.ipynb` (yaklaşık 70 KB). Bu sohbetteki ekten indir.

# Adımlar

1. Laptopu prize tak, uyku modunu kapat (Colab çalışırken sekme açık kalmalı).
2. Tarayıcıda **colab.research.google.com** aç, Drive'ının olduğu Google hesabıyla gir.
3. *Dosya → Not defterini yükle* → indirdiğin `05_colab_hazir_set_paket.ipynb` dosyasını seç.
4. *Çalışma zamanı → Tümünü çalıştır*.
5. Drive izni penceresi açılınca kendi hesabını seç ve izin ver (notebook yalnızca
   `ML_Proje_Supheli_Hareket/hazir_mnnit/` klasörüne yazar).
6. Bekle. Hücre 5 seti indirir (birkaç dakika). Hücre 7 iskelet çıkarır ve her klipten sonra
   **kalan tahmini süreyi** yazar (klip uzunluğuna göre 30–90 dk). Arada sekmeye bir tıkla.
7. En altta **BİTTİ** yazınca bana "paket hazır" yaz. Paketi Drive'dan ben okurum; yükleme
   veya gönderme yapman gerekmez.

# Sorun olursa

| Ne gördün | Ne yap |
|---|---|
| Hücre 3 "restart / oturumu yeniden başlat" diyor | *Çalışma zamanı → Oturumu yeniden başlat*, sonra yine *Tümünü çalıştır* |
| Hücre 5 "İndirme olmadı" | Mendeley'deki set sayfasında **Download All**'a **sağ** tıkla → *Bağlantı adresini kopyala* (indirme başlamaz). Hücre 1'de `MANUEL_URL = ''` tırnaklarının arasına yapıştır, *Tümünü çalıştır* |
| Hücre 6 "?" işaretli klasör var | O satırdaki klasör adlarını bana yaz (ya da adındaki kelimeyi Hücre 1'deki listeye ekle) |
| Bağlantı koptu / kütüphane kapanıyor | Sorun değil. Biten iskeletler Drive'da duruyor; bir sonraki internette notebook'u tekrar açıp *Tümünü çalıştır*, kaldığı yerden devam eder (set yeniden iner, birkaç dakika) |

**Not ⚠:** Notebook bu ortamda sahte bir setle baştan sona denendi. Mendeley'den gerçek indirme ve
Colab'ın güncel Python sürümüyle MediaPipe kurulumu burada denenemedi; ilk iki hücrede bir hata
çıkarsa ekran görüntüsünü bana gönder.

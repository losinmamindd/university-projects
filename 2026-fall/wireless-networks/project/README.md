# İç Mekanda Duvar Türüne Bağlı Wi-Fi Sinyal Zayıflaması (2.4 / 5 GHz)

**Ölçüm aracı, açık veri seti ve sansürlü çok duvarlı yol kaybı modeli**

BM408 Kablosuz Ağ Teknolojileri dönem ödevi · Bilecik Şeyh Edebali Üniversitesi, Bilgisayar Mühendisliği
Zehra MENEKŞE · Danışman: Dr. Öğr. Üyesi Vedat MARTTİN · Saha desteği: BŞEÜ Bilgi İşlem Daire Başkanlığı, Öğr. Gör. Murat ÖZALP

![Isı haritası](docs/sekiller/isi_haritasi_ornek.png)

## Özet

Bilgi İşlem Daire Başkanlığı binasında, kurumun çalışan 8 çift bantlı erişim noktasıyla 2.4 ve 5 GHz'te **99 noktada 3168 RSSI ölçümü** alındı. Ölçümler için kat planı üzerinde tıklayarak ölçüm yapan bir Windows aracı geliştirildi. Her nokta ile her erişim noktası arasındaki **perde beton, kolon ve normal duvar** sayıları mimari çizimin katmanlarından hesaplandı. Bütün veriye, algılanamayan sinyalleri de hesaba katan **sansürlü (Tobit) çok duvarlı bir model** uyduruldu.

| Parametre | 2.4 GHz | 5 GHz |
|---|---|---|
| Yol kaybı üssü *n* | 2.70 [2.25, 3.20] | 2.62 [2.13, 3.22] |
| Normal duvar (dB) | 2.3 [1.5, 2.9] | 3.6 [2.9, 4.3] |
| Perde beton (dB) | 3.7 [2.5, 5.3] | 3.1 [1.1, 5.5] |
| Kolon (dB) | 2.7 [1.0, 4.8] | 4.7 [2.7, 8.3] |
| Gölgeleme σ (dB) | 7.8 | 8.9 |

Köşeli parantezler %95 bootstrap güven aralığıdır.

**Ek bulgu:** İki ölçüm günü arasında kurumsal ağın ayarları değişti. AP2'nin 5 GHz kanalı 40'tan 44'e geçti ve aynı noktada sinyal **+14 dB** değişti. Bu nedenle model her erişim noktası ve gün için ayrı bir sabit kullanır.

Ayrıntılar: [rapor](docs/rapor.pdf) · [sunum](docs/sunum.pdf)

## Depo yapısı

```
src/
  wifi_survey.py     Windows Native Wi-Fi API (wlanapi.dll) tarama çekirdeği, ctypes, harici kütüphane yok
  harita_olcum.py    Kat planı üzerinde tıkla-ölç arayüzü (Tkinter)
  isi_haritasi.py    Gün düzeltmeli, düzgünleştirilmiş ısı haritası
analiz/
  multiwall_model.py Sansürlü çok duvarlı model, olabilirlik oranı testi, bootstrap
data/
  kat_plani.png                Duvar katmanlarından üretilmiş sade kat planı (oda adları yok)
  kat_plani_duvar_turleri.png  Kırmızı: betonarme (perde + kolon), mavi: normal duvar
  kat_plani_olcum.csv          Ölçümler (yalnızca eduroam, BSSID'ler anonim)
  kat_plani_aplar.csv          Erişim noktası konumları (piksel) ve anonim BSSID kökleri
  kat_plani_olcek.json         Ölçek (29.9 piksel = 1 m)
docs/
  rapor.pdf · sunum.pdf · sorular.txt · sekiller/
```

## Kurulum

```bash
pip install -r requirements.txt
```

Ölçüm aracı (`harita_olcum.py`) yalnızca **Windows 10/11**'de çalışır; analiz ve ısı haritası her işletim sisteminde çalışır.

## Kullanım

**Modeli yeniden üretmek:**

```bash
python analiz/multiwall_model.py --bootstrap 150
# farklı algılama sınırıyla duyarlılık:
python analiz/multiwall_model.py --sinir -95
```

**Isı haritası:**

```bash
cd data
python ../src/isi_haritasi.py kat_plani.png --bant 5
python ../src/isi_haritasi.py kat_plani.png --ap AP3
```

**Kendi binanızda ölçüm (Windows):**

```bash
python src/harita_olcum.py kendi_planiniz.png
```

1. **Ölçek** modunda gerçek uzunluğu bilinen iki noktaya tıklayın.
2. **AP işaretle** modunda erişim noktalarını işaretleyin.
3. **Ölçüm** modunda durduğunuz yere tıklayın.

Wi-Fi açık olmalı ama bir ağa **bağlı olmamalı**; araç bağlıyken ölçüm yapmaz, çünkü bağlı durumda RSSI değerleri hatalı okunuyor.

## Veri sözlüğü (`kat_plani_olcum.csv`)

| Sütun | Açıklama |
|---|---|
| `zaman` | Taramanın zaman damgası |
| `tur` | Oturum etiketi (`cerceve`, `tur1`, `tekrar`…) |
| `nokta_no`, `etiket` | Nokta numarası ve isteğe bağlı etiket |
| `x_px`, `y_px` | Plan üzerindeki konum (piksel; 29.9 px = 1 m) |
| `tarama` | Noktadaki tarama sırası (1–3) |
| `bssid` | Anonimleştirilmiş BSSID; aynı fiziksel AP'nin BSSID'leri `[3:-1]` kısmında ortaktır |
| `channel`, `band`, `rssi_dbm` | Kanal, bant (2.4 / 5) ve alınan sinyal gücü |
| `taze` | Taramanın işletim sistemi önbelleğinden değil, yeni gelip gelmediği |

## Yöntem notları

- **Gün etkisi:** Her erişim noktası ve gün için ayrı sabit (`A(AP, gün)`). Isı haritasında her nokta en son gününün değerini kullanır; yalnızca eski günde ölçülen noktalar, ortak noktalardan hesaplanan günlük farkla düzeltilir.
- **Sansürleme:** Algılanamayan AP'ler "RSSI < ≈ −92 dBm" bilgisi olarak modele girer. Algılama keskin bir eşik olmadığından bu sınır bir yaklaşımdır: −90…−99 dBm aralığında mutlak değerler değişir (n 2.5–3.3), bantlar arası normal duvar farkı ise korunur (raporda Tablo 4.2).
- **Kolonlar:** Betonarme katmanındaki ≤1.2 m kare elemanlar kolon olarak ayrılır. Kolonların sayıma katılması modeli anlamlı biçimde iyileştirir (χ² = 10.4 ve 20.8); kolon ve perde kayıpları ise istatistiksel olarak ayırt edilemez (p = 0.37 ve 0.23).
- **Sınırlılıklar:** Perde beton kaybı, perde arkasındaki bağlantıların çoğu algılanamadığı için zayıf belirlenmiştir. Sansür sınırı (≈ −92 dBm) bir yaklaşımdır; −90…−99 dBm aralığında n 2.5–3.3 arasında değişir, bantlar arası duvar farkı ise korunur (1.3 dB, eşleştirilmiş bootstrap %95 GA 0.8–2.0). Uzamsal ortalama yapılmamıştır. AP ile cihaz arasındaki düşey fark 2 m varsayılmıştır.

## Gizlilik ve izin

- Ölçümler ve kat planının paylaşımı **BŞEÜ Bilgi İşlem Daire Başkanlığı'nın izniyle** yapılmıştır. Planda oda adları ve kullanım bilgileri yoktur.
- Yalnızca kurumun eduroam yayını kaydedilmiştir. Kişisel ağlar veriye hiç girmez.
- Erişim noktalarının gerçek MAC adresleri yayımlanmamış, anonim adreslerle değiştirilmiştir.

## Kaynaklar

- T. S. Rappaport, *Wireless Communications: Principles and Practice*, 2nd ed., 2002.
- COST Action 231, *Digital Mobile Radio Towards Future Generation Systems*, Final Report, 1999.
- W. C. Y. Lee, "Estimate of Local Average Power of a Mobile Radio Signal," *IEEE Trans. Veh. Technol.*, 1985.
- J. Tobin, "Estimation of Relationships for Limited Dependent Variables," *Econometrica*, 1958.

## Lisans

Kod: [MIT](LICENSE). Veri ve belgeler, kaynak gösterilerek kullanılabilir.

## English summary

Indoor Wi-Fi measurement campaign (99 points, 3168 RSSI readings, 8 enterprise APs, 2.4/5 GHz) with a click-on-floor-plan survey tool for Windows, an anonymised open data set, and a censored (Tobit) multi-wall path loss model.

Results: path loss exponent 2.70 / 2.62, partition wall 2.3 / 3.6 dB, reinforced concrete 3.7 / 3.1 dB, column 2.7 / 4.7 dB (2.4 / 5 GHz). The enterprise controller changed AP settings between the two measurement days (up to +14 dB at the same spot), which is handled with per-AP, per-day intercepts.

# Mikro–Makro Beden Diliyle Şüpheli Hareket Tespiti

BM421 Makine Öğrenmesi dönem projesi — **Zehra MENEKŞE** (Bilecik Şeyh Edebali Üniversitesi, Bilgisayar Mühendisliği). Mağaza güvenlik kameralarından alınan kısa video kliplerinden, yalnızca iskelet noktalarından çıkarılan **yorumlanabilir beden dili öznitelikleriyle** hırsızlık şüphesi taşıyan hareketleri tespit eder (ikili sınıflandırma: normal / şüpheli).

## Özet
- **Veri:** MNNIT Shoplifting veri seti — 182 klip (90 normal, 92 şüpheli), ortalama ~11 sn (Mendeley Data, CC BY 4.0).
- **Öznitelikler:** Her klipten 31 öznitelik — 12 makro (tüm beden) + 19 mikro (el/bilek).
- **Yöntem:** MediaPipe Pose + Hands ile iskelet çıkarma → normalizasyon → 31 öznitelik → klasik ML modelleri.
- **Değerlendirme:** Gruplu 5-katlı çapraz doğrulama (kişi sızıntısını önlemek için).

## Sonuçlar
| Model | F1 | Dengeli Doğruluk | ROC-AUC |
|-------|----|------------------|---------|
| **SVM (RBF)** | **0,772** | 0,763 | 0,851 |
| Rastgele Orman | 0,771 | 0,758 | 0,856 |
| Gradyan Artırma | 0,761 | 0,758 | 0,823 |

- En iyi: **SVM (RBF)**, F1 = 0,772. SVM ile RF arasında anlamlı fark yok (McNemar p = 1,00).
- **Ablasyon:** mikro öznitelikler (F1 = 0,749) makrodan (0,696) daha ayırt edici.
- **Erken tahmin:** klibin yarısı görüldüğünde F1 = 0,671.

## Klasör yapısı
```
kod/supheli/      Python paketi (iskelet çıkarma, öznitelik, değerlendirme)
kod/tests/        Otomatik testler
notebooks/        Tam deney notebook'u
veri/             Öznitelik tabloları (CSV)
sonuclar/         Sonuç tabloları, grafikler, eğitilmiş model, çalıştırılmış notebook
rapor/            Proje raporu (PDF)
sunum/            Sunum
```

## Çalıştırma
```bash
pip install -r kod/requirements.txt
```
`notebooks/04_tam_deney.ipynb` içindeki `VERI = 'hazir_mnnit'` ayarıyla tüm deney çalışır.

## Lisans / Veri
Veri seti MNNIT Shoplifting (CC BY 4.0). Çalışma yalnızca iskelet noktalarını kullanır; yüz/görüntü yeniden yayımlanmaz.

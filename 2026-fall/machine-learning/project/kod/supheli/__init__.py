"""Şüpheli hareket tespiti için mikro-makro beden dili analizi paketi.

Veri akışı::

    video --(landmarks)--> iskelet dizisi (.npz)
          --(preprocess)--> temizlenmiş + normalize dizi
          --(features)---> makro / mikro özellik vektörü
          --(evaluate)---> gruplu model değerlendirmesi (kişi bilgisi varsa LOSO)
"""

__version__ = "0.2.0"

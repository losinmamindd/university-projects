"""
wifi_survey.py — Saha ölçüm aracı v0.3
BM408 Kablosuz Ağ Teknolojileri — Duvar Türüne Bağlı Wi-Fi Zayıflaması Projesi

v0.3 (17 Kasım) eklenenler:
  1. --x --y --z : Ölçüm noktasının koordinatları (metre). CSV'ye her satırla yazılır.
     Koordinatlar kat planından önceden çıkarılır; plan bu betiğe hiç girmez.
  2. Wi-Fi radyosu kapalıysa (F9) anlaşılır uyarı verir (hata 0x80342002).
  3. Eski formatlı (v0.2) bir CSV'ye yanlışlıkla ekleme yapmayı engeller.
  4. Konsolda bozuk görünen emojiler yerine düz metin işaretleri.

v0.1 (wifi_scan.py) üzerine eklenenler:
  1. --nokta : Ölçüm noktasının adı (örn. plaka numarası). Her ölçüm bununla kaydedilir.
  2. Otomatik kayıt: Sonuçlar olcumler.csv dosyasının SONUNA eklenir (ekran görüntüsü yok).
  3. Bağlantı kontrolü: Laptop bir ağa BAĞLIYSA ölçüm yapmaz ve uyarır.
     (29 Eylül testinde bağlıyken 30 dB'e varan hata gördük.)
  4. Gizlilik: Sadece kurumsal ağlar (eduroam, eduroam-destek, bseubidb) kaydedilir;
     kişisel hotspot ve yazıcılar veriye hiç girmez.

Kullanım (her noktada, her oturum için ayrı tarihli dosya):
  python wifi_survey.py --nokta REF1 --x 2.0 --y 3.5 --z 1.0 --dosya bi_2026-11-18.csv
  python wifi_survey.py --nokta P05  --x 7.0 --y 3.5 --z 1.0 --not "perde onu" --dosya bi_2026-11-18.csv

Gereksinim: Windows 10/11, Python 3.8+, harici kütüphane yok. Konum izni AÇIK.
"""

import argparse
import csv
import ctypes
import os
import statistics
import sys
import time
from collections import defaultdict
from ctypes import wintypes
from datetime import datetime

if sys.platform != "win32":
    sys.exit("Bu betik yalnızca Windows'ta çalışır (wlanapi.dll gerekir).")

KURUMSAL_SSID = {"eduroam", "eduroam-destek", "bseubidb"}

# ---------------------------------------------------------------------------
# C yapıları (wlanapi.h ile birebir) — v0.1 ile aynı
# ---------------------------------------------------------------------------

class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


class WLAN_INTERFACE_INFO(ctypes.Structure):
    _fields_ = [("InterfaceGuid", GUID),
                ("strInterfaceDescription", ctypes.c_wchar * 256),
                ("isState", wintypes.DWORD)]


class WLAN_INTERFACE_INFO_LIST(ctypes.Structure):
    _fields_ = [("dwNumberOfItems", wintypes.DWORD),
                ("dwIndex", wintypes.DWORD),
                ("InterfaceInfo", WLAN_INTERFACE_INFO * 1)]


class DOT11_SSID(ctypes.Structure):
    _fields_ = [("uSSIDLength", wintypes.ULONG), ("ucSSID", ctypes.c_ubyte * 32)]


class WLAN_RATE_SET(ctypes.Structure):
    _fields_ = [("uRateSetLength", wintypes.ULONG), ("usRateSet", wintypes.USHORT * 126)]


class WLAN_BSS_ENTRY(ctypes.Structure):
    _fields_ = [("dot11Ssid", DOT11_SSID),
                ("uPhyId", wintypes.ULONG),
                ("dot11Bssid", ctypes.c_ubyte * 6),
                ("dot11BssType", ctypes.c_int),
                ("dot11BssPhyType", ctypes.c_int),
                ("lRssi", wintypes.LONG),
                ("uLinkQuality", wintypes.ULONG),
                ("bInRegDomain", wintypes.BOOLEAN),
                ("usBeaconPeriod", wintypes.USHORT),
                ("ullTimestamp", ctypes.c_ulonglong),
                ("ullHostTimestamp", ctypes.c_ulonglong),
                ("usCapabilityInformation", wintypes.USHORT),
                ("ulChCenterFrequency", wintypes.ULONG),
                ("wlanRateSet", WLAN_RATE_SET),
                ("ulIeOffset", wintypes.ULONG),
                ("ulIeSize", wintypes.ULONG)]


class WLAN_BSS_LIST(ctypes.Structure):
    _fields_ = [("dwTotalSize", wintypes.DWORD),
                ("dwNumberOfItems", wintypes.DWORD),
                ("wlanBssEntries", WLAN_BSS_ENTRY * 1)]


wlanapi = ctypes.WinDLL("wlanapi.dll")
wlanapi.WlanOpenHandle.argtypes = [wintypes.DWORD, ctypes.c_void_p,
                                   ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.HANDLE)]
wlanapi.WlanOpenHandle.restype = wintypes.DWORD
wlanapi.WlanEnumInterfaces.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                                       ctypes.POINTER(ctypes.POINTER(WLAN_INTERFACE_INFO_LIST))]
wlanapi.WlanEnumInterfaces.restype = wintypes.DWORD
wlanapi.WlanScan.argtypes = [wintypes.HANDLE, ctypes.POINTER(GUID),
                             ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
wlanapi.WlanScan.restype = wintypes.DWORD
wlanapi.WlanGetNetworkBssList.argtypes = [wintypes.HANDLE, ctypes.POINTER(GUID), ctypes.c_void_p,
                                          ctypes.c_int, wintypes.BOOL, ctypes.c_void_p,
                                          ctypes.POINTER(ctypes.POINTER(WLAN_BSS_LIST))]
wlanapi.WlanGetNetworkBssList.restype = wintypes.DWORD
wlanapi.WlanFreeMemory.argtypes = [ctypes.c_void_p]
wlanapi.WlanFreeMemory.restype = None
wlanapi.WlanCloseHandle.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
wlanapi.WlanCloseHandle.restype = wintypes.DWORD

WLAN_STATE_CONNECTED = 1   # WLAN_INTERFACE_STATE: wlan_interface_state_connected
PHY_NAMES = {4: "802.11a", 5: "802.11b", 6: "802.11g", 7: "802.11n",
             8: "802.11ac", 10: "802.11ax", 11: "802.11be"}


ERROR_RADIO_OFF = 0x80342002   # ERROR_NDIS_DOT11_POWER_STATE_INVALID


def check(ret, where):
    if ret == 0:
        return
    if ret == ERROR_RADIO_OFF:
        sys.exit(f"\n[!] [{where}] Wi-Fi kapali gorunuyor (kartin radyosu kapali).\n"
                 "    Wi-Fi'i ACIN (F9 ya da sag alttaki simge) ama hicbir aga BAGLANMAYIN.\n")
    if ret == 5:
        sys.exit(f"[{where}] Erişim reddedildi. Konum iznini açın: "
                 "Ayarlar > Gizlilik ve güvenlik > Konum.")
    sys.exit(f"[{where}] Win32 hata kodu: {ret}")


def freq_to_channel(mhz):
    if 2412 <= mhz <= 2472:
        return (mhz - 2407) // 5, "2.4"
    if mhz == 2484:
        return 14, "2.4"
    if 5150 <= mhz <= 5895:
        return (mhz - 5000) // 5, "5"
    if 5955 <= mhz <= 7115:
        return (mhz - 5950) // 5, "6"
    return None, "?"


def get_interface(handle):
    """İlk kablosuz arayüzü ve BAĞLANTI DURUMUNU döndürür."""
    p_list = ctypes.POINTER(WLAN_INTERFACE_INFO_LIST)()
    check(wlanapi.WlanEnumInterfaces(handle, None, ctypes.byref(p_list)), "WlanEnumInterfaces")
    if p_list.contents.dwNumberOfItems == 0:
        sys.exit("Kablosuz arayüz bulunamadı.")
    info = ctypes.cast(ctypes.addressof(p_list.contents.InterfaceInfo),
                       ctypes.POINTER(WLAN_INTERFACE_INFO))[0]
    guid = GUID.from_buffer_copy(info.InterfaceGuid)
    desc, state = info.strInterfaceDescription, info.isState
    wlanapi.WlanFreeMemory(p_list)
    return guid, desc, state


def scan_once(handle, guid, wait_s):
    check(wlanapi.WlanScan(handle, ctypes.byref(guid), None, None, None), "WlanScan")
    time.sleep(wait_s)
    p_bss = ctypes.POINTER(WLAN_BSS_LIST)()
    check(wlanapi.WlanGetNetworkBssList(handle, ctypes.byref(guid), None, 3, False, None,
                                        ctypes.byref(p_bss)), "WlanGetNetworkBssList")
    arr = ctypes.cast(ctypes.addressof(p_bss.contents.wlanBssEntries),
                      ctypes.POINTER(WLAN_BSS_ENTRY))
    out = []
    for i in range(p_bss.contents.dwNumberOfItems):
        e = arr[i]
        ssid = bytes(e.dot11Ssid.ucSSID[:e.dot11Ssid.uSSIDLength]).decode("utf-8", "replace")
        mhz = e.ulChCenterFrequency // 1000
        ch, band = freq_to_channel(mhz)
        out.append({"ssid": ssid, "bssid": ":".join(f"{b:02x}" for b in e.dot11Bssid),
                    "freq_mhz": mhz, "channel": ch, "band": band,
                    "phy": PHY_NAMES.get(e.dot11BssPhyType, f"tip{e.dot11BssPhyType}"),
                    "rssi_dbm": e.lRssi, "host_ts": e.ullHostTimestamp})
    wlanapi.WlanFreeMemory(p_bss)
    return out


FIELDS = ["zaman", "nokta", "x", "y", "z", "not", "tarama", "ssid", "bssid", "freq_mhz",
          "channel", "band", "phy", "rssi_dbm", "taze"]


def main():
    ap = argparse.ArgumentParser(description="Wi-Fi saha ölçüm aracı v0.3")
    ap.add_argument("--nokta", required=True, help="Ölçüm noktası adı (örn. REF1, P05)")
    ap.add_argument("--x", type=float, help="Noktanın x koordinatı (m)")
    ap.add_argument("--y", type=float, help="Noktanın y koordinatı (m)")
    ap.add_argument("--z", type=float, default=1.0, help="Laptopun yerden yüksekliği (m), varsayılan 1.0")
    ap.add_argument("--not", dest="note", default="", help="İsteğe bağlı not (örn. 'kapı açık')")
    ap.add_argument("--scans", type=int, default=5, help="Tarama sayısı (varsayılan 5)")
    ap.add_argument("--wait", type=float, default=4.0, help="Tarama sonrası bekleme, sn")
    ap.add_argument("--dosya", default="olcumler.csv", help="Kayıt dosyası")
    ap.add_argument("--zorla", action="store_true", help="Bağlıyken de ölç (ÖNERİLMEZ)")
    args = ap.parse_args()

    if args.x is None or args.y is None:
        print("[!] Uyari: --x / --y verilmedi. Nokta koordinatsiz kaydedilecek "
              "(analizde mesafe hesaplanamaz).")

    # Eski formatli dosyaya karisik satir yazmayi engelle
    if os.path.exists(args.dosya):
        with open(args.dosya, encoding="utf-8") as f:
            header = next(csv.reader(f), [])
        if header and header != FIELDS:
            sys.exit(f"[!] {args.dosya} eski bir formatta (v0.2). Bu oturum icin yeni bir "
                     "dosya adi verin, ornegin --dosya bi_2026-11-18.csv")

    neg, handle = wintypes.DWORD(), wintypes.HANDLE()
    check(wlanapi.WlanOpenHandle(2, None, ctypes.byref(neg), ctypes.byref(handle)), "WlanOpenHandle")
    try:
        guid, desc, state = get_interface(handle)

        # --- Kalite kapısı: bağlıyken ölçüm yok -----------------------------
        if state == WLAN_STATE_CONNECTED and not args.zorla:
            sys.exit("\n[X] Laptop bir Wi-Fi agina BAGLI. Bagliyken olcumler hatali cikiyor.\n"
                     "    Gorev cubugundaki Wi-Fi simgesinden 'Disconnect' deyip tekrar calistirin.\n")

        print(f"\nNokta {args.nokta} - {args.scans} tarama (~{args.scans * args.wait:.0f} sn). "
              "Laptopu sabit tutun...")
        samples = defaultdict(list)
        rows = []
        for k in range(1, args.scans + 1):
            ts = datetime.now().isoformat(timespec="seconds")
            for r in scan_once(handle, guid, args.wait):
                if r["ssid"] not in KURUMSAL_SSID:
                    continue  # gizlilik: kişisel ağlar kaydedilmez
                prev = samples[r["bssid"]][-1]["host_ts"] if samples[r["bssid"]] else None
                r["taze"] = int(prev is None or r["host_ts"] != prev)
                samples[r["bssid"]].append(r)
                rows.append({"zaman": ts, "nokta": args.nokta, "x": args.x, "y": args.y, "z": args.z,
                             "not": args.note, "tarama": k,
                             **{f: r[f] for f in FIELDS if f in r}})
            print(f"  tarama {k}/{args.scans} tamam")
    finally:
        wlanapi.WlanCloseHandle(handle, None)

    if not rows:
        sys.exit("Hiç kurumsal ağ görülmedi. Wi-Fi açık mı?")

    # --- Kayıt: dosyanın sonuna ekle ------------------------------------------
    new_file = not os.path.exists(args.dosya)
    with open(args.dosya, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        w.writerows(rows)

    # --- Kısa özet: en güçlü 5 yayın ------------------------------------------
    ozet = sorted(((statistics.mean(x["rssi_dbm"] for x in v), b, v[0]) for b, v in samples.items()),
                  reverse=True)[:5]
    print("\nEn güçlü 5 yayın:")
    for mean, bssid, r in ozet:
        print(f"  {r['ssid']:<15} {bssid}  {r['band']:>3} GHz  {mean:6.1f} dBm")

    noktalar = set()
    with open(args.dosya, encoding="utf-8") as f:
        noktalar = {row["nokta"] for row in csv.DictReader(f)}
    konum = f"({args.x}, {args.y}, {args.z})" if args.x is not None else "(koordinatsiz)"
    print(f"\n[OK] Nokta {args.nokta} {konum} kaydedildi -> {args.dosya}  "
          f"(dosyada toplam {len(noktalar)} nokta)\n")


if __name__ == "__main__":
    main()

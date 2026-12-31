# Indoor Wi-Fi Signal Attenuation by Wall Type (2.4 / 5 GHz)

**Measurement tool, open data set, and a censored multi-wall path-loss model**

BM408 Wireless Network Technologies term project · Computer Engineering
Zehra Menekşe · Advisor: Dr. Vedat Marttin · Field support: BŞEÜ IT Department, Lect. Murat Özalp

![Heatmap](docs/sekiller/isi_haritasi_ornek.png)

## Summary

In the IT Department building, **3168 RSSI measurements at 99 points** were collected at 2.4 and 5 GHz from the organisation's 8 dual-band access points. A Windows tool was built to take measurements by clicking on the floor plan. The number of **shear-concrete walls, columns, and ordinary walls** between each point and each access point was computed from the layers of the architectural drawing. A **censored (Tobit) multi-wall model** — which also accounts for undetectable signals — was fitted to all the data.

| Parameter | 2.4 GHz | 5 GHz |
|---|---|---|
| Path-loss exponent *n* | 2.70 [2.25, 3.20] | 2.62 [2.13, 3.22] |
| Ordinary wall (dB) | 2.3 [1.5, 2.9] | 3.6 [2.9, 4.3] |
| Shear concrete (dB) | 3.7 [2.5, 5.3] | 3.1 [1.1, 5.5] |
| Column (dB) | 2.7 [1.0, 4.8] | 4.7 [2.7, 8.3] |
| Shadowing σ (dB) | 7.8 | 8.9 |

Brackets are 95% bootstrap confidence intervals.

**Extra finding:** between the two measurement days, the enterprise controller changed the network settings. AP2's 5 GHz channel moved from 40 to 44 and the signal changed by **+14 dB** at the same spot. The model therefore uses a separate intercept per access point and per day.

Details: [report](docs/rapor.pdf) · [presentation](docs/sunum.pdf)

## Repository structure

```
src/
  wifi_survey.py     Windows Native Wi-Fi API (wlanapi.dll) scan core, ctypes, no external libs
  harita_olcum.py    Click-to-measure interface on the floor plan (Tkinter)
  isi_haritasi.py    Day-corrected, smoothed heatmap
analiz/
  multiwall_model.py Censored multi-wall model, likelihood-ratio test, bootstrap
data/
  kat_plani.png                Plain floor plan from wall layers (no room names)
  kat_plani_duvar_turleri.png  Red: reinforced concrete (shear + columns), blue: ordinary wall
  kat_plani_olcum.csv          Measurements (eduroam only, anonymised BSSIDs)
  kat_plani_aplar.csv          Access-point positions (pixels) and anonymised BSSID roots
  kat_plani_olcek.json         Scale (29.9 px = 1 m)
docs/
  rapor.pdf · sunum.pdf · sorular.txt · sekiller/
```

## Installation

```bash
pip install -r requirements.txt
```

The measurement tool (`harita_olcum.py`) runs only on **Windows 10/11**; the analysis and heatmap run on any OS.

## Usage

**Reproduce the model:**
```bash
python analiz/multiwall_model.py --bootstrap 150
python analiz/multiwall_model.py --sinir -95   # sensitivity with a different detection floor
```

**Heatmap:**
```bash
cd data
python ../src/isi_haritasi.py kat_plani.png --bant 5
python ../src/isi_haritasi.py kat_plani.png --ap AP3
```

**Measure in your own building (Windows):**
```bash
python src/harita_olcum.py your_plan.png
```
1. In **Scale** mode, click two points of a known real distance.
2. In **Mark AP** mode, mark the access points.
3. In **Measure** mode, click where you are standing.

Wi-Fi must be on but **not connected** to any network; the tool skips measurement while connected, because RSSI reads incorrectly in the connected state.

## Data dictionary (`kat_plani_olcum.csv`)

| Column | Description |
|---|---|
| `zaman` | Scan timestamp |
| `tur` | Session label (`cerceve`, `tur1`, `tekrar`…) |
| `nokta_no`, `etiket` | Point number and optional label |
| `x_px`, `y_px` | Position on the plan (pixels; 29.9 px = 1 m) |
| `tarama` | Scan order at the point (1–3) |
| `bssid` | Anonymised BSSID; BSSIDs of the same physical AP share the `[3:-1]` part |
| `channel`, `band`, `rssi_dbm` | Channel, band (2.4 / 5) and received signal strength |
| `taze` | Whether the scan is fresh, not from the OS cache |

## Method notes

- **Day effect:** a separate intercept per access point and day (`A(AP, day)`). In the heatmap each point uses its most recent day; points measured only on the old day are corrected by the daily offset computed from shared points.
- **Censoring:** undetectable APs enter the model as "RSSI < ≈ −92 dBm". Since detection is not a sharp threshold, this floor is an approximation: absolute values shift over −90…−99 dBm (n 2.5–3.3), while the inter-band ordinary-wall difference is preserved (Table 4.2 in the report).
- **Columns:** ≤1.2 m square elements in the reinforced-concrete layer are separated as columns. Including columns significantly improves the model (χ² = 10.4 and 20.8); column and shear losses are statistically indistinguishable (p = 0.37 and 0.23).
- **Limitations:** shear-concrete loss is weakly identified because most links behind shear walls are undetectable. The censoring floor (≈ −92 dBm) is approximate. No spatial averaging was applied. A 2 m vertical offset between AP and device is assumed.

## Privacy and permission

- Measurements and the floor plan are shared **with the permission of the BŞEÜ IT Department**. The plan contains no room names or usage information.
- Only the organisation's eduroam broadcast was recorded. Personal networks never enter the data.
- Real MAC addresses of the access points are not published; they are replaced with anonymised addresses.

## References

- T. S. Rappaport, *Wireless Communications: Principles and Practice*, 2nd ed., 2002.
- COST Action 231, *Digital Mobile Radio Towards Future Generation Systems*, Final Report, 1999.
- W. C. Y. Lee, "Estimate of Local Average Power of a Mobile Radio Signal," *IEEE Trans. Veh. Technol.*, 1985.
- J. Tobin, "Estimation of Relationships for Limited Dependent Variables," *Econometrica*, 1958.

## License

Code: [MIT](LICENSE). Data and documents may be used with attribution.

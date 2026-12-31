# Suspicious Behaviour Detection from Micro & Macro Body Language

BM421 Machine Learning term project — **Zehra Menekşe** (Computer Engineering). Detects potential shoplifting behaviour from short store-camera clips using **only interpretable body-language features** extracted from skeleton key points (binary classification: normal / suspicious). No face or raw image is used.

## Overview
- **Data:** MNNIT Shoplifting dataset — 182 clips (90 normal, 92 suspicious), ~11 s average (Mendeley Data, CC BY 4.0).
- **Features:** 31 per clip — 12 macro (whole body) + 19 micro (hand/wrist).
- **Method:** MediaPipe Pose + Hands skeleton extraction → normalisation → 31 features → classic ML models.
- **Evaluation:** Grouped 5-fold cross-validation (to prevent person leakage).

## Results
| Model | F1 | Balanced Accuracy | ROC-AUC |
|-------|----|-------------------|---------|
| **SVM (RBF)** | **0.772** | 0.763 | 0.851 |
| Random Forest | 0.771 | 0.758 | 0.856 |
| Gradient Boosting | 0.761 | 0.758 | 0.823 |

- Best model: **SVM (RBF)**, F1 = 0.772. No significant difference vs. Random Forest (McNemar p = 1.00).
- **Ablation:** micro features (F1 = 0.749) are more discriminative than macro (0.696).
- **Early prediction:** F1 = 0.671 when only half the clip is seen.

## Repository structure
```
kod/supheli/      Python package (skeleton extraction, features, evaluation)
kod/tests/        Automated tests
notebooks/        Full-experiment notebook
veri/             Feature tables (CSV)
sonuclar/         Result tables, figures, trained model, executed notebook
rapor/            Project report (PDF)
sunum/            Presentation
```

## Running
```bash
pip install -r kod/requirements.txt
```
Run the full experiment via `notebooks/04_tam_deney.ipynb` with `VERI = 'hazir_mnnit'`.

## Data / License
Dataset: MNNIT Shoplifting (CC BY 4.0). This project uses only skeleton key points; no face/imagery is re-published.

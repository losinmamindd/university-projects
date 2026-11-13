# Graduation Project — YOLOv8 PPE Detection (Model Training)

Model training for my graduation design project (**BM328 Computer Engineering Design Project II**, Bilecik Şeyh Edebali University). The mobile app that uses this model lives in [losinmamindd/safeguard](https://github.com/losinmamindd/safeguard).

## Goal

Detect whether construction workers are wearing personal protective equipment (hard hat, safety vest, gloves, goggles, mask) in images and video.

## Approach

- **Model:** YOLOv8 (Ultralytics) with transfer learning
- **Dataset:** custom 14-class PPE dataset
- **Environment:** Google Colab (GPU), checkpoints saved to Google Drive
- **Metric:** mAP (mean Average Precision)

## Results

| Model | Epochs | mAP50 |
|---|---|---|
| YOLOv8m | 100 | 78.7% |
| YOLOv8l | 150 | 79.1% |
| **YOLOv8m (balanced, 80/20 sampling)** | **50** | **82.8%** (best) |

Balancing the classes during sampling improved results more than switching to the larger model did.

## Files

📓 The training notebook (`tasarim2.ipynb`) will be added here.

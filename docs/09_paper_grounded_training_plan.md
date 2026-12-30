# Paper-Grounded AI Training & Calibration Plan

This document maps techniques from the **73 deepfake detection papers** summarized in `docs/01`–`docs/05` directly into an executable fine-tuning workflow for **Venguard Jh Security — VeriTrace DF** (`veritrace_df/training/train_from_papers.py`).

> **Important distinction:** Research PDFs provide **architectures, loss functions, augmentation recipes, and benchmarks** — they do **not** contain image/video/audio training data. Training stronger neural weights requires real + synthetic datasets (listed below), ideally on a free GPU such as Google Colab or Kaggle T4.

## 1. Research Techniques Implemented in `train_from_papers.py`

| Paper Theme | Source Docs | Implementation |
|---|---|---|
| **Self-Blended Images (SBI)** (Shiohara & Yamasaki, CVPR 2022) | `docs/03_generalization_ssl_robustness.md` | `--sbi-prob` generates synthetic color/shift/blur blending boundaries on real images so the model generalizes across unseen generators. |
| **Social-Media Robustness** | `docs/03_generalization_ssl_robustness.md` | `--jpeg-prob` (quality 35–92) and `--blur-prob` simulate WhatsApp, Instagram, YouTube, and X re-encoding. |
| **Frequency & Spatial Representation** | `docs/02_surveys_spatial_freq.md` | Pairs ViT fine-tuning with the runtime 2D FFT spectral analyzer in `veritrace_df/forensics/spectral.py`. |
| **Calibration & Thresholding** | `docs/05_explainability_localization_security_realworld.md` | Computes **ECE (Expected Calibration Error)** alongside Accuracy, Precision, Recall, and F1 per epoch, with `--label-smoothing 0.05`. |
| **Web / WordPress Deployment** | `docs/07_veritrace_df_architecture.md` | `--export-onnx` writes a full-precision **FP32 ONNX** checkpoint (`opset 17`) compatible with Transformers.js and `veritrace_df`. |

## 2. Recommended Public Training Datasets (See `docs/01_datasets_competitions_tools.md`)

- **Visual / Face-Swap & Video:** FaceForensics++ (`FF++`), Celeb-DF v2, DFDC, DeeperForensics-1.0
- **Modern Diffusion / AI-Generated Images:** GenImage, DiffusionDB, CommunityForensics (Park & Owens, 2024 — 2.7M samples across 4,803 generators)
- **Audio Anti-Spoofing & Voice Cloning:** ASVspoof 2019 LA, ASVspoof 2021 PA/DF, ASVspoof 2024, WaveFake, MLAAD
- **Audio-Visual Sync:** FakeAVCeleb

## 3. Folder Layout

```text
dataset/
  train/
    real/   # authentic camera photos / real video frames
    fake/   # AI-generated or face-swapped frames
  val/
    real/
    fake/
```

## 4. Run Training (Recommended: Free Google Colab / Kaggle T4 GPU)

```bash
python -m veritrace_df.training.train_from_papers \
  --data-dir /content/dataset \
  --backbone prithivMLmods/Deep-Fake-Detector-v2-Model \
  --image-size 224 \
  --epochs 5 \
  --batch-size 16 \
  --sbi-prob 0.25 \
  --jpeg-prob 0.45 \
  --blur-prob 0.20 \
  --export-onnx ./artifacts/venguard_vision_fp32.onnx
```

## 5. Audio Anti-Spoofing Fine-Tuning Track

- Baseline MIT model: `clovaai/aasist` (`AASIST-L`, 85,306 parameters) + `ai8shiro/deepfake-audio-wav2vec2-ONNX` (Wav2Vec2, 92.8% ASVspoof 2021 PA).
- Fine-tune on ASVspoof 2019/2024 LA + WaveFake + domain-matched Arabic/English voice clips before exporting ONNX FP32 for the web scanner.

## 6. Next Evaluation Checklist (Before Replacing Live Weights)

1. Verify cross-dataset AUC / F1 on an **unseen** generator holdout (e.g. train on FF++ + SD1.5, test on Celeb-DF + FLUX/Sora).
2. Confirm **real-photo false-positive rate stays low** (<5%) after WhatsApp/Instagram JPEG compression.
3. Verify ECE improves or stays calibrated (`< 0.08`) before deploying the new ONNX checkpoint to WordPress and the Flask API.

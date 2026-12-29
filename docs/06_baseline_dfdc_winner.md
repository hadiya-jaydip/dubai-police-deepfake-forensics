# Baseline Visual Detector: `selimsef/dfdc_deepfake_challenge`

This project adopts [**selimsef/dfdc_deepfake_challenge**](https://github.com/selimsef/dfdc_deepfake_challenge) (MIT License, 1st-place DFDC winning approach by Selim Seferbekov) as the **Phase 1–2 baseline visual detector**.

## 1. Why This Baseline

- **Battle-tested real-world performance**: 1st-place winning architecture on the Kaggle Deepfake Detection Challenge (DFDC) across 2,000+ competing teams.
- **Permissive license**: MIT License — suitable for adaptation and extension in research and prototyping.
- **Modular pipeline**: Clean separation between face preprocessing, crop/landmark/SSIM-mask generation, fold splitting, multi-seed EfficientNet-B7 training, and video-level inference.

## 2. Core Technical Recipe

| Component | Configuration |
| :--- | :--- |
| **Face Detector** | MTCNN (`facenet-pytorch`) with resolution-adaptive scaling: `2x` (<300px), `1x` (300–1000px), `0.5x` (>1000px), `0.33x` (>1900px) |
| **Crop Margin & Size** | `30%` margin on each side of detected face bbox; resized to `380 × 380` |
| **Backbone Encoder** | `EfficientNet-B7` pretrained with ImageNet + **Noisy Student** (5 seeds ensembled in `train.sh`) |
| **Sampling** | `32` frames per video |
| **Video Aggregation** | `confident_strategy(pred, t=0.8)`: if `> sz/2.5` and `> 11` frames exceed `0.8`, average those high-confidence fake scores; if `> 90%` are `< 0.2`, average those low scores; otherwise mean of all frames |
| **Augmentations** | Albumentations: `ImageCompression(60–100)`, `GaussNoise`, `GaussianBlur`, `HorizontalFlip`, `IsotropicResize`, `PadIfNeeded`, `RandomBrightnessContrast` / `FancyPCA` / `HueSaturationValue`, `ToGray`, `ShiftScaleRotate`, plus Cutout / GridMask-style face-part dropout |
| **Hardware (Original)** | 4× Titan V (12 GB+ VRAM per GPU) with SyncBN and separate real/fake batch losses; reduce batch size for smaller GPUs |

## 3. Preprocessing Pipeline

```bash
# 1. Detect face bounding boxes on original videos
python preprocessing/detect_original_faces.py --root-dir DATA_ROOT

# 2. Extract face crops (30% margin) using original bboxes for paired fakes
python preprocessing/extract_crops.py --root-dir DATA_ROOT --crops-dir crops

# 3. Extract facial landmarks from saved crops
python preprocessing/generate_landmarks.py --root-dir DATA_ROOT

# 4. Generate SSIM difference masks between real and fake pairs
python preprocessing/generate_diffs.py --root-dir DATA_ROOT

# 5. Generate 16-split cross-validation folds
python preprocessing/generate_folds.py --root-dir DATA_ROOT --out folds.csv
```

## 4. Planned Upgrades for Our Forensic Platform

Because `dfdc_deepfake_challenge` is a **frame-by-frame RGB classifier** trained on DFDC (2019–2020), our roadmap extends it with modern forensic modules from our research notes:

| Limitation in Baseline | Upgrade Module (from `docs/`) |
| :--- | :--- |
| Frame-only (misses temporal flicker / lip-sync) | Add spatiotemporal branch (`TALL-Swin`, `AltFreezing`, `FTCN`) — see [02_surveys_spatial_freq.md](./02_surveys_spatial_freq.md) |
| RGB-only (misses upsampling/DCT/diffusion cues) | Add frequency & artifact branch (`NPR`, `FreqBlender`, `F3-Net`) — see [02_surveys_spatial_freq.md](./02_surveys_spatial_freq.md) |
| Lower cross-dataset generalization (e.g., Celeb-DF++, unseen diffusion) | Add `SBI` / `LAA-Net` / `UniversalFakeDetect` training & fusion — see [03_generalization_ssl_robustness.md](./03_generalization_ssl_robustness.md) |
| No audio or biological signal check | Add audio-visual & rPPG modules (`AVFF`, `LipFD`, `SLIM`, `DeepFakesON-Phys`) — see [04_multimodal_bio_identity.md](./04_multimodal_bio_identity.md) |
| No pixel-level localization or XAI | Add forgery mask localization & explainability (`TruFor`, `HiFi_IFDL`) — see [05_explainability_localization_security_realworld.md](./05_explainability_localization_security_realworld.md) |
| No adversarial/OSN defense | Add compression augmentation, backdoor auditing, and source attribution (`DNA-Det`) — see [05_explainability_localization_security_realworld.md](./05_explainability_localization_security_realworld.md) |

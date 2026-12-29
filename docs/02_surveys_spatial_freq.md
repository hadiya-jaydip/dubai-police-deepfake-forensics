# Surveys, Spatial/Texture, Spatiotemporal, Frequency & Depth-Based Deepfake Detection

> **Source Scope:** [Awesome-Deepfakes-Detection README.md](../README.md) — Sections: **Survey** (L290–299), **Spatiotemporal Based** (L300–318), **Frequency Based** (L319–335), **Depth Based** (L573–578), plus corresponding seminal & 2020–2024 CVPR/ICCV/ECCV/NeurIPS/ICML/IJCAI/AAAI/ACM MM papers (L124–289).
> **Local PDF Repository:** [pdfs/02_core/](../papers/INDEX.md) — **14 verified open-access PDFs (42.13 MB total)**, all confirmed valid (`%PDF-` magic header, >50 KB).

---

## 1. Master Inventory of Downloaded PDFs (14 PDFs, 42.13 MB)

| # | Paper (Short Name & Venue) | Backbone / Architecture | Core Signal / Modality | Key Datasets | Reported SOTA Highlights | Official GitHub | Local PDF |
|---|---|---|---|---|---|---|---|
| 1 | **Altuncu et al. Meta-Review** (*arXiv 2022*) | N/A (Survey) | Taxonomy, Metrics, Standards, Datasets, Competitions | 38+ datasets across image, video, audio, text, hybrid | 968% deepfake growth (7,964→85,047, 2018–2020); meta-review of 12 surveys (8 EN, 4 ZH); ISO/IEC 19795-1, 30107-1/3, TR 24029-1 | — | [survey_2022_deepfake_metareview.pdf](../papers/INDEX.md) (0.99 MB) |
| 2 | **NPR** (*CVPR 2024*, Tan et al.) | Lightweight ResNet-block CNN (**1.44M params**) | Spatial: Neighboring Pixel Relationships (`2×2` grid diff `w_i − w_1` capturing upsampling traces) | 28 generators (ForenSynths, 9 Self-Synth GANs, DIRE, Ojha, 5 Self-Synth Diff incl. Midjourney & DALL·E) | ProGAN-4-class train → **92.2% mean ACC** across 38 sub-testsets (ForenSynths **92.5/96.1**, 9 GANs **93.2/96.6**, DIRE Diff **95.3/99.8**, Ojha Diff **95.2/97.4**, 1000-step/MJ/DALLE **80.1/84.8**) | [NPR-DeepfakeDetection](https://github.com/chuangchuangtan/NPR-DeepfakeDetection) | [npr_cvpr2024.pdf](../papers/INDEX.md) (2.50 MB) |
| 3 | **Face X-Ray** (*CVPR 2020*, Li et al.) | HRNet (4-res concat → `256×256` sigmoid map) | Spatial: Blending boundary grayscale map (`B(i,j) = 4·M·(1−M)`) | FF++ (RAW/HQ/LQ), DFD, DFDC, Celeb-DF | Self-supervised **BI-only** FF++: DF **99.17**, F2F **98.57**, FS **98.21**, NT **98.13** (**98.52% Avg**); cross-dataset **BI-only →** DFD **93.47%**, DFDC **71.15%**, CDF **74.76%** (`FF++&BI →` DFD **95.40%**, DFDC **80.92%**, CDF **80.58%**); HQ/LQ **87.35% / 61.60% AUC** | — (reimpl: [AlgoHunt/Face-Xray](https://github.com/AlgoHunt/Face-Xray)) | [facexray_cvpr2020.pdf](../papers/INDEX.md) (1.47 MB) |
| 4 | **Multi-Attentional (MAT)** (*CVPR 2021*, Zhao et al.) | EfficientNet-B4 (`380×380`, `SL_t=L2, SL_a=L5`, `M=4` heads) + 3-layer Dense Texture Block + BAP | Spatial/Texture: Fine-grained multi-region attention + shallow feature residual `f − AvgPool(f)` | FF++ (HQ/LQ), Celeb-DF, DFDC | FF++ HQ **97.60% ACC / 99.29% AUC**, LQ **88.69% ACC / 90.40% AUC**; **DFDC test logloss 0.1679** (beats Selim 0.1983, NTechLab 0.1703!); cross-dataset FF++→CDF **67.44% frame AUC** | [yoctta/multiple-attention](https://github.com/yoctta/multiple-attention) | [multi_attention_cvpr2021.pdf](../papers/INDEX.md) (1.33 MB) |
| 5 | **CNNDetection** (*CVPR 2020*, Wang et al.) | ResNet-50 (ImageNet-pretrained, `224×224`) | Spatial: Universal CNN generator artifacts + JPEG/Gaussian Blur aug | ForenSynths (ProGAN 720K train → 11 CNN generators + StyleGAN2) | Mean AP across 11 generators: **No aug 90.1%**, **JPEG only 93.0%**, **Blur+JPEG(0.1) 92.6%** (DeepFake 89.0, StyleGAN 99.6, **StyleGAN2 zero-shot 99.1%**), **Blur+JPEG(0.5) 90.8%** | [PeterWang512/CNNDetection](https://github.com/PeterWang512/CNNDetection) | [cnndetection_cvpr2020.pdf](../papers/INDEX.md) (7.26 MB) |
| 6 | **TALL / TALL-Swin** (*ICCV 2023*, Xu et al.) | Swin-B (`[14,14,14,7]` windows, 86M, 47.5G FLOPs) | Spatiotemporal: 2×2 Thumbnail Layout (4 consecutive frames) + fixed-pos mask | FF++ (HQ/LQ), CDF, DFDC, FSh, DFo | Cross-dataset **90.79% CDF**, **76.78% DFDC**, **99.67% FSh**, **99.62% DFo** (**91.71% Avg**); FF++ HQ **98.65% ACC / 99.87% AUC**; DFo robustness **97.1% Avg AUC** | [rainy-xu/TALL4Deepfake](https://github.com/rainy-xu/TALL4Deepfake) | [tall_iccv2023.pdf](../papers/INDEX.md) (3.62 MB) |
| 7 | **AltFreezing** (*CVPR 2023*, Wang et al.) | 3D ResNet-50 (27.2M) / 3D R101 | Spatiotemporal: Alternating spatial (`1×K×K`) vs temporal (`K×1×1`) weight freezing (`Is:It = 20:1`) + fake clip gen | FF++ (c23), CDF-v2, DFD, FSh, DFo | Cross-dataset **89.5% CDF**, **98.5% DFD**, **99.4% FSh**, **99.3% DFo** (**96.7% Avg AUC**); 3D R101 reaches **90.4% CDF**; leave-one-out FF++ **98.6% Avg** | [ZhendongWang6/AltFreezing](https://github.com/ZhendongWang6/AltFreezing) | [altfreezing_cvpr2023.pdf](../papers/INDEX.md) (1.17 MB) |
| 8 | **FTCN** (*ICCV 2021*, Zheng et al.) | 3D R50 (`Kt×1×1` kernels only, 26.6M) + 1-layer Temporal Transformer | Spatiotemporal: Pure short-term + long-range temporal coherence (no pretraining!) | FF++ (HQ), CDF-v2, DFDC-P, FSh, DFo | Leave-one-out FF++ **99.7% Avg AUC** (DF 99.9, FS 99.9, F2F 99.7, NT 99.2); cross-dataset **86.9% CDF**, **74.0% DFDC**, **98.8% FSh**, **98.8% DFo** (**89.6% Avg**) | [yinglinzheng/FTCN](https://github.com/yinglinzheng/FTCN) | [ftcn_iccv2021.pdf](../papers/INDEX.md) (1.12 MB) |
| 9 | **F3-Net** (*ECCV 2020*, Qian et al.) | Two-stream Xception (or SlowFast-R101) + MixBlock cross-attention | Frequency: DCT **FAD** (3 learnable band-pass→IDCT) + **LFS** (10×10 SWDCT, stride 2, 6 bands) | FF++ (RAW / HQ / LQ) | Xception FF++ LQ **90.43% ACC / 0.933 AUC**, HQ **97.52% / 0.981**, RAW **99.95% / 0.998**; SlowFast LQ **93.02% / 0.958**, HQ **98.95% / 0.993**, RAW **99.99% / 0.999** | — (reimpl: [Leminhbinh0209/F3Net](https://github.com/Leminhbinh0209/F3Net)) | [f3net_eccv2020.pdf](../papers/INDEX.md) (8.30 MB) |
| 10 | **GANDCTAnalysis** (*ICML 2020*, Frank et al.) | Ridge/LASSO + 4-layer shallow CNN (~170K params = 1.9% of Yu et al.) | Frequency: Type-II 2D-DCT log-scaled full spectrum | FFHQ/StyleGAN, Stanford Dogs, LSUN Bedrooms, CelebA | FFHQ vs StyleGAN **100.00% ACC** linear sep (vs 75.78% pixel); 5-class source ID **99.64% LSUN / 99.07% CelebA**; 20%-data drop only **−0.50%** (vs −13.13% pixel) | [RUB-SysSec/GANDCTAnalysis](https://github.com/RUB-SysSec/GANDCTAnalysis) | [gandct_icml2020.pdf](../papers/INDEX.md) (5.49 MB) |
| 11 | **SPSL** (*CVPR 2021*, Liu et al.) | Shallow Xception (Blocks 1–3 + Block 12 only) | Frequency+Spatial: 4-ch `RGB + IDFT(|Phase|)` capturing upsampling artifacts | FF++ (c0/c23/c40), Celeb-DF | Cross-dataset FF++→CDF **76.88% AUC** (+11.7% over F3-Net's 65.17%); FF++ **96.91% AUC**; HQ/LQ ACC **91.50% / 81.57%**; big multi-class recall gain on NT (**81.72%** vs 74.83% c23) | — | [spsl_cvpr2021.pdf](../papers/INDEX.md) (1.07 MB) |
| 12 | **FreqBlender** (*NeurIPS 2024*, Li et al.) | FPNet (shared enc + 3 PixelShuffle decs) + EfficientNet-B4 (plug-and-play) | Frequency Data Aug: Adaptive DCT parsing (`Sem`/`Str`/`Noi`) + blending structural freq of fakes | FF++ (c23/LQ), CDF, DFDC, DFDCP, FFIW | **Real-only training** (+SBI, α=0.2): **94.59% CDF**, **74.59% DFDC**, **87.56% DFDCP**, **86.14% FFIW**; cross-manip FF++ **96.13% Avg** (+3.89% over SBI-c23) | [OUC-VAS/FreqBlender](https://github.com/OUC-VAS/FreqBlender) | [freqblender_neurips2024.pdf](../papers/INDEX.md) (4.60 MB) |
| 13 | **DepthFake** (*arXiv 2022*, Maiano et al.) | FaceDepth (MobileNet MDE) + Xception / ResNet50 / MobileNet-V1 | Depth+RGB: 4-ch `RGBD` & 2-ch `GrayD` concatenated monocular depth (0.3–5.0m→0–255) | FF++ (DF, F2F, FS, NT, FULL) | Xception RGBD **91.93% frame ACC** (+5.13% over RGB 86.80%), **93.00% video ACC** (+6.00%); NT boosted **+8.22% Xception** / **+11.79% MobileNet**; minimal overhead (+0.007 GFLOPs) | — | [depthfake_2022.pdf](../papers/INDEX.md) (2.01 MB) |
| 14 | **Exploring Depth (FDMT+MDA)** (*arXiv 2022 / AAAI 2023*, Wang et al.) | FDMT (12-block ViT, 14×14 patches) + Multi-head Depth Attention into Xception B7 | Depth+RGB: Patch-wise local depth anomalies (fake=0, bg=λ=50, real=D+λ) + cross-attention | FF++ (c23/c40), Celeb-DF | Cross-dataset FF++(c23)→CDF **80.88% AUC** (+6.66% over PD-Xception 74.22%); FF++ c40 **+1.66–1.97% ACC** over Xception (NT 72.32% vs ADD 68.53%); boosts R50 **+5.75% AUC** on CDF | — | [exploring_depth_2022.pdf](../papers/INDEX.md) (1.21 MB) |

> **Verification Note on Read Coverage:** **All 14 of 14 downloaded PDFs (#1 through #14)** were directly extracted and read via `read_file` (`DocumentOptions: {ContentLayers: ["page_text"]}`). Every metric in the master table and paradigm deep dives below comes directly from the source PDFs (except non-downloaded/paywalled papers in catalog tables, which are sourced from accessible abstracts/search summaries and marked accordingly).

---

## 2. Survey Synthesis & Taxonomy Evolution

### 2.1 Deep Meta-Review: Altuncu, Franqueira & Li (*arXiv 2022*, [PDF](../papers/INDEX.md))
The only English+Chinese bilingual systematic meta-review in this collection (searched Scopus: 41 EN surveys; COJ: 15 ZH surveys → selected **8 EN + 4 ZH surveys** from 2020–2021).

* **Scale & Growth:** Citing Deeptrace/Sensity reports, deepfake videos online jumped from **7,964 (Dec 2018) → 14,678 (Jul 2019) → 85,047 (Dec 2020)** — a **968% increase in 2 years**.
* **Definitional Gap:** Academic surveys often restrict "deepfake" to *deep-learning face swaps* (e.g., Tolosana et al., Deshmukh & Wankhade, Younus & Hasan), whereas legislation (US 2018 Malicious Deep Fake Prohibition Act; 2019 DEEP FAKES Accountability Act) defines it by *deception + technical means* without requiring DL (sweeping in "shallowfakes"/"cheapfakes"). The authors advocate adopting **"deep synthesis"** (2020 Tencent AI White Paper) to separate benign tech from malicious "deepfakes".
* **Evaluation Metrics & Formal Standards:**
  * **Binary metrics:** Precision/Recall (plus weighted precision `wP` for natural class imbalance), TPR/CDR, FPR/FAR, TNR, FNR, EER/CER *(note: EER is discouraged when FP vs FN costs differ asymmetrically, e.g., election disinformation)*, Accuracy, `Fβ`/`F1`, ROC-AUC, and **Log Loss** (BCELoss, used by DFDC & DeeperForensics Challenge).
  * **Perceptual Quality Assessment (PQA):** Subjective **MOS** (ITU-T P.800.1 / P.910) vs objective FR (`MSE`, `PSNR`, `SSIM`), RR, and NR metrics.
  * **Key Standards:** `ISO/IEC TR 24029-1:2021` (NN robustness), `ISO/IEC DTS 4213` (ML classification assessment), `ISO/IEC AWI TS 5471` (AI quality), **`ISO/IEC 19795-1:2021`** (biometrics — *deprecates single-number EER/AUC*), and **`ISO/IEC 30107-1/3:2016-17`** (PAD metrics: **APCER** = FPR, **NPCER/BPCER** = FNR, **ACER** = (APCER+BPCER)/2).
  * **Audio Tandem Metric:** **t-DCF** (`C1 * P_miss + C2 * P_fa`) from ASVspoof 2019, evaluating the countermeasure *as a gate* in front of an ASV verifier.
* **Survey Taxonomy Matrix (Table 4 of Li et al., reproduced in Meta-Review p. 25):**

| Detection Family | Core Characteristics | Primary Weaknesses / Failure Modes |
|---|---|---|
| **Image forensics based** | More mature, more explainable | Image-only; vulnerable to lossy compression |
| **Biological signals based** | Specific physiological/local cues | High error rate under lossy compression; cues may be absent |
| **Image forgery detection based** | Local info, effective on low-quality fakes | Less generalizable, lower overall accuracy |
| **GAN-fingerprinting based** | Generator-specific spectral/noise imprints | Strong data & algorithm dependency; poor generalization |
| **Data-driven (DNN)** | Big data, rich features, high intra-dataset acc | Data-dependent; brittle on unseen generators & social-media compression |

* **Meta-Review Key Recommendations:** (1) Multi-signal **fusion** (frame→video + audio-visual + cross-method ensembles), (2) realistic datasets modeling **social media laundering**, (3) **lightweight** edge/IoT detectors, (4) reframing as **multi-class / multi-label / local** detection rather than naive binary classification, and (5) **active defenses** (digital watermarking, provenance/blockchain).

### 2.2 Complete Catalog of Assigned Survey Papers (README L290–299)

| Survey Paper | Venue / Year | Access | Key Scope & Distinguishing Contribution |
|---|---|---|---|
| *Deepfake: Definitions, Performance Metrics and Standards, Datasets and Benchmarks, and a Meta-Review* (Altuncu, Franqueira, Li) | *arXiv* 2022 (`2208.10913`) | **Downloaded** | Bilingual (EN+ZH) meta-review of 12 surveys, formal ISO/IEC/ITU standards, 38 datasets, 10+ competitions (incl. CSIG, Xiamen AI, DFGC, VCC, ASVspoof) |
| *Deepfakes Generation and Detection: State-of-the-art, open challenges, countermeasures, and way forward* (Masood et al.) | *Applied Intelligence* 2022 (Springer) | Paywalled/Web summary | Comprehensive end-to-end review covering both **audio and video** generation tools/ML, public datasets, evaluation standards, open challenges, and countermeasures |
| *DeepFake Detection for Human Face Images and Videos: A Survey* (Malik et al.) | *IEEE Access* Vol. 10, 2022 | Web summary | Categorizes face deepfake creation (identity swap, reenactment, attribute editing, entire synthesis), dataset trends, DNN detection paradigms, and generalization bottlenecks |
| *Deepfake Detection: A Systematic Literature Review* (Rana et al.) | *IEEE Access* 2022 | Web summary | Systematic Literature Review (SLR) of **112 papers (2018–2020)** across 4 paradigms: deep learning, classical ML, statistical methods, and **blockchain** countermeasures |
| *A Survey on Deepfake Video Detection* (Yu, Xia, Fei, Lu) | *IET Biometrics* 2021 | Web summary | Focuses specifically on **video** generation (GANs/autoencoders) and spatial, temporal, and physiological anomaly detection from a biometric/PAD security lens |

---

## 3. Paradigm Deep Dive 1: Spatial, Texture & Gradient Forensics

> *Shift from memorizing generator-specific pixels (2019) → learning universal blending/upsampling/gradient traces (2020–2024).*

### 3.1 Core Downloaded Papers (Directly Extracted from Local PDFs)

* **CNNDetection** (*CVPR 2020*, Wang et al., [PDF](../papers/INDEX.md), [GitHub](https://github.com/PeterWang512/CNNDetection))
  * **Core insight:** A standard **ResNet-50** (ImageNet-pretrained, `224×224` crop) trained on just **one** CNN generator (**ProGAN**, 20 LSUN classes, 720K train images) generalizes out-of-the-box to 11 unseen CNN-based generators (`StyleGAN`, `BigGAN`, `CycleGAN`, `StarGAN`, `GauGAN`, `CRN`, `IMLE`, `SITD`, `SAN`, `DeepFake`) — and even newly released **StyleGAN2 (`99.1% AP`)**!
  * **Training & Aug Recipe (Table 2 & 4):** Random flip + `224×224` crop + Gaussian blur (`σ~U[0,3]`) + JPEG compression (`Q~U{30..100}` via OpenCV/PIL).
    * **Mean AP across 11 generators:** No aug `90.1%` (BigGAN 72.2, GauGAN 67.0, DeepFake **98.2**, SAN **93.6**) | Blur only `84.4%` | **JPEG only `93.0%`** | Blur+JPEG(0.5) `90.8%` | **Blur+JPEG(0.1) `92.6%`** (StyleGAN 99.6, BigGAN 84.5, CycleGAN 93.5, StarGAN 98.2, DeepFake **89.0**, StyleGAN2 **99.1%**).
    * **Diversity > Dataset Size:** Increasing LSUN classes `2→4→8→16→20` jumps mAP **`81.3→85.4→87.9→91.4→90.8%`** (saturates at ~16 classes), whereas cutting dataset size from 100%→10% only drops `90.8→87.8%` (−3.0%!).
  * **Failure mode:** Augmentation *hurts* pure super-resolution (`SAN`: `93.6→63.9%` at 0.5) and **chance performance on classic Photoshop Face-Aware Liquify** edits; requires CNN upsampling artifacts (non-CNN / heavily laundered media bypass it).

* **Face X-Ray** (*CVPR 2020*, Li et al., [PDF](../papers/INDEX.md))
  * **Core insight:** Instead of detecting *generator artifacts*, detect the **universal blending boundary** shared by almost all face-swap/reenactment pipelines (`I_M = M⊙I_F + (1−M)⊙I_B`). Predicts a grayscale **Face X-Ray** map `B_{i,j} = 4·M_{i,j}·(1−M_{i,j}) ∈ [0,1]` (peaks at `M=0.5`; blank zeros for real images). Always uses a **soft mask** (`3×3` Gaussian blur on binary mask).
  * **Architecture & Loss:** **HRNet** concatenates all 4 multi-resolution streams at `64×64` → `1×1` conv → bilinear upsample `256×256` sigmoid → GAP + FC + softmax. Total loss **`L = λ·L_b + L_c` with `λ = 100`** (`λ=0`: 94.5% vs `λ=100`: 98.5% AUC). Trained 200K iters (50K frozen warm-start + 150K FT), batch 32, Adam `2e-4`→0.
  * **Self-supervised BI Training Data (Real-Only!):** Match 100 nearest real faces by facial landmarks → convex hull mask → piecewise affine deformation (4×4 grid) + random Gaussian blur → RGB-mean color correction → dynamic alpha blending.
  * **Exact Results from PDF (Tables 1, 2, 5, 7):**
    * **BI-only (zero fake data!) on FF++:** DF **99.17%**, F2F **98.57%**, FS **98.21%**, NT **98.13%** (**98.52% Avg**).
    * **Unseen datasets (Table 2, AUC / AP / EER):** `BI-only` → DFD **93.47 / 87.89 / 12.72**, DFDC **71.15 / 73.52 / 32.62**, CDF **74.76 / 68.99 / 31.16**; `FF++ & BI` → DFD **95.40 / 93.34 / 8.37**, DFDC **80.92 / 72.65 / 27.54**, CDF **80.58 / 73.33 / 26.70** (vs Xception FF++→CDF **36.19%**!).
    * **Cross-blending generalization (Table 7, train alpha):** Alpha `99.46%`, **Poisson `94.62%`**, Deep blending (GP-GAN) **`99.90%`**.
    * **Ablation (Table 5, FF++ / DFD):** w/o mask deformation `93.92 / 85.89%`, w/o color correction `96.21 / 89.91%`, full **`98.52 / 93.47%`**.
  * **Failure mode (Sec. 6):** Collapses under heavy compression — FF++ **HQ `87.35%` → LQ `61.60%` AUC**; also blind to **entirely synthetic images** (no blending step).

* **Multi-Attentional Deepfake Detection (MAT)** (*CVPR 2021*, Zhao et al., [PDF](../papers/INDEX.md), [GitHub](https://github.com/yoctta/multiple-attention))
  * **Core insight:** Reformulates deepfake detection as **fine-grained classification** with 2 classes. Integrates (1) **`M=4` spatial attention heads** at deep layer `SL_a = L5` (1×1 conv + BN + ReLU), (2) **Textural Feature Enhancement** at shallow layer `SL_t = L2` (`T = f(I) − AvgPool(f(I))` fed to a 3-layer DenseBlock), and (3) **bidirectional Bilinear Attention Pooling (BAP)** with **normalized average pooling** (`v_k = Σ F_k / ||Σ F_k||_2`).
  * **Regularization & Aug:** **Regional Independence Loss (RIL)** (`L = L_CE + L_RIL`; intra-margin `m_in = 0.05` real / `0.10` fake, inter-margin `m_out = 0.2`) prevents head collapse; **Soft Attention-Guided Data Augmentation (AGDA)** randomly blurs (`resize 0.3, σ=7`) one attended map so heads learn diverse cues.
  * **Training recipe:** RetinaFace aligned `380×380`, **EfficientNet-B4**, Adam (lr `1e-3`, WD `1e-6`), batch 48, 4× RTX 2080Ti.
  * **Exact Results from PDF (Tables 2, 3, 4, 6):**
    * **FF++ (Table 2):** HQ **97.60% ACC / 99.29% AUC** (Xception backbone: 96.37 / 98.97); **LQ `88.69% ACC / 90.40% AUC`** (trails F3-Net's 90.43 / 93.30 by ~1.7% because heavy compression wipes spatial textures).
    * **DFDC Test Set Logloss (Table 3, team WM):** **`0.1679`** — beats NTechLab (`0.1703`), Eighteen Years Old (`0.1882`), Selim Seferbekov (`0.1983`), The Medics (`0.2157`)!
    * **Cross-dataset (FF++ HQ → Celeb-DF, Table 4, 30 frames/video):** **`67.44%` AUC** (FF++ `99.80%`; vs Two-Branch `73.41%`).
    * **Ablation (Table 6, FF++ HQ / CDF):** Baseline `96.74 / 64.86` → `+RIL` `97.38 / 65.85` → **`+RIL + Soft AGDA` `97.60 / 67.44`** (beats Hard AGDA `97.24 / 64.40` & AMS `96.78 / 66.42`).
  * **Failure mode:** Explicitly notes sensitivity to heavy compression blurring shallow textures, and weaker zero-shot transfer compared to temporal/blending methods.

* **NPR — Neighboring Pixel Relationships** (*CVPR 2024*, Tan et al., [PDF](../papers/INDEX.md), [GitHub](https://github.com/chuangchuangtan/NPR-DeepfakeDetection))
  * **Core insight:** Beyond global frequency spectra, **up-sampling layers** (`l=2` scale) inside *both* GANs and Diffusion U-Net/LDM decoders induce strong **local spatial interdependence** among neighboring pixels via `I = conv(up(x))` translation invariance. NPR extracts relative differences inside every `2×2` grid: **`v̂_I = {w_1−w_j, ..., w_4−w_j}`** (`l=2, j=1` default).
  * **Architecture & Training:** Remarkably **lightweight custom CNN with ResNet blocks — only `1.44M` parameters!** Adam (lr `2e-4`, batch 32, RTX 3090), trained strictly on **4-class ProGAN `(car, cat, chair, horse)`** from ForenSynths!
  * **Exact Results across 28 Generators / 38 Sub-testsets (Tables 1–6):**

| Benchmark Suite (# Generators) | CNNDet | Patchfor | F3-Net | LGrad | Ojha (CLIP) | **NPR (1.44M)** |
|---|---|---|---|---|---|---|
| ForenSynths (8: ProGAN→DeepFake) | 67.1 / 86.9 | 80.7 / 87.1 | 80.4 / 86.2 | 86.1 / 91.5 | 89.1 / **98.3** | **92.5** / 96.1 |
| Self-Synth GANs (9: AttGAN→STGAN) | 62.3 / 82.9 | 90.1 / 95.4 | 75.4 / 93.1 | 68.6 / 80.8 | 77.6 / **98.8** | **93.2** / 96.6 |
| DIRE Diffusions (8: ADM→SDv2) | 51.0 / 79.8 | 78.1 / 97.8 | 85.8 / 99.0 | 88.2 / 98.5 | 74.4 / 91.7 | **95.3 / 99.8** |
| Ojha Diffusions (8: DALLE/Glide/LDM) | 52.8 / 67.4 | 86.8 / 97.2 | 79.1 / 86.5 | 90.9 / 97.2 | 86.9 / 94.5 | **95.2 / 97.4** |
| Self-Synth Diff (1000-step, MJ, DALLE) | 49.9 / 52.7 | 57.1 / 61.6 | 65.5 / 72.9 | 64.2 / 74.3 | 66.4 / 73.9 | **80.1 / 84.8** |
| **Overall Mean ACC (38 sub-testsets)** | 57.3% | 80.6% | 78.1% | 80.5% | 79.8% | **92.2%** (+11.6%!) |

  * **Key Highlights:** Trained on ProGAN (nearest-neighbor), NPR still detects **SDv1 (97.4/99.8)**, **SDv2 (93.8/100.0)**, **Midjourney (77.4/81.9)**, and **DALL·E (80.7/83.0)** from Discord! Ablation (Tab. 7): `2×2` (`92.5%`) beats `3×3` (`89.4%`); `w_1` (`92.5%`) > `w_4` (`91.4%`) > `w_3` (`91.0%`) > `max` (`90.9%`) > `avg` (`88.3%`).
  * **Failure mode:** Relies on intact local `2×2` pixel-grid relationships — heavy resizing, downsampling, blur, or OSN re-compression can erase local upsampling signatures (note lowest individual subset: ForenSynths DeepFake `77.4/86.2` and Discord Midjourney `77.4/81.9`).

### 3.2 Additional Key Spatial/Texture/Gradient Papers (from README L124–289)
* **LGrad** (*CVPR 2023*, Tan et al., [GitHub](https://github.com/chuangchuangtan/LGrad)): Uses a *frozen* pretrained CNN (e.g., StyleGAN-bedroom discriminator or ResNet-50) as a transformation model to convert images into **input-space gradients**, shifting detection from *data-dependent* to *transformation-model-dependent*. Reported cross-model mean across 8 datasets (ProGAN, StyleGAN/2, BigGAN, CycleGAN, StarGAN, GauGAN, Deepfake): **86.3% ACC / 92.7% AP** (ProGAN 99.4/99.9, StyleGAN 96.0/99.6, StyleGAN2 93.8/99.4, StarGAN 99.5/100.0, Deepfake 66.7/77.9). Trade-off: extra backward-pass latency per image at inference time.
* **Gram-Net (Global Texture Enhancement)** (*CVPR 2020*, Liu et al.): Inserts **Gram matrix** global texture statistics blocks inside a CNN; captures generator texture deviations robust to JPEG compression, blur, and downsampling across GANs.
* **Patch-Forensics** (*ECCV 2020*, Chai et al.): Truncates ResNet/Xception to restrict receptive fields to local patches; achieves **69.6% CDF / 81.8% DFo / 81.7% FF++ LOO Avg**, inspiring both SPSL's shallowing and AltFreezing's spatial constraints.
* **LAA-Net** (*CVPR 2024*, [GitHub](https://github.com/10Ring/LAA-Net)), **FFD** (*CVPR 2020*, [GitHub](https://github.com/JStehouwer/FFD_CVPR2020)), **3D Decomposition** (*CVPR 2021*, Zhu et al.), **Second-Order Local Anomaly (SOLA)** (*CVPR 2022*, Fei et al.), **RECCE** (*CVPR 2022*, FF++ HQ **97.06% / 99.32%**, LQ **91.03% / 95.02%**).

---

## 4. Paradigm Deep Dive 2: Spatiotemporal Based

> *Core thesis: Frame-by-frame forgery generation introduces short-term flickering & long-range appearance discontinuity (moles/wrinkles popping in and out), which generalize far better across unseen methods and compression than fragile pixel textures.*

### 4.1 FTCN — Fully Temporal Convolution Network (*ICCV 2021*, Zheng et al., [PDF](../papers/INDEX.md), [GitHub](https://github.com/yinglinzheng/FTCN))
* **Core diagnosis (t-SNE evidence, Fig. 2):** A naive 3D ResNet-50 **cheats by latching onto spatial artifacts** (separating DF/FS/F2F/NT into distinct clusters even when trained as a single "fake" class), destroying cross-method generalization.
* **Architecture (2 stages, 26.6M params, ZERO pretraining & ZERO extra data):**
  1. **FTCN (3D R50 backbone):** Replaces every `3DConv(Kt, Kh, Kw, St, Sh, Sw)` with **`3DConv(Kt, 1, 1, 1, 1, 1)`** (plus MaxPool when `Sh/Sw > 1`). Restricts spatial kernel size strictly to **`1×1`**, forcing the network to extract *pure temporal flickering* features! Input: `32 × 224 × 224` → outputs `2048 × 16 × 1 × 1`.
  2. **Temporal Transformer (TT):** Single standard Transformer Encoder layer (`L=1`, **12 heads, hidden 1024, MLP 2048**, GELU) with `[CLS]` token + 1D learnable pos-embeddings to capture **long-range temporal incoherence** (gradual wrinkle/mole disappearance). More layers (`L=2,3`) hurt generalization (98.9% → 98.5% → 98.2%).
* **Training recipe:** FF++ HQ, clip length 32 frames, SGD + momentum, batch 32, warm-up 0.01→0.1 (10 ep), cosine decay→0 (90 ep), WD `1e-4`.
* **Key Quantitative Results:**
  * **Leave-one-out FF++ (HQ) Video AUC:** DF **99.9%**, FS **99.9%**, F2F **99.7%**, NT **99.2%** → **99.7% Avg** (beats Face X-ray 94.9%, LipForensics 97.1%).
  * **Cross-dataset (FF++ HQ →):** CDF **86.9%**, DFDC **74.0%**, FSh **98.8%**, DFo **98.8%** (**89.6% Avg**).
  * **Clip-size ablation (train F2F):** 8→87.7%, 16→96.4%, **32→97.5%**, 64→97.9% (32 chosen for alignment/cost balance).
  * **Spatial-leakage ablation:** `3D R50` (80.0/89.5/100/91.6 = **90.3%**) vs `3D R50-Spatial` (**77.7%**) vs `FTCN-FK5` (**95.1%**) vs `FTCN-FK3` (**96.8%**) vs `FTCN-Shuffle` (spatially scrambled pixels, **95.8%!**) vs **`FTCN` (97.5%)**.
  * **Zero-annotation localization:** Sliding-window masking test reveals temporally incoherent face patches without any mask labels.
* **Robustness & Failure Mode:** DFo 5-level perturbation avg **89.5% AUC** (weak on **Gaussian Noise: 53.1%**, strong on Blur 95.8%, Pixelate 98.2%, Compress 86.4%). Vulnerable to **temporally coherent video-level generators** and large head motions across 32–64 frames that degrade face alignment.

### 4.2 AltFreezing (*CVPR 2023*, Wang et al., [PDF](../papers/INDEX.md), [GitHub](https://github.com/ZhendongWang6/AltFreezing))
* **Core insight:** Throwing away spatial kernels (FTCN) leaves **spatial-only forgeries** exposed (e.g., temporally coherent video generators). Yet naively training a full 3D CNN causes it to lazily rely on "easy" spatial artifacts. **AltFreezing** forces *one* 3D ConvNet to master **both** modalities with **zero extra parameters/FLOPs**.
* **Method:**
  1. **Alternating Weight Freezing:** Splits 3D ResNet-50 (`27.2M` params; `3×1×1` temporal + `1×3×3` spatial bottlenecks) into `θ_S` (`1×Kh×Kw`) and `θ_T` (`Kt×1×1`). `1×1×1`, linear, and BN layers remain shared/updated. Alternately freezes `θ_S` for **`I_s`** iterations and `θ_T` for **`I_t`** iterations. Optimal ratio **`I_s : I_t = 20 : 1`** (freezing spatial 20× longer because spatial cues converge faster!).
  2. **Fake Clip Generation (video-level data aug):**
     * *Temporal-only fake clips:* **Temporal Dropout** (drop random frames, shift forward, zero-pad tail) & **Temporal Repeat** (repeat random frames, shift back, truncate).
     * *Spatial-only fake clips:* **Clip-Level Blending** (`V_i = V_f^i * M + V_b^i * (1−M)` with a *fixed* mask across all `L` frames of two temporally coherent real clips — avoids creating frame-level flicker!).
* **Training recipe:** RetinaFace alignment (4× bbox area, aligned to mean face across 32 frames, 224×224), 3D R50 trained **from scratch**, 1k epochs, SGD (lr 0.05 cosine decay, batch 32), 2× RTX 3090.
* **Key Quantitative Results:**
  * **Cross-dataset (FF++ c23 →):** CDF-v2 **89.5%** (3D R101: **90.4%**), DFD **98.5%**, FSh **99.4%**, DFo **99.3%** → **96.7% Avg AUC** (+2.0% over FTCN 94.7%).
  * **Leave-one-out FF++:** DF **99.8%**, FS **99.7%**, F2F **98.6%**, NT **96.2%** (**98.6% Avg**).
  * **Hard diagnostic sets (Tab. 5):** On synthetic *Temporal-only* / *Spatial-only* test sets: FTCN `74.8 / 75.8 (75.3)`, vanilla 3D R50 `76.5 / 71.5 (74.0)`, **AltFreezing `80.6 / 84.5 (82.6)`** — beating FTCN *even on temporal-only fakes!*
  * **Image-level vs Video-level aug (Tab. 7):** No aug `86.4% CDF`, **image-level SBI aug *hurts* 3D CNN (`78.6% CDF`, −7.8%!)**, video-level fake clip aug boosts to **`89.5% CDF` (+3.1%)**.
  * **Real-world test:** Outperforms 3D R50 and FTCN on *Ctrl Shift Face* YouTube deepfakes.
* **Failure Mode:** Heavy compression degrades accuracy; misses manual Photoshop/artist edits; **1,000 epochs** of 3D R50 training is compute-heavy.

### 4.3 TALL / TALL-Swin (*ICCV 2023*, Xu et al., [PDF](../papers/INDEX.md), [GitHub](https://github.com/rainy-xu/TALL4Deepfake))
* **Core insight:** Eliminates 3D-CNN/Video-Transformer compute bloat by packing temporal information into the **2D spatial plane** at **zero extra parameters and zero extra FLOPs**!
* **Thumbnail Layout (TALL):** Sample `N=8` clips densely, each with `t=4` consecutive frames (MTCNN + 30% crop margin). Resize to `112×112` sub-images and tile into a **`2×2` forward-ordered `224×224` thumbnail**. Apply a **fixed-position random square mask** (Cutout-style) across all 4 frames inside a clip — preventing seams, forcing reliance on complementary cues and cross-frame inconsistencies.
* **TALL-Swin:** ImageNet-21K **Swin-B** (`86M` params, **`47.5G` FLOPs** — **13× cheaper than ViViT's 628G!**), expanding shifted window sizes to **`[14, 14, 14, 7]`** so Stages 1–3 attend *across* sub-image boundaries (spatiotemporal mixing) and Stage 4 computes global attention. Complexity: `Ω_TALL-Swin = TNC² + ½TPNC` vs `Ω_ViViT = 4TNC + 2T²N²C`.
* **Training recipe:** Adam, lr `1.5e-5`, batch 4, cosine decay + 10-epoch linear warmup, CE loss.
* **Key Quantitative Results:**
  * **Model-agnostic plug-in gains (FF++ HQ → CDF / DFDC):** ResNet-50 `76.38→80.90 / 64.01→65.54` (25.5G), EffNet-B4 `78.19→83.37 / 66.81→67.15` (8.3G!), ViT-B `82.33→86.58 / 72.64→74.10` (55.4G), **Swin-B `83.13→90.79 / 73.01→76.78` (+7.66% CDF!)**.
  * **Intra-dataset FF++:** HQ **98.65% ACC / 99.87% AUC**; LQ drops to **92.82% ACC / 94.57% AUC** *(vs LipForensics 94.20/98.10, ISTVT 96.15% ACC)*.
  * **Cross-dataset (FF++ HQ →):** CDF **90.79%**, DFDC **76.78%**, FSh **99.67%**, DFo **99.62%** → **91.71% Avg AUC** (SOTA at ICCV'23).
  * **Robustness (DFo 5-level avg):** **97.1% Avg AUC** (Clean 100, Sat 100, Contrast 100, Block 100, **Noise 85.3**, Blur 97.6, Pixel 98.5, Compress 98.1) — beats RealForensics (95.6%), LipForensics (92.5%), FTCN (89.5%).
  * **Key Ablations:** `2×2` resize beats `3×3` (83.18), `4×4` (80.18), and `2×2` crop (78.55); **Forward order (87.60)** beats Reverse (86.65) and Random (85.85), proving genuine temporal learning; TALL's fixed-position mask (90.79) beats Mixup+CutMix (89.75) and Cutout-4 (89.33).
* **Failure Mode:** Resizing frames to `112×112` sacrifices fine spatial detail, hurting performance on **heavily compressed FF++ LQ** (92.82% vs ISTVT 96.15%). Follow-up **TALL++** (*arXiv:2403.10261 / IJCV*) adds a Graph Reasoning Block (GRB) + Semantic Consistency loss.

### 4.4 Complete Catalog of All Other Spatiotemporal Papers (README L300–318)

| Paper | Venue | Key Mechanism | Notes / Access |
|---|---|---|---|
| *Hierarchical Contrastive Inconsistency Learning (HCIL)* | ECCV 2022 | Two-level contrastive framework: region-adaptive intra-snippet mining + inter-snippet fusion | Paywalled (Springer), ECVA PDF listed in L208 |
| *Region-Aware Temporal Inconsistency Learning (RATIL)* | IJCAI 2022 | **Region-Aware Temporal Filter (RATF)** generates per-region temporal filters + Cross-Snippet Attention (CSA) | Open-access IJCAI PDF |
| *FInfer: Frame Inference-based Deepfake Detection* | AAAI 2022 | Targets *high-visual-quality* fakes; autoregressive future-frame representation prediction + info-theory loss | Open-access AAAI PDF |
| *Delving into the Local: Dynamic Inconsistency Learning (STIL/DIL)* | AAAI 2022 | Bi-directional temporal differences in short **snippets** (`Intra-SIM`) + global `Inter-SIM` | Open-access AAAI PDF |
| *Deepfake Video Detection with Spatiotemporal Dropout Transformer* | ACM MM 2022 | Patch-level ViT + **spatiotemporal dropout** aug to force cross-frame local inconsistency discovery | Paywalled ACM / arXiv version |
| *Exploring Complementarity of Global and Local Spatiotemporal Info* | ICASSP 2022 | Dual global-structure + local-region spatiotemporal feature complementarity network | Paywalled IEEE |
| *Face Forgery Detection Based on Facial Region Displacement Trajectory Series* | arXiv 2022 (`2212.03678`) / WACV | Virtual-anchor trajectory extraction capturing affine-warp position offsets; dual-stream **ST-GAT + GRU** | No official GitHub; arXiv summary |
| *Do You Really Mean That? (LAV-DF / BA-TFD)* | arXiv 2022 (`2204.06228`) | Content-driven **audio-visual** semantic edits (word swaps); introduces **LAV-DF** dataset & 3DCNN **BA-TFD** temporal localization | Bridges into Multimodal (`04_`) |
| *Detecting Deepfake Videos with Temporal Dropout 3DCNN* | IJCAI 2021 | **TD-3DCNN**: randomly drops frames during training to prevent overfitting and learn from incomplete sequences | Open-access IJCAI PDF |
| *Video Transformer for Deepfake Detection with Incremental Learning* | ACM MM 2021 | ViT on raw faces + **3D-reconstructed UV texture maps**; incremental learning for evolving datasets | arXiv FTP link in README L269 |
| *FSSPOTTER* | ICME 2020 | Early spatial + temporal clue spotter for face-swapped videos | Paywalled IEEE |
| *Spatial, Spectral, and Temporal Inconsistencies Using Multimodal DL* | AIPR 2020 | Fuses Xception (spatial), LipNet/DeepSpeech2 (temporal A/V sync), and DCT (spectral) | Paywalled IEEE |

---

## 5. Paradigm Deep Dive 3: Frequency Based

> *Core thesis: CNN/VAE/GAN upsampling (`Nearest`, `Bilinear`, transposed conv) creates periodic spectral grid/phase artifacts that violate the natural image `1/f^α (α ≈ 2)` power law; frequency decompositions also isolate subtle forgery traces from heavy JPEG/H.264 compression.*

### 5.1 GANDCTAnalysis (*ICML 2020*, Frank et al., [PDF](../papers/INDEX.md), [GitHub](https://github.com/RUB-SysSec/GANDCTAnalysis))
* **Core mathematical insight:** Applies **Type-II 2D-DCT** (same transform as JPEG/H.264, `D_kx,ky` log-scaled & standardized). Natural images decay smoothly as **`1/f^α` (`α ≈ 2`)**; *all* tested GANs (BigGAN, ProGAN, StyleGAN, SN-DCGAN) exhibit **severe high-frequency energy + grid-like artifacts** caused structurally by **upsampling** (NN > Bilinear `[1,2,1]` > Binomial-5 `[1,4,6,4,1]`).
* **Key Quantitative Results:**
  * **FFHQ vs StyleGAN (1024×1024):** Simple **linear Ridge Regression on DCT hits `100.00% ACC`** vs `75.78%` on raw pixels (**+24.22%**!).
  * **Upsampling ablation (256×256 StyleGAN, LSUN):** Pixel vs DCT Ridge: NN `74.77%→98.24%`, Bilinear `62.13%→85.96%`, **Binomial-5 `52.64%→84.20%` (+31.56%!)** — LASSO weights prove grid peaks persist even after anti-aliasing.
  * **5-Class Source Attribution (128×128, 500k train / 150k test):**
    * `kNN`: LSUN `39.96%→81.56%`, CelebA `29.22%→71.58%` (+42%!)
    * `Eigenfaces+SVM`: LSUN `47.07%→94.31%`, CelebA `57.58%→88.39%`
    * **4-layer Shallow CNN (`~170K` params = 1.9% of Yu et al.'s 9M):** LSUN `98.95%→99.64%`, CelebA `97.80%→99.07%` (error cut by 50–66%!)
    * Yu et al. CNN: LSUN `98.33%→99.61%`, CelebA `99.70%→99.91%`.
  * **Data efficiency (20% training data):** Shallow CNN pixel drops **−13.13%** (LSUN) vs **DCT drops only −0.50%**; converges in ~300 steps vs ~4,000 steps!
  * **Perturbation robustness (LSUN, clean→perturbed / augmented→perturbed):** Combined `65.98/83.54%` (pixel) vs **`67.76/92.17%` (DCT)**; Compression `78.67%→94.83%`; **weakness: unaugmented Gaussian noise drops DCT to `48.99%`!**
* **Failure mode:** Explicitly notes Carlini & Farid (2020) adversarial evasion; fails if generators avoid standard upsampling or add DCT-aware noise/matching; weak against unaugmented additive Gaussian noise.

### 5.2 F3-Net — Thinking in Frequency (*ECCV 2020*, Qian et al., [PDF](../papers/INDEX.md))
* **Problem solved:** Vanilla CNNs are poorly suited to raw global DFT/DCT maps because frequency spectra lack *shift-invariance* and *local spatial consistency*.
* **Two CNN-compatible frequency branches + Cross-Attention (`MixBlock`):**
  1. **FAD (Frequency-Aware Decomposition):** Computes DCT → multiplies by **`N=3` learnable band-pass filters** `f_base^i + σ(f_w^i)` (equal-energy base split: Low `0–1/16`, Mid `1/16–1/8`, High `1/8–1`; `σ(x) = tanh(x/2) ∈ [-1,1]`) → applies **IDCT** back to spatial domain → feeds 9-ch tensor to Xception.
  2. **LFS (Local Frequency Statistics):** Runs **Sliding-Window DCT (SWDCT)** (`10×10` window, stride `2`) → computes `q_i = log10(||D(p) ⊙ (h_base^i + σ(h_w^i))||_1)` across `M=6` equal bands → reassembles a **`149×149×6` spatial map** preserving layout & shift-invariance!
  3. **MixBlock:** Cross-attention fusion inserted after **Xception blocks 7 and 12** (mid + high-level semantics).
* **Training recipe:** Input `299×299` (1.3× face crop), SGD (lr `0.002`, momentum `0.9`, cosine, batch `128`, ~150k iters) on FF++; also plugs into **SlowFast-R101** (200k iters, batch 64).
* **Key Quantitative Results (FF++ intra-dataset):**

| Model | LQ ACC / AUC | HQ ACC / AUC | RAW ACC / AUC | NT LQ ACC |
|---|---|---|---|---|
| Xception (baseline) | 86.86% / 0.893 | 95.73% / 0.963 | 99.26% / 0.992 | 79.14% |
| **F3-Net (Xception)** | **90.43% / 0.933** | **97.52% / 0.981** | **99.95% / 0.998** | **83.32%** (+4.18%) |
| SlowFast-R101 | 90.53% / 0.936 | 97.09% / 0.982 | 99.53% / 0.994 | 82.55% |
| **F3-Net (SlowFast)** | **93.02% / 0.958** | **98.95% / 0.993** | **99.99% / 0.999** | **86.01%** |

* **Ablations (FF++ LQ):** Xception `86.86/0.893` → `+FAD` `87.95/0.907` (`f_base` only 87.12; High-band alone 87.77 > Mid 87.57 > Low 86.95) → `+LFS` `88.73/0.920` (SWDCT+D-Stat hits `86.16/0.889` alone vs `76.16/0.724` raw global DCT!) → `FAD+LFS` `89.89/0.928` → **`+MixBlock` `90.43/0.933`**.
* **Failure mode:** **Poor cross-dataset generalization!** SPSL Table 3 reports FF++→Celeb-DF **65.17% AUC**; FreqBlender Table 1 reproduces **72.93% CDF / 61.16% DFDC / 61.58% FFIW** (though 81.96% DFDCP). It excels at *compressed intra-dataset* detection, not zero-shot generalization.

### 5.3 SPSL — Spatial-Phase Shallow Learning (*CVPR 2021*, Liu et al., [PDF](../papers/INDEX.md))
* **Core mathematical insight:** **Phase spectrum is hypersensitive to cumulative upsampling** compared to the amplitude spectrum! Proof via 1D DFT: zero-insertion upsampling duplicates frequency replicas (`X̂(u) = X(2u)`), and where natural-image amplitude collapses near zero for high frequencies (`k ≪ N`), **phase retains all `2N` terms**. Concatenating spatial RGB with `IDFT(|Phase|)` yields `3N−1` learnable components vs `2N` alone.
* **Architectural insight (Shallow Learning):** High-level semantics hurt generalization because faces share identity/semantic structure across real & fake. **SPSL drops Xception Blocks 4–11**, keeping only **Blocks 1–3 + Block 12** to shrink the receptive field and lock onto local micro-textures!
* **Input & training:** 4-channel **`RGB + IDFT(|Phase(x)|)`**, Adam (lr `2e-3`, halved after 5 stagnant epochs).
* **Key Quantitative Results:**
  * **Cross-dataset (FF++ → Celeb-DF):** **`76.88% AUC`** (vs F3-Net 65.17%, Two-branch 73.40%, Xception-c40 65.50%); FF++ AUC **96.91%**.
  * **FF++ Intra-dataset (Table 1):** HQ **91.50% ACC / 95.32% AUC**, **LQ `81.57% ACC / 82.82% AUC`** (beats Xception 80.32/81.76).
  * **Multi-class 5-way attribution recall (Table 4):** Beats Xception across *all* compressions — especially **NT c23 `81.72%`** (vs 74.83%) and **NT c40 `58.97%`** (vs 52.94%).
  * **Ablation (FF++ HQ → CDF, Tab. 5):** Baseline Xception `59.98%` → `+Phase` **`69.01%`** (+9.03%) → `+Shallow` `66.74%` (+6.76%) → **Both `72.39%` (+12.41%)**. Works on ResNet-34 (`66.90→71.78%`) and ResNet-50 (`70.05→73.09%`).
* **Failure mode:** Requires **upsampling** inside the generator; weaker cross-*category* transfer (e.g., trained on identity-swap → tested on expression-reenactment, because each manipulation leaves distinct phase signatures).

### 5.4 FreqBlender (*NeurIPS 2024*, Li et al., [PDF](../papers/INDEX.md), [GitHub](https://github.com/OUC-VAS/FreqBlender))
* **Paradigm shift:** Rather than designing yet another frequency *detector*, **FreqBlender fixes pseudo-fake training data in the frequency domain**!
* **Crucial observation (rebutting prior log-scale illusion!):** Earlier works plotted **log-scaled** azimuthal DCT averages, making *high-frequency* differences look dominant. Plotting **linear (non-log) DCT differences** reveals forgery traces actually span **mid-to-high structural frequencies** (`1/16 < x+y ≤ 1/2`), while `x+y ≤ 1/16` holds *semantic/identity* info and `x+y > 1/2` holds *compression/noise*.
* **Architecture — FPNet (Frequency Parsing Network):**
  * Shared encoder (4× `3×3` conv, stride 2) + 3 decoders (4× conv + `PixelShuffle`) outputting soft masks **`D_sem, D_str, D_noi ∈ [0,1]^{h×w}`** over the DCT spectrum.
  * **4 unsupervised surrogate losses** (no frequency ground truth exists!):
    1. `L_ff` (Facial Fidelity, λ₁=1/12): ArcFace-MobileNet embedding invariance on `IDCT(φ_sem(x))`.
    2. `L_ad` (Authenticity-determinative, λ₂=1): ResNet-34 detector must classify *fake iff* `φ_str(x_f)` is injected.
    3. `L_qa` (Quality-agnostic, λ₃=1e-3): `x ≈ IDCT(φ_sem + φ_str)` (dropping noise causes no visual change).
    4. `L_pi` (Prior & Integrity, λ₄=1/4): MSE anchor to the 3 initial bands + partition-of-unity `D_sem + D_str + D_noi ≈ 1`.
* **Deployment (plug-and-play with SBI, prob `α=0.2`):** Generate pseudo-fake `x'_f = IDCT(φ(x_r)·D_sem + φ(x_f)·D_str + φ(x_r)·D_noi)` — **trained with real videos ONLY!** (Backbone: EfficientNet-B4, FPNet input 400×400, 200 epochs, RTX 3090 Ti.)
* **Key Quantitative Results:**
  * **Cross-dataset (FF++ Real-Only →):** **CDF `94.59%`**, **DFDC `74.59%`**, **DFDCP `87.56%`**, **FFIW `86.14%`** — beating **every** listed video & frame detector including SBI (`93.18 / 72.42 / 86.15 / 84.83`), TALL-Swin (`90.79 / 76.78`), LSDA (`83.0 / 73.6 / 81.5`), and UCF (`82.4 / 80.5`).
  * **Cross-manipulation (train c23, test c23):** FF++ `99.18%`, DF `96.76%`, F2F `97.68%`, **NT `90.88%`** (**`96.13% Avg`**, **+3.89%** over SBI-c23 `92.24%`!).
  * **Universal plug-in gains (Tab. 4 & 5):** Enhances Face X-ray **+3.08%**, GFFD **+4.68%**, F3-Net **+2.75%**, ResNet-50 **+1.78%**, Xception **+1.51%**, ViT **+0.20%**, EffNet-B1 **+0.41%**, DSP-FWA +0.12%, I2G +0.84% (neutral on tiny VGG16: −0.01%).
  * **Bonus generalization:** Tested on **Diffusion-based face swap** (Collaborative Diffusion, 200 fakes) and **FF++ LQ** — maintains leading performance.
* **Failure mode:** Using FreqBlender *alone* (`α=1`) collapses to **56.34% Avg** (misses spatial/color artifacts — must combine with spatial blending at `α≈0.2`!). Inherits face-swap assumption; whole-face synthesis & attribute editing remain open.

### 5.5 Additional Key Frequency & Spatial-Frequency Papers (README L124–289 & L319–335)

| Paper | Venue | Key Mechanism | Notes |
|---|---|---|---|
| *Dynamic Graph Learning (SFDG)* | CVPR 2023 | Content-guided adaptive frequency extraction + multi-domain attention + **dynamic GNN** reasoning over spatial-frequency relations | CVPR OpenAccess PDF (403 blocked on curl); strong FF++ cross-manip & CDF gains |
| *FrePGAN* | AAAI 2022 | Learns adversarial **frequency-level perturbation maps** so detector stops overfitting to brittle GAN spectral spikes | Open-access arXiv `2202.03347` |
| *Progressive Enhancement Learning (PEL)* | AAAI 2022 | Multi-stage progressive refinement fusing fine-grained spatial + frequency cues | arXiv `2112.13977` |
| *ADD (Frequency Attention & Distillation)* | AAAI 2022 *(listed 2021 in README)* | Teacher (HQ) → Student (LQ) via **frequency attention distillation** + multi-view distillation for compressed deepfakes | Baseline in Exploring Depth Tab. 1 (DF 95.50, FS 92.49, NT 68.53 c40) |
| *Local Relation Learning (LRL)* | AAAI 2021 | Multi-scale Patch Similarity Module (MPSM) + **RGB-Frequency Attention Module (RFAM)** | FF++→CDF **78.26%**, DFDCP **76.53%** (cited in FreqBlender Tab. 1) |
| *High-Frequency Features (HF)* | CVPR 2021 (Luo et al.) | Multi-scale high-freq noise residuals (SRM) + residual-guided spatial attention + cross-modality attention | **79.4% CDF, 79.7% DFDCP** (cited as FRDM in FreqBlender Tab. 1) |
| *Frequency-Aware Discriminative Feature Learning (FDFL)* | CVPR 2021 (Li et al.) | Adaptive freq feature generation + **Single-Center Loss (SCL)** pulling real faces tight, pushing fakes apart | FF++ HQ **96.69% / 99.30%**, LQ **89.00% / 92.40%** |
| *Wavelet-enhanced Weakly Supervised Local Learning* | ACM MM 2022 | Wavelet transform + weakly-supervised attention highlighting forged local patches | Paywalled ACM |
| *Wavelet-Packets for Deepfake Analysis* | Machine Learning 2022 | Space-frequency localized **wavelet-packet** decomposition; compact classifier (`PyTorch-Wavelet-Toolbox`) | Open-access Springer/arXiv |
| *Fighting Deepfakes by Detecting GAN DCT Anomalies* | J. Imaging 2021 (MDPI) | Discovers **GAN Specific Frequencies (GSF)** via `β` statistics of DCT AC coefficients; JPEG/crop/rotate robust | Open-access MDPI HTML/PDF |
| *MD-CSDNetwork* | FG 2021 | Parallel spatial + frequency branches joined by **cross-stitch units** for shared+specific learning | Paywalled IEEE / arXiv |
| *Grayscale Frequency Statistic in Wavelet Domain* | SMC 2021 | Grayscale histogram/frequency statistics in DWT sub-bands ([GitHub](https://github.com/wolo-wolo/Using-Grayscale-Frequency-Statistic-to-Detect-Manipulated-Faces-in-Wavelet-Domain)) | Paywalled IEEE |
| *Haar Wavelet Transform* | CSASE 2020 | Fast lightweight **Haar DWT** sub-band detection targeting resolution/blur mismatches | Paywalled IEEE |
| *Spatial, Spectral, and Temporal Inconsistencies* | AIPR 2020 | Multimodal Xception + LipNet + DCT (cross-listed in Spatiotemporal) | Paywalled IEEE |

---

## 6. Paradigm Deep Dive 4: Depth Based

> *Core thesis: 3D facial geometry / monocular depth is a **semantic, compression-invariant** cue. Generated or swapped regions either appear abnormally "flat" / lose fine depth detail or exhibit sharp depth discontinuities at blending boundaries — surviving severe H.264/social-media compression that wipes out RGB/high-frequency noise.*

### 6.1 DepthFake (*arXiv 2022*, Maiano et al., [PDF](../papers/INDEX.md))
* **Pipeline:** Pretrained **FaceDepth** (MobileNet encoder-decoder MDE trained on portrait depth 0.3–5.0m; `480×640 → 240×320`) → normalize depth `[0, 5000] → [0, 255]` → crop `224×224` face with `dlib` → concatenate to **`RGBD` (4-ch)** or **`GrayD` (2-ch)**. Fourth input channel weights initialized as the **mean of the 3 RGB ImageNet weights** for fast stable convergence.
* **Key Quantitative Results (FF++ 90/5/5 split, frame & video ACC):**
  * **Xception RGB → RGBD:** DF `97.65→97.76%`, F2F `95.82→97.41%`, FS `97.84→98.80%`, **NT `76.87→85.09% (+8.22%!)`**, **FULL `86.80→91.93% (+5.13%)`**.
  * **Video-level (majority vote) Xception RGBD:** DF **98.85%**, F2F **98.75%**, FS **98.75%**, **NT 88.00% (+6.25%)**, **FULL 93.00% (+6.00%)**.
  * **MobileNet-V1 RGB → RGBD:** **NT jumps `+11.79%` (70.47→82.26%)**; FULL `90.60→91.12%`! ResNet50 FULL `85.68→90.48% (+4.80%)`.
  * **GrayD insight:** 2-ch `Gray+Depth` matches or beats 4-ch `RGBD`, proving depth carries stronger signal than RGB color cues.
* **Compute/Latency (Tab. III, excluding MDE step):** Adding Depth adds only **`+0.007 GFLOPs`** (9.211→9.218 GFLOPs) and drops FPS by only **0.68 FPS avg** (GTX 1080: `27.89→27.94 FPS`, RTX 3090: `21.27→19.74 FPS`, ARM CPU: `0.50 FPS`). *Caveat: FaceDepth inference time must be budgeted separately on top!*
* **Failure mode:** No cross-dataset evaluation, no temporal depth consistency, simple early concatenation lets network downweight depth, and relies on an off-the-shelf MDE trained only on *real* smooth faces.

### 6.2 Exploring Depth Information — FDMT + MDA (*arXiv 2022 / AAAI 2023*, Wang et al., [PDF](../papers/INDEX.md))
* **Key insight fixing DepthFake:** Off-the-shelf MDEs (PRNet) assume every face is a *real, physically smooth* 3D surface — smoothing over manipulations!
* **Two novel modules:**
  1. **FDMT (Face Depth Map Transformer):** ViT-style (`T=12` blocks, 8 heads, `14×14` patches on `224×224`) trained to predict **patch-wise local depth anomalies** using manipulation-aware pseudo-GT built from PRNet + FF++ forgery masks: **`G(x,y) = 0` (fake region), `λ=50` (background), `min(D(x,y)+λ, 255)` (real face)**. Supervised with `L_total = L_c + 0.7·L_ssim + 0.7·L_patch_mse`.
  2. **MDA (Multi-head Depth Attention):** Cross-attention between FDMT depth map `F_d` and mid-backbone RGB features `F_rgb` (inserted after **Xception B7**, ResNet50 Layer 3, EffNet B12): `A_rd = softmax((F_d W_D · F_rgb W_R) / √d)`, followed by residual MLP fusion.
* **Key Quantitative Results:**
  * **Cross-dataset (FF++ c23 → Celeb-DF):** **`80.88% AUC`** (**+6.66%** over PD-Xception `74.22%`, +13.44% over MAT `67.44%`, +15.71% over F3-Net `65.17%`), FF++ c23 `97.29% AUC`.
  * **Intra-dataset FF++ c40 (heavy compression, ACC):** DF **94.01%**, F2F **88.78%**, FS **91.97%**, **NT 72.32%** (+1.66–1.97% over Xception; beats knowledge-distilled ADD-ResNet50 on F2F `+3.36%` and NT `+3.79%`!).
  * **Backbone universality (train FF++ c40 → CDF AUC):** Xception `63.13→68.47% (+5.34%)`, ResNet-50 `49.50→55.25% (+5.75%)`, EfficientNet `62.89→65.28% (+2.39%)`.
  * **Ablations (F2F c40):** Baseline `87.03%` → PRNet concat `87.68%` → FDMT concat `88.23%` → MSA only `88.08%` → PRNet+MDA `88.25%` → **FDMT+MDA `88.78%`**.
* **Failure mode:** Requires **ground-truth forgery masks** during training to construct `G(x,y)` (unavailable in some datasets like DFDC/WildDeepfake unless pseudo-masks are generated); adds a 12-block ViT alongside the CNN backbone.

### 6.3 Guided RGB-Depth Integration (MDN) (*Pattern Recognition Letters 2024*, Leporoni et al.)
* **Access:** Paywalled ScienceDirect (`S0167865524000990`), open-source repo [gleporoni/rgbd-depthfake](https://github.com/gleporoni/rgbd-depthfake).
* **Follow-up to DepthFake (same Sapienza group):** Introduces **Masked Depthfake Network (MDN)** using guided feature-level RGB-Depth fusion (rather than raw channel concatenation) to direct attention to geometric inconsistencies.
* **Reported focus:** Evaluated on FF++ (RAW & C40) and Celeb-DF, demonstrating stronger robustness against compression, blur, noise, rescaling, and translation perturbations compared to vanilla RGB baselines.

---

## 7. Cross-Paradigm Performance Comparison (Standardized Benchmarks)

### 7.1 Cross-Dataset Generalization (`Train: FF++ → Test: Unseen Datasets`, Video-Level AUC %)

| Method | Paradigm | Fake Data Used? | CDF-v2 | DFDC / DFDCP | FSh | DFo | Notable Strength |
|---|---|---|---|---|---|---|---|
| Xception | Spatial CNN | Yes | 73.7 | 70.9 (DFDC) | 72.0 | 84.5 | Classic baseline; brittle cross-domain |
| Multi-Attentional (MAT) | Spatial/Texture | Yes | 67.4* | — | — | — | DFDC test logloss **0.1679**; weak OOD |
| F3-Net | Frequency (DCT) | Yes | 72.9* | 61.2 (DFDC) / 82.0 (DFDCP) | — | — | Best on compressed FF++ LQ, weak OOD |
| SPSL | Freq (Phase)+Shallow | Yes | 76.9 | — | — | — | +11.7% CDF over F3-Net via phase |
| Face X-Ray | Spatial Blending | No (BI) / Yes | 74.8 / **80.6** | 71.2 / **80.9** (DFDC) | — | — (95.4 DFD) | Zero-shot blending boundary; dies at LQ |
| Exploring Depth (FDMT) | Depth+RGB | Yes (+masks) | 80.9 | — | — | — | Strong compression invariance (c40) |
| FTCN | Spatiotemporal (`1×1`) | Yes | 86.9 | 74.0 (DFDC) | 98.8 | 98.8 | No pretraining; pure temporal cues |
| AltFreezing (3D R50) | Spatiotemporal (Alt) | Yes (+clip aug) | 89.5 | — (98.5 DFD) | 99.4 | 99.3 | Captures *both* spatial + temporal |
| TALL-Swin | Spatiotemporal (2×2) | Yes | 90.8 | 76.8 (DFDC) | **99.7** | **99.6** | 13× cheaper than ViViT; 97.1% DFo robust |
| **FreqBlender (+SBI)** | **Freq+Spatial Aug** | **No (Real Only)** | **94.6** | **74.6 / 87.6** | — | — | **Highest CDF & plug-and-play!** |

*\*Frame-level AUC (30 frames/video) from MAT Table 4; reproduced in FreqBlender Tab. 1, F3-Net reports 72.93% CDF while SPSL Tab. 3 reports 65.17% CDF.*

### 7.2 Failure Modes Matrix Across Paradigms

| Attack / Condition | Spatial/Texture | Blending (Face X-Ray/SBI) | Spatiotemporal (FTCN/TALL/AltF) | Frequency (DCT/Phase/NPR) | Depth (DepthFake/FDMT) |
|---|---|---|---|---|---|
| **Heavy compression (c40 / OSN)** | Severe drop | **Catastrophic** (FXR 61.6%) | Moderate (TALL 94.6% LQ) | **Good** if multi-band (F3-Net 93.3%) | **Strong** (geometry survives!) |
| **Unseen generator (Diffusion / GAN)** | Poor (unless NPR/LGrad) | Good for swaps; blind to full-synth | Strong if frame-by-frame | Good if upsampling exists (NPR/SPSL) | Moderate (if 3D depth breaks) |
| **Video-level coherent generator** | Moderate | Good (boundary) | **FTCN fails**; AltFreezing holds | Good | Moderate |
| **Additive Gaussian noise** | Moderate–Poor | Poor (FXR 49.8%) | **FTCN 53.1%**, TALL **85.3%** | **Poor unaug** (DCT 48.99%) | Good |
| **Entire-face synthesis (no swap)** | Strong (NPR/CNNDet) | **Blind** (no boundary!) | Only if video | **Strong** (GANDCT/NPR) | Moderate |

---

## 8. Engineering Takeaways for Building a Production Deepfake Platform

1. **Do NOT bet on a single paradigm — compose orthogonal signals:**
   * **Spatial/Blending + Frequency Aug (`SBI + FreqBlender α=0.2`):** Gives massive zero-shot face-swap generalization (~94.6% CDF) **with real training data only**, completely eliminating overfitting to known fake generators.
   * **Lightweight Spatiotemporal (`TALL` 2×2 layout on Swin-B or EffNet-B4):** Adds temporal-flicker detection at **0 extra FLOPs/params** (47.5G vs 628G ViViT) and top robustness to real-world blur/compression/contrast/block artifacts (97.1% avg on DFo). For maximum spatial+temporal coverage against *both* frame-by-frame and video-coherent generators, add an **AltFreezing-trained 3D R50** (`Is:It = 20:1`) as a second-stage verifier on flagged clips.
   * **Whole-Image Upsampling Detector (`NPR`):** Essential alongside face-swap detectors because Face X-Ray/SBI/FreqBlender are **blind to full-image/entire-face synthesis** (Midjourney, Flux, SD, StyleGAN).
   * **Frequency Robustness Stream (`F3-Net FAD+LFS` or `SPSL` Phase):** Include a multi-band DCT/phase branch specifically trained with heavy JPEG/H.264/Gaussian-noise augmentation to prevent the c40 collapse (`GANDCT` loses half its accuracy on unaugmented noise).
   * **Semantic Depth Auxiliary (`FDMT+MDA`):** Add a monocular depth branch (using a *fast* real-time MDE like SPEED or MobileNet-FaceDepth) as a low-weight tie-breaker when inputs are heavily compressed social-media videos (c40+) where high-frequency noise and blending edges are destroyed.

2. **Watch out for 4 critical engineering traps surfaced by the papers:**
   * **Trap 1 — Frame-level blending aug *breaks* 3D CNNs:** AltFreezing Tab. 7 proved image-level SBI drops a 3D CNN's CDF AUC by **−7.8% (86.4→78.6%)** because frame-independent masks inject artificial temporal flicker. Always use **clip-level consistent masks** for video backbones.
   * **Trap 2 — Log-scaling hides mid-frequency forgery traces:** FreqBlender showed linear DCT diffs peak in low/mid-structural bands (`1/16 < x+y ≤ 1/2`), *not* solely extreme high frequencies (which are mostly compression noise).
   * **Trap 3 — Resolution downscaling kills LQ spatial clues:** TALL's `112×112` sub-images excel at HQ/cross-dataset but underperform at LQ. Run a full-resolution (`224–384px`) spatial/frequency pass in parallel if input bitrate is low.
   * **Trap 4 — Evaluation & Threshold Standards:** Per Altuncu et al., stop reporting only single-number accuracy/AUC. Track **TPR@low-FPR (`10⁻³`, `10⁻⁴`)**, **Log Loss** (for calibrated risk scores), and **`ISO/IEC 30107-3` PAD metrics (APCER/BPCER/ACER)** separately for **image vs video vs compressed OSN** slices.

3. **Recommended Reference Training Stack (Fastest High-ROI Baseline):**
   * **Tier 1 (Real-time screen, <50G FLOPs):** `TALL-Swin` (video) + `EfficientNet-B4 (SBI + FreqBlender α=0.2)` (frame) + `NPR-ResNet50` (full-image GAN/diffusion).
   * **Tier 2 (Heavy forensic pass on Tier-1 positives):** `AltFreezing 3D-R50` + `F3-Net / SPSL` (c40-specialized) + `FDMT+MDA` (depth-guided) — then fuse calibrated probabilities via downstream multimodal/provenance modules (`04_`, `05_`).

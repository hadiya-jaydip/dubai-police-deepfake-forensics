# Multimodal, Audio, Biological Signal, and Identity-Related Deepfake Detection

> **Research Scope**: Comprehensive technical synthesis covering **Multi-modal Based** (`README.md` lines 398–413), **Biological Signal** (lines 414–429), **Identity-Related** (lines 461–479), plus matching conference papers from **Recent Conference Papers** (lines 124–289: CVPR, ICCV, NeurIPS, ACM MM, CVPRW).
>
> **Local PDF Library**: `15` verified open-access PDFs (`60.51 MB`, all validated `%PDF-` header and >50 KB) stored in [`pdfs/04_multimodal/`](../papers/INDEX.md).

---

## 1. Executive Summary & Taxonomy

While single-modality spatial/frequency artifact detectors excel in-distribution (often >99% AUC on FF++), they suffer severe cross-dataset degradation and collapse under social-network compression (H.264 QP40, AAC, resizing). The papers in this pillar shift detection from **low-level pixel/generator artifacts** to **high-level semantic, cross-modal, physiological, and biometric invariants** that generative pipelines struggle to preserve consistently.

```mermaid
flowchart TD
    Root["Cross-Modal, Bio & Identity Forensics"] --> MM["1. Multi-Modal Audio-Visual & Cross-Modal"]
    Root --> AUD["2. Audio-Only & Speech Forensics"]
    Root --> BIO["3. Biological & Behavioral Signals"]
    Root --> ID["4. Identity-Related Verification"]

    MM --> MM1["AV Fusion & SSL (AVFF, Joint AV, AVoiD-DF, M2TR)"]
    MM --> MM2["AV Sync & Anomaly (AVAD/CVPR23, MDS, Emotions Don't Lie)"]
    MM --> MM3["Lip-Sync & AV-Text Mismatch (SpeechForensics, LipFD, Lost in Translation, Lip Sync Matters)"]
    MM --> MM4["Temporal Forgery Localization (LAV-DF / BA-TFD)"]
    MM --> MM5["Image-Text & Metadata Grounding (DGM4 / HAMMER, EXIF as Language)"]

    AUD --> AUD1["Vocoder Spectral Artifacts (WaveFake, LFCC-GMM, RawNet2)"]
    AUD --> AUD2["Style-Linguistics Disentanglement (SLIM)"]

    BIO --> BIO1["rPPG / Cardiac Pulse (FakeCatcher, DeepRhythm, DeepFakesON-Phys, Neural ODE, Local Attn rPPG, Joint FAS+DF, Pixel-AR+PPG, BPM)"]
    BIO --> BIO2["Facial Action & Oral Dynamics (AUNet, LipForensics, Aural/Oral, Behavioral Signatures, Multidimensional Bio)"]

    ID --> ID1["Reference-Free Identity Consistency (ICT, Implicit ID Driven, TI2Net, Voice-Face Homogeneity/VFD)"]
    ID --> ID2["Reference-Assisted / POI (ID-Reveal, POI-Forensics, ICT-Ref, OuterFace, World Leaders CVPRW19/PNAS22/SPL22, A&B)"]
    ID --> ID3["Identity Leakage / Utility (Tinsley WACV21, Face Recognition ICCST21)"]
```

### Key Paradigm Shift: Reference Requirement vs. Zero-Reference Deployment

| Deployment Mode | Representative Methods | Training Data Needed | Inference Requirement | Biggest Strength | Biggest Limitation |
|---|---|---|---|---|---|
| **Zero-Reference, Self-Supervised (Real-Only)** | AVAD (CVPR23), SpeechForensics (NeurIPS24), EXIF as Language (CVPR23) | Real videos/images only | Target media only | Zero overfitting to known forgery types; handles unseen generators | Misses attacks preserving the modeled invariant (e.g., visual-only swaps keeping sync in AVAD) |
| **Zero-Reference, Contrastive / Synthetic** | ICT (CVPR22), LipForensics (CVPR21), SLIM (NeurIPS24), VFD (2203.02195), AVFF (CVPR24), LipFD (NeurIPS24), HAMMER (CVPR23), BA-TFD (2204.06228) | Real + synthetic/swapped pairs or real+fake | Target media only | Scalable to arbitrary unknown subjects; no enrollment DB | Requires careful cross-modal/semantic alignment; degrades if modality missing (e.g., silent video) |
| **Reference-Assisted / POI Verification** | POI-Forensics (2204.03083), ID-Reveal (ICCV21), ICT-Ref (CVPR22), World Leaders (CVPRW19 / PNAS22 / SPL22) | Real talking-face corpora (VoxCeleb2 / MS-Celeb-1M) | Target media + pristine POI reference set (10 images to 10+ min video) | Extreme compression & adversarial robustness (+11–16% AUC on LQ); catches both cheapfakes and deepfakes | Cannot protect unknown/private individuals without enrollment footage; vulnerable if reference set lacks variety |

---

## 2. Master Inventory of Downloaded Local PDFs (15 Valid PDFs, 60.51 MB)

All files below were downloaded from open-access arXiv mirrors, verified to start with `%PDF-` magic bytes, and confirmed >50 KB.

| # | Local File | Size | Paper & Venue | Primary Modality / Signal | Reading Status |
|---|---|---:|---|---|---|
| 1 | [`avff_cvpr24.pdf`](../papers/INDEX.md) | 2,669.8 KB | **AVFF** (*CVPR 2024*, arXiv:2406.02951) | Audio-Visual SSL + Complementary Masking | Binary PDF metadata + verified web/CVF summary |
| 2 | [`speechforensics_neurips24.pdf`](../papers/INDEX.md) | 978.8 KB | **SpeechForensics** (*NeurIPS 2024*, arXiv:2508.09913) | AV Speech Representation Learning (real-only) | Binary PDF metadata + verified web/GitHub summary |
| 3 | [`lipfd_neurips24.pdf`](../papers/INDEX.md) | 5,910.3 KB | **LipFD / Lips Are Lying** (*NeurIPS 2024*, arXiv:2401.15668) | Lip-Sync Temporal Inconsistency + Head Motion | Binary PDF metadata + verified web/GitHub summary |
| 4 | [`slim_neurips24.pdf`](../papers/INDEX.md) | 3,932.4 KB | **SLIM** (*NeurIPS 2024*, arXiv:2407.18517) | Audio Style-Linguistics Mismatch | Binary PDF metadata + verified web/arXiv summary |
| 5 | [`av_anomaly_cvpr23.pdf`](../papers/INDEX.md) | 1,822.2 KB | **AV Anomaly Detection (AVAD)** (*CVPR 2023*, arXiv:2301.01767) | AV Sync Time-Delay Distribution Anomaly | **Full text read (pp. 1–11)** |
| 6 | [`hammer_cvpr23.pdf`](../papers/INDEX.md) | 5,602.5 KB | **HAMMER / DGM4** (*CVPR 2023*, arXiv:2304.02556) | Image-Text Detection & Grounding | **Full text read (pp. 1–11)** |
| 7 | [`exif_as_language_cvpr23.pdf`](../papers/INDEX.md) | 22,451.8 KB | **EXIF as Language** (*CVPR 2023*, arXiv:2301.04647) | Image Patch ↔ EXIF Metadata Contrastive | **Full text read (pp. 1–11)** |
| 8 | [`voice_face_homogeneity_2203.02195.pdf`](../papers/INDEX.md) | 3,043.7 KB | **Voice-Face Homogeneity (VFD)** (*arXiv 2022*, 2203.02195v3) | Cross-Modal Voice-Face Biometric Matching | **Full text read (pp. 1–8)** |
| 9 | [`poi_forensics_2204.03083.pdf`](../papers/INDEX.md) | 1,209.1 KB | **POI-Forensics** (*arXiv 2022/2023*, 2204.03083v3) | Audio-Visual Person-of-Interest Verification | **Full text read (pp. 1–8)** |
| 10 | [`lavdf_batfd_2204.06228.pdf`](../papers/INDEX.md) | 2,149.0 KB | **LAV-DF / BA-TFD** (*arXiv 2022/2023*, 2204.06228v2) | Content-Driven AV Temporal Forgery Localization | **Full text read (pp. 1–8)** |
| 11 | [`lips_dont_lie_cvpr21.pdf`](../papers/INDEX.md) | 2,386.8 KB | **LipForensics** (*CVPR 2021*, arXiv:2012.07657v3) | Lipreading-Pretrained Mouth Motion | **Full text read (pp. 1–8)** |
| 12 | [`wavefake_neurips21.pdf`](../papers/INDEX.md) | 5,834.9 KB | **WaveFake** (*NeurIPS 2021*, arXiv:2111.02813) | Multi-Vocoder Audio Deepfake Dataset & Baselines | **Full text read (pp. 1–8)** |
| 13 | [`deepfakeson_phys_2010.00400.pdf`](../papers/INDEX.md) | 776.7 KB | **DeepFakesON-Phys** (*arXiv 2020*, 2010.00400v3) | rPPG / Heart-Rate CAN (DeepPhys transfer) | **Full text read (pp. 1–8)** |
| 14 | [`ict_cvpr22.pdf`](../papers/INDEX.md) | 825.9 KB | **ICT / ICT-Ref** (*CVPR 2022*, arXiv:2203.01318v3) | Inner vs. Outer Face Identity Consistency ViT | **Full text read (pp. 1–8)** |
| 15 | [`id_reveal_iccv21.pdf`](../papers/INDEX.md) | 2,366.4 KB | **ID-Reveal** (*ICCV 2021*, arXiv:2012.02512v3) | Adversarial 3DMM Temporal Facial Motion ID | **Full text read (pp. 1–8)** |

> [!NOTE]
> **Note on PDF text extraction**: Four PDFs (`avff_cvpr24.pdf`, `speechforensics_neurips24.pdf`, `lipfd_neurips24.pdf`, `slim_neurips24.pdf`) returned `omitted: unavailable` from the document text layer extractor (likely font encoding/Type3 or stream compression) and no Python PDF library (`pypdf`/`fitz`/`pdfplumber`/`pdftotext`) is installed in the environment. Their verified `%PDF-` files are saved locally for visual/external reading, and their exact architectures, metrics, and GitHub links were verified from arXiv/CVF/NeurIPS/GitHub web sources via `search_web`.

---

## 3. Deep Dive I: Multi-Modal Based Forensics

### 3.1 Audio-Visual Self-Supervised Fusion & Representation Learning

#### **AVFF: Audio-Visual Feature Fusion for Video Deepfake Detection** (*CVPR 2024*, [`avff_cvpr24.pdf`](../papers/INDEX.md))
- **Authors**: Trevine Oorloff, Surya Koppisetti, Nicolò Bonettini, Divyaraj Solanki, Ben Colman, Yaser Yacoob, Ali Shahriyari, Gaurav Bharaj (Reality Defender & UMD).
- **Architecture & Two-Stage Pipeline**:
  1. **Stage 1 (Self-Supervised Pretraining on Real Videos)**: Inspired by **CAV-MAE** (Contrastive Audio-Visual Masked Autoencoder), applies **audio-visual complementary masking** — masking tokens in one modality so visible tokens in the *other* modality must reconstruct them alongside a contrastive audio-visual alignment loss. This forces deep intrinsic correspondence learning (lip-sync, phonetic articulation, expression timing).
  2. **Stage 2 (Supervised Classification)**: Fine-tunes fused audio-visual representations on real and fake videos.
- **Quantitative Results**:
  - **FakeAVCeleb (intra-dataset)**: **98.6% ACC**, **99.1% AUC** (outperforming AVoiD-DF by +14.9% ACC / +9.9% AUC and RealForensics by +8.7% ACC / +4.5% AUC).
  - **KoDF (cross-dataset, trained on FakeAVCeleb)**: **93.1% AP**, **95.5% AUC** (vs. RealForensics 95.7% AP / 93.6% AUC; AVAD 87.6% AP / 86.9% AUC; LipForensics 89.5% AP / 86.6% AUC; Xception 76.9% AP / 77.7% AUC; FTCN 66.8% AP / 68.1% AUC).
- **Constraints**: Requires synchronized audio+video stream; 2-stage training increases compute vs. lightweight CNNs; zero-reference at inference.

#### **Self-Supervised Video Forensics by Audio-Visual Anomaly Detection (AVAD)** (*CVPR 2023 Highlight*, [`av_anomaly_cvpr23.pdf`](../papers/INDEX.md))
- **Authors**: Chao Feng, Ziyang Chen, Andrew Owens (University of Michigan). **GitHub**: [cfeng16/audio-visual-forensics](https://github.com/cfeng16/audio-visual-forensics).
- **Core Insight**: Real "in-the-wild" videos are often *naturally* misaligned by a constant shift of a few frames due to encoding/recording lag, so naive out-of-sync detectors produce false positives. Instead, **AVAD models the temporal sequence distribution of synchronization features** on real unlabeled videos and flags low-likelihood sequences.
- **Architecture & Math**:
  - **Sync Network** (Chen et al. BMVC 2021): ResNet-18 (2D+3D) visual encoder on 5 frames at 25 fps + VGG-M audio encoder on 0.2s clips (16 kHz, 21×80 log-mel STFT, hop=160, win=320) + 3-block, 4-head, 512-dim Transformer fusion. Outputs delay softmax $S(i,j) = \frac{\exp(\phi(V_i,A_j))}{\sum_{k=i-\tau}^{i+\tau}\exp(\phi(V_i,A_k))}$ with $\tau = 15$ frames ($S_i \in \mathbb{R}^{31}$). Trained with InfoNCE sync loss $L_{\text{sync}}$.
  - **Autoregressive Anomaly Model**: 2-block decoder-only Transformer (16 heads, 256 channels) over $N=50$ frames (2.0s) modeling $p_\theta(x_1,\dots,x_N) = \prod p_\theta(x_{i+1}|x_1,\dots,x_i)$.
  - **Best Feature Representation**: **Continuous time-delay distribution with Soft CE loss** ($L = -\sum_{j} x_{i,j}\log \hat{x}_{i,j}$) outperformed discrete argmax delay, BCE, and raw activation MSE.
- **Training Data**: *Real unlabeled only* — LRS2 (97k videos) or LRS3 (120k videos). Zero fake videos, zero speaker overlap required.
- **Quantitative Results (Zero-Shot)**:
  - **FakeAVCeleb (LRS2 trained)**: RVFA **62.4 AP / 71.6 AUC**; FVRA-WL **93.6 / 93.7**; FVFA-FS **95.3 / 95.8**; FVFA-GAN **94.1 / 94.3**; FVFA-WL **93.8 / 94.1**; **AVG-FV = 94.2 AP / 94.5 AUC**; AVG-ALL = **87.8 AP / 90.0 AUC** (LRS3 trained: RVFA **70.7 / 80.5**, AVG-FV **91.3 / 92.8**). Massive win over unsupervised baselines AVBYOL (AVG-FV 73.9/59.2) and VQ-GAN (55.0/51.8).
  - **Feature Ablation on FakeAVCeleb (AVG-ALL AP/AUC | AVG-FV AP/AUC)**: Naive Bayes 73.1/85.1 | 72.4/86.0; discrete delay CE 80.8/86.5 | 80.0/86.6; distribution CE 84.8/87.9 | 90.3/92.2; **distribution Soft CE 87.8/90.0 | 94.2/94.5**; activation-AV MSE 86.5/87.1 | 91.5/91.9; activation-V MSE — | 77.6/85.9.
  - **Cross-Lingual Transfer (English → Korean KoDF, 100 real + 100 ATFHP/Wav2Lip fake)**: **87.6% AP / 86.9% AUC** zero-shot (vs. Xception 76.9/77.7, FTCN 66.8/68.1, AD-DFD 79.6/82.1, LipForensics 89.5/86.6, RealForensics 95.7/93.6).
- **Limitations**: Fails on manipulations preserving audio-visual synchronization (e.g., face-swap without changing mouth motion; silent videos).

#### **Voice-Face Homogeneity Tells Deepfake (VFD)** (*arXiv 2022*, [`voice_face_homogeneity_2203.02195.pdf`](../papers/INDEX.md))
- **Authors**: Harry Cheng, Yangyang Guo, Tianyi Wang, Qi Li, Xiaojun Chang, Liqiang Nie.
- **Core Insight**: Biometric homogeneity — human voice encodes gender, age, and craniofacial traits correlated with the face. Deepfakes frequently mismatch voice and face identities (probing DFDC: real cosine similarity peaks >0.0, fake <0.0).
- **Architecture**: Dual-stream **non-weight-sharing** extractors (Conv patch projection + 12-block, 12-head Transformer with learnable identity token `[c]`, positional encoding). Inputs: **1 random face frame (224×224)** + **3s audio at 16 kHz (512×300 spectrogram, 100 windows/s)**.
- **Two-Stage Training**:
  1. **Pre-training on VoxCeleb2** (1M+ utterances, 6,112 IDs, 8:1:1 split, no deepfakes): Identity CE loss $L_{\text{cls}}$ + **InfoNCE** $L_I$ ($\tau=0.1$) pulling matched voice-face pairs together.
  2. **Fine-tuning on Deepfake Data**: Upgraded **Real-Fake Contrastive (RFC) loss** ($L_{\text{RFC}} = -\sum t \log \text{softmax}([v_{\text{pos}}, v_{\text{neg},1..Q}])$) using real pairs as positives and fake pairs as negatives without manual anchor mining.
  - Trained on 4× V100 GPUs, batch 128, AdamW (lr $10^{-4}$ pretrain / $5\times 10^{-6}$ finetune, weight decay 0.2), inference threshold $\lambda = -0.1$.
- **Quantitative Results (Table 1 of PDF)**:
  - **DFDC** (6,089R/32,245F train, 1,700R/5,810F test, ambient camera-holder audio filtered): **80.96% ACC / 85.13% AUC** (vs. LipForensics 73.50% AUC, BA-TFD 84.60%, Emotional Forensics 84.40%, Xception 75.52%, F3-Net 75.40%, ViT 76.05%).
  - **FakeAVCeleb** (391R/16,869F train): **81.52% ACC / 86.11% AUC** (vs. F3-Net 81.08%/84.54%, ViT 74.35%/80.49%, Face X-ray HRNet-32 76.75%/79.72%, Xception 71.67%/76.19%).
  - **DeepfakeTIMIT**: **99.95% AUC (LQ)** / **99.82% AUC (HQ)**.
- **Limitations**: Ambient noise can lower real voice-face cosine similarity; requires single identity per video; less effective if voice is cloned *specifically* to match the target appearance/demographics.

#### **Other Surveyed Audio-Visual Fusion Papers (README Lines 276–289 & 398–413)**
- **Joint Audio-Visual Deepfake Detection** (*Zhou & Lim, ICCV 2021*): Multi-stream sync/attention architecture learning intrinsic face-speech interplay jointly instead of late fusion. Showed marked cross-manipulation generalization gains over unimodal and naive late-fusion baselines on DFDC/FakeAVCeleb — though later benchmarked poorly in zero-shot POI-Forensics cross-dataset eval (51.9% HQ / 52.6% LQ AVG AUC across pDFDC/DF-TIMIT/FakeAVCelebV2/KoDF) when trained only on DFDC.
- **AVoiD-DF: Audio-Visual Joint Learning for Detecting Deepfake** (*TIFS 2023*, IEEE paywalled): Exploits both inter-modal and intra-modal disharmony; introduces **DefakeAVMiT** benchmark for partial/full audio and visual manipulations. Outperformed by CVPR24 AVFF (+14.9% ACC / +9.9% AUC on FakeAVCeleb).
- **M2TR: Multi-modal Multi-scale Transformers** (*ICMR 2022*, ACM): Cross-modality fusion block integrating **spatial RGB + frequency-domain** multi-scale patches (not audio-visual, despite sitting in Multi-modal Based section); introduces **SR-DF** dataset.
- **Not Made for Each Other (MDS)** (*Chugh et al., ACM MM 2020*, [abhinavdhall/deepfake](https://github.com/abhinavdhall/deepfake/)): Introduces **Modality Dissonance Score (MDS)** via contrastive loss between audio/visual streams for detection and temporal localization (up to +7% AUC over baselines on DFDC/DF-TIMIT; **98.0%/93.4% pDFDC**, **95.6%/90.0% LQ pDFDC** in POI-Forensics Table 2, but drops to 56–65% on unseen datasets and **12.78 AP@0.5** on LAV-DF fine-grained boundaries).
- **Emotions Don't Lie** (*Mittal et al., ACM MM 2020*): Siamese network comparing **perceived affective/emotional cues** from audio and video; reports **84.4% AUC (DFDC)** and **96.6% AUC (DF-TIMIT)** per-video.
- **FakeAVCeleb / Evaluation of Audio-Video Multimodal Deepfake Dataset** (*Khalid et al., ACM MM 2021 Workshop*, [hasamkhalid/FakeAVCeleb](https://github.com/hasamkhalid/FakeAVCeleb)): Benchmarks unimodal, ensemble, and multimodal detectors on FakeAVCeleb (4 categories: RVRA, RVFA, FVRA, FVFA across FaceSwap, FSGAN, Wav2Lip, SV2TTS); demonstrates why unimodal detectors miss cross-modal fakes.
- **Multimodal Forgery Detection Using Ensemble Learning** (*Hashmi et al., APSIPA 2022*): Combines dedicated Video, Audio, and Audio-Visual networks with decision voting on FakeAVCeleb.
- **Deepfake Video Detection Based on Spatial, Spectral, and Temporal Inconsistencies** (*Lewis et al., AIPR 2020*): Hybrid pipeline fusing spatial CNN features, visual/audio DCT spectral features, and temporal sequence modeling.

---

### 3.2 Lip-Sync & Audio-Visual Speech Forensics

#### **SpeechForensics: Audio-Visual Speech Representation Learning for Face Forgery Detection** (*NeurIPS 2024*, [`speechforensics_neurips24.pdf`](../papers/INDEX.md))
- **Authors**: Yachao Liang, Min Yu, Gang Li, Jianguo Jiang, Boquan Li, Feng Yu, Ning Zhang, Xiang Meng, Weiqing Huang. **GitHub**: [Eleven4AI/SpeechForensics](https://github.com/Eleven4AI/SpeechForensics).
- **Core Method**: Adapts **AV-HuBERT-style self-supervised masked prediction** exclusively on *real* videos to jointly encode local phonetic cues and global semantic audio-visual speech correspondence. Transfers directly to face forgery detection **without requiring fake videos during training**.
- **Quantitative Results (Video-level AUC %)**:
  - **FakeAVCeleb**: **99.0% AUC** overall (beats RealForensics by **+8.8%**; achieves **100% AUC on Wav2Lip**).
  - **KoDF**: **91.7% AUC** (beats RealForensics by **+7.4%**).
  - **FaceForensics++**: **97.6% AUC**.
- **Takeaway**: Strongest published real-only / zero-fake-training AV speech detector in 2024.

#### **Lips Are Lying: Spotting Temporal Inconsistency in Lip-Syncing DeepFakes (LipFD)** (*NeurIPS 2024*, [`lipfd_neurips24.pdf`](../papers/INDEX.md))
- **Authors**: Weifeng Liu, Tianyi She, Jiawei Liu, Boheng Li, Dongyu Yao, Ziyou Liang, Run Wang. **GitHub**: [AaronComo/LipFD](https://github.com/AaronComo/LipFD).
- **Target Threat**: Dedicated **lip-syncing deepfakes** (Wav2Lip, TalkLip, SadTalker) that modify *only* the mouth region while preserving identity and global visual quality, breaking face-swap detectors.
- **Core Method**: Multi-scale region-aware cropping capturing both fine-grained lip motion and **biological correlations between lip movements and head pose/motion** alongside temporal audio-visual alignment (ResNet/transformer visual-audio fusion).
- **New Benchmark**: Introduces **AVLips** built with SOTA lip generators over LRS2, FF++, and DFDC.
- **Results**: **>95.3% average accuracy** on AVLips; **~90.2% accuracy** under real-world video-call degradation (e.g., WeChat compression).

#### **Lost in Translation: Lip-Sync Deepfake Detection from Audio-Video Mismatch** (*CVPRW 2024*, HTML/OpenAccess)
- **Authors**: Matyáš Boháček & Hany Farid (UC Berkeley).
- **Zero-Training Cross-Modal Pipeline**:
  1. Transcribe audio track independently with **Whisper** (ASR).
  2. Transcribe silent video track independently with **Auto-AVSR** (automated lip-reading).
  3. Compute **normalized Levenshtein distance** between the two transcripts.
- **Results**: Authentic videos show low edit distances; lip-sync fakes (Wav2Lip, VideoRetalking) produce significantly higher mismatch (median distances ~0.44–0.69 depending on generator/test set), cleanly separating real vs. fake across in-the-wild footage.
- **Trade-off**: Completely interpretable (human reviewer can literally read the mismatch!) and generator-agnostic; however, **fails on very short clips** due to limited phonetic context, and depends on language support of Whisper/Auto-AVSR.

#### **Lip Sync Matters: A Novel Multimodal Forgery Detector** (*APSIPA 2022*, PDF link `homepage.iis.sinica.edu.tw`)
- Targets high-level semantic mismatches between real video lip movements and audio-synthesized lip sequences (Wav2Lip) via lip-reading encoders; evaluated on FakeAVCeleb.

#### **Lips Don't Lie (LipForensics)** (*CVPR 2021*, [`lips_dont_lie_cvpr21.pdf`](../papers/INDEX.md))
- **Authors**: Alexandros Haliassos, Konstantinos Vougioukas, Stavros Petridis, Maja Pantic (Imperial College London / Facebook). **GitHub**: [ahaliassos/LipForensics](https://github.com/ahaliassos/LipForensics).
- **Note**: *Visual-only* at inference (no audio input), but foundational to every AV mouth-motion paper below.
- **Architecture**: 25 aligned grayscale mouth crops ($25\times 88\times 88\times 1$) → **Frozen** ResNet-18 (with initial 3D conv, 512-D per frame) pretrained on **LRW** (500k+ utterances, 3rd-gen Born-Again distillation) → **Fine-tuned** Multi-Scale Temporal Convolutional Network (**MS-TCN**) + global avg pool + binary linear head (24.8M trainable params vs. 36.0M total).
- **Key Insight**: Freezing the lipreading extractor is critical (**+4.9% avg cross-dataset AUC** over full fine-tuning, **+8.4%** from LRW pretraining). Outperforms Kinetics-400, IG-65M, and ArcFace FR pretraining by **>10–14% accuracy** on FaceShifter/DeeperForensics (Table 6).
- **Quantitative Results (Tables 1–4 of PDF)**:
  - **Cross-manipulation on FF++ HQ (leave-one-out AUC)**: DF **99.7**, FS **90.1**, F2F **99.7**, NT **99.1**, **Avg 97.1%** (beats Face X-ray 94.9%, Xception 77.9%, Patch-based 81.7%).
  - **Cross-dataset AUC (train FF++)**: CDF-v2 **82.4**, DFDC **73.5**, FSh **97.1**, DFo **97.6**, **Avg 87.7%** (beats Face X-ray 81.2%, Xception 75.3%).
  - **Unseen Corruption Robustness (avg AUC across severities 1–5 on FF++ raw)**: Clean **99.9**, Sat **99.9**, Contrast **99.6**, Block-wise **87.4**, Noise **73.8**, Blur **96.1**, Pixel **95.6**, Compression **95.6**, **Avg 92.5%** (vs. Face X-ray 77.5% / 55.2% compress, Xception 78.3% / 62.1% compress).
  - **In-distribution Compressed FF++**: Raw **98.9% ACC / 99.9% AUC**, HQ **98.8 / 99.7**, **LQ 94.2 / 98.1** (vs. Face X-ray LQ **34.2% ACC / 77.3% AUC**).
- **Limitations**: Fails on isolated images, occluded mouths, or face manipulations leaving the mouth untouched.

---

### 3.3 Temporal Forgery Localization (Partial / Content-Driven Manipulation)

#### **Do You Really Mean That? LAV-DF & BA-TFD** (*arXiv 2022/2023*, [`lavdf_batfd_2204.06228.pdf`](../papers/INDEX.md))
- **Authors**: Zhixi Cai, Kalin Stefanov, Abhinav Dhall, Munawar Hayat (Monash University & IIT Ropar).
- **Problem**: Most detectors assume an entire video is fake. In reality, replacing a *single word* ("safe" → "dangerous", 0.65s avg segment) flips sentiment polarity while leaving >90% of frames untouched.
- **LAV-DF Dataset**: **136,304 videos** (36,431 real, 99,873 fake with 114,253 fake segments), **153 VoxCeleb2 identities**, identity-independent split (78,703 train / 31,501 val / 26,100 test). Transcript antonyms selected via NLTK sentiment maximizing $|\Delta S|$. Fake audio via **SV2TTS** (Tacotron 2 + WaveNet), fake video via **Wav2Lip** (224×224). 4 balanced types: Real, Fake-A/Fake-V, Fake-A/Real-V, Real-A/Fake-V. 89.26% of fake segments are <1.0s (range 0–1.6s).
- **BA-TFD Architecture**:
  - Video encoder: 4-block 3D-CNN outputting $F_v \in \mathbb{R}^{C_f \times T}$.
  - Audio encoder: 2D-CNN on log-mel spectrogram aligned to $F_a \in \mathbb{R}^{C_f \times T}$.
  - Heads: Frame classifiers ($FC_v, FC_a$) + Boundary Matching layers ($B_v, B_a \rightarrow \hat{M}_v, \hat{M}_a \in \mathbb{R}^{D\times T}$).
  - Multimodal Fusion: Element-wise weighted average $\hat{M} = \frac{W_v \hat{M}_v + W_a \hat{M}_a}{W_v + W_a}$ with Soft-NMS post-processing.
  - Loss: $L = 0.1 L_c + 2 L_f + L_b + L_{bm}$ ($\delta = 0.99$).
- **Quantitative Results (Tables II–IV of PDF)**:
  - **TFL Full Set**: **AP@0.5 = 76.90**, **AP@0.75 = 38.50**, AR@100 = **66.90** (vs. AVFusion 65.38/23.89, BA-TFD visual-only 58.55/28.60, BMN 24.01/7.61, MDS 12.78/1.62).
  - **TFL Visual-Only Subset**: **AP@0.5 = 85.20**, AP@0.75 = **47.06**, AR@100 = **67.34**.
  - **Classification AUC**: **0.990 on LAV-DF** (vs. F3-Net 0.520, MDS 0.828, EfficientViT 0.965); **0.846 on DFDC subset** (vs. MDS 0.916).
  - **Failure Mode**: Very short ($\le 0.5$s) *video-only* manipulations with smooth transitions and real audio produce noisy boundary outputs.

---

### 3.4 Image-Text Misinformation Grounding & Camera Metadata Cross-Modal Learning

#### **HAMMER / DGM4: Detecting and Grounding Multi-Modal Media Manipulation** (*CVPR 2023*, [`hammer_cvpr23.pdf`](../papers/INDEX.md))
- **Authors**: Rui Shao, Tianxing Wu, Ziwei Liu (HIT Shenzhen & NTU S-Lab). **GitHub**: [rshaojimmy/MultiModal-DeepFake](https://github.com/rshaojimmy/MultiModal-DeepFake). *(Extended in TPAMI as HAMMER++, arXiv:2309.14203.)*
- **DGM4 Dataset**: **230k human-centric news image-text pairs** (from VisualNews: Guardian, BBC, USA Today, WaPo): 77,426 pristine + 152,574 manipulated (66,722 Face Swap via SimSwap/InfoSwap; 56,411 Face Attribute emotion edit via HFGI/StyleCLIP; 43,546 Text Swap via NER+Sentence-BERT; 18,588 Text Attribute sentiment flip via RoBERTa+B-GST; 32,693 mixed multi-modal). 50% perturbed with JPEG/blur.
- **Architecture (HAMMER)**: ViT-B/16 image encoder + BERT-base first 6 layers text encoder + BERT last 6 layers multi-modal aggregator + EMA momentum encoders ($K=65,536$ queue). Trained on 8× V100 GPUs.
  - **Shallow Reasoning**: Manipulation-Aware Contrastive Loss $L_{\text{MAC}}$ (pushes *both* mismatched AND manipulated pairs away) + **LPAA** (Local Patch Attentional Aggregation) for bbox grounding ($L_1$ + GIoU).
  - **Deep Reasoning**: Modality-aware cross-attention for Binary Cls ($L_{\text{BIC}}$), Multi-label Cls ($L_{\text{MLC}}$ for FS/FA/TS/TA), and Token Grounding ($L_{\text{TMG}}$ with momentum soft pseudo-label KL-divergence).
- **Quantitative Results (Table 2 of PDF)**:
  - **Binary Cls**: **93.19% AUC / 14.10% EER / 86.39% ACC** (vs. ViLT 85.16/22.88/78.38, CLIP 83.22/24.61/76.40).
  - **Multi-Label Cls**: **86.22% mAP / 79.37% CF1 / 80.37% OF1** (vs. ViLT 72.37 mAP, CLIP 66.00 mAP).
  - **Image BBox Grounding**: **76.45% IoU_mean / 83.75% IoU50 / 76.06% IoU75** (vs. ViLT 59.32/65.18/48.10).
  - **Text Token Grounding**: **75.01% P / 68.02% R / 71.35% F1** (vs. BERT 50.23 F1, LUKE 43.33 F1, HAMMER-Text-only 37.77 F1).
  - **Key Ablation**: Removing image modality collapses Text Token F1 from **72.08% → 37.77%** (Table 6); Text Attribute (TA) manipulation is the hardest class.

#### **EXIF as Language: Learning Cross-Modal Associations Between Images and Camera Metadata** (*CVPR 2023 Highlight*, [`exif_as_language_cvpr23.pdf`](../papers/INDEX.md))
- **Authors**: Chenhao Zheng, Ayush Shrivastava, Andrew Owens (University of Michigan). **GitHub**: [hellomuffin/exif-as-language](https://github.com/hellomuffin/exif-as-language).
- **Core Idea**: Converts 44 camera EXIF tags (Make, Model, Focal Length, Exposure, Aperture, Software, etc.) into concatenated text strings and trains a **CLIP-style contrastive embedding** between `124×124` full-resolution image patches (**ResNet-50**) and EXIF text (**pretrained DistilBERT**). **Does NOT need EXIF metadata at test time!**
- **Training Data**: 1.5M full-res image+EXIF pairs from YFCC100M (batch 1024, 50 epochs, AdamW lr $10^{-4}$, mixed precision).
- **Zero-Shot Splice Detection & Localization**: Builds patch affinity matrix $A_{ij} = f_\theta(v_i)\cdot f_\theta(v_j)$ (25 patches along longest dimension), scores unmodified likelihood $\phi(v) = \sum \exp(A_{ij}/\tau)$, localizes splice via mean-shift or normalized-cut spectral clustering.
- **Quantitative Results (Tables 2–5 of PDF)**:
  - **Linear Probing Forensics Acc (CASIA I / II, crop)**: **0.85 / 0.84** (beats CLIP 0.82/0.81, MoCo 0.67/0.69, ImageNet 0.64/0.72, CropCLR 0.81/0.80). Radial distortion: Dresden **0.31**, RAISE **0.35**.
  - **Zero-Shot Splice Detection (mAP)**: Columbia **0.99**, DSO **0.66**, RT **0.53** (beats EXIF-SC 0.98/0.61/0.55, CFA 0.83/0.49/0.54).
  - **Zero-Shot Splice Localization (p-mAP / cIoU)**: Columbia **0.92 / 0.98**, DSO **0.56 / 0.85**, In-the-Wild **0.51 / 0.82**, Hays **0.30 / 0.58**, RT **0.23 / 0.74** (handles overexposed regions better than EXIF-SC and avoids semantic shortcuts of CropCLR/OSN).
  - **Key Ablation**: Fixed tag order matters (**0.85** vs. random order **0.77** on CASIA I); full 44 tags beat Camera Model alone (**0.80**) and YFCC captions (**0.70**).
- **Failure Modes**: Copy-move tampering (same camera properties) and very small splices (coarse patch grid).

---

## 4. Deep Dive II: Audio-Only Deepfake Detection

#### **WaveFake: A Data Set to Facilitate Audio Deepfake Detection** (*NeurIPS 2021*, [`wavefake_neurips21.pdf`](../papers/INDEX.md))
- **Authors**: Joel Frank & Lea Schönherr (Ruhr University Bochum). **GitHub**: [RUB-SysSec/WaveFake](https://github.com/RUB-SysSec/WaveFake). **Dataset**: Zenodo 5642694 (CC-BY-SA 4.0).
- **Dataset Stats**: **117,985 clips (~196 hours, 16-bit PCM WAV)** across **2 languages** (English LJSpeech 13.1k ref; Japanese JSUT 5k ref) and **6 vocoder architectures** (MelGAN, MelGAN-L, FB-MelGAN, MB-MelGAN, HiFi-GAN, WaveGlow, Parallel WaveGAN) + full Conformer+PWG **TTS** on 16,283 Common Voice novel phrases.
- **Key Spectral Discovery**: All vocoders exhibit high-frequency spectral artifacts and lower/less varied fundamental pitch (LJSpeech avg 137.61 Hz ± 49.64 vs. vocoders 130.94–135.80 Hz ± 46.15–48.90). MelGAN and WaveGlow leave repeating horizontal spectrogram artifacts (absent in STFT-loss vocoders like PWG/FB-MelGAN/HiFi-GAN).
- **Baseline Results (Tables 2–3, Equal Error Rate — lower is better)**:
  - **LFCC-GMM** strictly beat MFCC-GMM (high-frequency linear filterbank retains vocoder artifacts). Best single-source prior: **FB-MelGAN → 0.062 aEER** (cross-lingual JSUT: 0.026/0.058!). Leave-one-out improved to **0.058 aEER**.
  - **RawNet2** (end-to-end CNN-GRU on raw waveform): Severe single-source overfitting (**0.258–0.363 aEER**; catastrophic **0.922–0.999 EER** on cross-lingual JSUT), proving neural audio detectors memorize vocoder artifacts and require multi-distribution training (achieves 0.04 aEER leave-one-out at cost of ~13% in-domain errors).
  - **Explainability**: Includes **BlurIG** spectrogram attribution.

#### **SLIM: Style-Linguistics Mismatch Model for Generalized Audio Deepfake Detection** (*NeurIPS 2024*, [`slim_neurips24.pdf`](../papers/INDEX.md))
- **Authors**: Yi Zhu, Surya Koppisetti, Trang Tran, Gaurav Bharaj (Reality Defender).
- **Core Hypothesis**: Natural human speech tightly couples **style/paralinguistics** (tone, emotion, vocal tract traits) with **linguistics** (verbal/semantic content). TTS and Voice Conversion decouple these, creating measurable mismatches.
- **Two-Stage Architecture**:
  1. **Stage 1 (Real-Only SSL Pretraining)**: Frozen Wav2Vec / XLSR frontends (SER-tuned for style subspace, ASR-tuned for linguistics subspace) + bottleneck projection heads trained with cross-subspace alignment ($L_{\text{cross}}$) and intra-subspace redundancy/orthogonality loss ($L_{\text{intra}}$) *exclusively on real speech*.
  2. **Stage 2 (Frozen Classification)**: Concatenates mismatch dependency features with standard acoustic features into a lightweight head (ASP+MLP, LLGF, LCNN, or linear probe).
- **Quantitative Results (EER %, lower is better)**:

| Backend Head | ASVspoof 2019 (LA) | ASVspoof 2021 (DF) | In-the-Wild | MLAAD-EN |
|---|---:|---:|---:|---:|
| **Original (ASP + MLP)** | 0.6% | 8.3% | 12.9% | 13.5% |
| **LLGF** | 0.4% | 7.5% | 13.5% | 13.0% |
| **LCNN** | 0.3% | 7.9% | 12.8% | 13.9% |
| **Linear Probe (None)** | 0.9% | 9.1% | 13.1% | 13.7% |

- **Explainability**: Explicitly quantifies *distance* between style and linguistics subspaces, unlike black-box RawNet/AASIST scores. Note: end-to-end frontend fine-tuning improves some OOD scores but entangles subspaces and harms interpretability.

---

## 5. Deep Dive III: Biological & Behavioral Signal Forensics

Biological signal detectors exploit involuntary human physiology (cardiac pulse/blood volume via **rPPG**, eye blinks, micro-expressions, facial muscle **Action Units**) that synthetic generators do not explicitly model.

#### **DeepFakesON-Phys: DeepFakes Detection based on Heart Rate Estimation** (*arXiv 2020*, [`deepfakeson_phys_2010.00400.pdf`](../papers/INDEX.md))
- **Authors**: Javier Hernandez-Ortega, Ruben Tolosana, Julian Fierrez, Aythami Morales (BiDA Lab, UAM). **GitHub**: [BiDAlab/DeepFakesON-Phys](https://github.com/BiDAlab/DeepFakesON-Phys).
- **Architecture**: **Convolutional Attention Network (CAN)** adapted from **DeepPhys** (ECCV 2018), pretrained for rPPG heart-rate estimation on **COHFACE**. Two parallel CNN branches on `36×36×3` inputs:
  - *Motion Model*: Normalized frame difference $I(t)-I(t-1)$ capturing subtle blood-perfusion color shifts.
  - *Appearance Model*: Normalized raw frame $I(t)$ providing skin-region attention masks (via 1×1 conv + sigmoid) multiplied into Motion Model at two stages.
  - **Transfer Learning**: *All conv layers frozen*; only final FC + sigmoid classification layer retrained.
- **Quantitative Results (Identity-disjoint splits, frame-level)**:
  - **Celeb-DF v2**: **99.9% AUC / 98.7% ACC** (40 dev / 19 eval IDs).
  - **DFDC Preview**: **98.2% AUC / 94.4% ACC**.
- **Strength & Caveat**: Extremely lightweight preprocessing (face detector + resize only — no 81-landmark tracking or Eulerian color magnification like DeepRhythm). **Critical Caveat**: Separate model trained per dataset (*intra-dataset* frame-level evaluation — cross-dataset generalization not established!), and vulnerable to external artificial illumination flickering in the cardiac frequency band (0.7–3 Hz). Also, heavy video compression destroys faint 1–2 pixel intensity pulse oscillations.

#### **AUNet: Learning Relations Between Action Units for Face Forgery Detection** (*CVPR 2023*, CVF OpenAccess)
- **Authors**: Weiming Bai, Yufan Liu, Zhipeng Zhang, Bing Li, Weiming Hu.
- **Core Idea**: Models **Facial Action Unit (AU)** anatomical co-occurrence/dependency relations (e.g., lip puller + cheek raiser) disrupted by face manipulation pipelines.
- **Results**: FF++ c23 in-dataset AUC — DF **99.98%**, F2F **99.60%**, FS **99.89%**, NT **98.38%**, **Avg 99.46%**. Cross-dataset **Celeb-DF AUC ~73.8%** (shows pure AU-relation cues still struggle under domain shift without temporal/identity/audio grounding).

#### **Full Catalog of Remaining Biological Signal Papers (README Lines 414–429 & ACM MM 2020)**

| Paper & Venue | Signal / Mechanism | Key Reported Results & Caveats |
|---|---|---|
| **FakeCatcher** (*Ciftci et al., TPAMI 2020*) | Multi-region facial rPPG pulse signals + spectral/temporal features → SVM/CNN | FF **96.00%**, FF++ **94.65%**, Celeb-DF **91.50%**, custom wild **91.07%**, pairwise **99.39% ACC**; commercialized as Intel FakeCatcher |
| **DeepRhythm** (*Qi et al., ACM MM 2020*) | Motion-magnified ST rPPG map + dual spatial-temporal attention | FF++ DF/FS **~100% ACC**, but drops to **64.1% ACC** on DFDC Preview; heavy 81-landmark + color-magnification preprocessing |
| **How Do the Hearts of Deep Fakes Beat?** (*Ciftci et al., IJCB 2020*) | Interpreting generator residuals with biological rPPG signals | Extends FakeCatcher to **source model attribution** (which generator produced the fake) |
| **Predicting Heart Rate Variations via Neural ODE** (*Fernandes et al., ICCVW 2019*) | Neural-ODE trained *only* on real heart-rate trajectories | Early proof-of-concept on DeepfakeTIMIT & commercial fakes; flags deviating continuous HR dynamics |
| **Local Attention & Long-Distance Interaction of rPPG** (*The Visual Computer 2023*) | Multi-scale ST PPG maps + Mask-Guided Local Attention (MLA) + Temporal Transformer | Captures both local region PPG inconsistency and long-range temporal pulse drift |
| **Benchmarking Joint Face Spoofing & Forgery Detection** (*Yu et al., arXiv:2208.05401*) | Two-branch visual + physiological rPPG (ST map + Continuous Wavelet Transform) | Unified benchmark uniting **Physical Presentation Attacks (3D mask/replay)** + **Digital Deepfakes** |
| **Visual Representations of Physiological Signals** (*Stefanov et al., arXiv:2207.08380*) | Converts rPPG/physiological signals into visual heatmaps; GCN fusion with audio + video | Multimodal A+V+Phys architecture |
| **Pixel-wise AR & PPG Correlation from Faint Signals** (*Mao & Yang, arXiv:2110.15561*) | Dual-domain: spatial pixel-wise autoregressive (AR) correlation + temporal PPG pulse | Combines low-level upsampling smoothing traces with cardiac cues |
| **Study of Detecting Behavioral Signatures** (*Miao et al., arXiv:2208.03561*) | Eye movements, head-motion dynamics, micro-expressions | Flags driver-vs-target behavioral mismatch without relying on subtle skin color pulse |
| **Detecting Deep-Fake Videos from Aural & Oral Dynamics** (*Agarwal & Farid, CVPRW 2021*) | Coupling between speech acoustics (aural) and mouth/jaw/lip motion (oral) | Extends phoneme-viseme mismatches (M/B/P) to continuous dynamic biometrics |
| **Countering Spoof: Multidimensional Biological Signals** (*SCN 2021*, Hindawi) | Ensemble of eye-blinking, micro-expressions, head pose, pulse/blood flow | Probabilistic fusion across heterogeneous biological reflexes |
| **Effective Use of BPM Information** (*ICTC 2021*) | Beats-per-minute (BPM) rPPG extraction & physiological plausibility filtering | Lightweight pulse screening; sensitive to lighting & compression |

> [!WARNING]
> **Engineering Reality Check on rPPG**: Cardiac rPPG signals reside in ~0.7–3 Hz with amplitudes <1–2 intensity levels. While impressive on uncompressed/HQ benchmarks (91–99.9%), **H.264 QP40 social-media compression, motion blur, dark/flickering LED lighting, and low resolution severely attenuate real pulse signals**. Treat rPPG as a **high-precision corroborating signal on HQ video** (and joint anti-spoofing/liveness check), *never* as a standalone detector for compressed web clips.

---

## 6. Deep Dive IV: Identity-Related Forensics

Identity methods split cleanly into **Reference-Free** (checking self-consistency within the suspect video) and **Reference-Assisted / POI** (verifying suspect against authentic reference media of the claimed person).

#### **ICT / ICT-Ref: Protecting Celebrities from DeepFake with Identity Consistency Transformer** (*CVPR 2022*, [`ict_cvpr22.pdf`](../papers/INDEX.md))
- **Authors**: Xiaoyi Dong, Jianmin Bao, Dongdong Chen, Ting Zhang, Weiming Zhang, Nenghai Yu, Dong Chen, Fang Wen, Baining Guo (USTC & Microsoft Research Asia). **GitHub**: [LightDXY/ICT_DeepFake](https://github.com/LightDXY/ICT_DeepFake).
- **Core Idea**: Face-swapping replaces the **inner face** while keeping the **outer face** (jaw, hair, contour, ears). ICT learns **two identity tokens** (`inner` & `outer`) simultaneously in a single 12-block, 12-head ViT (21.45M params, `112×112` input, `14×14` patches, 384-dim).
- **Fake-Free Training**: Trained *exclusively* on **MS-Celeb-1M** (10M images, 1M IDs) using simple mask-blended swaps of two real people (deformed convex-hull mask + local RGB mean color correction). **Zero GAN/deepfake generators needed.**
- **Loss**: Shared ArcFace identity head ($s=64, m=0.3$) + critical **Consistency Loss** $L_{\text{consist}}$ pulling $f_{ij}^{\text{in}} \leftrightarrow f_{ji}^{\text{out}}$ together for the same ID (removing it drops AUC by **23–40%**!).
- **Inference Modes**:
  - **ICT (zero-ref)**: $D_{\text{in\_out}} = \|f^{\text{in}} - f^{\text{out}}\|_2$.
  - **ICT-Ref (reference-assisted)**: Automatically retrieves nearest neighbor from reference gallery (10 images/ID) using $f^{\text{in}}$ and $f^{\text{out}}$ separately; fuses $D_{\text{ref}} = \lambda D_{\text{in\_out}} + \omega(\alpha_{\text{in}})D_{\text{out}} + \omega(\alpha_{\text{out}})D_{\text{in}}$. Note: $D_{\text{in}}$ alone beats $D_{\text{out}}$ by +5% because outer face is unmanipulated and retrieves the true target ID cleanly!
- **Quantitative Results (Open-Set Frame-Level AUC %, Tables 1–2)**:
  - **ICT (zero-ref)**: DFD **84.13**, FF++ **90.22**, Deeper **93.57**, CD1 **81.43**, CD2 **85.71**, **Avg 87.01%** (beats Face X-ray 79.16%, Xception-c23 79.56%, DSP-FWA 78.56%).
  - **ICT-Ref (10 ref imgs/ID)**: DFD **93.17**, FF++ **98.56**, Deeper **99.25**, CD1 **96.41**, CD2 **94.43**, **Avg 96.34%**.
  - **Real-world YouTube "Ctrl Shift Face"**: ICT **94.36% AUC**; **ICT-Ref 100.0% AUC** (vs. Xception-c23 75.90%, Face X-ray 82.54%).
  - **Res50 vs. ViT Ablation**: Shared ResNet-50 fails to converge (`NaN`); split-model ResNet-50 takes **4× params (87.6M)** and still trails ICT (CD2 84.66 vs. 85.71).
- **Limitation**: Explicitly targets **face swapping** only; fails on **face reenactment** (identity unchanged).

#### **POI-Forensics: Audio-Visual Person-of-Interest DeepFake Detection** (*arXiv 2022/2023*, [`poi_forensics_2204.03083.pdf`](../papers/INDEX.md))
- **Authors**: Davide Cozzolino, Alessandro Pianese, Matthias Nießner, Luisa Verdoliva (Univ. Federico II & TUM). **GitHub**: [grip-unina/poi-forensics](https://github.com/grip-unina/poi-forensics).
- **Core Idea**: Shifts from *"real or fake?"* to *"is this the claimed POI (both moving face and voice)?"* Trained **exclusively on real videos** (4,608 train / 512 val VoxCeleb2 IDs; FakeAVCelebV2's 500 IDs excluded). No re-training needed per new POI!
- **Architecture**: Two **ResNet-50 (GroupNorm)** encoders outputting 256-D embeddings per 3-second segment (Video: 25 evenly spaced cropped frames; Audio: `300×257` amplitude spectrogram, 25ms win, 10ms stride).
- **Training**: Multi-way contrastive loss $L_{\text{tot}} = L_v + L_a + \lambda L_{av}$ ($\lambda=1, \tau=0.01$, Euclidean distance). Heavy augmentations (compression, blur, noise, cutout, color jitter).
- **Test-Time Scoring**: Needs reference set $R$ of **≥10 pristine ~30s videos (~100 segments, ~5–10 min)**; *variety matters more than sheer length* (1 long video ≤84% AUC vs. multiple videos >92% AUC). Computes z-normalized max-similarity index $\hat{S}_m^{\text{POI}}(c) \sim \mathcal{N}(0,1)$ per modality and fuses via **minimum** of $\{a, v, av\}$ (enabling closed-form false-alarm threshold setting!).
- **Quantitative Results (Tables 1–3 of PDF, Video-level AUC / ACC %)**:
  - **High Quality (H.264 QP23)**: pDFDC **95.2/86.7**, DF-TIMIT **99.2/85.7**, FakeAVCelebV2 **94.1/86.6**, KoDF **89.9/81.1**, **AVG 94.6% / 85.0%** (beats RealForensics 92.3/77.3, Seferbekov 92.0/83.5, LipForensics 89.5/69.3, ID-Reveal 87.0/74.3, ICT-Ref 84.7/74.8, MDS 71.3/68.5, Joint AV 51.9/50.1).
  - **Low Quality (H.264 QP40, 25fps, AAC 16kHz 48kbps)**: pDFDC **93.9/82.0**, DF-TIMIT **98.2/76.3**, FakeAVCelebV2 **94.4/88.7**, KoDF **89.0/81.5**, **AVG 93.9% / 82.1%** — **massive +11% AUC / +12% ACC lead** over Seferbekov (71.4/59.9), RealForensics (69.4/59.0), LipForensics (65.3/53.5), FTCN (58.9/52.4).
  - **Adversarial FGSM Attack (KoDF, video-only)**: **80.5% AUC / 73.0% ACC / 49.6% Pd@10%** (vs. ICT-Ref 78.0/65.3, ID-Reveal 73.4/67.1, Seferbekov 61.5/56.7, LipForensics 54.8/48.0).
  - **Modality Ablation**: Audio index lifts avg AUC by **+15–20%**; catches audio-only and real-audio-swapped cheapfakes. Face-swap hits near-100% in just **one 3s snippet**; facial reenactment needs **~20s** to plateau at ~80% AUC.

#### **ID-Reveal: Identity-Aware DeepFake Video Detection** (*ICCV 2021*, [`id_reveal_iccv21.pdf`](../papers/INDEX.md))
- **Authors**: Davide Cozzolino, Andreas Rössler, Justus Thies, Matthias Nießner, Luisa Verdoliva (Univ. Federico II & TUM & MPI). **GitHub**: [grip-unina/id-reveal](https://github.com/grip-unina/id-reveal).
- **Core Idea**: Compresses each face frame to a **62-D 3D Morphable Model (3DMM)** vector (40 shape + 10 expression + 12 rigid pose via Guo et al.), stripping lighting, texture, and compression artifacts! Models *person-specific temporal talking motion* exclusively on real VoxCeleb2 videos (5,120 train / 512 val IDs, 96-frame clips).
- **Adversarial Training**: **Temporal ID Network** ($N_T$) trained with distance-based logistic log-loss alongside an adversarial **3DMM Generative Network** ($N_G$, cycle-consistent) that swaps frame-level appearance onto another person's expressions — forcing $N_T$ to rely on *temporal behavior* rather than static 3D shape.
- **Quantitative Results (Tables 2–3 of PDF, Video-level ACC / AUC)**:
  - **DFD (trained DFDC / VoxCeleb2)**: HQ FR **75.6% / 0.87**, HQ FS **84.8% / 0.96**, **LQ FR 81.8% / 0.90** (vs. Seferbekov 49.4%/0.47, Xception 49.8%/0.48, A&B 59.5%/0.60!), **LQ FS 78.1% / 0.94** (vs. Seferbekov 61.9%/0.67).
  - **DFDCp / CelebDF (trained FF++ / VoxCeleb2)**: HQ DFDCp **80.4/0.91**, CelebDF **71.6/0.84**; **LQ DFDCp 73.9/0.86**, **LQ CelebDF 64.4/0.80** (+16% avg ACC over best supervised method on LQ!).

#### **Other Surveyed Identity-Related Papers (README Lines 124–289 & 461–479)**
- **Implicit Identity Driven Deepfake Face Swapping Detection** (*Huang et al., CVPR 2023*): Disentangles **explicit identity** (source face recognizer features) vs. **implicit identity** (residual target structural identity) using **Explicit Identity Contrast (EIC)** and **Implicit Identity Exploration (IIE)** losses. Cross-dataset (train FF++ c23): **Celeb-DF 79.16% ACC / 79.37% AUC**; **DFDC 83.80% ACC / 81.23% AUC** (+4.52% AUC over DCL). *Reference-free.*
- **TI2Net: Temporal Identity Inconsistency Network** (*Liu et al., WACV 2023*): *Reference-agnostic* temporal detector encoding per-frame identity vectors, computing frame-to-frame temporal identity differences with triplet loss. High in-dataset FF++ AUC (~99.95% reported in citing benchmarks); generalizes across unseen identities without reference sets.
- **Protecting World Leaders Against Deep Fakes** (*Agarwal & Farid et al., CVPRW 2019*): Seminal soft-biometric POI approach modeling correlations of Action Units and head pose per speaker using one-class SVMs (96.3% AUC on own FaceSwap HQ).
- **Detecting Deep-Fake Videos from Appearance and Behavior (A&B)** (*Agarwal, El-Gaaly, Farid, Lim, WIFS 2020*): Combines static face recognition + metric-learned facial expression/head-movement behavior; outperformed by ID-Reveal by +13–14% on DFDCp/CelebDF.
- **Protecting World Leaders Using Facial, Gestural, and Vocal Mannerisms** (*Boháček & Farid, PNAS 2022*): Jointly models **face + hand/body gestures + vocal mannerisms** from *hours* of authentic footage per leader (one-class SVMs); resilient against both AI fakes and human impersonators, but high enrollment barrier.
- **Protecting World Leader Using Facial Speaking Pattern** (*Chu et al., IEEE SPL 2022*): Dual-stream **Action Unit Transformer + Lip-Motion TCN** capturing speaking patterns against lip-sync/reenactment fakes.
- **Identity-Driven DeepFake Detection (OuterFace)** (*Dong et al., arXiv:2012.03930*): Precursor to ICT by same MSRA/USTC team; introduces **Vox-DeepFake** dataset and outer-face verification given a reference identity image.
- **An Experimental Evaluation on Deepfake Detection using Deep Face Recognition** (*ICCST 2021*): Benchmarks pre-trained face recognition backbones/losses on FF++ and Celeb-DF, showing stronger generalization than vanilla 2-class CNNs.
- **This Face Does Not Exist... But It Might Be Yours!** (*Tinsley et al., WACV 2021*): Demonstrates **identity leakage** from training sets into StyleGAN-generated synthetic faces (privacy/forensic implication rather than detector).

---

## 7. Cross-Paradigm Quantitative Comparison Table

| Method | Venue | Category | Zero-Ref? | Needs Fake Train Data? | Backbone / Signal | Best Headline Results | GitHub |
|---|---|---|---|---|---|---|---|
| **AVFF** | CVPR 2024 | AV Fusion | Yes | Yes (Stage 2) | CAV-MAE complementary masking | FakeAVCeleb **99.1% AUC / 98.6% ACC**; KoDF **95.5% AUC / 93.1% AP** | (see paper) |
| **SpeechForensics** | NeurIPS 2024 | AV Speech | Yes | **No (Real-only)** | AV-HuBERT masked prediction | FakeAVCeleb **99.0% AUC** (**100% Wav2Lip**); KoDF **91.7%**; FF++ **97.6%** | [Eleven4AI/SpeechForensics](https://github.com/Eleven4AI/SpeechForensics) |
| **LipFD** | NeurIPS 2024 | Lip-Sync | Yes | Yes | Multi-scale lip+head + audio | AVLips **>95.3% ACC**; video-call **~90.2% ACC** | [AaronComo/LipFD](https://github.com/AaronComo/LipFD) |
| **Lost in Translation** | CVPRW 2024 | AV→Text | Yes | **No (Zero-shot)** | Whisper + Auto-AVSR Levenshtein | Clear separation (median dist ~0.44–0.69 on lip-sync fakes) | — |
| **AVAD** | CVPR 2023 | AV Anomaly | Yes | **No (Real-only)** | ResNet18(2+3D)+VGG-M+AR Trans. | FakeAVCeleb AVG-FV **94.5% AUC / 94.2% AP**; KoDF **86.9% AUC** | [cfeng16/audio-visual-forensics](https://github.com/cfeng16/audio-visual-forensics) |
| **HAMMER** | CVPR 2023 | Img+Text | Yes | Yes | ViT-B/16 + BERT + LPAA | DGM4 **93.19% AUC / 86.22% mAP / 76.45 IoU / 71.35 F1** | [rshaojimmy/MultiModal-DeepFake](https://github.com/rshaojimmy/MultiModal-DeepFake) |
| **EXIF as Language** | CVPR 2023 | Img+EXIF | Yes | **No (Real-only)** | ResNet-50 + DistilBERT | Columbia **0.99 det mAP / 0.92 p-mAP**; CASIA I/II **0.85/0.84** | [hellomuffin/exif-as-language](https://github.com/hellomuffin/exif-as-language) |
| **VFD** | arXiv 2022 | Voice-Face ID | Yes | Yes (Stage 2) | Dual 12-block ViT + RFC | DFDC **85.13% AUC**; FakeAVCeleb **86.11% AUC**; DF-TIMIT **99.95/99.82** | — |
| **BA-TFD** | arXiv 2022 | AV Temp Loc | Yes | Yes | 3D-CNN + 2D-CNN + BMN Fusion | LAV-DF **76.90 AP@0.5 / 0.990 AUC**; DFDC sub **0.846 AUC** | (LAV-DF project) |
| **LipForensics** | CVPR 2021 | Mouth Motion | Yes | Yes (Stage 2) | Frozen LRW ResNet18+MS-TCN | FF++ LOOCV **97.1%**; Cross **87.7%**; Corruptions **92.5%**; LQ **98.1%** | [ahaliassos/LipForensics](https://github.com/ahaliassos/LipForensics) |
| **SLIM** | NeurIPS 2024 | Audio-Only | Yes | Stage 2 only | Frozen Wav2Vec/XLSR + Style/Ling | ASV19 **0.3–0.9% EER**; ASV21 **7.5–9.1%**; ITW **12.8–13.5%**; MLAAD **13.0–13.9%** | — |
| **WaveFake** | NeurIPS 2021 | Audio Dataset | Yes | Yes | 117,985 clips, LFCC-GMM / RawNet2 | LFCC-GMM **0.058–0.062 aEER**; RawNet2 **0.258–0.363** (1-src) | [RUB-SysSec/WaveFake](https://github.com/RUB-SysSec/WaveFake) |
| **DeepFakesON-Phys** | arXiv 2020 | rPPG Pulse | Yes | Yes (FC head) | Frozen DeepPhys CAN (`36×36`) | Celeb-DF v2 **99.9% AUC**; DFDC-P **98.2% AUC** *(intra-dataset)* | [BiDAlab/DeepFakesON-Phys](https://github.com/BiDAlab/DeepFakesON-Phys) |
| **AUNet** | CVPR 2023 | Action Units | Yes | Yes | AU relation modeling | FF++ **99.46% AUC**; Celeb-DF cross **~73.8%** | — |
| **ICT / ICT-Ref** | CVPR 2022 | Face ID | Yes / Ref | **No (Fake-free)** | 12-block ViT (inner+outer, 21.5M) | Open-set **87.01%** (ICT) / **96.34%** (ICT-Ref); YT **94.4% / 100%** | [LightDXY/ICT_DeepFake](https://github.com/LightDXY/ICT_DeepFake) |
| **POI-Forensics** | arXiv 2022 | AV POI ID | **No** (10 vids) | **No (Real-only)** | Dual ResNet-50 (GN) contrastive | HQ **94.6% AUC / 85.0% ACC**; **LQ 93.9% / 82.1%**; FGSM **80.5%** | [grip-unina/poi-forensics](https://github.com/grip-unina/poi-forensics) |
| **ID-Reveal** | ICCV 2021 | 3DMM Motion ID | **No** (Ref vids) | **No (Real-only)** | 62-D 3DMM + Adv Temporal ID | DFD LQ FR **0.90 AUC / 81.8% ACC**; DFDCp LQ **0.86 / 73.9%** | [grip-unina/id-reveal](https://github.com/grip-unina/id-reveal) |
| **Implicit ID Driven** | CVPR 2023 | Face ID | Yes | Yes | Explicit/Implicit ID (EIC+IIE) | CDF **79.37% AUC**; DFDC **81.23% AUC** | — |
| **TI2Net** | WACV 2023 | Temporal ID | Yes | Yes | Frame-diff ID embedding + Triplet | FF++ **~99.95% AUC** (reference-agnostic) | — |

---

## 8. Engineering Recommendations: Integrating into a Large Multimodal Detection Platform

No single signal covers all threat vectors (face-swap, reenactment, lip-sync, voice cloning, partial word splice, image-text manipulation, and social-media compression). A production platform should orchestrate **tiered, modality-routed specialists** with calibrated confidence fusion:

```mermaid
flowchart LR
    In["Incoming Media (Video / Audio / Image+Text)"] --> Router{"Modality & Quality Router"}

    Router -->|"Video + Speech"| AV["AV Specialist Tier<br/>1. SpeechForensics (real-only AV)<br/>2. AVFF (fused SSL)<br/>3. LipFD (lip-sync + head)<br/>4. BA-TFD (segment localization)"]
    Router -->|"Audio present"| AUD["Audio Specialist Tier<br/>1. SLIM (style-linguistics mismatch)<br/>2. Multi-vocoder LFCC/SSL head"]
    Router -->|"Visual face (HQ / low blur)"| BIO["Physiological & Motion Tier<br/>1. LipForensics (mouth MS-TCN)<br/>2. DeepFakesON-Phys / rPPG (HQ only)<br/>3. AUNet (expression sanity)"]
    Router -->|"Face + Claimed VIP/POI"| ID["Identity Verification Tier<br/>Zero-Ref: ICT + VFD<br/>Ref-Known: POI-Forensics + ID-Reveal + ICT-Ref"]
    Router -->|"Static Image / News Card"| META["Cross-Modal & Metadata Tier<br/>1. EXIF as Language (splice loc)<br/>2. HAMMER (image-text grounding)"]

    AV --> Fuse["Calibrated Risk & Evidence Aggregator<br/>(Quality-weighted + z-score normalized + explainable snippets)"]
    AUD --> Fuse
    BIO --> Fuse
    ID --> Fuse
    META --> Fuse

    Fuse -->|"Flagged borderline lip-sync"| X["Slow Interpretability Tier<br/>Whisper vs. Auto-AVSR Transcript Diff"]
    X --> Out["Final Verdict + Localized Timestamps / BBoxes / Text / Mismatch Proof"]
    Fuse --> Out
```

### Concrete Integration Design Principles

1. **Gate signals by media quality & modality availability**:
   - **Never run rPPG blindly on QP40 / low-res social clips** — weight it by SNR / resolution / illumination stability.
   - **Fallback gracefully when audio is stripped or silent**: route to `LipForensics` + `ICT` + `Implicit ID` instead of allowing missing audio to corrupt AV scores.
   - **Watch for multi-speaker / off-camera voice** (highlighted as a real noise source in DFDC/VFD): run active-speaker detection before scoring AV sync (`AVAD`, `SpeechForensics`, `LipFD`) or `VFD`.
2. **Pair Zero-Reference Generalists with Optional POI Enrollment**:
   - Default path: **`SpeechForensics` + `AVFF` + `LipFD` + `SLIM` + `ICT`**.
   - High-value protection tier (executives, politicians, public figures): Maintain a **diverse reference gallery** (10+ pristine 30s clips across lighting/venues, per POI-Forensics ablation — *diversity > duration*) to unlock **`POI-Forensics` + `ID-Reveal` + `ICT-Ref`**, which deliver **+11–16% AUC resilience on heavily compressed/adversarial clips** and stop even human-impersonation / real-audio-swap cheapfakes.
3. **Add Partial-Manipulation Temporal Localization**:
   - Global video classifiers miss 0.5–1.5s word swaps (`LAV-DF` shows F3-Net collapsing to 0.520 AUC). Run a sliding-window **`BA-TFD`** or frame-level **`AVAD` anomaly curve** to surface *exact suspicious timestamps* to analysts.
4. **Exploit Zero-Shot Cross-Modal "Explainable Second Opinion"**:
   - On borderline or high-stakes talking-head clips (>3s), run **Lost in Translation (Whisper ASR vs. Auto-AVSR lip-read)**. Its normalized Levenshtein distance and side-by-side transcript diff provide legally and editorially interpretable proof.
   - For audio clips flagged by **SLIM**, surface the **style-vs-linguistics mismatch score** alongside spectrogram attribution (BlurIG from **WaveFake**).
   - For news cards/memes, run **HAMMER** to return manipulated face bboxes and exact tampered words; for spliced photos, run **EXIF as Language** patch-affinity clustering (works even when EXIF headers are stripped!).
5. **Calibrate Thresholds Per Modality & Attack Type**:
   - As `POI-Forensics` Table 2 proves, AUC can look great (90%+) while fixed-0.5 Accuracy drops 15–20 points. Use **z-score normalization against pristine calibration sets** (as in POI-Forensics' $\mathcal{N}(0,1)$ modeling) to enforce predictable false-alarm rates (e.g., `Pd@10%` or `Pd@1%` FMR) and trigger human review cleanly.
6. **Latency & Compute Tiering**:
   - **Fast Triage (<100–300 ms/clip)**: `ICT` (21.5M params, `112×112`), `DeepFakesON-Phys` (`36×36`), `LFCC-GMM`, `EXIF as Language` (single pass).
   - **Standard GPU Tier (0.5–2 s/clip)**: `LipForensics`, `SLIM`, `POI-Forensics`, `ID-Reveal`, `AVAD`, `LipFD`, `BA-TFD`, `HAMMER`.
   - **Heavy / On-Demand Audit Tier**: `AVFF` / `SpeechForensics` full-clip passes + `Whisper + Auto-AVSR` transcript mismatch verification.

# Deepfake Detection Research — Datasets, Competitions & Tools

> **Scope:** Comprehensive reference covering **all Video & Image Datasets**, **all 4 Competitions**, **all 4 Commercial/Security Tools & Websites**, **extra conference/recent dataset benchmarks** (`DF-Platter`, `KoDF`, `OpenForensics`, `DeepFake MNIST+`, `WaveFake`, `DeepfakeBench`, `LAV-DF`, `AV-Deepfake1M`, `DF40`, `NVFAIR`), **16 verified downloaded open-access PDFs** in [`pdfs/01_datasets/`](../papers/INDEX.md), and a **recommended dataset & benchmark stack** for building a large-scale deepfake detection platform.
> **Source baseline:** [`repo/README.md`](../README.md) (lines 42–123 + dataset papers in lines 124–289).
> **URL probe date:** 2026-12-28 (live `curl.exe --ssl-revoke-best-effort -L`).

---

## 0. Downloaded PDF Inventory (`pdfs/01_datasets/`)

**16 valid open-access PDFs** downloaded and verified (`%PDF-` magic header, all >700 KB; total **180.50 MB**).
*(Note: CVF Open Access returned HTTP 403 to curl, so `Celeb-DF`, `DeeperForensics`, and `OpenForensics` were fetched from arXiv. `DF-Platter` CVPR 2023 has no arXiv preprint and CVF returned 403; its metadata was collected via CVF/Semantic Scholar/IAB Lab page.)*

| # | Local PDF | Size | Primary Source URL | Paper-Read Status |
| - | --------- | ---- | ------------------ | ----------------- |
| 1 | [01_FaceForensicsPP_1901.08971.pdf](../papers/INDEX.md) | 6.71 MB | https://arxiv.org/pdf/1901.08971.pdf | Deeply read (pp. 6–8 rendered: Table 1, Table 2, pipeline) |
| 2 | [02_CelebDF_1909.12962.pdf](../papers/INDEX.md) | 1.80 MB | https://arxiv.org/pdf/1909.12962.pdf | Deeply read + cross-verified against Celeb-DF++ Table I & V |
| 3 | [03_DFDC_2006.07397.pdf](../papers/INDEX.md) | 7.61 MB | https://arxiv.org/pdf/2006.07397.pdf | Deeply read (pp. 2–12: Table 1, Table 2 Kaggle winners) |
| 4 | [04_DeeperForensics_2001.03024.pdf](../papers/INDEX.md) | 12.71 MB | https://arxiv.org/pdf/2001.03024.pdf | Downloaded; key specs extracted from abstract/search & DFDC/FakeAVCeleb tables |
| 5 | [05_ForgeryNet_2103.05630.pdf](../papers/INDEX.md) | 32.06 MB | https://arxiv.org/pdf/2103.05630.pdf | Downloaded; key specs cross-verified via README, IDForge Table 1, CodaLab search |
| 6 | [06_FakeAVCeleb_NeurIPS2021.pdf](../papers/INDEX.md) | 1.02 MB | https://datasets-benchmarks-proceedings.neurips.cc/paper_files/paper/2021/file/d9d4f495e875a2e075a1a4a6e1b9770f-Paper-round2.pdf | Deeply read (pp. 3–8 rendered: Table 1, Table 2, pipeline, §4 results) |
| 7 | [07_DeepSpeak_2408.05366.pdf](../papers/INDEX.md) | 31.03 MB | https://arxiv.org/pdf/2408.05366.pdf | Deeply read (pp. 2–7 rendered: updated **DeepSpeak v2**, Table 1–3!) |
| 8 | [08_IDForge_2401.11764.pdf](../papers/INDEX.md) | 1.06 MB | https://arxiv.org/pdf/2401.11764.pdf | Deeply read (pp. 3–8 rendered: Table 1–4, R-MFDN architecture) |
| 9 | [09_CelebDFPP_2507.18015.pdf](../papers/INDEX.md) | 2.50 MB | https://arxiv.org/pdf/2507.18015.pdf | Deeply read (pp. 2–7: 22 methods, 24 detectors, Table I, V, VII) |
| 10 | [10_DeepfakeBench_NeurIPS2023.pdf](../papers/INDEX.md) | 44.91 MB | https://papers.nips.cc/paper_files/paper/2023/file/0e735e4b4f07de483cbe250130992726-Paper-Datasets_and_Benchmarks.pdf | Downloaded; key specs verified via pp. 2–9 & official repo |
| 11 | [11_OpenForensics_2107.14480.pdf](../papers/INDEX.md) | 14.70 MB | https://arxiv.org/pdf/2107.14480.pdf | Downloaded; key stats cross-verified via Celeb-DF++ Table I & arXiv |
| 12 | [13_KoDF_2103.10094.pdf](../papers/INDEX.md) | 0.73 MB | https://arxiv.org/pdf/2103.10094.pdf | Downloaded; exact counts verified via FakeAVCeleb Table 1 & Celeb-DF++ Table I |
| 13 | [14_WildDeepfake_2101.01456.pdf](../papers/INDEX.md) | 7.44 MB | https://arxiv.org/pdf/2101.01456.pdf | Downloaded; exact counts verified via IDForge Table 1 & arXiv |
| 14 | [15_DFGC2021_2106.01217.pdf](../papers/INDEX.md) | 1.22 MB | https://arxiv.org/pdf/2106.01217.pdf | Downloaded; tracks, metrics & winners verified via arXiv/IJCB search |
| 15 | [16_WaveFake_2111.02813.pdf](../papers/INDEX.md) | 5.70 MB | https://arxiv.org/pdf/2111.02813.pdf | Downloaded; architectures, languages & EER protocol verified |
| 16 | [17_FFIW10K_2103.16076.pdf](../papers/INDEX.md) | 9.28 MB | https://arxiv.org/pdf/2103.16076.pdf | Downloaded; multi-face counts & MIL protocol verified |

---

## (a) Master Catalog of Datasets

### A1. Video Datasets (All 17 in `repo/README.md` + Key Conference Additions)

| Dataset | Year / Venue | Real Videos | Fake Videos | Modalities | Forgery / Synthesis Types | Quality / Perturbations | Consent / Access & License | Repo / Download URL Status (2026-12-28) |
| ------- | ------------ | ----------- | ----------- | ---------- | ------------------------- | ----------------------- | -------------------------- | ---------------------------------------- |
| **UADFV** | 2018 / ICASSPW'19 | 49 | 49 | Video | Face-swap (FakeApp, Nicolas Cage) | Low quality, early blending artifacts | Research / YouTube (No consent) | Paper: `arxiv.org/abs/1811.00661` |
| **EBV** | 2018 / WIFS'18 | — | 49 | Video | Face-swap (focus: eye blinking) | Low-res web clips | Research | `cs.albany.edu/~lsw/downloads.html` → **HTTP 404** (legacy dead link) |
| **Deepfake-TIMIT** | 2018 / arXiv | 320 | 640 | Video (real audio only) | GAN-based face-swap (faceswap-GAN, 32 subjects) | LQ (64×64) & HQ (128×128) | VidTIMIT academic license | `conradsanderson.id.au/vidtimit/` → **HTTP 200** |
| **DFFD** *(also Image)* | 2019 / CVPR'20 | 1,000 | 3,000 | Video + Image | 4 types: ID swap, expression swap, attribute edit (FaceApp, StarGAN), full synthesis (PGGAN, StyleGAN) | Mixed (CelebA/FFHQ/FF++) | Academic request form | `cvlab.cse.msu.edu/dffd-dataset.html` → **Timeout (000)** |
| **DeepfakeDetection (DFD)** | 2019 / Google | 363 | 3,068 | Video (28 actors) | Publicly available face-swap methods | Clean + compressed (hosted inside FF++ tree) | Consented actors; FF++ request | `ai.googleblog.com/...` → **HTTP 200** (redirects to `research.google/blog/...`) |
| **FaceForensics++ (FF++)** | 2019 / ICCV'19 | 1,000 | 4,000 (orig) / 5,000 (+DFD/FaceShifter) | Video | Deepfakes (DF), Face2Face (F2F), FaceSwap (FS), NeuralTextures (NT) (+ FaceShifter in v1.1) | **RAW (c0)**, **HQ (H.264 CRF 23)**, **LQ (H.264 CRF 40)** | YouTube (No consent); signed academic form | `github.com/ondyari/FaceForensics` → **HTTP 200** |
| **Celeb-DF (v1)** | 2019 / CVPR'20 | 408 | 795 | Video | Improved face-swap (256×256, color transfer, Kalman smoothing) | YouTube MPEG4 | No consent; academic request | Part of `celeb-deepfakeforensics` → **HTTP 200** |
| **Celeb-DF (v2)** | 2019 / CVPR'20 | 590 | 5,639 | Video (~2M frames, ~13s avg, 30 fps) | Improved face-swap across 59 celebrities (88.1% Caucasian) | High visual quality, reduced blending/color artifacts | No consent; signed academic form | `github.com/yuezunli/celeb-deepfakeforensics` → **HTTP 200** |
| **DFDC** | 2019–20 / Meta | 23,564 *(19,154 train)* | 104,500 *(100,000 train)* | Video + Audio *(~1/3 audio swapped/fake, unlabeled separately)* | 8 methods: 2× DF-AE, MM/NN, NTH, FSGAN, StyleGAN, refinement, audio-swap | 19 distractors (blur, brightness, noise, FPS, H.264, crop, scale) | **960/3,426 consented paid actors**; Kaggle license | `kaggle.com/c/deepfake-detection-challenge/data` → **HTTP 200** |
| **FFIW-10K** | 2021 / CVPR'21 *(README lists 2019)* | 10,000 | 10,000 | Video (**multi-face**, avg ~3 faces/frame) | FaceSwap, DeepFaceLab, FSGAN (partial face swaps) | In-the-wild resolutions; weak video-level labels | YouTube; academic use | `github.com/tfzhou/FFIW` → **HTTP 200** |
| **WLDR** | 2019 / CVPRW'19 | — | — | Video (person-of-interest) | World-leader impersonation clips from YouTube (behavioral/biometric) | Real-world YouTube quality | Research / public speeches | CVPRW paper (no public download URL in README) |
| **DeeperForensics-1.0** | 2020 / CVPR'20 | 50,000 | 10,000 | Video (17.6M frames, 100 paid actors) | **DF-VAE** end-to-end face-swap | **7 real-world perturbations × 5 severities** (color sat/contrast, block distortion, Gaussian noise/blur, JPEG, video compression) | **Consented (100 actors, 26 countries)**; request form | `github.com/EndlessSora/DeeperForensics-1.0` → **HTTP 200** |
| **WildDeepfake** | 2021 / ACM MM'20 | 3,805 seq | 3,509 seq *(from 707 internet videos)* | Video face sequences | Unknown real-world internet generators | Diverse real compression, lighting, poses | Scraped internet; academic | `github.com/deepfakeinthewild/deepfake-in-the-wild` → **HTTP 200** *(redirects to `github.com/xingjunm/wild-deepfake`)* |
| **ForgeryNet** | 2021 / CVPR'21 | 99,630 | 121,617 | Video + Image (221,247 total videos) | **8 video-level + 7 image-level = 15 manipulation methods** (swap, reenactment, attribute, editing) | **36 perturbations** (random/mixed); temporal forgery segments labeled | Academic license via GitHub | `github.com/yinanhe/forgerynet` → **HTTP 200** |
| **FakeAVCeleb** | 2021 / NeurIPS'21 D&B | 500 *(VoxCeleb2)* | 19,500 *(500 AFVR, 9,000 ARVF, 10,000 AFVF)* | **Audio-Video** (fine-grained A/V labels) | Visual: FaceSwap, FSGAN, Wav2Lip; Audio: **SV2TTS** voice cloning (5 ethnic groups × 100 IDs, 50/50 M/F) | Raw + H.264 compressed (15 levels tested) | No consent (VoxCeleb2); academic form | `github.com/DASH-Lab/FakeAVCeleb` → **HTTP 200** |
| **DeepSpeak (v1.0 → v2)** | 2024–25 / arXiv | **v1:** 6,226 *(v2 PDF: 16,043)* | **v1:** 6,799 *(v2 PDF: 14,005)* | **Audio-Video** (webcam, scripted + conversational) | **v2:** **14 video engines** (FaceFusion×4, FaceFusion+GAN, FaceFusion Live, Wav2Lip, VideoRetalking, Diff2Lip, LatentSync, LivePortrait, HelloMeme, Memo) + **3 voice cloners** (ElevenLabs, PlayAI, Speechify) + CLIP identity matching | Real webcam conditions (500 US English speakers, ages 18–75) | **Consented (500 paid Prolific participants, UC Berkeley IRB exempt)**; HuggingFace + GitHub | `huggingface.co/datasets/faridlab/deepspeak_v1` → **HTTP 200**; `github.com/hfaridlab/deepspeak` → **HTTP 200** |
| **IDForge** | 2024 / arXiv | 79,827 + **214,438 Ref** | 169,311 | **Audio + Video + Text** (transcript) + **Identity Reference Set** | **9 manipulations (11 combos):** Visual (InSightFace, SimSwap, InfoSwap, Wav2Lip), Audio (TorToiSe, RVC, audio shuffle), Text (GPT-3.5 paraphrasing, text shuffle) | **1280×720 HD** (54 English-speaking celebrities, 847.8 h ref videos) | IRB-approved academic request (YouTube fair use) | `github.com/xyyandxyy/IDForge` → **HTTP 200** |
| **Celeb-DF++** | 2025 / arXiv | 590 | **53,196** *(>15M frames)* | Video (~10s avg) | **22 methods:** 8 Face-Swap (Celeb-DF, SimSwap, InSwapper, HifiFace, GHOST, UniFace, MobileFaceSwap, BlendFace) + 7 Reenactment (DaGAN, TPSMM, MCNET, HyperReenact, LIA, FSRT, LivePortrait) + 7 Talking-Face (SadTalker, IP-LAP, AniTalker, EDTalk, Real3D-Portrait, EchoMimic, FLOAT) | Multi-quality / H.264 generalization benchmarks | Built on Celeb-DF v2; academic request | `github.com/OUC-VAS/Celeb-DF-PP` → **HTTP 200** |

#### Additional High-Value Conference Datasets (from `repo/README.md` §§Recent Conferences + PDF Comparative Tables)

| Dataset | Year / Venue | Real | Fake | Modality / Task | Key Differentiator | Local PDF / Reference |
| ------- | ------------ | ---- | ---- | --------------- | ------------------ | --------------------- |
| **KoDF** | 2021 / ICCV'21 | 62,166 | 175,776 | Video (Korean, **403 consented subjects**) | 6 methods: FaceSwap, DeepFaceLab, FSGAN, FOMM, ATFHP, Wav2Lip; fixes Western bias | [13_KoDF_2103.10094.pdf](../papers/INDEX.md) |
| **DF-Platter** | 2023 / CVPR'23 | 764 | 132,496 | **Multi-face** video (Indian ethnicity, 454 IDs) | FaceSwap, FaceShifter, FSGAN; multi-subject "intra-deepfakes", c23/c40, ~400+ GB; license form at `iab-rubric.org/df-platter-database` (**HTTP 200**) | No arXiv PDF; CVF 403 |
| **DeepFake MNIST+** | 2021 / ICCVW'21 | — | 10,000 | Video (facial animation) | 10 distinct facial actions (blink, nod, yaw, smile, mouth open) testing liveness/KYC | README ICCVW'21 link |
| **WaveFake** | 2021 / NeurIPS'21 | LJSpeech + JSUT | 117,985+ clips *(~196 h total)* | **Audio-only** (EN + JP) | 6 neural vocoders: MelGAN, MelGAN-Large, FB-MelGAN, MB-MelGAN, Parallel WaveGAN, WaveGlow, HiFi-GAN; EER metric | [16_WaveFake_2111.02813.pdf](../papers/INDEX.md) |
| **LAV-DF** | 2022 / arXiv | 36,431 | 99,873 *(136,304 total)* | **Audio-Video** temporal localization | Content-driven word-level audio+visual edits (per IDForge Table 1 & DeepSpeak Table 1) | Cited in IDForge & DeepSpeak |
| **AV-Deepfake1M** | 2024 / ACM MM'24 | 286,721 | 860,039 *(1,146,760 total)* | **Audio-Video** temporal localization | Largest multimodal A/V deepfake dataset (2,068 IDs, TTS + lip-sync; per DeepSpeak Table 1 & Celeb-DF++ Table I) | Cited in Celeb-DF++ & DeepSpeak |
| **DF40** | 2024–25 / NeurIPS | — | 100,000+ | Video/Image (40 generators) | Covers 40 modern FS/FR/EFS/editing methods including diffusion (per DeepSpeak Table 1) | Cited in DeepSpeak Table 1 |
| **NVFAIR / Illusion** | 2025 | 139,740 *(Illusion)* | 650,000 *(NVFAIR)* / 1.23M *(Illusion)* | Video (avatar/lip-sync/swap) | Listed in DeepSpeak v2 Table 1 (161 consented IDs in NVFAIR) | Cited in DeepSpeak v2 Table 1 |

### A2. Image Datasets (All 5 in `repo/README.md` + `OpenForensics`)

| Dataset | Year / Venue | Real Images | Fake Images | Generator / Forgery Types | Annotations / Notes | Access / URL Status (2026-12-28) |
| ------- | ------------ | ----------- | ----------- | ------------------------- | ------------------- | --------------------------------- |
| **DFFD** | 2019 / CVPR'20 | 58,703 | 240,336 | ID swap, expression swap, StarGAN, FaceApp, PGGAN, StyleGAN | Manipulation attention masks; balanced gender (47.7% M / 52.3% F) | `cvlab.cse.msu.edu/project-ffd.html` → **Timeout (000)** |
| **iFakeFaceDB** | 2020 / arXiv | — | 87,000 | StyleGAN + **GANprintR** autoencoder fingerprint removal | 224×224 aligned; breaks GAN-fingerprint detectors | `github.com/socialabubi/iFakeFaceDB` → **HTTP 200** |
| **100k Faces** | 2021 *(site ~2019)* | — | 100,000 | StyleGAN / PGGAN (in-house studio model releases) | Royalty-free, legally cleared synthetic portraits | `generated.photos/datasets` → **HTTP 200** |
| **DFGC (2021)** | 2021 / IJCB'21 | 1,000 | N × 1,000 | User-submitted adversarial face-swaps (DeepFaceLab, SimSwap, blending) | Competitive creation-vs-detection benchmark | `github.com/bomb2peng/DFGC_starterkit` → **HTTP 200** |
| **ForgeryNet** | 2021 / CVPR'21 | 1,438,201 | 1,457,861 *(2.9M total)* | 7 image-level generation methods + 36 perturbations | Classification, spatial localization, temporal localization | `github.com/yinanhe/forgerynet` → **HTTP 200** |
| **OpenForensics** | 2021 / ICCV'21 | 45,473 | 70,325 *(115,798 images, ~334K faces)* | Multi-face forgery in-the-wild | Face-wise **bboxes, segmentation masks, forgery boundaries, 68 landmarks**; perturbation suite | [11_OpenForensics_2107.14480.pdf](../papers/INDEX.md) |

---

## (b) All 4 Competitions (`repo/README.md` lines 97–104)

| Competition | Year / Platform | URL Status (2026-12-28) | Dataset & Scale | Tracks & Tasks | Primary Metric | Top Winning Scores & Approaches |
| ----------- | --------------- | ----------------------- | --------------- | -------------- | -------------- | ------------------------------- |
| **Deepfake Detection Challenge (DFDC)** | 2019–20 / Kaggle | `kaggle.com/c/deepfake-detection-challenge` → **HTTP 200** | DFDC (128K total; 10,000 private test: 4,000 DFDC + 4,000 real web + 2,000 non-DFDC fakes); **2,114 teams** | Video-level binary detection (black-box, 1× V100, ≤90h runtime) | **Binary Log Loss** *(lower is better)* | **#1 Selim Seferbekov (0.4279)** — MTCNN + **EfficientNet-B7** ensemble + structured face-part dropout + separate real/fake batch loss; **#2 WM (0.4284)** — Xception + WS-DAN; **#3 NTechLab (0.4345)** — EfficientNet + mixup; **#4 Eighteen Years Old (0.4347)** — frame+video (EfficientNet, Xception, ResNet, SlowFast); **#5 The Medics (0.4371)** — 7-model incl. 3× 3D-CNNs (I3D). *(Per DFDC PDF Table 2!)* |
| **DeepForensics Challenge** | 2020 / CodaLab (`25228`) | `competitions.codalab.org/competitions/25228` → **HTTP 200** *(SPA shell, 44.8 KB)* | DeeperForensics-1.0 (60K videos, 7 perturbations × 5 levels; hidden multi-source test) | Video-level binary detection under real-world perturbations | **BCELoss (Log Loss)** ↓ | **#1 Forensics / BokingChen (0.2674)**; **#2 RealFace / Iverson (0.3699)**; **#3 VISG / zz110 (0.4060)**; #4 jiashangplus (0.4064); #5 Miao (0.4132). (115 registered, 25 valid final submissions; report: arXiv:2102.09471). |
| **Deepfake Game Competition (DFGC)** | 2021 / CodaLab (`29583`) | `competitions.codalab.org/competitions/29583` → **HTTP 200** *(SPA shell, 74.2 KB)* | Built on Celeb-DF (v2) (1,000 real + user-generated fakes) | **2 adversarial tracks:** (1) Image-level **Creation** (fool detectors while preserving ID/quality); (2) **Detection** (train only on Celeb-DF) | Creation: **ID similarity + SSIM + detector evasion**; Detection: **ROC-AUC** ↑ | Creation winners (*JoyFang*, *chinatelecom_cv*): tuned **DeepFaceLab** + **SimSwap** with local eye/mouth discriminators + VGGFace loss. Detection winners (*Forensics_SZU*): aggressive on-the-fly face-swap & adversarial data augmentation. |
| **Face Forgery Analysis Challenge** | 2021 / CodaLab (`33386`) | `competitions.codalab.org/competitions/33386` → **HTTP 200** *(SPA shell, 50.9 KB)* | ForgeryNet (2.9M images, 221K videos, 15 methods, 36 perturbations) | **3 tracks:** (1) Image-level classification; (2) Video-level classification; (3) **Temporal forgery localization** | **ROC-AUC** (Tracks 1–2) & temporal localization AP/IoU (Track 3) | Heavy multi-backbone ensembles, perturbation-aware augmentation, and sliding-window temporal segmentation heads trained directly on ForgeryNet's 36-perturbation suite. |

**Cross-Competition Engineering Lessons:**
1. **Log loss punishes overconfidence on out-of-distribution (OOD) videos:** In DFDC Table 2, the #1–#5 teams scored **0.17–0.21** on in-distribution DFDC videos but **0.66–0.70** on real-world unseen videos — barely better than coin flip (`0.693`)! Always calibrate logits (temperature scaling) before deployment.
2. **Face-detector failures distort training & eval:** Winning DFDC teams explicitly handled missing/occluded face detections and separated real vs fake batch losses so class imbalance + missed crops didn't destabilize gradients.
3. **Adversarial & augmentation-heavy training dominates CNN depth:** All 4 challenges favored strong **domain randomization** (compression, blur, color, occlusion, synthetic blends, face-part cutout/dropout) and **diverse model ensembles** (2D CNN + attention + 3D CNN) over any single architecture.
4. **Throughput matters:** DFDC's hidden black-box limit enforced **≤3.6 s/video on 1× V100**, pushing winners toward efficient frame sampling + fast face tracking instead of processing all 300+ frames.

---

## (c) All 4 Commercial / Security Tools & Websites (`repo/README.md` lines 108–114)

| Tool / Vendor | Listed URL | Live Status (2026-12-28) | Product Capabilities & Modalities | API / Workflow / Pricing | Caveats & Assessment |
| ------------- | ---------- | ------------------------ | --------------------------------- | ------------------------ | -------------------- |
| **Sensity AI** | `https://sensity.ai/` | **HTTP 200** *(live, nginx, title: "Sensity AI: Best Deepfake Detection Software in 2026")* | Forensic-grade **multimodal** detection: Images, Video, Audio. 4 services: (1) Face Manipulation, (2) **AIGC detection** + generator attribution (Midjourney, SD, Sora, Flux, DALL-E), (3) Voice Analysis, (4) File/Metadata Structural Analysis. Exports court-ready reports + manipulation heatmaps. | Unified REST API (`api.v2.sensity.ai`), signed upload URLs or public URL input, workspace-scoped API keys, aggregated verdict + confidence. Cloud or **on-premises**. **Custom enterprise quotes** (manual corporate-email vetting; no open self-serve rate card). | Strongest active enterprise reference among the 4 README tools. |
| **Deepware** | `https://deepware.ai/` | **HTTP 200** *(Cloudflare, redirects to `/us/index.html` — static marketing page, **Last-Modified: Apr 2022**)*; `scanner.deepware.ai` → **Timeout (000)** | Video face-manipulation scanner (up to ~10 min videos, requires visible face reference); outputs risk scores across visual/face-swap detectors. Focuses on **visual video only** (no native audio). | Previously offered free web scanner (`scanner.deepware.ai`) + enterprise API/SDK & offline options. **Public scanner subdomain currently unreachable/timed out.** | Appears **maintenance-stalled** since 2022; keep only as historical reference, not as an active API dependency. |
| **Baidu Security** | `http://weishi.baidu.com/product/deepfake` | **Timeout (000)** *(connection timed out after 15s)* | Historically linked to Baidu's security portal. Note: `weishi.baidu.com` was Baidu Guardian (百度卫士), a legacy PC antivirus/utility site; Baidu's current AI safety work sits under Baidu Cloud / Qianfan & content moderation suites, not this URL. | No active deepfake API/docs reachable at listed URL. | **Dead / legacy link** in README. Replace with Baidu Cloud Content Moderation if surveying Chinese cloud vendors. |
| **DeepReal (RealAI / 瑞莱智慧)** | `https://deepfakes.real-ai.cn/` | **DNS fail (curl exit 6)**; corporate root `https://www.real-ai.cn/` → **HTTP 200** *(redirects to `http://www.realai.ai/`)* | RealAI (Tsinghua Univ. spin-off) flagship enterprise platform for **image, video (MP4/AVI/MKV/FLV/MOV/WebM), and audio** deepfake detection; cites <50 ms/image latency, biological/spatial/temporal inconsistency mining, and browser/call firewall (*RealBelieve*). | Enterprise onboarding via sales (`business@realai.ai`); API/SDK & forensic console for finance, platforms, and law enforcement. No public self-serve pricing. | **Product alive under `realai.ai`**, but the specific `deepfakes.real-ai.cn` subdomain in README is defunct. |

> **Summary of Tool Ecosystem:** Only **1 of 4 exact README URLs** (`sensity.ai`) resolves cleanly to a modern active product page; **1 (`realai.ai`)** moved domains; **1 (`deepware.ai`)** serves a 2022 landing page with an unreachable scanner subdomain; **1 (`weishi.baidu.com/product/deepfake`)** times out.

---

## (d) Paper-Grounded Findings from Downloaded PDFs

### 1. FaceForensics++ (`arXiv:1901.08971`) — [PDF](../papers/INDEX.md)
- **Dataset & Protocol:** 1,000 real YouTube videos → 4,000 manipulated (DF, F2F, FS, NT; later +FaceShifter/DFD). Official split: **720 train / 140 val / 140 test** videos. Face crop enlarged by **1.3×** around tracked face. Three H.264 compression levels: **Raw (c0), HQ (CRF 23), LQ (CRF 40)**.
- **Exact Binary Detection Accuracies (Table 1, p. 7):**
  | Detector | Raw (c0) | HQ (c23) | LQ (c40) |
  | -------- | -------- | -------- | -------- |
  | XceptionNet (Full Image, no crop) | 82.01% | 74.78% | 70.52% |
  | Steg. Features + SVM | 97.63% | 70.97% | 55.98% |
  | Cozzolino et al. (2017) | 98.57% | 78.45% | 58.69% |
  | Bayar & Stamm (2016) | 98.74% | 82.97% | 66.84% |
  | Rahmouni et al. (2017) | 97.03% | 79.08% | 61.18% |
  | MesoNet (MesoInception-4) | 95.23% | 83.10% | 70.47% |
  | **XceptionNet (1.3× Face Crop)** | **99.26%** | **95.73%** | **81.00%** |
- **Hidden Benchmark (Table 2, p. 8, LQ, 1,000 images):** `XceptionNet` **70.10%** total (DF 96.36%, F2F 86.86%, FS 90.29%, NT 80.67%, **Real 52.40%**) vs `MesoNet` **66.00%**, `Bayar & Stamm` **61.60%**, `Xception Full Image` **62.40%**.
- **Key Takeaways:** Hand-crafted steganalysis collapses on LQ (-41.65 pts vs Raw). Domain-specific face cropping boosts XceptionNet by **+20.95 pts** on HQ (74.78% → 95.73%). NeuralTextures (GAN-based) produces the hardest artifacts to detect due to unique per-video models. **Human study** lags heavily on compressed clips (only ~59% on LQ).

### 2. Celeb-DF (v2) (`arXiv:1909.12962`) — [PDF](../papers/INDEX.md)
- **Design Improvements over early datasets:** 590 real YouTube videos (59 celebrities: 56.8% M / 43.2% F; 88.1% Caucasian, 6.8% African American, 5.1% Asian) + **5,639 fake videos** (~2M frames, ~13s avg, 30 fps). Synthesized at **256×256** (double earlier 64–128 px), **color transfer**, **Kalman-smoothed** facial landmarks, and **interpolated facial masks** eliminating flickers and blending seams.
- **Limitation:** Single generation pipeline (improved DeepFake AE only), no audio fakes, no real-world heavy distortions, Caucasian-skewed.
- **Historical impact:** Detectors scoring >95–99% on FF++ dropped sharply to ~50–65% AUC when first evaluated on Celeb-DF v2, cementing FF++ → Celeb-DF v2 as the canonical cross-dataset test (until Celeb-DF++ exposed saturation in 2025).

### 3. DFDC (`arXiv:2006.07397`) — [PDF](../papers/INDEX.md)
- **Scale & Consent:** First large-scale **ethically consented** dataset: **128,154 videos** (23,654 real, 104,500 fake across 3,426/960 paid actors; 119,154 train / 4,000 val / 5,000 test in public + 10,000 hidden Kaggle test).
- **8 Synthesis Methods:** DF-AE (2 variants), MM/NN face swap, Neural Talking Heads (NTH), FSGAN, StyleGAN, sharpening refinement, and **audio swapping** (TTS/voice conversion not separated in labels!).
- **19 Augmentation/Distractor Operations:** blur, brightness, contrast, noise, FPS reduction, H.264 encoding, downscaling, cropping, overlays (simulating social uploads).
- **Kaggle Competition Table 2 (p. 11) — Exact Top-5 Private Test Results:**
  | Rank | Team | Overall Log Loss ↓ | DFDC Log Loss ↓ | Real-World Log Loss ↓ | Real P@0.1 | Real P@0.3 | Real P@0.9 |
  | ---- | ---- | ------------------ | --------------- | --------------------- | ---------- | ---------- | ---------- |
  | 1 | Selim Seferbekov | **0.4279** | 0.1983 | **0.6605** | 0.9803 | 0.7610 | 0.5389 |
  | 2 | WM | 0.4284 | 0.1787 | 0.6805 | 0.9294 | 0.6717 | 0.5775 |
  | 3 | NTechLab | 0.4345 | **0.1703** | 0.7039 | 0.9804 | **0.8244** | 0.5541 |
  | 4 | Eighteen Years Old | 0.4347 | 0.1882 | 0.6831 | **0.9843** | 0.6329 | 0.5625 |
  | 5 | The Medics | 0.4371 | 0.2157 | 0.6621 | 0.9653 | 0.7354 | 0.5516 |
- **Limitation:** Unlabeled audio fakes mixed with visual fakes; severe domain gap between DFDC log loss (~0.19) and real-world unseen videos (~0.66–0.70).

### 4. DeeperForensics-1.0 (`arXiv:2001.03024`) — [PDF](../papers/INDEX.md)
- **Scale & Quality:** 60,000 videos (**17.6M frames**: 50,000 real, 10,000 fake) built from **100 consented paid actors across 26 countries** (4 skin tones: white, black, yellow, brown) replacing FF++ targets.
- **Generation:** Introduces **DF-VAE** (end-to-end learning-based face-swapping framework scaling cleanly without per-pair retraining).
- **Perturbation Benchmark:** **7 real-world distortions × 5 severity levels** (color saturation, color contrast, block-wise distortion, Gaussian white noise, Gaussian blur, JPEG compression, video compression).
- **Limitation:** Single forgery method (DF-VAE), no audio fakes.

### 5. ForgeryNet (`arXiv:2103.05630`) — [PDF](../papers/INDEX.md)
- **Unmatched Dual-Modality Scale:** **2.9M images** (1,438,201 real / 1,457,861 fake) + **221,247 videos** (99,630 real / 121,617 fake).
- **Diversity:** **15 manipulation approaches** (7 image-level + 8 video-level spanning swap, reenactment, editing, attributes) + **36 real-world perturbations** (single, random, mixed).
- **4 Benchmark Tasks:** (1) Image classification, (2) Spatial forgery localization, (3) Video classification, (4) **Temporal forgery localization** (segment-level start/end timestamps!).
- **Limitation:** Visual-only (no fake audio or transcripts); massive storage footprint.

### 6. FakeAVCeleb (`NeurIPS 2021 D&B`) — [PDF](../papers/INDEX.md)
- **Dataset Matrix (Table 2, p. 6):** **500 real VoxCeleb2 IDs** (5 ethnic groups: Caucasian-American, Caucasian-European, Black, South Asian, East Asian; 100 each, 50 M / 50 F, avg 7.8s) paired into **4 fine-grained A/V classes (20,000 total):**
  - $\mathcal{A_R V_R}$ (Real Audio / Real Video): **500**
  - $\mathcal{A_F V_R}$ (Fake Audio via **SV2TTS**, Real Video — *not* lip-synced): **500**
  - $\mathcal{A_R V_F}$ (Real Audio, Fake Video via **FaceSwap, FSGAN, Wav2Lip**): **9,000**
  - $\mathcal{A_F V_F}$ (Fake Audio SV2TTS + Fake Video FaceSwap/FSGAN + **Wav2Lip lip-sync**): **10,000**
- **Cross-Race/Gender Matching:** Uses Face++ similarity scores to pick top-5 lookalike targets *within the same ethnicity and gender* to prevent obvious mismatches.
- **Benchmark Results (§4, p. 8):** Pretrained SOTA visual detectors struggle out-of-the-box: **Face X-Ray 53.5%**, **F3Net 59.8%**, **LipForensics 50.4%** (avg frame-level AUC ~**65%** across 8 baselines — comparable to Celeb-DF!). MFCC audio + RGB visual bimodal ensembles substantially improve detection of $\mathcal{A_F V_R}$ and $\mathcal{A_F V_F}$.
- **Limitation:** Only 500 unique real videos (imbalanced real:fake = 1:39 unless expanded from VoxCeleb2), SV2TTS voice cloning lacks modern emotional fidelity (noted in IDForge §3.3).

### 7. DeepSpeak (`arXiv:2408.05366` — Updated **v2** PDF!) — [PDF](../papers/INDEX.md)
- **Version Note:** `repo/README.md` cites **v1.0** (6,226 real / 6,799 fake, 2024). The live arXiv PDF downloaded here is **DeepSpeak v2** (**500 consented paid US English Prolific participants**, ages 18–75, mean 38, **16,043 real / 14,005 fake**, >100 h total!).
- **Demographics (p. 3):** 256 M, 235 F, 7 non-binary, 2 undisclosed; 362 White, 87 Black, 31 Asian, 18 Hispanic/Latino, 2 Native Hawaiian/PI, 15 other.
- **Identity Matching (pp. 3–4):** **CLIP embeddings** + agglomerative clustering (beats ArcFace: **FID 238**, 36% better than DF40 [325], 33% better than FF++ [317], 71% better than DFDC [408]; **LPIPS 0.46**).
- **Modern Synthesis Engines (Figure 1, p. 2):**
  - *Face-Swap (4,181 videos):* FaceFusion (×4), FaceFusion+GAN, FaceFusion Live
  - *Lip-Sync (6,108 videos):* Wav2Lip, VideoRetalking, Diff2Lip, LatentSync
  - *Avatar (3,716 videos):* LivePortrait, HelloMeme, Memo
  - *Voice Cloning (4,098 videos):* **ElevenLabs, PlayAI, Speechify** (using Whisper transcripts)
- **Exact Generalization Collapse — Video Detectors (Table 2, p. 7, Real% / Fake% / F1):**
  | Detector | Orig→Orig F1 | Orig→**DeepSpeak** (Real / Fake / **F1**) | DS→DS F1 | Orig+DS→DS F1 |
  | -------- | ------------ | ----------------------------------------- | -------- | ------------- |
  | FreqNet (FN) | 0.9 | 65.3 / 15.4 / **0.2** | 0.6 | 74.2 / 66.1 / 0.7 |
  | GenConViT-ED (GC-ED) | 0.7 | 88.5 / 39.1 / **0.7** | 0.9 | 91.7 / 78.2 / 0.9 |
  | GenConViT-VAE (GC-VAE) | 0.7 | 88.5 / 39.2 / **0.7** | 0.9 | 93.0 / 89.6 / 0.9 |
  | LipFD (LFD) | 0.8 | 98.8 / 3.5 / **0.1** | 0.8 | 28.2 / 96.6 / 0.7 |
- **Exact Generalization Collapse — Audio Detectors (Table 3, p. 7, Real% / Fake% / F1):**
  | Detector | Orig→Orig F1 | Orig→**DeepSpeak** (Real / Fake / **F1**) | DS→DS (Real / Fake / **F1**) |
  | -------- | ------------ | ----------------------------------------- | ---------------------------- |
  | TitaNet (LR / RF) | 1.00 / 1.00 | 10.0 / 97.4 / **0.18** · 54.2 / 64.3 / 0.68 | 91.3 / 89.1 / 0.95 · 96.3 / 79.3 / 0.97 |
  | Wav2Vec2-XLSR (LR / RF) | 0.48 / 0.66 | 1.3 / 97.0 / **0.03** · 19.3 / 95.4 / 0.32 | 76.8 / 65.6 / 0.84 · 97.4 / 78.0 / 0.97 |
  | LAION-CLAP (LR / RF) | 0.71 / 0.67 | 33.8 / 76.6 / **0.49** · 65.3 / 68.3 / 0.77 | 93.7 / 91.9 / 0.96 · 95.8 / 89.6 / 0.97 |
  | AASIST (raw waveform) | 0.98 | 60.1 / 60.2 / **0.72** | 98.8 / 98.8 / **0.99** |
  | RawNet2 (raw waveform) | 0.95 | 54.4 / 54.4 / **0.67** | 94.1 / 94.3 / 0.96 |
  | RawGAT-ST (raw waveform) | 0.96 | 57.7 / 57.7 / **0.70** | 96.8 / 96.8 / 0.98 |
- **Key Takeaway:** Modern 2024–2025 **commercial voice cloners + diffusion lip-sync + avatar generators shatter legacy SOTA detectors** (zero-shot F1 = **0.03–0.77**), yet fine-tuning/training on DeepSpeak restores **0.95–0.99 F1**.

### 8. IDForge (`arXiv:2401.11764`) — [PDF](../papers/INDEX.md)
- **Scale & Reference Set (Table 1 & §3.3):** **54 English-speaking celebrities**, **1280×720 HD**, **79,827 real + 169,311 fake = 249,138 video shots** (split 61.83% / 6.95% / 31.22%) **+ 214,438 pristine reference shots** (847.8 h from 926 extra YouTube videos).
- **3-Modality Manipulations (9 techniques, 11 combos):**
  - *Transcript/Text:* Whisper ASR → **GPT-3.5 paraphrasing** (stylistic match, semantic flip) + text shuffle
  - *Audio:* **TorToiSe TTS**, **RVC** voice conversion, same-gender audio shuffle
  - *Visual:* **InSightFace**, **SimSwap**, **InfoSwap** (using lookalike targets) + HD-finetuned **Wav2Lip**
- **R-MFDN Architecture & Exact Results (Table 2–4, pp. 7–8):** VideoMAE/Xception + AST spectrogram + BERT text encoders → cross-modal & identity-aware InfoNCE contrastive losses + reference fusion.
  - **IDForge Binary + Multi-label (Table 3):** `Meso4` 67.57% ACC / 74.72% AUC; `UCF` 75.02% / 84.49%; `CADDM` 76.75% / 80.35%; `RawNet2` 79.21% / 84.60%; `VFD` 86.21% / 90.70%; `RealForensics` 89.18% / 93.21%; **`R-MFDN (Ours)` 92.90% ACC / 98.40% AUC / 93.38 mAP / 84.78 CF1 / 84.64 OF1**! *(Unimodal ablations: Textual 67.94% ACC, Visual 75.48%, Audio 81.31%; omitting identity ref drops ACC -4.56% / mAP -8.15%!)*
  - **FakeAVCeleb (Table 4):** **`R-MFDN` 90.6% ACC / 96.2% AUC** (beats `RealForensics` 82.3%/92.2%, `VFD` 81.5%/86.1%, `POI-Forensics` 86.6% AUC).

### 9. Celeb-DF++ (`arXiv:2507.18015`) — [PDF](../papers/INDEX.md)
- **Scale & 22 Methods:** Keeps Celeb-DF v2's **590 real videos** and adds **53,196 fake videos (>15M frames, ~10s avg)** across **3 scenarios**:
  - **8 Face-Swap (FS):** Celeb-DF, SimSwap, InSwapper, HifiFace, GHOST, UniFace, MobileFaceSwap, BlendFace
  - **7 Face-Reenactment (FR):** DaGAN, TPSMM, MCNET, HyperReenact, LIA, FSRT, LivePortrait
  - **7 Talking-Face (TF):** SadTalker, IP-LAP, AniTalker, EDTalk, Real3D-Portrait, EchoMimic, FLOAT
- **24-Detector Benchmark (FF++ HQ → Celeb-DF v1 / v2 / Celeb-DF++, Table V, p. 7 — Video-Level AUC%):**
  - **Average across all 24 detectors:** Frame AUC **76.5 → 74.8 → 69.6 (-5.2 pts vs v2)**; Video AUC **81.6 → 80.9 → 73.8 (-7.1 pts vs v2)**.
  - **Selected key detectors (v1 / v2 / Celeb-DF++ Video AUC):**
    - `MesoNet`: 49.4 / 53.2 / 48.0 · `Xception`: 81.0 / 81.6 / 79.1 · `EfficientNet-B4`: 81.5 / 80.8 / 73.8
    - `F3Net`: 81.1 / 78.9 / 73.8 · `SPSL`: 85.0 / 79.9 / 74.4 · `SRM`: 83.6 / 84.0 / 79.4 · `CLIP`: 89.4 / 88.2 / 79.2
    - `RECCE`: 81.5 / 82.3 / **80.8** · `SBI`: 71.2 / 79.4 / 73.4 · `UCF`: 86.1 / 83.7 / 76.1 · `CFM (TIFS'24)`: 88.9 / 87.5 / 76.5
    - `ProDet (NeurIPS'24)`: 93.7 / 90.0 / 76.5 · **`ForAda (ForensicsAdapter)`**: 96.9 / **95.7** / 75.1 *(**−20.6 pt crash**!)* · **`Effort (ICML'25)`**: 92.7 / 93.8 / **85.1** *(top 2025 score!)*
- **Cross-Method GF-eval (Table VII, train Celeb-DF FS → test 21 other methods):** Avg across 8 top detectors = **72.1%** video AUC. Best **`Effort` 84.4%** overall — yet still crashes to **53.7% on EchoMimic**, **54.6% on AniTalker**, and **67.5% on FLOAT** (modern audio/diffusion talking faces!).
- **Key Takeaway:** Celeb-DF v2 is now **saturated/gamed** by specialized detectors (95.7% `ForAda` crashing to 75.1% on Celeb-DF++). **Celeb-DF++ is the essential 2025+ visual generalization benchmark.**

### 10. Brief Summary of Remaining 7 Downloaded PDFs
- **[10_DeepfakeBench_NeurIPS2023.pdf](../papers/INDEX.md) (44.9 MB):** Unified PyTorch benchmark standardizing **9 datasets** (FF++, Celeb-DF v1/v2, DFD, DFDC, DFDC-P, DeeperForensics, UADFV, FaceShifter) and **15+ detectors** with identical cropping/frame-sampling/evaluation pipelines (`github.com/SCLBD/DeepfakeBench`, HTTP 200). Eliminates the "apples-to-oranges" preprocessing variance found across prior papers.
- **[11_OpenForensics_2107.14480.pdf](../papers/INDEX.md) (14.7 MB):** 115,798 images / ~334K faces in complex multi-person scenes with bounding boxes, pixel masks, forgery boundaries, and 68 landmarks. Essential for **multi-face detection & instance segmentation** under occlusion/perturbations.
- **[13_KoDF_2103.10094.pdf](../papers/INDEX.md) (0.73 MB):** 237,942 videos (62,166 real / 175,776 fake, **403 consented Korean subjects**), 6 methods (FaceSwap, DFL, FSGAN, FOMM, ATFHP, Wav2Lip). Crucial for **East Asian fairness & demographic calibration**.
- **[14_WildDeepfake_2101.01456.pdf](../papers/INDEX.md) (7.44 MB):** 7,314 face sequences from 707 real internet deepfake videos; introduced ADDNet-2D/3D; exposes sharp performance drops vs studio-controlled datasets.
- **[15_DFGC2021_2106.01217.pdf](../papers/INDEX.md) (1.22 MB):** Two-track adversarial game benchmark (Creation vs Detection on Celeb-DF v2); demonstrated real attacker-defender arms race using customized DeepFaceLab/SimSwap pipelines.
- **[16_WaveFake_2111.02813.pdf](../papers/INDEX.md) (5.70 MB):** Audio-only vocoder benchmark (EN LJSpeech + JP JSUT across MelGAN variants, Parallel WaveGAN, WaveGlow, HiFi-GAN); uses **EER**; essential baseline for neural vocoder artifact testing.
- **[17_FFIW10K_2103.16076.pdf](../papers/INDEX.md) (9.28 MB):** 10K real + 10K fake **multi-face** videos (~3 faces/frame), framing detection as **Multiple Instance Learning (MIL)** using only weak video-level labels.

---

## (e) Recommended Dataset & Benchmark Stack for a Large Deepfake Detection Project

### Tier 1 — Core Training Stack (Diversity + Consent + Perturbations)
1. **Visual Backbone Pretraining:** **FF++ (c23 + c40)** + **DFDC (subset)** — standard multi-method baseline with real compression levels. *Always augment with self-blended images (SBI) / JPEG / H.264 / blur / color jitter.*
2. **Large-Scale Perturbation & Localization Training:** **ForgeryNet** (2.9M images / 221K videos, 15 methods, 36 perturbations, temporal masks) + **OpenForensics** (multi-face bboxes + pixel masks).
3. **Modern 2024–2025 Multimodal & Talking-Face Training:** **DeepSpeak v2** (consented webcam, 14 video engines + ElevenLabs/PlayAI/Speechify voice cloners!) + **FakeAVCeleb** (balanced 4-class A/V matrix) + **WaveFake** (audio vocoders) + optional **AV-Deepfake1M** for temporal A/V localization.
4. **Demographic Fairness Balancing:** Add **KoDF** (Korean, 403 IDs) and **DF-Platter** (Indian, 454 IDs, multi-face) so East Asian & South Asian subjects aren't underrepresented relative to Western celebrity datasets.

### Tier 2 — Strict Held-Out Evaluation Suite (Never Train On!)
| Evaluation Axis | Held-Out Dataset(s) | Primary Metric(s) | Why It Cannot Be Replaced |
| --------------- | ------------------- | ----------------- | ------------------------- |
| **Visual Generalization (2025)** | **Celeb-DF++** (22 methods: FS/FR/TF) | Frame & Video **ROC-AUC**, **Log Loss** | Catches overfitting to Celeb-DF v2 (e.g., `ForAda` −20.6 pt crash!) |
| **In-the-Wild Real Internet** | **WildDeepfake** | Video **AUC**, **AP**, **FPR@95%TPR** | Tests unknown online generators & platform re-encoding |
| **Real-World Perturbations** | **DeeperForensics-1.0** (7×5 severities) | **BCELoss**, AUC degradation curve | Isolates robustness vs compression/blur/noise |
| **Modern Voice/Lip-Sync/Avatar** | **DeepSpeak v2** (unseen ID split) | Class-split Real/Fake **F1**, **EER** | Catches 2024–2025 diffusion lip-sync & commercial TTS failures |
| **Identity / Reference Multimodal** | **IDForge** (+214K Ref set) | **ACC, AUC, mAP, CF1/OF1** | Benchmarks VIP/celebrity A+V+T identity impersonation |
| **Multi-Face Localization** | **FFIW-10K** & **OpenForensics** | **AP/mAP**, **IoU**, face-level AUC | Prevents false negatives when 1 of 3+ faces is swapped |
| **Reproducibility Harness** | **DeepfakeBench** (`SCLBD/DeepfakeBench`) | Identical crop/sample/eval protocol | Guarantees fair apples-to-apples comparisons vs published SOTA |

### Anti-Leakage & Production Checklist
- **Split strictly by identity / source video** (never by frame!), and check for duplicate celebrities across FF++ / Celeb-DF++ / IDForge / VoxCeleb2.
- **Separate A/V labels** during training (unlike DFDC's mixed audio-swap labels); use FakeAVCeleb / DeepSpeak v2 / IDForge schemas (`real_v`, `real_a`, `fake_type`, `temporal_spans`).
- **Track calibration** (`Log Loss`, `ECE`) alongside ranking (`AUC`, `EER`): high AUC does NOT guarantee usable production thresholds (DFDC lesson!).
- **Licensing / Legal Hygiene:** Prioritize **consented datasets** (`DFDC`, `DeeperForensics-1.0`, `DeepSpeak v2`, `KoDF`, `DFD`, `100k Faces`) for commercial training; keep non-consented scraped celebrity sets (`Celeb-DF++`, `FF++`, `FakeAVCeleb`, `IDForge`, `WildDeepfake`) strictly for **non-commercial research / evaluation** per their academic license agreements.

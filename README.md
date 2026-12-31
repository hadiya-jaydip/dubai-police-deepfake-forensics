# VeriTrace DF v3.4 — Explainable Multi-Modal Deepfake Forensics

**Venguard Jh Security** · Created by **Jaydip Hadiya** (DFIR Specialist, UAE)  
Independent Research Prototype for the **Dubai Police DeepfakeX Challenge** — Track: *Deepfake Detection & Analysis*

[![Version: v3.4](https://img.shields.io/badge/Version-v3.4%20Hybrid-1e3a5f)](https://veritrace-df.pages.dev/)
[![Live Demo](https://img.shields.io/badge/Live%20Demo-veritrace--df.pages.dev-0f766e)](https://veritrace-df.pages.dev/)
[![Architecture: 3-Layer](https://img.shields.io/badge/Forensics-3--Layer%20Zero--Retention-334155)](#three-layer-forensic-architecture)
[![Research Archive: 73 PDFs](https://img.shields.io/badge/Papers%20Indexed-73-475569)](papers/INDEX.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-1e40af)](LICENSE)

> **Disclaimer:** This repository is an **independent research prototype and technical compilation** submitted to the Dubai Police DeepfakeX Challenge. It does **not** represent an official product, endorsement, or statement by Dubai Police. Upstream open-weight research models retain their respective licenses; see [Licensing & Ethics](#licensing--research-ethics) before any commercial deployment.

---

## Live Platform & Key Links

| Resource | Link | Status |
| :--- | :--- | :--- |
| **Live Web Scanner (Free HTTPS)** | [veritrace-df.pages.dev](https://veritrace-df.pages.dev/) | Live (v3.4 Hybrid, dual-mode) |
| **Zero-Retention API Gateway** | [veritrace-df-gateway.venguard-jh.workers.dev/health](https://veritrace-df-gateway.venguard-jh.workers.dev/health) | Live (SSRF-safe CORS proxy) |
| **Interactive Pitch Deck (HTML)** | [docs/deepfakex_pitch_deck.html](docs/deepfakex_pitch_deck.html) | 12 slides (slate/navy) |
| **Editable Pitch Deck (PPTX)** | [docs/VeriTrace_DF_DeepfakeX_Pitch_Deck.pptx](docs/VeriTrace_DF_DeepfakeX_Pitch_Deck.pptx) | 12 widescreen 16:9 slides |
| **Bilingual Submission Form (EN / AR)** | [docs/12_deepfakex_submission_form.md](docs/12_deepfakex_submission_form.md) | Ready for submission |
| **Standalone Browser Forensics Lab** | [wordpress_export/forensics_lab.html](wordpress_export/forensics_lab.html) | Zero-server HTML lab |

---

## Executive Overview

**VeriTrace DF v3.4** replaces opaque single-score deepfake checkers with an **explainable, SHA-256-first, zero-retention forensic workflow** covering images, video, audio, and social-media links. Built from real government Cyber Police DFIR practice and backed by a **73-paper research archive**, it runs immediately in the browser via calibrated FP32 models and scales cleanly to a **Cloudflare R2-backed GPU worker** (`~3.94 GB` total weights, inside the 10 GB free storage tier with `$0` egress).

### Three-Layer Forensic Architecture

```mermaid
flowchart LR
    U["Analyst / Public Intake<br/>(Image · Video · Audio · Link)"] --> L1["Layer 1: Intake<br/>SHA-256 Raw Bytes<br/>(Read-Only)"]
    L1 --> L2["Layer 2: Container<br/>EXIF · XMP · C2PA<br/>MP4 Atoms · Carving"]
    L2 --> L3["Layer 3: Signal & AI<br/>ELA · PRNU · FFT · ENF<br/>4 Dedicated AI Tasks"]
    L3 --> E["Explainable Evidence<br/>Heatmaps · Timelines<br/>JSON / HTML Report"]
    E --> P["Zero-Retention Purge<br/>Raw Media Never Stored<br/>Metadata TTL: 1 Hour"]
```

- **First Rule of Digital Forensics:** Never analyze the original file directly — compute the **SHA-256 cryptographic hash** on untouched raw bytes before any decoding or inspection.
- **Privacy by Design:** No raw user media is stored on disk, Cloudflare KV, D1, or R2. Only ephemeral scan metadata lives in SQLite with automatic **1-hour purge**.
- **SSRF Protection:** The Cloudflare Worker proxy blocks loopback and private IP ranges (`127.0.0.1`, `10.x`, `192.168.x`, `169.254.x`), enforces a `25 MB` cap, and responds with `Cache-Control: no-store`.

---

## Four Dedicated Multi-Modal AI Tasks

Each modality executes its own specialized pipeline inside a clean slate/navy UI featuring a live uploading & processing slide (4 step chips, real `FileReader`/`XHR` progress bar, elapsed timer, and auto-close):

| Task | Pipeline | Browser FP32 (Zero-Server) | Cloud R2 GPU Blueprint |
| :--- | :--- | :--- | :--- |
| **1. Photo AI** | Full + center-crop blend (65/35), EXIF/C2PA inspection, direct URL via Worker proxy | `Venguard Jh Vision-V224` + `Forensics-384` | `Venguard Jh Vision-S2` + `Spectra-FFT` |
| **2. Video AI** | Real HTML5 `<video>` decoder rendering **8 frames** (`10%–90%`) + embedded audio track scan | `Vision-V224` + `Forensics-384` + `VoiceWave-ASV` | `Venguard Jh FrameGuard-EV` + FFmpeg demux |
| **3. Audio AI** | 16 kHz mono resampling across up to **3 × 12s windows** with live waveform canvas | `Venguard Jh VoiceWave-ASV` | `Venguard Jh VoiceShield-500M` |
| **4. YouTube & Social** | Client-side oEmbed metadata + embedded player + 4-frame storyboard (`Cover`/`Start`/`Mid`/`End`) | Preview-mode scoring with honest limitation notice | Full `yt-dlp` + FFmpeg stream demux on GPU |

> **Honest Dual-Mode Behavior:** When `GPU_BACKEND_URL` is not yet attached, the live web platform automatically runs calibrated **in-browser FP32 models** so evaluators always receive real multi-modal triage results with zero empty placeholders.

### Venguard Jh Engine Lineup & Upstream Licensing

Venguard Jh engines **wrap audited open-weight research models** inside SHA-256-first forensic pipelines (not claimed to be trained from scratch):

| Display Name | Modality | Size | Runtime | License / Caveat |
| :--- | :--- | :--- | :--- | :--- |
| **Venguard Jh Vision-S2** | Photo (semantic, Flux/MJv6) | `~2.11 GB` (w/ backbones) | Cloud R2 GPU | MIT |
| **Venguard Jh Spectra-FFT** | Photo (2D FFT & `1/f` physics) | `0.08 MB` (code engine) | Physics Delegate | Apache-2.0 |
| **Venguard Jh FrameGuard-EV** | Video (EfficientNet-ViT frames) | `82.44 MB` | Cloud R2 GPU | MIT |
| **Venguard Jh VoiceShield-500M** | Audio (voice cloning / spoof) | `1.75 GB` | Cloud R2 GPU | **Non-Commercial*** |
| **Venguard Jh Vision-V224** | Photo & Video (ViT-224) | Browser ONNX | Browser FP32 | Open Weights |
| **Venguard Jh Forensics-384** | Photo & Video (ViT-384) | Browser ONNX | Browser FP32 | Open Weights |
| **Venguard Jh VoiceWave-ASV** | Audio & Video Track (Wav2Vec2) | Browser ONNX | Browser FP32 | Open Weights |

*\*`VoiceShield-500M` wraps non-commercial upstream research weights requiring a separate commercial license from Idiap — or an equivalent commercially licensed backbone — prior to production commercial deployment.*

---

## 3-Layer Digital Media Forensics Suite

Implemented in pure Python under [`veritrace_df/forensics/`](veritrace_df/forensics/) and mirrored client-side in [`wordpress_export/forensics_lab.html`](wordpress_export/forensics_lab.html):

| Module | Layer Focus | Capabilities |
| :--- | :--- | :--- |
| [`image_deep.py`](veritrace_df/forensics/image_deep.py) | Image Forensics | SHA-256 before decode, EXIF/XMP/IPTC/MakerNotes/DQT tables, ELA (`q=90` & `q=95` PNG maps), `8×8` PRNU residual variance map, DCT copy-move clone clustering, Sobel edge & RGB histogram sweeps, C2PA/AI strings |
| [`video_deep.py`](veritrace_df/forensics/video_deep.py) | Video Forensics | Pure-Python MP4/MOV atom tree parser, trailing appended-byte detection, `ffprobe` codec/GOP (`I/P/B`) inspection, temporal MAD discontinuity checks, cross-frame PRNU CV, binary carving (`ZIP`/`PDF`/`PNG`/`ELF`/`RAR`/`WEBVTT`) |
| [`audio_deep.py`](veritrace_df/forensics/audio_deep.py) | Audio Forensics | WAV + FFmpeg 16 kHz safe loader, silence-drop & phase-splice detection, STFT dB spectrogram PNG, brick-wall HF cutoff detection, `50/60 Hz` ENF hum tracker, notch/bandpass filter specs, TTS/C2PA strings |

> **Scientific Honesty Caveats:** PRNU maps computed from a single image estimate *local noise-residual variance uniformity* (true source-camera PRNU attribution requires reference flat-field images from the physical device). ENF `50/60 Hz` tracking detects power-grid hum continuity (e.g., `49.9998 Hz` test signal) and requires regional utility-grid reference logs to verify recording timestamps.

---

## Verified End-to-End Test Results

Only **measured outputs** from live browser, Worker, and Python QA verification are reported:

| Scenario | Target / Input | Observed Output | Status |
| :--- | :--- | :--- | :--- |
| **Photo AI + Loading Slide (v3.4)** | `test_loader.png` (browser FP32) | Loader `27% → 100%` auto-close · `SUSPICIOUS 51.6%` (`11.5s`) · `0` console errors | PASS |
| **Video AI 8-Frame + Audio (v3.3)** | `test_video.mp4` (`3s` H.264 + AAC) | `8` decoded frames + Audio `73.7%` · `LIKELY FAKE 73.7%` · `0` console errors | PASS |
| **YouTube 4-Frame + oEmbed (v3.2)** | `youtube.com/watch?v=jNQXAC9IVRw` | Title `'Me at the zoo'` · `4` storyboard frames · `65.9%` · `0` console errors | PASS |
| **Worker CORS Proxy & SSRF Guard** | Wikimedia / Picsum vs `127.0.0.1` | `HTTP 200 image/jpeg` (with CORS) vs `HTTP 400` blocked on loopback | PASS |
| **3-Layer Forensics Python Suite** | `image_deep` / `video_deep` / `audio_deep` | `py_compile` + 3 self-tests pass (`-W error::RuntimeWarning`) · ENF `49.9998 Hz` (`26.32 dB` SNR) | PASS |

---

## Quick Start

### 1. Run the 3-Layer Forensics Python Self-Tests
```bash
git clone https://github.com/hadiya-jaydip/dubai-police-deepfake-forensics.git
cd dubai-police-deepfake-forensics

python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install numpy pillow scipy

python -m veritrace_df.forensics.image_deep
python -m veritrace_df.forensics.video_deep
python -m veritrace_df.forensics.audio_deep
```

### 2. Open the Zero-Server Browser Forensics Lab
Open [`wordpress_export/forensics_lab.html`](wordpress_export/forensics_lab.html) directly in any modern browser — no backend or server required.

### 3. Paper-Grounded AI Training Pipeline (Colab / Kaggle T4 GPU)
See [`docs/09_paper_grounded_training_plan.md`](docs/09_paper_grounded_training_plan.md) for the full 5-stage workflow (datasets, SBI blending & JPEG/blur augmentation, AdamW + label smoothing fine-tuning, ECE/anti-FP calibration, and FP32 ONNX / R2 export).

### 4. Cloud GPU Backend Blueprint
See [`docs/11_cloudflare_r2_model_storage.md`](docs/11_cloudflare_r2_model_storage.md) and [`cloudflare_edge/`](cloudflare_edge/) for activating the private Cloudflare R2 bucket (`veritrace-df-models`), seeding weights, and deploying `Dockerfile.cloud_gpu`.

---

## Repository Structure & Documentation

| Path | Description |
| :--- | :--- |
| [`veritrace_df/`](veritrace_df/) | Core Python forensics suite, training pipeline, backend gateway & utilities |
| [`cloudflare_edge/`](cloudflare_edge/) | Cloudflare Worker SSRF-safe proxy & edge deployment configuration |
| [`wordpress_export/`](wordpress_export/) | Public web UI (`index.html`, `/models`, `/integration`, `forensics_lab.html`) |
| [`docs/01_datasets_competitions_tools.md`](docs/01_datasets_competitions_tools.md) | Benchmark datasets (FF++, Celeb-DF, DFDC, FakeAVCeleb, WaveFake, etc.) & tools |
| [`docs/02_surveys_spatial_freq.md`](docs/02_surveys_spatial_freq.md) | Literature surveys, spatial CNN/ViT models & frequency-domain detectors |
| [`docs/03_generalization_ssl_robustness.md`](docs/03_generalization_ssl_robustness.md) | Cross-dataset generalization, SSL & compression robustness |
| [`docs/04_multimodal_bio_identity.md`](docs/04_multimodal_bio_identity.md) | Audio-visual sync, biological/rPPG cues & identity forensics |
| [`docs/05_explainability_localization_security_realworld.md`](docs/05_explainability_localization_security_realworld.md) | XAI heatmaps, forgery localization, adversarial security & deployment |
| [`docs/06_baseline_dfdc_winner.md`](docs/06_baseline_dfdc_winner.md) | Baseline visual detector adoption notes (`selimsef/dfdc_deepfake_challenge`, MIT) |
| [`docs/07_veritrace_df_architecture.md`](docs/07_veritrace_df_architecture.md) | Full VeriTrace DF system architecture |
| [`docs/08_uae_social_media_live_monitor.md`](docs/08_uae_social_media_live_monitor.md) | UAE government portal & social-media monitoring architecture |
| [`docs/09_paper_grounded_training_plan.md`](docs/09_paper_grounded_training_plan.md) | Fine-tuning, anti-FP calibration & ONNX export pipeline |
| [`docs/10_phase1_blueprint_audit.md`](docs/10_phase1_blueprint_audit.md) | Phase 1 multi-modal model audit & sizing |
| [`docs/11_cloudflare_r2_model_storage.md`](docs/11_cloudflare_r2_model_storage.md) | Cloudflare R2 storage & GPU worker deployment guide |
| [`docs/12_deepfakex_submission_form.md`](docs/12_deepfakex_submission_form.md) | Complete bilingual (EN / AR) Dubai Police DeepfakeX form answers |
| [`docs/deepfakex_pitch_deck.html`](docs/deepfakex_pitch_deck.html) | 12-slide HTML presentation deck (zero neon, printable to PDF) |
| [`docs/VeriTrace_DF_DeepfakeX_Pitch_Deck.pptx`](docs/VeriTrace_DF_DeepfakeX_Pitch_Deck.pptx) | 12-slide editable PowerPoint pitch deck |
| [`papers/INDEX.md`](papers/INDEX.md) | Complete catalog of **73 indexed PDFs** (`486.56 MB` local archive, excluded from Git) |
| [`ROADMAP.md`](ROADMAP.md) · [`CONTRIBUTING.md`](CONTRIBUTING.md) | Engineering roadmap & contribution guidelines |

---

## Author & Verified DFIR Background

**Jaydip Hadiya** — United Arab Emirates · [GitHub (`@hadiya-jaydip`)](https://github.com/hadiya-jaydip) · [LinkedIn](https://www.linkedin.com/in/jaydip-hadiya)

- **Forensics Analyst & IT Systems Specialist (IT Consultant), Cyber Police Department** *(Mar 2022 – Present)* — Endpoint, mobile & disk forensics (Cellebrite UFED, FTK Imager, Autopsy, EnCase, The Sleuth Kit, KAPE, Magnet AXIOM, Velociraptor); CDR/IPDR/SDR telecom analysis across **50+ cybercrime cases** with hash integrity & chain-of-custody; led district-level Police Management & Case Tracking rollout across a **46-member team**.
- **Prior Roles:** Cybersecurity Consultant (DSP Office, Bhavnagar, Mar–Sep 2022) · Cybersecurity Trainer (GMIT College, May–Oct 2021).
- **Open-Source Security:** Founder/Admin of `Hacking-Devil` · Merged PR [`iannini25/open-security-agent#97`](https://github.com/iannini25/open-security-agent/pull/97) (Dec 2026, `sigma_check.py` validation gates).
- **Education & Standards:** B.E. IT (CGPA 7.76) · Diploma IT · IBM Cybersecurity Training · EC-Council CEHv12 iLearn Courseware · ISO/IEC 27037, NIST SP 800-86/800-61, MITRE ATT&CK, UAE PDPL · English / Hindi / Gujarati.

---

## Licensing & Research Ethics

- Original code, forensic wrappers, and documentation in this repository are licensed under the **[MIT License](LICENSE)**.
- The **73 third-party research PDFs** (~486.56 MB) are **indexed only** in [`papers/INDEX.md`](papers/INDEX.md) and excluded via [`.gitignore`](.gitignore) to respect publisher copyright and keep the repository lightweight.
- Upstream open-weight model checkpoints are **not redistributed** here and remain governed by their respective licenses (including the non-commercial Idiap terms for `VoiceShield-500M`).

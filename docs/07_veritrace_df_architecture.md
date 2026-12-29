# VeriTrace DF — Unified Multi-Modal Architecture

VeriTrace DF is an offline-first, multi-modal deepfake forensic triage architecture designed for law enforcement and incident-response workflows. It combines proven open-source image, video, and audio detectors behind an original forensic wrapper that preserves evidence integrity, explains model decisions, and produces court-ready triage reports.

> [!NOTE]
> VeriTrace DF is designed to operate completely air-gapped / offline during evidence analysis. No external repositories, cloud APIs, or weights are fetched at runtime.

---

## 1. High-Level Architecture

```mermaid
flowchart TD
    subgraph Intake["Evidence Intake & Integrity"]
        E["Raw Media File<br/>(Image / Video / Audio)"] --> H["SHA-256 Chain-of-Custody<br/>& Case ID Registration"]
        H --> M["FFprobe / ExifTool<br/>Container & Re-Encoding Checks"]
    end

    subgraph Pre["Preprocessing & Spectral Layer"]
        M --> F["Frame Extraction &<br/>Face Crop / Alignment"]
        M --> A["16 kHz Mono PCM<br/>Audio Extraction"]
        M --> FFT["2D FFT Spectral Plots<br/>(Spatial Frequency Artifacts)"]
    end

    subgraph Det["Multi-Modal Detection Ensemble (Offline-First)"]
        F --> V1["SBI (EfficientNet-B4)<br/>Self-Blended Forgery Detection"]
        F --> V2["DeepfakeBench<br/>F3Net / SPSL / SRM"]
        F --> V3["Optional Baseline<br/>DFDC EfficientNet-B7 / CLIP"]
        A --> A1["AASIST-L (MIT)<br/>85,306 params · 0.99% EER"]
        A --> A2["Optional Research Bench<br/>AASIST3 (CC BY-NC-ND 4.0)"]
    end

    subgraph XAI["Explainability & Fusion"]
        V1 --> G["Grad-CAM & LIME Heatmaps"]
        V2 --> G
        V1 & V2 & A1 & FFT --> S["Fusion Scorer &<br/>Frame-by-Frame Risk Timeline"]
    end

    subgraph Out["Forensic UI & Reporting"]
        S --> API["POST /analyze<br/>(Flask / HTML UI + Browser Ext.)"]
        G --> API
        API --> PDF["Automated PDF Triage Report<br/>(Hash + Metadata + Timeline + XAI)"]
    end
```

---

## 2. Reference Repository Comparison Matrix

| Repository | Modality | Strengths | License / Caveat | Role in VeriTrace DF |
| --- | --- | --- | --- | --- |
| **`SCLBD/DeepfakeBench`** | Image & Video | Standardized benchmark with **36 detectors** including EfficientNet-B4, CLIP, SBI, F3Net, SPSL, and SRM. | Codebase supports unified training/eval; **verify individual pre-trained weight licenses** before production deployment. | Primary multi-detector visual backbone (frequency-aware `F3Net`, `SPSL`, `SRM` + baseline comparisons). |
| **`mapooon/SelfBlendedImages`** | Image & Video | CVPR Oral paper; EfficientNet-B4 trained on self-blended images for strong cross-dataset generalization. Includes `inference_video.py` and `inference_image.py`. | **Free for research only**; commercial or operational deployment requires a separate agreement with authors. | Core spatial face-forgery detector in research/evaluation; swap-in compatible via `DeepfakeBench` adapter. |
| **`clovaai/aasist`** | Audio | AASIST & **AASIST-L** (85,306 parameters); **0.99% EER** on ASVspoof 2019 LA. Lightweight, fast CPU/GPU inference. | **MIT License** — clean, permissive choice suitable for commercial and government deployment. | **Primary production audio spoofing detector** (offline-first default). |
| **`mtuciru/AASIST3`** | Audio | ASVspoof 2024 Wav2Vec2 + Kolmogorov–Arnold Network (KAN) enhanced AASIST; stronger generalization on modern neural TTS/VC. | **CC BY-NC-ND 4.0** — strictly prohibits commercial use **and** modified derivatives. | Excluded from production builds; optional isolated benchmark reference for non-commercial R&D only. |
| **`rahulshendre/Deepfake_detector`** | Image, Video & Audio | End-to-end Flask backend, HTML UI, and Chrome extension exposing a clean **`POST /analyze`** API pattern. | Verify upstream license and harden inputs (size limits, MIME checks, sandboxed decoding) before operational use. | Reference pattern for the triage web UI, REST API contract (`POST /analyze`), and browser extension workflow. |
| **`vikrampande7/deepfake-detection`** | Image & Video (XAI) | XceptionNet pipeline paired with **Grad-CAM** and **LIME** heatmap visualizations for localized artifact inspection. | Verify upstream license; XceptionNet alone is weaker on newer generators than SBI/frequency models. | Explainability (XAI) pattern provider for overlaying Grad-CAM and LIME attribution maps onto flagged frames. |
| **`Daisy-Zhang/Awesome-Deepfakes-Detection`** | Reference Index | Curated index of deepfake datasets, benchmarks, and peer-reviewed papers with code. | Reference list only (no runtime code or weights). | Living literature/dataset catalog for benchmark tracking and periodic model refresh reviews. |
| **`selimsef/dfdc_deepfake_challenge`** | Image & Video | 1st-place DFDC solution; battle-tested **EfficientNet-B7 ensemble** baseline with strong face-extraction/augmentation heuristics. | **MIT License** — clean, permissive baseline. | Permissive production fallback / ensemble baseline when `SelfBlendedImages` licensing restricts operational use. |

---

## 3. Recommended Offline-First Mix

For air-gapped, latency-bounded, and license-clean forensic triage, VeriTrace DF recommends the following core stack:

| Layer | Selected Component | Why It Fits Offline-First |
| --- | --- | --- |
| **Audio Spoof Detection** | **`clovaai/aasist` — AASIST-L** | MIT License, only **85,306 parameters**, **0.99% EER** on ASVspoof 2019 LA, and fast local inference without large SSL checkpoints. |
| **Visual Spatial & Frequency** | **`SBI` + `F3Net` + `SRM`** (via `DeepfakeBench` interfaces; `selimsef` EfficientNet-B7 as MIT fallback) | Combines spatial blending cues (`SBI`) with frequency-domain artifacts (`F3Net`) and noise-residual forensics (`SRM`). |
| **Explainability (XAI)** | **Grad-CAM** (+ optional LIME on escalated frames) | Fast, deterministic activation heatmaps showing *where* on a frame a detector fired, supporting human-in-the-loop review. |
| **API & Triage UI** | **`POST /analyze` Flask + HTML UI** pattern | Minimal dependencies, works on localhost in air-gapped environments, supports drag-and-drop and optional browser extension capture. |

> [!WARNING]
> **Licensing Gate Before Deployment**
> - Use **`clovaai/aasist` (MIT)** and **`selimsef/dfdc_deepfake_challenge` (MIT)** as the default permissive foundation.
> - Do **not** ship **`mtuciru/AASIST3` (CC BY-NC-ND 4.0)** in commercial/modified pipelines.
> - Obtain written authorization before operationalizing **`mapooon/SelfBlendedImages`** weights outside research, and audit individual weight licenses inside **`SCLBD/DeepfakeBench`**.

---

## 4. Original Forensic Wrapper

Model scores alone are **not** forensic evidence. VeriTrace DF wraps all detectors in an original forensic layer covering five operational controls:

1. **SHA-256 Chain-of-Custody**
   - Compute and log SHA-256 hash immediately upon intake before any decoding or frame extraction.
   - Bind every derived artifact (extracted frames, audio track, FFT plot, heatmap, PDF report) to the source hash and case ID.
   - Record operator ID, UTC timestamp, software version, and model weight hashes for reproducibility.

2. **FFprobe / ExifTool Container & Re-Encoding Checks**
   - Extract container format, codecs, bitrate, GOP/keyframe cadence, frame rate, creation timestamps, encoder strings, and EXIF/XMP tags.
   - Flag missing camera metadata, mismatched audio/video durations, abnormal re-encoding signatures, and social-media transcoding indicators.

3. **2D FFT Spectral Plots**
   - Compute log-magnitude 2D Fast Fourier Transform spectra on representative frames and face crops.
   - Visualize periodic grid artifacts, checkerboard upsampling peaks, and frequency roll-offs typical of GAN/diffusion synthesis or heavy re-compression.

4. **Frame-by-Frame Risk Timeline UI**
   - Plot per-frame visual suspicion scores alongside synchronized audio segment scores from AASIST-L.
   - Allow analysts to click any spike on the timeline to inspect the raw frame, face crop, Grad-CAM heatmap, and 2D FFT plot side by side.

5. **Automated PDF Triage Report**
   - Generate a tamper-evident PDF summary containing: case metadata, SHA-256 verification table, FFprobe/ExifTool anomalies, fused verdict & confidence disclaimer, timeline chart, top-k flagged frames with Grad-CAM/LIME overlays, 2D FFT plots, and model/license manifest.

---

## 5. End-to-End `POST /analyze` Contract (Reference Pattern)

Following the `rahulshendre/Deepfake_detector` pattern extended for forensic triage:

- **Endpoint:** `POST /analyze`
- **Input:** `multipart/form-data` with `file` (media binary), optional `case_id`, `operator_id`, and `enable_xai` (`true`/`false`).
- **Output:** Structured JSON containing `sha256`, `metadata_checks`, `modality_scores` (`audio_aasist_l`, `visual_ensemble`), `frame_timeline[]`, `xai_artifacts[]`, `fft_plots[]`, `overall_risk_band`, and `pdf_report_path`.

---

## 6. Upstream Attribution

VeriTrace DF acknowledges and builds conceptually upon the following open-source repositories and research works:

- **`SCLBD/DeepfakeBench`** — Yan, Z. et al., *DeepfakeBench: A Comprehensive Benchmark of Deepfake Detection* (NeurIPS Datasets & Benchmarks).
- **`mapooon/SelfBlendedImages`** — Shiohara, K. & Yamasaki, T., *Detecting Deepfakes with Self-Blended Images* (CVPR Oral).
- **`clovaai/aasist`** — Jung, J. et al., *AASIST: Audio Anti-Spoofing using Integrated Spectro-Temporal Graph Attention Networks* (ICASSP, **MIT License**).
- **`mtuciru/AASIST3`** — ASVspoof 2024 Wav2Vec2 + KAN-enhanced AASIST (**CC BY-NC-ND 4.0** — referenced for non-commercial benchmarking only).
- **`rahulshendre/Deepfake_detector`** — Flask + HTML UI + Chrome extension multi-modal detection wrapper (`POST /analyze` pattern).
- **`vikrampande7/deepfake-detection`** — XceptionNet with Grad-CAM and LIME explainability visualizations.
- **`Daisy-Zhang/Awesome-Deepfakes-Detection`** — Curated index of deepfake detection papers, datasets, and code.
- **`selimsef/dfdc_deepfake_challenge`** — Selim Seferbekov, 1st-place DFDC EfficientNet-B7 ensemble (**MIT License**).

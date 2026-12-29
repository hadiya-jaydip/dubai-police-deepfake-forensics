# Dubai Police — Deepfake Detection & Media Forensics Research Hub

![Stage: Research](https://img.shields.io/badge/Stage-Research-blue)
![License: MIT](https://img.shields.io/badge/License-MIT-green)
![Papers Indexed: 73](https://img.shields.io/badge/Papers%20Indexed-73-orange)
![Reports: 5](https://img.shields.io/badge/Reports-5-informational)

> **Disclaimer:** This repository is an **independent research compilation** prepared for the Dubai Police project initiative. It does **not** represent an official endorsement, product, or statement by Dubai Police.

---

## Purpose & Scope

This repository provides the structured **literature and engineering research foundation** for building a **multi-modal deepfake detection and media forensics platform**. It consolidates findings from **73 peer-reviewed and preprint papers** across **5 comprehensive technical reports**, covering:

- Benchmark datasets, evaluation suites, and competitions
- Spatial, frequency-domain, and temporal visual detection architectures
- Cross-dataset generalization, self-supervised learning (SSL), and robustness to real-world degradations
- Audio-visual synchronization, biological/rPPG signals, and identity-aware verification
- Explainability (XAI), forgery localization, adversarial security, and source attribution

---

## Proposed Multi-Modal Forensic Pipeline

```mermaid
flowchart LR
    A["Media Ingestion<br/>(Video / Audio / Image)"] --> B["Spatial, Frequency &<br/>Temporal Analysis"]
    A --> C["Audio-Visual Sync &<br/>Bio-Signal (rPPG)"]
    B --> D["Localization &<br/>Explainability (XAI)"]
    C --> D
    D --> E["Forensic Verdict &<br/>Source Attribution"]
```

| Stage | Core Capabilities |
|-------|-------------------|
| **1. Media Ingestion** | Demuxing, frame sampling, face/landmark tracking, audio extraction, metadata capture |
| **2. Spatial / Frequency / Temporal** | RGB artifact detectors, DCT/FFT spectral branches, optical flow & temporal consistency |
| **3. Audio-Visual & Bio / rPPG** | Lip-sync & cross-modal alignment, synthetic speech detection, physiological rPPG pulse signals, identity checks |
| **4. Localization & XAI** | Frame/pixel-level forgery heatmaps, temporal manipulation intervals, human-readable forensic evidence |
| **5. Forensic Verdict & Source Attribution** | Calibrated confidence scoring, robustness checks against adversarial perturbations, generator family attribution |

---

## Repository Navigation

| Resource | Description |
|----------|-------------|
| [docs/01_datasets_competitions_tools.md](docs/01_datasets_competitions_tools.md) | Datasets (FaceForensics++, Celeb-DF, DFDC, FakeAVCeleb, DeepSpeak, etc.), competitions, and benchmarking tools |
| [docs/02_surveys_spatial_freq.md](docs/02_surveys_spatial_freq.md) | Survey literature, spatial CNN/ViT backbones, and frequency-domain (DCT/FFT/wavelet) forgery detectors |
| [docs/03_generalization_ssl_robustness.md](docs/03_generalization_ssl_robustness.md) | Cross-dataset generalization, self-supervised representations, and compression/perturbation robustness |
| [docs/04_multimodal_bio_identity.md](docs/04_multimodal_bio_identity.md) | Multimodal audio-visual detectors, biological/rPPG cues, and identity-aware forensics |
| [docs/05_explainability_localization_security_realworld.md](docs/05_explainability_localization_security_realworld.md) | Explainability (XAI), spatial/temporal localization, adversarial attacks/defenses, and real-world deployment |
| [docs/06_baseline_dfdc_winner.md](docs/06_baseline_dfdc_winner.md) | Baseline visual detector adoption plan (`selimsef/dfdc_deepfake_challenge`, MIT) & planned upgrades |
| [papers/INDEX.md](papers/INDEX.md) | Complete index of all **73 referenced PDFs** (486.56 MB local archive) grouped by category with file sizes |
| [ROADMAP.md](ROADMAP.md) | Phased engineering roadmap from benchmark harness to forensic API & analyst dashboard |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Contribution guidelines for adding notes, benchmarks, or tooling |

---

## Why Third-Party PDFs Are Indexed (Not Redistributed)

This repository **does not commit or redistribute** the 73 third-party `.pdf` files (~486.56 MB total). Keeping them out of Git respects author/publisher copyright terms and maintains a fast, lightweight repository. All paper metadata, categories, filenames, and file sizes are tracked in [papers/INDEX.md](papers/INDEX.md), and `pdfs/` / `*.pdf` are excluded via [.gitignore](.gitignore).

---

## License

This research compilation and repository documentation are licensed under the [MIT License](LICENSE). Third-party papers indexed in `papers/INDEX.md` remain the intellectual property of their respective authors and publishers.

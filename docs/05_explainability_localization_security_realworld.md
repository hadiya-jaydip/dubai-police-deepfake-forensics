# 05. Explainability, Human-Decision, Localization, Security & Real-World Deployment

> **Scope**: Synthesis of 7 research tracks from [README.md](../README.md) and the 14 local PDFs in [`pdfs/05_security_real/`](../papers/INDEX.md).

---

## 1. Interpretability

Passive binary scores ("94% fake") fail legal, journalistic, and moderation workflows because stakeholders cannot audit *why* a frame or video was flagged. Interpretability methods expose human-understandable spatial, sequential, or prototype-based evidence.

| Method / Paper | Venue | Core Mechanism | Local PDF / Reference |
| :--- | :--- | :--- | :--- |
| **Dynamic Prototypes** (Trinh et al.) | WACV 2021 | Learns dynamic visual prototypes representing real vs. fake facial regions; explains predictions via nearest-prototype similarity over time. | [Dynamic_Prototypes_WACV21.pdf](../papers/INDEX.md) |
| **Patch-Forensics** (Chai et al.) | arXiv 2020 | Truncates CNN receptive fields to classify overlapping local patches, producing spatial heatmaps that reveal localized generative artifacts generalizing across architectures. | README ref (`chail/patch-forensics`) |
| **SeqDeepFake** (Shao et al.) | ECCV 2022 | Frames multi-step face editing as a sequence; predicts the ordered manipulation trajectory (*detecting & recovering sequential edits*) via a Transformer decoder. | [SeqDeepFake_ECCV22.pdf](../papers/INDEX.md) |
| **Explainers Comparison** (*What's wrong with this video?*) | arXiv 2021 | Systematically benchmarks post-hoc visual explainers (saliency, Grad-CAM, LIME, etc.) on deepfake detectors and highlights faithfulness vs. readability gaps. | README ref (`arXiv:2105.05902`) |

**Key Takeaway**: Inherently interpretable designs (prototypes, patch-level classifiers, sequential recovery) are more trustworthy than post-hoc saliency maps, which can look plausible while misrepresenting the model's true decision cues.

---

## 2. Human-Decision

Real-world moderation is rarely fully automated. Understanding how humans detect manipulations—and how AI aids or misleads them—is essential for hybrid pipelines.

| Paper | Venue | Focus & Findings | Local PDF / Reference |
| :--- | :--- | :--- | :--- |
| **Video Manipulations Beyond Faces** (Mittal et al.) | WACVW 2023 | Extends analysis beyond face swaps to broader video manipulations with paired human-machine evaluation benchmarks. | [Video_Manip_Beyond_Faces_WACVW23.pdf](../papers/INDEX.md) |
| **Deepfake Caricatures** | arXiv 2022 | Amplifies subtle facial forgery artifacts ("caricaturing") to direct visual attention, boosting detection accuracy for *both* humans and machines. | [Deepfake_Caricatures_2022.pdf](../papers/INDEX.md) |
| **Crowd-powered Face Manipulation Detection** | arXiv 2022 | Fuses decisions from multiple human examiners to outperform individual judgments and complement automated classifiers. | README ref (`arXiv:2201.13084`) |

**Key Takeaway**: Human-AI collaboration works best when the system *amplifies* subtle evidence (e.g., artifact caricatures, region highlights) and aggregates diverse examiner signals rather than presenting a raw probability.

---

## 3. Localization

Global labels fail when only a small region or short segment is altered. Localization outputs pixel-level masks, manipulation confidence maps, or temporal segments.

| Method / Paper | Venue | Modality / Clue | Output | Local PDF / Reference |
| :--- | :--- | :--- | :--- | :--- |
| **TruFor** (Guillaro et al.) | CVPR 2023 | RGB + learned camera noiseprint (Noiseprint++) fused with a Transformer | Pixel-level anomaly map, reliability map, & global integrity score | [TruFor_CVPR23.pdf](../papers/INDEX.md) |
| **HiFi_IFDL** (Guo et al.) | CVPR 2023 | Hierarchical fine-grained multi-branch feature representation | Multi-level forgery classification + fine-grained spatial localization mask | [HiFi_IFDL_CVPR23.pdf](../papers/INDEX.md) |
| **ST-DDL** (Wu et al.) | arXiv 2022 | Spatial-temporal inconsistency features | Frame-level/spatial-temporal forgery detection & localization | README ref (`HighwayWu/ST-DDL`) |
| **Face X-Ray** (Li et al.) | CVPR 2020 | Self-supervised blending boundary artifacts | Grayscale boundary map exposing the seam of face-swapped regions | README ref (CVPR 2020) |

**Key Takeaway**: Combining **general blending/boundary cues** (Face X-Ray), **noise-residual provenance** (TruFor), and **hierarchical semantic cues** (HiFi_IFDL) gives both pixel-level evidence and uncertainty/reliability estimates needed for triage.

---

## 4. Fingerprint & Watermarking (Proactive Provenance)

Rather than chasing ever-improving artifacts passively, proactive methods embed traceable signals into **generative models**, **training data**, or **real camera captures**.

| Method / Paper | Venue | Target | Property / Threat Addressed | Local PDF / Reference |
| :--- | :--- | :--- | :--- | :--- |
| **ArtificialGANFingerprints** (Yu et al.) | ICCV 2021 | Training data → GAN weights | Embeds binary fingerprints into training data so generated outputs inherit attributable watermarks. | [ArtificialGANFingerprints_ICCV21.pdf](../papers/INDEX.md) |
| **ScalableGANFingerprints** (Yu et al.) | ICLR 2022 | Model parameters (scalable disclosure) | Modulates generator weights to embed scalable, unique fingerprints for responsible disclosure and model tracing. | [ScalableGANFingerprints_ICLR22.pdf](../papers/INDEX.md) |
| **FaceSigns** (Neekhara et al.) | arXiv 2022 | Real images at capture time | **Semi-fragile neural watermark** (128-bit secret): survives benign edits (compression, scaling, color/contrast) but breaks under deepfake tampering (0.996 AUC on unseen manipulations). | [FaceSigns_2022.pdf](../papers/INDEX.md) |
| **CMUA-Watermark** (Huang et al.) | AAAI 2022 | Source facial images | Cross-model universal adversarial watermark that proactively disrupts deepfake synthesis across multiple face-editing models. | README ref (`VDIGPKU/CMUA-Watermark`) |

**Key Takeaway**: Proactive watermarking shifts the problem from *unbounded artifact detection* to *cryptographic/signal verification*—either proving **origin of synthetic media** (GAN fingerprints) or **authenticity of real captures** (FaceSigns).

---

## 5. Adversarial Attacks & Proactive Disruption

Deepfake security is a two-sided adversarial game: attackers try to **evade or poison detectors**, while defenders use **adversarial perturbations to disrupt synthesis**.

| Method / Paper | Venue | Role | Mechanism & Threat Model | Local PDF / Reference |
| :--- | :--- | :--- | :--- | :--- |
| **Poisoned Forgery Face (PFF)** (Liang et al.) | ICLR 2024 | **Offense** (training-time backdoor) | Clean-label backdoor attack on detectors using a scalable trigger generator with translation-sensitive convolving and landmark-relative embedding (+16.39% BD-AUC, -12.65% L∞ visibility vs. baselines). | [Poisoned_Forgery_Face_ICLR24.pdf](../papers/INDEX.md) |
| **Anti-Forgery** (Wang et al.) | IJCAI 2022 | **Defense** (proactive disruption) | Injects perceptual-aware, incessant perturbations into real photos so unauthorized GAN/deepfake edits produce obvious visual artifacts; robust against reconstruction defenses like MagDR. | [Anti_Forgery_IJCAI22.pdf](../papers/INDEX.md) |
| **TAFIM** (Aneja et al.) | ECCV 2022 | **Defense** (targeted disruption) | Targeted adversarial perturbations against facial image manipulation models to steer outputs toward degraded/unusable results. | README ref (`shivangi-aneja/TAFIM`) |
| **FacePoison** | IEEE TDSC 2025 | **Defense** (upstream disruption) | Disrupts the upstream **face detection** stage ("hiding faces in plain sight") to prevent deepfake pipelines from locating and manipulating the subject. | README ref (`OUC-VAS/FacePoison`) |

### Threat Model Summary
- **Training-time threats**: Third-party dataset poisoning / clean-label backdoors (PFF) causing selective false negatives on forged media carrying a hidden trigger.
- **Inference-time evasion**: Adversarial noise, frequency-domain attacks, and compression/re-encoding to strip forensic traces.
- **Proactive disruption arms race**: Defenders perturb source media (Anti-Forgery, TAFIM, FacePoison), while attackers attempt purification/reconstruction (e.g., MagDR).

---

## 6. Real-World Scenarios & Platforms

Lab benchmarks (clean, balanced, closed-set) diverge sharply from real-world deployment over compressed social networks, live calls, and open-world unseen generators.

| System / Paper | Venue | Real-World Challenge Addressed | Local PDF / Reference |
| :--- | :--- | :--- | :--- |
| **DeepFake-o-meter** (Li et al.) | IEEE SPW 2021 | Open-source web platform (front-end portal + decoupled back-end + API sync) wrapping 10+ SOTA detectors for unified benchmarking and non-expert access (50 MB upload cap). | [DeepFake_o_meter_SPW21.pdf](../papers/INDEX.md) |
| **ImageForensicsOSN** (Wu et al.) | IEEE TIFS 2022 | Robustness to **Online Social Network (OSN)** transmission (lossy JPEG/video compression, resizing, metadata stripping). | README ref (`HighwayWu/ImageForensicsOSN`) |
| **DF-Captcha** | arXiv 2022 | Real-time **live call defense** using interactive challenge-response ("deepfake CAPTCHA") to defeat impersonation. | README ref (`arXiv:2208.08524`) |
| **DeFakePro** | arXiv 2022 | Decentralized deepfake detection using **ENF (Electric Network Frequency)** authentication tied to power-grid signals. | README ref (`arXiv:2207.13070`) |
| **Contrastive Pseudo Learning (CPL)** (Sun et al.) | ICCV 2023 | **Open-World DeepFake Attribution (OW-DFA)**: handles unlabeled open-world sets containing ~20 forgery methods (4 types: identity swap, expression transfer, attribute edit, full synthesis) via Global-Local Voting and confidence-based soft pseudo-labels. | [Contrastive_Pseudo_Learning_ICCV23.pdf](../papers/INDEX.md) |

### Platform Design Lessons (from DeepFake-o-meter & OSN Studies)
1. **Decoupled architecture**: Separate web UI from GPU inference workers via standardized APIs so new detectors can be onboarded without re-architecting the platform.
2. **Ensemble / multi-detector reporting**: No single detector wins across all forgery types; present consensus alongside per-detector verdicts.
3. **Train and test under OSN degradation**: Assume inputs underwent re-compression, scaling, and metadata removal.
4. **Plan for open-world drift**: Continuously discover and cluster novel manipulation types (OW-DFA) rather than assuming a fixed label set.

---

## 7. Source Model Attribution

Going beyond "fake vs. real," attribution identifies *which* generator or architecture produced the media—critical for legal accountability, threat intelligence, and IP protection.

| Method / Paper | Venue | Attribution Granularity | Key Insight | Local PDF / Reference |
| :--- | :--- | :--- | :--- | :--- |
| **DNA-Det** (Yang et al.) | AAAI 2022 | **Architecture-level** | GAN *architectures* leave globally consistent fingerprints, whereas model weights leave region-varying traces; enables attribution even after fine-tuning or retraining with new seeds/data/losses. | [DNA_Det_AAAI22.pdf](../papers/INDEX.md) |
| **Open-world GAN Attribution** (Girish et al.) | ICCV 2021 | **Open-world discovery** | Discovers and clusters unseen GAN models in an open-world setting instead of misclassifying them into known classes. | README ref (ICCV 2021) |
| **Model Attribution of Face-swap Videos** | ICIP 2022 | **Video model-level** | Extends source attribution from static GAN images to face-swapped video pipelines. | README ref (ICIP 2022) |

---

## 8. Recommendations for a Trustworthy Real-World System

1. **Layered Defense (Proactive + Passive)**
   - Pair capture-time **semi-fragile watermarking** (e.g., FaceSigns-style provenance) and optional **proactive disruption** (Anti-Forgery / FacePoison for high-risk subjects) with multi-model passive detection.
2. **Evidence-First UX (Explainability + Localization)**
   - Never surface a bare probability score. Return a **pixel/boundary localization map** (TruFor / HiFi_IFDL / Face X-Ray), a **reliability/confidence estimate**, and optionally **artifact-amplified views** (Deepfake Caricatures) for human reviewers.
3. **Human-in-the-Loop Escalation**
   - Route ambiguous or high-stakes media to structured multi-examiner review (crowd/expert fusion) rather than fully automated takedowns.
4. **Hardening the Detection Supply Chain**
   - Audit third-party training datasets against **clean-label backdoors** (PFF), sanitize/re-encode untrusted inputs carefully, and evaluate detectors against OSN compression and adversarial evasion.
5. **Open-World Attribution & Continuous Updates**
   - Combine **architecture-level attribution** (DNA-Det) with **open-world clustering** (CPL / OW-DFA) inside a modular API platform (DeepFake-o-meter pattern) so newly emerging generators are flagged as novel threats rather than silently missed.
6. **Live Interaction Protection**
   - For synchronous video/voice calls, supplement passive detectors with **active challenge-response** (DF-Captcha) or environmental signals (ENF/DeFakePro) where feasible.

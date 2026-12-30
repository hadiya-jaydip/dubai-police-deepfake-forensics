# UAE Government Social Media Portal — Live Deepfake Monitor Proposal

> **Document Scope:** Technical & executive proof-of-concept proposal for real-time deepfake triage across UAE government social media intake portals, citizen reporting channels, and public communications streams.
> **Pilot Status:** The accompanying `/monitor` console is a **Pilot Simulation with Live AI Scoring** — sample batch cards are generated locally for safe demonstration, while every risk score, SHA-256 hash, metadata inspection, Grad-CAM heatmap, 2D FFT spectrum, and latency measurement is executed live by the VeriTrace DF backend.

---

## 1. Executive Summary

Public-facing government social channels and citizen-submission portals face growing exposure to synthetic impersonations, cloned executive voice notes, and manipulated news clips. Conventional manual moderation cannot keep pace during viral spikes, while purely automated takedowns create unacceptable legal, reputational, and false-positive risks.

**VeriTrace DF Portal Monitor** resolves this tension through an **offline-first, sovereign, human-in-the-loop triage architecture**:

- **Multi-modal live screening:** Combines visual ensembles (`ViT` + `Swin`), audio anti-spoofing (`AASIST-L` + `Wav2Vec2`), container/provenance checks (`C2PA`, `EXIF`, `FFprobe`, `ExifTool`), `2D FFT` spectral inspection, and `Grad-CAM` explainability.
- **Forensic integrity from millisecond zero:** Every incoming asset is hashed with `SHA-256` prior to decoding and tracked through an append-only audit trail.
- **Human authority preserved:** Automated AI scores only route and prioritize posts (`Authentic`, `Manual Review`, `Escalated`). **No content is removed, suppressed, or legally acted upon without named analyst sign-off.**
- **Sovereign deployment ready:** Zero runtime reliance on external cloud AI APIs; deployable on-premises or inside UAE-resident sovereign cloud infrastructure.

---

## 2. Target Production Architecture

The diagram below shows how the current VeriTrace DF pilot engine scales behind an enterprise event-driven gateway to support high-volume social media portals.

```mermaid
flowchart LR
    subgraph Ingress["Portal & Social Ingress"]
        SP["Social Portal Webhook<br/>(X / IG / TikTok / Citizen Portal)"]
        GW["API Gateway<br/>(HMAC-SHA256 + Rate Limit)"]
    end

    subgraph Intake["Integrity & Dedup Layer"]
        SH["SHA-256 Intake Service<br/>& Object Vault Write"]
        CA["Redis Verdict Cache<br/>(Exact SHA-256 + pHash)"]
        MQ["Async Worker Queue<br/>(Redis / Celery Priority Lanes)"]
    end

    subgraph Engine["VeriTrace DF Multi-AI Engine"]
        VIS["Visual Ensemble<br/>(ViT + Swin · Dual-View)"]
        AUD["Audio Ensemble<br/>(AASIST-L + Wav2Vec2)"]
        PRV["Provenance & Spectral<br/>(C2PA / EXIF / 512px 2D FFT)"]
        XAI["Explainability<br/>(Grad-CAM Heatmaps)"]
    end

    subgraph Ops["Triage & Immutable Records"]
        UI["Analyst Triage Console<br/>(Arabic RTL / English LTR)"]
        AU["Immutable Audit Store<br/>(WORM / Object Lock)"]
    end

    SP -->|"Signed Event"| GW
    GW -->|"Validated Payload"| SH
    SH --> CA
    CA -->|"Cache Hit (Sub-50 ms)"| UI
    CA -->|"Cache Miss"| MQ
    MQ --> VIS
    MQ --> AUD
    MQ --> PRV
    VIS --> XAI
    VIS --> UI
    AUD --> UI
    PRV --> UI
    XAI --> UI
    UI -->|"Signed Analyst Action"| AU
    SH -.->|"Intake Custody Record"| AU
```

### Proof-of-Concept to Production Mapping

| Layer | Live Pilot Implementation (`/monitor`) | Production Upgrade |
| --- | --- | --- |
| **Intake & Auth** | `POST /analyze` & `POST /analyze/url` with SSRF checks | HMAC-SHA256 webhook verification, mTLS, token-bucket rate limits |
| **Dedup & Cache** | In-memory SHA-256 LRU cache (`pipeline.py`, max 32 entries) returning `cache_hit` & `elapsed_ms` | Redis cluster indexing exact `SHA-256` and perceptual `pHash` across nodes |
| **Execution** | Synchronous Flask worker; `prewarm_models()` helper for warm in-process weights | Redis/Celery async lanes (Priority: official advisories / high reach) |
| **Visual Models** | `prithivMLmods/Deep-Fake-Detector-v2-Model` (ViT, `0.55`) + `umm-maybe/AI-image-detector` (Swin, `0.45`), `1024px` input cap | GPU/ONNX Runtime FP16/INT8 dynamic batching + versioned model registry |
| **Audio Models** | `clovaai/aasist` (`AASIST-L`, MIT, `85,306` params) + `MelodyMachine/Deepfake-audio-detection-V2` (Wav2Vec2) | Dedicated audio worker pool with VAD-segmented 4.04 s windows |
| **Provenance & FFT** | `FFprobe` / `ExifTool`, C2PA/`trainedAlgorithmicMedia` scan, `512px`-capped 2D FFT (`_MAX_FFT_SIDE = 512`) | Same `512px` 2D FFT + sandboxed FFmpeg decoder container |
| **Triage UI** | Clean light/navy HTML console (`/monitor`, English) | Bilingual Arabic (RTL) / English (LTR) RBAC console with SSO |
| **Audit Storage** | Client-side JSON Audit Log export | Append-only WORM storage with cryptographic hash chaining |

---

## 3. Latency & Scaling Budget

The core engineering challenge for live social portals is handling bursty viral reposts without sacrificing forensic depth. Five optimizations drive the transition from the laptop pilot to **10,000+ posts/hour** (items 1–3 are **already implemented** in the pilot codebase):

1. **Deduplication cache (`SHA-256` live now; `+ pHash` in production):** Viral misinformation often consists of identical or lightly re-compressed reposts. Exact SHA-256 hits in `pipeline.py` skip neural inference entirely and already measure **`3.8 ms`** (`1,113×` faster than uncached warm CPU). Adding perceptual `pHash` extends cache hits to re-encoded social reposts.
2. **Capped `512px` 2D FFT preprocessing *(implemented)*:** Downsampling grayscale luminance inputs to `_MAX_FFT_SIDE = 512` before `np.fft.fft2` prevents CPU/memory spikes on 4K uploads while keeping periodic artifact visibility intact (`67.4 ms` measured on a 1724×3057 image).
3. **Pre-warmed persistent workers & `1024px` visual cap *(implemented)*:** `prewarm_models()` pins ViT + Swin weights in RAM (`HF_HUB_OFFLINE=1`) and caps visual inputs at `_MAX_IMAGE_SIDE = 1024`, eliminating cold-start loading overhead and cutting cold pass latency from `26.7 s` to `15.7 s`.
4. **GPU / ONNX Runtime batching *(production)*:** Exporting ViT, Swin, AASIST-L, and Wav2Vec2 to ONNX/TensorRT FP16 with dynamic batching (`batch=8–16`, `max_wait=25 ms`) raises throughput by an order of magnitude over single-item CPU execution.
5. **Fast-path explainability *(production)*:** Currently `xai_gradcam.py` is the largest warm CPU stage (`~1,047 ms`). Running Grad-CAM eagerly only when `risk >= 0.30` (or on analyst demand) cuts average uncached compute substantially without sacrificing auditability on flagged items.

### Throughput & Latency Envelope

| Deployment Tier | Hardware Profile | Image Latency (p50 / p95) | Est. Video (8 frames + audio) | Sustained Throughput | Notes |
| --- | --- | --- | --- | --- | --- |
| **Laptop Pilot (Measured CPU)** | Single CPU host, warm Flask + LRU cache | **`3.8 ms`** (cache hit) · **`~1.8–1.9 s`** (warm miss)* | 6–15 s CPU | ~1,800+ miss / hr (higher w/ cache) | *1724×3057 benchmark: `metadata 170 ms`, `FFT 67 ms`, `visual 539–657 ms`, `Grad-CAM 1,047 ms` |
| **Single GPU / ONNX Node** *(Projected)* | 1× L4 / A10G (24 GB VRAM), FP16 + `512px` FFT | 120–220 ms / 450 ms | 1.0–2.4 s | ~3,500–5,500 mixed posts/hr | Before cache hit amplification |
| **HA Cluster (10,000+ / hr)** *(Projected)* | 3–4× GPU worker nodes + Redis cache (30–50% hit rate) | < 50 ms (hit) · 180 ms (miss) | 1.2–2.8 s (miss) | **10,000–20,000+ posts/hr** | 2.8 posts/s avg; 10–15 posts/s burst headroom |

> **Engineering Note:** Laptop Pilot timings above are measured directly from the VeriTrace DF backend (before/after optimization benchmarks on `cover.jpg`, 1724×3057) and appear live in `/monitor` per post. Production GPU/ONNX numbers are architectural projections to be formally validated during Phase 2 Shadow Mode.

---

## 4. Security, Privacy & Governance

### 4.1 UAE PDPL Alignment (Federal Decree-Law No. 45 of 2021)
- **Data residency & sovereignty:** All inference, media storage, and audit logs remain strictly inside UAE-hosted infrastructure or air-gapped agency networks. No frames, audio clips, or hashes leave the perimeter for third-party model APIs.
- **Data minimization & retention TTLs:** Raw submitted media is retained only for the configured triage window (e.g., 7–30 days for non-escalated posts, extended only under lawful case hold). Exported audit records store compact cryptographic digests (`SHA-256`), scores, and analyst rationales rather than unnecessary personal payloads.
- **Purpose limitation & access control:** Role-Based Access Control (RBAC) restricts raw media replay to authorized examiners, with every view logged.
- **Subject-rights readiness:** Case-indexed intake IDs allow agencies to trace, export, or purge non-hold personal data in accordance with lawful retention policies.

### 4.2 Mandatory Human-in-the-Loop Rule (No Auto-Censorship)
- Automated verdicts are **decision-support risk indicators**, never final legal determinations.
- Queue thresholds (`< 30%` Authentic · `30%–49%` Manual Review · `>= 50%` Escalated) control **prioritization and routing only**.
- Every status change (`Approve`, `Flag Review`, `Escalate`) records the named analyst ID, UTC timestamp, prior AI score, and disposition note.
- High-impact escalations in Production enforce **dual-custody review** (initial analyst + senior verifier sign-off).

### 4.3 SHA-256 Chain of Custody & Immutable Audit Store
- Source bytes are hashed immediately upon intake **before** image/video decoding.
- Every derived artifact (extracted keyframes, audio PCM segment, Grad-CAM overlay, 2D FFT spectrum, PDF report) binds back to the source `SHA-256`, `intake_id`, software version, and model-weight digest.
- In production, the audit ledger writes to **WORM (Write-Once, Read-Many) object lock storage**, ensuring tamper-evident admissibility for internal oversight or legal escalation.

### 4.4 SSRF & Ingress Hardening
The current pilot backend (`veritrace_df/api/app.py`) already enforces baseline URL-intake safeguards inside `_validate_public_url()` and `_download_url_to_file()`:
- Strict scheme allowlist (`http://` and `https://` only).
- Pre-fetch DNS resolution blocking private, loopback, link-local, multicast, and reserved IP ranges.
- Hard `50 MB` remote download cap, `20 s` socket timeout, and rejection of `text/html` / `application/xhtml+xml` responses.

**Production hardening additions:**
- Pin the validated IP during connection establishment to eliminate DNS-rebinding TOCTOU windows.
- Re-validate every HTTP redirect hop and disable unrestricted outbound internet egress except through an inspecting egress proxy.
- Verify incoming webhook payloads with `HMAC-SHA256` signatures plus replay-window timestamps.
- Decode untrusted video/audio containers inside ephemeral, seccomp-restricted worker sandboxes with no network access.

### 4.5 Model Licensing Gate
Per [07_veritrace_df_architecture.md](07_veritrace_df_architecture.md), production deployments must pass an explicit license audit before shipping weights (for example, `clovaai/aasist` is MIT-licensed and production-clean; research-only or non-commercial weights such as `AASIST3` CC BY-NC-ND 4.0 remain strictly excluded from operational builds).

---

## 5. Evaluation KPIs & Acceptance Gates

| Category | Metric | Pilot / Shadow Target | Production SLA Gate |
| --- | --- | --- | --- |
| **Detection Quality** | ROC-AUC (balanced held-out set, incl. social re-compression) | ≥ 0.90 | ≥ 0.93 |
| **Audio Anti-Spoofing** | EER on clean + codec-degraded & Arabic/dialectal speech | Benchmark baseline | < 3% clean / tracked per dialect |
| **Precision / Harm Control** | False-Escalation Rate (authentic posts routed to `>= 50%`) | Measure & calibrate | < 2% (human-confirmed) |
| **Operational Speed** | p95 API-to-Queue Latency (image, cache miss) | Logged live in `/monitor` | ≤ 500 ms (GPU/ONNX node) |
| **Efficiency** | Cache Hit Ratio (exact `SHA-256` + `pHash`) | Simulated in Shadow | ≥ 30% during viral bursts |
| **Governance** | Audit Completeness (hash + model version + actor + UTC) | 100% | 100% (hard release gate) |
| **Analyst Trust** | Human Override Rate & Disagreement Review Cadence | Logged weekly | Reviewed monthly for drift |

---

## 6. Phased Rollout Roadmap

```mermaid
flowchart LR
    P1["Phase 1: Controlled Pilot<br/>(Weeks 1-6)"] --> P2["Phase 2: Shadow Mode<br/>(Weeks 7-14)"]
    P2 --> P3["Phase 3: Production<br/>(Weeks 15-24)"]
```

| Phase | Timeline | Scope | Key Exit Gate |
| --- | --- | --- | --- |
| **Phase 1 — Controlled Pilot** | Weeks 1–6 | Local/staging demo of `/monitor`; benchmark curated synthetic + authentic UAE-relevant test corpus (incl. WhatsApp/X re-compression); legal & PDPL review | Formal accuracy/latency baseline, license sign-off, executive go/no-go |
| **Phase 2 — Shadow Mode** | Weeks 7–14 | Mirror live portal webhook traffic into staging enclave with **zero user-facing impact**; deploy GPU/ONNX workers, Redis cache, and bilingual Arabic/English triage UX | Sustained 10,000+ posts/hr load test passed, p95 SLA met, < 2% false-escalation calibration |
| **Phase 3 — Production Integration** | Weeks 15–24 | Sovereign UAE HA cluster with WORM audit store, SSO/RBAC, dual-custody escalation workflow, automated drift monitoring, and quarterly red-teaming | Operational readiness review, incident-response playbook live, continuous KPI reporting |

---

## 7. Immediate Next Steps

1. **Stakeholder walkthrough:** Demonstrate live intake, latency measurement, analyst overrides, and JSON audit export using `/monitor` (`Run Sample Portal Batch` + real user-supplied test files).
2. **Dataset & threshold calibration:** Assemble an agency-approved evaluation set (including Arabic voice clips and platform-transcoded video) to tune the `30%` / `50%` triage bands.
3. **Security & legal sign-off:** Confirm PDPL retention TTLs, WORM storage destination, and permissive production model manifest before Phase 2 Shadow Mode begins.

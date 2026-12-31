# Cloud-Only AI Architecture & Cloudflare R2 Model Storage

All **4 blueprint AI models** are stored centrally in **Cloudflare R2** (`veritrace-df-models`, **10 GB/month free tier, \$0 egress fees**) and execute **solely on cloud GPU workers** — never on your local PC.

```mermaid
flowchart LR
    U["User Browser"] --> W["WordPress / Cloudflare Pages\n(veritrace-df.pages.dev)"]
    W --> CFW["Cloudflare Worker Gateway\n(cloudflare_edge/worker.js)"]
    CFW -->|"HTTPS pass-through\n(zero media stored)"| GPU["Cloud GPU Worker\n(Dockerfile.cloud_gpu — RunPod / Modal / HF)"]
    R2["Cloudflare R2 Bucket\n(veritrace-df-models · ~3.94 GB)"] -->|"pull once at boot"| GPU
    GPU -->|"metadata only\n(1 hr TTL)"| DB["Ephemeral SQLite"]
```

## 1. Exact 4-Model Blueprint Storage Budget

| Role | Model ID | HF Weight Size | License |
|---|---|---:|---|
| Images (semantic) | `Bombek1/ai-image-detector-siglip-dinov2` | `2.11 GB` | MIT |
| Images (frequency) | `Reju983/ai-generated-image-detector` | `0.08 MB` *(code-only; FFT delegate)* | Apache-2.0 |
| Video (frames) | `faisalishfaq2005/deepfake-detection-efficientnet-vit` | `82.44 MB` | MIT |
| Audio (speech) | `Speech-Arena-2025/DF_Arena_500M_V_1` | `1.75 GB` | `other` (Non-Commercial) |
| **Total HF Weights** | **4 Blueprint Models** | **`~3.94 GB`** *(fits 10 GB free tier)* | — |

> *Note: When `Bombek1` initializes, it also pulls `google/siglip2-so400m-patch14-384` and `vit_large_patch14_dinov2.lvd142m` backbones on the cloud GPU worker. Cloudflare requires enabling R2 once in the dashboard (payment method on file for overage protection; \$0 while under 10 GB/month).*

## 2. Seed Cloudflare R2 Directly in the Cloud (Zero Local Download)

Run `seed_r2_from_hf.py` inside **Google Colab / Kaggle / RunPod** so your laptop never downloads 4 GB of weights:

```bash
export CLOUDFLARE_ACCOUNT_ID="<YOUR_CLOUDFLARE_ACCOUNT_ID>"
export R2_BUCKET="veritrace-df-models"
export R2_PREFIX="models/v3"
export R2_ACCESS_KEY_ID="<YOUR_R2_ACCESS_KEY_ID>"
export R2_SECRET_ACCESS_KEY="<YOUR_R2_SECRET_ACCESS_KEY>"

pip install huggingface-hub boto3
python -m veritrace_df.storage.seed_r2_from_hf
```

## 3. Launch Cloud GPU Worker Pulling from Cloudflare R2

Build and deploy `veritrace_df/Dockerfile.cloud_gpu` (RunPod / Vast.ai / Lambda / cloud Docker host) with those same 4 R2 environment variables (`CLOUDFLARE_ACCOUNT_ID`, `R2_BUCKET`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`). On boot, `cloud_entrypoint.sh` automatically pulls weights from R2 into `/models/r2_cache` and starts Gunicorn on port `7860`.

Then point your Cloudflare Worker (`cloudflare_edge/worker.js`) `GPU_BACKEND_URL` secret to the cloud GPU worker's HTTPS endpoint.

## 4. Keep Your Local PC 100% Free of AI Execution

Set `VERITRACE_CLOUD_ONLY=1` if you run the lightweight API locally as a router — it disables all local neural model loading and downloads (`engine_mode: "cloud_only_no_local_inference"`).

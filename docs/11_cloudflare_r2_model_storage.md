# Storing VeriTrace DF AI Models in Cloudflare R2

Cloudflare R2 provides S3-compatible object storage with a **10 GB/month free tier** and **$0 egress fees**. All VeriTrace DF model weights fit comfortably inside the free tier:

## 1. Storage Budget

| Group | Models | Size | Fits 10 GB Free Tier? |
|---|---|---:|---|
| **Local / CPU Ensemble (already cached)** | `Organika/sdxl-detector` (347.5 MB), `prithivMLmods/Deep-Fake-Detector-v2-Model` (343.2 MB), `umm-maybe/AI-image-detector` (347.5 MB), `MelodyMachine/Deepfake-audio-detection-V2` (378.3 MB), `clovaai/aasist` (1.7 MB) + diagnostics `CommunityForensics-ViT` (87.3 MB) & `EfficientNet-ViT` (82.4 MB) | **~1.59 GB** | Yes (16% of free tier) |
| **Optional GPU-Worker Models** | `Bombek1/ai-image-detector-siglip-dinov2` (2.11 GB, MIT) + `Speech-Arena-2025/DF_Arena_500M_V_1` (1.75 GB, Non-Commercial) | **~3.85 GB** | Yes (combined **~5.44 GB**, 54% of free tier) |

> **Important Cloudflare requirement:** Even though 10 GB/month storage and all egress are free, **Cloudflare requires a payment method on file** to activate R2 in the dashboard (overage protection). Stay under 10 GB to avoid charges.

## 2. One-Time Cloudflare R2 Setup

1. Open the Cloudflare Dashboard → **R2 Object Storage** → enable R2.
2. Create a bucket named **`veritrace-df-models`** (leave public access **disabled** unless you specifically want browser ONNX downloads from R2).
3. Go to **R2 → Manage R2 API Tokens → Create API Token**:
   - Permission: **Object Read & Write** scoped to `veritrace-df-models`.
   - Copy the **Access Key ID** and **Secret Access Key** (never commit them to GitHub!).

## 3. Upload All Cached Models with One Command

```powershell
pip install boto3
$env:CLOUDFLARE_ACCOUNT_ID = "<YOUR_CLOUDFLARE_ACCOUNT_ID>"
$env:R2_BUCKET             = "veritrace-df-models"
$env:R2_ACCESS_KEY_ID      = "<YOUR_R2_ACCESS_KEY_ID>"
$env:R2_SECRET_ACCESS_KEY  = "<YOUR_R2_SECRET_ACCESS_KEY>"

# Preview inventory & verify total fits under 10 GB
python -m veritrace_df.storage.r2_sync --manifest-only

# Upload all local weights + manifest.json to R2
python -m veritrace_df.storage.r2_sync --upload --sha256
```

## 4. Pull Models onto Any GPU Worker / Cloud Server

```bash
export CLOUDFLARE_ACCOUNT_ID="<YOUR_CLOUDFLARE_ACCOUNT_ID>"
export R2_BUCKET="veritrace-df-models"
export R2_ACCESS_KEY_ID="<YOUR_R2_ACCESS_KEY_ID>"
export R2_SECRET_ACCESS_KEY="<YOUR_R2_SECRET_ACCESS_KEY>"

python -m veritrace_df.storage.r2_sync --download --dest ./models_r2_cache
```

*(For browser ONNX inference directly from R2 instead of Hugging Face CDN, enable CORS `GET` for `https://veritrace-df.pages.dev` and your WordPress domain on the R2 bucket and update the model URLs in the web scanner.)*

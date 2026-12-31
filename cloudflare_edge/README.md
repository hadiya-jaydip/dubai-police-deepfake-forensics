# VeriTrace DF — Cloudflare Edge + WordPress + GPU Backend Deployment

This directory contains the **zero-retention Cloudflare Worker API gateway** (`worker.js`) that sits between:

1. **WordPress** (`*.wpcomstaging.com`, `*.wordpress.com`) — public site / embedded scanner
2. **Cloudflare Pages** (`https://veritrace-df.pages.dev`) — static triage frontend
3. **Cloudflare Worker** (`cloudflare_edge/worker.js`) — CORS + streaming pass-through router (no KV, no D1, no R2, no raw media storage)
4. **Python / GPU Worker Backend** (RunPod, Vast.ai, or Hugging Face Spaces Docker) — runs `ffmpeg` demuxing, face extraction, batch visual/audio deepfake inference, and immediate file deletion

```text
WordPress (*.wpcomstaging.com / *.wordpress.com)
  └─► Cloudflare Pages (https://veritrace-df.pages.dev)
        └─► Cloudflare Worker (worker.js)  [ephemeral streaming proxy, CORS]
              └─► GPU / Python Backend (veritrace_df.api.app:app)
                    ├─► TemporaryDirectory + veritrace_df/data/demux_tmp/
                    ├─► Immediate deletion in finally:
                    └─► Hourly cron: python -m veritrace_df.forensics.cleanup
```

---

## Exposed Gateway Routes

| Route | Methods | Purpose |
| --- | --- | --- |
| `/health` | `GET`, `HEAD` | Backend health & loaded hook status |
| `/api/blueprint/status` | `GET`, `HEAD` | Phase 1 model stack status, `ffmpeg`/`ffprobe`/`yt-dlp` availability, active temp SQLite count + TTL |
| `/analyze` | `POST` | Multipart media upload (`file`) for full forensic analysis |
| `/analyze/url` | `POST` | JSON/form URL analysis (`url`, supports YouTube clip mode) |
| `/api/demux-batch` | `POST` | Multipart video upload (`file`) for `ffmpeg` demux + synced audio chunking + batch inference + raw purge |
| `/api/temp-scans` | `GET`, `DELETE` | List or immediately clear metadata-only ephemeral SQLite records |
| `/api/cleanup` | `POST` | Run safe storage purge on `veritrace_df/data/demux_tmp/` and expired SQLite rows |

Any request sent when `GPU_BACKEND_URL` is unset returns HTTP `503` with a clear JSON message (`"error": "backend_not_configured"`).

---

## Step 1 — Deploy the Python / GPU Worker Backend

Use the repository's existing [`veritrace_df/Dockerfile`](../veritrace_df/Dockerfile) on your chosen GPU host:

### Option A: Hugging Face Spaces (Docker)
1. Create a new Space with SDK **Docker** (CPU basic works for testing; L4/T4 GPU recommended for batch video).
2. Push the repo containing `veritrace_df/` and `third_party/aasist/`.
3. The container exposes port `7860` via `gunicorn --bind 0.0.0.0:${PORT:-7860} --workers 1 --threads 4 --timeout 120 veritrace_df.api.app:app`.
4. Note your HTTPS endpoint: `https://<org>-<space>.hf.space`.

### Option B: RunPod / Vast.ai (GPU Pod)
1. Build and push your Docker image (for CUDA, swap the PyTorch wheel index URL in the Dockerfile to your CUDA wheel, e.g. `cu121`).
2. Expose HTTP port `7860` (e.g. `https://<pod-id>-7860.proxy.runpod.net`).
3. Optional environment variables:
   - `VERITRACE_TEMP_TTL_SEC=3600` (default 1 hour metadata TTL)
   - `HF_HOME=/tmp/hf_cache`

### Schedule the Ephemeral Cleanup Cron
Every upload deletes its temp dir immediately in a `finally:` block. Add an hourly cron job on the GPU host to sweep any crashed/orphaned folders under `veritrace_df/data/demux_tmp/` and expired SQLite rows:

```cron
0 * * * * cd /app && python3 -m veritrace_df.forensics.cleanup --max-age-sec 3600 >> /tmp/veritrace_cleanup.log 2>&1
```

Dry-run check:

```bash
python3 -m veritrace_df.forensics.cleanup --max-age-sec 3600 --dry-run
```

---

## Step 2 — Deploy the Cloudflare Worker (`cf` CLI)

This folder intentionally avoids `wrangler.toml`/`wrangler.jsonc` and follows **`cf` CLI** conventions.

1. From inside `cloudflare_edge/`, deploy `worker.js`:

```bash
cd cloudflare_edge
cf deploy worker.js --name veritrace-df-gateway
```

2. Configure the backend URL (and optional extra origins / backend token) via `cf`:

```bash
cf env set veritrace-df-gateway GPU_BACKEND_URL "https://<your-backend-host>"
# Optional: comma-separated extra exact HTTPS origins
# cf env set veritrace-df-gateway ALLOWED_ORIGINS "https://forensics.example.com"
# Optional: shared key forwarded as X-VeriTrace-Key
# cf secret put veritrace-df-gateway BACKEND_API_KEY
```

*(If your `cf` version uses a slightly different flag name for env/secrets, run `cf deploy --help` / `cf env --help` or set `GPU_BACKEND_URL` in the Cloudflare Dashboard under Workers & Pages -> `veritrace-df-gateway` -> Settings -> Variables and Secrets.)*

3. Verify the Worker URL (e.g. `https://veritrace-df-gateway.<your-subdomain>.workers.dev`):

```bash
curl -sS https://veritrace-df-gateway.<your-subdomain>.workers.dev/health
curl -sS https://veritrace-df-gateway.<your-subdomain>.workers.dev/api/blueprint/status
```

Before `GPU_BACKEND_URL` is set, both return a structured `503` JSON error with `"error": "backend_not_configured"`.

---

## Step 3 — Connect Cloudflare Pages (`https://veritrace-df.pages.dev`)

Point your Pages frontend's API base URL to your deployed Worker URL:

```js
const VERITRACE_API_BASE = "https://veritrace-df-gateway.<your-subdomain>.workers.dev";
```

Because `https://veritrace-df.pages.dev` is in `EXACT_ALLOWED_ORIGINS` inside `worker.js`, browser requests and CORS preflights (`OPTIONS`) succeed automatically with `Access-Control-Allow-Origin: https://veritrace-df.pages.dev`.

---

## Step 4 — Connect WordPress (`*.wpcomstaging.com` / `*.wordpress.com`)

`worker.js` already allowlists HTTPS origins matching `*.wpcomstaging.com` and `*.wordpress.com`.

Embed the Cloudflare Pages app inside a WordPress **Custom HTML** block (or call the Worker directly from your WordPress frontend):

```html
<iframe
  src="https://veritrace-df.pages.dev"
  title="VeriTrace DF Forensic Scanner"
  style="width:100%;min-height:760px;border:0;border-radius:12px;"
  loading="lazy"
  referrerpolicy="strict-origin-when-cross-origin">
</iframe>
```

If you move WordPress to a custom domain later (for example `https://veritrace.example.com`), add it to `ALLOWED_ORIGINS` without editing code.

---

## Quick Verification Commands

```bash
# 1. Blueprint readiness (models, ffmpeg/ffprobe/yt-dlp, temp SQLite TTL)
curl -sS "$WORKER_URL/api/blueprint/status"

# 2. Demux + batch video scan (raw upload & temp dirs purged immediately)
curl -sS -X POST -F "file=@sample.mp4" "$WORKER_URL/api/demux-batch"

# 3. Inspect ephemeral metadata-only scan log
curl -sS "$WORKER_URL/api/temp-scans"

# 4. Trigger safe cleanup sweep (demux_tmp/ + expired SQLite rows)
curl -sS -X POST "$WORKER_URL/api/cleanup"
```

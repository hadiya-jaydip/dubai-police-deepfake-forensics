#!/usr/bin/env sh
set -eu

CACHE_DIR="${R2_CACHE_DIR:-/models/r2_cache}"
mkdir -p "$CACHE_DIR"

# Pull all 4 blueprint model weights from Cloudflare R2 when credentials are provided
if [ -n "${CLOUDFLARE_ACCOUNT_ID:-}" ] && [ -n "${R2_ACCESS_KEY_ID:-}" ] && [ -n "${R2_SECRET_ACCESS_KEY:-}" ]; then
  if [ ! -f "$CACHE_DIR/manifest.json" ]; then
    echo "[VeriTrace DF] Pulling model weights from Cloudflare R2 bucket '${R2_BUCKET:-veritrace-df-models}'..."
    python -m veritrace_df.storage.r2_sync \
      --download \
      --bucket "${R2_BUCKET:-veritrace-df-models}" \
      --prefix "${R2_PREFIX:-models/v3}" \
      --dest "$CACHE_DIR"
  else
    echo "[VeriTrace DF] Model cache manifest found at $CACHE_DIR/manifest.json — skipping R2 pull."
  fi
else
  echo "[VeriTrace DF] R2 credentials not set — starting with whatever weights are mounted in $CACHE_DIR."
fi

echo "[VeriTrace DF] Starting Gunicorn cloud GPU worker on port ${PORT:-7860}..."
exec gunicorn \
  --bind "0.0.0.0:${PORT:-7860}" \
  --workers 1 \
  --threads 4 \
  --timeout 180 \
  veritrace_df.api.app:app

"""Cloud-to-Cloud seeder: download the 4 blueprint models in the cloud and upload to Cloudflare R2.

Run this on a cloud notebook or GPU VM (Google Colab, Kaggle, RunPod) so your
local PC never downloads or stores multi-GB model weights.

Required env vars:
  CLOUDFLARE_ACCOUNT_ID
  R2_BUCKET               (default: veritrace-df-models)
  R2_ACCESS_KEY_ID
  R2_SECRET_ACCESS_KEY

Optional:
  R2_PREFIX               (default: models/v3)
  SEED_INCLUDE_NON_COMMERCIAL=1   (required to confirm uploading DF_Arena_500M_V_1)

Usage:
  pip install huggingface-hub boto3
  python -m veritrace_df.storage.seed_r2_from_hf
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Dict, List

BLUEPRINT_REPOS: List[Dict[str, object]] = [
    {
        "id": "Bombek1/ai-image-detector-siglip-dinov2",
        "modality": "image_semantic",
        "license": "MIT",
        "commercial_use": True,
        "allow_patterns": ["README.md", "config.json", "model.py", "pytorch_model.pt"],
    },
    {
        "id": "Reju983/ai-generated-image-detector",
        "modality": "image_frequency_code_only",
        "license": "Apache-2.0",
        "commercial_use": True,
        "allow_patterns": ["README.md", "detector_config.json", "inference.py"],
    },
    {
        "id": "faisalishfaq2005/deepfake-detection-efficientnet-vit",
        "modality": "video_frames",
        "license": "MIT",
        "commercial_use": True,
        "allow_patterns": ["README.md", "config.json", "model.py", "inference.py", "model.safetensors"],
    },
    {
        "id": "Speech-Arena-2025/DF_Arena_500M_V_1",
        "modality": "audio_non_commercial",
        "license": "other (Non-Commercial)",
        "commercial_use": False,
        "allow_patterns": [
            "README.md",
            "LICENSE.txt",
            "config.json",
            "preprocessor_config.json",
            "*.py",
            "pytorch_model.bin",
        ],
    },
]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    import boto3
    from huggingface_hub import snapshot_download

    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    bucket = os.environ.get("R2_BUCKET", "veritrace-df-models").strip()
    prefix = os.environ.get("R2_PREFIX", "models/v3").strip().strip("/")
    access_key = os.environ.get("R2_ACCESS_KEY_ID", "").strip()
    secret_key = os.environ.get("R2_SECRET_ACCESS_KEY", "").strip()
    include_nc = os.environ.get("SEED_INCLUDE_NON_COMMERCIAL", "1") == "1"

    if not (account_id and access_key and secret_key):
        raise SystemExit(
            "Set CLOUDFLARE_ACCOUNT_ID, R2_ACCESS_KEY_ID, and R2_SECRET_ACCESS_KEY first."
        )

    client = boto3.client(
        "s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name="auto",
    )

    manifest_models: List[Dict[str, object]] = []
    total_bytes = 0

    with tempfile.TemporaryDirectory(prefix="vt_r2_seed_") as tmp_dir:
        tmp_root = Path(tmp_dir)
        for spec in BLUEPRINT_REPOS:
            if not spec["commercial_use"] and not include_nc:
                print(f"SKIP non-commercial model {spec['id']} (set SEED_INCLUDE_NON_COMMERCIAL=1 to include)")
                continue
            repo_id = str(spec["id"])
            slug = repo_id.replace("/", "--")
            local_dir = tmp_root / slug
            print(f"DOWNLOADING {repo_id} (cloud scratch)...")
            snapshot_download(
                repo_id=repo_id,
                local_dir=str(local_dir),
                allow_patterns=list(spec["allow_patterns"]),  # type: ignore[arg-type]
            )

            files_meta: List[Dict[str, object]] = []
            repo_bytes = 0
            for f in sorted(local_dir.rglob("*")):
                if not f.is_file() or ".cache" in f.parts:
                    continue
                rel = f.relative_to(local_dir).as_posix()
                suffix = f"hf/{slug}/{rel}"
                key = f"{prefix}/{suffix}"
                sz = f.stat().st_size
                sha = _sha256_file(f)
                print(f"UPLOADING s3://{bucket}/{key} ({sz / 1e6:.2f} MB)...")
                client.upload_file(str(f), bucket, key)
                repo_bytes += sz
                total_bytes += sz
                files_meta.append({"filename": rel, "object_suffix": suffix, "size_bytes": sz, "sha256": sha})

            manifest_models.append(
                {
                    "id": repo_id,
                    "modality": spec["modality"],
                    "license": spec["license"],
                    "commercial_use": spec["commercial_use"],
                    "total_mb": round(repo_bytes / 1_000_000, 2),
                    "files": files_meta,
                }
            )

        manifest = {
            "schema": "veritrace-df-r2-manifest/v3-blueprint-cloud",
            "free_tier_limit_gb": 10.0,
            "total_models": len(manifest_models),
            "total_mb": round(total_bytes / 1_000_000, 2),
            "fits_r2_free_tier": (total_bytes / 1_000_000_000) < 10.0,
            "models": manifest_models,
        }
        manifest_path = tmp_root / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        client.upload_file(str(manifest_path), bucket, f"{prefix}/manifest.json")
        print(f"DONE: uploaded {len(manifest_models)} models ({total_bytes / 1e9:.2f} GB) to s3://{bucket}/{prefix}/")


if __name__ == "__main__":
    main()

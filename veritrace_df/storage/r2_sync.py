"""Upload, manifest, and download VeriTrace DF AI models with Cloudflare R2.

Cloudflare R2 provides S3-compatible object storage with a 10 GB/month free tier
and $0 egress fees, making it ideal for hosting all model weights centrally so
RunPod/Vast/Hugging Face GPU workers and local nodes pull weights fast without
hitting Hugging Face rate limits.

Required environment variables for --upload / --download:
  CLOUDFLARE_ACCOUNT_ID   Your Cloudflare account ID
  R2_BUCKET               Target R2 bucket name (e.g. veritrace-df-models)
  R2_ACCESS_KEY_ID        R2 S3 API token Access Key ID (Object Read & Write)
  R2_SECRET_ACCESS_KEY    R2 S3 API token Secret Access Key

Optional:
  R2_PREFIX               Key prefix inside the bucket (default: models/v2)

Usage:
  # 1. Inspect local weights & generate SHA-256 manifest (no credentials needed)
  python -m veritrace_df.storage.r2_sync --manifest-only

  # 2. Upload all locally cached models to Cloudflare R2
  python -m veritrace_df.storage.r2_sync --upload --bucket veritrace-df-models

  # 3. Download models from Cloudflare R2 onto a fresh GPU worker
  python -m veritrace_df.storage.r2_sync --download --bucket veritrace-df-models --dest ./models_cache
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[2]
AASIST_WEIGHTS_DIR = PROJECT_ROOT / "third_party" / "aasist" / "models" / "weights"
DEFAULT_MANIFEST_PATH = PROJECT_ROOT / "veritrace_df" / "data" / "r2_model_manifest.json"
DEFAULT_HF_HUB = Path.home() / ".cache" / "huggingface" / "hub"

# Commercial-safe & audited models included in the R2 inventory
TRACKED_HF_REPOS: Tuple[Tuple[str, str, str], ...] = (
    ("Organika/sdxl-detector", "visual", "mit"),
    ("prithivMLmods/Deep-Fake-Detector-v2-Model", "visual", "apache-2.0"),
    ("umm-maybe/AI-image-detector", "visual", "apache-2.0"),
    ("MelodyMachine/Deepfake-audio-detection-V2", "audio", "apache-2.0"),
    ("buildborderless/CommunityForensics-DeepfakeDet-ViT", "visual_diagnostic", "mit"),
    ("faisalishfaq2005/deepfake-detection-efficientnet-vit", "visual_diagnostic", "mit"),
)


def _sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _collect_hf_repo_files(hf_hub: Path, repo_id: str) -> List[Tuple[str, Path]]:
    """Collect the newest snapshot copy of each file across revisions for repo_id."""
    folder = hf_hub / f"models--{repo_id.replace('/', '--')}"
    snap_root = folder / "snapshots"
    if not snap_root.is_dir():
        return []
    revisions = sorted(
        (p for p in snap_root.iterdir() if p.is_dir()),
        key=lambda p: p.stat().st_mtime,
    )
    selected: Dict[str, Path] = {}
    for rev in revisions:
        for f in rev.rglob("*"):
            if f.is_file():
                rel = f.relative_to(rev).as_posix()
                selected[rel] = f
    return sorted(selected.items())


def discover_local_models(hf_hub: Path = DEFAULT_HF_HUB, include_hashes: bool = False) -> Dict[str, object]:
    """Build a JSON-serializable inventory of locally cached model files."""
    entries: List[Dict[str, object]] = []
    total_bytes = 0

    for repo_id, modality, license_id in TRACKED_HF_REPOS:
        files = _collect_hf_repo_files(hf_hub, repo_id)
        if not files:
            continue
        repo_bytes = 0
        repo_files: List[Dict[str, object]] = []
        slug = repo_id.replace("/", "--")
        for rel, full_path in files:
            sz = full_path.stat().st_size
            repo_bytes += sz
            item: Dict[str, object] = {
                "filename": rel,
                "object_suffix": f"hf/{slug}/{rel}",
                "size_bytes": sz,
            }
            if include_hashes:
                item["sha256"] = _sha256_file(full_path)
            repo_files.append(item)
        total_bytes += repo_bytes
        entries.append(
            {
                "id": repo_id,
                "modality": modality,
                "license": license_id,
                "source": "huggingface_cache",
                "total_mb": round(repo_bytes / 1_000_000, 2),
                "files": repo_files,
            }
        )

    # Local MIT-licensed AASIST weights (clovaai/aasist)
    if AASIST_WEIGHTS_DIR.is_dir():
        aasist_files: List[Dict[str, object]] = []
        aasist_bytes = 0
        for fname in ("AASIST-L.pth", "AASIST.pth"):
            fpath = AASIST_WEIGHTS_DIR / fname
            if fpath.is_file():
                sz = fpath.stat().st_size
                aasist_bytes += sz
                item = {
                    "filename": fname,
                    "object_suffix": f"aasist/{fname}",
                    "size_bytes": sz,
                }
                if include_hashes:
                    item["sha256"] = _sha256_file(fpath)
                aasist_files.append(item)
        if aasist_files:
            total_bytes += aasist_bytes
            entries.append(
                {
                    "id": "clovaai/aasist",
                    "modality": "audio",
                    "license": "MIT",
                    "source": "local_third_party",
                    "total_mb": round(aasist_bytes / 1_000_000, 2),
                    "files": aasist_files,
                }
            )

    return {
        "schema": "veritrace-df-r2-manifest/v1",
        "free_tier_limit_gb": 10.0,
        "total_models": len(entries),
        "total_mb": round(total_bytes / 1_000_000, 2),
        "fits_r2_free_tier": (total_bytes / 1_000_000_000) < 10.0,
        "models": entries,
    }


def _resolve_local_path(hf_hub: Path, model_entry: Dict[str, object], file_entry: Dict[str, object]) -> Optional[Path]:
    source = model_entry.get("source")
    if source == "local_third_party":
        p = AASIST_WEIGHTS_DIR / str(file_entry["filename"])
        return p if p.is_file() else None
    repo_id = str(model_entry["id"])
    files = dict(_collect_hf_repo_files(hf_hub, repo_id))
    return files.get(str(file_entry["filename"]))


def _create_r2_client(account_id: str, access_key: str, secret_key: str):
    try:
        import boto3
    except ImportError as exc:
        raise SystemExit("Install boto3 first: pip install boto3") from exc

    endpoint = f"https://{account_id}.r2.cloudflarestorage.com"
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name="auto",
    )


def upload_to_r2(
    bucket: str,
    prefix: str,
    manifest: Dict[str, object],
    hf_hub: Path = DEFAULT_HF_HUB,
    manifest_out: Path = DEFAULT_MANIFEST_PATH,
) -> Dict[str, object]:
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    access_key = os.environ.get("R2_ACCESS_KEY_ID", "").strip()
    secret_key = os.environ.get("R2_SECRET_ACCESS_KEY", "").strip()
    if not (account_id and access_key and secret_key):
        raise SystemExit(
            "Missing R2 credentials. Set CLOUDFLARE_ACCOUNT_ID, R2_ACCESS_KEY_ID, and R2_SECRET_ACCESS_KEY."
        )

    client = _create_r2_client(account_id, access_key, secret_key)
    norm_prefix = prefix.strip("/")
    uploaded = 0
    bytes_sent = 0

    for model_entry in manifest["models"]:  # type: ignore[index]
        for file_entry in model_entry["files"]:
            local_path = _resolve_local_path(hf_hub, model_entry, file_entry)
            if local_path is None:
                continue
            key = f"{norm_prefix}/{file_entry['object_suffix']}"
            client.upload_file(str(local_path), bucket, key)
            uploaded += 1
            bytes_sent += local_path.stat().st_size
            print(f"UPLOADED s3://{bucket}/{key} ({local_path.stat().st_size / 1e6:.2f} MB)")

    manifest_out.parent.mkdir(parents=True, exist_ok=True)
    manifest_out.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest_key = f"{norm_prefix}/manifest.json"
    client.upload_file(str(manifest_out), bucket, manifest_key)
    print(f"UPLOADED s3://{bucket}/{manifest_key}")
    return {"bucket": bucket, "prefix": norm_prefix, "files_uploaded": uploaded, "mb_uploaded": round(bytes_sent / 1_000_000, 2)}


def download_from_r2(bucket: str, prefix: str, dest: Path) -> Dict[str, object]:
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    access_key = os.environ.get("R2_ACCESS_KEY_ID", "").strip()
    secret_key = os.environ.get("R2_SECRET_ACCESS_KEY", "").strip()
    if not (account_id and access_key and secret_key):
        raise SystemExit(
            "Missing R2 credentials. Set CLOUDFLARE_ACCOUNT_ID, R2_ACCESS_KEY_ID, and R2_SECRET_ACCESS_KEY."
        )

    client = _create_r2_client(account_id, access_key, secret_key)
    norm_prefix = prefix.strip("/")
    dest.mkdir(parents=True, exist_ok=True)
    manifest_file = dest / "manifest.json"
    client.download_file(bucket, f"{norm_prefix}/manifest.json", str(manifest_file))
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))

    downloaded = 0
    for model_entry in manifest.get("models", []):
        for file_entry in model_entry.get("files", []):
            suffix = str(file_entry["object_suffix"])
            target = dest / suffix
            target.parent.mkdir(parents=True, exist_ok=True)
            key = f"{norm_prefix}/{suffix}"
            client.download_file(bucket, key, str(target))
            downloaded += 1
            print(f"DOWNLOADED {target}")

    return {"bucket": bucket, "prefix": norm_prefix, "files_downloaded": downloaded, "dest": str(dest)}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="VeriTrace DF Cloudflare R2 model weight sync")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--manifest-only", action="store_true", help="Inspect local cache and print manifest JSON")
    mode.add_argument("--upload", action="store_true", help="Upload locally cached models to Cloudflare R2")
    mode.add_argument("--download", action="store_true", help="Download models from Cloudflare R2")
    p.add_argument("--bucket", default=os.environ.get("R2_BUCKET", "veritrace-df-models"))
    p.add_argument("--prefix", default=os.environ.get("R2_PREFIX", "models/v2"))
    p.add_argument("--dest", type=Path, default=Path("models_r2_cache"))
    p.add_argument("--sha256", action="store_true", help="Compute SHA-256 checksums for every weight file")
    p.add_argument("--out", type=Path, default=DEFAULT_MANIFEST_PATH)
    return p.parse_args()


def main() -> None:
    args = parse_args()
    if args.download:
        result = download_from_r2(args.bucket, args.prefix, args.dest)
        print(json.dumps(result, indent=2))
        return

    manifest = discover_local_models(include_hashes=args.sha256)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    if args.manifest_only:
        print(json.dumps(manifest, indent=2))
        return

    result = upload_to_r2(args.bucket, args.prefix, manifest, manifest_out=args.out)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

"""Registry of upstream repositories and combined pipeline builder."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..forensics.pipeline import VeriTracePipeline
from .primary_blueprint import analyze_audio_blueprint, analyze_visual_blueprint
from .xai_gradcam import generate_xai

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_THIRD_PARTY_DIR = PROJECT_ROOT / "third_party"

UPSTREAM_CATALOG: List[Dict[str, str]] = [
    {
        "name": "clovaai/aasist",
        "dir_name": "aasist",
        "url": "https://github.com/clovaai/aasist.git",
        "modality": "audio",
        "role": "Primary audio anti-spoofing detector hook (AASIST-L, 85,306 params)",
        "license_note": "MIT License — safe for commercial and research integration.",
    },
    {
        "name": "mapooon/SelfBlendedImages",
        "dir_name": "SelfBlendedImages",
        "url": "https://github.com/mapooon/SelfBlendedImages.git",
        "modality": "visual",
        "role": "Cross-dataset face-swap generalization hook (SBI)",
        "license_note": "Research use; verify upstream repository LICENSE before redistribution.",
    },
    {
        "name": "SCLBD/DeepfakeBench",
        "dir_name": "DeepfakeBench",
        "url": "https://github.com/SCLBD/DeepfakeBench.git",
        "modality": "visual",
        "role": "Unified benchmark & multi-detector visual suite (F3-Net / SRM / Xception)",
        "license_note": "Research benchmark; verify individual detector & dataset licenses upstream.",
    },
    {
        "name": "mtuciru/AASIST3",
        "dir_name": "AASIST3",
        "url": "https://github.com/mtuciru/AASIST3.git",
        "modality": "audio",
        "role": "Reference research audio anti-spoofing architecture (optional, non-bundled)",
        "license_note": "CC BY-NC-ND 4.0 — non-commercial, no derivatives; do not redistribute.",
    },
    {
        "name": "rahulshendre/Deepfake_detector",
        "dir_name": "Deepfake_detector",
        "url": "https://github.com/rahulshendre/Deepfake_detector.git",
        "modality": "visual",
        "role": "Reference CNN/RNN video deepfake classification workflow",
        "license_note": "Verify upstream repository LICENSE before redistribution.",
    },
    {
        "name": "vikrampande7/deepfake-detection",
        "dir_name": "deepfake-detection",
        "url": "https://github.com/vikrampande7/deepfake-detection.git",
        "modality": "xai",
        "role": "Explainability / Grad-CAM visual attribution reference",
        "license_note": "Verify upstream repository LICENSE before redistribution.",
    },
    {
        "name": "selimsef/dfdc_deepfake_challenge",
        "dir_name": "dfdc_deepfake_challenge",
        "url": "https://github.com/selimsef/dfdc_deepfake_challenge.git",
        "modality": "visual",
        "role": "DFDC 1st-place video ensemble baseline reference (EfficientNet-B7)",
        "license_note": "Verify upstream repository LICENSE before redistribution.",
    },
    {
        "name": "Daisy-Zhang/Awesome-Deepfakes-Detection",
        "dir_name": "Awesome-Deepfakes-Detection",
        "url": "https://github.com/Daisy-Zhang/Awesome-Deepfakes-Detection.git",
        "modality": "research",
        "role": "Literature survey & benchmark dataset catalog",
        "license_note": "Curated academic index; follow linked paper/dataset terms.",
    },
]


def _load_manifest(manifest_path: Path) -> Dict[str, Dict[str, Any]]:
    """Read third_party/MANIFEST.json if present and index entries by name."""
    if not manifest_path.is_file():
        return {}
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}

    entries: List[Any] = []
    if isinstance(raw, list):
        entries = raw
    elif isinstance(raw, dict):
        repos = raw.get("repositories") or raw.get("repos")
        if isinstance(repos, list):
            entries = repos
        elif isinstance(repos, dict):
            entries = [{"name": k, **v} if isinstance(v, dict) else {"name": k} for k, v in repos.items()]

    indexed: Dict[str, Dict[str, Any]] = {}
    for item in entries:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        if isinstance(name, str) and name:
            indexed[name] = item
    return indexed


def list_upstream_repos(third_party_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Return structured status for all 8 upstream repos with modality & license caveats."""
    base_dir = Path(third_party_dir).resolve() if third_party_dir else DEFAULT_THIRD_PARTY_DIR
    manifest_path = base_dir / "MANIFEST.json"
    manifest_by_name = _load_manifest(manifest_path)

    results: List[Dict[str, Any]] = []
    for entry in UPSTREAM_CATALOG:
        repo_dir = base_dir / entry["dir_name"]
        manifest_item = manifest_by_name.get(entry["name"], {})
        dir_exists = repo_dir.is_dir()

        manifest_license = manifest_item.get("license_note")
        license_note = (
            f"{manifest_license} | {entry['license_note']}"
            if isinstance(manifest_license, str)
            and manifest_license
            and manifest_license not in entry["license_note"]
            else entry["license_note"]
        )

        results.append(
            {
                "name": entry["name"],
                "url": manifest_item.get("url") or entry["url"],
                "local_path": str(repo_dir),
                "modality": entry["modality"],
                "role": entry["role"],
                "present": dir_exists,
                "manifest_present": bool(manifest_item),
                "commit": manifest_item.get("commit"),
                "license_note": license_note,
                "error": manifest_item.get("error"),
            }
        )

    return results


def build_combined_pipeline() -> VeriTracePipeline:
    """Return a VeriTracePipeline wired to the primary 4-model blueprint stack."""
    return VeriTracePipeline(
        visual_hook=analyze_visual_blueprint,
        audio_hook=analyze_audio_blueprint,
        xai_hook=generate_xai,
    )

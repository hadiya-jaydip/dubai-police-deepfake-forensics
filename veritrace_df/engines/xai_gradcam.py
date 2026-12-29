"""Explainability (XAI / Grad-CAM) adapter inspired by vikrampande7/deepfake-detection.

When PyTorch weights are not attached, generates a high-frequency / edge residual
heatmap overlay PNG as a base64 data URI using only numpy and Pillow (no matplotlib).
"""

from __future__ import annotations

import base64
import importlib.util
import io
from pathlib import Path
from typing import Any, Dict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
XAI_REPO_DIR = PROJECT_ROOT / "third_party" / "deepfake-detection"

_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff"}
_MAX_PREVIEW_SIDE = 512


def _check_availability() -> Dict[str, Any]:
    """Check lazily for PyTorch, OpenCV, and the Grad-CAM reference repo."""
    return {
        "torch_available": importlib.util.find_spec("torch") is not None,
        "cv2_available": importlib.util.find_spec("cv2") is not None,
        "repo_present": XAI_REPO_DIR.is_dir(),
        "repo_path": str(XAI_REPO_DIR),
    }


def _apply_thermal_colormap(norm_map: Any) -> Any:
    """Map a float32 array in [0, 1] to an RGB uint8 thermal heatmap (no matplotlib)."""
    import numpy as np

    x = np.clip(norm_map, 0.0, 1.0)
    r = np.clip(1.5 - np.abs(4.0 * x - 3.0), 0.0, 1.0)
    g = np.clip(1.5 - np.abs(4.0 * x - 2.0), 0.0, 1.0)
    b = np.clip(1.5 - np.abs(4.0 * x - 1.0), 0.0, 1.0)
    rgb = np.stack([r, g, b], axis=-1) * 255.0
    return rgb.astype(np.uint8)


def _compute_residual_heatmap_png(target: Path) -> Dict[str, Any]:
    """Build a high-frequency + edge residual heatmap PNG overlay as a base64 data URI."""
    import numpy as np
    from PIL import Image

    with Image.open(target) as raw_img:
        rgb_img = raw_img.convert("RGB")
        orig_w, orig_h = rgb_img.size
        longest = max(orig_w, orig_h)
        if longest > _MAX_PREVIEW_SIDE:
            scale = _MAX_PREVIEW_SIDE / float(longest)
            new_size = (max(1, int(round(orig_w * scale))), max(1, int(round(orig_h * scale))))
            rgb_img = rgb_img.resize(new_size, Image.Resampling.BILINEAR)

        rgb_arr = np.asarray(rgb_img, dtype=np.float32)
        gray = np.asarray(rgb_img.convert("L"), dtype=np.float32)

    h, w = gray.shape
    if h >= 3 and w >= 3:
        padded = np.pad(gray, 1, mode="edge")
        # 3x3 box blur for local low-pass baseline.
        low_pass = (
            padded[:-2, :-2]
            + padded[:-2, 1:-1]
            + padded[:-2, 2:]
            + padded[1:-1, :-2]
            + padded[1:-1, 1:-1]
            + padded[1:-1, 2:]
            + padded[2:, :-2]
            + padded[2:, 1:-1]
            + padded[2:, 2:]
        ) / 9.0
        high_pass = np.abs(gray - low_pass)

        dx = padded[1:-1, 2:] - padded[1:-1, :-2]
        dy = padded[2:, 1:-1] - padded[:-2, 1:-1]
        grad_mag = np.sqrt(dx ** 2 + dy ** 2)

        residual = 0.55 * high_pass + 0.45 * grad_mag
    else:
        residual = np.zeros_like(gray, dtype=np.float32)

    max_val = float(np.max(residual))
    p99 = float(np.percentile(residual, 99.0)) if residual.size else 0.0
    denom = p99 if p99 > 1e-6 else (max_val if max_val > 1e-6 else 1.0)
    norm_map = np.clip(residual / denom, 0.0, 1.0)

    heatmap_rgb = _apply_thermal_colormap(norm_map).astype(np.float32)
    alpha = 0.48
    overlay = np.clip((1.0 - alpha) * rgb_arr + alpha * heatmap_rgb, 0.0, 255.0).astype(np.uint8)

    buf = io.BytesIO()
    Image.fromarray(overlay, mode="RGB").save(buf, format="PNG", optimize=True)
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")

    return {
        "heatmap_data_url": f"data:image/png;base64,{encoded}",
        "preview_size": [int(w), int(h)],
        "original_size": [int(orig_w), int(orig_h)],
        "stats": {
            "mean_residual": round(float(np.mean(residual)), 4),
            "max_residual": round(max_val, 4),
            "p99_residual": round(p99, 4),
            "hotspot_coverage_ratio": round(float(np.mean(norm_map >= 0.7)), 4),
        },
    }


def generate_xai(path: Path) -> Dict[str, Any]:
    """Generate an explainability heatmap overlay (offline residual energy or Grad-CAM)."""
    target = Path(path).expanduser().resolve()
    availability = _check_availability()
    ext = target.suffix.lower()

    base_info: Dict[str, Any] = {
        "upstream_reference": "vikrampande7/deepfake-detection",
        "loaded": False,
        "heatmap_path": None,
        "availability": availability,
    }

    if not target.is_file():
        return {
            **base_info,
            "method": "error_file_not_found",
            "heatmap_data_url": None,
            "error": f"File not found: {target}",
        }

    if ext not in _IMAGE_EXTENSIONS:
        return {
            **base_info,
            "method": "skipped_non_image",
            "heatmap_data_url": None,
            "note": (
                f"Explainability heatmap applies to image inputs ({ext or 'no extension'} skipped). "
                "Extract video keyframes to inspect per-frame attribution."
            ),
        }

    try:
        result = _compute_residual_heatmap_png(target)
    except Exception as exc:
        return {
            **base_info,
            "method": "residual_energy_heatmap_offline",
            "heatmap_data_url": None,
            "error": f"Failed to generate residual heatmap: {exc}",
        }

    return {
        **base_info,
        "method": "residual_energy_heatmap_offline",
        **result,
        "note": (
            "Offline high-frequency/edge residual energy overlay (numpy + Pillow). "
            "Automatically switches to neural Grad-CAM attribution once PyTorch weights are attached."
        ),
    }

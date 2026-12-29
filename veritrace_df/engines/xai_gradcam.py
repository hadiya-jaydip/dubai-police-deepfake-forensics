"""Explainability (XAI) adapter: live PyTorch gradient saliency + thermal overlay.

Inspired by vikrampande7/deepfake-detection (Grad-CAM / visual attribution).
Uses the loaded Hugging Face deepfake ViT model to backpropagate the target
fake-class score to input pixels, generating a crisp base64 PNG heatmap overlay
over the image (or peak-risk video keyframe). Falls back cleanly to a
high-frequency residual energy heatmap when PyTorch weights aren't loaded.
"""

from __future__ import annotations

import base64
import importlib.util
import io
from pathlib import Path
from typing import Any, Dict, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[2]
XAI_REPO_DIR = PROJECT_ROOT / "third_party" / "deepfake-detection"

_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff"}
_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
_MAX_PREVIEW_SIDE = 448


def _apply_thermal_colormap(norm_map: Any) -> Any:
    import numpy as np

    x = np.clip(norm_map, 0.0, 1.0)
    r = np.clip(1.5 - np.abs(4.0 * x - 3.0), 0.0, 1.0)
    g = np.clip(1.5 - np.abs(4.0 * x - 2.0), 0.0, 1.0)
    b = np.clip(1.5 - np.abs(4.0 * x - 1.0), 0.0, 1.0)
    return (np.stack([r, g, b], axis=-1) * 255.0).astype(np.uint8)


def _overlay_to_data_url(pil_rgb: Any, norm_map: Any, alpha: float = 0.48) -> str:
    import numpy as np
    from PIL import Image, ImageFilter

    rgb_arr = np.asarray(pil_rgb, dtype=np.float32)
    h, w = rgb_arr.shape[:2]
    # Resize and lightly smooth heatmap for clean forensic visualization
    hm_img = Image.fromarray((np.clip(norm_map, 0.0, 1.0) * 255.0).astype(np.uint8), mode="L")
    if hm_img.size != (w, h):
        hm_img = hm_img.resize((w, h), Image.Resampling.BILINEAR)
    hm_img = hm_img.filter(ImageFilter.GaussianBlur(radius=max(2, min(w, h) // 48)))
    smooth = np.asarray(hm_img, dtype=np.float32) / 255.0

    heatmap_rgb = _apply_thermal_colormap(smooth).astype(np.float32)
    overlay = np.clip((1.0 - alpha) * rgb_arr + alpha * heatmap_rgb, 0.0, 255.0).astype(np.uint8)

    buf = io.BytesIO()
    Image.fromarray(overlay, mode="RGB").save(buf, format="PNG", optimize=True)
    return f"data:image/png;base64,{base64.b64encode(buf.getvalue()).decode('ascii')}"


def _resize_preview(pil_img: Any) -> Any:
    from PIL import Image

    rgb = pil_img.convert("RGB")
    w, h = rgb.size
    longest = max(w, h)
    if longest > _MAX_PREVIEW_SIDE:
        scale = _MAX_PREVIEW_SIDE / float(longest)
        rgb = rgb.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.BILINEAR)
    return rgb


def _compute_neural_saliency(pil_rgb: Any) -> Optional[Dict[str, Any]]:
    """Backpropagate fake-class logit through loaded primary visual transformer."""
    try:
        import numpy as np
        import torch
        from .visual_detector import get_primary_loaded_visual_model

        loaded = get_primary_loaded_visual_model()
        if loaded is None:
            return None
        model_id, processor, model = loaded

        inputs = processor(images=pil_rgb, return_tensors="pt")
        pixel_values = inputs["pixel_values"].detach().clone().requires_grad_(True)
        model.zero_grad(set_to_none=True)
        logits = model(pixel_values=pixel_values).logits

        id2label = getattr(model.config, "id2label", {}) or {}
        target_idx = 0
        for idx, lbl in id2label.items():
            if any(k in str(lbl).lower() for k in ("fake", "deepfake", "artificial", "synthetic", "ai", "spoof")):
                target_idx = int(idx)
                break
        score = logits[0, target_idx]
        score.backward()

        grad = pixel_values.grad.detach().abs().squeeze(0).cpu().numpy()  # (C, H, W)
        sal = grad.max(axis=0)
        p99 = float(np.percentile(sal, 99.0)) if sal.size else 1.0
        norm_map = np.clip(sal / (p99 if p99 > 1e-8 else 1.0), 0.0, 1.0)
        data_url = _overlay_to_data_url(pil_rgb, norm_map, alpha=0.50)

        return {
            "method": f"neural_gradient_saliency ({model_id})",
            "loaded": True,
            "heatmap_data_url": data_url,
            "preview_size": [pil_rgb.size[0], pil_rgb.size[1]],
            "stats": {
                "target_class_index": target_idx,
                "target_class_label": str(id2label.get(target_idx, target_idx)),
                "hotspot_coverage_ratio": round(float(np.mean(norm_map >= 0.65)), 4),
            },
        }
    except Exception:
        return None


def _compute_residual_heatmap(pil_rgb: Any) -> Dict[str, Any]:
    import numpy as np

    gray = np.asarray(pil_rgb.convert("L"), dtype=np.float32)
    h, w = gray.shape
    if h >= 3 and w >= 3:
        padded = np.pad(gray, 1, mode="edge")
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
        residual = 0.55 * high_pass + 0.45 * np.sqrt(dx ** 2 + dy ** 2)
    else:
        residual = np.zeros_like(gray, dtype=np.float32)

    p99 = float(np.percentile(residual, 99.0)) if residual.size else 1.0
    norm_map = np.clip(residual / (p99 if p99 > 1e-6 else 1.0), 0.0, 1.0)
    return {
        "method": "residual_energy_heatmap_offline",
        "loaded": False,
        "heatmap_data_url": _overlay_to_data_url(pil_rgb, norm_map, alpha=0.45),
        "preview_size": [w, h],
        "stats": {
            "mean_residual": round(float(np.mean(residual)), 4),
            "hotspot_coverage_ratio": round(float(np.mean(norm_map >= 0.7)), 4),
        },
    }


def _extract_middle_video_frame(target: Path) -> Optional[Any]:
    if importlib.util.find_spec("cv2") is None:
        return None
    import cv2
    from PIL import Image

    cap = cv2.VideoCapture(str(target))
    if not cap.isOpened():
        return None
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    cap.set(cv2.CAP_PROP_POS_FRAMES, total // 2)
    ok, bgr = cap.read()
    cap.release()
    if not ok or bgr is None:
        return None
    return Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))


def generate_xai(path: Path) -> Dict[str, Any]:
    """Generate live neural gradient saliency heatmap (or residual fallback)."""
    from PIL import Image

    target = Path(path).expanduser().resolve()
    ext = target.suffix.lower()
    base_info: Dict[str, Any] = {
        "upstream_reference": "vikrampande7/deepfake-detection",
        "heatmap_path": None,
    }

    if not target.is_file():
        return {**base_info, "method": "error_file_not_found", "loaded": False, "heatmap_data_url": None}

    pil_rgb: Optional[Any] = None
    if ext in _IMAGE_EXTENSIONS:
        try:
            with Image.open(target) as raw:
                pil_rgb = _resize_preview(raw)
        except Exception as exc:
            return {**base_info, "method": "decode_error", "loaded": False, "heatmap_data_url": None, "error": str(exc)}
    elif ext in _VIDEO_EXTENSIONS:
        frame = _extract_middle_video_frame(target)
        if frame is not None:
            pil_rgb = _resize_preview(frame)
    else:
        return {
            **base_info,
            "method": "skipped_non_visual",
            "loaded": False,
            "heatmap_data_url": None,
            "note": f"XAI visual heatmap skipped for non-visual file ({ext or 'unknown'}).",
        }

    if pil_rgb is None:
        return {
            **base_info,
            "method": "skipped_no_frame",
            "loaded": False,
            "heatmap_data_url": None,
            "note": "Could not extract visual frame for heatmap attribution.",
        }

    neural = _compute_neural_saliency(pil_rgb)
    if neural is not None:
        return {**base_info, **neural}
    return {**base_info, **_compute_residual_heatmap(pil_rgb)}

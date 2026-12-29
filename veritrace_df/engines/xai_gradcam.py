"""Explainability (XAI) adapter: ViT Patch-Level Grad-CAM with crisp selective overlay.

Inspired by vikrampande7/deepfake-detection (Grad-CAM / visual attribution).
Instead of noisy raw pixel gradients, hooks the Vision Transformer's final
encoder layer (14x14 patch tokens) to compute class-discriminative Token Grad-CAM:
    heat_p = ReLU( sum_d ( d(fake_logit)/d(act_p,d) * act_p,d ) )
Then applies percentile contrast normalization, bicubic upscaling, Gaussian
smoothing, and selective alpha blending so unaffected areas stay clear and
only suspicious regions glow yellow/red.
"""

from __future__ import annotations

import base64
import importlib.util
import io
from pathlib import Path
from typing import Any, Dict, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[2]
XAI_REPO_DIR = PROJECT_ROOT / "third_party" / "deepfake-detection"

_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff", ".tif"}
_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
_MAX_PREVIEW_SIDE = 512


def _apply_thermal_colormap(norm_map: Any) -> Any:
    """Jet/Turbo-inspired forensic colormap: blue -> cyan -> yellow -> red."""
    import numpy as np

    x = np.clip(norm_map, 0.0, 1.0)
    r = np.clip(1.5 - np.abs(4.0 * x - 3.0), 0.0, 1.0)
    g = np.clip(1.5 - np.abs(4.0 * x - 2.0), 0.0, 1.0)
    b = np.clip(1.5 - np.abs(4.0 * x - 1.0), 0.0, 1.0)
    return (np.stack([r, g, b], axis=-1) * 255.0).astype(np.uint8)


def _overlay_to_data_url(pil_rgb: Any, norm_map: Any, max_alpha: float = 0.62) -> str:
    """Blend heatmap selectively: low-risk regions stay clear, hot regions glow vividly."""
    import numpy as np
    from PIL import Image, ImageFilter

    rgb_arr = np.asarray(pil_rgb, dtype=np.float32)
    h, w = rgb_arr.shape[:2]

    hm_img = Image.fromarray((np.clip(norm_map, 0.0, 1.0) * 255.0).astype(np.uint8), mode="L")
    if hm_img.size != (w, h):
        hm_img = hm_img.resize((w, h), Image.Resampling.BICUBIC)
    hm_img = hm_img.filter(ImageFilter.GaussianBlur(radius=max(3, min(w, h) // 42)))
    smooth = np.asarray(hm_img, dtype=np.float32) / 255.0

    # Selective alpha ramp: transparent below 0.25 so image details stay sharp
    alpha_mask = np.clip((smooth - 0.22) / 0.78, 0.0, 1.0)[..., None] * max_alpha
    heatmap_rgb = _apply_thermal_colormap(smooth).astype(np.float32)
    overlay = np.clip((1.0 - alpha_mask) * rgb_arr + alpha_mask * heatmap_rgb, 0.0, 255.0).astype(np.uint8)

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


def _normalize_cam(cam: Any) -> Any:
    import numpy as np

    lo = float(np.percentile(cam, 5.0))
    hi = float(np.percentile(cam, 99.0))
    if hi <= lo + 1e-8:
        lo, hi = float(np.min(cam)), float(np.max(cam))
    denom = (hi - lo) if (hi - lo) > 1e-8 else 1.0
    return np.clip((cam - lo) / denom, 0.0, 1.0)


def _compute_vit_patch_gradcam(pil_rgb: Any) -> Optional[Dict[str, Any]]:
    """Compute true ViT Token-Level Grad-CAM (14x14 patch grid) on fake-class logit."""
    try:
        import math
        import numpy as np
        import torch
        from .visual_detector import get_primary_loaded_visual_model

        loaded = get_primary_loaded_visual_model()
        if loaded is None:
            return None
        model_id, processor, model = loaded

        inputs = processor(images=pil_rgb, return_tensors="pt")
        model.zero_grad(set_to_none=True)

        outputs = model(**inputs, output_hidden_states=True)
        logits = outputs.logits
        hidden_states = getattr(outputs, "hidden_states", None)
        if not hidden_states:
            return None

        # Use hidden_states[-2] (penultimate block): ViT's classification head only reads
        # [CLS] from hidden_states[-1], so gradients wrt patch tokens in [-1] are zero!
        target_hs = hidden_states[-2] if len(hidden_states) >= 2 else hidden_states[-1]
        if not target_hs.requires_grad:
            return None
        target_hs.retain_grad()

        id2label = getattr(model.config, "id2label", {}) or {}
        target_idx = 1 if len(id2label) >= 2 else 0
        for idx, lbl in id2label.items():
            if any(k in str(lbl).lower() for k in ("fake", "deepfake", "artificial", "synthetic", "spoof")):
                target_idx = int(idx)
                break

        score = logits[0, target_idx]
        score.backward()

        grad = target_hs.grad
        if grad is None:
            return None

        # Drop [CLS] token -> keep spatial patch tokens (e.g. 196 = 14x14)
        acts = target_hs.detach().squeeze(0).cpu().numpy()
        grads = grad.detach().squeeze(0).cpu().numpy()
        if acts.shape[0] > 1:
            n_patches = acts.shape[0] - 1
            side = int(round(math.sqrt(n_patches)))
            if side * side == n_patches:
                acts_p = acts[1:]
                grads_p = grads[1:]
                # Grad-CAM weighting + ReLU for positive fake evidence
                weights = grads_p.mean(axis=0, keepdims=True)
                cam_tokens = np.maximum(0.0, (acts_p * weights).sum(axis=-1))
                # Blend with gradient magnitude so low-contrast AI regions still surface
                energy = np.maximum(0.0, (np.abs(grads_p) * np.abs(acts_p)).sum(axis=-1))
                if float(np.max(cam_tokens)) <= 1e-8:
                    cam_tokens = energy
                else:
                    cam_tokens = 0.65 * _normalize_cam(cam_tokens) + 0.35 * _normalize_cam(energy)
                cam_2d = cam_tokens.reshape(side, side).astype(np.float32)
                norm_map = _normalize_cam(cam_2d)
                data_url = _overlay_to_data_url(pil_rgb, norm_map, max_alpha=0.62)
                return {
                    "method": f"vit_patch_gradcam ({model_id}, {side}x{side} grid)",
                    "loaded": True,
                    "heatmap_data_url": data_url,
                    "preview_size": [pil_rgb.size[0], pil_rgb.size[1]],
                    "stats": {
                        "grid": [side, side],
                        "target_class_index": target_idx,
                        "target_class_label": str(id2label.get(target_idx, target_idx)),
                        "hotspot_coverage_ratio": round(float(np.mean(norm_map >= 0.65)), 4),
                    },
                }
        return None
    except Exception:
        return None


def _compute_input_saliency_fallback(pil_rgb: Any) -> Optional[Dict[str, Any]]:
    """Fallback smoothed input saliency (only if hidden states aren't available)."""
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
        target_idx = 1 if len(id2label) >= 2 else 0
        for idx, lbl in id2label.items():
            if any(k in str(lbl).lower() for k in ("fake", "deepfake", "artificial", "synthetic", "spoof")):
                target_idx = int(idx)
                break
        logits[0, target_idx].backward()

        grad = pixel_values.grad.detach().abs().squeeze(0).cpu().numpy().max(axis=0)
        norm_map = _normalize_cam(grad)
        return {
            "method": f"neural_gradient_saliency ({model_id})",
            "loaded": True,
            "heatmap_data_url": _overlay_to_data_url(pil_rgb, norm_map, max_alpha=0.58),
            "preview_size": [pil_rgb.size[0], pil_rgb.size[1]],
            "stats": {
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

    norm_map = _normalize_cam(residual)
    return {
        "method": "residual_energy_heatmap_offline",
        "loaded": False,
        "heatmap_data_url": _overlay_to_data_url(pil_rgb, norm_map, max_alpha=0.55),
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
    """Generate ViT Patch-Level Grad-CAM heatmap overlay (with clean fallbacks)."""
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

    patch_cam = _compute_vit_patch_gradcam(pil_rgb)
    if patch_cam is not None:
        return {**base_info, **patch_cam}
    saliency = _compute_input_saliency_fallback(pil_rgb)
    if saliency is not None:
        return {**base_info, **saliency}
    return {**base_info, **_compute_residual_heatmap(pil_rgb)}

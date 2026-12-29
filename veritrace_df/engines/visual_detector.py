"""Visual deepfake detector adapter for SBI, DeepfakeBench, and DFDC baseline.

All heavy ML dependencies (torch, timm, cv2) are checked lazily so this module
runs offline with only numpy and Pillow.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[2]
_THIRD_PARTY = PROJECT_ROOT / "third_party"

_VISUAL_REPOS = {
    "SelfBlendedImages": _THIRD_PARTY / "SelfBlendedImages",
    "DeepfakeBench": _THIRD_PARTY / "DeepfakeBench",
    "dfdc_deepfake_challenge": _THIRD_PARTY / "dfdc_deepfake_challenge",
}

_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff"}
_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
_WEIGHT_SUFFIXES = (".pth", ".pt", ".tar", ".onnx", ".ckpt")


def _check_availability() -> Dict[str, Any]:
    """Check lazily for torch/timm/cv2 and the three upstream visual repos."""
    torch_available = importlib.util.find_spec("torch") is not None
    timm_available = importlib.util.find_spec("timm") is not None
    cv2_available = importlib.util.find_spec("cv2") is not None

    repos_status: Dict[str, Dict[str, Any]] = {}
    any_weights = False
    for name, repo_dir in _VISUAL_REPOS.items():
        present = repo_dir.is_dir()
        weight_count = 0
        if present:
            for pattern in ("weights/*", "pretrained/*", "checkpoints/*", "*"):
                for p in repo_dir.glob(pattern):
                    if p.is_file() and p.suffix.lower() in _WEIGHT_SUFFIXES:
                        weight_count += 1
                if weight_count:
                    break
        if weight_count:
            any_weights = True
        repos_status[name] = {
            "present": present,
            "path": str(repo_dir),
            "weights_found": weight_count,
        }

    return {
        "torch_available": torch_available,
        "timm_available": timm_available,
        "cv2_available": cv2_available,
        "repos": repos_status,
        "neural_ready": torch_available and any_weights,
    }


def _compute_visual_spectral_features(target: Path) -> Dict[str, Any]:
    """Compute 2D FFT high-frequency ratio + local gradient variance screening stats."""
    import numpy as np
    from PIL import Image

    with Image.open(target) as img:
        width, height = img.size
        gray = np.asarray(img.convert("L"), dtype=np.float32)

    # 2D FFT radial frequency ratios.
    fft = np.fft.fftshift(np.fft.fft2(gray))
    mag = np.log1p(np.abs(fft))
    h, w = mag.shape
    cy, cx = h // 2, w // 2
    y, x = np.ogrid[:h, :w]
    radius = np.sqrt((y - cy) ** 2 + (x - cx) ** 2)
    max_radius = float(np.max(radius)) or 1.0
    norm_r = radius / max_radius

    total_energy = float(np.sum(mag)) or 1.0
    mid_energy = float(np.sum(mag[(norm_r >= 0.25) & (norm_r < 0.50)]))
    high_energy = float(np.sum(mag[norm_r >= 0.50]))
    high_freq_ratio = high_energy / total_energy
    mid_freq_ratio = mid_energy / total_energy

    # Local gradient magnitude & variance (finite differences).
    if h >= 3 and w >= 3:
        dx = gray[:, 2:] - gray[:, :-2]
        dy = gray[2:, :] - gray[:-2, :]
        dx_c = dx[1:-1, :]
        dy_c = dy[:, 1:-1]
        grad_mag = np.sqrt(dx_c ** 2 + dy_c ** 2)
        mean_gradient = float(np.mean(grad_mag))
        gradient_variance = float(np.var(grad_mag))

        # Discrete Laplacian residual variance.
        lap = (
            -4.0 * gray[1:-1, 1:-1]
            + gray[:-2, 1:-1]
            + gray[2:, 1:-1]
            + gray[1:-1, :-2]
            + gray[1:-1, 2:]
        )
        laplacian_variance = float(np.var(lap))
    else:
        mean_gradient = 0.0
        gradient_variance = 0.0
        laplacian_variance = 0.0

    # Transparent spectral/texture screening indicator in [0.0, 1.0].
    # Not a neural probability — flags extreme high-frequency residual density
    # or unusually flat/over-smoothed vs. high-variance gradients.
    hf_score = max(0.0, min(1.0, (high_freq_ratio - 0.35) / 0.35))
    gv_norm = max(0.0, min(1.0, gradient_variance / 4000.0))
    lap_norm = max(0.0, min(1.0, laplacian_variance / 8000.0))
    screening_score = round(float(min(1.0, 0.50 * hf_score + 0.25 * gv_norm + 0.25 * lap_norm)), 4)

    return {
        "image_size": [int(width), int(height)],
        "high_freq_energy_ratio": round(high_freq_ratio, 6),
        "mid_freq_energy_ratio": round(mid_freq_ratio, 6),
        "mean_gradient": round(mean_gradient, 4),
        "gradient_variance": round(gradient_variance, 4),
        "laplacian_variance": round(laplacian_variance, 4),
        "screening_score": screening_score,
    }


def analyze_visual(path: Path) -> Dict[str, Any]:
    """Analyze an image/video with neural hooks when ready, or offline spectral screening."""
    target = Path(path).expanduser().resolve()
    availability = _check_availability()
    ext = target.suffix.lower()

    base_info: Dict[str, Any] = {
        "model": "SelfBlendedImages / DeepfakeBench / dfdc_deepfake_challenge",
        "loaded": False,
        "availability": availability,
    }

    if not target.is_file():
        return {
            **base_info,
            "engine_mode": "error_file_not_found",
            "risk_score": None,
            "timeline": [],
            "error": f"File not found: {target}",
        }

    if ext in _VIDEO_EXTENSIONS:
        timeline: List[Dict[str, Any]] = [
            {
                "frame_index": 0,
                "timestamp_sec": 0.0,
                "visual_risk": None,
                "audio_risk": None,
                "combined_risk": None,
                "status": "video_keyframe_required",
            }
        ]
        return {
            **base_info,
            "engine_mode": "video_keyframe_required",
            "risk_score": None,
            "timeline": timeline,
            "disclaimer": (
                "Video input requires OpenCV/FFmpeg frame extraction and loaded neural weights "
                "(SelfBlendedImages, DeepfakeBench, or DFDC baseline) for per-frame inference."
            ),
        }

    if ext not in _IMAGE_EXTENSIONS:
        return {
            **base_info,
            "engine_mode": "skipped_non_image",
            "risk_score": None,
            "timeline": [],
            "note": f"Non-image input ({ext or 'no extension'}); visual detector skipped.",
        }

    try:
        features = _compute_visual_spectral_features(target)
    except Exception as exc:
        return {
            **base_info,
            "engine_mode": "spectral_heuristic_offline",
            "risk_score": None,
            "timeline": [],
            "error": f"Failed to analyze image: {exc}",
        }

    score = features.pop("screening_score")
    mode = (
        "neural_weights_detected_pending_adapter"
        if availability["neural_ready"]
        else "spectral_heuristic_offline"
    )
    timeline = [
        {
            "frame_index": 0,
            "timestamp_sec": 0.0,
            "visual_risk": score,
            "audio_risk": None,
            "combined_risk": score,
            "status": mode,
        }
    ]

    return {
        **base_info,
        "engine_mode": mode,
        "risk_score": score,
        "features": features,
        "timeline": timeline,
        "disclaimer": (
            "Neural weights (SelfBlendedImages / DeepfakeBench / DFDC) are not yet loaded. "
            "This score is a 2D FFT high-frequency ratio and local gradient variance screening "
            "heuristic, not a neural deepfake classification probability."
        ),
    }

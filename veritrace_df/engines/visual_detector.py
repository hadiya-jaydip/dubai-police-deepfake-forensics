"""Multi-model live visual deepfake detection engine for VeriTrace DF.

Combines a Hugging Face Vision Transformer / Deepfake Ensemble with OpenCV
face-crop preprocessing (30% margin inspired by selimsef/dfdc_deepfake_challenge)
and full video keyframe extraction + confident_strategy aggregation:
1. prithivMLmods/Deep-Fake-Detector-v2-Model
2. dima806/deepfake_vs_real_image_detection
3. Wvolf/ViT_Deepfake_Detection

Falls back cleanly to 2D FFT spectral screening if PyTorch/Transformers are absent.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[2]
_THIRD_PARTY = PROJECT_ROOT / "third_party"

VISUAL_MODEL_IDS: List[str] = [
    "prithivMLmods/Deep-Fake-Detector-v2-Model",
    "dima806/deepfake_vs_real_image_detection",
    "Wvolf/ViT_Deepfake_Detection",
]

_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff"}
_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
_MAX_VIDEO_FRAMES = 8
_FACE_MARGIN = 0.30  # Inspired by selimsef/dfdc_deepfake_challenge

# Warm process-level model cache
_VISUAL_MODELS: Dict[str, Dict[str, Any]] = {}
_FACE_CASCADE: Dict[str, Any] = {"loaded": False, "cascade": None}


def _check_availability() -> Dict[str, Any]:
    torch_ok = importlib.util.find_spec("torch") is not None
    transformers_ok = importlib.util.find_spec("transformers") is not None
    cv2_ok = importlib.util.find_spec("cv2") is not None
    repos = {
        name: (_THIRD_PARTY / name).is_dir()
        for name in ("SelfBlendedImages", "DeepfakeBench", "dfdc_deepfake_challenge")
    }
    return {
        "torch_available": torch_ok,
        "transformers_available": transformers_ok,
        "cv2_available": cv2_ok,
        "repos": repos,
        "models_loaded": [mid for mid, info in _VISUAL_MODELS.items() if info.get("model") is not None],
        "neural_ready": torch_ok and transformers_ok,
    }


def _get_face_cascade() -> Optional[Any]:
    if _FACE_CASCADE["loaded"]:
        return _FACE_CASCADE["cascade"]
    _FACE_CASCADE["loaded"] = True
    if importlib.util.find_spec("cv2") is None:
        return None
    try:
        import cv2

        xml_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        if xml_path.is_file():
            cascade = cv2.CascadeClassifier(str(xml_path))
            _FACE_CASCADE["cascade"] = cascade
            return cascade
    except Exception:
        pass
    return None


def crop_largest_face(pil_img: Any) -> Tuple[Any, bool]:
    """Detect largest face and apply 30% context margin; falls back to full frame."""
    cascade = _get_face_cascade()
    if cascade is None:
        return pil_img, False
    try:
        import cv2
        import numpy as np

        rgb = np.asarray(pil_img.convert("RGB"))
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(48, 48))
        if len(faces) == 0:
            return pil_img, False
        x, y, w, h = max(faces, key=lambda b: int(b[2]) * int(b[3]))
        mx = int(w * _FACE_MARGIN)
        my = int(h * _FACE_MARGIN)
        ih, iw = rgb.shape[:2]
        x1, y1 = max(0, x - mx), max(0, y - my)
        x2, y2 = min(iw, x + w + mx), min(ih, y + h + my)
        return pil_img.crop((x1, y1, x2, y2)), True
    except Exception:
        return pil_img, False


def _load_visual_model(model_id: str) -> Optional[Tuple[Any, Any]]:
    """Lazily download, load, and cache a Hugging Face image classification model."""
    cached = _VISUAL_MODELS.get(model_id)
    if cached is not None:
        if cached.get("model") is not None:
            return cached["processor"], cached["model"]
        return None

    if importlib.util.find_spec("torch") is None or importlib.util.find_spec("transformers") is None:
        _VISUAL_MODELS[model_id] = {"model": None, "processor": None, "error": "torch/transformers missing"}
        return None

    try:
        from transformers import AutoImageProcessor, AutoModelForImageClassification

        processor = AutoImageProcessor.from_pretrained(model_id)
        model = AutoModelForImageClassification.from_pretrained(model_id)
        model.eval()
        _VISUAL_MODELS[model_id] = {"model": model, "processor": processor, "error": None}
        return processor, model
    except Exception as exc:
        _VISUAL_MODELS[model_id] = {"model": None, "processor": None, "error": str(exc)}
        return None


def get_primary_loaded_visual_model() -> Optional[Tuple[str, Any, Any]]:
    """Return the first loaded (model_id, processor, model) tuple for XAI gradient attribution."""
    for mid in VISUAL_MODEL_IDS:
        loaded = _load_visual_model(mid)
        if loaded is not None:
            return mid, loaded[0], loaded[1]
    return None


def _extract_fake_prob(probs: Any, id2label: Dict[int, str]) -> float:
    """Resolve fake/deepfake class probability cleanly across heterogeneous label names."""
    fake_sum = 0.0
    matched_fake = False
    matched_real = False
    real_sum = 0.0
    for idx, p in enumerate(probs):
        lbl = str(id2label.get(idx, "")).lower()
        if any(k in lbl for k in ("fake", "deepfake", "artificial", "synthetic", "ai", "spoof")):
            fake_sum += float(p)
            matched_fake = True
        elif any(k in lbl for k in ("real", "human", "authentic", "natural", "bonafide")):
            real_sum += float(p)
            matched_real = True
    if matched_fake:
        return min(1.0, max(0.0, fake_sum))
    if matched_real:
        return min(1.0, max(0.0, 1.0 - real_sum))
    # Fallback binary convention: index 0 or 1
    return float(probs[1]) if len(probs) == 2 else float(probs[0])


def score_pil_image(pil_img: Any, model_ids: Optional[List[str]] = None) -> Dict[str, Any]:
    """Run all configured visual deepfake AI models on a single PIL image."""
    import torch

    ids = model_ids or VISUAL_MODEL_IDS
    face_crop, face_detected = crop_largest_face(pil_img)
    rgb = face_crop.convert("RGB")

    sub_models: List[Dict[str, Any]] = []
    valid_scores: List[float] = []
    for mid in ids:
        loaded = _load_visual_model(mid)
        if loaded is None:
            sub_models.append(
                {
                    "model": mid,
                    "loaded": False,
                    "error": _VISUAL_MODELS.get(mid, {}).get("error", "unavailable"),
                }
            )
            continue
        processor, model = loaded
        try:
            inputs = processor(images=rgb, return_tensors="pt")
            with torch.no_grad():
                logits = model(**inputs).logits
                probs = torch.softmax(logits, dim=-1).squeeze(0).cpu().numpy()
            id2label = getattr(model.config, "id2label", {}) or {}
            fake_prob = _extract_fake_prob(probs, id2label)
            valid_scores.append(fake_prob)
            sub_models.append(
                {
                    "model": mid,
                    "loaded": True,
                    "risk_score": round(fake_prob, 4),
                    "real_score": round(1.0 - fake_prob, 4),
                    "label": "FAKE" if fake_prob >= 0.5 else "REAL",
                    "raw_labels": {str(id2label.get(i, i)): round(float(p), 4) for i, p in enumerate(probs)},
                }
            )
        except Exception as exc:
            sub_models.append({"model": mid, "loaded": False, "error": str(exc)})

    avg_score = round(float(sum(valid_scores) / len(valid_scores)), 4) if valid_scores else None
    return {
        "face_detected": face_detected,
        "risk_score": avg_score,
        "sub_models": sub_models,
    }


def _confident_strategy(preds: List[float], threshold: float = 0.8) -> float:
    """Video frame aggregation heuristic adapted from selimsef/dfdc_deepfake_challenge."""
    import numpy as np

    if not preds:
        return 0.0
    arr = np.asarray(preds, dtype=np.float32)
    sz = arr.size
    high_fakes = arr[arr > threshold]
    if high_fakes.size > max(1, int(sz // 2.5)):
        return float(np.mean(high_fakes))
    low_reals = arr[arr < 0.2]
    if low_reals.size > 0.9 * sz:
        return float(np.mean(low_reals))
    return float(np.mean(arr))


def _extract_video_keyframes(target: Path, max_frames: int = _MAX_VIDEO_FRAMES) -> List[Tuple[int, float, Any]]:
    """Extract evenly spaced RGB PIL frames from a video via OpenCV."""
    import cv2
    from PIL import Image

    cap = cv2.VideoCapture(str(target))
    if not cap.isOpened():
        raise RuntimeError(f"OpenCV failed to open video: {target}")
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    fps = float(cap.get(cv2.CAP_PROP_FPS)) or 25.0
    if total_frames <= 0:
        total_frames = max_frames

    step = max(1, total_frames // max_frames)
    indices = list(range(0, total_frames, step))[:max_frames]
    frames: List[Tuple[int, float, Any]] = []
    for idx in indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, bgr = cap.read()
        if not ok or bgr is None:
            continue
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        frames.append((int(idx), round(idx / fps, 2), Image.fromarray(rgb)))
    cap.release()
    return frames


def _compute_spectral_fallback(target: Path) -> Dict[str, Any]:
    """Offline 2D FFT + local gradient variance screening fallback."""
    import numpy as np
    from PIL import Image

    with Image.open(target) as img:
        w, h = img.size
        gray = np.asarray(img.convert("L"), dtype=np.float32)
    fft = np.fft.fftshift(np.fft.fft2(gray))
    mag = np.log1p(np.abs(fft))
    cy, cx = mag.shape[0] // 2, mag.shape[1] // 2
    y, x = np.ogrid[: mag.shape[0], : mag.shape[1]]
    radius = np.sqrt((y - cy) ** 2 + (x - cx) ** 2)
    norm_r = radius / (float(np.max(radius)) or 1.0)
    hf_ratio = float(np.sum(mag[norm_r >= 0.5])) / (float(np.sum(mag)) or 1.0)
    score = round(max(0.0, min(1.0, (hf_ratio - 0.35) / 0.35)), 4)
    return {
        "image_size": [int(w), int(h)],
        "high_freq_energy_ratio": round(hf_ratio, 6),
        "screening_score": score,
    }


def analyze_visual(path: Path) -> Dict[str, Any]:
    """Run live multi-model visual deepfake AI ensemble on images or videos."""
    from PIL import Image

    target = Path(path).expanduser().resolve()
    availability = _check_availability()
    ext = target.suffix.lower()

    if not target.is_file():
        return {
            "model": "Visual Ensemble (ViT / DeepFake-v2 / Wvolf)",
            "loaded": False,
            "engine_mode": "error_file_not_found",
            "risk_score": None,
            "timeline": [],
            "error": f"File not found: {target}",
            "availability": availability,
        }

    if ext in _VIDEO_EXTENSIONS:
        if not (availability["cv2_available"] and availability["neural_ready"]):
            return {
                "model": "Visual Ensemble (ViT / DeepFake-v2 / Wvolf)",
                "loaded": False,
                "engine_mode": "video_requires_opencv_torch",
                "risk_score": None,
                "timeline": [],
                "availability": availability,
                "disclaimer": "Install opencv-python-headless, torch, and transformers for live video scanning.",
            }
        try:
            frames = _extract_video_keyframes(target, max_frames=_MAX_VIDEO_FRAMES)
        except Exception as exc:
            return {
                "model": "Visual Ensemble (ViT / DeepFake-v2 / Wvolf)",
                "loaded": False,
                "engine_mode": "video_decode_error",
                "risk_score": None,
                "timeline": [],
                "error": str(exc),
                "availability": availability,
            }
        if not frames:
            return {
                "model": "Visual Ensemble (ViT / DeepFake-v2 / Wvolf)",
                "loaded": False,
                "engine_mode": "video_no_frames",
                "risk_score": None,
                "timeline": [],
                "availability": availability,
            }
        timeline: List[Dict[str, Any]] = []
        frame_scores: List[float] = []
        last_sub_models: List[Dict[str, Any]] = []
        faces_seen = 0
        for f_idx, ts, pil_frame in frames:
            res = score_pil_image(pil_frame)
            score = res["risk_score"]
            if res["face_detected"]:
                faces_seen += 1
            if res["sub_models"]:
                last_sub_models = res["sub_models"]
            if isinstance(score, (int, float)):
                frame_scores.append(float(score))
            timeline.append(
                {
                    "frame_index": f_idx,
                    "timestamp_sec": ts,
                    "visual_risk": score,
                    "audio_risk": None,
                    "combined_risk": score,
                    "face_detected": res["face_detected"],
                    "status": "neural_ensemble_live" if score is not None else "model_unavailable",
                }
            )
        video_risk = round(_confident_strategy(frame_scores), 4) if frame_scores else None
        return {
            "model": "Visual Ensemble (Deep-Fake-v2 + dima806 + Wvolf)",
            "loaded": video_risk is not None,
            "engine_mode": "neural_video_ensemble_live" if video_risk is not None else "neural_unavailable",
            "aggregation": "dfdc_confident_strategy",
            "frames_analyzed": len(frames),
            "faces_detected_frames": faces_seen,
            "risk_score": video_risk,
            "real_score": round(1.0 - video_risk, 4) if video_risk is not None else None,
            "label": ("FAKE" if video_risk >= 0.5 else "REAL") if video_risk is not None else "UNKNOWN",
            "sub_models": last_sub_models,
            "timeline": timeline,
            "availability": _check_availability(),
        }

    if ext not in _IMAGE_EXTENSIONS:
        return {
            "model": "Visual Ensemble (ViT / DeepFake-v2 / Wvolf)",
            "loaded": availability["neural_ready"],
            "engine_mode": "skipped_non_image",
            "risk_score": None,
            "timeline": [],
            "note": f"Non-image input ({ext or 'no extension'}); visual AI ensemble skipped.",
            "availability": availability,
        }

    if availability["neural_ready"]:
        try:
            with Image.open(target) as raw_img:
                pil_img = raw_img.convert("RGB")
            res = score_pil_image(pil_img)
            score = res["risk_score"]
            if score is not None:
                return {
                    "model": "Visual Ensemble (Deep-Fake-v2 + dima806 + Wvolf)",
                    "loaded": True,
                    "engine_mode": "neural_ensemble_live",
                    "face_detected": res["face_detected"],
                    "risk_score": score,
                    "real_score": round(1.0 - score, 4),
                    "label": "FAKE" if score >= 0.5 else "REAL",
                    "sub_models": res["sub_models"],
                    "timeline": [
                        {
                            "frame_index": 0,
                            "timestamp_sec": 0.0,
                            "visual_risk": score,
                            "audio_risk": None,
                            "combined_risk": score,
                            "face_detected": res["face_detected"],
                            "status": "neural_ensemble_live",
                        }
                    ],
                    "availability": _check_availability(),
                }
        except Exception:
            pass

    # Fallback offline spectral heuristic
    fb = _compute_spectral_fallback(target)
    score = fb.pop("screening_score")
    return {
        "model": "SelfBlendedImages / DeepfakeBench / DFDC (offline fallback)",
        "loaded": False,
        "engine_mode": "spectral_heuristic_offline",
        "risk_score": score,
        "features": fb,
        "timeline": [
            {
                "frame_index": 0,
                "timestamp_sec": 0.0,
                "visual_risk": score,
                "audio_risk": None,
                "combined_risk": score,
                "status": "spectral_heuristic_offline",
            }
        ],
        "availability": _check_availability(),
        "disclaimer": "Neural vision models unavailable; returned 2D FFT screening heuristic only.",
    }

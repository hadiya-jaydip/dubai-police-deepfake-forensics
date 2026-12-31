"""Primary 4-model blueprint pipeline adapters for VeriTrace DF.

Replaces the legacy ensemble with the user's selected 4-model stack:
1. Images (semantic):  ``Bombek1/ai-image-detector-siglip-dinov2`` (MIT, 2.11 GB)
2. Images (frequency): ``Reju983/ai-generated-image-detector`` (Apache-2.0; code-only
   on HF -> delegates to 2D FFT spectral physics in ``veritrace_df.forensics.spectral``)
3. Video (frames):     ``faisalishfaq2005/deepfake-detection-efficientnet-vit`` (MIT, 82.4 MB)
4. Audio (speech):     ``Speech-Arena-2025/DF_Arena_500M_V_1`` (Non-Commercial, 1.75 GB)

Never silently falls back to the legacy models (`Organika`, `Deep-Fake-v2`,
`umm-maybe`, `AASIST-L`, or `MelodyMachine`). Uncached heavy weights report
``loaded: False`` honestly with instructions to download or pull from Cloudflare R2.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .blueprint_models import (
    DF_ARENA_ID,
    EFFICIENTNET_VIT_ID,
    REJU_FREQ_ID,
    SIGLIP_DINOV2_ID,
    get_blueprint_status,
    score_df_arena_audio,
    score_efficientnet_vit_batch,
    score_frequency_physics,
    score_siglip_dinov2,
)

_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff", ".tif"}
_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
_AUDIO_EXTENSIONS = {".wav", ".mp3", ".flac", ".m4a", ".ogg", ".aac", ".opus", ".wma"}
_MAX_VIDEO_FRAMES = 8


def _is_cloud_only() -> bool:
    """When VERITRACE_CLOUD_ONLY=1, never execute or download neural weights locally."""
    return os.environ.get("VERITRACE_CLOUD_ONLY", "").strip().lower() in {"1", "true", "yes", "on"}


def _extract_keyframes_cv2(video_path: Path, max_frames: int = _MAX_VIDEO_FRAMES) -> List[Tuple[int, float, Any]]:
    import cv2
    from PIL import Image

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"OpenCV failed to open video: {video_path}")
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    fps = float(cap.get(cv2.CAP_PROP_FPS)) or 25.0
    if total_frames <= 0:
        total_frames = max_frames
    step = max(1, total_frames // max_frames)
    frames: List[Tuple[int, float, Any]] = []
    for i in range(max_frames):
        idx = min(total_frames - 1, i * step)
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, bgr = cap.read()
        if not ok or bgr is None:
            break
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        frames.append((int(idx), round(idx / fps, 2), Image.fromarray(rgb)))
    cap.release()
    return frames


def analyze_visual_blueprint(path: Path) -> Dict[str, Any]:
    """Primary visual analyzer: Bombek1 + Reju983 (images), EfficientNet-ViT (video)."""
    target = Path(path).expanduser().resolve()
    ext = target.suffix.lower()

    if _is_cloud_only():
        return {
            "model": f"{SIGLIP_DINOV2_ID} + {REJU_FREQ_ID} + {EFFICIENTNET_VIT_ID}",
            "stack": "blueprint_4_model_primary",
            "execution_mode": "cloud_only_delegated",
            "loaded": False,
            "engine_mode": "cloud_only_no_local_inference",
            "risk_score": None,
            "sub_models": [],
            "timeline": [],
            "note": (
                "VERITRACE_CLOUD_ONLY=1: local AI execution is disabled. "
                "Route requests through Cloudflare Worker (env.GPU_BACKEND_URL) "
                "to the cloud GPU worker backed by Cloudflare R2 model storage."
            ),
        }

    if not target.is_file():
        return {
            "model": f"{SIGLIP_DINOV2_ID} + {REJU_FREQ_ID}",
            "stack": "blueprint_4_model_primary",
            "loaded": False,
            "engine_mode": "error_file_not_found",
            "risk_score": None,
            "sub_models": [],
            "timeline": [],
            "error": f"File not found: {target}",
        }

    # --- Video branch: Faisal's EfficientNet-ViT (82.4 MB, MIT) ---
    if ext in _VIDEO_EXTENSIONS:
        try:
            kf = _extract_keyframes_cv2(target, max_frames=_MAX_VIDEO_FRAMES)
        except Exception as exc:
            return {
                "model": EFFICIENTNET_VIT_ID,
                "stack": "blueprint_4_model_primary",
                "loaded": False,
                "engine_mode": "video_decode_error",
                "risk_score": None,
                "sub_models": [],
                "timeline": [],
                "error": str(exc),
            }
        if not kf:
            return {
                "model": EFFICIENTNET_VIT_ID,
                "stack": "blueprint_4_model_primary",
                "loaded": False,
                "engine_mode": "video_no_frames",
                "risk_score": None,
                "sub_models": [],
                "timeline": [],
            }

        pil_frames = [item[2] for item in kf]
        batch_res = score_efficientnet_vit_batch(pil_frames, batch_size=8, allow_download=False)
        items = batch_res.get("items", [])
        timeline: List[Dict[str, Any]] = []
        for (f_idx, ts, _), item in zip(kf, items):
            p_fake = item.get("probability_fake")
            timeline.append(
                {
                    "frame_index": f_idx,
                    "timestamp_sec": ts,
                    "visual_risk": p_fake,
                    "audio_risk": None,
                    "combined_risk": p_fake,
                    "status": "efficientnet_vit_live" if isinstance(p_fake, (int, float)) else "unavailable",
                }
            )
        risk = batch_res.get("mean_risk_score")
        label = (
            ("FAKE" if risk >= 0.72 else ("SUSPICIOUS" if risk >= 0.45 else "REAL"))
            if isinstance(risk, (int, float))
            else "UNAVAILABLE"
        )
        return {
            "model": EFFICIENTNET_VIT_ID,
            "stack": "blueprint_4_model_primary",
            "loaded": bool(batch_res.get("loaded")),
            "engine_mode": batch_res.get("engine_mode", "efficientnet_vit_video"),
            "frames_analyzed": len(kf),
            "risk_score": risk,
            "max_frame_risk": batch_res.get("max_risk_score"),
            "real_score": round(1.0 - risk, 4) if isinstance(risk, (int, float)) else None,
            "label": label,
            "sub_models": [
                {
                    "model": EFFICIENTNET_VIT_ID,
                    "loaded": bool(batch_res.get("loaded")),
                    "risk_score": risk,
                    "max_risk_score": batch_res.get("max_risk_score"),
                    "label": label,
                    "latency_ms": batch_res.get("latency_ms"),
                    "note": batch_res.get("note"),
                }
            ],
            "timeline": timeline,
            "note": batch_res.get("note"),
        }

    # --- Image branch: Bombek1 (SigLIP2 + DINOv2) + Reju983 (frequency physics) ---
    if ext in _IMAGE_EXTENSIONS:
        siglip_res = score_siglip_dinov2(target)
        freq_res = score_frequency_physics(target)
        risk: Optional[float] = (
            float(siglip_res["risk_score"])
            if isinstance(siglip_res.get("risk_score"), (int, float))
            else None
        )
        label = (
            ("FAKE" if risk >= 0.72 else ("SUSPICIOUS" if risk >= 0.45 else "REAL"))
            if risk is not None
            else "AWAITING_WEIGHTS"
        )
        return {
            "model": f"{SIGLIP_DINOV2_ID} + {REJU_FREQ_ID}",
            "stack": "blueprint_4_model_primary",
            "loaded": bool(siglip_res.get("loaded")) or bool(freq_res.get("loaded")),
            "neural_loaded": bool(siglip_res.get("loaded")),
            "engine_mode": siglip_res.get("engine_mode") if siglip_res.get("loaded") else "fft_physics_only_awaiting_siglip_weights",
            "risk_score": round(risk, 4) if risk is not None else None,
            "real_score": round(1.0 - risk, 4) if risk is not None else None,
            "label": label,
            "sub_models": [
                {
                    "model": SIGLIP_DINOV2_ID,
                    "loaded": bool(siglip_res.get("loaded")),
                    "risk_score": siglip_res.get("risk_score"),
                    "label": siglip_res.get("label"),
                    "recommended_device": "gpu_worker",
                    "note": siglip_res.get("note") or siglip_res.get("error"),
                },
                {
                    "model": REJU_FREQ_ID,
                    "loaded": bool(freq_res.get("loaded")),
                    "weights_present_on_hf": False,
                    "risk_score": None,
                    "high_freq_energy_ratio": freq_res.get("high_freq_energy_ratio"),
                    "power_law_1f_estimate": freq_res.get("power_law_1f_estimate"),
                    "label": "FFT_TELEMETRY",
                    "note": freq_res.get("note"),
                },
            ],
            "timeline": [
                {
                    "frame_index": 0,
                    "timestamp_sec": 0.0,
                    "visual_risk": risk,
                    "audio_risk": None,
                    "combined_risk": risk,
                    "status": "blueprint_image_live" if risk is not None else "awaiting_siglip_weights",
                }
            ],
        }

    return {
        "model": f"{SIGLIP_DINOV2_ID} + {REJU_FREQ_ID}",
        "stack": "blueprint_4_model_primary",
        "loaded": False,
        "engine_mode": "skipped_non_visual_file",
        "risk_score": None,
        "sub_models": [],
        "timeline": [],
    }


def analyze_audio_blueprint(path: Path) -> Dict[str, Any]:
    """Primary audio analyzer: Speech-Arena-2025/DF_Arena_500M_V_1 (1.75 GB)."""
    target = Path(path).expanduser().resolve()
    ext = target.suffix.lower()

    if _is_cloud_only():
        return {
            "model": DF_ARENA_ID,
            "stack": "blueprint_4_model_primary",
            "execution_mode": "cloud_only_delegated",
            "loaded": False,
            "engine_mode": "cloud_only_no_local_inference",
            "risk_score": None,
            "sub_models": [],
            "note": (
                "VERITRACE_CLOUD_ONLY=1: local audio inference is disabled. "
                "Route requests through Cloudflare Worker to the cloud GPU worker "
                "backed by Cloudflare R2 model storage."
            ),
        }

    if not target.is_file():
        return {
            "model": DF_ARENA_ID,
            "stack": "blueprint_4_model_primary",
            "loaded": False,
            "engine_mode": "error_file_not_found",
            "risk_score": None,
            "sub_models": [],
            "error": f"File not found: {target}",
        }

    if ext in _VIDEO_EXTENSIONS:
        if not shutil.which("ffmpeg"):
            return {
                "model": DF_ARENA_ID,
                "stack": "blueprint_4_model_primary",
                "loaded": False,
                "engine_mode": "ffmpeg_missing_for_video_audio",
                "risk_score": None,
                "sub_models": [],
                "note": "Install ffmpeg to demux video soundtrack for DF_Arena_500M_V_1.",
            }
        with tempfile.TemporaryDirectory(prefix="vt_dfarena_") as tmp_dir:
            wav_path = Path(tmp_dir) / "extracted.wav"
            cmd = [
                "ffmpeg", "-y", "-i", str(target),
                "-vn", "-ac", "1", "-ar", "16000", "-t", "30",
                "-loglevel", "error", str(wav_path),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if proc.returncode != 0 or not wav_path.is_file() or wav_path.stat().st_size <= 100:
                return {
                    "model": DF_ARENA_ID,
                    "stack": "blueprint_4_model_primary",
                    "loaded": False,
                    "engine_mode": "no_audio_stream_in_video",
                    "risk_score": None,
                    "sub_models": [],
                }
            res = score_df_arena_audio(wav_path, sr=16_000)
    elif ext in _AUDIO_EXTENSIONS:
        res = score_df_arena_audio(target, sr=16_000)
    else:
        return {
            "model": DF_ARENA_ID,
            "stack": "blueprint_4_model_primary",
            "loaded": False,
            "engine_mode": "skipped_non_audio_file",
            "risk_score": None,
            "sub_models": [],
        }

    risk = res.get("risk_score")
    return {
        "model": DF_ARENA_ID,
        "stack": "blueprint_4_model_primary",
        "license": res.get("license"),
        "commercial_use": res.get("commercial_use", False),
        "loaded": bool(res.get("loaded")),
        "engine_mode": res.get("engine_mode"),
        "risk_score": risk,
        "real_score": res.get("bonafide_probability"),
        "spoof_probability": res.get("spoof_probability"),
        "bonafide_probability": res.get("bonafide_probability"),
        "label": res.get("label"),
        "license_warning": res.get("license_warning"),
        "note": res.get("note") or res.get("error"),
        "sub_models": [
            {
                "model": DF_ARENA_ID,
                "loaded": bool(res.get("loaded")),
                "risk_score": risk,
                "label": res.get("label"),
                "recommended_device": "gpu_worker",
                "note": res.get("note") or res.get("error"),
            }
        ],
    }


def prewarm_blueprint_models() -> None:
    """Warm lightweight cached EfficientNet-ViT on cloud worker (skipped in cloud-only local mode)."""
    if _is_cloud_only():
        return
    try:
        status = get_blueprint_status()
        for m in status.get("models", []):
            if m.get("key") == "efficientnet_vit" and m.get("cached_locally"):
                from PIL import Image
                score_efficientnet_vit_batch([Image.new("RGB", (224, 224))], allow_download=False)
                break
    except Exception:
        pass

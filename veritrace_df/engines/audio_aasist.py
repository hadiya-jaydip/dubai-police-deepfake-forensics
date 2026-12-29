"""Audio anti-spoofing adapter hook for clovaai/aasist (AASIST-L).

All heavy ML dependencies (torch, torchaudio) are checked lazily so this module
runs offline with only the Python standard library and numpy.
"""

from __future__ import annotations

import importlib.util
import wave
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[2]
AASIST_REPO_DIR = PROJECT_ROOT / "third_party" / "aasist"

AASIST_L_PARAM_COUNT = 85_306
_AUDIO_EXTENSIONS = {".wav", ".mp3", ".flac", ".m4a", ".ogg", ".aac", ".opus", ".wma"}
_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
_WEIGHT_SUFFIXES = (".pth", ".pt", ".ckpt")


def _find_aasist_weights(repo_dir: Path) -> List[Path]:
    """Locate candidate AASIST checkpoint weight files if the repo is present."""
    if not repo_dir.is_dir():
        return []
    candidates: List[Path] = []
    for search_dir in (repo_dir / "models" / "weights", repo_dir):
        if not search_dir.is_dir():
            continue
        for p in search_dir.glob("*"):
            if p.is_file() and p.suffix.lower() in _WEIGHT_SUFFIXES:
                candidates.append(p)
        if candidates:
            break
    return sorted(candidates)


def _check_availability() -> Dict[str, Any]:
    """Check lazily whether PyTorch, the AASIST repo, and weights are available."""
    torch_available = importlib.util.find_spec("torch") is not None
    repo_present = AASIST_REPO_DIR.is_dir()
    weights = _find_aasist_weights(AASIST_REPO_DIR)
    return {
        "torch_available": torch_available,
        "repo_present": repo_present,
        "weights_found": [str(p) for p in weights],
        "neural_ready": torch_available and repo_present and bool(weights),
    }


def _analyze_wav_heuristic(target: Path) -> Dict[str, Any]:
    """Compute lightweight acoustic energy and zero-crossing stats from a PCM WAV."""
    import numpy as np

    with wave.open(str(target), "rb") as wf:
        channels = wf.getnchannels()
        sample_width = wf.getsampwidth()
        sample_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw_bytes = wf.readframes(n_frames)

    duration_sec = (n_frames / float(sample_rate)) if sample_rate > 0 else 0.0
    if sample_width == 1:
        samples = (np.frombuffer(raw_bytes, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sample_width == 2:
        samples = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    elif sample_width == 4:
        samples = np.frombuffer(raw_bytes, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        return {
            "sample_rate": sample_rate,
            "channels": channels,
            "sample_width_bytes": sample_width,
            "frame_count": n_frames,
            "duration_sec": round(duration_sec, 4),
            "note": f"Unsupported PCM sample width ({sample_width} bytes) for stdlib heuristic.",
        }

    if samples.size == 0:
        return {
            "sample_rate": sample_rate,
            "channels": channels,
            "sample_width_bytes": sample_width,
            "frame_count": 0,
            "duration_sec": 0.0,
            "rms_energy": 0.0,
            "peak_amplitude": 0.0,
            "zero_crossing_rate": 0.0,
            "silence_ratio": 1.0,
            "dynamic_range_db": 0.0,
            "clipped_ratio": 0.0,
            "heuristic_risk_score": 0.0,
        }

    if channels > 1:
        usable = (samples.size // channels) * channels
        mono = samples[:usable].reshape(-1, channels).mean(axis=1)
    else:
        mono = samples

    rms = float(np.sqrt(np.mean(mono ** 2)))
    peak = float(np.max(np.abs(mono)))
    if mono.size > 1:
        signs = np.signbit(mono)
        zcr = float(np.mean(signs[1:] != signs[:-1]))
    else:
        zcr = 0.0

    silence_ratio = float(np.mean(np.abs(mono) < 0.01))
    clipped_ratio = float(np.mean(np.abs(mono) >= 0.995))
    eps = 1e-9
    dynamic_range_db = float(20.0 * np.log10((peak + eps) / (rms + eps)))

    # Transparent screening heuristic (NOT a neural deepfake score).
    # Flags extreme silence padding, unusually high ZCR noise, or heavy clipping.
    zcr_component = min(1.0, zcr / 0.35)
    silence_component = 1.0 if silence_ratio > 0.85 else max(0.0, (silence_ratio - 0.5) / 0.5)
    clip_component = min(1.0, clipped_ratio / 0.05)
    heuristic_score = round(
        float(min(1.0, 0.45 * zcr_component + 0.35 * silence_component + 0.20 * clip_component)),
        4,
    )

    return {
        "sample_rate": sample_rate,
        "channels": channels,
        "sample_width_bytes": sample_width,
        "frame_count": n_frames,
        "duration_sec": round(duration_sec, 4),
        "rms_energy": round(rms, 6),
        "peak_amplitude": round(peak, 6),
        "zero_crossing_rate": round(zcr, 6),
        "silence_ratio": round(silence_ratio, 6),
        "dynamic_range_db": round(dynamic_range_db, 2),
        "clipped_ratio": round(clipped_ratio, 6),
        "heuristic_risk_score": heuristic_score,
    }


def analyze_audio(path: Path) -> Dict[str, Any]:
    """Analyze an audio file using AASIST-L when ready, or offline heuristic telemetry."""
    target = Path(path).expanduser().resolve()
    availability = _check_availability()
    ext = target.suffix.lower()

    base_info: Dict[str, Any] = {
        "model": "clovaai/aasist (AASIST-L)",
        "model_params": AASIST_L_PARAM_COUNT,
        "license": "MIT",
        "loaded": False,
        "availability": availability,
    }

    if not target.is_file():
        return {
            **base_info,
            "engine_mode": "error_file_not_found",
            "risk_score": None,
            "error": f"File not found: {target}",
        }

    if ext in _VIDEO_EXTENSIONS:
        return {
            **base_info,
            "engine_mode": "skipped_non_audio",
            "risk_score": None,
            "note": (
                "Video container provided; extract the PCM .wav audio track "
                "(e.g. via ffmpeg) to run offline acoustic screening or AASIST-L."
            ),
        }

    if ext not in _AUDIO_EXTENSIONS:
        return {
            **base_info,
            "engine_mode": "skipped_non_audio",
            "risk_score": None,
            "note": f"Non-audio input ({ext or 'no extension'}); AASIST-L audio engine skipped.",
        }

    if ext == ".wav":
        try:
            features = _analyze_wav_heuristic(target)
        except Exception as exc:
            return {
                **base_info,
                "engine_mode": "heuristic_offline",
                "risk_score": None,
                "error": f"Failed to decode WAV: {exc}",
            }

        risk = features.pop("heuristic_risk_score", None)
        mode = (
            "aasist_weights_detected_pending_adapter"
            if availability["neural_ready"]
            else "heuristic_offline"
        )
        return {
            **base_info,
            "engine_mode": mode,
            "risk_score": risk,
            "features": features,
            "disclaimer": (
                "Offline acoustic heuristic (RMS energy, ZCR, silence, clipping). "
                "PyTorch/AASIST-L neural inference is not active; do not interpret "
                "this screening indicator as neural-network deepfake accuracy."
            ),
        }

    # Compressed audio format without ffmpeg/torchaudio decoding.
    return {
        **base_info,
        "engine_mode": "heuristic_offline",
        "risk_score": None,
        "features": {
            "format": ext.lstrip("."),
            "file_size_bytes": target.stat().st_size,
        },
        "disclaimer": (
            "Compressed audio detected without ffmpeg/torchaudio decoding. "
            "Convert to PCM .wav for offline acoustic telemetry, or attach PyTorch + AASIST-L weights."
        ),
    }

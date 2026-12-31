"""Multi-model live audio deepfake detection engine for VeriTrace DF.

Combines:
1. clovaai/aasist (AASIST-L, 85,306 params, MIT License) loaded natively from
   third_party/aasist/models/weights/AASIST-L.pth (ASVspoof 2019 LA 0.99% EER).
2. MelodyMachine/Deepfake-audio-detection-V2 (Wav2Vec2-base fine-tuned) via
   Hugging Face Transformers for strong cross-dataset voice-clone generalization.

Gracefully falls back to offline acoustic telemetry if ML packages or codecs
are unavailable.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[2]
AASIST_REPO_DIR = PROJECT_ROOT / "third_party" / "aasist"
AASIST_CONF_PATH = AASIST_REPO_DIR / "config" / "AASIST-L.conf"
AASIST_WEIGHTS_PATH = AASIST_REPO_DIR / "models" / "weights" / "AASIST-L.pth"
HF_AUDIO_MODEL_ID = "MelodyMachine/Deepfake-audio-detection-V2"

AASIST_L_PARAM_COUNT = 85_306
AASIST_TARGET_SR = 16_000
AASIST_NB_SAMP = 64_600
_AUDIO_EXTENSIONS = {".wav", ".mp3", ".flac", ".m4a", ".ogg", ".aac", ".opus", ".wma"}
_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}

# Process-level warm model caches
_AASIST_CACHE: Dict[str, Any] = {"attempted": False, "model": None, "error": None}
_HF_AUDIO_CACHE: Dict[str, Any] = {"attempted": False, "pipe": None, "error": None}


def _check_availability() -> Dict[str, Any]:
    """Check lazily whether PyTorch, Transformers, AASIST weights, and decoders exist."""
    torch_ok = importlib.util.find_spec("torch") is not None
    transformers_ok = importlib.util.find_spec("transformers") is not None
    soundfile_ok = importlib.util.find_spec("soundfile") is not None
    aasist_ok = AASIST_REPO_DIR.is_dir() and AASIST_WEIGHTS_PATH.is_file() and AASIST_CONF_PATH.is_file()
    return {
        "torch_available": torch_ok,
        "transformers_available": transformers_ok,
        "soundfile_available": soundfile_ok,
        "aasist_weights_present": aasist_ok,
        "aasist_loaded": _AASIST_CACHE["model"] is not None,
        "hf_wav2vec2_loaded": _HF_AUDIO_CACHE["pipe"] is not None,
        "neural_ready": torch_ok and (aasist_ok or transformers_ok),
    }


def _resample_linear(samples: Any, orig_sr: int, target_sr: int) -> Any:
    """Fast pure-numpy linear resampler (avoids heavy librosa dependency)."""
    import numpy as np

    if orig_sr == target_sr or samples.size == 0:
        return samples.astype(np.float32)
    duration = samples.size / float(orig_sr)
    target_len = max(1, int(round(duration * target_sr)))
    x_old = np.linspace(0.0, 1.0, num=samples.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
    return np.interp(x_new, x_old, samples).astype(np.float32)


def _load_audio_mono(target: Path, target_sr: int = AASIST_TARGET_SR) -> Tuple[Any, int, float]:
    """Decode audio file to mono float32 array in [-1, 1] resampled to target_sr."""
    import numpy as np

    ext = target.suffix.lower()
    if ext in _VIDEO_EXTENSIONS and shutil.which("ffmpeg"):
        with tempfile.TemporaryDirectory(prefix="vt_aud_") as tmp_dir:
            wav_path = Path(tmp_dir) / "extracted.wav"
            cmd = [
                "ffmpeg", "-y", "-i", str(target),
                "-vn", "-ac", "1", "-ar", str(target_sr), "-t", "30",
                "-loglevel", "error", str(wav_path),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if proc.returncode == 0 and wav_path.is_file() and wav_path.stat().st_size > 100:
                return _load_audio_mono(wav_path, target_sr=target_sr)

    if ext == ".wav":
        with wave.open(str(target), "rb") as wf:
            channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            orig_sr = wf.getframerate()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
        if sample_width == 1:
            arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
        elif sample_width == 2:
            arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        elif sample_width == 4:
            arr = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
        else:
            raise ValueError(f"Unsupported WAV sample width: {sample_width} bytes")
        if channels > 1:
            usable = (arr.size // channels) * channels
            arr = arr[:usable].reshape(-1, channels).mean(axis=1)
        duration = float(arr.size) / float(orig_sr) if orig_sr > 0 else 0.0
        return _resample_linear(arr, orig_sr, target_sr), target_sr, duration

    # Try soundfile for flac/ogg/mp3/etc.
    if importlib.util.find_spec("soundfile") is not None:
        import soundfile as sf

        data, orig_sr = sf.read(str(target), dtype="float32", always_2d=True)
        mono = data.mean(axis=1)
        duration = float(mono.size) / float(orig_sr) if orig_sr > 0 else 0.0
        return _resample_linear(mono, int(orig_sr), target_sr), target_sr, duration

    # Try torchaudio fallback
    if importlib.util.find_spec("torchaudio") is not None:
        import torchaudio

        wav, orig_sr = torchaudio.load(str(target))
        mono = wav.mean(dim=0).numpy().astype(np.float32)
        duration = float(mono.size) / float(orig_sr) if orig_sr > 0 else 0.0
        return _resample_linear(mono, int(orig_sr), target_sr), target_sr, duration

    raise RuntimeError(f"Cannot decode '{ext}' without soundfile/torchaudio/ffmpeg.")


def _load_aasist_model() -> Optional[Any]:
    """Lazily instantiate and cache clovaai/aasist AASIST-L on CPU."""
    if _AASIST_CACHE["attempted"]:
        return _AASIST_CACHE["model"]
    _AASIST_CACHE["attempted"] = True
    if not (AASIST_REPO_DIR.is_dir() and AASIST_WEIGHTS_PATH.is_file() and AASIST_CONF_PATH.is_file()):
        _AASIST_CACHE["error"] = "AASIST-L files missing in third_party/aasist/"
        return None
    try:
        import torch

        if str(AASIST_REPO_DIR) not in sys.path:
            sys.path.insert(0, str(AASIST_REPO_DIR))
        from models.AASIST import Model as AASISTModel  # type: ignore

        conf = json.loads(AASIST_CONF_PATH.read_text(encoding="utf-8"))
        model = AASISTModel(conf["model_config"])
        state = torch.load(str(AASIST_WEIGHTS_PATH), map_location="cpu", weights_only=False)
        model.load_state_dict(state)
        model.eval()
        _AASIST_CACHE["model"] = model
        return model
    except Exception as exc:
        _AASIST_CACHE["error"] = str(exc)
        return None


def _run_aasist_inference(mono_16k: Any) -> Dict[str, Any]:
    """Score a 16 kHz mono waveform across sliding 64,600-sample windows via AASIST-L."""
    import numpy as np
    import torch

    model = _load_aasist_model()
    if model is None:
        return {"loaded": False, "model": "clovaai/aasist (AASIST-L)", "error": _AASIST_CACHE["error"]}

    if mono_16k.size == 0:
        return {"loaded": True, "model": "clovaai/aasist (AASIST-L)", "risk_score": 0.0, "windows": 0}

    # Build windows of exact length AASIST_NB_SAMP (64600 samples ~4.04s)
    windows: List[Any] = []
    if mono_16k.size <= AASIST_NB_SAMP:
        num_repeats = int(np.ceil(AASIST_NB_SAMP / float(mono_16k.size)))
        padded = np.tile(mono_16k, num_repeats)[:AASIST_NB_SAMP]
        windows.append(padded)
    else:
        step = AASIST_NB_SAMP // 2
        for start in range(0, mono_16k.size - AASIST_NB_SAMP + 1, step):
            windows.append(mono_16k[start : start + AASIST_NB_SAMP])
            if len(windows) >= 8:
                break
        if len(windows) < 8 and (mono_16k.size % step != 0):
            windows.append(mono_16k[-AASIST_NB_SAMP:])

    scores: List[float] = []
    with torch.no_grad():
        for w in windows:
            tensor = torch.from_numpy(w.astype(np.float32)).unsqueeze(0)
            _, logits = model(tensor)
            # Per clovaai/aasist/main.py: index 0 = spoof (fake), index 1 = bonafide (real)
            probs = torch.softmax(logits, dim=-1).squeeze(0).cpu().numpy()
            scores.append(float(probs[0]))

    fake_prob = float(np.mean(scores))
    return {
        "loaded": True,
        "model": "clovaai/aasist (AASIST-L)",
        "license": "MIT",
        "params": AASIST_L_PARAM_COUNT,
        "risk_score": round(fake_prob, 4),
        "real_score": round(1.0 - fake_prob, 4),
        "label": "FAKE" if fake_prob >= 0.5 else "REAL",
        "windows": len(scores),
        "window_scores": [round(s, 4) for s in scores],
    }


def _load_hf_audio_pipe() -> Optional[Any]:
    """Lazily load and cache MelodyMachine/Deepfake-audio-detection-V2."""
    if _HF_AUDIO_CACHE["attempted"]:
        return _HF_AUDIO_CACHE["pipe"]
    _HF_AUDIO_CACHE["attempted"] = True
    if importlib.util.find_spec("transformers") is None or importlib.util.find_spec("torch") is None:
        _HF_AUDIO_CACHE["error"] = "transformers/torch not installed"
        return None
    try:
        from transformers import AutoFeatureExtractor, AutoModelForAudioClassification
        import torch

        extractor = AutoFeatureExtractor.from_pretrained(HF_AUDIO_MODEL_ID)
        model = AutoModelForAudioClassification.from_pretrained(HF_AUDIO_MODEL_ID)
        model.eval()
        _HF_AUDIO_CACHE["pipe"] = (extractor, model, torch)
        return _HF_AUDIO_CACHE["pipe"]
    except Exception as exc:
        _HF_AUDIO_CACHE["error"] = str(exc)
        return None


def _run_hf_audio_inference(mono_16k: Any) -> Dict[str, Any]:
    """Score up to 15 seconds of 16 kHz audio via Wav2Vec2 deepfake classifier."""
    loaded = _load_hf_audio_pipe()
    if loaded is None:
        return {"loaded": False, "model": HF_AUDIO_MODEL_ID, "error": _HF_AUDIO_CACHE["error"]}
    extractor, model, torch = loaded
    try:
        # Cap at 15 seconds for responsive CPU latency
        clip = mono_16k[: 16_000 * 15]
        inputs = extractor(clip, sampling_rate=16_000, return_tensors="pt", padding=True)
        with torch.no_grad():
            logits = model(**inputs).logits
            probs = torch.softmax(logits, dim=-1).squeeze(0).cpu().numpy()

        id2label = getattr(model.config, "id2label", {}) or {}
        fake_prob = 0.0
        for idx, p in enumerate(probs):
            lbl = str(id2label.get(idx, "")).lower()
            if any(k in lbl for k in ("fake", "spoof", "deepfake", "synthetic", "ai")):
                fake_prob += float(p)
        if not any(
            any(k in str(v).lower() for k in ("fake", "spoof", "deepfake", "synthetic", "ai"))
            for v in id2label.values()
        ):
            fake_prob = float(probs[0]) if len(probs) >= 2 else float(probs[0])

        return {
            "loaded": True,
            "model": HF_AUDIO_MODEL_ID,
            "architecture": "Wav2Vec2-base",
            "risk_score": round(min(1.0, max(0.0, fake_prob)), 4),
            "real_score": round(min(1.0, max(0.0, 1.0 - fake_prob)), 4),
            "label": "FAKE" if fake_prob >= 0.5 else "REAL",
        }
    except Exception as exc:
        return {"loaded": False, "model": HF_AUDIO_MODEL_ID, "error": str(exc)}


def _compute_acoustic_features(mono: Any, sr: int, duration: float) -> Dict[str, Any]:
    """Compute transparent signal-level telemetry alongside neural predictions."""
    import numpy as np

    if mono.size == 0:
        return {"sample_rate": sr, "duration_sec": 0.0, "rms_energy": 0.0}
    rms = float(np.sqrt(np.mean(mono ** 2)))
    peak = float(np.max(np.abs(mono)))
    zcr = float(np.mean(np.signbit(mono[1:]) != np.signbit(mono[:-1]))) if mono.size > 1 else 0.0
    silence_ratio = float(np.mean(np.abs(mono) < 0.01))
    clipped_ratio = float(np.mean(np.abs(mono) >= 0.995))
    return {
        "sample_rate": sr,
        "duration_sec": round(duration, 3),
        "rms_energy": round(rms, 6),
        "peak_amplitude": round(peak, 6),
        "zero_crossing_rate": round(zcr, 6),
        "silence_ratio": round(silence_ratio, 4),
        "clipped_ratio": round(clipped_ratio, 6),
    }


def analyze_audio(path: Path, enable_hf_wav2vec2: bool = True) -> Dict[str, Any]:
    """Run live multi-model audio deepfake ensemble (AASIST-L + Wav2Vec2)."""
    target = Path(path).expanduser().resolve()
    availability = _check_availability()
    ext = target.suffix.lower()

    if not target.is_file():
        return {
            "model": "Audio Ensemble (AASIST-L + Wav2Vec2)",
            "loaded": False,
            "engine_mode": "error_file_not_found",
            "risk_score": None,
            "error": f"File not found: {target}",
            "availability": availability,
        }

    if ext in _VIDEO_EXTENSIONS and not shutil.which("ffmpeg"):
        return {
            "model": "Audio Ensemble (AASIST-L + Wav2Vec2)",
            "loaded": availability["neural_ready"],
            "engine_mode": "skipped_video_container",
            "risk_score": None,
            "note": (
                "ffmpeg not found on PATH; extract the audio track as .wav/.mp3 "
                "and upload it to run AASIST-L + Wav2Vec2 voice-clone detection."
            ),
            "availability": availability,
        }

    if ext not in _AUDIO_EXTENSIONS and ext not in _VIDEO_EXTENSIONS:
        return {
            "model": "Audio Ensemble (AASIST-L + Wav2Vec2)",
            "loaded": availability["neural_ready"],
            "engine_mode": "skipped_non_audio",
            "risk_score": None,
            "note": f"Non-audio input ({ext or 'no extension'}); audio AI ensemble skipped.",
            "availability": availability,
        }

    try:
        mono_16k, sr, duration = _load_audio_mono(target, AASIST_TARGET_SR)
    except Exception as exc:
        return {
            "model": "Audio Ensemble (AASIST-L + Wav2Vec2)",
            "loaded": False,
            "engine_mode": "decode_error",
            "risk_score": None,
            "error": f"Failed to decode audio: {exc}",
            "availability": availability,
        }

    features = _compute_acoustic_features(mono_16k, sr, duration)
    sub_models: List[Dict[str, Any]] = []
    if availability["torch_available"]:
        sub_models.append(_run_aasist_inference(mono_16k))
        if enable_hf_wav2vec2 and availability["transformers_available"]:
            sub_models.append(_run_hf_audio_inference(mono_16k))

    scored = [m["risk_score"] for m in sub_models if m.get("loaded") and isinstance(m.get("risk_score"), (int, float))]
    if scored:
        ensemble_risk = round(float(sum(scored) / len(scored)), 4)
        return {
            "model": "Audio Ensemble (AASIST-L + Wav2Vec2)",
            "license": "MIT (AASIST-L) + HF Model Terms (Wav2Vec2)",
            "loaded": True,
            "engine_mode": "neural_ensemble_live",
            "risk_score": ensemble_risk,
            "real_score": round(1.0 - ensemble_risk, 4),
            "label": "FAKE" if ensemble_risk >= 0.5 else "REAL",
            "sub_models": sub_models,
            "features": features,
            "availability": _check_availability(),
        }

    # Offline signal heuristic fallback if torch failed/absent
    zcr_comp = min(1.0, features.get("zero_crossing_rate", 0.0) / 0.35)
    sil_comp = max(0.0, (features.get("silence_ratio", 0.0) - 0.5) / 0.5)
    clip_comp = min(1.0, features.get("clipped_ratio", 0.0) / 0.05)
    fallback_risk = round(min(1.0, 0.45 * zcr_comp + 0.35 * sil_comp + 0.20 * clip_comp), 4)
    return {
        "model": "clovaai/aasist (AASIST-L) fallback",
        "loaded": False,
        "engine_mode": "heuristic_offline",
        "risk_score": fallback_risk,
        "sub_models": sub_models,
        "features": features,
        "availability": _check_availability(),
        "disclaimer": "Neural audio inference unavailable; returned signal-level heuristic only.",
    }

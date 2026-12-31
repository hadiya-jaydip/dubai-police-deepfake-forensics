"""Deep Layer-3 Audio Forensics Extraction for VeriTrace DF.

Implements read-only, evidence-safe forensic analysis for audio files:
1. Pre-decode SHA-256 hashing on untouched original bytes (first rule).
2. Safe Audio Loader (stdlib ``wave`` for PCM WAV + ``ffmpeg`` fallback to
   16 kHz mono float32 PCM inside a ``TemporaryDirectory`` cleaned in ``finally``).
3. Waveform & Phase Analysis (peak/RMS, clipping, digital-silence ``== 0`` drops
   >= 20 ms, rolling noise-floor shift detection, splice phase discontinuities).
4. STFT Spectrogram Analysis (dB magnitude spectrogram, brick-wall high-frequency
   cutoff detection, vertical spectral-flux splice markers, Pillow viridis PNG
   data URL without matplotlib).
5. ENF (Electric Network Frequency) peak tracker for 50 Hz (Europe/India/UAE)
   and 60 Hz (North America) with explicit utility-log verification caveat.
6. Non-destructive forensic enhancement specs + binary C2PA / AI / editor tag scan.

No absolute local filesystem paths are emitted in returned dictionaries.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import re
import shutil
import struct
import subprocess
import tempfile
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

try:
    from scipy import signal as sp_signal

    _HAS_SCIPY = True
except ImportError:  # pragma: no cover
    sp_signal = None  # type: ignore[assignment]
    _HAS_SCIPY = False


ANALYSIS_SR = 16000
MAX_NATIVE_HF_SR = 48000
MAX_HF_SCAN_SECONDS = 45.0
MAX_BYTES_SCAN_HEAD = 4 * 1024 * 1024
MAX_BYTES_SCAN_TAIL = 2 * 1024 * 1024
MAX_SILENCE_SEGMENTS = 50
MAX_DISCONTINUITIES = 50
MAX_NOISE_SHIFTS = 30
MAX_FLUX_SPIKES = 40
MAX_ENF_TRACK_POINTS = 120
MAX_STRING_HITS = 80
SILENCE_MIN_MS = 20.0
CLIPPING_THRESHOLD = 0.999

ENF_DISCLAIMER = (
    "ENF timestamp verification requires matching the extracted frequency trace "
    "against external utility grid reference logs for that specific region and "
    "timeframe. Standalone analysis reports grid-hum presence, frequency "
    "stability, and splice-jump candidates only."
)

# Tag catalog for binary metadata / C2PA / TTS / editing software scanning.
_TAG_PATTERNS: List[Tuple[str, str, re.Pattern[bytes]]] = [
    ("c2pa", "C2PA", re.compile(rb"\bc2pa\b", re.IGNORECASE)),
    ("c2pa", "JUMBF", re.compile(rb"\bjumb(?:f)?\b", re.IGNORECASE)),
    ("c2pa", "c2ma", re.compile(rb"\bc2ma\b", re.IGNORECASE)),
    ("c2pa", "c2cl", re.compile(rb"\bc2cl\b", re.IGNORECASE)),
    ("c2pa", "Content Credentials", re.compile(rb"content\s+credentials", re.IGNORECASE)),
    ("c2pa", "contentauth", re.compile(rb"contentauth", re.IGNORECASE)),
    ("tts_ai", "ElevenLabs", re.compile(rb"eleven\s*labs", re.IGNORECASE)),
    ("tts_ai", "Suno", re.compile(rb"\bsuno(?:\s*ai)?\b", re.IGNORECASE)),
    ("tts_ai", "Udio", re.compile(rb"\budio\b", re.IGNORECASE)),
    ("tts_ai", "PlayHT", re.compile(rb"play\.?\s*ht", re.IGNORECASE)),
    ("tts_ai", "Murf", re.compile(rb"\bmurf(?:\s*ai)?\b", re.IGNORECASE)),
    ("tts_ai", "Resemble AI", re.compile(rb"resemble\s*ai", re.IGNORECASE)),
    ("tts_ai", "Descript", re.compile(rb"\bdescript\b", re.IGNORECASE)),
    ("tts_ai", "Coqui/XTTS", re.compile(rb"\b(?:coqui|xtts)\b", re.IGNORECASE)),
    ("tts_ai", "Tortoise TTS", re.compile(rb"tortoise[-_\s]*tts", re.IGNORECASE)),
    ("tts_ai", "Bark", re.compile(rb"\bbark\s*tts\b", re.IGNORECASE)),
    ("tts_ai", "OpenAI", re.compile(rb"\bopenai\b", re.IGNORECASE)),
    ("tts_ai", "Whisper", re.compile(rb"\bwhisper\b", re.IGNORECASE)),
    ("tts_ai", "RVC", re.compile(rb"\brvc[-_\s]*v?\d\b", re.IGNORECASE)),
    ("audio_editor", "Audacity", re.compile(rb"\baudacity\b", re.IGNORECASE)),
    ("audio_editor", "Adobe Audition", re.compile(rb"adobe\s+audition|\baudition\b", re.IGNORECASE)),
    ("audio_editor", "FL Studio", re.compile(rb"fl\s*studio", re.IGNORECASE)),
    ("audio_editor", "Logic Pro", re.compile(rb"logic\s*pro", re.IGNORECASE)),
    ("audio_editor", "Pro Tools", re.compile(rb"pro\s*tools", re.IGNORECASE)),
    ("audio_editor", "GarageBand", re.compile(rb"garageband", re.IGNORECASE)),
    ("audio_editor", "Ableton", re.compile(rb"\bableton\b", re.IGNORECASE)),
    ("audio_editor", "REAPER", re.compile(rb"\breaper\b", re.IGNORECASE)),
    ("audio_editor", "iZotope RX", re.compile(rb"izotope|rx\s*\d+", re.IGNORECASE)),
    ("audio_editor", "Adobe Premiere", re.compile(rb"premiere\s*pro", re.IGNORECASE)),
    ("audio_editor", "CapCut", re.compile(rb"\bcapcut\b", re.IGNORECASE)),
    ("audio_editor", "DaVinci Resolve", re.compile(rb"davinci\s*resolve", re.IGNORECASE)),
    ("encoder", "FFmpeg", re.compile(rb"\bffmpeg\b", re.IGNORECASE)),
    ("encoder", "Lavf", re.compile(rb"Lavf\d+[\.\d]*")),
    ("encoder", "Lavc", re.compile(rb"Lavc\d+[\.\d]*")),
    ("encoder", "LAME", re.compile(rb"LAME\d*[\.\d]*")),
    ("encoder", "SoX", re.compile(rb"\bSoX\b")),
    ("encoder", "libopus", re.compile(rb"libopus", re.IGNORECASE)),
    ("encoder", "libvorbis", re.compile(rb"libvorbis", re.IGNORECASE)),
    ("encoder", "libsndfile", re.compile(rb"libsndfile", re.IGNORECASE)),
]

# Viridis-inspired RGB control points (0.0 .. 1.0)
_VIRIDIS_STOPS = np.array(
    [
        [68, 1, 84],
        [72, 40, 120],
        [62, 74, 137],
        [49, 104, 142],
        [38, 130, 142],
        [31, 158, 137],
        [53, 183, 121],
        [109, 205, 89],
        [180, 222, 44],
        [253, 231, 37],
    ],
    dtype=np.float32,
)


def _safe_float(val: Any, ndigits: int = 6, default: float = 0.0) -> float:
    """Convert numeric scalar to finite JSON-safe Python float."""
    try:
        f = float(val)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(f):
        return default
    return round(f, ndigits)


def _dbfs(amp: float, floor_db: float = -120.0) -> float:
    """Convert linear amplitude to dBFS safely."""
    if amp <= 1e-12:
        return floor_db
    return float(max(floor_db, 20.0 * math.log10(amp)))


def _sanitize_error(message: str, target_path: Optional[Path] = None) -> str:
    """Strip absolute local path prefixes from error text."""
    text = str(message)
    if target_path is not None:
        text = text.replace(str(target_path), target_path.name)
        text = text.replace(str(target_path).replace("\\", "/"), target_path.name)
        text = text.replace(str(target_path.parent), "<dir>")
        text = text.replace(str(target_path.parent).replace("\\", "/"), "<dir>")
    text = re.sub(r"[A-Za-z]:[\\/][^\s\"']+", "<path>", text)
    text = re.sub(r"/(?:Users|home|tmp|var|private)/[^\s\"']+", "<path>", text)
    return text


def _sha256_read_only(path: Path, chunk_size: int = 1024 * 1024) -> Tuple[str, int]:
    """Compute SHA-256 hash and exact byte size using strictly read-only reads."""
    digest = hashlib.sha256()
    total_bytes = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
            total_bytes += len(chunk)
    return digest.hexdigest(), total_bytes


def _resample_audio(samples: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    """Resample 1D float32 audio cleanly from src_sr to dst_sr."""
    if src_sr == dst_sr or samples.size == 0:
        return samples.astype(np.float32, copy=False)
    if _HAS_SCIPY and sp_signal is not None:
        g = math.gcd(int(src_sr), int(dst_sr))
        up = int(dst_sr) // g
        down = int(src_sr) // g
        if up <= 1000 and down <= 1000:
            out = sp_signal.resample_poly(samples.astype(np.float64), up, down)
            return out.astype(np.float32)
    duration = samples.size / float(src_sr)
    out_len = max(1, int(round(duration * dst_sr)))
    x_old = np.linspace(0.0, 1.0, num=samples.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=out_len, endpoint=False)
    return np.interp(x_new, x_old, samples).astype(np.float32)


def _decode_wav_stdlib(path: Path) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Decode uncompressed integer PCM WAV strictly via Python stdlib ``wave``."""
    with wave.open(str(path), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        n_frames = wf.getnframes()
        comptype = wf.getcomptype()
        if comptype != "NONE":
            raise wave.Error(f"Compressed WAV subtype unsupported by stdlib wave: {comptype}")
        if sampwidth not in (1, 2, 3, 4):
            raise wave.Error(f"Unsupported WAV sample width: {sampwidth}")
        if n_channels < 1 or framerate < 1:
            raise wave.Error("Invalid WAV channel count or sample rate")
        raw = wf.readframes(n_frames)

    if not raw:
        return np.zeros(0, dtype=np.float32), {
            "loader": "stdlib_wave",
            "original_sample_rate_hz": int(framerate),
            "original_channels": int(n_channels),
            "sample_width_bytes": int(sampwidth),
            "codec": f"pcm_{sampwidth * 8}",
            "native_frames": 0,
        }

    if sampwidth == 1:
        arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sampwidth == 2:
        arr = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif sampwidth == 3:
        b = np.frombuffer(raw, dtype=np.uint8)
        usable = (b.size // 3) * 3
        b = b[:usable].reshape(-1, 3).astype(np.int32)
        val = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        val = np.where(val & 0x800000, val - 0x1000000, val)
        arr = val.astype(np.float32) / 8388608.0
    else:  # 4-byte signed int PCM
        arr = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0

    usable_samples = (arr.size // n_channels) * n_channels
    if usable_samples == 0:
        mono = np.zeros(0, dtype=np.float32)
    else:
        arr = arr[:usable_samples].reshape(-1, n_channels)
        mono = arr.mean(axis=1).astype(np.float32) if n_channels > 1 else arr[:, 0].astype(np.float32)

    meta = {
        "loader": "stdlib_wave",
        "original_sample_rate_hz": int(framerate),
        "original_channels": int(n_channels),
        "sample_width_bytes": int(sampwidth),
        "codec": f"pcm_{'u' if sampwidth == 1 else 's'}{sampwidth * 8}le",
        "native_frames": int(mono.size),
    }
    return mono, meta


def _probe_audio_ffprobe(path: Path) -> Dict[str, Any]:
    """Query basic audio stream metadata using ffprobe if available."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {}
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-select_streams",
        "a:0",
        "-show_entries",
        "stream=codec_name,sample_rate,channels,bit_rate,duration:format=format_name,bit_rate,duration",
        "-of",
        "json",
        str(path),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=False)
        if proc.returncode != 0 or not proc.stdout.strip():
            return {}
        data = json.loads(proc.stdout)
        streams = data.get("streams") or []
        stream = streams[0] if streams else {}
        fmt = data.get("format") or {}
        out: Dict[str, Any] = {}
        if stream.get("codec_name"):
            out["codec"] = str(stream["codec_name"])
        if stream.get("sample_rate"):
            out["original_sample_rate_hz"] = int(stream["sample_rate"])
        if stream.get("channels"):
            out["original_channels"] = int(stream["channels"])
        if fmt.get("format_name"):
            out["container_format"] = str(fmt["format_name"])
        br = stream.get("bit_rate") or fmt.get("bit_rate")
        if br:
            try:
                out["bit_rate_bps"] = int(br)
            except ValueError:
                pass
        return out
    except Exception:
        return {}


def _decode_with_ffmpeg(
    path: Path,
    target_sr: int,
    tmp_dir: Path,
    tag: str,
    max_duration_sec: Optional[float] = None,
) -> np.ndarray:
    """Decode input audio via ffmpeg to mono float32 PCM file inside tmp_dir."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is not available on PATH to decode this audio format")
    out_pcm = tmp_dir / f"decoded_{tag}_{target_sr}.f32"
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-i",
        str(path),
    ]
    if max_duration_sec is not None:
        cmd.extend(["-t", f"{max_duration_sec:.2f}"])
    cmd.extend(["-vn", "-ac", "1", "-ar", str(int(target_sr)), "-f", "f32le", str(out_pcm)])
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    if proc.returncode != 0 or not out_pcm.exists():
        err = _sanitize_error(proc.stderr.strip() or f"ffmpeg exited with code {proc.returncode}", path)
        raise RuntimeError(f"ffmpeg decode failed: {err}")
    raw = out_pcm.read_bytes()
    usable = (len(raw) // 4) * 4
    if usable == 0:
        return np.zeros(0, dtype=np.float32)
    return np.frombuffer(raw[:usable], dtype="<f4").copy()


def _load_audio_safe(path: Path) -> Tuple[np.ndarray, int, Optional[np.ndarray], Optional[int], Dict[str, Any]]:
    """Safely load audio as 16 kHz mono float32 PCM plus optional native-rate copy for HF checks.

    Uses stdlib ``wave`` for PCM WAV and ``ffmpeg`` inside a ``TemporaryDirectory``
    explicitly cleaned up in a ``finally`` block for all other formats.
    """
    tmp_dir_obj = tempfile.TemporaryDirectory(prefix="vt_aud_")
    tmp_dir = Path(tmp_dir_obj.name)
    try:
        native_for_hf: Optional[np.ndarray] = None
        native_hf_sr: Optional[int] = None
        meta: Dict[str, Any] = {}

        # Try stdlib wave first for WAV files (zero subprocess overhead).
        wav_error: Optional[str] = None
        if path.suffix.lower() in (".wav", ".wave"):
            try:
                mono_native, meta = _decode_wav_stdlib(path)
                orig_sr = int(meta["original_sample_rate_hz"])
                if orig_sr > ANALYSIS_SR:
                    hf_cap = min(int(mono_native.size), int(orig_sr * MAX_HF_SCAN_SECONDS))
                    native_hf_sr = min(orig_sr, MAX_NATIVE_HF_SR)
                    if orig_sr > MAX_NATIVE_HF_SR:
                        native_for_hf = _resample_audio(mono_native[:hf_cap], orig_sr, native_hf_sr)
                    else:
                        native_for_hf = mono_native[:hf_cap].copy()
                samples_16k = _resample_audio(mono_native, orig_sr, ANALYSIS_SR)
                meta["analysis_sample_rate_hz"] = ANALYSIS_SR
                meta["analysis_samples"] = int(samples_16k.size)
                meta["duration_sec"] = _safe_float(samples_16k.size / float(ANALYSIS_SR), 4)
                return samples_16k, ANALYSIS_SR, native_for_hf, native_hf_sr, meta
            except (wave.Error, EOFError, struct.error, OSError) as exc:
                wav_error = _sanitize_error(str(exc), path)

        # Fallback / non-WAV decode via ffmpeg into isolated TemporaryDirectory.
        probe = _probe_audio_ffprobe(path)
        samples_16k = _decode_with_ffmpeg(path, ANALYSIS_SR, tmp_dir, tag="main")
        orig_sr = int(probe.get("original_sample_rate_hz") or ANALYSIS_SR)

        if orig_sr > ANALYSIS_SR:
            hf_target_sr = min(orig_sr, MAX_NATIVE_HF_SR)
            try:
                native_for_hf = _decode_with_ffmpeg(
                    path,
                    hf_target_sr,
                    tmp_dir,
                    tag="hf",
                    max_duration_sec=MAX_HF_SCAN_SECONDS,
                )
                native_hf_sr = hf_target_sr
            except Exception:
                native_for_hf = None
                native_hf_sr = None

        meta = {
            "loader": "ffmpeg_f32le",
            "original_sample_rate_hz": orig_sr,
            "original_channels": int(probe.get("original_channels") or 1),
            "codec": probe.get("codec", "unknown"),
            "container_format": probe.get("container_format", path.suffix.lstrip(".").lower() or "unknown"),
            "analysis_sample_rate_hz": ANALYSIS_SR,
            "analysis_samples": int(samples_16k.size),
            "duration_sec": _safe_float(samples_16k.size / float(ANALYSIS_SR), 4),
        }
        if "bit_rate_bps" in probe:
            meta["bit_rate_bps"] = probe["bit_rate_bps"]
        if wav_error:
            meta["wav_fallback_reason"] = wav_error
        return samples_16k, ANALYSIS_SR, native_for_hf, native_hf_sr, meta
    finally:
        tmp_dir_obj.cleanup()


def _analyze_waveform_and_phase(samples: np.ndarray, sr: int) -> Dict[str, Any]:
    """Compute amplitude stats, clipping, digital silence drops, noise shifts, and phase splices."""
    n = int(samples.size)
    if n == 0:
        return {
            "sample_count": 0,
            "duration_sec": 0.0,
            "peak_amplitude": 0.0,
            "peak_dbfs": -120.0,
            "rms_amplitude": 0.0,
            "rms_dbfs": -120.0,
            "crest_factor_db": 0.0,
            "dc_offset": 0.0,
            "zero_crossing_rate": 0.0,
            "clipping_sample_count": 0,
            "clipping_sample_pct": 0.0,
            "digital_silence_drops": {
                "threshold": "exact == 0.0",
                "min_duration_ms": SILENCE_MIN_MS,
                "count": 0,
                "total_duration_ms": 0.0,
                "pct_of_audio": 0.0,
                "segments": [],
            },
            "ambient_noise_floor_shifts": {
                "baseline_dbfs": -120.0,
                "min_dbfs": -120.0,
                "max_dbfs": -120.0,
                "std_db": 0.0,
                "shift_count": 0,
                "shifts": [],
            },
            "phase_discontinuities": {
                "count": 0,
                "flagged": False,
                "candidates": [],
            },
        }

    abs_s = np.abs(samples)
    peak = float(np.max(abs_s))
    rms = float(np.sqrt(np.mean(samples.astype(np.float64) ** 2)))
    peak_db = _dbfs(peak)
    rms_db = _dbfs(rms)
    crest_db = peak_db - rms_db if rms > 1e-12 else 0.0
    dc_offset = float(np.mean(samples))

    if n > 1:
        signs = np.signbit(samples)
        zcr = float(np.mean(signs[1:] != signs[:-1]))
    else:
        zcr = 0.0

    clip_count = int(np.sum(abs_s >= CLIPPING_THRESHOLD))
    clip_pct = (clip_count / float(n)) * 100.0

    # Absolute digital silence drops (exact == 0.0 runs >= 20 ms)
    min_zero_samples = max(1, int(round(sr * (SILENCE_MIN_MS / 1000.0))))
    is_zero = samples == 0.0
    padded = np.concatenate(([False], is_zero, [False]))
    diff_z = np.diff(padded.astype(np.int8))
    starts = np.flatnonzero(diff_z == 1)
    ends = np.flatnonzero(diff_z == -1)

    silence_segments: List[Dict[str, Any]] = []
    total_silence_samples = 0
    for s_idx, e_idx in zip(starts.tolist(), ends.tolist()):
        length = e_idx - s_idx
        if length >= min_zero_samples:
            total_silence_samples += length
            if len(silence_segments) < MAX_SILENCE_SEGMENTS:
                silence_segments.append(
                    {
                        "start_sec": _safe_float(s_idx / float(sr), 4),
                        "end_sec": _safe_float(e_idx / float(sr), 4),
                        "duration_ms": _safe_float((length / float(sr)) * 1000.0, 2),
                        "sample_count": int(length),
                    }
                )
    silence_count = int(np.sum((ends - starts) >= min_zero_samples)) if starts.size else 0

    # Rolling ambient noise-floor shift detection
    win_len = max(1, int(round(sr * 0.25)))  # 250 ms
    hop_len = max(1, int(round(sr * 0.125)))  # 125 ms
    noise_shifts: List[Dict[str, Any]] = []
    floor_dbs: List[float] = []
    if n >= win_len * 4:
        frame_times: List[float] = []
        frame_p20_dbs: List[float] = []
        sub_len = max(1, win_len // 10)  # 25 ms sub-frames for local noise floor estimate
        for pos in range(0, n - win_len + 1, hop_len):
            seg = samples[pos : pos + win_len]
            n_sub = seg.size // sub_len
            if n_sub < 2:
                continue
            sub_rms = np.sqrt(np.mean(seg[: n_sub * sub_len].reshape(n_sub, sub_len).astype(np.float64) ** 2, axis=1))
            # 20th percentile tracks ambient floor while resisting transient speech bursts
            p20 = float(np.percentile(sub_rms, 20))
            frame_p20_dbs.append(_dbfs(p20, floor_db=-96.0))
            frame_times.append((pos + win_len * 0.5) / float(sr))

        if len(frame_p20_dbs) >= 6:
            arr_db = np.asarray(frame_p20_dbs, dtype=np.float64)
            floor_dbs = arr_db.tolist()
            # Compare mean floor of trailing vs leading 3-window spans (~0.75 s total)
            span = min(4, max(2, len(arr_db) // 6))
            last_shift_idx = -span * 2
            for i in range(span, len(arr_db) - span):
                before_db = float(np.median(arr_db[i - span : i]))
                after_db = float(np.median(arr_db[i : i + span]))
                delta = after_db - before_db
                if abs(delta) >= 6.0 and (i - last_shift_idx) >= span:
                    # Only keep meaningful transitions (avoid tiny digital-zero rounding)
                    if max(before_db, after_db) > -85.0:
                        noise_shifts.append(
                            {
                                "time_sec": _safe_float(frame_times[i], 3),
                                "before_dbfs": _safe_float(before_db, 2),
                                "after_dbfs": _safe_float(after_db, 2),
                                "delta_db": _safe_float(delta, 2),
                                "direction": "rise" if delta > 0 else "drop",
                            }
                        )
                        last_shift_idx = i
                        if len(noise_shifts) >= MAX_NOISE_SHIFTS:
                            break

    baseline_floor = float(np.median(floor_dbs)) if floor_dbs else -96.0
    min_floor = float(np.min(floor_dbs)) if floor_dbs else -96.0
    max_floor = float(np.max(floor_dbs)) if floor_dbs else -96.0
    std_floor = float(np.std(floor_dbs)) if floor_dbs else 0.0

    # Sharp sample-to-sample phase / amplitude splice discontinuity detection
    discontinuities: List[Dict[str, Any]] = []
    if n >= 16:
        d1 = np.abs(np.diff(samples.astype(np.float64)))
        d2 = np.abs(np.diff(samples.astype(np.float64), n=2))
        med_d1 = float(np.median(d1))
        mad_d1 = float(np.median(np.abs(d1 - med_d1))) * 1.4826
        global_scale_d1 = max(mad_d1, med_d1, 1e-4)

        med_d2 = float(np.median(d2))
        mad_d2 = float(np.median(np.abs(d2 - med_d2))) * 1.4826
        global_scale_d2 = max(mad_d2, med_d2, 1e-4)

        # Combine first-difference jump and second-difference impulse (catches phase flips)
        z_d1 = (d1 - med_d1) / global_scale_d1
        z_d2 = np.zeros_like(d1)
        z_d2[1:] = (d2 - med_d2) / global_scale_d2

        # Scale threshold to the recording's own amplitude so quiet splices are still caught.
        abs_thresh = max(0.05, min(0.30, 0.20 * peak), 8.0 * max(med_d1, 0.005))
        cand_mask = (d1 >= abs_thresh) & ((z_d1 >= 12.0) | (z_d2 >= 16.0))
        cand_indices = np.flatnonzero(cand_mask)

        # Deduplicate hits inside a 5 ms refractory window, keeping strongest jump.
        refractory = max(1, int(round(sr * 0.005)))
        if cand_indices.size > 0:
            grouped: List[int] = []
            cur_best = int(cand_indices[0])
            for idx_raw in cand_indices[1:].tolist():
                idx = int(idx_raw)
                if idx - cur_best <= refractory:
                    if d1[idx] > d1[cur_best]:
                        cur_best = idx
                else:
                    grouped.append(cur_best)
                    cur_best = idx
            grouped.append(cur_best)

            # Sort by magnitude descending when capping so largest splices are preserved, then chronologically.
            grouped.sort(key=lambda i: float(d1[i]), reverse=True)
            selected = sorted(grouped[:MAX_DISCONTINUITIES])
            total_disc = len(grouped)

            for idx in selected:
                local_lo = max(0, idx - 64)
                local_hi = min(d1.size, idx + 64)
                local_med = float(np.median(d1[local_lo:local_hi])) + 1e-6
                local_ratio = float(d1[idx]) / local_med
                prev_val = float(samples[idx])
                next_val = float(samples[idx + 1])
                phase_flip = (prev_val * next_val) < 0 and abs(next_val - prev_val) >= abs_thresh
                discontinuities.append(
                    {
                        "sample_index": int(idx),
                        "time_sec": _safe_float((idx + 1) / float(sr), 4),
                        "delta_amplitude": _safe_float(d1[idx], 4),
                        "local_jump_ratio": _safe_float(local_ratio, 2),
                        "z_score": _safe_float(max(float(z_d1[idx]), float(z_d2[idx])), 2),
                        "zero_crossing_phase_flip": bool(phase_flip),
                    }
                )
        else:
            total_disc = 0
    else:
        total_disc = 0

    return {
        "sample_count": n,
        "duration_sec": _safe_float(n / float(sr), 4),
        "peak_amplitude": _safe_float(peak, 6),
        "peak_dbfs": _safe_float(peak_db, 2),
        "rms_amplitude": _safe_float(rms, 6),
        "rms_dbfs": _safe_float(rms_db, 2),
        "crest_factor_db": _safe_float(crest_db, 2),
        "dc_offset": _safe_float(dc_offset, 6),
        "zero_crossing_rate": _safe_float(zcr, 5),
        "clipping_sample_count": clip_count,
        "clipping_sample_pct": _safe_float(clip_pct, 4),
        "digital_silence_drops": {
            "threshold": "exact == 0.0",
            "min_duration_ms": SILENCE_MIN_MS,
            "count": silence_count,
            "total_duration_ms": _safe_float((total_silence_samples / float(sr)) * 1000.0, 2),
            "pct_of_audio": _safe_float((total_silence_samples / float(n)) * 100.0, 3),
            "segments": silence_segments,
        },
        "ambient_noise_floor_shifts": {
            "baseline_dbfs": _safe_float(baseline_floor, 2),
            "min_dbfs": _safe_float(min_floor, 2),
            "max_dbfs": _safe_float(max_floor, 2),
            "std_db": _safe_float(std_floor, 2),
            "shift_count": len(noise_shifts),
            "shifts": noise_shifts,
        },
        "phase_discontinuities": {
            "count": int(total_disc),
            "flagged": total_disc > 0,
            "candidates": discontinuities,
        },
    }


def _compute_stft_db(
    samples: np.ndarray,
    sr: int,
    n_fft: int = 1024,
    hop_length: int = 256,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute STFT magnitude spectrogram in dB using scipy (or pure-NumPy fallback)."""
    if samples.size < 32:
        freqs = np.linspace(0.0, sr * 0.5, num=max(2, n_fft // 2 + 1))
        times = np.array([0.0], dtype=np.float64)
        spec_db = np.full((freqs.size, 1), -120.0, dtype=np.float32)
        return freqs, times, spec_db

    eff_fft = min(n_fft, 1 << max(6, int(math.floor(math.log2(samples.size)))))
    if eff_fft < 64:
        eff_fft = 64
    eff_hop = min(hop_length, max(16, eff_fft // 4))

    if _HAS_SCIPY and sp_signal is not None:
        freqs, times, zxx = sp_signal.stft(
            samples.astype(np.float32),
            fs=sr,
            window="hann",
            nperseg=eff_fft,
            noverlap=eff_fft - eff_hop,
            boundary="zeros",
            padded=True,
        )
        mag = np.abs(zxx).astype(np.float32)
    else:
        win = np.hanning(eff_fft).astype(np.float32)
        win_norm = float(np.sum(win)) or 1.0
        if samples.size < eff_fft:
            padded = np.pad(samples.astype(np.float32), (0, eff_fft - samples.size))
        else:
            padded = samples.astype(np.float32)
        n_frames = 1 + max(0, (padded.size - eff_fft) // eff_hop)
        frames = np.empty((n_frames, eff_fft), dtype=np.float32)
        for i in range(n_frames):
            s = i * eff_hop
            frames[i] = padded[s : s + eff_fft] * win
        spec = np.fft.rfft(frames, n=eff_fft, axis=1)
        mag = (np.abs(spec).T / win_norm).astype(np.float32)
        freqs = np.fft.rfftfreq(eff_fft, d=1.0 / float(sr))
        times = (np.arange(n_frames, dtype=np.float64) * eff_hop + eff_fft * 0.5) / float(sr)

    spec_db = (20.0 * np.log10(np.maximum(mag, 1e-6))).astype(np.float32)
    return freqs, times, spec_db


def _detect_hf_cutoff(samples: np.ndarray, sr: int) -> Dict[str, Any]:
    """Detect unnatural brick-wall high-frequency cutoffs typical of TTS or lossy re-encoding."""
    nyquist = sr * 0.5
    if samples.size < 512:
        return {
            "inspected_sample_rate_hz": int(sr),
            "nyquist_hz": _safe_float(nyquist, 1),
            "detected_cutoff_hz": None,
            "is_brick_wall": False,
            "cutoff_sharpness_db_per_khz": 0.0,
            "band_drop_db": 0.0,
            "matched_profile": None,
            "likely_cause": "insufficient audio length",
        }

    n_fft = 2048 if sr >= 32000 else 1024
    freqs, _, spec_db = _compute_stft_db(samples, sr, n_fft=n_fft, hop_length=n_fft // 4)
    # 90th percentile per frequency bin resists silent pauses while preserving brick-wall edges
    profile_db = np.percentile(spec_db, 90, axis=1)
    # Smooth lightly (~300 Hz equivalent)
    bin_hz = float(freqs[1] - freqs[0]) if freqs.size > 1 else 1.0
    k_bins = max(3, int(round(180.0 / max(bin_hz, 1.0))))
    if k_bins % 2 == 0:
        k_bins += 1
    if profile_db.size > k_bins:
        kernel = np.ones(k_bins, dtype=np.float64) / k_bins
        smooth_db = np.convolve(profile_db.astype(np.float64), kernel, mode="same")
    else:
        smooth_db = profile_db.astype(np.float64)

    ref_mask = (freqs >= 300.0) & (freqs <= min(3400.0, nyquist * 0.8))
    if not np.any(ref_mask):
        return {
            "inspected_sample_rate_hz": int(sr),
            "nyquist_hz": _safe_float(nyquist, 1),
            "detected_cutoff_hz": None,
            "is_brick_wall": False,
            "cutoff_sharpness_db_per_khz": 0.0,
            "band_drop_db": 0.0,
            "matched_profile": None,
            "likely_cause": "no speech reference band",
        }

    ref_db = float(np.median(smooth_db[ref_mask]))
    active_thresh = ref_db - 26.0
    floor_thresh = ref_db - 36.0

    # Walk down from Nyquist to find highest sustained spectral energy bin above threshold.
    search_mask = freqs >= 1500.0
    search_idxs = np.flatnonzero(search_mask)
    if search_idxs.size < 10:
        cutoff_hz = None
        is_brick = False
        sharpness = 0.0
        drop_db = 0.0
    else:
        # Exclude extreme 1% Nyquist rolloff edge of anti-aliasing filters
        max_idx = int(search_idxs[int(len(search_idxs) * 0.99)])
        sustained_idx: Optional[int] = None
        for idx in range(max_idx, int(search_idxs[0]) - 1, -1):
            if smooth_db[idx] >= active_thresh:
                sustained_idx = idx
                break

        if sustained_idx is None:
            cutoff_hz = None
            is_brick = False
            sharpness = 0.0
            drop_db = 0.0
        else:
            cand_hz = float(freqs[sustained_idx])
            above_mask = freqs >= (cand_hz + 350.0)
            if np.sum(above_mask) >= 4 and cand_hz < nyquist * 0.92:
                below_mask = (freqs >= max(300.0, cand_hz - 1200.0)) & (freqs <= cand_hz)
                below_db = float(np.median(smooth_db[below_mask])) if np.any(below_mask) else ref_db
                above_db = float(np.median(smooth_db[above_mask]))
                drop_db = below_db - above_db

                # Local transition slope across a ~1 kHz window
                lo_idx = max(0, sustained_idx - max(1, int(round(400.0 / bin_hz))))
                hi_idx = min(smooth_db.size - 1, sustained_idx + max(1, int(round(600.0 / bin_hz))))
                span_khz = max(0.1, (freqs[hi_idx] - freqs[lo_idx]) / 1000.0)
                sharpness = (smooth_db[lo_idx] - smooth_db[hi_idx]) / span_khz

                is_brick = bool(drop_db >= 20.0 and above_db <= floor_thresh + 6.0 and sharpness >= 18.0)
                cutoff_hz = cand_hz if (drop_db >= 18.0 and above_db <= active_thresh - 4.0) else None
            else:
                cutoff_hz = None
                is_brick = False
                sharpness = 0.0
                drop_db = 0.0

    matched_profile: Optional[str] = None
    likely_cause = "natural broadband rolloff (no brick-wall cutoff detected)"
    if cutoff_hz is not None and is_brick:
        if 3200 <= cutoff_hz <= 4300:
            matched_profile = "~4 kHz narrowband telephony"
            likely_cause = "narrowband PSTN/VoIP telephony codec or heavy low-pass filtering"
        elif 6800 <= cutoff_hz <= 8200:
            matched_profile = "~8 kHz brick-wall"
            likely_cause = "16 kHz resampled speech, wideband telephony, or TTS voice synthesis"
        elif 10200 <= cutoff_hz <= 11800:
            matched_profile = "~11 kHz brick-wall"
            likely_cause = "22.05 kHz TTS output or low-bitrate lossy re-encoding"
        elif 14500 <= cutoff_hz <= 16500:
            matched_profile = "~16 kHz brick-wall"
            likely_cause = "lossy MP3/AAC re-encoding (e.g. 96-128 kbps) or 32 kHz synthesis"
        else:
            matched_profile = f"~{cutoff_hz / 1000.0:.1f} kHz sharp cutoff"
            likely_cause = "anomalous low-pass filtering, lossy transcoding, or synthetic vocoder cutoff"

    return {
        "inspected_sample_rate_hz": int(sr),
        "nyquist_hz": _safe_float(nyquist, 1),
        "detected_cutoff_hz": _safe_float(cutoff_hz, 1) if cutoff_hz is not None else None,
        "is_brick_wall": bool(is_brick),
        "cutoff_sharpness_db_per_khz": _safe_float(sharpness, 2),
        "band_drop_db": _safe_float(drop_db, 2),
        "matched_profile": matched_profile,
        "likely_cause": likely_cause,
    }


def _render_spectrogram_data_url(
    spec_db: np.ndarray,
    duration_sec: float,
    nyquist_hz: float,
    flux_times: List[float],
    width: int = 720,
    height: int = 300,
) -> Optional[str]:
    """Render an institutional slate-framed viridis PNG spectrogram data URL via Pillow."""
    if spec_db.size == 0 or spec_db.ndim != 2:
        return None
    try:
        margin_l, margin_r, margin_t, margin_b = 56, 20, 32, 34
        plot_w = max(120, width - margin_l - margin_r)
        plot_h = max(80, height - margin_t - margin_b)

        # Dynamic range clipped to [max - 80 dB, max]
        vmax = float(np.percentile(spec_db, 99.5))
        vmin = vmax - 80.0
        if vmax <= vmin:
            vmax = vmin + 1.0
        norm = np.clip((spec_db - vmin) / (vmax - vmin), 0.0, 1.0)
        # Flip vertically so low frequencies sit at bottom
        norm = np.flipud(norm)

        idx_f = norm * (len(_VIRIDIS_STOPS) - 1)
        idx0 = np.floor(idx_f).astype(np.int32)
        idx1 = np.minimum(idx0 + 1, len(_VIRIDIS_STOPS) - 1)
        frac = (idx_f - idx0)[..., None]
        rgb = (_VIRIDIS_STOPS[idx0] * (1.0 - frac) + _VIRIDIS_STOPS[idx1] * frac).astype(np.uint8)

        plot_img = Image.fromarray(rgb, mode="RGB").resize((plot_w, plot_h), Image.Resampling.BILINEAR)

        # Clean institutional slate canvas matching VeriTrace DF aesthetic
        canvas = Image.new("RGB", (width, height), (246, 247, 249))
        draw = ImageDraw.Draw(canvas)
        font = ImageFont.load_default()

        canvas.paste(plot_img, (margin_l, margin_t))
        draw.rectangle([margin_l - 1, margin_t - 1, margin_l + plot_w, margin_t + plot_h], outline=(30, 58, 95), width=1)

        # Header text
        draw.text((margin_l, 10), "STFT Log-Magnitude Spectrogram (dB, Viridis)  |  Layer-3 Audio Forensics", fill=(30, 58, 95), font=font)

        # Subtle grid + Y-axis frequency ticks
        for frac_y in (0.0, 0.25, 0.5, 0.75, 1.0):
            y = int(round(margin_t + (1.0 - frac_y) * (plot_h - 1)))
            hz = nyquist_hz * frac_y
            label = f"{hz / 1000.0:.1f}k" if hz >= 1000 else f"{int(round(hz))}"
            draw.text((6, y - 5), label, fill=(51, 65, 85), font=font)
            if 0.0 < frac_y < 1.0:
                draw.line([(margin_l, y), (margin_l + plot_w, y)], fill=(226, 232, 240), width=1)

        # X-axis time ticks
        n_ticks = 6
        for i in range(n_ticks):
            ft = i / float(n_ticks - 1)
            x = int(round(margin_l + ft * (plot_w - 1)))
            t_val = duration_sec * ft
            draw.text((max(margin_l - 8, min(width - 42, x - 10)), margin_t + plot_h + 8), f"{t_val:.1f}s", fill=(51, 65, 85), font=font)

        # Mark top vertical spectral-flux splice candidates with subtle white/amber ticks along top edge
        if duration_sec > 0.0:
            for t_spike in flux_times[:12]:
                if 0.0 <= t_spike <= duration_sec:
                    x = int(round(margin_l + (t_spike / duration_sec) * (plot_w - 1)))
                    draw.line([(x, margin_t), (x, margin_t + 8)], fill=(248, 250, 252), width=2)
                    draw.line([(x, margin_t + plot_h - 8), (x, margin_t + plot_h)], fill=(248, 250, 252), width=2)

        buf = io.BytesIO()
        canvas.save(buf, format="PNG", compress_level=5)
        return f"data:image/png;base64,{base64.b64encode(buf.getvalue()).decode('ascii')}"
    except Exception:
        return None


def _analyze_spectrogram(
    samples_16k: np.ndarray,
    sr_16k: int,
    native_hf_samples: Optional[np.ndarray],
    native_hf_sr: Optional[int],
    include_spectrogram: bool,
) -> Dict[str, Any]:
    """Compute STFT spectrogram, high-frequency cutoff detection, flux spikes, and PNG data URL."""
    freqs, times, spec_db = _compute_stft_db(samples_16k, sr_16k, n_fft=1024, hop_length=256)
    duration_sec = samples_16k.size / float(sr_16k) if sr_16k > 0 else 0.0

    # HF cutoff check prefers native sample rate (up to 48 kHz) so 11/16 kHz brick-walls are visible.
    if native_hf_samples is not None and native_hf_sr is not None and native_hf_samples.size >= 512:
        hf_cutoff = _detect_hf_cutoff(native_hf_samples, native_hf_sr)
    else:
        hf_cutoff = _detect_hf_cutoff(samples_16k, sr_16k)

    # Vertical cut-line splice anomaly detection via frame-to-frame spectral flux
    flux_anomalies: List[Dict[str, Any]] = []
    mean_flux = 0.0
    max_flux = 0.0
    if spec_db.shape[1] >= 4:
        # L2 positive spectral flux across normalized dB deltas highlights vertical cut lines
        d_spec = np.abs(np.diff(spec_db.astype(np.float64), axis=1))
        flux = np.sqrt(np.mean(d_spec ** 2, axis=0))
        mean_flux = float(np.mean(flux))
        max_flux = float(np.max(flux))
        med_f = float(np.median(flux))
        mad_f = float(np.median(np.abs(flux - med_f))) * 1.4826
        scale = max(mad_f, 0.5)
        z_scores = (flux - med_f) / scale

        spike_idxs = np.flatnonzero(z_scores >= 5.0)
        if spike_idxs.size > 0:
            hop_sec = float(times[1] - times[0]) if times.size > 1 else 0.016
            refractory = max(1, int(round(0.05 / max(hop_sec, 1e-4))))
            grouped: List[int] = []
            cur_best = int(spike_idxs[0])
            for raw_idx in spike_idxs[1:].tolist():
                idx = int(raw_idx)
                if idx - cur_best <= refractory:
                    if z_scores[idx] > z_scores[cur_best]:
                        cur_best = idx
                else:
                    grouped.append(cur_best)
                    cur_best = idx
            grouped.append(cur_best)

            grouped.sort(key=lambda i: float(z_scores[i]), reverse=True)
            selected = sorted(grouped[:MAX_FLUX_SPIKES])
            for idx in selected:
                t_sec = float(times[min(idx + 1, times.size - 1)])
                flux_anomalies.append(
                    {
                        "time_sec": _safe_float(t_sec, 4),
                        "flux_db": _safe_float(flux[idx], 3),
                        "z_score": _safe_float(z_scores[idx], 2),
                        "type": "vertical_cut_line_candidate",
                    }
                )

    plot_url = None
    if include_spectrogram:
        plot_url = _render_spectrogram_data_url(
            spec_db=spec_db,
            duration_sec=duration_sec,
            nyquist_hz=sr_16k * 0.5,
            flux_times=[item["time_sec"] for item in flux_anomalies],
        )

    return {
        "stft_params": {
            "sample_rate_hz": int(sr_16k),
            "n_fft": 1024,
            "hop_length": 256,
            "freq_bins": int(spec_db.shape[0]),
            "time_frames": int(spec_db.shape[1]),
        },
        "high_frequency_cutoff": hf_cutoff,
        "spectral_flux": {
            "mean_flux_db": _safe_float(mean_flux, 3),
            "max_flux_db": _safe_float(max_flux, 3),
            "spike_count": len(flux_anomalies),
            "flagged": len(flux_anomalies) > 0,
            "anomalies": flux_anomalies,
        },
        "spectrogram_data_url": plot_url,
    }


def _downsample_for_enf(samples: np.ndarray, sr: int) -> Tuple[np.ndarray, float]:
    """Low-pass filter and decimate signal cleanly to ~400 Hz for fast high-res ENF tracking."""
    target_fs = 400.0
    if sr <= target_fs or samples.size < 64:
        return samples.astype(np.float64), float(sr)

    factor = max(1, int(round(sr / target_fs)))
    eff_fs = float(sr) / factor
    x = samples.astype(np.float64)
    if _HAS_SCIPY and sp_signal is not None:
        sos = sp_signal.butter(4, [35.0, 75.0], btype="bandpass", fs=sr, output="sos")
        filtered = sp_signal.sosfiltfilt(sos, x)
        return filtered[::factor], eff_fs

    # Pure-NumPy FFT bandpass fallback around 35-75 Hz
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(x.size, d=1.0 / float(sr))
    mask = (freqs >= 35.0) & (freqs <= 75.0)
    spec[~mask] = 0.0
    filtered = np.fft.irfft(spec, n=x.size)
    return filtered[::factor], eff_fs


def _track_enf_band(x_low: np.ndarray, fs: float, nominal_hz: float) -> Dict[str, Any]:
    """Track narrowband ENF peak frequency, SNR, stability, and splice jumps around nominal_hz."""
    duration = x_low.size / fs if fs > 0 else 0.0
    if x_low.size < int(fs * 0.5):
        return {
            "nominal_hz": float(nominal_hz),
            "present": False,
            "dominant_hz": None,
            "snr_db": 0.0,
            "max_snr_db": 0.0,
            "stability_std_hz": 0.0,
            "min_hz": None,
            "max_hz": None,
            "window_count": 0,
            "splice_jump_candidates": [],
            "track": [],
        }

    # Adapt window length for short clips while targeting 4.0 s on normal audio.
    if duration >= 6.0:
        win_sec, hop_sec = 4.0, 0.5
    elif duration >= 2.5:
        win_sec, hop_sec = 2.0, 0.25
    else:
        win_sec, hop_sec = max(0.5, duration * 0.8), max(0.1, duration * 0.2)

    win_len = min(x_low.size, max(64, int(round(win_sec * fs))))
    hop_len = max(16, int(round(hop_sec * fs)))
    window = np.hanning(win_len)
    # Zero-pad heavily for sub-0.025 Hz bin spacing before parabolic refinement.
    nfft = 16384 if win_len <= 16384 else 1 << int(math.ceil(math.log2(win_len)))
    freqs = np.fft.rfftfreq(nfft, d=1.0 / fs)
    bin_hz = float(freqs[1] - freqs[0]) if freqs.size > 1 else 1.0

    band_mask = (freqs >= nominal_hz - 0.6) & (freqs <= nominal_hz + 0.6)
    noise_mask = (
        ((freqs >= nominal_hz - 4.0) & (freqs <= nominal_hz - 1.0))
        | ((freqs >= nominal_hz + 1.0) & (freqs <= nominal_hz + 4.0))
    )
    band_idxs = np.flatnonzero(band_mask)
    if band_idxs.size < 3 or not np.any(noise_mask):
        return {
            "nominal_hz": float(nominal_hz),
            "present": False,
            "dominant_hz": None,
            "snr_db": 0.0,
            "max_snr_db": 0.0,
            "stability_std_hz": 0.0,
            "min_hz": None,
            "max_hz": None,
            "window_count": 0,
            "splice_jump_candidates": [],
            "track": [],
        }

    starts = list(range(0, max(1, x_low.size - win_len + 1), hop_len))
    if not starts:
        starts = [0]

    track_all: List[Dict[str, float]] = []
    peak_hzs: List[float] = []
    snrs_db: List[float] = []

    for s in starts:
        seg = x_low[s : s + win_len]
        if seg.size < win_len:
            seg = np.pad(seg, (0, win_len - seg.size))
        pwr = np.abs(np.fft.rfft(seg * window, n=nfft)) ** 2
        local_pwr = pwr[band_idxs]
        local_arg = int(np.argmax(local_pwr))
        peak_idx = int(band_idxs[local_arg])
        peak_p = float(pwr[peak_idx])

        # Parabolic interpolation on log power for fine sub-bin peak frequency
        f_est = float(freqs[peak_idx])
        if 0 < peak_idx < pwr.size - 1:
            alpha = math.log(max(float(pwr[peak_idx - 1]), 1e-24))
            beta = math.log(max(peak_p, 1e-24))
            gamma = math.log(max(float(pwr[peak_idx + 1]), 1e-24))
            denom = alpha - 2.0 * beta + gamma
            if abs(denom) > 1e-12:
                delta = max(-0.5, min(0.5, 0.5 * (alpha - gamma) / denom))
                f_est += delta * bin_hz

        noise_floor = float(np.median(pwr[noise_mask])) + 1e-24
        snr_db = float(max(-20.0, min(80.0, 10.0 * math.log10(max(peak_p, 1e-24) / noise_floor))))
        t_mid = (s + win_len * 0.5) / fs
        track_all.append(
            {
                "time_sec": _safe_float(t_mid, 3),
                "freq_hz": _safe_float(f_est, 4),
                "snr_db": _safe_float(snr_db, 2),
            }
        )
        peak_hzs.append(f_est)
        snrs_db.append(snr_db)

    med_snr = float(np.median(snrs_db))
    max_snr = float(np.max(snrs_db))
    std_hz = float(np.std(peak_hzs)) if len(peak_hzs) > 1 else 0.0
    dominant_hz = float(np.median(peak_hzs))
    # Present if median SNR is clearly elevated or peak SNR sustained with tight frequency stability
    present = bool(med_snr >= 8.0 or (max_snr >= 14.0 and std_hz <= 0.15))

    splice_jumps: List[Dict[str, Any]] = []
    if present and len(track_all) >= 2:
        for i in range(1, len(track_all)):
            df = abs(peak_hzs[i] - peak_hzs[i - 1])
            dsnr = snrs_db[i] - snrs_db[i - 1]
            # Flag abrupt frequency drift jump or sudden grid-hum phase/SNR dropout
            if (df >= 0.08 and min(snrs_db[i], snrs_db[i - 1]) >= 5.0) or (abs(dsnr) >= 10.0):
                splice_jumps.append(
                    {
                        "time_sec": track_all[i]["time_sec"],
                        "prev_hz": _safe_float(peak_hzs[i - 1], 4),
                        "curr_hz": _safe_float(peak_hzs[i], 4),
                        "freq_jump_hz": _safe_float(df, 4),
                        "snr_delta_db": _safe_float(dsnr, 2),
                    }
                )
                if len(splice_jumps) >= 25:
                    break

    # Subsample track cleanly if very long
    if len(track_all) > MAX_ENF_TRACK_POINTS:
        step = max(1, int(math.ceil(len(track_all) / MAX_ENF_TRACK_POINTS)))
        track_out = track_all[::step][:MAX_ENF_TRACK_POINTS]
    else:
        track_out = track_all

    return {
        "nominal_hz": float(nominal_hz),
        "present": present,
        "dominant_hz": _safe_float(dominant_hz, 4),
        "snr_db": _safe_float(med_snr, 2),
        "max_snr_db": _safe_float(max_snr, 2),
        "stability_std_hz": _safe_float(std_hz, 4),
        "min_hz": _safe_float(min(peak_hzs), 4),
        "max_hz": _safe_float(max(peak_hzs), 4),
        "window_count": len(track_all),
        "splice_jump_candidates": splice_jumps,
        "track": track_out,
    }


def _analyze_enf(samples: np.ndarray, sr: int) -> Dict[str, Any]:
    """Run ENF analysis around both 50 Hz (Europe/India/UAE) and 60 Hz (North America)."""
    x_low, eff_fs = _downsample_for_enf(samples, sr)
    band_50 = _track_enf_band(x_low, eff_fs, 50.0)
    band_60 = _track_enf_band(x_low, eff_fs, 60.0)

    if band_50["present"] and (not band_60["present"] or band_50["snr_db"] >= band_60["snr_db"] + 3.0):
        grid = "50Hz (Europe/India/UAE)"
    elif band_60["present"] and (not band_50["present"] or band_60["snr_db"] >= band_50["snr_db"] + 3.0):
        grid = "60Hz (North America)"
    elif band_50["present"] and band_60["present"]:
        grid = "ambiguous (both 50Hz and 60Hz peaks elevated)"
    else:
        grid = "inconclusive (no dominant mains hum detected)"

    return {
        "dominant_region_grid": grid,
        "grid_50hz": band_50,
        "grid_60hz": band_60,
        "external_reference_required": True,
        "timestamp_verification_note": ENF_DISCLAIMER,
    }


def _scan_metadata_and_strings(path: Path, file_size: int) -> Dict[str, Any]:
    """Read-only binary ASCII/UTF-16LE scan for C2PA, AI/TTS, and audio editor signatures."""
    chunks: List[Tuple[int, bytes]] = []
    with path.open("rb") as handle:
        head = handle.read(min(MAX_BYTES_SCAN_HEAD, file_size))
        chunks.append((0, head))
        if file_size > MAX_BYTES_SCAN_HEAD:
            tail_size = min(MAX_BYTES_SCAN_TAIL, max(0, file_size - MAX_BYTES_SCAN_HEAD))
            if tail_size > 0:
                tail_offset = file_size - tail_size
                handle.seek(tail_offset)
                chunks.append((tail_offset, handle.read(tail_size)))

    hits: List[Dict[str, Any]] = []
    seen_keys = set()
    c2pa_detected = False
    tts_ai_tags: List[str] = []
    editor_tags: List[str] = []
    encoder_tags: List[str] = []

    for base_offset, blob in chunks:
        for category, label, pattern in _TAG_PATTERNS:
            for match in pattern.finditer(blob):
                matched_text = match.group(0).decode("ascii", errors="ignore").strip()
                key = (category, label.lower(), matched_text.lower())
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                if category == "c2pa":
                    c2pa_detected = True
                elif category == "tts_ai" and label not in tts_ai_tags:
                    tts_ai_tags.append(label)
                elif category == "audio_editor" and label not in editor_tags:
                    editor_tags.append(label)
                elif category == "encoder" and label not in encoder_tags:
                    encoder_tags.append(label)
                if len(hits) < MAX_STRING_HITS:
                    hits.append(
                        {
                            "category": category,
                            "tag": label,
                            "matched_string": matched_text[:64],
                            "byte_offset": int(base_offset + match.start()),
                        }
                    )

    # Parse RIFF/WAV top-level chunk headers (read-only) for forensic container visibility
    wav_chunks: List[Dict[str, Any]] = []
    if chunks and len(chunks[0][1]) >= 12:
        head = chunks[0][1]
        if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
            pos = 12
            while pos + 8 <= len(head) and len(wav_chunks) < 32:
                cid = head[pos : pos + 4].decode("ascii", errors="replace")
                csize = struct.unpack_from("<I", head, pos + 4)[0]
                wav_chunks.append({"id": cid, "offset": int(pos), "size_bytes": int(csize)})
                step = 8 + csize + (csize & 1)
                if step <= 8:
                    break
                pos += step

    return {
        "scanned_bytes": int(sum(len(b) for _, b in chunks)),
        "c2pa_markers_detected": bool(c2pa_detected),
        "tts_ai_tags": tts_ai_tags,
        "editor_tags": editor_tags,
        "encoder_tags": encoder_tags,
        "wav_chunks": wav_chunks,
        "hits": hits,
    }


def _build_enhancement_recommendations(
    enf: Dict[str, Any],
    loader_meta: Dict[str, Any],
    waveform: Dict[str, Any],
) -> Dict[str, Any]:
    """Return non-destructive enhancement specs tailored to detected signal characteristics."""
    has_50 = bool(enf.get("grid_50hz", {}).get("present"))
    has_60 = bool(enf.get("grid_60hz", {}).get("present"))
    orig_channels = int(loader_meta.get("original_channels") or 1)

    return {
        "non_destructive_policy": "Apply filters on a working copy only; never overwrite or re-save the original evidence file.",
        "notch_filters": [
            {
                "frequency_hz": 50.0,
                "harmonics_hz": [100.0, 150.0],
                "q_factor": 10.0,
                "recommended": has_50,
                "reason": "50 Hz mains hum detected (Europe/India/UAE grid)" if has_50 else "optional preventive hum suppression",
                "ffmpeg_filter": "equalizer=f=50:t=q:w=10:g=-35",
            },
            {
                "frequency_hz": 60.0,
                "harmonics_hz": [120.0, 180.0],
                "q_factor": 10.0,
                "recommended": has_60,
                "reason": "60 Hz mains hum detected (North America grid)" if has_60 else "optional preventive hum suppression",
                "ffmpeg_filter": "equalizer=f=60:t=q:w=10:g=-35",
            },
        ],
        "speech_bandpass": {
            "low_cut_hz": 300,
            "high_cut_hz": 3400,
            "recommended": True,
            "purpose": "Isolate primary human speech intelligibility band (300-3400 Hz) while suppressing rumble and HF hiss.",
            "ffmpeg_filter": "highpass=f=300,lowpass=f=3400",
        },
        "playback_inspection_notes": [
            "Slow playback (0.5x and 0.75x): listen for robotic vocoder phasing, unnatural phoneme transitions, and missing breath cadence.",
            "Reverse playback: inspect reverb tails and sudden clipped consonant boundaries that may indicate splice-and-mask edits.",
            (
                "Stereo phase/channel difference (L-R): isolate panned background noise floors or centered synthetic voice overlays."
                if orig_channels >= 2
                else "Mono source: compare waveform zero-crossings and spectral flux markers around silence drops."
            ),
        ],
        "clipping_warning": bool(waveform.get("clipping_sample_pct", 0.0) > 0.1),
    }


def analyze_audio_forensics(
    audio_path: str | Path,
    include_spectrogram: bool = True,
) -> Dict[str, Any]:
    """Execute read-only deep Layer-3 audio forensics extraction.

    SHA-256 is always computed FIRST on the untouched original bytes before any
    decoding occurs. Output is strictly JSON-serializable and omits absolute
    local filesystem paths.
    """
    target = Path(audio_path).expanduser()
    safe_name = target.name
    timestamp = datetime.now(timezone.utc).isoformat()

    if not target.is_file():
        return {
            "ok": False,
            "layer": "layer_3_audio_forensics",
            "filename": safe_name,
            "timestamp_utc": timestamp,
            "error": f"Audio file not found: {safe_name}",
        }

    # RULE 1: Compute SHA-256 FIRST on untouched original bytes before decoding.
    try:
        sha256_hex, file_size_bytes = _sha256_read_only(target)
    except Exception as exc:
        return {
            "ok": False,
            "layer": "layer_3_audio_forensics",
            "filename": safe_name,
            "timestamp_utc": timestamp,
            "error": f"Failed to hash original bytes: {_sanitize_error(str(exc), target)}",
        }

    integrity = {
        "sha256": sha256_hex,
        "file_size_bytes": int(file_size_bytes),
        "sha256_computed_first": True,
        "read_only_mode": True,
        "original_file_modified": False,
        "hash_algorithm": "SHA-256",
    }

    # Scan untouched raw bytes for C2PA / TTS / editor signatures before decoding.
    try:
        metadata_scan = _scan_metadata_and_strings(target, file_size_bytes)
    except Exception as exc:
        metadata_scan = {"error": _sanitize_error(str(exc), target)}

    # Decode safely (WAV via stdlib wave; other formats via ffmpeg in TemporaryDirectory).
    try:
        samples_16k, sr_16k, native_hf_samples, native_hf_sr, loader_meta = _load_audio_safe(target)
    except Exception as exc:
        return {
            "ok": False,
            "layer": "layer_3_audio_forensics",
            "filename": safe_name,
            "timestamp_utc": timestamp,
            "integrity": integrity,
            "metadata_and_strings": metadata_scan,
            "error": _sanitize_error(str(exc), target),
        }

    waveform = _analyze_waveform_and_phase(samples_16k, sr_16k)
    spectrogram = _analyze_spectrogram(
        samples_16k=samples_16k,
        sr_16k=sr_16k,
        native_hf_samples=native_hf_samples,
        native_hf_sr=native_hf_sr,
        include_spectrogram=include_spectrogram,
    )
    enf = _analyze_enf(samples_16k, sr_16k)
    enhancements = _build_enhancement_recommendations(enf, loader_meta, waveform)

    # Compact risk/anomaly indicators summary (informational triage only)
    flags: List[str] = []
    if waveform["digital_silence_drops"]["count"] > 0:
        flags.append("digital_silence_drop_detected")
    if waveform["phase_discontinuities"]["flagged"]:
        flags.append("phase_splice_discontinuity_detected")
    if waveform["ambient_noise_floor_shifts"]["shift_count"] > 0:
        flags.append("ambient_noise_floor_shift_detected")
    if waveform["clipping_sample_pct"] > 0.1:
        flags.append("audio_clipping_detected")
    if spectrogram["high_frequency_cutoff"]["is_brick_wall"]:
        flags.append("brick_wall_hf_cutoff_detected")
    if spectrogram["spectral_flux"]["flagged"]:
        flags.append("spectral_flux_cut_line_detected")
    if enf["grid_50hz"]["splice_jump_candidates"] or enf["grid_60hz"]["splice_jump_candidates"]:
        flags.append("enf_discontinuity_candidate")
    if metadata_scan.get("tts_ai_tags"):
        flags.append("tts_ai_metadata_tag_found")

    return {
        "ok": True,
        "layer": "layer_3_audio_forensics",
        "filename": safe_name,
        "timestamp_utc": timestamp,
        "integrity": integrity,
        "audio_stream": loader_meta,
        "waveform_and_phase": waveform,
        "spectrogram": spectrogram,
        "enf": enf,
        "enhancement_recommendations": enhancements,
        "metadata_and_strings": metadata_scan,
        "forensic_flags": flags,
        "dependencies": {
            "scipy_enabled": _HAS_SCIPY,
            "ffmpeg_available": shutil.which("ffmpeg") is not None,
        },
    }


def _generate_synthetic_test_wav(out_path: Path, sr: int = 16000, duration_sec: float = 8.0) -> None:
    """Synthesize a test WAV with 50 Hz ENF hum, digital silence drop, and phase splice."""
    n = int(sr * duration_sec)
    t = np.arange(n, dtype=np.float64) / float(sr)
    rng = np.random.default_rng(42)

    # Speech-like modulated harmonic signal
    carrier = (
        0.22 * np.sin(2.0 * np.pi * 220.0 * t)
        + 0.14 * np.sin(2.0 * np.pi * 440.0 * t)
        + 0.08 * np.sin(2.0 * np.pi * 880.0 * t)
    )
    envelope = 0.5 + 0.5 * np.sin(2.0 * np.pi * 1.5 * t)
    audio = carrier * envelope

    # Persistent 50 Hz ENF hum (strong enough for clear detection)
    audio += 0.08 * np.sin(2.0 * np.pi * 50.0 * t)

    # Low ambient noise
    audio += rng.normal(0.0, 0.008, size=n)

    # Inject sharp phase/amplitude splice discontinuity near a non-zero waveform peak (~2.2 s)
    win_s, win_e = int(2.10 * sr), int(2.30 * sr)
    splice_idx = win_s + int(np.argmax(np.abs(audio[win_s:win_e])))
    audio[splice_idx:] *= -1.0  # 180-degree phase flip -> sharp amplitude discontinuity

    # Inject a sudden digital silence drop (120 ms of exact zero) at 5.00 s
    sil_start = int(5.00 * sr)
    sil_end = sil_start + int(0.12 * sr)
    audio[sil_start:sil_end] = 0.0

    pcm = np.clip(np.round(audio * 32767.0), -32768, 32767).astype("<i2")

    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

    # Append a harmless metadata test chunk (non-destructive inside synthetic file)
    tag_bytes = b"VeriTrace test tag ElevenLabs Audacity c2pa FFmpeg"
    if len(tag_bytes) % 2 == 1:
        tag_bytes += b" "
    with out_path.open("ab") as fh:
        fh.write(b"JUNK" + struct.pack("<I", len(tag_bytes)) + tag_bytes)
    # Update RIFF chunk size cleanly so stdlib wave parses it without error
    data = bytearray(out_path.read_bytes())
    struct.pack_into("<I", data, 4, len(data) - 8)
    out_path.write_bytes(bytes(data))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="vt_aud_selftest_") as td:
        wav_path = Path(td) / "synthetic_enf50_splice.wav"
        _generate_synthetic_test_wav(wav_path)
        sha_before = hashlib.sha256(wav_path.read_bytes()).hexdigest()

        result = analyze_audio_forensics(wav_path, include_spectrogram=True)
        sha_after = hashlib.sha256(wav_path.read_bytes()).hexdigest()

        serialized = json.dumps(result, allow_nan=False)
        data_url = result["spectrogram"]["spectrogram_data_url"] or ""

        # Assertions
        assert result["ok"] is True, f"Analysis failed: {result.get('error')}"
        assert result["integrity"]["sha256_computed_first"] is True
        assert result["integrity"]["sha256"] == sha_before == sha_after
        assert result["waveform_and_phase"]["digital_silence_drops"]["count"] >= 1
        assert result["waveform_and_phase"]["phase_discontinuities"]["count"] >= 1
        assert result["enf"]["grid_50hz"]["present"] is True
        assert result["enf"]["grid_50hz"]["snr_db"] > result["enf"]["grid_60hz"]["snr_db"]
        assert "utility grid reference logs" in result["enf"]["timestamp_verification_note"].lower()
        assert data_url.startswith("data:image/png;base64,")
        assert len(data_url) > 200
        assert "ElevenLabs" in result["metadata_and_strings"]["tts_ai_tags"]
        assert "Audacity" in result["metadata_and_strings"]["editor_tags"]
        assert result["metadata_and_strings"]["c2pa_markers_detected"] is True
        assert str(td) not in serialized
        assert "Users\\" not in serialized and "Users/" not in serialized

        summary = {
            "ok": result["ok"],
            "sha256_match": result["integrity"]["sha256"] == sha_before,
            "sha256_computed_first": result["integrity"]["sha256_computed_first"],
            "file_size_bytes": result["integrity"]["file_size_bytes"],
            "loader": result["audio_stream"]["loader"],
            "peak_dbfs": result["waveform_and_phase"]["peak_dbfs"],
            "rms_dbfs": result["waveform_and_phase"]["rms_dbfs"],
            "silence_drops": result["waveform_and_phase"]["digital_silence_drops"]["count"],
            "phase_discontinuities": result["waveform_and_phase"]["phase_discontinuities"]["count"],
            "noise_shifts": result["waveform_and_phase"]["ambient_noise_floor_shifts"]["shift_count"],
            "flux_spikes": result["spectrogram"]["spectral_flux"]["spike_count"],
            "hf_cutoff": result["spectrogram"]["high_frequency_cutoff"]["detected_cutoff_hz"],
            "spectrogram_png_b64_len": len(data_url),
            "enf_grid": result["enf"]["dominant_region_grid"],
            "enf_50hz_hz": result["enf"]["grid_50hz"]["dominant_hz"],
            "enf_50hz_snr_db": result["enf"]["grid_50hz"]["snr_db"],
            "enf_60hz_snr_db": result["enf"]["grid_60hz"]["snr_db"],
            "tags_found": {
                "c2pa": result["metadata_and_strings"]["c2pa_markers_detected"],
                "tts_ai": result["metadata_and_strings"]["tts_ai_tags"],
                "editors": result["metadata_and_strings"]["editor_tags"],
                "encoders": result["metadata_and_strings"]["encoder_tags"],
            },
            "forensic_flags": result["forensic_flags"],
            "json_size_bytes": len(serialized),
        }
        print(json.dumps(summary, indent=2))

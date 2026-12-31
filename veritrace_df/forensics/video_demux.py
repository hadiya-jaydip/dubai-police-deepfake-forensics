"""Phase 1 video demuxing, face extraction, synced audio chunking, and batch pipeline.

Extracts fixed-rate video frames, detects and crops faces (30% DFDC margin)
via OpenCV Haar cascades, demuxes 16 kHz mono WAV audio into synchronized
segment chunks via ffmpeg/ffprobe, runs optional batch visual/audio scorers,
and guarantees removal of temporary working artifacts in a ``finally`` block.
"""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import cv2

DEFAULT_DEMUX_ROOT = Path(__file__).resolve().parents[1] / "data" / "demux_tmp"
_DFDC_FACE_MARGIN = 0.30
_MIN_CHUNK_SECONDS = 0.05

FrameScorer = Callable[[List[Path]], Any]
AudioChunkScorer = Callable[[List[Path]], Any]

_HAAR_CASCADE: Optional[cv2.CascadeClassifier] = None


def _get_haar_cascade() -> Optional[cv2.CascadeClassifier]:
    """Lazily load OpenCV's frontal face Haar cascade classifier."""
    global _HAAR_CASCADE
    if _HAAR_CASCADE is None:
        cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        if cascade_path.is_file():
            clf = cv2.CascadeClassifier(str(cascade_path))
            if not clf.empty():
                _HAAR_CASCADE = clf
    return _HAAR_CASCADE


def _parse_rate(rate_str: Optional[str]) -> float:
    """Parse ffprobe rational frame-rate strings like '30000/1001' or '25/1'."""
    if not rate_str:
        return 0.0
    text = str(rate_str).strip()
    if "/" in text:
        num_s, den_s = text.split("/", 1)
        try:
            num, den = float(num_s), float(den_s)
            return round(num / den, 4) if den > 0 else 0.0
        except ValueError:
            return 0.0
    try:
        return round(float(text), 4)
    except ValueError:
        return 0.0


def _run_subprocess(cmd: Sequence[str], label: str) -> subprocess.CompletedProcess[str]:
    """Run an external media command and raise a clear RuntimeError on failure."""
    try:
        proc = subprocess.run(
            list(cmd),
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"Required executable not found for {label}: {cmd[0]}") from exc
    if proc.returncode != 0:
        stderr = (proc.stderr or "").strip()
        raise RuntimeError(f"{label} failed (exit {proc.returncode}): {stderr[:600]}")
    return proc


def probe_video(video_path: Path) -> Dict[str, Any]:
    """Inspect video metadata using ffprobe and return a JSON-safe summary dict."""
    target = Path(video_path)
    proc = _run_subprocess(
        [
            "ffprobe",
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(target),
        ],
        "ffprobe",
    )
    raw = json.loads(proc.stdout or "{}")
    streams = raw.get("streams") or []
    fmt = raw.get("format") or {}

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    duration_val = fmt.get("duration")
    if duration_val is None and video_stream is not None:
        duration_val = video_stream.get("duration")
    if duration_val is None and audio_stream is not None:
        duration_val = audio_stream.get("duration")
    try:
        duration_sec = round(float(duration_val), 4) if duration_val is not None else 0.0
    except (TypeError, ValueError):
        duration_sec = 0.0

    width = int(video_stream["width"]) if video_stream and video_stream.get("width") else None
    height = int(video_stream["height"]) if video_stream and video_stream.get("height") else None
    fps = 0.0
    if video_stream is not None:
        fps = _parse_rate(video_stream.get("avg_frame_rate")) or _parse_rate(video_stream.get("r_frame_rate"))

    sample_rate = None
    channels = None
    if audio_stream is not None:
        try:
            sample_rate = int(audio_stream["sample_rate"]) if audio_stream.get("sample_rate") else None
        except (TypeError, ValueError):
            sample_rate = None
        try:
            channels = int(audio_stream["channels"]) if audio_stream.get("channels") else None
        except (TypeError, ValueError):
            channels = None

    return {
        "duration_sec": duration_sec,
        "fps": fps,
        "width": width,
        "height": height,
        "resolution": f"{width}x{height}" if width and height else None,
        "video_codec": video_stream.get("codec_name") if video_stream else None,
        "audio_present": audio_stream is not None,
        "audio_codec": audio_stream.get("codec_name") if audio_stream else None,
        "audio_sample_rate": sample_rate,
        "audio_channels": channels,
        "format_name": fmt.get("format_name"),
        "size_bytes": target.stat().st_size if target.exists() else 0,
    }


def _detect_and_save_face(
    frame_path: Path,
    face_path: Path,
    cascade: Optional[cv2.CascadeClassifier],
    margin_ratio: float = _DFDC_FACE_MARGIN,
) -> Tuple[bool, Optional[Dict[str, int]]]:
    """Detect the largest frontal face in frame_path and save a 30%-margin crop."""
    if cascade is None:
        return False, None
    img = cv2.imread(str(frame_path))
    if img is None or img.size == 0:
        return False, None
    img_h, img_w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(32, 32),
    )
    if len(faces) == 0:
        return False, None

    x, y, w, h = max(faces, key=lambda b: int(b[2]) * int(b[3]))
    pad_w = int(round(w * margin_ratio))
    pad_h = int(round(h * margin_ratio))
    x1 = max(0, int(x) - pad_w)
    y1 = max(0, int(y) - pad_h)
    x2 = min(img_w, int(x) + int(w) + pad_w)
    y2 = min(img_h, int(y) + int(h) + pad_h)
    if x2 <= x1 or y2 <= y1:
        return False, None

    crop = img[y1:y2, x1:x2]
    face_path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(face_path), crop):
        return False, None

    bbox = {
        "x": x1,
        "y": y1,
        "w": x2 - x1,
        "h": y2 - y1,
        "raw_x": int(x),
        "raw_y": int(y),
        "raw_w": int(w),
        "raw_h": int(h),
    }
    return True, bbox


def _demux_audio_chunks(
    video_path: Path,
    work_dir: Path,
    chunk_seconds: float,
    max_audio_seconds: float,
) -> List[Dict[str, Any]]:
    """Demux audio to 16 kHz mono WAV and split into synchronized segment chunks."""
    audio_dir = work_dir / "audio_chunks"
    audio_dir.mkdir(parents=True, exist_ok=True)
    full_wav = work_dir / "audio_full_16k.wav"

    _run_subprocess(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(video_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            "-t",
            f"{float(max_audio_seconds):.4f}",
            str(full_wav),
        ],
        "ffmpeg audio demux",
    )

    chunks: List[Dict[str, Any]] = []
    with wave.open(str(full_wav), "rb") as src_wav:
        sample_rate = src_wav.getframerate()
        n_channels = src_wav.getnchannels()
        sampwidth = src_wav.getsampwidth()
        total_frames = src_wav.getnframes()
        frames_per_chunk = max(1, int(round(float(chunk_seconds) * sample_rate)))

        offset = 0
        while offset < total_frames:
            count = min(frames_per_chunk, total_frames - offset)
            dur = round(count / float(sample_rate), 4) if sample_rate > 0 else 0.0
            if dur < _MIN_CHUNK_SECONDS:
                break
            raw_audio = src_wav.readframes(count)
            idx = len(chunks)
            wav_path = audio_dir / f"chunk_{idx:04d}.wav"
            with wave.open(str(wav_path), "wb") as dst_wav:
                dst_wav.setnchannels(n_channels)
                dst_wav.setsampwidth(sampwidth)
                dst_wav.setframerate(sample_rate)
                dst_wav.writeframes(raw_audio)

            start_sec = round(offset / float(sample_rate), 4)
            end_sec = round((offset + count) / float(sample_rate), 4)
            chunks.append(
                {
                    "index": idx,
                    "start_sec": start_sec,
                    "end_sec": end_sec,
                    "path": str(wav_path),
                    "duration_sec": dur,
                }
            )
            offset += count
    return chunks


def demux_video_for_batch(
    video_path: Path,
    work_dir: Path,
    fps: float = 1.0,
    max_frames: int = 16,
    chunk_seconds: float = 2.0,
    max_audio_seconds: float = 30.0,
) -> Dict[str, Any]:
    """Demux a video into fixed-rate frames, DFDC-margin face crops, and WAV chunks."""
    source = Path(video_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Video file not found: {source}")

    if fps <= 0:
        raise ValueError("fps must be > 0")
    if max_frames <= 0:
        raise ValueError("max_frames must be > 0")
    if chunk_seconds <= 0:
        raise ValueError("chunk_seconds must be > 0")
    if max_audio_seconds <= 0:
        raise ValueError("max_audio_seconds must be > 0")

    out_dir = Path(work_dir).expanduser().resolve()
    frames_dir = out_dir / "frames"
    faces_dir = out_dir / "faces"
    audio_dir = out_dir / "audio_chunks"
    frames_dir.mkdir(parents=True, exist_ok=True)
    faces_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)

    probe = probe_video(source)
    audio_present = bool(probe.get("audio_present"))

    frame_pattern = str(frames_dir / "frame_%04d.png")
    _run_subprocess(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(source),
            "-vf",
            f"fps={float(fps):.6f}",
            "-frames:v",
            str(int(max_frames)),
            "-start_number",
            "0",
            frame_pattern,
        ],
        "ffmpeg frame extraction",
    )

    cascade = _get_haar_cascade()
    frames: List[Dict[str, Any]] = []
    for idx, frame_path in enumerate(sorted(frames_dir.glob("frame_*.png"))):
        face_path = faces_dir / f"face_{idx:04d}.png"
        detected, bbox = _detect_and_save_face(frame_path, face_path, cascade)
        frames.append(
            {
                "index": idx,
                "timestamp_sec": round(idx / float(fps), 4),
                "path": str(frame_path),
                "face_detected": detected,
                "face_path": str(face_path) if detected else None,
                "bbox": bbox,
            }
        )

    audio_chunks: List[Dict[str, Any]] = []
    if audio_present:
        audio_chunks = _demux_audio_chunks(
            source,
            out_dir,
            chunk_seconds=float(chunk_seconds),
            max_audio_seconds=float(max_audio_seconds),
        )

    return {
        "probe": probe,
        "frames": frames,
        "audio_chunks": audio_chunks,
        "audio_present": audio_present,
        "work_dir": str(out_dir),
    }


def _extract_item_score(item: Any) -> Optional[float]:
    """Best-effort numeric risk score extraction from a scorer output item."""
    if isinstance(item, bool) or item is None:
        return None
    if isinstance(item, (int, float)):
        return round(float(item), 4)
    if isinstance(item, dict):
        for key in ("risk_score", "fake_score", "score", "risk", "probability", "prob"):
            val = item.get(key)
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                return round(float(val), 4)
    return None


def _extract_per_item_scores(batch_result: Any, expected_len: int) -> List[Optional[float]]:
    """Map a batch scorer result (list or dict) to per-index risk scores."""
    scores: List[Optional[float]] = [None] * expected_len
    if batch_result is None or expected_len <= 0:
        return scores
    if isinstance(batch_result, list):
        for idx in range(min(expected_len, len(batch_result))):
            scores[idx] = _extract_item_score(batch_result[idx])
        return scores
    if isinstance(batch_result, dict):
        for list_key in ("scores", "results", "predictions", "items", "chunks", "frames"):
            seq = batch_result.get(list_key)
            if isinstance(seq, list):
                for idx in range(min(expected_len, len(seq))):
                    scores[idx] = _extract_item_score(seq[idx])
                return scores
    return scores


def _sanitize_paths(value: Any, work_dir_str: str) -> Any:
    """Recursively replace any reference to the ephemeral work_dir with basenames."""
    if isinstance(value, Path):
        p_str = str(value)
        if work_dir_str and work_dir_str in p_str:
            return value.name
        return p_str
    if isinstance(value, str):
        if work_dir_str and work_dir_str in value:
            return Path(value).name
        return value
    if isinstance(value, dict):
        return {str(k): _sanitize_paths(v, work_dir_str) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize_paths(v, work_dir_str) for v in value]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return str(value)


def _build_synced_timeline(
    frames: List[Dict[str, Any]],
    audio_chunks: List[Dict[str, Any]],
    visual_batch_result: Any,
    audio_batch_result: Any,
    chunk_seconds: float,
) -> List[Dict[str, Any]]:
    """Build a synchronized per-window timeline aligning frames and audio chunks."""
    visual_scores = _extract_per_item_scores(visual_batch_result, len(frames))
    audio_scores = _extract_per_item_scores(audio_batch_result, len(audio_chunks))

    windows: List[Tuple[int, float, float, Optional[int]]] = []
    if audio_chunks:
        for chunk in audio_chunks:
            windows.append(
                (int(chunk["index"]), float(chunk["start_sec"]), float(chunk["end_sec"]), int(chunk["index"]))
            )
    elif frames:
        max_ts = max(float(f["timestamp_sec"]) for f in frames)
        num_windows = max(1, int(math.floor(max_ts / float(chunk_seconds))) + 1)
        for idx in range(num_windows):
            start_sec = round(idx * float(chunk_seconds), 4)
            end_sec = round((idx + 1) * float(chunk_seconds), 4)
            windows.append((idx, start_sec, end_sec, None))

    timeline: List[Dict[str, Any]] = []
    last_idx = len(windows) - 1
    for pos, (win_idx, start_sec, end_sec, audio_idx) in enumerate(windows):
        matched_frames = [
            f
            for f in frames
            if (start_sec <= float(f["timestamp_sec"]) < end_sec)
            or (pos == last_idx and float(f["timestamp_sec"]) >= end_sec)
        ]
        f_indices = [int(f["index"]) for f in matched_frames]
        f_timestamps = [float(f["timestamp_sec"]) for f in matched_frames]
        faces_in_window = sum(1 for f in matched_frames if f.get("face_detected"))

        v_vals = [visual_scores[i] for i in f_indices if i < len(visual_scores) and visual_scores[i] is not None]
        visual_risk = round(sum(v_vals) / len(v_vals), 4) if v_vals else None
        audio_risk = audio_scores[audio_idx] if audio_idx is not None and audio_idx < len(audio_scores) else None

        combined_risk: Optional[float] = None
        if visual_risk is not None and audio_risk is not None:
            combined_risk = round((visual_risk + audio_risk) / 2.0, 4)
        elif visual_risk is not None:
            combined_risk = visual_risk
        elif audio_risk is not None:
            combined_risk = audio_risk

        timeline.append(
            {
                "window_index": win_idx,
                "start_sec": start_sec,
                "end_sec": end_sec,
                "frame_indices": f_indices,
                "frame_timestamps_sec": f_timestamps,
                "faces_detected": faces_in_window,
                "audio_chunk_index": audio_idx,
                "visual_risk": visual_risk,
                "audio_risk": audio_risk,
                "combined_risk": combined_risk,
            }
        )
    return timeline


def run_demux_batch_pipeline(
    video_path: Path,
    frame_scorer: Optional[FrameScorer] = None,
    audio_chunk_scorer: Optional[AudioChunkScorer] = None,
    fps: float = 1.0,
    max_frames: int = 16,
    chunk_seconds: float = 2.0,
    purge_raw: bool = True,
    delete_source_video: bool = False,
    max_audio_seconds: float = 30.0,
    demux_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Demux a video in an isolated temp dir, run batch scorers, and purge artifacts.

    The source ``video_path`` is ONLY deleted when both ``purge_raw=True`` and
    ``delete_source_video=True`` are explicitly provided.
    """
    source = Path(video_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Video file not found: {source}")

    root = Path(demux_root) if demux_root is not None else DEFAULT_DEMUX_ROOT
    root.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tempfile.mkdtemp(prefix="veritrace_demux_", dir=str(root))).resolve()

    raw_purged = False
    work_dir_removed = False

    try:
        demux = demux_video_for_batch(
            video_path=source,
            work_dir=work_dir,
            fps=fps,
            max_frames=max_frames,
            chunk_seconds=chunk_seconds,
            max_audio_seconds=max_audio_seconds,
        )
        frames = demux["frames"]
        audio_chunks = demux["audio_chunks"]

        frame_inputs = [Path(f["face_path"] or f["path"]) for f in frames]
        chunk_inputs = [Path(c["path"]) for c in audio_chunks]

        visual_batch_result: Any = None
        if frame_scorer is not None and frame_inputs:
            try:
                visual_batch_result = frame_scorer(frame_inputs)
            except Exception as exc:
                visual_batch_result = {"ok": False, "error": str(exc)}

        audio_batch_result: Any = None
        if audio_chunk_scorer is not None and chunk_inputs:
            try:
                audio_batch_result = audio_chunk_scorer(chunk_inputs)
            except Exception as exc:
                audio_batch_result = {"ok": False, "error": str(exc)}

        timeline = _build_synced_timeline(
            frames=frames,
            audio_chunks=audio_chunks,
            visual_batch_result=visual_batch_result,
            audio_batch_result=audio_batch_result,
            chunk_seconds=float(chunk_seconds),
        )

        work_dir_str = str(work_dir)
        result = {
            "probe": demux["probe"],
            "frames_count": len(frames),
            "faces_detected_count": sum(1 for f in frames if f.get("face_detected")),
            "audio_chunks_count": len(audio_chunks),
            "timeline": timeline,
            "visual_batch_result": _sanitize_paths(visual_batch_result, work_dir_str),
            "audio_batch_result": _sanitize_paths(audio_batch_result, work_dir_str),
            "raw_purged": False,
            "work_dir_removed": False,
        }
    finally:
        if work_dir.exists():
            shutil.rmtree(work_dir, ignore_errors=True)
        work_dir_removed = not work_dir.exists()

        if purge_raw and delete_source_video and source.exists():
            try:
                source.unlink()
                raw_purged = not source.exists()
            except OSError:
                raw_purged = False

    result["raw_purged"] = raw_purged
    result["work_dir_removed"] = work_dir_removed
    return result

"""Deep Layer-2 Video Forensics Extraction for VeriTrace DF.

Implements a read-only, evidence-preserving forensic analysis pipeline for video
files (MP4/MOV focus with graceful fallback for other containers):

1. Read-only SHA-256 intake digest computed FIRST before any parsing or decode.
2. Pure-Python MP4/MOV ISO BMFF atom/box tree parser + trailing byte detector.
3. Container & stream inspection via ``ffprobe`` (codecs, bitrates, frame rates,
   encoder/software tags, secondary/hidden streams, GOP I/P/B counts capped at
   the first 300 frames).
4. Frame-by-frame temporal continuity & motion discontinuity analysis (luminance
   MAD, histogram L1 difference, frozen/duplicate frames, abrupt cuts, spikes).
5. Cross-frame high-pass noise / PRNU residual variance consistency (CV & outliers).
6. Pure-Python subtitle & binary carving (``binwalk`` / ``strings``-style) over
   trailing appended bytes and embedded metadata boxes.

Zero modifications are made to the input file. All temporary extraction artifacts
are isolated inside a ``TemporaryDirectory`` cleaned up in a strict ``finally:``
block, and absolute local filesystem paths are never emitted in reports.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import statistics
import struct
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

# Reuse repository SHA-256 helper when imported as part of veritrace_df;
# keep a self-contained fallback so ``python video_deep.py`` also works.
try:
    from .custody import sha256_file as _custody_sha256_file
except Exception:  # pragma: no cover - standalone script execution
    _custody_sha256_file = None  # type: ignore[assignment]

SCHEMA_VERSION = "1.0"
DEFAULT_MAX_FRAMES = 12
MIN_FRAMES_LIMIT = 1
MAX_FRAMES_LIMIT = 60
GOP_FRAME_CAP = 300
MAX_BOX_COUNT = 5000
MAX_BOX_DEPTH = 12
MAX_META_SCAN_BYTES = 4 * 1024 * 1024  # 4 MiB cap for embedded metadata bytes
MAX_TAIL_SCAN_BYTES = 4 * 1024 * 1024  # 4 MiB cap for trailing appended bytes
MAX_CARVED_STRINGS = 120
MAX_CARVED_SIGNATURES = 64

# ISO BMFF / QuickTime container boxes that hold child boxes
_CONTAINER_BOXES: Set[str] = {
    "moov",
    "trak",
    "mdia",
    "minf",
    "stbl",
    "edts",
    "dinf",
    "udta",
    "meta",
    "ilst",
    "mvex",
    "moof",
    "traf",
    "mfra",
    "sinf",
    "schi",
    "clip",
    "matt",
    "rmra",
    "tapt",
}

# Metadata-bearing boxes whose raw bytes are sampled for strings/carving
_METADATA_BOXES: Set[str] = {"udta", "meta", "uuid", "ftyp", "moov"}

# Common top-level ISO BMFF / QuickTime box types used to validate container status
_KNOWN_TOP_LEVEL_BOXES: Set[str] = {
    "ftyp",
    "styp",
    "moov",
    "mdat",
    "free",
    "skip",
    "wide",
    "uuid",
    "meta",
    "pdin",
    "moof",
    "mfra",
    "sidx",
    "ssix",
    "prft",
    "jP  ",
    "jp2h",
}

# Magic signatures for binary carving (binwalk-style)
_MAGIC_SIGNATURES: List[Tuple[str, bytes, str]] = [
    ("ZIP", b"PK\x03\x04", "ZIP archive local file header"),
    ("ZIP_EMPTY", b"PK\x05\x06", "ZIP end-of-central-directory record"),
    ("PDF", b"%PDF", "PDF document header"),
    ("PNG", b"\x89PNG\r\n\x1a\n", "PNG image header"),
    ("PNG_SHORT", b"\x89PNG", "PNG signature prefix"),
    ("JPEG", b"\xff\xd8\xff", "JPEG image Start-Of-Image marker"),
    ("ELF", b"\x7fELF", "ELF executable header"),
    ("RAR", b"Rar!\x1a\x07", "RAR archive header"),
    ("GZIP", b"\x1f\x8b\x08", "GZIP compressed stream"),
    ("7Z", b"7z\xbc\xaf\x27\x1c", "7-Zip archive header"),
]

# Valid second marker bytes immediately after FF D8 FF for stricter embedded JPEG matching
_JPEG_MARKER_FOLLOWERS: Set[int] = {0xE0, 0xE1, 0xE2, 0xE3, 0xE8, 0xDB, 0xEE, 0xFE, 0xC0, 0xC2, 0xC4}

# Keyword rules for readable ASCII software / AI / provenance / editing strings
_SOFTWARE_STRING_PATTERNS: List[Tuple[str, str, str]] = [
    ("ffmpeg", "encoder", "FFmpeg media toolkit"),
    ("lavf", "encoder", "Libavformat muxer (FFmpeg)"),
    ("lavc", "encoder", "Libavcodec encoder (FFmpeg)"),
    ("libx264", "encoder", "x264 H.264 encoder"),
    ("libx265", "encoder", "x265 H.265 encoder"),
    ("libvpx", "encoder", "libvpx VP8/VP9 encoder"),
    ("handbrake", "encoder", "HandBrake transcoder"),
    ("gpac", "encoder", "GPAC/MP4Box muxer"),
    ("mp4box", "encoder", "MP4Box muxer"),
    ("adobe premiere", "editing", "Adobe Premiere Pro"),
    ("after effects", "editing", "Adobe After Effects"),
    ("adobe", "editing", "Adobe software tag"),
    ("davinci", "editing", "DaVinci Resolve"),
    ("capcut", "editing", "CapCut editor"),
    ("final cut", "editing", "Final Cut Pro"),
    ("imovie", "editing", "Apple iMovie"),
    ("obs studio", "editing", "OBS Studio"),
    ("blender", "editing", "Blender 3D/VSE"),
    ("kinemaster", "editing", "KineMaster editor"),
    ("filmora", "editing", "Wondershare Filmora"),
    ("canva", "editing", "Canva editor"),
    ("runwayml", "ai_generator", "RunwayML AI video"),
    ("runway", "ai_generator", "Runway AI reference"),
    ("sora", "ai_generator", "OpenAI Sora AI video"),
    ("kling", "ai_generator", "Kling AI video"),
    ("luma dream", "ai_generator", "Luma Dream Machine"),
    ("pika", "ai_generator", "Pika AI video"),
    ("veo", "ai_generator", "Google Veo AI video"),
    ("hailuo", "ai_generator", "Hailuo/MiniMax AI video"),
    ("minimax", "ai_generator", "MiniMax AI video"),
    ("heygen", "ai_generator", "HeyGen avatar generator"),
    ("synthesia", "ai_generator", "Synthesia avatar generator"),
    ("deepfacelab", "deepfake_tool", "DeepFaceLab"),
    ("faceswap", "deepfake_tool", "FaceSwap"),
    ("roop", "deepfake_tool", "Roop face swap"),
    ("insightface", "deepfake_tool", "InsightFace library"),
    ("wav2lip", "deepfake_tool", "Wav2Lip lip-sync"),
    ("sadtalker", "deepfake_tool", "SadTalker"),
    ("liveportrait", "deepfake_tool", "LivePortrait"),
    ("elevenlabs", "ai_audio", "ElevenLabs voice synthesis"),
    ("midjourney", "ai_generator", "Midjourney"),
    ("stable diffusion", "ai_generator", "Stable Diffusion"),
    ("comfyui", "ai_generator", "ComfyUI workflow"),
    ("c2pa", "provenance", "C2PA Content Credentials"),
    ("jumbf", "provenance", "JUMBF provenance container"),
    ("synthid", "provenance", "Google SynthID marker"),
    ("trainedalgorithmicmedia", "provenance", "IPTC trainedAlgorithmicMedia"),
    ("compositesynthetic", "provenance", "IPTC compositeSynthetic"),
    ("ai-generated", "provenance", "Explicit AI-generated label"),
    ("ai generated", "provenance", "Explicit AI generated label"),
    ("generated by ai", "provenance", "Explicit generated by AI label"),
    ("webvtt", "subtitle", "WebVTT subtitle header"),
    ("whatsapp", "platform", "WhatsApp re-encoding/tag"),
    ("telegram", "platform", "Telegram re-encoding/tag"),
    ("tiktok", "platform", "TikTok platform tag"),
    ("instagram", "platform", "Instagram platform tag"),
    ("youtube", "platform", "YouTube platform tag"),
    ("iphone", "device", "Apple iPhone device tag"),
    ("android", "device", "Android device tag"),
    ("quicktime", "container", "QuickTime container tag"),
]

_PATH_LEAK_RE = re.compile(
    r"(?:[A-Za-z]:\\Users\\[^\s\"'<>|,;]+|/Users/[^\s\"'<>|,;]+|/home/[^\s\"'<>|,;]+)",
    re.IGNORECASE,
)
_PRINTABLE_ASCII_RE = re.compile(rb"[ -~]{4,}")
_SRT_CUE_RE = re.compile(r"\d{2}:\d{2}:\d{2}[,\.]\d{3}\s*-->\s*\d{2}:\d{2}:\d{2}[,\.]\d{3}")
_BOX_TYPE_BYTES_RE = re.compile(rb"^[a-zA-Z0-9 _\xa9\.\-]{4}$")


def _compute_sha256_streaming(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute SHA-256 hex digest using streaming read-only access."""
    if _custody_sha256_file is not None:
        return str(_custody_sha256_file(path, chunk_size=chunk_size))
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _sanitize_text(text: str, source_path: Optional[Path] = None, temp_dir: Optional[Path] = None) -> str:
    """Remove absolute local personal paths from messages and strings."""
    cleaned = str(text)
    if source_path is not None:
        for variant in {str(source_path), str(source_path.resolve()), source_path.as_posix()}:
            if variant and variant in cleaned:
                cleaned = cleaned.replace(variant, source_path.name)
    if temp_dir is not None:
        for variant in {str(temp_dir), str(temp_dir.resolve()), temp_dir.as_posix()}:
            if variant and variant in cleaned:
                cleaned = cleaned.replace(variant, "<temp_dir>")
    cleaned = _PATH_LEAK_RE.sub("<redacted_path>", cleaned)
    return cleaned


def _contains_local_path(text: str) -> bool:
    """Return True if text appears to contain a local personal filesystem path."""
    return bool(_PATH_LEAK_RE.search(text))


def _is_valid_box_type(raw_type: bytes) -> bool:
    """Return True when 4 bytes represent a plausible ISO BMFF / QuickTime box type."""
    if len(raw_type) != 4:
        return False
    return bool(_BOX_TYPE_BYTES_RE.match(raw_type))


def _decode_box_type(raw_type: bytes) -> str:
    """Decode a 4-byte ISO BMFF box code cleanly to ASCII/latin-1."""
    return raw_type.decode("latin-1", errors="replace")


def _parse_rate(rate_str: Any) -> Optional[float]:
    """Parse rational frame-rate strings such as '30000/1001' or '24/1'."""
    if rate_str is None:
        return None
    text = str(rate_str).strip()
    if not text or text == "0/0":
        return None
    if "/" in text:
        num_s, den_s = text.split("/", 1)
        try:
            num, den = float(num_s), float(den_s)
            return round(num / den, 4) if den > 0 else None
        except ValueError:
            return None
    try:
        val = float(text)
        return round(val, 4) if val >= 0 else None
    except ValueError:
        return None


def _safe_int(val: Any) -> Optional[int]:
    if val is None or isinstance(val, bool):
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        try:
            return int(float(val))
        except (TypeError, ValueError):
            return None


def _safe_float(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val)
        return round(num, 6) if math.isfinite(num) else None
    except (TypeError, ValueError):
        return None


def _add_anomaly(
    anomalies: List[Dict[str, str]],
    code: str,
    severity: str,
    layer: str,
    detail: str,
) -> None:
    """Append a structured anomaly entry if the same (code, detail) isn't already recorded."""
    for existing in anomalies:
        if existing["code"] == code and existing["detail"] == detail:
            return
    anomalies.append(
        {
            "code": code,
            "severity": severity,
            "layer": layer,
            "detail": detail,
        }
    )


# ---------------------------------------------------------------------------
# 1. Pure-Python MP4 / MOV Atom / Box Parser
# ---------------------------------------------------------------------------


def _parse_box_children(
    fh: Any,
    start_offset: int,
    end_offset: int,
    depth: int,
    box_counts: Dict[str, int],
    state: Dict[str, int],
    meta_blobs: List[Tuple[str, int, bytes]],
    meta_bytes_used: List[int],
    warnings: List[str],
) -> List[Dict[str, Any]]:
    """Recursively parse ISO BMFF boxes within [start_offset, end_offset)."""
    children: List[Dict[str, Any]] = []
    if depth > MAX_BOX_DEPTH:
        warnings.append(f"max_box_depth_reached_at_{start_offset}")
        return children

    offset = start_offset
    while offset + 8 <= end_offset and state["count"] < MAX_BOX_COUNT:
        fh.seek(offset)
        header = fh.read(8)
        if len(header) < 8:
            break

        size32, raw_type = struct.unpack(">I4s", header)
        if not _is_valid_box_type(raw_type):
            if depth == 0:
                warnings.append(f"stopped_at_non_box_bytes_offset_{offset}")
            break

        box_type = _decode_box_type(raw_type)
        header_size = 8
        box_size = size32

        if size32 == 1:
            ext = fh.read(8)
            if len(ext) < 8:
                warnings.append(f"truncated_largesize_header_{box_type}_at_{offset}")
                break
            box_size = struct.unpack(">Q", ext)[0]
            header_size = 16
        elif size32 == 0:
            box_size = end_offset - offset

        if box_size < header_size:
            warnings.append(f"invalid_box_size_{box_size}_for_{box_type}_at_{offset}")
            break

        box_end = offset + box_size
        truncated = False
        if box_end > end_offset:
            truncated = True
            if depth == 0 and box_type not in _KNOWN_TOP_LEVEL_BOXES:
                warnings.append(f"trailing_unrecognized_data_at_{offset}")
                break
            warnings.append(f"truncated_box_{box_type}_at_{offset}_declares_{box_size}")
            box_end = end_offset

        payload_start = offset + header_size
        uuid_hex: Optional[str] = None
        if box_type == "uuid" and payload_start + 16 <= box_end:
            fh.seek(payload_start)
            uuid_bytes = fh.read(16)
            if len(uuid_bytes) == 16:
                uuid_hex = uuid_bytes.hex()
            payload_start += 16

        state["count"] += 1
        box_counts[box_type] = box_counts.get(box_type, 0) + 1

        node: Dict[str, Any] = {
            "type": box_type,
            "offset": offset,
            "size": box_size,
            "header_size": header_size,
            "end_offset": box_end,
            "depth": depth,
        }
        if uuid_hex:
            node["uuid"] = uuid_hex
        if truncated:
            node["truncated"] = True

        payload_len = max(0, box_end - payload_start)

        # Capture bounded raw metadata bytes for pure-Python carving/strings
        if (
            box_type in _METADATA_BOXES
            and meta_bytes_used[0] < MAX_META_SCAN_BYTES
            and payload_len > 0
            and (depth == 0 or box_type in {"udta", "meta", "uuid"})
        ):
            # Avoid duplicating parent moov if huge; prefer targeted metadata boxes when > 2 MiB
            if box_type != "moov" or payload_len <= 2 * 1024 * 1024:
                remaining = MAX_META_SCAN_BYTES - meta_bytes_used[0]
                to_read = min(payload_len, remaining, 512 * 1024 if box_type == "moov" else 256 * 1024)
                fh.seek(payload_start)
                blob = fh.read(to_read)
                if blob:
                    meta_blobs.append((box_type, payload_start, blob))
                    meta_bytes_used[0] += len(blob)

        # Parse child boxes for known container types
        if box_type in _CONTAINER_BOXES and payload_len >= 8 and not truncated:
            child_start = payload_start
            # ISO BMFF 'meta' is a FullBox (4-byte version+flags); QuickTime MOV may omit it.
            if box_type == "meta" and payload_len >= 12:
                fh.seek(payload_start + 4)
                probe = fh.read(8)
                if len(probe) == 8:
                    _, probe_type = struct.unpack(">I4s", probe)
                    if _is_valid_box_type(probe_type):
                        child_start = payload_start + 4
            node["children"] = _parse_box_children(
                fh=fh,
                start_offset=child_start,
                end_offset=box_end,
                depth=depth + 1,
                box_counts=box_counts,
                state=state,
                meta_blobs=meta_blobs,
                meta_bytes_used=meta_bytes_used,
                warnings=warnings,
            )

        children.append(node)
        if truncated or box_end <= offset:
            break
        offset = box_end

    if state["count"] >= MAX_BOX_COUNT and offset < end_offset:
        warnings.append(f"box_count_cap_reached_{MAX_BOX_COUNT}")

    return children


def parse_mp4_boxes(target: Path, file_size: int) -> Tuple[Dict[str, Any], List[Tuple[str, int, bytes]], bytes]:
    """Parse MP4/MOV atom tree, detect trailing appended bytes, and collect scan blobs."""
    box_counts: Dict[str, int] = {}
    state = {"count": 0}
    meta_blobs: List[Tuple[str, int, bytes]] = []
    meta_bytes_used = [0]
    warnings: List[str] = []
    tail_bytes = b""

    with target.open("rb") as fh:
        # Quick header sniff to determine whether file is ISO BMFF / QuickTime
        head_sig = fh.read(16)
        first_box_type = _decode_box_type(head_sig[4:8]) if len(head_sig) >= 8 and _is_valid_box_type(head_sig[4:8]) else None
        is_mp4_mov = bool(first_box_type and first_box_type in _KNOWN_TOP_LEVEL_BOXES)

        box_tree: List[Dict[str, Any]] = []
        major_brand: Optional[str] = None
        minor_version: Optional[int] = None
        compatible_brands: List[str] = []
        last_box_end = 0
        trailing_detected = False
        trailing_count = 0
        trailing_offset: Optional[int] = None
        unknown_top_boxes: List[str] = []

        if is_mp4_mov:
            box_tree = _parse_box_children(
                fh=fh,
                start_offset=0,
                end_offset=file_size,
                depth=0,
                box_counts=box_counts,
                state=state,
                meta_blobs=meta_blobs,
                meta_bytes_used=meta_bytes_used,
                warnings=warnings,
            )

            # Parse ftyp brands if present
            for box in box_tree:
                if box["type"] == "ftyp" and box["size"] >= 16:
                    fh.seek(box["offset"] + box["header_size"])
                    ftyp_data = fh.read(min(box["size"] - box["header_size"], 256))
                    if len(ftyp_data) >= 8:
                        major_brand = ftyp_data[0:4].decode("latin-1", errors="replace").strip()
                        minor_version = struct.unpack(">I", ftyp_data[4:8])[0]
                        for pos in range(8, len(ftyp_data) - 3, 4):
                            brand = ftyp_data[pos : pos + 4].decode("latin-1", errors="replace").strip()
                            if brand and brand not in compatible_brands:
                                compatible_brands.append(brand)
                    break

            for box in box_tree:
                if box["type"] not in _KNOWN_TOP_LEVEL_BOXES:
                    unknown_top_boxes.append(box["type"])
                if not box.get("truncated") and box["end_offset"] > last_box_end:
                    last_box_end = box["end_offset"]

            # Detect trailing appended bytes beyond the last known top-level box
            if 0 < last_box_end < file_size:
                trailing_detected = True
                trailing_count = file_size - last_box_end
                trailing_offset = last_box_end
                fh.seek(last_box_end)
                tail_bytes = fh.read(min(trailing_count, MAX_TAIL_SCAN_BYTES))
        else:
            # Non-MP4 fallback: sample head & tail bytes for metadata/carving scan
            fh.seek(0)
            head_sample = fh.read(min(file_size, 512 * 1024))
            if head_sample:
                meta_blobs.append(("file_head", 0, head_sample))
            if file_size > 512 * 1024:
                tail_start = max(512 * 1024, file_size - 256 * 1024)
                fh.seek(tail_start)
                tail_sample = fh.read()
                if tail_sample:
                    meta_blobs.append(("file_tail", tail_start, tail_sample))

    top_level_types = [b["type"] for b in box_tree]
    result: Dict[str, Any] = {
        "is_mp4_mov": is_mp4_mov,
        "first_box_type": first_box_type,
        "major_brand": major_brand,
        "minor_version": minor_version,
        "compatible_brands": compatible_brands,
        "total_boxes_parsed": state["count"],
        "top_level_box_types": top_level_types,
        "box_type_counts": dict(sorted(box_counts.items())),
        "unknown_top_level_boxes": sorted(set(unknown_top_boxes)),
        "has_ftyp": "ftyp" in box_counts,
        "has_moov": "moov" in box_counts,
        "has_mdat": "mdat" in box_counts,
        "has_udta": "udta" in box_counts,
        "has_meta": "meta" in box_counts,
        "has_uuid": "uuid" in box_counts,
        "uuid_count": box_counts.get("uuid", 0),
        "moov_count": box_counts.get("moov", 0),
        "last_known_box_end_offset": last_box_end if is_mp4_mov else None,
        "file_size_bytes": file_size,
        "trailing_bytes_detected": trailing_detected,
        "trailing_bytes_count": trailing_count,
        "trailing_bytes_offset": trailing_offset,
        "tail_bytes_scanned": len(tail_bytes),
        "box_tree": box_tree,
        "warnings": warnings,
    }
    return result, meta_blobs, tail_bytes


# ---------------------------------------------------------------------------
# 2. Container & Stream Inspection via ffprobe
# ---------------------------------------------------------------------------


def _run_json_subprocess(cmd: Sequence[str], timeout: int = 30) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Run an external CLI command returning JSON stdout without throwing."""
    try:
        proc = subprocess.run(
            list(cmd),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)

    if proc.returncode != 0:
        err = (proc.stderr or "").strip() or f"exit_code_{proc.returncode}"
        return None, err[:400]

    try:
        parsed = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        return None, f"invalid_json:{exc}"

    return parsed if isinstance(parsed, dict) else None, None


def _summarize_tags(tags: Any, source_path: Path) -> Dict[str, str]:
    """Return sanitized stringified container/stream tags."""
    if not isinstance(tags, dict):
        return {}
    out: Dict[str, str] = {}
    for k, v in tags.items():
        key = str(k)
        val = _sanitize_text(str(v), source_path=source_path)
        if len(val) > 300:
            val = val[:300] + "..."
        out[key] = val
    return out


def inspect_container_streams(target: Path, gop_frame_cap: int = GOP_FRAME_CAP) -> Dict[str, Any]:
    """Inspect container, streams, tags, and GOP I/P/B counts via ffprobe."""
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        return {
            "status": "skipped",
            "ffprobe_available": False,
            "reason": "ffprobe_not_installed",
        }

    data, err = _run_json_subprocess(
        [
            ffprobe_bin,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(target),
        ],
        timeout=30,
    )
    if data is None:
        return {
            "status": "error",
            "ffprobe_available": True,
            "error": _sanitize_text(err or "ffprobe_failed", source_path=target),
        }

    fmt = data.get("format") if isinstance(data.get("format"), dict) else {}
    raw_streams = data.get("streams") if isinstance(data.get("streams"), list) else []
    fmt_tags = _summarize_tags(fmt.get("tags"), target)

    streams_summary: List[Dict[str, Any]] = []
    video_streams: List[Dict[str, Any]] = []
    audio_streams: List[Dict[str, Any]] = []
    subtitle_streams: List[Dict[str, Any]] = []
    data_streams: List[Dict[str, Any]] = []
    other_streams: List[Dict[str, Any]] = []
    hidden_or_secondary_streams: List[Dict[str, Any]] = []
    software_tags_found: List[Dict[str, str]] = []

    for tag_k, tag_v in fmt_tags.items():
        if tag_k.lower() in {"encoder", "software", "writing_application", "comment", "handler_name", "make", "model"}:
            software_tags_found.append({"scope": "format", "key": tag_k, "value": tag_v})

    for stream in raw_streams:
        if not isinstance(stream, dict):
            continue
        codec_type = str(stream.get("codec_type") or "unknown")
        disposition = stream.get("disposition") if isinstance(stream.get("disposition"), dict) else {}
        s_tags = _summarize_tags(stream.get("tags"), target)
        idx = _safe_int(stream.get("index"))

        entry: Dict[str, Any] = {
            "index": idx,
            "codec_type": codec_type,
            "codec_name": stream.get("codec_name"),
            "codec_long_name": stream.get("codec_long_name"),
            "profile": stream.get("profile"),
            "level": _safe_int(stream.get("level")),
            "bit_rate_bps": _safe_int(stream.get("bit_rate")),
            "duration_sec": _safe_float(stream.get("duration")),
            "nb_frames": _safe_int(stream.get("nb_frames")),
            "disposition_default": bool(disposition.get("default", 0)),
            "disposition_attached_pic": bool(disposition.get("attached_pic", 0)),
            "disposition_forced": bool(disposition.get("forced", 0)),
            "tags": s_tags,
        }
        if codec_type == "video":
            entry["width"] = _safe_int(stream.get("width"))
            entry["height"] = _safe_int(stream.get("height"))
            entry["pix_fmt"] = stream.get("pix_fmt")
            entry["avg_fps"] = _parse_rate(stream.get("avg_frame_rate"))
            entry["r_fps"] = _parse_rate(stream.get("r_frame_rate"))
            entry["color_space"] = stream.get("color_space")
            entry["has_b_frames"] = _safe_int(stream.get("has_b_frames"))
            video_streams.append(entry)
        elif codec_type == "audio":
            entry["sample_rate_hz"] = _safe_int(stream.get("sample_rate"))
            entry["channels"] = _safe_int(stream.get("channels"))
            entry["channel_layout"] = stream.get("channel_layout")
            audio_streams.append(entry)
        elif codec_type == "subtitle":
            subtitle_streams.append(entry)
        elif codec_type in {"data", "attachment"}:
            data_streams.append(entry)
        else:
            other_streams.append(entry)

        for tag_k, tag_v in s_tags.items():
            if tag_k.lower() in {"encoder", "software", "handler_name", "title", "comment"}:
                software_tags_found.append({"scope": f"stream_{idx}_{codec_type}", "key": tag_k, "value": tag_v})

        streams_summary.append(entry)

    # Flag secondary/hidden streams
    if len(video_streams) > 1:
        for s in video_streams[1:]:
            hidden_or_secondary_streams.append(
                {
                    "index": s["index"],
                    "codec_type": "video",
                    "codec_name": s["codec_name"],
                    "reason": "attached_cover_image" if s["disposition_attached_pic"] else "secondary_video_stream",
                }
            )
    if len(audio_streams) > 1:
        for s in audio_streams[1:]:
            hidden_or_secondary_streams.append(
                {
                    "index": s["index"],
                    "codec_type": "audio",
                    "codec_name": s["codec_name"],
                    "reason": "secondary_audio_stream" if s["disposition_default"] else "non_default_hidden_audio_stream",
                }
            )
    elif len(audio_streams) == 1 and not audio_streams[0]["disposition_default"]:
        hidden_or_secondary_streams.append(
            {
                "index": audio_streams[0]["index"],
                "codec_type": "audio",
                "codec_name": audio_streams[0]["codec_name"],
                "reason": "non_default_audio_stream",
            }
        )
    for s in subtitle_streams:
        hidden_or_secondary_streams.append(
            {
                "index": s["index"],
                "codec_type": "subtitle",
                "codec_name": s["codec_name"],
                "reason": "embedded_subtitle_stream",
            }
        )
    for s in data_streams:
        hidden_or_secondary_streams.append(
            {
                "index": s["index"],
                "codec_type": s["codec_type"],
                "codec_name": s["codec_name"],
                "reason": "embedded_data_or_attachment_stream",
            }
        )

    # Inspect GOP / I-P-B frame type counts capped at first ``gop_frame_cap`` frames
    gop_info: Dict[str, Any] = {
        "status": "skipped",
        "cap_frames": gop_frame_cap,
    }
    if video_streams:
        gop_data, gop_err = _run_json_subprocess(
            [
                ffprobe_bin,
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-select_streams",
                "v:0",
                "-show_frames",
                "-show_entries",
                "frame=pict_type,key_frame,best_effort_timestamp_time",
                "-read_intervals",
                f"%+#{int(gop_frame_cap)}",
                str(target),
            ],
            timeout=30,
        )
        if gop_data is not None:
            raw_frames = gop_data.get("frames") if isinstance(gop_data.get("frames"), list) else []
            sampled = raw_frames[:gop_frame_cap]
            counts = {"I": 0, "P": 0, "B": 0, "other": 0}
            keyframe_indices: List[int] = []
            sequence_chars: List[str] = []
            for idx, frame in enumerate(sampled):
                if not isinstance(frame, dict):
                    continue
                pt = str(frame.get("pict_type") or "?").upper()[:1]
                if pt in {"I", "P", "B"}:
                    counts[pt] += 1
                    sequence_chars.append(pt)
                else:
                    counts["other"] += 1
                    sequence_chars.append("?")
                if frame.get("key_frame") == 1 or pt == "I":
                    keyframe_indices.append(idx)

            gop_lengths = [
                keyframe_indices[i] - keyframe_indices[i - 1]
                for i in range(1, len(keyframe_indices))
                if keyframe_indices[i] > keyframe_indices[i - 1]
            ]
            gop_info = {
                "status": "ok",
                "cap_frames": gop_frame_cap,
                "frames_inspected": len(sampled),
                "counts": counts,
                "keyframe_count": len(keyframe_indices),
                "keyframe_indices": keyframe_indices[:40],
                "gop_lengths": gop_lengths[:30],
                "avg_gop_length": round(statistics.mean(gop_lengths), 2) if gop_lengths else None,
                "min_gop_length": min(gop_lengths) if gop_lengths else None,
                "max_gop_length": max(gop_lengths) if gop_lengths else None,
                "pattern_preview": "".join(sequence_chars[:80]),
            }
        else:
            gop_info = {
                "status": "error",
                "cap_frames": gop_frame_cap,
                "error": _sanitize_text(gop_err or "gop_probe_failed", source_path=target),
            }

    return {
        "status": "ok",
        "ffprobe_available": True,
        "format": {
            "format_name": fmt.get("format_name"),
            "format_long_name": fmt.get("format_long_name"),
            "duration_sec": _safe_float(fmt.get("duration")),
            "size_bytes": _safe_int(fmt.get("size")),
            "bit_rate_bps": _safe_int(fmt.get("bit_rate")),
            "nb_streams": _safe_int(fmt.get("nb_streams")),
            "tags": fmt_tags,
        },
        "stream_counts": {
            "total": len(streams_summary),
            "video": len(video_streams),
            "audio": len(audio_streams),
            "subtitle": len(subtitle_streams),
            "data_or_attachment": len(data_streams),
            "other": len(other_streams),
        },
        "primary_video": video_streams[0] if video_streams else None,
        "primary_audio": audio_streams[0] if audio_streams else None,
        "streams": streams_summary,
        "hidden_or_secondary_streams": hidden_or_secondary_streams,
        "software_tags_found": software_tags_found,
        "gop_analysis": gop_info,
    }


# ---------------------------------------------------------------------------
# 3 & 4. Frame Extraction, Temporal Continuity & Cross-Frame Noise / PRNU
# ---------------------------------------------------------------------------


def _extract_frames_to_dir(
    target: Path,
    work_dir: Path,
    max_frames: int,
    duration_sec: Optional[float],
) -> Tuple[List[Path], str, Optional[str]]:
    """Extract up to ``max_frames`` frames via ffmpeg, falling back to OpenCV."""
    frames_dir = work_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = shutil.which("ffmpeg")

    if ffmpeg_bin:
        # Spread extraction evenly across duration when known
        vf_filter = None
        if duration_sec and duration_sec > 0.2 and max_frames > 1:
            sample_fps = max(0.05, min(30.0, float(max_frames) / float(duration_sec)))
            vf_filter = f"fps={sample_fps:.6f}"

        cmd = [ffmpeg_bin, "-y", "-v", "error", "-i", str(target)]
        if vf_filter:
            cmd.extend(["-vf", vf_filter])
        cmd.extend(["-frames:v", str(int(max_frames)), "-start_number", "0", str(frames_dir / "frame_%04d.png")])

        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
            extracted = sorted(frames_dir.glob("frame_*.png"))
            if proc.returncode == 0 and extracted:
                return extracted[:max_frames], "ffmpeg", None
            ffmpeg_err = _sanitize_text(proc.stderr or f"exit_{proc.returncode}", source_path=target, temp_dir=work_dir)
        except (OSError, subprocess.SubprocessError) as exc:
            ffmpeg_err = _sanitize_text(str(exc), source_path=target, temp_dir=work_dir)
    else:
        ffmpeg_err = "ffmpeg_not_installed"

    # Graceful fallback: OpenCV VideoCapture (if installed)
    try:
        import cv2  # type: ignore[import-not-found]

        cap = cv2.VideoCapture(str(target))
        if cap.isOpened():
            try:
                total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                if total > 0 and max_frames > 0:
                    indices = sorted(
                        {
                            min(total - 1, int(round(i * (total - 1) / max(1, max_frames - 1))))
                            for i in range(min(total, max_frames))
                        }
                    )
                    paths: List[Path] = []
                    for out_idx, frame_idx in enumerate(indices):
                        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                        ok, frame = cap.read()
                        if ok and frame is not None:
                            out_path = frames_dir / f"frame_{out_idx:04d}.png"
                            if cv2.imwrite(str(out_path), frame):
                                paths.append(out_path)
                    if paths:
                        return paths, "cv2", None
                else:
                    paths = []
                    while len(paths) < max_frames:
                        ok, frame = cap.read()
                        if not ok or frame is None:
                            break
                        out_path = frames_dir / f"frame_{len(paths):04d}.png"
                        if cv2.imwrite(str(out_path), frame):
                            paths.append(out_path)
                    if paths:
                        return paths, "cv2", None
            finally:
                cap.release()
    except ImportError:
        return [], "none", f"frame_extraction_unavailable ({ffmpeg_err}; cv2_not_installed)"
    except Exception as exc:
        return [], "none", f"frame_extraction_failed ({ffmpeg_err}; cv2:{_sanitize_text(str(exc), source_path=target)})"

    return [], "none", f"frame_extraction_failed ({ffmpeg_err})"


def _load_grayscale_frame(
    frame_path: Path,
    max_width: int = 320,
) -> Tuple[int, int, List[int], List[float]]:
    """Load an image as grayscale pixels and a normalized 64-bin luminance histogram."""
    from PIL import Image

    with Image.open(frame_path) as img:
        gray = img.convert("L")
        w, h = gray.size
        if w > max_width and w > 0:
            new_h = max(8, int(round(h * (max_width / float(w)))))
            gray = gray.resize((max_width, new_h), Image.Resampling.BILINEAR)
            w, h = gray.size
        raw_bytes = gray.tobytes()
        hist256 = gray.histogram()  # length 256

    # Collapse 256 bins into 64 bins and normalize
    total_px = float(w * h) if w * h > 0 else 1.0
    hist64 = [sum(hist256[i * 4 : (i + 1) * 4]) / total_px for i in range(64)]
    return w, h, list(raw_bytes), hist64


def _compute_highpass_noise_stats(pixels: List[int], width: int, height: int) -> Dict[str, float]:
    """Compute Immerkaer-style 3x3 high-pass noise residual variance (zero clipping).

    Uses the zero-mean Laplacian-like kernel:
        [[ 1, -2,  1],
         [-2,  4, -2],
         [ 1, -2,  1]]
    normalized by sqrt(36) so flat regions yield ~0 and sensor/synthetic noise
    yields comparable variance across frames.
    """
    if width < 4 or height < 4:
        return {"variance": 0.0, "std": 0.0, "mean_abs_residual": 0.0}

    # Optional vectorized numpy fast path when available
    try:
        import numpy as np  # type: ignore[import-not-found]

        arr = np.asarray(pixels, dtype=np.float64).reshape((height, width))
        residual = (
            arr[:-2, :-2] - 2.0 * arr[:-2, 1:-1] + arr[:-2, 2:]
            - 2.0 * arr[1:-1, :-2] + 4.0 * arr[1:-1, 1:-1] - 2.0 * arr[1:-1, 2:]
            + arr[2:, :-2] - 2.0 * arr[2:, 1:-1] + arr[2:, 2:]
        ) / 6.0
        var = float(np.var(residual))
        std = float(np.std(residual))
        mar = float(np.mean(np.abs(residual)))
        return {
            "variance": round(var, 4),
            "std": round(std, 4),
            "mean_abs_residual": round(mar, 4),
        }
    except ImportError:
        pass

    # Pure-Python exact float residual (downsample further only if frame is huge)
    step = 1
    if width * height > 30000:
        step = 2

    count = 0
    sum_r = 0.0
    sum_r2 = 0.0
    sum_abs = 0.0
    inv_6 = 1.0 / 6.0

    for y in range(1, height - 1, step):
        row_u = (y - 1) * width
        row_c = y * width
        row_d = (y + 1) * width
        for x in range(1, width - 1, step):
            r = (
                pixels[row_u + x - 1]
                - 2 * pixels[row_u + x]
                + pixels[row_u + x + 1]
                - 2 * pixels[row_c + x - 1]
                + 4 * pixels[row_c + x]
                - 2 * pixels[row_c + x + 1]
                + pixels[row_d + x - 1]
                - 2 * pixels[row_d + x]
                + pixels[row_d + x + 1]
            ) * inv_6
            sum_r += r
            sum_r2 += r * r
            sum_abs += abs(r)
            count += 1

    if count == 0:
        return {"variance": 0.0, "std": 0.0, "mean_abs_residual": 0.0}

    mean_r = sum_r / count
    var = max(0.0, (sum_r2 / count) - (mean_r * mean_r))
    return {
        "variance": round(var, 4),
        "std": round(math.sqrt(var), 4),
        "mean_abs_residual": round(sum_abs / count, 4),
    }


def _analyze_frames_temporal_and_prnu(
    frame_paths: List[Path],
    extractor: str,
    duration_sec: Optional[float],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Compute temporal continuity metrics and cross-frame noise/PRNU consistency."""
    try:
        import PIL.Image  # noqa: F401
    except ImportError:
        msg = "Pillow_not_installed"
        return (
            {"status": "skipped", "extractor": extractor, "reason": msg},
            {"status": "skipped", "extractor": extractor, "reason": msg},
        )

    loaded: List[Tuple[int, int, List[int], List[float]]] = []
    for fp in frame_paths:
        try:
            loaded.append(_load_grayscale_frame(fp, max_width=240))
        except Exception:
            continue

    if not loaded:
        return (
            {"status": "skipped", "extractor": extractor, "reason": "no_frames_decoded"},
            {"status": "skipped", "extractor": extractor, "reason": "no_frames_decoded"},
        )

    # Normalize dimensions against first frame if a stream changes resolution mid-way
    ref_w, ref_h = loaded[0][0], loaded[0][1]
    res_change_frames: List[int] = []
    pair_metrics: List[Dict[str, Any]] = []
    mad_values: List[float] = []
    hist_values: List[float] = []

    noise_per_frame: List[Dict[str, Any]] = []
    noise_vars: List[float] = []

    for idx, (w, h, pixels, hist64) in enumerate(loaded):
        est_ts = (
            round(idx * (duration_sec / max(1, len(loaded))), 3)
            if duration_sec and duration_sec > 0
            else None
        )
        noise_stat = _compute_highpass_noise_stats(pixels, w, h)
        noise_per_frame.append(
            {
                "frame_index": idx,
                "estimated_ts_sec": est_ts,
                "width": w,
                "height": h,
                **noise_stat,
            }
        )
        noise_vars.append(noise_stat["variance"])

        if idx == 0:
            continue
        prev_w, prev_h, prev_pixels, prev_hist = loaded[idx - 1]
        if w != ref_w or h != ref_h:
            res_change_frames.append(idx)

        # Luminance MAD
        if w == prev_w and h == prev_h and len(pixels) == len(prev_pixels) and pixels:
            mad = sum(abs(a - b) for a, b in zip(pixels, prev_pixels)) / float(len(pixels))
        else:
            # Compare safely up to shared pixel count if resolution changed
            min_len = min(len(pixels), len(prev_pixels))
            mad = sum(abs(pixels[i] - prev_pixels[i]) for i in range(min_len)) / float(max(1, min_len))

        hist_diff = 0.5 * sum(abs(a - b) for a, b in zip(hist64, prev_hist))
        mad_r = round(mad, 4)
        hist_r = round(hist_diff, 4)
        mad_values.append(mad_r)
        hist_values.append(hist_r)
        pair_metrics.append(
            {
                "from_frame": idx - 1,
                "to_frame": idx,
                "luminance_mad": mad_r,
                "histogram_diff_l1": hist_r,
                "flags": [],
            }
        )

    frozen_pairs: List[Dict[str, Any]] = []
    abrupt_cuts: List[Dict[str, Any]] = []
    motion_jumps: List[Dict[str, Any]] = []

    if mad_values:
        med_mad = statistics.median(mad_values)
        mad_deviations = [abs(v - med_mad) for v in mad_values]
        rob_scale = statistics.median(mad_deviations) * 1.4826 if len(mad_values) >= 3 else 0.0

        for pm in pair_metrics:
            mad = pm["luminance_mad"]
            hdiff = pm["histogram_diff_l1"]
            if mad < 0.25 and hdiff < 0.005:
                pm["flags"].append("frozen_or_duplicate")
                frozen_pairs.append({"from_frame": pm["from_frame"], "to_frame": pm["to_frame"], "luminance_mad": mad})
            elif (mad > 35.0 and hdiff > 0.25) or hdiff > 0.45:
                pm["flags"].append("abrupt_cut")
                abrupt_cuts.append(
                    {
                        "from_frame": pm["from_frame"],
                        "to_frame": pm["to_frame"],
                        "luminance_mad": mad,
                        "histogram_diff_l1": hdiff,
                    }
                )
            elif len(mad_values) >= 3 and mad > max(14.0, med_mad * 2.8, med_mad + 4.0 * max(rob_scale, 2.0)):
                pm["flags"].append("unnatural_jump")
                motion_jumps.append(
                    {
                        "from_frame": pm["from_frame"],
                        "to_frame": pm["to_frame"],
                        "luminance_mad": mad,
                        "median_mad": round(med_mad, 4),
                    }
                )

    temporal_report: Dict[str, Any] = {
        "status": "ok",
        "extractor": extractor,
        "frames_analyzed": len(loaded),
        "analysis_width_px": ref_w,
        "analysis_height_px": ref_h,
        "resolution_change_frames": res_change_frames,
        "mean_luminance_mad": round(statistics.mean(mad_values), 4) if mad_values else None,
        "median_luminance_mad": round(statistics.median(mad_values), 4) if mad_values else None,
        "max_luminance_mad": round(max(mad_values), 4) if mad_values else None,
        "mean_histogram_diff": round(statistics.mean(hist_values), 4) if hist_values else None,
        "max_histogram_diff": round(max(hist_values), 4) if hist_values else None,
        "frozen_duplicate_pairs": frozen_pairs,
        "abrupt_cuts": abrupt_cuts,
        "motion_jumps": motion_jumps,
        "pair_series": pair_metrics,
    }

    # Cross-frame noise / PRNU consistency
    mean_var = statistics.mean(noise_vars) if noise_vars else 0.0
    std_var = statistics.stdev(noise_vars) if len(noise_vars) >= 2 else 0.0
    med_var = statistics.median(noise_vars) if noise_vars else 0.0
    cv = (std_var / mean_var) if mean_var > 1e-6 else 0.0
    min_var = min(noise_vars) if noise_vars else 0.0
    max_var = max(noise_vars) if noise_vars else 0.0
    max_min_ratio = (max_var / min_var) if min_var > 1e-4 else (round(max_var, 4) if max_var > 0 else 0.0)

    outlier_frames: List[Dict[str, Any]] = []
    if len(noise_vars) >= 3 and mean_var > 1e-6:
        abs_devs = [abs(v - med_var) for v in noise_vars]
        mad_noise = statistics.median(abs_devs) * 1.4826
        for item in noise_per_frame:
            v = item["variance"]
            z = ((v - mean_var) / std_var) if std_var > 1e-6 else 0.0
            rob_z = ((v - med_var) / mad_noise) if mad_noise > 1e-6 else 0.0
            item["z_score"] = round(z, 3)
            if abs(z) >= 2.2 or abs(rob_z) >= 3.5:
                outlier_frames.append(
                    {
                        "frame_index": item["frame_index"],
                        "variance": v,
                        "z_score": round(z, 3),
                        "robust_z": round(rob_z, 3),
                    }
                )
    else:
        for item in noise_per_frame:
            item["z_score"] = 0.0

    if cv >= 0.60:
        consistency_label = "high_inconsistency"
    elif cv >= 0.35:
        consistency_label = "moderate_inconsistency"
    else:
        consistency_label = "consistent"

    prnu_report: Dict[str, Any] = {
        "status": "ok",
        "method": "3x3_immerkaer_laplacian_residual_variance",
        "frames_analyzed": len(noise_per_frame),
        "mean_noise_variance": round(mean_var, 4),
        "std_noise_variance": round(std_var, 4),
        "median_noise_variance": round(med_var, 4),
        "min_noise_variance": round(min_var, 4),
        "max_noise_variance": round(max_var, 4),
        "max_to_min_ratio": round(max_min_ratio, 3),
        "coefficient_of_variation": round(cv, 4),
        "consistency_assessment": consistency_label,
        "outlier_frames": outlier_frames,
        "per_frame": noise_per_frame,
    }
    return temporal_report, prnu_report


# ---------------------------------------------------------------------------
# 5. Pure-Python Subtitle & Binary Carving (binwalk / strings-style)
# ---------------------------------------------------------------------------


def _scan_magic_signatures(
    blob: bytes,
    source_label: str,
    base_offset: int,
    strict_jpeg: bool,
    results: List[Dict[str, Any]],
) -> None:
    """Scan a byte buffer for embedded file magic signatures."""
    if not blob:
        return
    blob_len = len(blob)
    for sig_name, needle, description in _MAGIC_SIGNATURES:
        start = 0
        hits_for_sig = 0
        while hits_for_sig < 10 and len(results) < MAX_CARVED_SIGNATURES:
            idx = blob.find(needle, start)
            if idx == -1:
                break
            start = idx + 1

            # Reduce false-positive JPEG SOI matches inside normal compressed metadata
            if sig_name == "JPEG" and strict_jpeg:
                if idx + 3 >= blob_len or blob[idx + 3] not in _JPEG_MARKER_FOLLOWERS:
                    continue
            # Avoid double-counting PNG_SHORT where full PNG header already matched
            if sig_name == "PNG_SHORT" and blob[idx : idx + 8] == b"\x89PNG\r\n\x1a\n":
                continue

            results.append(
                {
                    "signature": sig_name if sig_name != "PNG_SHORT" else "PNG",
                    "description": description,
                    "source": source_label,
                    "offset": base_offset + idx,
                    "preview_hex": blob[idx : min(blob_len, idx + 16)].hex(),
                }
            )
            hits_for_sig += 1


def _extract_matching_strings(
    blob: bytes,
    source_label: str,
    seen_hits: Set[Tuple[str, str]],
    matched_tools: List[Dict[str, str]],
    subtitle_cues: List[Dict[str, Any]],
    sample_strings: List[str],
) -> None:
    """Extract readable ASCII runs matching AI/editing/software/subtitle patterns."""
    if not blob:
        return

    for raw_match in _PRINTABLE_ASCII_RE.findall(blob):
        try:
            text = raw_match.decode("ascii", errors="ignore").strip()
        except Exception:
            continue
        if len(text) < 4 or _contains_local_path(text):
            continue

        lower = text.lower()
        # Sample readable strings from trailing appended payloads (bounded)
        if source_label == "trailing_appended_bytes" and len(sample_strings) < 30:
            snippet = text[:160]
            if snippet not in sample_strings:
                sample_strings.append(snippet)

        # Check subtitle markers (WebVTT / SRT cue timestamps)
        if "webvtt" in lower or _SRT_CUE_RE.search(text):
            if len(subtitle_cues) < 20:
                subtitle_cues.append(
                    {
                        "source": source_label,
                        "type": "webvtt" if "webvtt" in lower else "srt_timestamp",
                        "excerpt": text[:160],
                    }
                )

        # Match known AI / deepfake / editing / encoder / provenance strings
        for needle, category, label in _SOFTWARE_STRING_PATTERNS:
            if needle in lower:
                key = (label, source_label)
                if key not in seen_hits and len(matched_tools) < MAX_CARVED_STRINGS:
                    seen_hits.add(key)
                    matched_tools.append(
                        {
                            "category": category,
                            "label": label,
                            "keyword": needle,
                            "source": source_label,
                            "excerpt": text[:140],
                        }
                    )


def run_binary_carving(
    meta_blobs: List[Tuple[str, int, bytes]],
    tail_bytes: bytes,
    tail_offset: Optional[int],
    trailing_bytes_count: int,
) -> Dict[str, Any]:
    """Run binwalk/strings-style pure-Python carving on tail & embedded metadata."""
    signatures: List[Dict[str, Any]] = []
    matched_tools: List[Dict[str, str]] = []
    subtitle_cues: List[Dict[str, Any]] = []
    tail_sample_strings: List[str] = []
    seen_hits: Set[Tuple[str, str]] = set()

    # Scan trailing appended bytes FIRST with high sensitivity
    if tail_bytes and tail_offset is not None:
        _scan_magic_signatures(
            blob=tail_bytes,
            source_label="trailing_appended_bytes",
            base_offset=tail_offset,
            strict_jpeg=False,
            results=signatures,
        )
        _extract_matching_strings(
            blob=tail_bytes,
            source_label="trailing_appended_bytes",
            seen_hits=seen_hits,
            matched_tools=matched_tools,
            subtitle_cues=subtitle_cues,
            sample_strings=tail_sample_strings,
        )

    # Scan embedded metadata box payloads
    meta_bytes_total = 0
    for source_name, base_offset, blob in meta_blobs:
        meta_bytes_total += len(blob)
        label = f"embedded_{source_name}"
        _scan_magic_signatures(
            blob=blob,
            source_label=label,
            base_offset=base_offset,
            strict_jpeg=True,
            results=signatures,
        )
        _extract_matching_strings(
            blob=blob,
            source_label=label,
            seen_hits=seen_hits,
            matched_tools=matched_tools,
            subtitle_cues=subtitle_cues,
            sample_strings=tail_sample_strings,
        )

    ai_hits = [m for m in matched_tools if m["category"] in {"ai_generator", "deepfake_tool", "ai_audio", "provenance"}]
    return {
        "tail_bytes_scanned": len(tail_bytes),
        "tail_truncated": trailing_bytes_count > len(tail_bytes) if tail_bytes else False,
        "metadata_bytes_scanned": meta_bytes_total,
        "embedded_signatures": signatures,
        "signature_count": len(signatures),
        "matched_software_strings": matched_tools,
        "ai_or_provenance_hits": ai_hits,
        "subtitle_cues_detected": subtitle_cues,
        "tail_readable_strings_preview": tail_sample_strings,
    }


# ---------------------------------------------------------------------------
# Public Entry Point
# ---------------------------------------------------------------------------


def analyze_video_forensics(video_path: str | Path, max_frames: int = DEFAULT_MAX_FRAMES) -> Dict[str, Any]:
    """Run deep Layer-2 forensic analysis on a video file (read-only).

    Always computes SHA-256 on the untouched original file BEFORE parsing or
    decoding any bytes. Cleans up any temporary working directory inside a
    strict ``finally:`` block and never leaks absolute local personal paths.
    """
    target = Path(video_path).expanduser().resolve()
    if not target.is_file():
        raise FileNotFoundError(f"Video file not found: {target.name}")

    clamped_max_frames = max(MIN_FRAMES_LIMIT, min(MAX_FRAMES_LIMIT, int(max_frames)))
    errors: List[str] = []
    anomalies: List[Dict[str, str]] = []

    # ── MANDATORY FIRST RULE: Read-only SHA-256 BEFORE any analysis ──
    file_size = target.stat().st_size
    sha256_hex = _compute_sha256_streaming(target)
    file_info = {
        "filename": target.name,
        "extension": target.suffix.lower(),
        "file_size_bytes": file_size,
        "sha256": sha256_hex,
        "sha256_computed_first": True,
        "read_only": True,
    }

    # 1. Pure-Python MP4/MOV Atom/Box Parser
    mp4_boxes, meta_blobs, tail_bytes = parse_mp4_boxes(target, file_size=file_size)

    if mp4_boxes["trailing_bytes_detected"]:
        _add_anomaly(
            anomalies,
            code="trailing_appended_bytes",
            severity="high",
            layer="mp4_boxes",
            detail=(
                f"Detected {mp4_boxes['trailing_bytes_count']} bytes appended after the "
                f"last known box at offset {mp4_boxes['last_known_box_end_offset']}."
            ),
        )
    if mp4_boxes["is_mp4_mov"]:
        if not mp4_boxes["has_ftyp"]:
            _add_anomaly(anomalies, "missing_ftyp_box", "low", "mp4_boxes", "MP4/MOV lacks leading ftyp box.")
        if mp4_boxes["moov_count"] > 1:
            _add_anomaly(
                anomalies,
                "multiple_moov_boxes",
                "medium",
                "mp4_boxes",
                f"Found {mp4_boxes['moov_count']} top-level moov boxes (possible append/remux).",
            )
        if mp4_boxes["has_uuid"]:
            _add_anomaly(
                anomalies,
                "uuid_box_present",
                "low",
                "mp4_boxes",
                f"Found {mp4_boxes['uuid_count']} custom uuid metadata box(es).",
            )
        if mp4_boxes["unknown_top_level_boxes"]:
            _add_anomaly(
                anomalies,
                "unknown_top_level_boxes",
                "medium",
                "mp4_boxes",
                f"Non-standard top-level box types: {', '.join(mp4_boxes['unknown_top_level_boxes'][:10])}.",
            )
        for w in mp4_boxes["warnings"]:
            if w.startswith("truncated_box_") or w.startswith("invalid_box_size_"):
                _add_anomaly(anomalies, "malformed_box_structure", "medium", "mp4_boxes", w)

    # 2. Container & Stream Inspection via ffprobe
    container_streams = inspect_container_streams(target, gop_frame_cap=GOP_FRAME_CAP)
    duration_sec: Optional[float] = None
    if container_streams.get("status") == "ok":
        duration_sec = container_streams.get("format", {}).get("duration_sec")
        for item in container_streams.get("hidden_or_secondary_streams", []):
            sev = "medium" if item["reason"] in {"non_default_hidden_audio_stream", "secondary_video_stream"} else "low"
            _add_anomaly(
                anomalies,
                code="secondary_or_hidden_stream",
                severity=sev,
                layer="container_streams",
                detail=f"Stream #{item['index']} ({item['codec_type']}/{item.get('codec_name') or 'unknown'}): {item['reason']}.",
            )
        # Flag suspicious software/encoder tags
        for tag_info in container_streams.get("software_tags_found", []):
            val_l = tag_info["value"].lower()
            if any(k in val_l for k in ("lavf", "ffmpeg", "handbrake", "x264", "x265", "libx264", "libx265")):
                _add_anomaly(
                    anomalies,
                    code="reencode_tag_detected",
                    severity="low",
                    layer="container_streams",
                    detail=f"{tag_info['scope']}.{tag_info['key']}={tag_info['value']}",
                )
        # Flag unusual GOP structure if available
        gop = container_streams.get("gop_analysis", {})
        if gop.get("status") == "ok" and gop.get("frames_inspected", 0) >= 15:
            counts = gop.get("counts", {})
            inspected = gop["frames_inspected"]
            if counts.get("I", 0) == inspected:
                _add_anomaly(
                    anomalies,
                    code="all_intra_frames",
                    severity="low",
                    layer="container_streams",
                    detail=f"All {inspected} inspected frames are I-frames (unusual for consumer video; possible edit export).",
                )
            gop_lens = gop.get("gop_lengths") or []
            if len(gop_lens) >= 3 and max(gop_lens) > min(gop_lens) * 3:
                _add_anomaly(
                    anomalies,
                    code="irregular_gop_intervals",
                    severity="medium",
                    layer="container_streams",
                    detail=f"GOP lengths vary widely (min={min(gop_lens)}, max={max(gop_lens)} frames).",
                )
    elif container_streams.get("status") == "error":
        errors.append(str(container_streams.get("error")))

    # 3 & 4. Frame Extraction, Temporal Continuity & Cross-Frame Noise / PRNU
    temp_dir_used = False
    temp_dir_removed = True
    temporal_continuity: Dict[str, Any]
    noise_prnu_consistency: Dict[str, Any]

    with tempfile.TemporaryDirectory(prefix="veritrace_viddeep_") as tmp_str:
        temp_dir_used = True
        tmp_path = Path(tmp_str)
        try:
            frame_paths, extractor, extract_err = _extract_frames_to_dir(
                target=target,
                work_dir=tmp_path,
                max_frames=clamped_max_frames,
                duration_sec=duration_sec,
            )
            if frame_paths:
                temporal_continuity, noise_prnu_consistency = _analyze_frames_temporal_and_prnu(
                    frame_paths=frame_paths,
                    extractor=extractor,
                    duration_sec=duration_sec,
                )
            else:
                reason = extract_err or "no_frames_extracted"
                errors.append(reason)
                temporal_continuity = {"status": "skipped", "extractor": extractor, "reason": reason}
                noise_prnu_consistency = {"status": "skipped", "extractor": extractor, "reason": reason}
        finally:
            # TemporaryDirectory handles deletion on context exit; verify afterward.
            pass
    temp_dir_removed = not tmp_path.exists()

    # Translate temporal & PRNU findings into consolidated anomalies
    if temporal_continuity.get("status") == "ok":
        if temporal_continuity.get("frozen_duplicate_pairs"):
            _add_anomaly(
                anomalies,
                code="frozen_duplicate_frames",
                severity="medium",
                layer="temporal_continuity",
                detail=f"Detected {len(temporal_continuity['frozen_duplicate_pairs'])} frozen/duplicate frame pair(s).",
            )
        if temporal_continuity.get("abrupt_cuts"):
            _add_anomaly(
                anomalies,
                code="abrupt_scene_cut",
                severity="medium",
                layer="temporal_continuity",
                detail=f"Detected {len(temporal_continuity['abrupt_cuts'])} abrupt luminance/histogram cut(s).",
            )
        if temporal_continuity.get("motion_jumps"):
            _add_anomaly(
                anomalies,
                code="motion_discontinuity_jump",
                severity="medium",
                layer="temporal_continuity",
                detail=f"Detected {len(temporal_continuity['motion_jumps'])} unnatural frame-to-frame motion jump(s).",
            )
        if temporal_continuity.get("resolution_change_frames"):
            _add_anomaly(
                anomalies,
                code="midstream_resolution_change",
                severity="high",
                layer="temporal_continuity",
                detail=f"Frame resolution changed at indices {temporal_continuity['resolution_change_frames']}.",
            )

    if noise_prnu_consistency.get("status") == "ok":
        cv = noise_prnu_consistency.get("coefficient_of_variation", 0.0)
        if cv >= 0.60:
            _add_anomaly(
                anomalies,
                code="prnu_noise_high_inconsistency",
                severity="high",
                layer="noise_prnu_consistency",
                detail=f"Cross-frame noise variance CV={cv:.4f} indicates strong inconsistency (possible splice/overlay/face swap).",
            )
        elif cv >= 0.35:
            _add_anomaly(
                anomalies,
                code="prnu_noise_moderate_inconsistency",
                severity="medium",
                layer="noise_prnu_consistency",
                detail=f"Cross-frame noise variance CV={cv:.4f} indicates moderate cross-frame noise variation.",
            )
        if noise_prnu_consistency.get("outlier_frames"):
            idxs = [o["frame_index"] for o in noise_prnu_consistency["outlier_frames"]]
            _add_anomaly(
                anomalies,
                code="prnu_noise_outlier_frames",
                severity="medium",
                layer="noise_prnu_consistency",
                detail=f"Noise variance outlier frame(s): {idxs}.",
            )

    # 5. Pure-Python Subtitle & Binary Carving
    binary_carving = run_binary_carving(
        meta_blobs=meta_blobs,
        tail_bytes=tail_bytes,
        tail_offset=mp4_boxes.get("trailing_bytes_offset"),
        trailing_bytes_count=int(mp4_boxes.get("trailing_bytes_count", 0)),
    )

    for sig in binary_carving["embedded_signatures"]:
        sev = "high" if sig["source"] == "trailing_appended_bytes" else "medium"
        _add_anomaly(
            anomalies,
            code="embedded_binary_signature",
            severity=sev,
            layer="binary_carving",
            detail=f"Carved {sig['signature']} ({sig['description']}) in {sig['source']} at offset {sig['offset']}.",
        )
    for hit in binary_carving["ai_or_provenance_hits"]:
        _add_anomaly(
            anomalies,
            code="ai_or_provenance_string",
            severity="high" if hit["category"] in {"ai_generator", "deepfake_tool", "ai_audio"} else "medium",
            layer="binary_carving",
            detail=f"{hit['label']} matched in {hit['source']}.",
        )
    if binary_carving["subtitle_cues_detected"]:
        _add_anomaly(
            anomalies,
            code="embedded_subtitle_cues",
            severity="low",
            layer="binary_carving",
            detail=f"Detected {len(binary_carving['subtitle_cues_detected'])} embedded subtitle cue/header string(s).",
        )

    high_count = sum(1 for a in anomalies if a["severity"] == "high")
    med_count = sum(1 for a in anomalies if a["severity"] == "medium")
    low_count = sum(1 for a in anomalies if a["severity"] == "low")
    if high_count > 0:
        summary = "high_forensic_attention_required"
    elif med_count > 0:
        summary = "moderate_anomalies_detected"
    elif low_count > 0:
        summary = "minor_informational_findings"
    else:
        summary = "no_significant_anomalies_detected"

    return {
        "schema_version": SCHEMA_VERSION,
        "layer": "layer_2_video_forensics",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "file_info": file_info,
        "mp4_boxes": mp4_boxes,
        "container_streams": container_streams,
        "temporal_continuity": temporal_continuity,
        "noise_prnu_consistency": noise_prnu_consistency,
        "binary_carving": binary_carving,
        "anomalies": anomalies,
        "risk_indicators": {
            "anomaly_count": len(anomalies),
            "high_severity_count": high_count,
            "medium_severity_count": med_count,
            "low_severity_count": low_count,
            "summary": summary,
        },
        "errors": [_sanitize_text(e, source_path=target) for e in errors],
        "cleanup": {
            "temp_dir_used": temp_dir_used,
            "temp_dir_removed": temp_dir_removed,
        },
    }


def _run_self_test() -> None:
    """Self-test using a temporary synthetic MP4 + appended test payload."""
    ffmpeg_bin = shutil.which("ffmpeg")
    print(f"[video_deep self-test] ffmpeg_available={bool(ffmpeg_bin)} ffprobe_available={bool(shutil.which('ffprobe'))}")

    with tempfile.TemporaryDirectory(prefix="veritrace_viddeep_selftest_") as td_str:
        td = Path(td_str)
        clean_mp4 = td / "clean_sample.mp4"
        appended_mp4 = td / "payload_sample.mp4"

        if ffmpeg_bin:
            # Generate a 2.5s synthetic clip with motion, noise, and mono tone audio
            cmd = [
                ffmpeg_bin,
                "-y",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc=duration=2.5:size=320x240:rate=10",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:duration=2.5",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-g",
                "10",
                "-c:a",
                "aac",
                "-shortest",
                str(clean_mp4),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
            if proc.returncode != 0 or not clean_mp4.is_file():
                raise RuntimeError(f"Failed to synthesize self-test MP4: {proc.stderr[:300]}")
        else:
            # Minimal valid ISO BMFF ftyp + moov + mdat stub for parser/carving test without ffmpeg
            ftyp_body = b"isom\x00\x00\x02\x00isommp42"
            ftyp = struct.pack(">I4s", 8 + len(ftyp_body), b"ftyp") + ftyp_body
            moov_body = b"test_moov_placeholder_RunwayML"
            moov = struct.pack(">I4s", 8 + len(moov_body), b"moov") + moov_body
            mdat_body = b"\x00" * 64
            mdat = struct.pack(">I4s", 8 + len(mdat_body), b"mdat") + mdat_body
            clean_mp4.write_bytes(ftyp + moov + mdat)

        clean_sha_before = _compute_sha256_streaming(clean_mp4)
        clean_report = analyze_video_forensics(clean_mp4, max_frames=8)
        clean_sha_after = _compute_sha256_streaming(clean_mp4)
        assert clean_sha_before == clean_sha_after, "Input file was modified during analysis!"
        assert clean_report["file_info"]["sha256"] == clean_sha_before
        assert clean_report["file_info"]["sha256_computed_first"] is True
        assert clean_report["mp4_boxes"]["is_mp4_mov"] is True
        assert clean_report["mp4_boxes"]["trailing_bytes_detected"] is False
        assert clean_report["cleanup"]["temp_dir_removed"] is True

        # Create a copy with appended trailing payload containing ZIP, PDF, PNG, ELF, RAR, and AI tool marker
        payload = (
            b"PK\x03\x04dummy_zip_entry_"
            b"%PDF-1.7\n%testpdf\n"
            b"\x89PNG\r\n\x1a\ndummy_png_"
            b"\x7fELFdummy_elf_"
            b"Rar!\x1a\x07\x00dummy_rar_"
            b"RunwayML synthetic overlay WEBVTT 00:00:01.000 --> 00:00:02.000"
        )
        appended_mp4.write_bytes(clean_mp4.read_bytes() + payload)
        app_sha_before = _compute_sha256_streaming(appended_mp4)
        app_report = analyze_video_forensics(appended_mp4, max_frames=8)
        app_sha_after = _compute_sha256_streaming(appended_mp4)
        assert app_sha_before == app_sha_after, "Appended file was modified during analysis!"
        assert app_report["file_info"]["sha256"] == app_sha_before
        assert app_report["mp4_boxes"]["trailing_bytes_detected"] is True
        assert app_report["mp4_boxes"]["trailing_bytes_count"] == len(payload)

        found_sigs = {s["signature"] for s in app_report["binary_carving"]["embedded_signatures"]}
        for expected in ("ZIP", "PDF", "PNG", "ELF", "RAR"):
            assert expected in found_sigs, f"Expected carved signature {expected}, got {found_sigs}"
        found_ai = {h["keyword"] for h in app_report["binary_carving"]["ai_or_provenance_hits"]}
        assert "runwayml" in found_ai, f"Expected runwayml AI tag hit, got {found_ai}"
        assert app_report["binary_carving"]["subtitle_cues_detected"], "Expected subtitle cue detection"

        # Ensure JSON serializability & zero leaked local personal paths
        for label, rep in (("clean", clean_report), ("appended", app_report)):
            dumped = json.dumps(rep)
            assert not _PATH_LEAK_RE.search(dumped), f"Personal path leaked in {label} report!"
            assert "jaydip" not in dumped.lower(), f"User path token leaked in {label} report!"

        if ffmpeg_bin:
            assert app_report["container_streams"]["status"] == "ok"
            assert app_report["container_streams"]["gop_analysis"]["status"] == "ok"
            assert app_report["temporal_continuity"]["status"] == "ok"
            assert app_report["temporal_continuity"]["frames_analyzed"] >= 2
            assert app_report["noise_prnu_consistency"]["status"] == "ok"

        summary = {
            "status": "PASS",
            "clean_sha256_prefix": clean_report["file_info"]["sha256"][:16],
            "clean_top_boxes": clean_report["mp4_boxes"]["top_level_box_types"],
            "appended_trailing_bytes": app_report["mp4_boxes"]["trailing_bytes_count"],
            "carved_signatures": sorted(found_sigs),
            "ai_or_provenance_hits": sorted(found_ai),
            "subtitle_cues": len(app_report["binary_carving"]["subtitle_cues_detected"]),
            "ffprobe_status": app_report["container_streams"].get("status"),
            "gop_counts": app_report["container_streams"].get("gop_analysis", {}).get("counts"),
            "frames_analyzed": app_report["temporal_continuity"].get("frames_analyzed"),
            "mean_luminance_mad": app_report["temporal_continuity"].get("mean_luminance_mad"),
            "prnu_mean_var": app_report["noise_prnu_consistency"].get("mean_noise_variance"),
            "prnu_cv": app_report["noise_prnu_consistency"].get("coefficient_of_variation"),
            "temp_dir_removed": app_report["cleanup"]["temp_dir_removed"],
            "json_bytes": len(json.dumps(app_report)),
        }
        print(json.dumps(summary, indent=2))

    assert not td.exists(), "Self-test temporary directory was not cleaned up!"
    print("[video_deep self-test] OK (all assertions passed, temp dir removed)")


if __name__ == "__main__":
    _run_self_test()

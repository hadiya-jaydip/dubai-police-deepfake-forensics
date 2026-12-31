"""Deep Layer-1 Image Forensics Extraction for VeriTrace DF.

Implements read-only, evidence-preserving forensic extraction on still images:
1. Metadata & File Structure: EXIF/XMP/IPTC/MakerNotes/GPS/software tags via
   Pillow (plus optional ``exifread`` and ``exiftool`` CLI when available),
   embedded JPEG thumbnail detection, segment/chunk summary, trailing-byte
   detection, and JPEG quantization table (DQT) inspection.
2. Error Level Analysis (ELA): in-memory JPEG recompression at quality=90 and
   quality=95, pixel-wise absolute difference, amplified PNG data URLs, and
   global + 8x8 regional variance statistics.
3. Noise & Sensor Fingerprinting (PRNU residual approximation): high-pass
   spatial residual (grayscale minus Gaussian blur), 8x8 tile noise variance
   map, and robust anomaly coefficient flagging inconsistent or missing-noise
   regions (e.g., AI-inpainted or spliced zones).
4. Clone / Copy-Move Detection: block-based quantized 2D DCT coefficient
   matching across displaced non-overlapping regions with shift-vector
   clustering.
5. Luminance Gradient & RGB Histogram Sweep + C2PA / GNU-strings-style Binary
   Signature Carving (Adobe, Photoshop, Midjourney, Flux, SynthID, C2PA,
   IPTC trainedAlgorithmicMedia, and related provenance markers).

Read-only chain-of-custody rule:
Raw file bytes are read once and hashed with SHA-256 *before* any image
decoding or metadata parsing occurs. All decoding operates on in-memory copies.
No absolute local personal filesystem paths are emitted in the returned dict.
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
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import ExifTags, Image, ImageFilter, ImageOps

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_MAX_ELA_SIDE = 1280
_MAX_NOISE_SIDE = 1024
_MAX_CLONE_SIDE = 512
_PREVIEW_MAX_SIDE = 640
_GRID_SIZE = 8
_MAX_CARVE_BYTES = 8 * 1024 * 1024  # scan full file up to 8 MB
_CARVE_HEAD_BYTES = 2 * 1024 * 1024
_CARVE_TAIL_BYTES = 512 * 1024

# Standard JPEG zigzag scan order (index -> linear 0..63 in row-major 8x8 matrix)
_ZIGZAG_ORDER: Tuple[int, ...] = (
    0,  1,  8,  16, 9,  2,  3,  10,
    17, 24, 32, 25, 18, 11, 4,  5,
    12, 19, 26, 33, 40, 48, 41, 34,
    27, 20, 13, 6,  7,  14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36,
    29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46,
    53, 60, 61, 54, 47, 55, 62, 63,
)

# Standard ISO/IEC 10918-1 Annex K luminance quantization table (row-major 8x8)
_STD_LUMA_QT = np.array(
    [
        [16, 11, 10, 16, 24, 40, 51, 61],
        [12, 12, 14, 19, 26, 58, 60, 55],
        [14, 13, 16, 24, 40, 57, 69, 56],
        [14, 17, 22, 29, 51, 87, 80, 62],
        [18, 22, 37, 56, 68, 109, 103, 77],
        [24, 35, 55, 64, 81, 104, 113, 92],
        [49, 64, 78, 87, 103, 121, 120, 101],
        [72, 92, 95, 98, 112, 100, 103, 99],
    ],
    dtype=np.float64,
)

_JPEG_MARKER_NAMES: Dict[int, str] = {
    0xD8: "SOI",
    0xD9: "EOI",
    0xDA: "SOS",
    0xDB: "DQT",
    0xDC: "DNL",
    0xDD: "DRI",
    0xC0: "SOF0",
    0xC1: "SOF1",
    0xC2: "SOF2",
    0xC3: "SOF3",
    0xC4: "DHT",
    0xFE: "COM",
    **{0xE0 + i: f"APP{i}" for i in range(16)},
}

# Binary ASCII signature catalog: (lowercase needle, label, category)
_BINARY_SIGNATURES: Tuple[Tuple[str, str, str], ...] = (
    # C2PA / Content Credentials / IPTC Digital Source Type
    ("c2pa", "C2PA Content Credentials", "provenance"),
    ("jumbf", "JUMBF Provenance Container", "provenance"),
    ("c2pa.actions", "C2PA Actions Manifest", "provenance"),
    ("trainedalgorithmicmedia", "IPTC trainedAlgorithmicMedia", "ai_provenance"),
    ("compositesynthetic", "IPTC compositeSynthetic", "ai_provenance"),
    ("digitalsourcetype", "IPTC digitalSourceType", "provenance"),
    ("compositewithalgorithmicmedia", "IPTC compositeWithAlgorithmicMedia", "ai_provenance"),
    ("algorithmicmedia", "IPTC algorithmicMedia", "ai_provenance"),
    ("synthid", "Google SynthID Watermark Marker", "ai_provenance"),
    # AI Generators
    ("midjourney", "Midjourney", "ai_generator"),
    ("black forest labs", "Black Forest Labs (Flux)", "ai_generator"),
    ("flux.1", "FLUX.1", "ai_generator"),
    ("flux1", "FLUX.1", "ai_generator"),
    ("flux", "Flux (verify context)", "ai_keyword"),
    ("stable diffusion", "Stable Diffusion", "ai_generator"),
    ("stablediffusion", "Stable Diffusion", "ai_generator"),
    ("comfyui", "ComfyUI", "ai_generator"),
    ("automatic1111", "AUTOMATIC1111", "ai_generator"),
    ("invokeai", "InvokeAI", "ai_generator"),
    ("novelai", "NovelAI", "ai_generator"),
    ("dreamstudio", "DreamStudio", "ai_generator"),
    ("dall-e", "DALL-E", "ai_generator"),
    ("dalle", "DALL-E", "ai_generator"),
    ("adobe firefly", "Adobe Firefly", "ai_generator"),
    ("firefly", "Firefly", "ai_generator"),
    ("google imagen", "Google Imagen", "ai_generator"),
    ("imagen 3", "Google Imagen 3", "ai_generator"),
    ("imagen 4", "Google Imagen 4", "ai_generator"),
    ("made with google ai", "Made with Google AI", "ai_provenance"),
    ("leonardo.ai", "Leonardo.ai", "ai_generator"),
    ("ideogram", "Ideogram", "ai_generator"),
    ("runwayml", "RunwayML", "ai_generator"),
    ("sora", "OpenAI Sora", "ai_keyword"),
    ("kling", "Kling AI", "ai_keyword"),
    ("openai", "OpenAI", "ai_provenance"),
    ("ai generated", "Explicit 'AI generated' marker", "ai_provenance"),
    ("ai-generated", "Explicit 'AI-generated' marker", "ai_provenance"),
    ("generated by ai", "Explicit 'generated by AI' marker", "ai_provenance"),
    # Editing / Encoding Software
    ("adobe photoshop", "Adobe Photoshop", "editing_software"),
    ("photoshop", "Photoshop", "editing_software"),
    ("adobe lightroom", "Adobe Lightroom", "editing_software"),
    ("adobe", "Adobe", "editing_software"),
    ("gimp", "GIMP", "editing_software"),
    ("canva", "Canva", "editing_software"),
    ("affinity photo", "Affinity Photo", "editing_software"),
    ("pixelmator", "Pixelmator", "editing_software"),
    ("snapseed", "Snapseed", "editing_software"),
    ("facetune", "Facetune", "editing_software"),
    ("pillow", "Python Pillow", "encoding_library"),
    ("pil ", "Python PIL", "encoding_library"),
    ("lavf", "FFmpeg/Lavf", "encoding_library"),
    ("ffmpeg", "FFmpeg", "encoding_library"),
    ("exiftool", "ExifTool", "metadata_tool"),
)

_IPTC_TAG_NAMES: Dict[int, str] = {
    5: "ObjectName",
    25: "Keywords",
    55: "DateCreated",
    60: "TimeCreated",
    62: "DigitalCreationDate",
    63: "DigitalCreationTime",
    65: "OriginatingProgram",
    70: "ProgramVersion",
    80: "Byline",
    85: "BylineTitle",
    90: "City",
    95: "ProvinceState",
    101: "Country",
    103: "OriginalTransmissionReference",
    105: "Headline",
    110: "Credit",
    115: "Source",
    116: "CopyrightNotice",
    120: "CaptionAbstract",
    122: "WriterEditor",
}

_WIN_PATH_RE = re.compile(r"(?i)\b[a-z]:\\(?:[^\\/:*?\"<>|\r\n]+\\)*[^\\/:*?\"<>|\r\n]*")
_WIN_PATH_FWD_RE = re.compile(r"(?i)\b[a-z]:/(?:[^/:*?\"<>|\r\n]+/)*[^/:*?\"<>|\r\n]*")
_POSIX_PERSONAL_PATH_RE = re.compile(r"(?:/Users|/home|/private/var/folders|/tmp)/[^\s'\",;\]\)]+")
_ASCII_RUN_RE = re.compile(rb"[ -~]{4,}")
_EXIFTOOL_DROP_KEYS = {
    "SourceFile",
    "Directory",
    "FilePermissions",
    "FileAccessDate",
    "FileInodeChangeDate",
}


# ---------------------------------------------------------------------------
# Path Sanitization & JSON Helpers
# ---------------------------------------------------------------------------


def _sanitize_string(value: str, forbidden_roots: Sequence[str] = ()) -> str:
    """Strip any local absolute filesystem paths from a text value."""
    out = value
    for root in forbidden_roots:
        if root:
            out = out.replace(root, "<redacted_path>")
            out = out.replace(root.replace("\\", "/"), "<redacted_path>")
    out = _WIN_PATH_RE.sub("<redacted_path>", out)
    out = _WIN_PATH_FWD_RE.sub("<redacted_path>", out)
    out = _POSIX_PERSONAL_PATH_RE.sub("<redacted_path>", out)
    return out


def _to_json_safe(
    value: Any,
    forbidden_roots: Sequence[str] = (),
    max_str_len: int = 400,
) -> Any:
    """Recursively convert Pillow/numpy/raw objects into JSON-serializable values."""
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return round(value, 6)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        val = float(value)
        return None if (math.isnan(val) or math.isinf(val)) else round(val, 6)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, np.ndarray):
        return _to_json_safe(value.tolist(), forbidden_roots, max_str_len)
    if isinstance(value, bytes):
        printable = "".join(chr(b) if 32 <= b < 127 else "." for b in value[:128])
        cleaned = _sanitize_string(printable, forbidden_roots)
        return f"<bytes len={len(value)} preview={cleaned[:64]!r}>"
    if isinstance(value, str):
        cleaned = _sanitize_string(value.replace("\x00", "").strip(), forbidden_roots)
        if len(cleaned) > max_str_len:
            return cleaned[:max_str_len] + f"...<truncated {len(cleaned) - max_str_len} chars>"
        return cleaned
    if isinstance(value, Path):
        return _sanitize_string(value.name, forbidden_roots)
    if isinstance(value, dict):
        return {
            _sanitize_string(str(k), forbidden_roots): _to_json_safe(v, forbidden_roots, max_str_len)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple, set)):
        return [_to_json_safe(item, forbidden_roots, max_str_len) for item in value]
    # Pillow IFDRational / Fraction-like
    try:
        num = float(value)
        if not (math.isnan(num) or math.isinf(num)):
            return round(num, 6)
    except Exception:
        pass
    return _sanitize_string(str(value), forbidden_roots)[:max_str_len]


def _encode_png_data_url(rgb_array: np.ndarray, max_side: int = _PREVIEW_MAX_SIDE) -> str:
    """Encode a uint8 RGB array as a compact base64 PNG data URL."""
    img = Image.fromarray(rgb_array.astype(np.uint8), mode="RGB")
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side), Image.Resampling.BILINEAR)
    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=4)
    return f"data:image/png;base64,{base64.b64encode(buf.getvalue()).decode('ascii')}"


def _to_rgb_image(img: Image.Image) -> Image.Image:
    """Convert any PIL image safely to RGB (compositing transparency on white)."""
    img = ImageOps.exif_transpose(img)
    if img.mode == "RGB":
        return img.copy()
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[-1])
        return bg
    return img.convert("RGB")


def _downscale_copy(img: Image.Image, max_side: int) -> Image.Image:
    """Return a resized copy preserving aspect ratio if larger than max_side."""
    out = img.copy()
    if max(out.size) > max_side:
        out.thumbnail((max_side, max_side), Image.Resampling.BILINEAR)
    return out


def _estimate_jpeg_quality_from_luma_qt(qt_8x8: np.ndarray) -> Optional[int]:
    """Estimate approximate IJG JPEG quality (1..100) from luminance DQT table."""
    if qt_8x8.shape != (8, 8):
        return None
    flat_qt = qt_8x8.astype(np.float64)
    if np.all(flat_qt <= 1.0):
        return 100
    best_q = 1
    best_err = float("inf")
    for q in range(1, 101):
        scale = 5000.0 / q if q < 50 else 200.0 - 2.0 * q
        ref = np.floor((_STD_LUMA_QT * scale + 50.0) / 100.0)
        ref = np.clip(ref, 1.0, 255.0)
        err = float(np.mean(np.abs(flat_qt - ref)))
        if err < best_err:
            best_err = err
            best_q = q
    return best_q


# ---------------------------------------------------------------------------
# 1. Raw JPEG Structure, DQT, Embedded Thumbnail, Metadata Extraction
# ---------------------------------------------------------------------------


def _parse_dqt_payload(payload: bytes) -> List[Dict[str, Any]]:
    """Parse one or more JPEG Quantization Tables from a DQT (0xFFDB) segment."""
    tables: List[Dict[str, Any]] = []
    pos = 0
    length = len(payload)
    while pos < length:
        pq_tq = payload[pos]
        pos += 1
        precision = 16 if (pq_tq >> 4) else 8
        table_id = pq_tq & 0x0F
        entry_bytes = 2 if precision == 16 else 1
        needed = 64 * entry_bytes
        if pos + needed > length:
            break
        raw_vals = payload[pos : pos + needed]
        pos += needed
        if precision == 8:
            zz_vals = list(raw_vals)
        else:
            zz_vals = list(struct.unpack(">64H", raw_vals))
        matrix = np.zeros((8, 8), dtype=np.int32)
        for zz_idx, lin_idx in enumerate(_ZIGZAG_ORDER):
            matrix[lin_idx // 8, lin_idx % 8] = zz_vals[zz_idx]
        est_q = _estimate_jpeg_quality_from_luma_qt(matrix) if table_id == 0 else None
        tables.append(
            {
                "table_id": int(table_id),
                "precision_bits": int(precision),
                "zigzag_values": [int(v) for v in zz_vals],
                "matrix_8x8": [[int(x) for x in row] for row in matrix.tolist()],
                "min_value": int(matrix.min()),
                "max_value": int(matrix.max()),
                "mean_value": round(float(matrix.mean()), 3),
                "estimated_ijg_quality": est_q,
            }
        )
    return tables


def _detect_exif_thumbnail_in_app1(exif_payload: bytes, app1_data_offset: int) -> Dict[str, Any]:
    """Inspect raw APP1 Exif payload for embedded JPEG thumbnail (IFD1 or SOI/EOI)."""
    result: Dict[str, Any] = {
        "has_embedded_thumbnail": False,
        "thumbnail_offset": None,
        "thumbnail_size_bytes": 0,
        "detection_method": None,
    }
    if not exif_payload.startswith(b"Exif\x00\x00") or len(exif_payload) < 14:
        return result

    tiff_base = 6
    tiff = exif_payload[tiff_base:]
    byte_order = tiff[:2]
    if byte_order == b"II":
        endian = "<"
    elif byte_order == b"MM":
        endian = ">"
    else:
        endian = None

    # Method 1: Parse TIFF IFD0 -> next IFD (IFD1) -> JPEGInterchangeFormat (0x0201) & Length (0x0202)
    if endian is not None:
        try:
            magic = struct.unpack(endian + "H", tiff[2:4])[0]
            if magic == 42:
                ifd0_off = struct.unpack(endian + "I", tiff[4:8])[0]
                if ifd0_off + 2 <= len(tiff):
                    n0 = struct.unpack(endian + "H", tiff[ifd0_off : ifd0_off + 2])[0]
                    next_off_pos = ifd0_off + 2 + n0 * 12
                    if next_off_pos + 4 <= len(tiff):
                        ifd1_off = struct.unpack(endian + "I", tiff[next_off_pos : next_off_pos + 4])[0]
                        if ifd1_off > 0 and ifd1_off + 2 <= len(tiff):
                            n1 = struct.unpack(endian + "H", tiff[ifd1_off : ifd1_off + 2])[0]
                            thumb_off = None
                            thumb_len = 0
                            for i in range(n1):
                                ent = ifd1_off + 2 + i * 12
                                if ent + 12 > len(tiff):
                                    break
                                tag, ftype, count, val_off = struct.unpack(endian + "HHII", tiff[ent : ent + 12])
                                if tag == 0x0201:
                                    thumb_off = int(val_off)
                                elif tag == 0x0202:
                                    thumb_len = int(val_off)
                                _ = (ftype, count)
                            if thumb_off is not None and thumb_len > 0:
                                result.update(
                                    {
                                        "has_embedded_thumbnail": True,
                                        "thumbnail_offset": int(app1_data_offset + tiff_base + thumb_off),
                                        "thumbnail_size_bytes": int(thumb_len),
                                        "detection_method": "exif_ifd1_pointer",
                                    }
                                )
                                return result
        except struct.error:
            pass

    # Method 2: Raw embedded JPEG SOI/EOI scan inside EXIF payload
    soi = exif_payload.find(b"\xff\xd8\xff", tiff_base)
    if soi != -1:
        eoi = exif_payload.find(b"\xff\xd9", soi + 3)
        if eoi != -1:
            result.update(
                {
                    "has_embedded_thumbnail": True,
                    "thumbnail_offset": int(app1_data_offset + soi),
                    "thumbnail_size_bytes": int((eoi + 2) - soi),
                    "detection_method": "raw_soi_eoi_scan",
                }
            )
    return result


def _parse_iptc_app13(payload: bytes) -> Dict[str, Any]:
    """Parse Photoshop APP13 (8BIM resource 0x0404) IPTC record-2 tags."""
    tags: Dict[str, Any] = {}
    idx = 0
    length = len(payload)
    while idx < length - 12:
        pos = payload.find(b"8BIM", idx)
        if pos == -1 or pos + 12 > length:
            break
        res_id = struct.unpack(">H", payload[pos + 4 : pos + 6])[0]
        name_len = payload[pos + 6]
        padded_name_len = name_len + 1 if (name_len + 1) % 2 == 0 else name_len + 2
        size_pos = pos + 6 + padded_name_len
        if size_pos + 4 > length:
            break
        data_size = struct.unpack(">I", payload[size_pos : size_pos + 4])[0]
        data_start = size_pos + 4
        data_end = min(length, data_start + data_size)
        if res_id == 0x0404:
            iptc = payload[data_start:data_end]
            p = 0
            while p + 5 <= len(iptc):
                if iptc[p] != 0x1C:
                    p += 1
                    continue
                record = iptc[p + 1]
                dataset = iptc[p + 2]
                dlen = struct.unpack(">H", iptc[p + 3 : p + 5])[0]
                p += 5
                val_bytes = iptc[p : p + dlen]
                p += dlen
                if record == 2:
                    key = _IPTC_TAG_NAMES.get(dataset, f"IPTC_2_{dataset}")
                    text = val_bytes.decode("utf-8", errors="replace").strip()
                    if key in tags:
                        if isinstance(tags[key], list):
                            tags[key].append(text)
                        else:
                            tags[key] = [tags[key], text]
                    else:
                        tags[key] = text
        idx = data_end + (data_size % 2)
    return tags


def _extract_xmp_fields(xmp_text: str) -> Dict[str, Any]:
    """Extract common forensic XMP fields without heavy XML dependencies."""
    fields: Dict[str, str] = {}
    patterns = {
        "creator_tool": r"xmp:CreatorTool[\"']?\s*[>=]\s*[\"']?([^<\"']+)",
        "software_agent": r"stEvt:softwareAgent[\"']?\s*[>=]\s*[\"']?([^<\"']+)",
        "create_date": r"xmp:CreateDate[\"']?\s*[>=]\s*[\"']?([^<\"']+)",
        "modify_date": r"xmp:ModifyDate[\"']?\s*[>=]\s*[\"']?([^<\"']+)",
        "digital_source_type": r"Iptc4xmpExt:DigitalSourceType[\"']?\s*[>=]\s*[\"']?([^<\"']+)",
        "credit": r"photoshop:Credit[\"']?\s*[>=]\s*[\"']?([^<\"']+)",
        "document_id": r"xmpMM:DocumentID[\"']?\s*[>=]\s*[\"']?([^<\"']+)",
        "instance_id": r"xmpMM:InstanceID[\"']?\s*[>=]\s*[\"']?([^<\"']+)",
    }
    for key, pat in patterns.items():
        match = re.search(pat, xmp_text, flags=re.IGNORECASE)
        if match:
            val = match.group(1).strip()
            if val:
                fields[key] = val
    return fields


def _parse_jpeg_structure(raw: bytes) -> Dict[str, Any]:
    """Parse JPEG segments, DQT tables, APP/XMP/IPTC payloads, thumbnail, and trailing bytes."""
    structure: Dict[str, Any] = {
        "is_jpeg": raw[:2] == b"\xff\xd8",
        "segments": [],
        "dqt_tables": [],
        "dqt_table_count": 0,
        "estimated_jpeg_quality": None,
        "dqt_anomalies": [],
        "comments": [],
        "xmp_present": False,
        "xmp_fields": {},
        "iptc_present": False,
        "iptc_tags": {},
        "embedded_thumbnail": {
            "has_embedded_thumbnail": False,
            "thumbnail_offset": None,
            "thumbnail_size_bytes": 0,
            "detection_method": None,
        },
        "trailing_bytes_after_eoi": 0,
        "trailing_magic_hints": [],
    }
    if not structure["is_jpeg"]:
        return structure

    n = len(raw)
    pos = 2
    segments: List[Dict[str, Any]] = []
    dqt_tables: List[Dict[str, Any]] = []
    sos_reached = False

    while pos < n - 1:
        if raw[pos] != 0xFF:
            pos += 1
            continue
        while pos < n and raw[pos] == 0xFF:
            pos += 1
        if pos >= n:
            break
        marker = raw[pos]
        marker_pos = pos - 1
        pos += 1
        if marker == 0x00:
            continue
        name = _JPEG_MARKER_NAMES.get(marker, f"0xFF{marker:02X}")

        # Standalone markers without length
        if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
            segments.append({"marker": name, "offset": marker_pos, "length": 0})
            if marker == 0xD9:
                break
            continue

        if pos + 2 > n:
            break
        seg_len = struct.unpack(">H", raw[pos : pos + 2])[0]
        if seg_len < 2 or pos + seg_len > n:
            break
        payload = raw[pos + 2 : pos + seg_len]
        data_offset = pos + 2
        segments.append({"marker": name, "offset": marker_pos, "length": seg_len})

        if marker == 0xDB:  # DQT
            dqt_tables.extend(_parse_dqt_payload(payload))
        elif marker == 0xFE:  # COM
            comment = payload.decode("utf-8", errors="replace").strip()
            if comment:
                structure["comments"].append(comment[:256])
        elif marker == 0xE1:  # APP1 (EXIF or XMP)
            if payload.startswith(b"Exif\x00\x00"):
                thumb = _detect_exif_thumbnail_in_app1(payload, data_offset)
                if thumb["has_embedded_thumbnail"]:
                    structure["embedded_thumbnail"] = thumb
            elif payload.startswith(b"http://ns.adobe.com/xap/1.0/\x00"):
                structure["xmp_present"] = True
                xmp_str = payload[29:].decode("utf-8", errors="ignore")
                structure["xmp_fields"].update(_extract_xmp_fields(xmp_str))
        elif marker == 0xED:  # APP13 (IPTC / Photoshop 8BIM)
            iptc = _parse_iptc_app13(payload)
            if iptc:
                structure["iptc_present"] = True
                structure["iptc_tags"].update(iptc)
        elif marker == 0xDA:  # SOS
            sos_reached = True
            break

        pos += seg_len

    # Check trailing bytes after final EOI marker
    last_eoi = raw.rfind(b"\xff\xd9")
    if last_eoi != -1:
        tail_start = last_eoi + 2
        tail_len = n - tail_start
        if tail_len > 0:
            tail = raw[tail_start : min(n, tail_start + 64)]
            structure["trailing_bytes_after_eoi"] = int(tail_len)
            magic_sigs = [
                (b"PK\x03\x04", "ZIP"),
                (b"%PDF", "PDF"),
                (b"\x89PNG", "PNG"),
                (b"\xff\xd8\xff", "JPEG"),
                (b"\x7fELF", "ELF"),
                (b"Rar!", "RAR"),
            ]
            for magic, label in magic_sigs:
                if magic in raw[tail_start:]:
                    structure["trailing_magic_hints"].append(label)
            _ = tail

    # DQT anomalies
    dqt_anomalies: List[str] = []
    if len(dqt_tables) > 2:
        dqt_anomalies.append(f"unusual_dqt_table_count:{len(dqt_tables)}")
    if any(t["precision_bits"] == 16 for t in dqt_tables):
        dqt_anomalies.append("16bit_dqt_precision")
    if any(t["min_value"] == 1 and t["max_value"] == 1 for t in dqt_tables):
        dqt_anomalies.append("flat_unity_quantization_table_q100")

    est_quality = None
    for t in dqt_tables:
        if t["table_id"] == 0 and t["estimated_ijg_quality"] is not None:
            est_quality = t["estimated_ijg_quality"]
            break

    structure["segments"] = segments[:64]
    structure["segment_count"] = len(segments)
    structure["sos_reached"] = sos_reached
    structure["dqt_tables"] = dqt_tables
    structure["dqt_table_count"] = len(dqt_tables)
    structure["estimated_jpeg_quality"] = est_quality
    structure["dqt_anomalies"] = dqt_anomalies
    return structure


def _parse_png_chunks(raw: bytes) -> Dict[str, Any]:
    """Summarize PNG chunks and detect trailing bytes after IEND."""
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return {"is_png": False}
    pos = 8
    chunks: List[Dict[str, Any]] = []
    trailing = 0
    while pos + 8 <= len(raw):
        length = struct.unpack(">I", raw[pos : pos + 4])[0]
        ctype = raw[pos + 4 : pos + 8].decode("latin-1", errors="replace")
        chunks.append({"type": ctype, "offset": pos, "length": int(length)})
        pos += 12 + length
        if ctype == "IEND":
            trailing = max(0, len(raw) - pos)
            break
    return {
        "is_png": True,
        "chunk_count": len(chunks),
        "chunks": chunks[:64],
        "trailing_bytes_after_iend": int(trailing),
    }


def _dms_to_decimal(dms: Sequence[Any], ref: str) -> Optional[float]:
    """Convert EXIF GPS degrees/minutes/seconds tuple to decimal degrees."""
    try:
        deg, mins, secs = (float(dms[0]), float(dms[1]), float(dms[2]))
        dec = deg + mins / 60.0 + secs / 3600.0
        if ref.upper() in ("S", "W"):
            dec = -dec
        return round(dec, 6)
    except Exception:
        return None


def _extract_exif_metadata(
    img: Image.Image,
    raw: bytes,
    target_path: Optional[Path],
    forbidden_roots: Sequence[str],
) -> Dict[str, Any]:
    """Extract EXIF/GPS/MakerNotes/Software tags via Pillow (+ optional exifread/exiftool)."""
    exif_tags: Dict[str, Any] = {}
    exif_sub_tags: Dict[str, Any] = {}
    gps_tags: Dict[str, Any] = {}
    gps_coords: Optional[Dict[str, float]] = None
    makernote_present = False
    makernote_bytes = 0
    software_tag: Optional[str] = None
    camera_fields_present: List[str] = []

    try:
        exif = img.getexif()
        if exif:
            for tag_id, value in exif.items():
                name = ExifTags.TAGS.get(tag_id, f"Tag_{tag_id}")
                if name == "MakerNote":
                    makernote_present = True
                    makernote_bytes = len(value) if isinstance(value, (bytes, bytearray)) else 0
                    continue
                exif_tags[name] = _to_json_safe(value, forbidden_roots)
                if name == "Software":
                    software_tag = _sanitize_string(str(value), forbidden_roots)
                if name in ("Make", "Model"):
                    camera_fields_present.append(name)

            # Exif Sub-IFD (0x8769)
            try:
                sub_ifd = exif.get_ifd(0x8769)
                for tag_id, value in sub_ifd.items():
                    name = ExifTags.TAGS.get(tag_id, f"SubTag_{tag_id}")
                    if name == "MakerNote":
                        makernote_present = True
                        makernote_bytes = len(value) if isinstance(value, (bytes, bytearray)) else 0
                        continue
                    exif_sub_tags[name] = _to_json_safe(value, forbidden_roots)
                    if name in ("ExposureTime", "FNumber", "ISOSpeedRatings", "FocalLength", "DateTimeOriginal"):
                        camera_fields_present.append(name)
            except Exception:
                pass

            # GPS IFD (0x8825)
            try:
                gps_ifd = exif.get_ifd(0x8825)
                for tag_id, value in gps_ifd.items():
                    name = ExifTags.GPSTAGS.get(tag_id, f"GPSTag_{tag_id}")
                    gps_tags[name] = _to_json_safe(value, forbidden_roots)
                lat_raw = gps_ifd.get(2)
                lat_ref = gps_ifd.get(1)
                lon_raw = gps_ifd.get(4)
                lon_ref = gps_ifd.get(3)
                if lat_raw and lat_ref and lon_raw and lon_ref:
                    lat = _dms_to_decimal(lat_raw, str(lat_ref))
                    lon = _dms_to_decimal(lon_raw, str(lon_ref))
                    if lat is not None and lon is not None:
                        gps_coords = {"latitude": lat, "longitude": lon}
            except Exception:
                pass
    except Exception:
        pass

    # Pillow info dict (e.g., PNG text chunks, XMP, ICC profile size)
    info_summary: Dict[str, Any] = {}
    xmp_from_info: Dict[str, Any] = {}
    icc_profile_bytes = 0
    for key, val in (img.info or {}).items():
        if key == "icc_profile" and isinstance(val, (bytes, bytearray)):
            icc_profile_bytes = len(val)
            info_summary["icc_profile_bytes"] = len(val)
            continue
        if key in ("exif", "photoshop"):
            info_summary[f"{key}_bytes"] = len(val) if isinstance(val, (bytes, bytearray)) else 0
            continue
        if "xmp" in str(key).lower():
            xmp_str = val.decode("utf-8", errors="ignore") if isinstance(val, (bytes, bytearray)) else str(val)
            xmp_from_info.update(_extract_xmp_fields(xmp_str))
            info_summary[str(key)] = f"<xmp len={len(xmp_str)}>"
            continue
        info_summary[str(key)] = _to_json_safe(val, forbidden_roots, max_str_len=240)

    # Optional: exifread enrichment (pure Python package if installed)
    exifread_available = False
    exifread_summary: Optional[Dict[str, Any]] = None
    try:
        import exifread  # type: ignore

        exifread_available = True
        tags = exifread.process_file(io.BytesIO(raw), details=True)
        er_out: Dict[str, Any] = {}
        for k, v in list(tags.items())[:80]:
            if "Thumbnail" in k or "MakerNote" in k:
                if "MakerNote" in k:
                    makernote_present = True
                continue
            er_out[k] = _to_json_safe(str(v), forbidden_roots, max_str_len=200)
        exifread_summary = er_out
    except ImportError:
        exifread_available = False
    except Exception:
        exifread_summary = {}

    # Optional: exiftool CLI enrichment (if installed)
    exiftool_bin = shutil.which("exiftool")
    exiftool_available = exiftool_bin is not None
    exiftool_summary: Optional[Dict[str, Any]] = None
    if exiftool_bin and target_path is not None:
        try:
            proc = subprocess.run(
                [exiftool_bin, "-j", "-G1", str(target_path)],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                parsed = json.loads(proc.stdout)
                if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
                    cleaned: Dict[str, Any] = {}
                    for k, v in parsed[0].items():
                        base_key = k.split(":")[-1]
                        if base_key in _EXIFTOOL_DROP_KEYS:
                            continue
                        cleaned[k] = _to_json_safe(v, forbidden_roots, max_str_len=200)
                    exiftool_summary = cleaned
                    if not software_tag:
                        for sw_k in ("EXIF:Software", "XMP:CreatorTool", "Software"):
                            if sw_k in cleaned and cleaned[sw_k]:
                                software_tag = str(cleaned[sw_k])
                                break
        except Exception:
            exiftool_summary = None

    return {
        "has_camera_exif": bool(camera_fields_present),
        "camera_fields_present": sorted(set(camera_fields_present)),
        "software": software_tag,
        "exif_ifd0": exif_tags,
        "exif_sub_ifd": exif_sub_tags,
        "makernotes": {
            "present": makernote_present,
            "size_bytes": int(makernote_bytes),
        },
        "gps": {
            "present": bool(gps_tags),
            "coordinates": gps_coords,
            "tags": gps_tags,
        },
        "icc_profile_bytes": int(icc_profile_bytes),
        "pillow_info": info_summary,
        "xmp_from_info": _to_json_safe(xmp_from_info, forbidden_roots),
        "exifread_available": exifread_available,
        "exifread_tags": exifread_summary,
        "exiftool_available": exiftool_available,
        "exiftool_tags": exiftool_summary,
    }


# ---------------------------------------------------------------------------
# 2. Error Level Analysis (ELA)
# ---------------------------------------------------------------------------


def _compute_ela_for_quality(
    rgb_img: Image.Image,
    quality: int,
    include_images: bool,
) -> Dict[str, Any]:
    """Re-save RGB image in memory at JPEG quality and compute ELA stats + preview."""
    buf = io.BytesIO()
    rgb_img.save(buf, format="JPEG", quality=quality, optimize=False)
    buf.seek(0)
    with Image.open(buf) as resaved:
        resaved_arr = np.asarray(resaved.convert("RGB"), dtype=np.float32)

    orig_arr = np.asarray(rgb_img, dtype=np.float32)
    diff = np.abs(orig_arr - resaved_arr)
    diff_mag = np.mean(diff, axis=2)  # per-pixel mean absolute error across RGB

    mean_val = float(np.mean(diff_mag))
    std_val = float(np.std(diff_mag))
    max_val = float(np.max(diff))
    median_val = float(np.median(diff_mag))
    p95_val = float(np.percentile(diff_mag, 95))
    p99_val = float(np.percentile(diff_mag, 99))
    overall_var = float(np.var(diff_mag))

    # 8x8 regional grid variance stats
    h, w = diff_mag.shape
    tile_means: List[List[float]] = []
    tile_vars: List[List[float]] = []
    flat_means: List[float] = []
    for gy in range(_GRID_SIZE):
        y0 = (gy * h) // _GRID_SIZE
        y1 = max(y0 + 1, ((gy + 1) * h) // _GRID_SIZE)
        row_m: List[float] = []
        row_v: List[float] = []
        for gx in range(_GRID_SIZE):
            x0 = (gx * w) // _GRID_SIZE
            x1 = max(x0 + 1, ((gx + 1) * w) // _GRID_SIZE)
            tile = diff_mag[y0:y1, x0:x1]
            tm = float(np.mean(tile))
            tv = float(np.var(tile))
            row_m.append(round(tm, 4))
            row_v.append(round(tv, 4))
            flat_means.append(tm)
        tile_means.append(row_m)
        tile_vars.append(row_v)

    tile_means_arr = np.array(flat_means, dtype=np.float32)
    reg_mean = float(np.mean(tile_means_arr))
    reg_std = float(np.std(tile_means_arr))
    reg_var = float(np.var(tile_means_arr))
    reg_cv = reg_std / (reg_mean + 1e-6)

    anomalous_tiles: List[Dict[str, Any]] = []
    threshold = reg_mean + 2.0 * reg_std
    for gy in range(_GRID_SIZE):
        for gx in range(_GRID_SIZE):
            tm = tile_means[gy][gx]
            if reg_std > 0.25 and tm > threshold:
                z = (tm - reg_mean) / (reg_std + 1e-6)
                anomalous_tiles.append(
                    {
                        "grid_row": gy,
                        "grid_col": gx,
                        "mean_error": round(tm, 4),
                        "variance": tile_vars[gy][gx],
                        "z_score": round(z, 3),
                    }
                )

    gain = round(min(40.0, max(10.0, 220.0 / max(p99_val, 5.5))), 2)
    image_data_url: Optional[str] = None
    if include_images:
        amplified = np.clip(diff * gain, 0.0, 255.0).astype(np.uint8)
        image_data_url = _encode_png_data_url(amplified, max_side=_PREVIEW_MAX_SIDE)

    return {
        "quality": int(quality),
        "amplification_gain": gain,
        "mean_error": round(mean_val, 4),
        "std_error": round(std_val, 4),
        "median_error": round(median_val, 4),
        "max_error": round(max_val, 4),
        "p95_error": round(p95_val, 4),
        "p99_error": round(p99_val, 4),
        "overall_variance": round(overall_var, 4),
        "regional_variance": {
            "grid": f"{_GRID_SIZE}x{_GRID_SIZE}",
            "tile_mean_variance": round(reg_var, 4),
            "tile_mean_std": round(reg_std, 4),
            "tile_mean_cv": round(reg_cv, 4),
            "min_tile_mean": round(float(np.min(tile_means_arr)), 4),
            "max_tile_mean": round(float(np.max(tile_means_arr)), 4),
            "anomalous_tile_count": len(anomalous_tiles),
            "anomalous_tiles": anomalous_tiles,
            "tile_means_8x8": tile_means,
            "tile_variances_8x8": tile_vars,
        },
        "image_data_url": image_data_url,
    }


def _run_ela(rgb_img: Image.Image, include_images: bool) -> Dict[str, Any]:
    """Run Error Level Analysis at JPEG quality 90 and quality 95."""
    work = _downscale_copy(rgb_img, _MAX_ELA_SIDE)
    w, h = work.size
    q90 = _compute_ela_for_quality(work, quality=90, include_images=include_images)
    q95 = _compute_ela_for_quality(work, quality=95, include_images=include_images)
    return {
        "analysis_resolution": [int(w), int(h)],
        "quality_90": q90,
        "quality_95": q95,
        "inconsistency_flag": bool(
            q90["regional_variance"]["tile_mean_cv"] > 0.55
            or q95["regional_variance"]["tile_mean_cv"] > 0.55
            or q90["regional_variance"]["anomalous_tile_count"] >= 3
        ),
    }


# ---------------------------------------------------------------------------
# 3. Noise & Sensor Fingerprinting (PRNU Residual Approximation)
# ---------------------------------------------------------------------------


def _run_noise_prnu_analysis(rgb_img: Image.Image, include_images: bool) -> Dict[str, Any]:
    """Extract high-pass spatial noise residual and 8x8 tile variance anomaly map."""
    work = _downscale_copy(rgb_img, _MAX_NOISE_SIDE)
    gray_img = work.convert("L")
    blurred_img = gray_img.filter(ImageFilter.GaussianBlur(radius=1.5))

    gray_arr = np.asarray(gray_img, dtype=np.float32)
    blur_arr = np.asarray(blurred_img, dtype=np.float32)
    residual = gray_arr - blur_arr

    h, w = residual.shape
    global_var = float(np.var(residual))
    global_std = float(np.std(residual))
    global_mean = float(np.mean(residual))

    # Build 8x8 grid noise variance map
    tile_vars: List[List[float]] = []
    tile_stds: List[List[float]] = []
    flat_vars: List[float] = []
    for gy in range(_GRID_SIZE):
        y0 = (gy * h) // _GRID_SIZE
        y1 = max(y0 + 1, ((gy + 1) * h) // _GRID_SIZE)
        row_v: List[float] = []
        row_s: List[float] = []
        for gx in range(_GRID_SIZE):
            x0 = (gx * w) // _GRID_SIZE
            x1 = max(x0 + 1, ((gx + 1) * w) // _GRID_SIZE)
            tile = residual[y0:y1, x0:x1]
            tv = float(np.var(tile))
            ts = float(np.std(tile))
            row_v.append(round(tv, 4))
            row_s.append(round(ts, 4))
            flat_vars.append(tv)
        tile_vars.append(row_v)
        tile_stds.append(row_s)

    arr_vars = np.array(flat_vars, dtype=np.float32)
    mean_v = float(np.mean(arr_vars))
    std_v = float(np.std(arr_vars))
    median_v = float(np.median(arr_vars))
    mad_v = float(np.median(np.abs(arr_vars - median_v)))
    robust_sigma = max(1.4826 * mad_v, median_v * 0.25, 0.25)
    cv = std_v / (mean_v + 1e-6)

    low_noise_regions: List[Dict[str, Any]] = []
    high_noise_regions: List[Dict[str, Any]] = []
    for gy in range(_GRID_SIZE):
        for gx in range(_GRID_SIZE):
            tv = tile_vars[gy][gx]
            robust_z = (tv - median_v) / robust_sigma
            if tv < max(0.25 * median_v, 0.08) and robust_z < -1.8:
                low_noise_regions.append(
                    {
                        "grid_row": gy,
                        "grid_col": gx,
                        "variance": tv,
                        "robust_z_score": round(robust_z, 3),
                        "reason": "missing_or_suppressed_noise_possible_inpaint_or_smooth_patch",
                    }
                )
            elif tv > max(2.5 * median_v, median_v + 1.5) and robust_z > 2.2:
                high_noise_regions.append(
                    {
                        "grid_row": gy,
                        "grid_col": gx,
                        "variance": tv,
                        "robust_z_score": round(robust_z, 3),
                        "reason": "elevated_noise_possible_splice_or_edge_texture",
                    }
                )

    flagged_count = len(low_noise_regions) + len(high_noise_regions)
    # Normalized anomaly coefficient in [0.0, 1.0] combining CV and outlier tile fraction
    anomaly_coeff = float(min(1.0, 0.45 * min(cv / 1.5, 1.0) + 0.55 * min(flagged_count / 12.0, 1.0)))

    heatmap_url: Optional[str] = None
    if include_images:
        tile_vars_raw = arr_vars.reshape(_GRID_SIZE, _GRID_SIZE)
        v_min = float(arr_vars.min())
        v_span = max(float(arr_vars.max()) - v_min, 1e-6)
        norm = np.clip((tile_vars_raw - v_min) / v_span, 0.0, 1.0)
        # Institutional slate-navy -> teal -> amber ramp (readable, no neon)
        r = np.clip(0.12 + 0.85 * np.power(norm, 1.2), 0.0, 1.0)
        g = np.clip(0.22 + 0.58 * np.sin(norm * math.pi * 0.85), 0.0, 1.0)
        b = np.clip(0.42 + 0.30 * (1.0 - norm), 0.0, 1.0)
        small_rgb = (np.stack([r, g, b], axis=-1) * 255.0).astype(np.uint8)
        hm_img = Image.fromarray(small_rgb, mode="RGB").resize((256, 256), Image.Resampling.NEAREST)
        heatmap_url = _encode_png_data_url(np.asarray(hm_img, dtype=np.uint8), max_side=256)

    return {
        "analysis_resolution": [int(w), int(h)],
        "filter": "grayscale_minus_gaussian_blur_r1.5",
        "global_residual_mean": round(global_mean, 5),
        "global_residual_std": round(global_std, 4),
        "global_residual_variance": round(global_var, 4),
        "grid": f"{_GRID_SIZE}x{_GRID_SIZE}",
        "tile_variance_mean": round(mean_v, 4),
        "tile_variance_median": round(median_v, 4),
        "tile_variance_std": round(std_v, 4),
        "tile_variance_cv": round(cv, 4),
        "anomaly_coefficient": round(anomaly_coeff, 4),
        "inconsistent_noise_flag": bool(anomaly_coeff >= 0.45 or len(low_noise_regions) >= 2),
        "low_noise_regions": low_noise_regions,
        "high_noise_regions": high_noise_regions,
        "tile_variance_map_8x8": tile_vars,
        "tile_std_map_8x8": tile_stds,
        "heatmap_data_url": heatmap_url,
    }


# ---------------------------------------------------------------------------
# 4. Clone / Copy-Move Detection (Quantized 8x8 DCT Block Matching)
# ---------------------------------------------------------------------------


def _build_dct_matrix(n: int = 8) -> np.ndarray:
    """Construct orthonormal 1D DCT-II transform matrix of size n x n."""
    mat = np.zeros((n, n), dtype=np.float32)
    for k in range(n):
        alpha = math.sqrt(1.0 / n) if k == 0 else math.sqrt(2.0 / n)
        for i in range(n):
            mat[k, i] = alpha * math.cos(((2 * i + 1) * k * math.pi) / (2.0 * n))
    return mat


_DCT_8 = _build_dct_matrix(8)


def _run_clone_detection(
    rgb_img: Image.Image,
    orig_size: Tuple[int, int],
    block_size: int = 8,
    quant_step: float = 4.0,
    min_cluster_matches: int = 2,
    max_clusters: int = 15,
) -> Dict[str, Any]:
    """Detect candidate copy-move duplicated regions via quantized 8x8 DCT matching."""
    orig_w, orig_h = orig_size
    work = _downscale_copy(rgb_img, _MAX_CLONE_SIDE).convert("L")
    arr = np.asarray(work, dtype=np.float32)
    h, w = arr.shape
    scale_x = orig_w / max(w, 1)
    scale_y = orig_h / max(h, 1)

    if h < block_size * 3 or w < block_size * 3:
        return {
            "method": "quantized_8x8_dct_block_matching",
            "analysis_resolution": [int(w), int(h)],
            "blocks_inspected": 0,
            "blocks_skipped_uniform": 0,
            "candidate_pair_count": 0,
            "candidate_cluster_count": 0,
            "suspicious_copy_move": False,
            "clusters": [],
        }

    # Choose stride so total evaluated blocks remain bounded for fast latency
    stride = 4 if (h * w) <= (320 * 320) else 8
    min_disp = float(block_size * 2)

    # First 15 AC zigzag indices (skip index 0 DC for mild illumination invariance)
    ac_zigzag = _ZIGZAG_ORDER[1:16]
    buckets: Dict[Tuple[int, ...], List[Tuple[int, int]]] = defaultdict(list)
    inspected = 0
    skipped_uniform = 0

    dct_t = _DCT_8.T
    for y in range(0, h - block_size + 1, stride):
        for x in range(0, w - block_size + 1, stride):
            blk = arr[y : y + block_size, x : x + block_size]
            if float(np.std(blk)) < 4.5:
                skipped_uniform += 1
                continue
            inspected += 1
            coeff = (_DCT_8 @ blk @ dct_t).ravel()
            key = tuple(int(np.rint(coeff[idx] / quant_step)) for idx in ac_zigzag)
            buckets[key].append((x, y))

    # Gather non-overlapping displaced matches grouped by quantized shift vector
    shift_clusters: Dict[Tuple[int, int], List[Tuple[Tuple[int, int], Tuple[int, int]]]] = defaultdict(list)
    raw_pair_count = 0
    for coords in buckets.values():
        m = len(coords)
        if m < 2 or m > 18:  # skip huge repeating pattern buckets (grids/text borders)
            continue
        for i in range(m):
            x1, y1 = coords[i]
            for j in range(i + 1, m):
                x2, y2 = coords[j]
                dx = x2 - x1
                dy = y2 - y1
                if abs(dx) < block_size and abs(dy) < block_size:
                    continue  # overlapping region
                if math.hypot(dx, dy) < min_disp:
                    continue
                raw_pair_count += 1
                # Canonicalize shift direction so (dx, dy) and (-dx, -dy) agree
                if dx < 0 or (dx == 0 and dy < 0):
                    sx, sy = -dx, -dy
                    pair = ((x2, y2), (x1, y1))
                else:
                    sx, sy = dx, dy
                    pair = ((x1, y1), (x2, y2))
                skey = (int(round(sx / 4.0) * 4), int(round(sy / 4.0) * 4))
                shift_clusters[skey].append(pair)

    clusters_out: List[Dict[str, Any]] = []
    for (sx, sy), pairs in sorted(shift_clusters.items(), key=lambda item: len(item[1]), reverse=True):
        if len(pairs) < min_cluster_matches:
            continue
        src_xs = [p[0][0] for p in pairs]
        src_ys = [p[0][1] for p in pairs]
        dst_xs = [p[1][0] for p in pairs]
        dst_ys = [p[1][1] for p in pairs]
        clusters_out.append(
            {
                "match_count": len(pairs),
                "shift_vector_px": [int(round(sx * scale_x)), int(round(sy * scale_y))],
                "source_box": {
                    "x1": int(round(min(src_xs) * scale_x)),
                    "y1": int(round(min(src_ys) * scale_y)),
                    "x2": int(round((max(src_xs) + block_size) * scale_x)),
                    "y2": int(round((max(src_ys) + block_size) * scale_y)),
                },
                "target_box": {
                    "x1": int(round(min(dst_xs) * scale_x)),
                    "y1": int(round(min(dst_ys) * scale_y)),
                    "x2": int(round((max(dst_xs) + block_size) * scale_x)),
                    "y2": int(round((max(dst_ys) + block_size) * scale_y)),
                },
                "sample_pairs": [
                    {
                        "src": [int(round(a[0] * scale_x)), int(round(a[1] * scale_y))],
                        "dst": [int(round(b[0] * scale_x)), int(round(b[1] * scale_y))],
                    }
                    for a, b in pairs[:8]
                ],
            }
        )
        if len(clusters_out) >= max_clusters:
            break

    return {
        "method": "quantized_8x8_dct_block_matching",
        "analysis_resolution": [int(w), int(h)],
        "block_size": int(block_size),
        "stride": int(stride),
        "quant_step": float(quant_step),
        "min_displacement_px": int(round(min_disp * max(scale_x, scale_y))),
        "blocks_inspected": int(inspected),
        "blocks_skipped_uniform": int(skipped_uniform),
        "candidate_pair_count": int(raw_pair_count),
        "candidate_cluster_count": len(clusters_out),
        "suspicious_copy_move": len(clusters_out) > 0,
        "clusters": clusters_out,
    }


# ---------------------------------------------------------------------------
# 5. Luminance Gradient, RGB Histogram Sweep & Binary Signature Carving
# ---------------------------------------------------------------------------


def _channel_histogram_stats(channel: np.ndarray) -> Dict[str, Any]:
    """Compute summary stats, clipping %, entropy, and 32-bin histogram for a channel."""
    total = float(channel.size) or 1.0
    hist_256, _ = np.histogram(channel, bins=256, range=(0, 256))
    probs = hist_256[hist_256 > 0] / total
    entropy = float(-np.sum(probs * np.log2(probs))) if probs.size else 0.0
    bins_32 = hist_256.reshape(32, 8).sum(axis=1)
    shadow_clip = float(hist_256[:3].sum() / total * 100.0)
    highlight_clip = float(hist_256[253:].sum() / total * 100.0)
    return {
        "mean": round(float(np.mean(channel)), 3),
        "std": round(float(np.std(channel)), 3),
        "min": int(np.min(channel)),
        "max": int(np.max(channel)),
        "shadow_clipping_pct": round(shadow_clip, 4),
        "highlight_clipping_pct": round(highlight_clip, 4),
        "total_clipping_pct": round(shadow_clip + highlight_clip, 4),
        "entropy_bits": round(entropy, 4),
        "histogram_32_pct": [round(float(c / total * 100.0), 3) for c in bins_32.tolist()],
    }


def _run_luminance_and_histogram_sweep(rgb_img: Image.Image) -> Dict[str, Any]:
    """Compute Sobel luminance gradient metrics and RGB/luminance histogram sweep."""
    work = _downscale_copy(rgb_img, _MAX_NOISE_SIDE)
    arr = np.asarray(work, dtype=np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    # Sobel edge magnitude (pure numpy)
    padded = np.pad(luma, 1, mode="edge")
    gx = (
        -padded[:-2, :-2] + padded[:-2, 2:]
        - 2.0 * padded[1:-1, :-2] + 2.0 * padded[1:-1, 2:]
        - padded[2:, :-2] + padded[2:, 2:]
    )
    gy = (
        -padded[:-2, :-2] - 2.0 * padded[:-2, 1:-1] - padded[:-2, 2:]
        + padded[2:, :-2] + 2.0 * padded[2:, 1:-1] + padded[2:, 2:]
    )
    grad_mag = np.sqrt(gx * gx + gy * gy)

    # Discrete Laplacian sharpness variance
    lap = (
        padded[:-2, 1:-1] + padded[2:, 1:-1]
        + padded[1:-1, :-2] + padded[1:-1, 2:]
        - 4.0 * luma
    )

    abrupt_ratio = float(np.mean(grad_mag > 60.0))
    strong_ratio = float(np.mean(grad_mag > 120.0))

    return {
        "analysis_resolution": [int(work.size[0]), int(work.size[1])],
        "luminance_gradient": {
            "mean_magnitude": round(float(np.mean(grad_mag)), 4),
            "std_magnitude": round(float(np.std(grad_mag)), 4),
            "max_magnitude": round(float(np.max(grad_mag)), 4),
            "p95_magnitude": round(float(np.percentile(grad_mag, 95)), 4),
            "p99_magnitude": round(float(np.percentile(grad_mag, 99)), 4),
            "abrupt_edge_ratio": round(abrupt_ratio, 6),
            "strong_edge_ratio": round(strong_ratio, 6),
            "laplacian_sharpness_variance": round(float(np.var(lap)), 4),
        },
        "rgb_histogram": {
            "red": _channel_histogram_stats(r),
            "green": _channel_histogram_stats(g),
            "blue": _channel_histogram_stats(b),
            "luminance": _channel_histogram_stats(luma),
        },
    }


def _carve_binary_signatures(raw: bytes, forbidden_roots: Sequence[str]) -> Dict[str, Any]:
    """GNU-strings-style ASCII signature carving for C2PA, AI, and editing markers."""
    size = len(raw)
    if size <= _MAX_CARVE_BYTES:
        scan_buf = raw
        scanned_mode = "full_file"
    else:
        scan_buf = raw[:_CARVE_HEAD_BYTES] + b"\n" + raw[-_CARVE_TAIL_BYTES:]
        scanned_mode = "head_2mb_plus_tail_512kb"

    # Extract printable ASCII strings (length >= 4)
    runs = [m.group(0).decode("ascii", errors="ignore") for m in _ASCII_RUN_RE.finditer(scan_buf)]
    blob_lower = "\n".join(runs).lower()

    matches: List[Dict[str, str]] = []
    seen_labels = set()
    for needle, label, category in _BINARY_SIGNATURES:
        if needle in blob_lower and label not in seen_labels:
            seen_labels.add(label)
            matches.append({"signature": needle, "label": label, "category": category})

    # Detect raw C2PA / JUMBF box indicators
    c2pa_box_markers: List[str] = []
    for box_bytes, box_label in (
        (b"c2pa", "c2pa"),
        (b"jumb", "jumb"),
        (b"caBX", "caBX"),
        (b"c2ma", "c2ma"),
    ):
        if box_bytes in scan_buf:
            c2pa_box_markers.append(box_label)

    # Collect short sanitized sample snippets around matches (avoid dumping huge blobs)
    sample_strings: List[str] = []
    match_needles = [m["signature"] for m in matches]
    for run in runs:
        if len(sample_strings) >= 20:
            break
        rl = run.lower()
        if any(nd in rl for nd in match_needles):
            cleaned = _sanitize_string(run.strip(), forbidden_roots)
            if len(cleaned) > 140:
                cleaned = cleaned[:140] + "..."
            if cleaned and cleaned not in sample_strings:
                sample_strings.append(cleaned)

    ai_hits = [m["label"] for m in matches if m["category"] in ("ai_generator", "ai_provenance")]
    editing_hits = [m["label"] for m in matches if m["category"] in ("editing_software", "encoding_library")]
    c2pa_detected = bool(c2pa_box_markers) or any(
        m["signature"] in ("c2pa", "jumbf", "c2pa.actions") for m in matches
    )

    return {
        "scan_mode": scanned_mode,
        "bytes_scanned": int(len(scan_buf)),
        "extracted_ascii_string_count": len(runs),
        "c2pa_detected": c2pa_detected,
        "c2pa_box_markers": c2pa_box_markers,
        "ai_marker_count": len(ai_hits),
        "ai_markers": ai_hits,
        "editing_software_markers": editing_hits,
        "matches": matches,
        "sample_matched_strings": sample_strings,
    }


# ---------------------------------------------------------------------------
# Public Entry Point
# ---------------------------------------------------------------------------


def analyze_image_forensics(
    image_path: str | Path,
    include_images: bool = True,
) -> Dict[str, Any]:
    """Run deep Layer-1 Image Forensics Extraction on an image file (read-only).

    Parameters
    ----------
    image_path:
        Path to the source image file. Raw bytes are hashed with SHA-256 *first*
        before decoding or parsing. No absolute local personal paths are leaked
        in the returned dictionary.
    include_images:
        When ``True``, embeds base64 PNG data URLs for ELA (q90, q95) and the
        8x8 noise variance heatmap. Set ``False`` for lightweight JSON telemetry.

    Returns
    -------
    dict
        JSON-serializable forensic extraction report covering metadata & DQT
        structure, ELA, PRNU noise residual, clone/copy-move detection,
        luminance gradient & RGB histogram sweep, and binary signature carving.
    """
    target = Path(image_path).expanduser().resolve()
    forbidden_roots = [
        str(Path.home()),
        str(target.parent),
    ]
    base_name = _sanitize_string(target.name, forbidden_roots)
    timestamp_utc = datetime.now(timezone.utc).isoformat()

    if not target.is_file():
        return {
            "schema_version": "veritrace_df.image_deep.v1",
            "analyzed_at_utc": timestamp_utc,
            "file": {
                "file_name": base_name,
                "file_extension": target.suffix.lower(),
                "file_size_bytes": 0,
                "sha256": None,
                "hash_computed_before_decode": False,
                "read_only_mode": True,
            },
            "error": f"File not found: {base_name}",
        }

    # FIRST RULE (Read-only chain-of-custody): read raw bytes & compute SHA-256 BEFORE decoding.
    try:
        raw_bytes = target.read_bytes()
    except OSError as exc:
        return {
            "schema_version": "veritrace_df.image_deep.v1",
            "analyzed_at_utc": timestamp_utc,
            "file": {
                "file_name": base_name,
                "file_extension": target.suffix.lower(),
                "file_size_bytes": 0,
                "sha256": None,
                "hash_computed_before_decode": False,
                "read_only_mode": True,
            },
            "error": _sanitize_string(f"Failed to read file bytes: {exc}", forbidden_roots),
        }

    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
    file_size = len(raw_bytes)

    # Layer 1A: Pure-bytes container/structure parsing (before PIL decode)
    jpeg_structure = _parse_jpeg_structure(raw_bytes)
    png_structure = _parse_png_chunks(raw_bytes)
    signature_carving = _carve_binary_signatures(raw_bytes, forbidden_roots)

    # Decode image strictly from in-memory bytes copy
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img_format = img.format
            img_mode = img.mode
            orig_w, orig_h = img.size
            metadata = _extract_exif_metadata(img, raw_bytes, target, forbidden_roots)
            pillow_quant_present = bool(getattr(img, "quantization", None))
            rgb_img = _to_rgb_image(img)
    except Exception as exc:
        return _to_json_safe(
            {
                "schema_version": "veritrace_df.image_deep.v1",
                "analyzed_at_utc": timestamp_utc,
                "file": {
                    "file_name": base_name,
                    "file_extension": target.suffix.lower(),
                    "file_size_bytes": file_size,
                    "sha256": sha256_hex,
                    "hash_computed_before_decode": True,
                    "hash_order": "raw_bytes_pre_decode",
                    "read_only_mode": True,
                    "decode_source": "in_memory_bytes",
                },
                "structure": jpeg_structure if jpeg_structure["is_jpeg"] else png_structure,
                "signature_carving": signature_carving,
                "error": f"Image decode failed: {exc}",
            },
            forbidden_roots,
        )

    # Layer 1B: Pixel-domain forensic extractions
    ela = _run_ela(rgb_img, include_images=include_images)
    noise_prnu = _run_noise_prnu_analysis(rgb_img, include_images=include_images)
    clone_detection = _run_clone_detection(rgb_img, orig_size=(orig_w, orig_h))
    luminance_histogram = _run_luminance_and_histogram_sweep(rgb_img)

    # Consolidate factual forensic flags
    flags: List[str] = []
    if not metadata["has_camera_exif"]:
        flags.append("missing_camera_hardware_exif")
    if jpeg_structure["is_jpeg"] and jpeg_structure["trailing_bytes_after_eoi"] > 0:
        flags.append(f"trailing_bytes_after_jpeg_eoi:{jpeg_structure['trailing_bytes_after_eoi']}")
    if jpeg_structure["is_jpeg"] and jpeg_structure["dqt_anomalies"]:
        flags.extend(jpeg_structure["dqt_anomalies"])
    if ela["inconsistency_flag"]:
        flags.append("ela_regional_variance_inconsistency")
    if noise_prnu["inconsistent_noise_flag"]:
        flags.append("noise_prnu_inconsistency_or_missing_noise_region")
    if clone_detection["suspicious_copy_move"]:
        flags.append(f"copy_move_candidate_clusters:{clone_detection['candidate_cluster_count']}")
    if signature_carving["c2pa_detected"]:
        flags.append("c2pa_provenance_marker_present")
    if signature_carving["ai_marker_count"] > 0:
        flags.append(f"ai_signature_markers:{signature_carving['ai_marker_count']}")

    report = {
        "schema_version": "veritrace_df.image_deep.v1",
        "analyzed_at_utc": timestamp_utc,
        "file": {
            "file_name": base_name,
            "file_extension": target.suffix.lower(),
            "file_size_bytes": int(file_size),
            "format": img_format,
            "mode": img_mode,
            "width": int(orig_w),
            "height": int(orig_h),
            "sha256": sha256_hex,
            "hash_computed_before_decode": True,
            "hash_order": "raw_bytes_pre_decode",
            "read_only_mode": True,
            "decode_source": "in_memory_bytes",
            "include_images": bool(include_images),
        },
        "metadata_and_structure": {
            **metadata,
            "pillow_quantization_present": pillow_quant_present,
            "embedded_thumbnail": jpeg_structure["embedded_thumbnail"],
            "jpeg_structure": jpeg_structure if jpeg_structure["is_jpeg"] else None,
            "png_structure": png_structure if png_structure["is_png"] else None,
            "xmp_fields": {
                **jpeg_structure.get("xmp_fields", {}),
                **metadata.get("xmp_from_info", {}),
            },
            "iptc_present": jpeg_structure["iptc_present"],
            "iptc_tags": jpeg_structure["iptc_tags"],
            "dqt_summary": {
                "table_count": jpeg_structure["dqt_table_count"],
                "estimated_jpeg_quality": jpeg_structure["estimated_jpeg_quality"],
                "anomalies": jpeg_structure["dqt_anomalies"],
                "tables": jpeg_structure["dqt_tables"],
            },
        },
        "error_level_analysis": ela,
        "noise_prnu_residual": noise_prnu,
        "clone_copy_move": clone_detection,
        "luminance_and_histogram": luminance_histogram,
        "signature_carving": signature_carving,
        "summary": {
            "flag_count": len(flags),
            "flags": flags,
            "layer": "layer_1_image_forensics",
            "note": (
                "Indicators represent mathematical and structural forensic features "
                "for examiner review; they do not establish provenance alone."
            ),
        },
    }
    return _to_json_safe(report, forbidden_roots, max_str_len=400000)


# ---------------------------------------------------------------------------
# Self-Test (__main__)
# ---------------------------------------------------------------------------


def _run_self_test() -> None:
    """Create a synthetic forensic test JPEG in a tempdir, analyze, assert, and clean up."""
    import tempfile

    rng = np.random.default_rng(42)
    h, w = 256, 256
    # Base textured natural-like gradient + sensor noise
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    base = np.stack(
        [
            80.0 + 0.45 * xx + rng.normal(0.0, 4.5, (h, w)),
            95.0 + 0.35 * yy + rng.normal(0.0, 4.5, (h, w)),
            120.0 + 0.25 * (xx + yy) * 0.5 + rng.normal(0.0, 4.5, (h, w)),
        ],
        axis=-1,
    )
    # Inject a copy-moved textured patch (40x40) from (24, 24) to (160, 144)
    patch = base[24:64, 24:64].copy()
    patch += rng.normal(0.0, 18.0, patch.shape)
    base[24:64, 24:64] = patch
    base[144:184, 160:200] = patch

    # Inject a completely smooth zero-noise patch (AI-inpaint simulation)
    base[192:256, 0:64] = np.array([140.0, 140.0, 145.0], dtype=np.float32)

    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="RGB")

    # Build minimal EXIF with Software, Make, Model
    exif = Image.Exif()
    exif[271] = "TestCamCorp"
    exif[272] = "UnitModel-X1"
    exif[305] = "Adobe Photoshop 2026"

    with tempfile.TemporaryDirectory(prefix="veritrace_img_selftest_") as tmpdir:
        tmp_path = Path(tmpdir) / "synthetic_forensic_test.jpg"
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=88, exif=exif.tobytes())
        # Append synthetic C2PA / IPTC signature marker bytes after EOI to test carving + tail detection
        payload = buf.getvalue() + b"C2PA trainedAlgorithmicMedia Adobe Photoshop synthetic_selftest_tail"
        tmp_path.write_bytes(payload)

        expected_sha = hashlib.sha256(payload).hexdigest()
        report_full = analyze_image_forensics(tmp_path, include_images=True)
        report_lite = analyze_image_forensics(tmp_path, include_images=False)

    # Assertions
    serialized = json.dumps(report_full)
    assert serialized, "JSON serialization failed"
    assert report_full["file"]["sha256"] == expected_sha, "SHA-256 mismatch"
    assert report_full["file"]["hash_computed_before_decode"] is True
    assert report_full["metadata_and_structure"]["dqt_summary"]["table_count"] >= 1
    assert report_full["metadata_and_structure"]["jpeg_structure"]["trailing_bytes_after_eoi"] > 0
    assert report_full["metadata_and_structure"]["software"] == "Adobe Photoshop 2026"

    # Base64 PNG data URLs present and valid when include_images=True
    for key in ("quality_90", "quality_95"):
        data_url = report_full["error_level_analysis"][key]["image_data_url"]
        assert isinstance(data_url, str) and data_url.startswith("data:image/png;base64,"), f"Invalid ELA {key} URL"
        png_bytes = base64.b64decode(data_url.split(",", 1)[1])
        assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n", f"ELA {key} is not valid PNG"
        assert report_lite["error_level_analysis"][key]["image_data_url"] is None

    hm_url = report_full["noise_prnu_residual"]["heatmap_data_url"]
    assert isinstance(hm_url, str) and hm_url.startswith("data:image/png;base64,")
    assert base64.b64decode(hm_url.split(",", 1)[1])[:8] == b"\x89PNG\r\n\x1a\n"
    assert report_lite["noise_prnu_residual"]["heatmap_data_url"] is None

    # No absolute personal paths leaked
    lower_json = serialized.lower()
    assert "c:\\users\\" not in lower_json, "Windows personal path leaked!"
    assert "c:/users/" not in lower_json, "Windows forward-slash path leaked!"
    assert "jaydip" not in lower_json, "Personal username leaked!"
    assert "veritrace_img_selftest_" not in lower_json, "Temp dir name leaked!"

    # Signatures & clone detection checks
    assert report_full["signature_carving"]["c2pa_detected"] is True
    assert report_full["signature_carving"]["ai_marker_count"] >= 1
    assert report_full["noise_prnu_residual"]["inconsistent_noise_flag"] is True
    assert report_full["clone_copy_move"]["candidate_cluster_count"] >= 1

    print(
        json.dumps(
            {
                "status": "SELFTEST_PASSED",
                "sha256": report_full["file"]["sha256"],
                "dqt_tables": report_full["metadata_and_structure"]["dqt_summary"]["table_count"],
                "estimated_jpeg_quality": report_full["metadata_and_structure"]["dqt_summary"]["estimated_jpeg_quality"],
                "trailing_bytes_after_eoi": report_full["metadata_and_structure"]["jpeg_structure"]["trailing_bytes_after_eoi"],
                "ela_q90_mean": report_full["error_level_analysis"]["quality_90"]["mean_error"],
                "ela_q95_mean": report_full["error_level_analysis"]["quality_95"]["mean_error"],
                "noise_anomaly_coeff": report_full["noise_prnu_residual"]["anomaly_coefficient"],
                "low_noise_regions": len(report_full["noise_prnu_residual"]["low_noise_regions"]),
                "clone_clusters": report_full["clone_copy_move"]["candidate_cluster_count"],
                "abrupt_edge_ratio": report_full["luminance_and_histogram"]["luminance_gradient"]["abrupt_edge_ratio"],
                "c2pa_detected": report_full["signature_carving"]["c2pa_detected"],
                "ai_markers": report_full["signature_carving"]["ai_markers"],
                "flags": report_full["summary"]["flags"],
                "json_size_with_images_bytes": len(serialized),
                "json_size_lite_bytes": len(json.dumps(report_lite)),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    _run_self_test()

"""Container and metadata inspection wrappers for FFprobe and ExifTool."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


_REENCODE_MARKERS = ("lavf", "handbrake", "ffmpeg", "x264", "x265", "libx264")


@dataclass
class MetadataReport:
    """Structured metadata inspection result with anomaly flags."""

    file_path: str
    ffprobe_available: bool
    exiftool_available: bool
    ffprobe: Optional[Dict[str, Any]] = None
    exiftool: Optional[Dict[str, Any]] = None
    anomalies: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)


def _run_json_command(cmd: List[str], timeout: int = 30) -> tuple[Optional[Any], Optional[str]]:
    """Run an external CLI command and parse JSON stdout safely."""
    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)

    if completed.returncode != 0:
        err = completed.stderr.strip() or f"exit code {completed.returncode}"
        return None, err

    try:
        return json.loads(completed.stdout), None
    except json.JSONDecodeError as exc:
        return None, f"Invalid JSON output: {exc}"


def _detect_anomalies(
    ffprobe_data: Optional[Dict[str, Any]],
    exiftool_data: Optional[Dict[str, Any]],
) -> List[str]:
    """Flag basic re-encoding or container metadata anomalies."""
    anomalies: List[str] = []

    if ffprobe_data:
        fmt = ffprobe_data.get("format", {})
        tags = fmt.get("tags", {}) if isinstance(fmt, dict) else {}
        encoder = str(tags.get("encoder", "")).lower()
        if any(marker in encoder for marker in _REENCODE_MARKERS):
            anomalies.append(f"reencode_signature_in_encoder:{encoder}")

        streams = ffprobe_data.get("streams", [])
        if isinstance(streams, list):
            has_video = any(s.get("codec_type") == "video" for s in streams)
            has_audio = any(s.get("codec_type") == "audio" for s in streams)
            if has_video and not has_audio:
                anomalies.append("video_without_audio_stream")

    if exiftool_data:
        software = str(exiftool_data.get("Software", "")).lower()
        if any(marker in software for marker in _REENCODE_MARKERS):
            anomalies.append(f"reencode_signature_in_software:{software}")

        create_date = exiftool_data.get("CreateDate")
        modify_date = exiftool_data.get("ModifyDate")
        if create_date and modify_date and str(create_date) != str(modify_date):
            anomalies.append("create_modify_timestamp_mismatch")

    return anomalies


def inspect_metadata(path: str | Path, timeout: int = 30) -> MetadataReport:
    """Inspect a media file using FFprobe and ExifTool if available."""
    target = Path(path).expanduser().resolve()
    ffprobe_bin = shutil.which("ffprobe")
    exiftool_bin = shutil.which("exiftool")

    report = MetadataReport(
        file_path=str(target),
        ffprobe_available=ffprobe_bin is not None,
        exiftool_available=exiftool_bin is not None,
    )

    if not target.is_file():
        report.errors.append(f"File not found: {target}")
        return report

    if ffprobe_bin:
        data, err = _run_json_command(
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
            timeout=timeout,
        )
        if isinstance(data, dict):
            report.ffprobe = data
        elif err:
            report.errors.append(f"ffprobe: {err}")
    else:
        report.errors.append("ffprobe not installed; skipping container inspection")

    if exiftool_bin:
        data, err = _run_json_command(
            [exiftool_bin, "-j", str(target)],
            timeout=timeout,
        )
        if isinstance(data, list) and data and isinstance(data[0], dict):
            report.exiftool = data[0]
        elif err:
            report.errors.append(f"exiftool: {err}")
    else:
        report.errors.append("exiftool not installed; skipping EXIF inspection")

    report.anomalies = _detect_anomalies(report.ffprobe, report.exiftool)
    return report

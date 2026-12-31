"""Flask REST API, Web Dashboard & Embeddable Widget for VeriTrace DF."""

from __future__ import annotations

import hashlib
import importlib.util
import ipaddress
import mimetypes
import os
import re
import shutil
import socket
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Optional
import uuid

from flask import Flask, Response, jsonify, render_template, request, send_file, send_from_directory
from werkzeug.utils import secure_filename

from ..engines.audio_aasist import analyze_audio
from ..engines.blueprint_models import get_blueprint_status
from ..engines.registry import build_combined_pipeline, list_upstream_repos
from ..engines.visual_detector import prewarm_models, score_pil_image
from ..forensics.cleanup import purge_ephemeral_storage
from ..forensics.pipeline import VeriTracePipeline
from ..forensics.temp_store import temp_store
from ..forensics.video_demux import run_demux_batch_pipeline
from ..reports.triage_report import render_html_report, render_json_report, save_pdf_report

_MAX_URL_BYTES = 50 * 1024 * 1024  # 50 MB download cap
_MAX_PROXY_BYTES = 15 * 1024 * 1024  # 15 MB media proxy cap
_BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)
_YOUTUBE_HOSTS = {"youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com"}
_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")
_YOUTUBE_MEDIA_NOTE = (
    "YouTube link detected — scanning official public thumbnail (hqdefault.jpg). "
    "For full frame-by-frame video scanning, upload the downloaded video file."
)


def extract_youtube_id(url: str) -> Optional[str]:
    """Extract a YouTube video ID from watch, youtu.be, shorts, embed, or m.youtube URLs."""
    if not url:
        return None
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        return None

    host = parsed.hostname.lower()
    if host.startswith("www."):
        host = host[4:]

    path_parts = [p for p in parsed.path.split("/") if p]
    candidate: Optional[str] = None

    if host == "youtu.be":
        if path_parts:
            candidate = path_parts[0]
    elif host in _YOUTUBE_HOSTS:
        if path_parts and path_parts[0] == "watch":
            qs = urllib.parse.parse_qs(parsed.query)
            vals = qs.get("v")
            if vals:
                candidate = vals[0]
        elif len(path_parts) >= 2 and path_parts[0] in {"shorts", "embed", "live", "v"}:
            candidate = path_parts[1]
        else:
            qs = urllib.parse.parse_qs(parsed.query)
            vals = qs.get("v")
            if vals:
                candidate = vals[0]

    if candidate and _YOUTUBE_ID_RE.match(candidate):
        return candidate
    return None


def resolve_media_url(url: str) -> tuple[str, Optional[str]]:
    """Resolve supported social page URLs (YouTube) to a direct fetchable media URL."""
    video_id = extract_youtube_id(url)
    if video_id:
        return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg", _YOUTUBE_MEDIA_NOTE
    return url, None


def _download_youtube_video(url: str, dest_dir: Path, max_seconds: int = 60) -> Optional[Path]:
    """Download a temporary <=480p clip (<=50 MB, <=60s) via yt-dlp for full video+audio analysis."""
    try:
        import yt_dlp
        from yt_dlp.utils import download_range_func
    except ImportError:
        return None

    out_tmpl = str(dest_dir / "yt_clip.%(ext)s")
    ydl_opts = {
        "outtmpl": out_tmpl,
        "format": "best[height<=480][ext=mp4]/bestvideo[height<=480]+bestaudio/best[height<=480]/worst",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "max_filesize": _MAX_URL_BYTES,
        "download_ranges": download_range_func(None, [(0, max_seconds)]),
        "force_keyframes_at_cuts": False,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 20,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except Exception:
        return None

    for candidate in sorted(dest_dir.glob("yt_clip.*")):
        if candidate.is_file() and candidate.stat().st_size > 1000 and candidate.suffix.lower() in {".mp4", ".webm", ".mkv", ".mov", ".m4a"}:
            return candidate
    return None


def _build_media_headers(url: str, accept: str = "image/*,video/*,audio/*,*/*;q=0.8") -> dict[str, str]:
    """Build browser-compatible request headers so social CDNs allow public media fetches."""
    parsed = urllib.parse.urlparse(url)
    headers = {
        "User-Agent": _BROWSER_USER_AGENT,
        "Accept": accept,
        "Accept-Language": "en-US,en;q=0.9",
    }
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        headers["Referer"] = f"{parsed.scheme}://{parsed.netloc}/"
    return headers


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Re-validate redirect targets so public URLs cannot redirect to internal IPs."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        safe_target = _validate_public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, safe_target)


def _open_public_url(req: urllib.request.Request, timeout: int):
    """Open a validated public HTTP/HTTPS request with certifi SSL and SSRF-safe redirects."""
    ctx = _build_ssl_context()
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=ctx),
        _SafeRedirectHandler(),
    )
    return opener.open(req, timeout=timeout)


def _validate_public_url(raw_url: str) -> str:
    """Allow only http/https URLs that do not resolve to loopback/private/link-local IPs."""
    parsed = urllib.parse.urlparse(raw_url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only valid http:// or https:// URLs are allowed.")
    try:
        infos = socket.getaddrinfo(parsed.hostname, None)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve hostname: {exc}") from exc
    for info in infos:
        ip_str = info[4][0]
        ip_obj = ipaddress.ip_address(ip_str)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            raise ValueError("Access to private, loopback, or reserved network addresses is blocked.")
    return parsed.geturl()


def _build_ssl_context():
    """Use certifi CA bundle if available so Windows Python verifies HTTPS cleanly."""
    import ssl

    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _download_url_to_file(url: str, dest_dir: Path) -> Path:
    """Safely fetch a direct media URL to a temporary file with size & timeout caps."""
    req = urllib.request.Request(url, headers=_build_media_headers(url))
    with _open_public_url(req, timeout=20) as resp:
        ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype in {"text/html", "application/xhtml+xml"}:
            raise ValueError(
                "That link is an HTML webpage, not a direct image/video/audio file. "
                "Right-click the image -> 'Copy image address', or download it and use Upload File."
            )
        parsed_name = Path(urllib.parse.urlparse(resp.geturl()).path).name
        ext = Path(parsed_name).suffix.lower()
        if not ext and ctype:
            guessed = mimetypes.guess_extension(ctype) or ""
            ext = ".jpg" if guessed == ".jpe" else guessed
        safe_name = secure_filename(parsed_name) or f"url_media{ext or '.bin'}"
        if not Path(safe_name).suffix and ext:
            safe_name = f"{safe_name}{ext}"
        dest = dest_dir / safe_name
        total = 0
        with dest.open("wb") as fh:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > _MAX_URL_BYTES:
                    raise ValueError("Remote media exceeds 50 MB limit.")
                fh.write(chunk)
    if total == 0:
        raise ValueError("Remote URL returned an empty response.")
    return dest


def create_app(pipeline: VeriTracePipeline | None = None) -> Flask:
    """Create and configure the Flask application with CORS and embeddable widget."""
    api_dir = Path(__file__).parent
    template_dir = api_dir / "templates"
    static_dir = api_dir / "static"
    app = Flask(__name__, template_folder=str(template_dir), static_folder=str(static_dir))
    app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024  # 100 MB upload limit

    # Enable CORS so any external website can embed VeriTrace DF via /embed.js or /analyze
    try:
        from flask_cors import CORS

        CORS(app)
    except ImportError:
        @app.after_request
        def _add_cors_headers(resp: Response) -> Response:
            resp.headers["Access-Control-Allow-Origin"] = "*"
            resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            return resp

    active_pipeline = pipeline or build_combined_pipeline()

    # Pre-warm local AI models in a background thread so the first scan is fast
    if pipeline is None:
        threading.Thread(target=prewarm_models, name="vt-prewarm", daemon=True).start()

    @app.get("/")
    def index():
        origin = request.host_url.rstrip("/")
        return render_template("index.html", origin=origin)

    @app.get("/monitor")
    def monitor():
        origin = request.host_url.rstrip("/")
        return render_template("monitor.html", origin=origin)

    @app.get("/embed")
    def embed_demo():
        origin = request.host_url.rstrip("/")
        return render_template("embed_demo.html", origin=origin)

    @app.get("/embed.js")
    def embed_script():
        return send_from_directory(str(static_dir), "embed.js", mimetype="application/javascript")

    @app.get("/proxy/media")
    def proxy_media():
        raw_url = (request.args.get("url") or "").strip()
        if not raw_url:
            return jsonify({"error": "Missing 'url' query parameter."}), 400
        try:
            safe_url = _validate_public_url(raw_url)
            fetch_url, _ = resolve_media_url(safe_url)
            if fetch_url != safe_url:
                fetch_url = _validate_public_url(fetch_url)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        req = urllib.request.Request(
            fetch_url,
            headers=_build_media_headers(
                fetch_url,
                accept="image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
            ),
        )
        try:
            with _open_public_url(req, timeout=15) as resp:
                ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                if not ctype.startswith("image/") or ctype == "image/svg+xml":
                    return (
                        jsonify(
                            {
                                "error": (
                                    f"Blocked non-raster content type '{ctype or 'unknown'}'. "
                                    "Only safe image/* responses may be proxied."
                                )
                            }
                        ),
                        415,
                    )
                chunks: list[bytes] = []
                total = 0
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > _MAX_PROXY_BYTES:
                        return jsonify({"error": "Remote image exceeds 15 MB proxy limit."}), 413
                    chunks.append(chunk)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except urllib.error.HTTPError as exc:
            return jsonify({"error": f"Upstream host returned HTTP {exc.code}."}), 502
        except Exception as exc:
            return jsonify({"error": f"Failed to proxy media: {exc}"}), 502

        if total == 0:
            return jsonify({"error": "Remote URL returned an empty image."}), 502

        return Response(
            b"".join(chunks),
            status=200,
            mimetype=ctype,
            headers={
                "Cache-Control": "public, max-age=300",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'",
            },
        )

    @app.get("/api/firebase-config")
    def firebase_config():
        config = {
            "apiKey": os.environ.get("FIREBASE_API_KEY", "").strip(),
            "authDomain": os.environ.get("FIREBASE_AUTH_DOMAIN", "").strip(),
            "projectId": os.environ.get("FIREBASE_PROJECT_ID", "").strip(),
            "storageBucket": os.environ.get("FIREBASE_STORAGE_BUCKET", "").strip(),
            "messagingSenderId": os.environ.get("FIREBASE_MESSAGING_SENDER_ID", "").strip(),
            "appId": os.environ.get("FIREBASE_APP_ID", "").strip(),
        }
        measurement_id = os.environ.get("FIREBASE_MEASUREMENT_ID", "").strip()
        if measurement_id:
            config["measurementId"] = measurement_id
        configured = bool(
            config["apiKey"]
            and config["authDomain"]
            and config["projectId"]
            and config["appId"]
        )
        return jsonify({"configured": configured, "config": config})

    @app.get("/api/temp-scans")
    def list_temp_scans():
        scans = temp_store.list_active(limit=50)
        return jsonify(
            {
                "storage": "sqlite_ephemeral",
                "ttl_seconds": temp_store.ttl_seconds,
                "media_retained": False,
                "count": len(scans),
                "scans": scans,
            }
        )

    @app.delete("/api/temp-scans")
    def delete_temp_scans():
        deleted = temp_store.clear_all()
        return jsonify(
            {
                "deleted": deleted,
                "storage": "sqlite_ephemeral",
                "media_retained": False,
            }
        )

    @app.get("/api/blueprint/status")
    def blueprint_status():
        status = get_blueprint_status()
        yt_dlp_bin = shutil.which("yt-dlp") is not None
        yt_dlp_mod = importlib.util.find_spec("yt_dlp") is not None
        active_scans = temp_store.list_active(limit=200)
        return jsonify(
            {
                **status,
                "tools": {
                    "ffmpeg": shutil.which("ffmpeg") is not None,
                    "ffprobe": shutil.which("ffprobe") is not None,
                    "yt_dlp": yt_dlp_bin or yt_dlp_mod,
                    "yt_dlp_cli": yt_dlp_bin,
                    "yt_dlp_module": yt_dlp_mod,
                },
                "temp_store": {
                    "storage": "sqlite_ephemeral",
                    "active_rows": len(active_scans),
                    "ttl_seconds": temp_store.ttl_seconds,
                    "media_retained": False,
                },
            }
        )

    @app.post("/api/demux-batch")
    def demux_batch():
        if "file" not in request.files:
            return jsonify({"error": "Missing multipart form field 'file'."}), 400

        upload = request.files["file"]
        if not upload.filename:
            return jsonify({"error": "Empty filename provided."}), 400

        safe_name = secure_filename(upload.filename) or "upload.mp4"
        try:
            fps = float(request.form.get("fps", "1.0"))
            max_frames = int(request.form.get("max_frames", "16"))
            chunk_seconds = float(request.form.get("chunk_seconds", "2.0"))
        except ValueError:
            return jsonify({"error": "Invalid numeric parameter (fps, max_frames, chunk_seconds)."}), 400

        fps = max(0.1, min(10.0, fps))
        max_frames = max(1, min(64, max_frames))
        chunk_seconds = max(0.5, min(10.0, chunk_seconds))

        def _frame_scorer(frame_paths: list[Path]) -> dict[str, Any]:
            from PIL import Image

            results: list[dict[str, Any]] = []
            for idx, fpath in enumerate(frame_paths):
                try:
                    with Image.open(fpath) as img:
                        res = score_pil_image(img.convert("RGB"))
                    score = res.get("risk_score")
                    results.append(
                        {
                            "index": idx,
                            "risk_score": score,
                            "face_detected": bool(res.get("face_detected")),
                            "loaded": score is not None,
                        }
                    )
                except Exception as exc:
                    results.append(
                        {
                            "index": idx,
                            "risk_score": None,
                            "loaded": False,
                            "error": str(exc),
                        }
                    )
            valid = [float(r["risk_score"]) for r in results if isinstance(r.get("risk_score"), (int, float))]
            return {
                "engine": "visual_detector_ensemble",
                "loaded": bool(valid),
                "mean_risk_score": round(sum(valid) / len(valid), 4) if valid else None,
                "max_risk_score": round(max(valid), 4) if valid else None,
                "results": results,
            }

        def _audio_chunk_scorer(chunk_paths: list[Path]) -> dict[str, Any]:
            results: list[dict[str, Any]] = []
            for idx, cpath in enumerate(chunk_paths):
                try:
                    res = analyze_audio(cpath, enable_hf_wav2vec2=False)
                    score = res.get("risk_score")
                    results.append(
                        {
                            "index": idx,
                            "risk_score": score,
                            "loaded": bool(res.get("loaded")),
                            "engine_mode": res.get("engine_mode"),
                            "label": res.get("label"),
                        }
                    )
                except Exception as exc:
                    results.append(
                        {
                            "index": idx,
                            "risk_score": None,
                            "loaded": False,
                            "error": str(exc),
                        }
                    )
            valid = [float(r["risk_score"]) for r in results if isinstance(r.get("risk_score"), (int, float))]
            return {
                "engine": "audio_aasist_local",
                "loaded": any(r.get("loaded") for r in results),
                "mean_risk_score": round(sum(valid) / len(valid), 4) if valid else None,
                "max_risk_score": round(max(valid), 4) if valid else None,
                "results": results,
            }

        t0 = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="veritrace_demux_upload_") as tmp_dir:
            dest = Path(tmp_dir) / safe_name
            upload.save(dest)

            digest = hashlib.sha256()
            with dest.open("rb") as fh:
                for block in iter(lambda: fh.read(65536), b""):
                    digest.update(block)
            sha256_hex = digest.hexdigest()

            try:
                result = run_demux_batch_pipeline(
                    video_path=dest,
                    frame_scorer=_frame_scorer,
                    audio_chunk_scorer=_audio_chunk_scorer,
                    fps=fps,
                    max_frames=max_frames,
                    chunk_seconds=chunk_seconds,
                    purge_raw=True,
                    delete_source_video=True,
                )
            except Exception as exc:
                return jsonify({"error": f"Demux batch pipeline failed: {exc}"}), 400

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        window_risks = [
            float(w["combined_risk"])
            for w in result.get("timeline", [])
            if isinstance(w.get("combined_risk"), (int, float))
        ]
        overall_risk = round(max(window_risks), 4) if window_risks else None
        anomaly_count = sum(1 for r in window_risks if r >= 0.45)
        if overall_risk is None:
            verdict = "TRIAGE_ONLY"
        elif overall_risk >= 0.72:
            verdict = "HIGH_RISK_SYNTHETIC"
        elif overall_risk >= 0.45:
            verdict = "SUSPICIOUS_REVIEW"
        else:
            verdict = "LOW_RISK_AUTHENTIC"

        intake_id = f"demux-{uuid.uuid4().hex[:12]}"
        temp_store.record(
            {
                "custody": {"intake_id": intake_id, "sha256": sha256_hex},
                "summary": {
                    "verdict": verdict,
                    "overall_risk": overall_risk,
                    "anomaly_count": anomaly_count,
                    "elapsed_ms": elapsed_ms,
                },
            },
            channel="Demux Batch",
        )

        result["intake_id"] = intake_id
        result["sha256"] = sha256_hex
        result["verdict"] = verdict
        result["overall_risk"] = overall_risk
        result["elapsed_ms"] = elapsed_ms
        result["storage"] = {
            "engine": "sqlite_ephemeral",
            "media_deleted_after_scan": True,
            "ttl_seconds": temp_store.ttl_seconds,
        }
        return jsonify(result), 200

    @app.post("/api/cleanup")
    def api_cleanup():
        data = request.get_json(silent=True) or {}
        raw_max_age = data.get("max_age_sec", request.form.get("max_age_sec", 3600))
        try:
            max_age_seconds = max(0, int(raw_max_age))
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid 'max_age_sec' integer value."}), 400
        raw_dry_run = data.get("dry_run", request.form.get("dry_run", False))
        if isinstance(raw_dry_run, str):
            dry_run = raw_dry_run.strip().lower() in {"1", "true", "yes", "on"}
        else:
            dry_run = bool(raw_dry_run)

        summary = purge_ephemeral_storage(max_age_seconds=max_age_seconds, dry_run=dry_run)
        summary["dry_run"] = dry_run
        return jsonify(summary), 200

    @app.get("/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "service": "veritrace-df",
                "version": "2.0-live-ai",
                "mode": "offline-first-multi-ai",
                "hooks": active_pipeline.hooks_status(),
            }
        )

    @app.get("/engines")
    def engines():
        return jsonify(
            {
                "service": "veritrace-df",
                "hooks": active_pipeline.hooks_status(),
                "repositories": list_upstream_repos(),
            }
        )

    @app.post("/analyze")
    def analyze():
        if "file" not in request.files:
            return jsonify({"error": "Missing multipart form field 'file'."}), 400

        upload = request.files["file"]
        if not upload.filename:
            return jsonify({"error": "Empty filename provided."}), 400

        safe_name = secure_filename(upload.filename)
        operator = request.form.get("operator", "api")
        notes = request.form.get("notes", "")

        with tempfile.TemporaryDirectory(prefix="veritrace_") as tmp_dir:
            dest = Path(tmp_dir) / safe_name
            upload.save(dest)
            report = active_pipeline.analyze(dest, operator=operator, notes=notes)

        temp_store.record(report, channel="Direct Upload")
        report["storage"] = {
            "engine": "sqlite_ephemeral",
            "media_deleted_after_scan": True,
            "ttl_seconds": temp_store.ttl_seconds,
        }
        return jsonify(report), 200

    @app.post("/analyze/url")
    def analyze_url():
        data = request.get_json(silent=True) or {}
        raw_url = str(data.get("url") or request.form.get("url") or "").strip()
        operator = str(data.get("operator") or request.form.get("operator") or "api-url")
        notes = str(data.get("notes") or request.form.get("notes") or "")
        if not raw_url:
            return jsonify({"error": "Missing 'url' field."}), 400
        try:
            safe_url = _validate_public_url(raw_url)
            yt_id = extract_youtube_id(safe_url)
            fetch_url, media_note = resolve_media_url(safe_url)
            if fetch_url != safe_url:
                fetch_url = _validate_public_url(fetch_url)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        with tempfile.TemporaryDirectory(prefix="veritrace_url_") as tmp_dir:
            dest: Optional[Path] = None
            yt_full_video = False
            if yt_id:
                dest = _download_youtube_video(safe_url, Path(tmp_dir))
                if dest is not None:
                    yt_full_video = True
                    media_note = "YouTube full video + audio analyzed (<=480p, up to 60s, auto-deleted after scan)."
            if dest is None:
                try:
                    dest = _download_url_to_file(fetch_url, Path(tmp_dir))
                except Exception as exc:
                    return jsonify({"error": f"Failed to fetch URL: {exc}"}), 400
            report = active_pipeline.analyze(dest, operator=operator, notes=(notes or f"source_url={safe_url}"))
            report["source_url"] = safe_url
            if yt_id:
                report["youtube_video_id"] = yt_id
                report["youtube_mode"] = "full_video_audio" if yt_full_video else "thumbnail_fallback"
            if media_note:
                report["media_note"] = media_note

        temp_store.record(report, channel="YouTube" if yt_id else "Direct Link")
        report["storage"] = {
            "engine": "sqlite_ephemeral",
            "media_deleted_after_scan": True,
            "ttl_seconds": temp_store.ttl_seconds,
        }
        return jsonify(report), 200

    @app.post("/analyze/url/report")
    def analyze_url_report():
        data = request.get_json(silent=True) or {}
        raw_url = str(data.get("url") or request.form.get("url") or "").strip()
        fmt = str(data.get("format") or request.form.get("format") or "html").lower()
        operator = str(data.get("operator") or request.form.get("operator") or "api-url")
        notes = str(data.get("notes") or request.form.get("notes") or "")
        if fmt not in {"html", "json", "pdf"}:
            return jsonify({"error": "Unsupported format. Use html, json, or pdf."}), 400
        if not raw_url:
            return jsonify({"error": "Missing 'url' field."}), 400
        try:
            safe_url = _validate_public_url(raw_url)
            yt_id = extract_youtube_id(safe_url)
            fetch_url, media_note = resolve_media_url(safe_url)
            if fetch_url != safe_url:
                fetch_url = _validate_public_url(fetch_url)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        with tempfile.TemporaryDirectory(prefix="veritrace_url_") as tmp_dir:
            dest: Optional[Path] = None
            yt_full_video = False
            if yt_id:
                dest = _download_youtube_video(safe_url, Path(tmp_dir))
                if dest is not None:
                    yt_full_video = True
                    media_note = "YouTube full video + audio analyzed (<=480p, up to 60s, auto-deleted after scan)."
            if dest is None:
                try:
                    dest = _download_url_to_file(fetch_url, Path(tmp_dir))
                except Exception as exc:
                    return jsonify({"error": f"Failed to fetch URL: {exc}"}), 400
            report = active_pipeline.analyze(dest, operator=operator, notes=(notes or f"source_url={safe_url}"))
            report["source_url"] = safe_url
            if yt_id:
                report["youtube_video_id"] = yt_id
                report["youtube_mode"] = "full_video_audio" if yt_full_video else "thumbnail_fallback"
            if media_note:
                report["media_note"] = media_note
            temp_store.record(report, channel="YouTube" if yt_id else "Direct Link")
            report["storage"] = {
                "engine": "sqlite_ephemeral",
                "media_deleted_after_scan": True,
                "ttl_seconds": temp_store.ttl_seconds,
            }

            if fmt == "json":
                return Response(
                    render_json_report(report),
                    mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=veritrace_url_report.json"},
                )
            if fmt == "html":
                return Response(
                    render_html_report(report),
                    mimetype="text/html",
                    headers={"Content-Disposition": "attachment; filename=veritrace_url_report.html"},
                )
            pdf_path = Path(tmp_dir) / "veritrace_url_report.pdf"
            created = save_pdf_report(report, pdf_path)
            if not created:
                return jsonify({"error": "PDF generation requires reportlab."}), 501
            return Response(
                Path(created).read_bytes(),
                mimetype="application/pdf",
                headers={"Content-Disposition": "attachment; filename=veritrace_url_report.pdf"},
            )

    @app.post("/analyze/report")
    def analyze_report():
        if "file" not in request.files:
            return jsonify({"error": "Missing multipart form field 'file'."}), 400

        upload = request.files["file"]
        if not upload.filename:
            return jsonify({"error": "Empty filename provided."}), 400

        fmt = request.form.get("format", "html").lower()
        if fmt not in {"html", "json", "pdf"}:
            return jsonify({"error": "Unsupported format. Use html, json, or pdf."}), 400

        safe_name = secure_filename(upload.filename)
        operator = request.form.get("operator", "api")
        notes = request.form.get("notes", "")

        with tempfile.TemporaryDirectory(prefix="veritrace_") as tmp_dir:
            dest = Path(tmp_dir) / safe_name
            upload.save(dest)
            report = active_pipeline.analyze(dest, operator=operator, notes=notes)
            temp_store.record(report, channel="Direct Upload")
            report["storage"] = {
                "engine": "sqlite_ephemeral",
                "media_deleted_after_scan": True,
                "ttl_seconds": temp_store.ttl_seconds,
            }

            if fmt == "json":
                return Response(
                    render_json_report(report),
                    mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=veritrace_report.json"},
                )
            if fmt == "html":
                return Response(
                    render_html_report(report),
                    mimetype="text/html",
                    headers={"Content-Disposition": "attachment; filename=veritrace_report.html"},
                )

            pdf_path = Path(tmp_dir) / "veritrace_report.pdf"
            created = save_pdf_report(report, pdf_path)
            if not created:
                return (
                    jsonify({"error": "PDF generation requires reportlab (`pip install reportlab`)."}),
                    501,
                )
            pdf_bytes = Path(created).read_bytes()
            return Response(
                pdf_bytes,
                mimetype="application/pdf",
                headers={"Content-Disposition": "attachment; filename=veritrace_report.pdf"},
            )

    return app


app = create_app()


if __name__ == "__main__":
    print("VeriTrace DF v2.0 (Live Multi-AI) running at http://127.0.0.1:5000")
    print("Website embed demo: http://127.0.0.1:5000/embed")
    app.run(host="127.0.0.1", port=5000, debug=False)

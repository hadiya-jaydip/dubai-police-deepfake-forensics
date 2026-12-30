"""Flask REST API, Web Dashboard & Embeddable Widget for VeriTrace DF."""

from __future__ import annotations

import ipaddress
import mimetypes
import socket
import tempfile
import threading
import urllib.parse
import urllib.request
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request, send_file, send_from_directory
from werkzeug.utils import secure_filename

from ..engines.registry import build_combined_pipeline, list_upstream_repos
from ..engines.visual_detector import prewarm_models
from ..forensics.pipeline import VeriTracePipeline
from ..reports.triage_report import render_html_report, render_json_report, save_pdf_report

_MAX_URL_BYTES = 50 * 1024 * 1024  # 50 MB download cap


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
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_reserved:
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
    req = urllib.request.Request(url, headers={"User-Agent": "VeriTraceDF/2.0"})
    ctx = _build_ssl_context()
    with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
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
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        with tempfile.TemporaryDirectory(prefix="veritrace_url_") as tmp_dir:
            try:
                dest = _download_url_to_file(safe_url, Path(tmp_dir))
            except Exception as exc:
                return jsonify({"error": f"Failed to fetch URL: {exc}"}), 400
            report = active_pipeline.analyze(dest, operator=operator, notes=(notes or f"source_url={safe_url}"))
            report["source_url"] = safe_url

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
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        with tempfile.TemporaryDirectory(prefix="veritrace_url_") as tmp_dir:
            try:
                dest = _download_url_to_file(safe_url, Path(tmp_dir))
            except Exception as exc:
                return jsonify({"error": f"Failed to fetch URL: {exc}"}), 400
            report = active_pipeline.analyze(dest, operator=operator, notes=(notes or f"source_url={safe_url}"))
            report["source_url"] = safe_url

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

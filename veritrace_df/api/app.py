"""Flask REST API, Web Dashboard & Embeddable Widget for VeriTrace DF."""

from __future__ import annotations

import tempfile
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request, send_file, send_from_directory
from werkzeug.utils import secure_filename

from ..engines.registry import build_combined_pipeline, list_upstream_repos
from ..forensics.pipeline import VeriTracePipeline
from ..reports.triage_report import render_html_report, render_json_report, save_pdf_report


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

    @app.get("/")
    def index():
        origin = request.host_url.rstrip("/")
        return render_template("index.html", origin=origin)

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
            return send_file(
                created,
                mimetype="application/pdf",
                as_attachment=True,
                download_name="veritrace_report.pdf",
            )

    return app


app = create_app()


if __name__ == "__main__":
    print("VeriTrace DF v2.0 (Live Multi-AI) running at http://127.0.0.1:5000")
    print("Website embed demo: http://127.0.0.1:5000/embed")
    app.run(host="127.0.0.1", port=5000, debug=False)

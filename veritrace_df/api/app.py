"""Flask REST API & Web Dashboard for VeriTrace DF forensic triage."""

from __future__ import annotations

import tempfile
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request, send_file
from werkzeug.utils import secure_filename

from ..engines.registry import build_combined_pipeline, list_upstream_repos
from ..forensics.pipeline import VeriTracePipeline
from ..reports.triage_report import render_html_report, render_json_report, save_pdf_report


def create_app(pipeline: VeriTracePipeline | None = None) -> Flask:
    """Create and configure the Flask application."""
    template_dir = Path(__file__).parent / "templates"
    app = Flask(__name__, template_folder=str(template_dir))
    active_pipeline = pipeline or build_combined_pipeline()

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/engines")
    def engines():
        return jsonify(
            {
                "service": "veritrace-df",
                "hooks": active_pipeline.hooks_status(),
                "repositories": list_upstream_repos(),
            }
        )

    @app.get("/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "service": "veritrace-df",
                "mode": "offline-first",
                "hooks": active_pipeline.hooks_status(),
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
    print("VeriTrace DF running at http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=False)

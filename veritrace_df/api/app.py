"""Flask REST API for VeriTrace DF forensic triage."""

from __future__ import annotations

import tempfile
from pathlib import Path

from flask import Flask, jsonify, request
from werkzeug.utils import secure_filename

from ..forensics.pipeline import VeriTracePipeline


def create_app(pipeline: VeriTracePipeline | None = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    active_pipeline = pipeline or VeriTracePipeline()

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

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)

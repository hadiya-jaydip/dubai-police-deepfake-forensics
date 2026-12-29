"""HTML, JSON, and optional PDF triage report generators for VeriTrace DF."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, Optional


def render_json_report(report: Dict[str, Any], indent: int = 2) -> str:
    """Serialize a triage report dictionary to formatted JSON."""
    return json.dumps(report, indent=indent)


def save_json_report(report: Dict[str, Any], output_path: str | Path) -> str:
    """Write a triage report JSON file to disk."""
    out = Path(output_path).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_json_report(report), encoding="utf-8")
    return str(out)


def render_html_report(report: Dict[str, Any]) -> str:
    """Render a clean, self-contained HTML triage report."""
    custody = report.get("custody", {})
    summary = report.get("summary", {})
    metadata = report.get("metadata", {})
    anomalies = metadata.get("anomalies", [])
    timeline = report.get("timeline", [])

    anomaly_items = "".join(f"<li>{html.escape(str(item))}</li>" for item in anomalies) or "<li>None detected</li>"
    timeline_rows = "".join(
        (
            "<tr>"
            f"<td>{html.escape(str(row.get('frame_index', '')))}</td>"
            f"<td>{html.escape(str(row.get('timestamp_sec', '')))}s</td>"
            f"<td>{html.escape(str(row.get('combined_risk', '')))}</td>"
            f"<td>{html.escape(str(row.get('status', '')))}</td>"
            "</tr>"
        )
        for row in timeline
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>VeriTrace DF Triage Report - {html.escape(str(custody.get("intake_id", "N/A")))}</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 2rem; color: #1f2937; }}
    h1, h2 {{ color: #111827; }}
    table {{ border-collapse: collapse; width: 100%; margin-top: 1rem; }}
    th, td {{ border: 1px solid #d1d5db; padding: 0.5rem; text-align: left; }}
    th {{ background: #f3f4f6; }}
    code {{ background: #f3f4f6; padding: 0.1rem 0.3rem; border-radius: 3px; }}
  </style>
</head>
<body>
  <h1>VeriTrace DF Triage Report</h1>
  <h2>Chain of Custody</h2>
  <ul>
    <li><strong>Intake ID:</strong> {html.escape(str(custody.get("intake_id", "N/A")))}</li>
    <li><strong>Timestamp (UTC):</strong> {html.escape(str(custody.get("utc_timestamp", "N/A")))}</li>
    <li><strong>Filename:</strong> {html.escape(str(custody.get("filename", "N/A")))}</li>
    <li><strong>File Size:</strong> {html.escape(str(custody.get("file_size_bytes", "N/A")))} bytes</li>
    <li><strong>SHA-256:</strong> <code>{html.escape(str(custody.get("sha256", "N/A")))}</code></li>
  </ul>
  <h2>Summary</h2>
  <ul>
    <li><strong>Status:</strong> {html.escape(str(summary.get("status", "N/A")))}</li>
    <li><strong>Overall Risk:</strong> {html.escape(str(summary.get("overall_risk", "N/A")))}</li>
    <li><strong>Anomaly Count:</strong> {html.escape(str(summary.get("anomaly_count", 0)))}</li>
  </ul>
  <h2>Metadata Anomalies</h2>
  <ul>{anomaly_items}</ul>
  <h2>Frame Timeline</h2>
  <table>
    <thead><tr><th>Frame</th><th>Timestamp</th><th>Combined Risk</th><th>Status</th></tr></thead>
    <tbody>{timeline_rows}</tbody>
  </table>
</body>
</html>
"""


def save_html_report(report: Dict[str, Any], output_path: str | Path) -> str:
    """Write a self-contained HTML triage report to disk."""
    out = Path(output_path).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html_report(report), encoding="utf-8")
    return str(out)


def save_pdf_report(report: Dict[str, Any], output_path: str | Path) -> Optional[str]:
    """Generate a simple PDF triage report via reportlab if installed."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
    except ImportError:
        return None

    out = Path(output_path).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    custody = report.get("custody", {})
    summary = report.get("summary", {})

    pdf = canvas.Canvas(str(out), pagesize=letter)
    y = 750
    lines = [
        "VeriTrace DF Triage Report",
        f"Intake ID: {custody.get('intake_id', 'N/A')}",
        f"Timestamp (UTC): {custody.get('utc_timestamp', 'N/A')}",
        f"Filename: {custody.get('filename', 'N/A')}",
        f"SHA-256: {custody.get('sha256', 'N/A')}",
        f"Status: {summary.get('status', 'N/A')}",
        f"Overall Risk: {summary.get('overall_risk', 'N/A')}",
        f"Anomaly Count: {summary.get('anomaly_count', 0)}",
    ]
    for line in lines:
        pdf.drawString(50, y, line)
        y -= 20
    pdf.save()
    return str(out)

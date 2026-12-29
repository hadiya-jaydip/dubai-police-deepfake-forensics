"""CLI runner for VeriTrace DF offline forensic triage."""

from __future__ import annotations

import argparse
from pathlib import Path

from .forensics.pipeline import VeriTracePipeline
from .reports.triage_report import save_html_report, save_json_report, save_pdf_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run VeriTrace DF triage on a media file.")
    parser.add_argument("input_file", help="Path to image, video, or audio file.")
    parser.add_argument("--out-dir", default="veritrace_reports", help="Directory for output reports.")
    parser.add_argument("--operator", default="cli", help="Operator ID for chain-of-custody record.")
    parser.add_argument("--notes", default="", help="Optional case reference or notes.")
    args = parser.parse_args()

    pipeline = VeriTracePipeline()
    report = pipeline.analyze(args.input_file, operator=args.operator, notes=args.notes)

    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(args.input_file).stem

    json_path = save_json_report(report, out_dir / f"{stem}_report.json")
    html_path = save_html_report(report, out_dir / f"{stem}_report.html")
    pdf_path = save_pdf_report(report, out_dir / f"{stem}_report.pdf")

    print(f"Intake ID : {report['custody']['intake_id']}")
    print(f"SHA-256   : {report['custody']['sha256']}")
    print(f"Status    : {report['summary']['status']}")
    print(f"JSON      : {json_path}")
    print(f"HTML      : {html_path}")
    print(f"PDF       : {pdf_path or 'skipped (install reportlab for PDF output)'}")


if __name__ == "__main__":
    main()

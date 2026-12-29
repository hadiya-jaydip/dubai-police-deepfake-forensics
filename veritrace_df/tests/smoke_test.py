"""Lightweight offline smoke test for VeriTrace DF (no model weights required)."""

from __future__ import annotations

import io
import tempfile
from pathlib import Path

from veritrace_df.forensics.pipeline import VeriTracePipeline
from veritrace_df.reports.triage_report import render_html_report


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="veritrace_smoke_") as tmp_dir:
        sample = Path(tmp_dir) / "sample.bin"
        sample.write_bytes(b"veritrace-df-smoke-test-payload")

        pipeline = VeriTracePipeline()
        report = pipeline.analyze(sample, operator="smoke-test", notes="offline check")
        assert report["service"] == "veritrace-df"
        assert len(report["custody"]["sha256"]) == 64
        assert report["summary"]["status"] == "triage_only"

        html_out = render_html_report(report)
        assert "VeriTrace DF Triage Report" in html_out
        assert report["custody"]["sha256"] in html_out

    print("Smoke test PASSED: VeriTracePipeline + HTML report verified.")


if __name__ == "__main__":
    main()

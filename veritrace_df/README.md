# VeriTrace DF

Offline-first, modular deepfake forensic triage starter package.

VeriTrace DF combines cryptographic chain-of-custody logging, container/metadata anomaly inspection, 2D FFT spectral analysis, and pluggable model hooks for visual, audio, and explainability (Grad-CAM) inference. It runs out of the box without model weights or network access, producing structured JSON/HTML triage reports (and optional PDF export).

## Structure

```text
veritrace_df/
├── README.md
├── requirements.txt
├── api/
│   └── app.py              # Flask API (GET /health, POST /analyze)
├── forensics/
│   ├── __init__.py
│   ├── custody.py          # SHA-256 hashing & JSON chain-of-custody record
│   ├── metadata.py         # FFprobe & ExifTool wrappers with graceful fallback
│   ├── spectral.py         # 2D FFT log-magnitude spectral energy stats + PNG export
│   └── pipeline.py         # Unified VeriTracePipeline with pluggable model hooks
└── reports/
    └── triage_report.py    # JSON / HTML / optional PDF triage report generator
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Optional external binaries for deeper metadata inspection:
- `ffprobe` (from FFmpeg)
- `exiftool`

If either binary is not installed, `forensics/metadata.py` degrades gracefully and records the missing tool in the report.

## Usage

### Python Pipeline

```python
from veritrace_df.forensics.pipeline import VeriTracePipeline
from veritrace_df.reports.triage_report import save_json_report, save_html_report

pipeline = VeriTracePipeline()
result = pipeline.analyze("sample.mp4")

save_json_report(result, "triage_report.json")
save_html_report(result, "triage_report.html")
```

### REST API

Run the Flask development server:

```bash
python -m veritrace_df.api.app
```

#### `GET /health`

Returns service health and loaded hook status.

```json
{
  "status": "ok",
  "service": "veritrace-df",
  "mode": "offline-first",
  "hooks": {
    "visual": false,
    "audio": false,
    "xai": false
  }
}
```

#### `POST /analyze`

Accepts a `multipart/form-data` upload with field name `file`.

```bash
curl -X POST -F "file=@sample.mp4" http://127.0.0.1:5000/analyze
```

Returns a JSON triage report containing:
- `custody`: intake ID, UTC timestamp, SHA-256 hash, file size
- `metadata`: FFprobe/ExifTool output and anomaly flags
- `spectral`: 2D FFT high-frequency energy ratio and radial profile summary
- `timeline`: frame-by-frame risk timeline (stub when model weights are not loaded)
- `summary`: overall triage risk score and status

## Open-Source Credits

- [`clovaai/aasist`](https://github.com/clovaai/aasist) (MIT License) — Audio anti-spoofing (AASIST / AASIST-L)
- [`mapooon/SelfBlendedImages`](https://github.com/mapooon/SelfBlendedImages) — Visual deepfake detection via Self-Blended Images
- [`SCLBD/DeepfakeBench`](https://github.com/SCLBD/DeepfakeBench) — Deepfake detection benchmarking framework
- [`vikrampande7/deepfake-detection`](https://github.com/vikrampande7/deepfake-detection) — Deepfake detection reference implementation
- [`rahulshendre/Deepfake_detector`](https://github.com/rahulshendre/Deepfake_detector) — Deepfake detector reference implementation
- [`selimsef/dfdc_deepfake_challenge`](https://github.com/selimsef/dfdc_deepfake_challenge) — DFDC winning visual detection approach
- [`Daisy-Zhang/Awesome-Deepfakes-Detection`](https://github.com/Daisy-Zhang/Awesome-Deepfakes-Detection) — Curated deepfake detection research index

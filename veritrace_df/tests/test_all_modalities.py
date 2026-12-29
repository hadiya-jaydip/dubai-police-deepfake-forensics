"""Comprehensive multi-angle end-to-end test suite for VeriTrace DF v2.0.

Tests Images, Videos, Audio (mono + stereo resample), Links/URLs (valid + SSRF),
Reports (HTML/JSON/PDF), Endpoints (/health, /engines, /, /embed, /embed.js),
and error handling — against a live Flask server URL (default http://127.0.0.1:5000).
"""

from __future__ import annotations

import json
import math
import struct
import sys
import tempfile
import urllib.error
import urllib.request
import uuid
import wave
from pathlib import Path
from typing import Dict, Tuple

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000"


def _get(path: str) -> Tuple[int, bytes, str]:
    req = urllib.request.Request(f"{BASE_URL}{path}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.status, resp.read(), resp.headers.get("Content-Type", "")


def _post_json(path: str, payload: Dict) -> Tuple[int, Dict]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def _post_file(path: str, file_path: Path, fields: Dict[str, str] | None = None) -> Tuple[int, bytes, str]:
    boundary = f"----VeriTraceTest{uuid.uuid4().hex}"
    parts = []
    for k, v in (fields or {}).items():
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8")
        )
    parts.append(
        (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{file_path.name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        ).encode("utf-8")
        + file_path.read_bytes()
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, resp.read(), resp.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), exc.headers.get("Content-Type", "")


def main() -> None:
    import cv2
    import numpy as np
    from PIL import Image, PngImagePlugin

    results = []

    def record(name: str, ok: bool, detail: str) -> None:
        results.append((name, ok, detail))
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    # 1. Core web & API endpoints
    code, body, _ = _get("/health")
    h = json.loads(body)
    record("GET /health", code == 200 and h.get("status") == "ok" and all(h.get("hooks", {}).values()), f"hooks={h.get('hooks')}")

    code, body, _ = _get("/engines")
    e = json.loads(body)
    present_cnt = sum(1 for r in e.get("repositories", []) if r.get("present"))
    record("GET /engines", code == 200 and present_cnt == 8, f"repos={present_cnt}/8 present")

    for route in ("/", "/embed", "/embed.js"):
        code, body, ctype = _get(route)
        record(f"GET {route}", code == 200 and len(body) > 100, f"bytes={len(body)} type={ctype}")

    with tempfile.TemporaryDirectory(prefix="vt_e2e_") as tmp:
        d = Path(tmp)

        # 2. Image #1: Synthetic RGB texture PNG
        img1 = d / "texture.png"
        arr = np.random.randint(0, 255, (256, 256, 3), dtype=np.uint8)
        Image.fromarray(arr).save(img1)
        code, raw, _ = _post_file("/analyze", img1, {"operator": "e2e"})
        r1 = json.loads(raw)
        vis_live = [m for m in r1["models"]["visual"].get("sub_models", []) if m.get("loaded")]
        ok1 = (
            code == 200
            and len(vis_live) == 3
            and bool(r1["models"]["xai"].get("heatmap_data_url"))
            and bool(r1["spectral"].get("spectrum_plot_data_url"))
        )
        record("Image #1 (texture PNG)", ok1, f"verdict={r1['summary']['verdict']} risk={r1['summary']['overall_risk']} models_live={len(vis_live)}/3")

        # 3. Image #2: AI-metadata-tagged PNG (Stable Diffusion parameters)
        img2 = d / "sd_tagged.png"
        info = PngImagePlugin.PngInfo()
        info.add_text("parameters", "studio portrait, Steps: 28, Sampler: Euler a, CFG scale: 7")
        Image.new("RGB", (256, 256), color=(110, 145, 190)).save(img2, pnginfo=info)
        code, raw, _ = _post_file("/analyze", img2, {"operator": "e2e"})
        r2 = json.loads(raw)
        ok2 = code == 200 and r2["summary"]["verdict"] == "LIKELY_FAKE" and r2["summary"]["overall_risk"] >= 0.90
        record("Image #2 (AI-tagged PNG)", ok2, f"verdict={r2['summary']['verdict']} risk={r2['summary']['overall_risk']} sigs={r2['metadata']['ai_signatures']}")

        # 4. Image #3: JPEG + all 3 downloadable reports (HTML, JSON, PDF)
        img3 = d / "portrait.jpg"
        y, x = np.mgrid[0:256, 0:256]
        grad = np.stack([x % 256, y % 256, ((x + y) // 2) % 256], axis=-1).astype(np.uint8)
        Image.fromarray(grad).save(img3, quality=92)
        for fmt in ("html", "json", "pdf"):
            code, raw, ctype = _post_file("/analyze/report", img3, {"operator": "e2e", "format": fmt})
            valid = code == 200 and len(raw) > 100
            if fmt == "pdf":
                valid = valid and raw.startswith(b"%PDF-")
            elif fmt == "json":
                valid = valid and "custody" in json.loads(raw.decode("utf-8"))
            elif fmt == "html":
                valid = valid and b"VeriTrace DF Triage Report" in raw
            record(f"Report ({fmt.upper()})", valid, f"code={code} bytes={len(raw)} type={ctype}")

        # 5. Video: Real synthetic MP4 (20 frames, 320x240, 10 fps)
        vid = d / "clip.mp4"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        vw = cv2.VideoWriter(str(vid), fourcc, 10.0, (320, 240))
        for i in range(20):
            frame = np.zeros((240, 320, 3), dtype=np.uint8)
            cv2.circle(frame, (80 + i * 8, 120), 40, (200, 180, 160), -1)
            cv2.putText(frame, f"F{i}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
            vw.write(frame)
        vw.release()
        code, raw, _ = _post_file("/analyze", vid, {"operator": "e2e"})
        rv = json.loads(raw)
        ok_v = (
            code == 200
            and rv["models"]["visual"].get("engine_mode") == "neural_video_ensemble_live"
            and len(rv.get("timeline", [])) >= 4
            and bool(rv["models"]["xai"].get("heatmap_data_url"))
        )
        record("Video (MP4 keyframes + XAI)", ok_v, f"mode={rv['models']['visual'].get('engine_mode')} frames={len(rv.get('timeline', []))} risk={rv['summary']['overall_risk']}")

        # 6. Audio #1: 16 kHz mono WAV sine wave
        wav1 = d / "tone_16k.wav"
        with wave.open(str(wav1), "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(16000)
            wf.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(2 * math.pi * 440 * i / 16000))) for i in range(32000)))
        code, raw, _ = _post_file("/analyze", wav1, {"operator": "e2e"})
        ra1 = json.loads(raw)
        aud_live = [m for m in ra1["models"]["audio"].get("sub_models", []) if m.get("loaded")]
        ok_a1 = code == 200 and len(aud_live) == 2 and ra1["summary"]["overall_risk"] is not None
        record("Audio #1 (16k mono WAV)", ok_a1, f"verdict={ra1['summary']['verdict']} risk={ra1['summary']['overall_risk']} models_live={len(aud_live)}/2")

        # 7. Audio #2: 44.1 kHz stereo WAV (tests downmix + resampling!)
        wav2 = d / "tone_44k_stereo.wav"
        with wave.open(str(wav2), "wb") as wf:
            wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(44100)
            frames = bytearray()
            for i in range(44100):
                val = int(9000 * math.sin(2 * math.pi * 220 * i / 44100) + 4000 * math.sin(2 * math.pi * 880 * i / 44100))
                frames += struct.pack("<hh", val, val)
            wf.writeframes(bytes(frames))
        code, raw, _ = _post_file("/analyze", wav2, {"operator": "e2e"})
        ra2 = json.loads(raw)
        aud_live2 = [m for m in ra2["models"]["audio"].get("sub_models", []) if m.get("loaded")]
        ok_a2 = code == 200 and len(aud_live2) == 2
        record("Audio #2 (44.1k stereo WAV)", ok_a2, f"verdict={ra2['summary']['verdict']} risk={ra2['summary']['overall_risk']} models_live={len(aud_live2)}/2")

        # 8. Link / URL security (SSRF & invalid scheme blocked)
        c_ssrf, j_ssrf = _post_json("/analyze/url", {"url": "http://127.0.0.1:5000/health"})
        record("Link SSRF block (127.0.0.1)", c_ssrf == 400, f"code={c_ssrf} err={j_ssrf.get('error')}")

        c_file, j_file = _post_json("/analyze/url", {"url": "file:///C:/Windows/win.ini"})
        record("Link scheme block (file://)", c_file == 400, f"code={c_file} err={j_file.get('error')}")

        # 9. Link / URL real public image download + AI scan
        c_pub, j_pub = _post_json("/analyze/url", {"url": "https://raw.githubusercontent.com/Daisy-Zhang/Awesome-Deepfakes-Detection/main/assets/cover.jpg"})
        if c_pub == 200:
            record("Link live URL scan (GitHub cover.jpg)", j_pub.get("summary", {}).get("overall_risk") is not None, f"verdict={j_pub['summary']['verdict']} risk={j_pub['summary']['overall_risk']}")
        else:
            record("Link live URL scan (network note)", False, f"code={c_pub} err={j_pub.get('error')}")

        # 10. Error handling: corrupt PNG returns clean JSON (no 500 crash)
        bad = d / "corrupt.png"
        bad.write_bytes(b"NOT_A_REAL_PNG_FILE_AT_ALL")
        code, raw, _ = _post_file("/analyze", bad, {"operator": "e2e"})
        record("Error handling (corrupt PNG)", code == 200 and "custody" in json.loads(raw), f"code={code}")

    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\n=== SUMMARY: {passed}/{len(results)} checks PASSED ===")
    if passed < len(results):
        sys.exit(1)


if __name__ == "__main__":
    main()

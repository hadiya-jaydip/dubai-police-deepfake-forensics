"""Publication-grade JSON, HTML, and PDF triage report generators for VeriTrace DF.

Branded for Venguard Jh Security · VeriTrace DF · Created by Jaydip Hadiya.
"""

from __future__ import annotations

import base64
import binascii
import html
import io
import re
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BRAND_ORG = "Venguard Jh Security"
BRAND_PLATFORM = "VeriTrace DF"
BRAND_CREATOR = "Jaydip Hadiya"
BRAND_TITLE = "VeriTrace DF Triage Report"
BRAND_DISCLAIMER = (
    "FORENSIC TRIAGE DISCLAIMER: Automated multi-model screening results are "
    "probabilistic investigative indicators, not conclusive judicial proof of "
    "authenticity or manipulation. Independent human examiner review, source "
    "corroboration, and validated secondary forensic testing are required prior "
    "to legal, evidentiary, or disciplinary reliance."
)

# Institutional slate/navy palette (no neon)
_PALETTE = {
    "navy": "#1e3a5f",
    "navy_dark": "#0f2540",
    "ink": "#0f172a",
    "ink_muted": "#475569",
    "ink_subtle": "#64748b",
    "surface": "#f6f7f9",
    "surface_alt": "#eef2f6",
    "white": "#ffffff",
    "border": "#cbd5e1",
    "border_light": "#e2e8f0",
    "real_fg": "#166534",
    "real_bg": "#ecfdf5",
    "real_bar": "#15803d",
    "real_border": "#86efac",
    "susp_fg": "#92400e",
    "susp_bg": "#fffbeb",
    "susp_bar": "#b45309",
    "susp_border": "#fcd34d",
    "fake_fg": "#991b1b",
    "fake_bg": "#fef2f2",
    "fake_bar": "#b91c1c",
    "fake_border": "#fca5a5",
    "triage_fg": "#334155",
    "triage_bg": "#f1f5f9",
    "triage_bar": "#475569",
    "triage_border": "#cbd5e1",
}

_SAFE_DATA_IMAGE_RE = re.compile(
    r"^data:image/(?:png|jpeg|jpg|webp|gif);base64,([A-Za-z0-9+/=\s]+)$",
    re.IGNORECASE,
)
_MAX_EMBED_IMAGE_BYTES = 12 * 1024 * 1024  # 12 MB safety cap for base64 image decode


def _esc(value: Any, default: str = "N/A") -> str:
    """Escape any value safely for HTML or ReportLab Paragraph XML."""
    if value is None or value == "":
        return html.escape(default, quote=True)
    return html.escape(str(value), quote=True)


def _format_bytes(raw: Any) -> str:
    """Format byte count into human-readable string plus exact bytes."""
    if isinstance(raw, bool) or raw is None:
        return "N/A"
    try:
        size = int(raw)
    except (TypeError, ValueError):
        return str(raw)
    if size < 1024:
        return f"{size:,} bytes"
    units = ["KB", "MB", "GB", "TB"]
    value = float(size)
    unit = "bytes"
    for u in units:
        value /= 1024.0
        unit = u
        if value < 1024.0:
            break
    return f"{value:.2f} {unit} ({size:,} bytes)"


def _format_pct(score: Any) -> str:
    """Format a 0.0–1.0 risk score as a percentage string."""
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        return "—"
    clamped = max(0.0, min(1.0, float(score)))
    return f"{clamped * 100.0:.1f}%"


def _safe_float(value: Any) -> Optional[float]:
    """Return float clamped to [0, 1] or None if invalid."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return max(0.0, min(1.0, float(value)))


def _safe_data_image_url(value: Any) -> Optional[str]:
    """Validate that value is a base64-encoded raster image data URI."""
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped or len(stripped) > _MAX_EMBED_IMAGE_BYTES * 2:
        return None
    if _SAFE_DATA_IMAGE_RE.match(stripped):
        return stripped
    return None


def _decode_data_image_bytes(value: Any) -> Optional[bytes]:
    """Safely decode a base64 raster image data URI to raw bytes."""
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped or len(stripped) > _MAX_EMBED_IMAGE_BYTES * 2:
        return None
    match = _SAFE_DATA_IMAGE_RE.match(stripped)
    if not match:
        return None
    b64_payload = "".join(match.group(1).split())
    try:
        raw = base64.b64decode(b64_payload, validate=True)
    except (binascii.Error, ValueError):
        return None
    if not raw or len(raw) > _MAX_EMBED_IMAGE_BYTES:
        return None
    # Verify image magic bytes quickly (PNG, JPEG, GIF, WEBP)
    is_valid_magic = (
        raw.startswith(b"\x89PNG\r\n\x1a\n")
        or raw.startswith(b"\xff\xd8\xff")
        or raw.startswith((b"GIF87a", b"GIF89a"))
        or (raw.startswith(b"RIFF") and len(raw) > 12 and raw[8:12] == b"WEBP")
    )
    return raw if is_valid_magic else None


def _safe_http_url(value: Any) -> Optional[str]:
    """Return URL string only when scheme is http or https."""
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if stripped.lower().startswith(("http://", "https://")):
        return stripped
    return None


def _get_source_url(report: Dict[str, Any]) -> Optional[str]:
    custody = report.get("custody") if isinstance(report.get("custody"), dict) else {}
    for candidate in (report.get("source_url"), custody.get("source_url")):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def _classify_verdict(summary: Dict[str, Any]) -> Dict[str, Any]:
    """Map summary verdict/overall_risk to institutional display metadata."""
    raw_verdict = str(summary.get("verdict") or "").strip().upper()
    risk = _safe_float(summary.get("overall_risk"))

    if raw_verdict in {"LIKELY_FAKE", "FAKE", "DEEPFAKE", "LIKELY_AI_DEEPFAKE", "HIGH_RISK"} or (
        not raw_verdict and risk is not None and risk >= 0.50
    ):
        return {
            "key": "fake",
            "label": "Likely AI-Deepfake",
            "code": raw_verdict or "LIKELY_FAKE",
            "description": (
                "Elevated synthetic or manipulation indicators detected across forensic "
                "models and/or provenance signatures. Escalate for examiner verification."
            ),
            "fg": _PALETTE["fake_fg"],
            "bg": _PALETTE["fake_bg"],
            "bar": _PALETTE["fake_bar"],
            "border": _PALETTE["fake_border"],
        }

    if raw_verdict in {"SUSPICIOUS", "MODERATE_RISK", "REVIEW", "INCONCLUSIVE"} or (
        not raw_verdict and risk is not None and risk >= 0.30
    ):
        return {
            "key": "suspicious",
            "label": "Suspicious — Review Required",
            "code": raw_verdict or "SUSPICIOUS",
            "description": (
                "Moderate anomaly signals observed. Results warrant secondary forensic "
                "inspection and contextual source verification."
            ),
            "fg": _PALETTE["susp_fg"],
            "bg": _PALETTE["susp_bg"],
            "bar": _PALETTE["susp_bar"],
            "border": _PALETTE["susp_border"],
        }

    if raw_verdict in {"LIKELY_REAL", "REAL", "AUTHENTIC", "LOW_RISK"} or (
        not raw_verdict and risk is not None and risk < 0.30
    ):
        return {
            "key": "real",
            "label": "Authentic (Low Risk)",
            "code": raw_verdict or "LIKELY_REAL",
            "description": (
                "No strong synthetic manipulation indicators exceeded triage thresholds. "
                "Standard evidentiary corroboration still applies."
            ),
            "fg": _PALETTE["real_fg"],
            "bg": _PALETTE["real_bg"],
            "bar": _PALETTE["real_bar"],
            "border": _PALETTE["real_border"],
        }

    return {
        "key": "triage",
        "label": "Triage Only (Unscored)",
        "code": raw_verdict or "TRIAGE_ONLY",
        "description": (
            "Metadata, cryptographic custody, and/or spectral checks completed without "
            "a neural risk score. Run with loaded model weights for AI classification."
        ),
        "fg": _PALETTE["triage_fg"],
        "bg": _PALETTE["triage_bg"],
        "bar": _PALETTE["triage_bar"],
        "border": _PALETTE["triage_border"],
    }


def _collect_model_rows(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Flatten visual, audio, and XAI model entries into normalized table rows."""
    models = report.get("models") if isinstance(report.get("models"), dict) else {}
    rows: List[Dict[str, Any]] = []

    def _status_text(entry: Dict[str, Any], default_loaded: bool = False) -> str:
        loaded = entry.get("loaded", default_loaded)
        engine_mode = str(entry.get("engine_mode") or entry.get("method") or "")
        if "skip" in engine_mode.lower():
            return "Skipped"
        if "error" in engine_mode.lower():
            return "Error"
        if "heuristic" in engine_mode.lower():
            return "Heuristic"
        if "stub" in engine_mode.lower() or "stub" in str(entry.get("model", "")).lower():
            return "Stub"
        return "Loaded" if loaded else "Offline"

    def _extract_section(modality: str, section_key: str) -> None:
        sec = models.get(section_key)
        if not isinstance(sec, dict):
            return
        sub_models = sec.get("sub_models")
        if isinstance(sub_models, list) and sub_models:
            # Show ensemble rollup row first if it carries a risk score
            sec_score = _safe_float(sec.get("risk_score"))
            if sec_score is not None:
                rows.append(
                    {
                        "modality": modality,
                        "model": f"{sec.get('model') or modality + ' Ensemble'} (Fused)",
                        "status": _status_text(sec, default_loaded=True),
                        "risk": sec_score,
                        "label": str(sec.get("label") or "").upper() or "—",
                        "notes": str(
                            sec.get("fusion_strategy")
                            or sec.get("aggregation")
                            or sec.get("note")
                            or sec.get("engine_mode")
                            or ""
                        ).replace("_", " "),
                        "is_ensemble": True,
                    }
                )
            for sub in sub_models:
                if not isinstance(sub, dict):
                    continue
                detail_parts: List[str] = []
                if sub.get("view_used"):
                    detail_parts.append(f"view: {sub['view_used']}")
                if sub.get("full_frame_risk") is not None:
                    detail_parts.append(f"full: {_format_pct(sub['full_frame_risk'])}")
                if sub.get("face_crop_risk") is not None:
                    detail_parts.append(f"face: {_format_pct(sub['face_crop_risk'])}")
                if sub.get("windows") is not None:
                    detail_parts.append(f"{sub['windows']} win")
                if sub.get("error"):
                    detail_parts.append(str(sub["error"]))
                rows.append(
                    {
                        "modality": modality,
                        "model": str(sub.get("model") or "Unnamed Model"),
                        "status": _status_text(sub),
                        "risk": _safe_float(sub.get("risk_score")),
                        "label": str(sub.get("label") or "").upper() or "—",
                        "notes": " · ".join(detail_parts) or "—",
                        "is_ensemble": False,
                    }
                )
        else:
            note = sec.get("note") or sec.get("error") or sec.get("engine_mode") or sec.get("method") or "—"
            rows.append(
                {
                    "modality": modality,
                    "model": str(sec.get("model") or sec.get("method") or f"{modality} Module"),
                    "status": _status_text(sec),
                    "risk": _safe_float(sec.get("risk_score")),
                    "label": str(sec.get("label") or "").upper() or "—",
                    "notes": str(note).replace("_", " "),
                    "is_ensemble": False,
                }
            )

    _extract_section("Visual", "visual")
    _extract_section("Audio", "audio")

    xai = models.get("xai")
    if isinstance(xai, dict):
        stats = xai.get("stats") if isinstance(xai.get("stats"), dict) else {}
        xai_notes: List[str] = []
        if xai.get("method"):
            xai_notes.append(str(xai["method"]).replace("_", " "))
        if stats.get("hotspot_coverage_ratio") is not None:
            xai_notes.append(f"hotspots: {_format_pct(stats['hotspot_coverage_ratio'])}")
        if xai.get("note"):
            xai_notes.append(str(xai["note"]))
        if xai.get("error"):
            xai_notes.append(str(xai["error"]))
        has_map = bool(_safe_data_image_url(xai.get("heatmap_data_url")))
        rows.append(
            {
                "modality": "XAI",
                "model": str(xai.get("model") or xai.get("method") or "Grad-CAM Attribution"),
                "status": "Heatmap Ready" if has_map else _status_text(xai),
                "risk": None,
                "label": "MAP" if has_map else "—",
                "notes": " · ".join(xai_notes) or "—",
                "is_ensemble": False,
            }
        )

    return rows


def _extract_images(report: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    """Return validated (heatmap_data_url, spectrum_plot_data_url)."""
    models = report.get("models") if isinstance(report.get("models"), dict) else {}
    xai = models.get("xai") if isinstance(models.get("xai"), dict) else {}
    spectral = report.get("spectral") if isinstance(report.get("spectral"), dict) else {}

    heatmap = _safe_data_image_url(
        xai.get("heatmap_data_url") or report.get("heatmap_data_url")
    )
    spectrum = _safe_data_image_url(
        spectral.get("spectrum_plot_data_url") or report.get("spectrum_plot_data_url")
    )
    return heatmap, spectrum


def _build_branding_metadata(existing: Any = None) -> Dict[str, Any]:
    """Build non-destructive institutional branding wrapper metadata."""
    base: Dict[str, Any] = dict(existing) if isinstance(existing, dict) else {}
    base.update(
        {
            "organization": BRAND_ORG,
            "platform": BRAND_PLATFORM,
            "created_by": BRAND_CREATOR,
            "report_title": BRAND_TITLE,
            "schema_version": base.get("schema_version") or "2.0",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "disclaimer": BRAND_DISCLAIMER,
        }
    )
    return base


def _enrich_report_for_json(report: Dict[str, Any]) -> Dict[str, Any]:
    """Return a shallow copy of report enriched with institutional branding metadata."""
    enriched: Dict[str, Any] = dict(report)
    enriched["branding"] = _build_branding_metadata(report.get("branding"))
    return enriched


def render_json_report(report: Dict[str, Any], indent: int = 2) -> str:
    """Serialize a triage report dictionary to formatted JSON with branding metadata."""
    return json.dumps(_enrich_report_for_json(report), indent=indent)


def save_json_report(report: Dict[str, Any], output_path: str | Path) -> str:
    """Write a branded triage report JSON file to disk."""
    out = Path(output_path).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_json_report(report), encoding="utf-8")
    return str(out)


def _shield_svg() -> str:
    """Return crisp inline SVG shield emblem for Venguard Jh Security."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 44" width="38" height="42" '
        'aria-hidden="true" style="display:block;flex-shrink:0;">'
        '<path d="M20 2L4 8.5v11.7c0 10.6 6.8 19.8 16 21.8 9.2-2 16-11.2 16-21.8V8.5L20 2z" '
        'fill="#ffffff" fill-opacity="0.12" stroke="#e2e8f0" stroke-width="1.8"/>'
        '<path d="M20 6L8 10.8v9.4c0 8.2 5 15.3 12 17 7-1.7 12-8.8 12-17v-9.4L20 6z" '
        'fill="#0f2540" fill-opacity="0.55" stroke="#94a3b8" stroke-width="0.9"/>'
        '<text x="20" y="25.5" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" '
        'font-size="11.5" font-weight="700" letter-spacing="0.8" fill="#ffffff">VH</text>'
        "</svg>"
    )


def _badge_colors(label: str) -> Tuple[str, str, str]:
    up = label.upper()
    if any(k in up for k in ("FAKE", "DEEPFAKE", "HIGH", "ERROR")):
        return _PALETTE["fake_fg"], _PALETTE["fake_bg"], _PALETTE["fake_border"]
    if any(k in up for k in ("SUSPICIOUS", "REVIEW", "HEURISTIC", "MODERATE")):
        return _PALETTE["susp_fg"], _PALETTE["susp_bg"], _PALETTE["susp_border"]
    if any(k in up for k in ("REAL", "AUTHENTIC", "LOADED", "READY", "MAP", "LIVE", "LOW")):
        return _PALETTE["real_fg"], _PALETTE["real_bg"], _PALETTE["real_border"]
    return _PALETTE["triage_fg"], _PALETTE["triage_bg"], _PALETTE["triage_border"]


def _timeline_status_label(raw_status: Any) -> str:
    s = str(raw_status or "").strip()
    if not s:
        return "—"
    return s.replace("_", " ").title()


def render_html_report(report: Dict[str, Any]) -> str:
    """Render an executive, print-ready A4 HTML forensic triage report."""
    custody = report.get("custody") if isinstance(report.get("custody"), dict) else {}
    summary = report.get("summary") if isinstance(report.get("summary"), dict) else {}
    metadata = report.get("metadata") if isinstance(report.get("metadata"), dict) else {}
    spectral = report.get("spectral") if isinstance(report.get("spectral"), dict) else {}
    timeline = report.get("timeline") if isinstance(report.get("timeline"), list) else []
    models = report.get("models") if isinstance(report.get("models"), dict) else {}
    xai = models.get("xai") if isinstance(models.get("xai"), dict) else {}

    intake_id = custody.get("intake_id", "N/A")
    utc_ts = custody.get("utc_timestamp", "N/A")
    source_url = _get_source_url(report)
    generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    verdict_info = _classify_verdict(summary)
    overall_risk = _safe_float(summary.get("overall_risk"))
    risk_pct_display = _format_pct(overall_risk) if overall_risk is not None else "N/A"
    risk_bar_width = f"{(overall_risk * 100.0):.1f}%" if overall_risk is not None else "0%"

    anomalies = metadata.get("anomalies") if isinstance(metadata.get("anomalies"), list) else []
    ai_signatures = metadata.get("ai_signatures") if isinstance(metadata.get("ai_signatures"), list) else []
    provenance_markers = (
        metadata.get("provenance_markers") if isinstance(metadata.get("provenance_markers"), list) else []
    )
    evidence_signals = (
        summary.get("evidence_signals") if isinstance(summary.get("evidence_signals"), list) else []
    )
    camera_fields = (
        metadata.get("camera_exif_fields") if isinstance(metadata.get("camera_exif_fields"), list) else []
    )
    anomaly_count = summary.get("anomaly_count", len(anomalies))
    ai_sig_count = summary.get("ai_signature_count", len(ai_signatures))
    elapsed_ms = summary.get("elapsed_ms")
    cache_hit = bool(summary.get("cache_hit", False))
    latency_display = (
        f"{float(elapsed_ms):.1f} ms" + (" (cached)" if cache_hit else "")
        if isinstance(elapsed_ms, (int, float)) and not isinstance(elapsed_ms, bool)
        else (f"{len(timeline)} frames" if timeline else "Offline")
    )
    latency_label = "Analysis Latency" if isinstance(elapsed_ms, (int, float)) else "Timeline Coverage"

    # Per-Model AI Breakdown rows
    model_rows_data = _collect_model_rows(report)
    model_rows_html_parts: List[str] = []
    for row in model_rows_data:
        fg, bg, bd = _badge_colors(row["status"] if row["label"] == "—" else row["label"])
        s_fg, s_bg, s_bd = _badge_colors(row["status"])
        risk_val = row["risk"]
        if risk_val is not None:
            bar_color = (
                _PALETTE["fake_bar"]
                if risk_val >= 0.50
                else (_PALETTE["susp_bar"] if risk_val >= 0.30 else _PALETTE["real_bar"])
            )
            risk_cell = (
                f'<div class="score-cell">'
                f'<span class="score-num">{_format_pct(risk_val)}</span>'
                f'<div class="mini-track"><div class="mini-fill" style="width:{risk_val * 100.0:.1f}%;background:{bar_color};"></div></div>'
                f"</div>"
            )
        else:
            risk_cell = '<span class="muted">—</span>'
        row_cls = ' class="ensemble-row"' if row["is_ensemble"] else ""
        model_rows_html_parts.append(
            f"<tr{row_cls}>"
            f'<td><strong>{_esc(row["modality"])}</strong></td>'
            f'<td class="mono-sm">{_esc(row["model"])}</td>'
            f'<td><span class="badge" style="color:{s_fg};background:{s_bg};border-color:{s_bd};">{_esc(row["status"])}</span></td>'
            f"<td>{risk_cell}</td>"
            f'<td><span class="badge" style="color:{fg};background:{bg};border-color:{bd};">{_esc(row["label"])}</span></td>'
            f'<td class="notes-col">{_esc(row["notes"])}</td>'
            "</tr>"
        )
    model_rows_html = (
        "".join(model_rows_html_parts)
        or '<tr><td colspan="6" class="muted empty-cell">No model telemetry recorded for this submission.</td></tr>'
    )

    # Embedded visual forensics (XAI Grad-CAM & 2D FFT)
    heatmap_url, spectrum_url = _extract_images(report)
    visual_panels: List[str] = []
    if heatmap_url:
        xai_method = str(xai.get("method") or "Grad-CAM Attribution").replace("_", " ")
        xai_stats = xai.get("stats") if isinstance(xai.get("stats"), dict) else {}
        stat_bits: List[str] = [f"Method: {xai_method}"]
        if xai_stats.get("hotspot_coverage_ratio") is not None:
            stat_bits.append(f"Hotspot coverage: {_format_pct(xai_stats['hotspot_coverage_ratio'])}")
        visual_panels.append(
            '<figure class="visual-card">'
            f'<div class="visual-card-title">XAI Grad-CAM Attention Heatmap</div>'
            f'<div class="visual-img-wrap"><img src="{heatmap_url}" alt="XAI Grad-CAM forensic heatmap overlay" /></div>'
            f'<figcaption>{_esc(" · ".join(stat_bits))}</figcaption>'
            "</figure>"
        )
    if spectrum_url:
        spec_bits: List[str] = []
        if isinstance(spectral.get("high_freq_energy_ratio"), (int, float)):
            spec_bits.append(f"HF energy ratio: {float(spectral['high_freq_energy_ratio']):.4f}")
        if isinstance(spectral.get("mean_log_magnitude"), (int, float)):
            spec_bits.append(f"Mean log|F|: {float(spectral['mean_log_magnitude']):.2f}")
        if isinstance(spectral.get("shape"), list) and len(spectral["shape"]) == 2:
            spec_bits.append(f"Grid: {spectral['shape'][1]}×{spectral['shape'][0]}")
        visual_panels.append(
            '<figure class="visual-card">'
            f'<div class="visual-card-title">2D FFT Log-Magnitude Spectrum</div>'
            f'<div class="visual-img-wrap"><img src="{spectrum_url}" alt="2D FFT spectral energy plot" /></div>'
            f'<figcaption>{_esc(" · ".join(spec_bits) or "Radial frequency distribution analysis")}</figcaption>'
            "</figure>"
        )

    if visual_panels:
        grid_cls = "visual-grid two-col" if len(visual_panels) == 2 else "visual-grid one-col"
        visual_section_html = f"""
    <section class="section avoid-break">
      <div class="section-head">
        <h2>Explainable AI &amp; Spectral Forensics</h2>
        <span class="section-tag">Visual Attribution Evidence</span>
      </div>
      <div class="{grid_cls}">
        {"".join(visual_panels)}
      </div>
    </section>"""
    else:
        visual_section_html = ""

    # Chain of Custody table
    safe_source_href = _safe_http_url(source_url)
    source_row_html = ""
    if source_url:
        if safe_source_href:
            source_val_html = (
                f'<a class="ext-link" href="{_esc(safe_source_href)}" rel="noopener noreferrer">'
                f"{_esc(source_url)}</a>"
            )
        else:
            source_val_html = f'<span class="mono-sm">{_esc(source_url)}</span>'
        source_row_html = f"<tr><th>Source URL</th><td>{source_val_html}</td></tr>"

    notes_row_html = ""
    if custody.get("notes"):
        notes_row_html = f'<tr><th>Intake Notes</th><td>{_esc(custody.get("notes"))}</td></tr>'

    # Metadata & AI signatures
    def _pill_list(items: List[Any], fg: str, bg: str, bd: str, empty_text: str) -> str:
        if not items:
            return f'<span class="muted">{_esc(empty_text)}</span>'
        return "".join(
            f'<span class="flag-pill" style="color:{fg};background:{bg};border-color:{bd};">{_esc(item)}</span>'
            for item in items
        )

    has_exif = metadata.get("has_camera_exif")
    if has_exif is True:
        exif_status = f"Present ({', '.join(str(x) for x in camera_fields)})" if camera_fields else "Present"
    elif has_exif is False:
        exif_status = "Absent (common in synthetic or stripped social-media media)"
    else:
        exif_status = "Not evaluated for this container"

    tools_status = (
        f"FFprobe: {'Available' if metadata.get('ffprobe_available') else 'Not installed'} · "
        f"ExifTool: {'Available' if metadata.get('exiftool_available') else 'Not installed'}"
    )

    evidence_list_html = (
        "".join(f"<li>{_esc(item)}</li>" for item in evidence_signals)
        or '<li class="muted">No elevated provenance or composite evidence signals flagged.</li>'
    )
    anomaly_list_html = (
        "".join(f"<li>{_esc(item)}</li>" for item in anomalies)
        or '<li class="muted">No container or metadata anomalies detected.</li>'
    )

    # Frame risk timeline
    timeline_rows_parts: List[str] = []
    for row in timeline:
        if not isinstance(row, dict):
            continue
        c_risk = _safe_float(row.get("combined_risk"))
        v_risk = _safe_float(row.get("visual_risk"))
        a_risk = _safe_float(row.get("audio_risk"))
        st_raw = str(row.get("status") or "")
        st_label = _timeline_status_label(st_raw)
        st_fg, st_bg, st_bd = _badge_colors(st_label if c_risk is None else (
            "FAKE" if c_risk >= 0.50 else ("SUSPICIOUS" if c_risk >= 0.30 else st_label)
        ))
        if c_risk is not None:
            bar_color = (
                _PALETTE["fake_bar"]
                if c_risk >= 0.50
                else (_PALETTE["susp_bar"] if c_risk >= 0.30 else _PALETTE["real_bar"])
            )
            combined_cell = (
                f'<div class="score-cell">'
                f'<span class="score-num">{_format_pct(c_risk)}</span>'
                f'<div class="mini-track"><div class="mini-fill" style="width:{c_risk * 100.0:.1f}%;background:{bar_color};"></div></div>'
                f"</div>"
            )
        else:
            combined_cell = '<span class="muted">—</span>'
        ts_val = row.get("timestamp_sec")
        ts_str = f"{ts_val}s" if ts_val is not None and ts_val != "" else "—"
        timeline_rows_parts.append(
            "<tr>"
            f'<td class="mono-sm">{_esc(row.get("frame_index"), "—")}</td>'
            f'<td class="mono-sm">{_esc(ts_str, "—")}</td>'
            f'<td class="mono-sm">{_format_pct(v_risk)}</td>'
            f'<td class="mono-sm">{_format_pct(a_risk)}</td>'
            f"<td>{combined_cell}</td>"
            f'<td><span class="badge" style="color:{st_fg};background:{st_bg};border-color:{st_bd};">{_esc(st_label)}</span></td>'
            "</tr>"
        )
    timeline_rows_html = (
        "".join(timeline_rows_parts)
        or '<tr><td colspan="6" class="muted empty-cell">No frame-level timeline samples recorded.</td></tr>'
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(BRAND_TITLE)} — {_esc(intake_id)} | {_esc(BRAND_ORG)}</title>
  <style>
    :root {{
      --navy: {_PALETTE["navy"]};
      --navy-dark: {_PALETTE["navy_dark"]};
      --ink: {_PALETTE["ink"]};
      --muted: {_PALETTE["ink_muted"]};
      --subtle: {_PALETTE["ink_subtle"]};
      --surface: {_PALETTE["surface"]};
      --surface-alt: {_PALETTE["surface_alt"]};
      --border: {_PALETTE["border"]};
      --border-light: {_PALETTE["border_light"]};
    }}
    @page {{
      size: A4;
      margin: 12mm 12mm 14mm 12mm;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      background: #e9edf2;
      color: var(--ink);
      font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, "Helvetica Neue", Arial, sans-serif;
      font-size: 13px;
      line-height: 1.48;
      -webkit-font-smoothing: antialiased;
    }}
    .page {{
      width: 210mm;
      max-width: 100%;
      margin: 18px auto;
      background: #ffffff;
      box-shadow: 0 10px 30px rgba(15, 23, 42, 0.12);
      border: 1px solid var(--border-light);
      overflow: hidden;
    }}
    .report-header {{
      background: linear-gradient(135deg, var(--navy-dark) 0%, var(--navy) 100%);
      color: #ffffff;
      padding: 20px 26px;
      border-bottom: 3px solid #94a3b8;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
    }}
    .brand-block {{
      display: flex;
      align-items: center;
      gap: 14px;
    }}
    .brand-eyebrow {{
      font-size: 11px;
      letter-spacing: 0.11em;
      text-transform: uppercase;
      color: #cbd5e1;
      font-weight: 600;
    }}
    .brand-title {{
      margin: 2px 0 3px 0;
      font-size: 20px;
      font-weight: 700;
      letter-spacing: -0.01em;
      color: #ffffff;
    }}
    .brand-sub {{
      font-size: 11.5px;
      color: #e2e8f0;
    }}
    .brand-sub strong {{ color: #ffffff; font-weight: 600; }}
    .header-meta {{
      text-align: right;
      font-size: 11.5px;
      color: #e2e8f0;
      white-space: nowrap;
    }}
    .header-meta .meta-label {{
      color: #94a3b8;
      font-size: 10px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }}
    .header-meta .meta-value {{
      font-family: "Cascadia Code", Consolas, "Courier New", monospace;
      font-size: 12px;
      font-weight: 600;
      color: #ffffff;
      margin-bottom: 5px;
    }}
    .content {{
      padding: 20px 26px 24px 26px;
    }}
    .verdict-card {{
      border: 1px solid {verdict_info["border"]};
      border-left: 5px solid {verdict_info["bar"]};
      background: {verdict_info["bg"]};
      border-radius: 6px;
      padding: 15px 18px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 20px;
      margin-bottom: 16px;
    }}
    .verdict-eyebrow {{
      font-size: 10.5px;
      text-transform: uppercase;
      letter-spacing: 0.1em;
      color: {verdict_info["fg"]};
      font-weight: 700;
      margin-bottom: 2px;
    }}
    .verdict-title {{
      font-size: 21px;
      font-weight: 700;
      color: {verdict_info["fg"]};
      margin: 0 0 4px 0;
    }}
    .verdict-desc {{
      font-size: 12px;
      color: #334155;
      margin: 0;
      max-width: 470px;
    }}
    .verdict-score-box {{
      min-width: 175px;
      text-align: right;
    }}
    .verdict-score-num {{
      font-size: 26px;
      font-weight: 700;
      color: {verdict_info["fg"]};
      font-variant-numeric: tabular-nums;
      line-height: 1.1;
    }}
    .verdict-score-sub {{
      font-size: 10.5px;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.08em;
      margin-bottom: 6px;
    }}
    .risk-track {{
      width: 100%;
      height: 8px;
      border-radius: 4px;
      background: #e2e8f0;
      overflow: hidden;
    }}
    .risk-fill {{
      height: 100%;
      width: {risk_bar_width};
      background: {verdict_info["bar"]};
      border-radius: 4px;
    }}
    .risk-scale {{
      display: flex;
      justify-content: space-between;
      font-size: 9.5px;
      color: var(--subtle);
      margin-top: 3px;
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 10px;
      margin-bottom: 18px;
    }}
    .kpi-tile {{
      background: var(--surface);
      border: 1px solid var(--border-light);
      border-top: 2px solid var(--navy);
      border-radius: 5px;
      padding: 10px 12px;
    }}
    .kpi-label {{
      font-size: 10px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--subtle);
      font-weight: 600;
      margin-bottom: 4px;
    }}
    .kpi-value {{
      font-size: 17px;
      font-weight: 700;
      color: var(--ink);
      font-variant-numeric: tabular-nums;
    }}
    .kpi-sub {{
      font-size: 10.5px;
      color: var(--muted);
      margin-top: 2px;
    }}
    .section {{
      margin-top: 18px;
    }}
    .section-head {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      border-bottom: 1.5px solid var(--navy);
      padding-bottom: 4px;
      margin-bottom: 9px;
    }}
    .section-head h2 {{
      margin: 0;
      font-size: 13.5px;
      font-weight: 700;
      color: var(--navy);
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }}
    .section-tag {{
      font-size: 10.5px;
      color: var(--subtle);
      font-weight: 500;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
    }}
    thead th {{
      background: var(--navy);
      color: #ffffff;
      font-weight: 600;
      text-align: left;
      padding: 7px 9px;
      font-size: 10.5px;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      border: 1px solid var(--navy);
    }}
    tbody td, tbody th {{
      padding: 7px 9px;
      border: 1px solid var(--border-light);
      vertical-align: top;
      text-align: left;
    }}
    tbody tr:nth-child(even) {{
      background: var(--surface);
    }}
    tbody tr.ensemble-row {{
      background: var(--surface-alt);
      border-top: 1.5px solid var(--border);
      border-bottom: 1.5px solid var(--border);
    }}
    .kv-table th {{
      width: 24%;
      background: var(--surface);
      color: var(--navy-dark);
      font-weight: 600;
      font-size: 11.5px;
    }}
    .kv-table td {{
      background: #ffffff;
      word-break: break-word;
    }}
    .mono-sm {{
      font-family: "Cascadia Code", Consolas, "Courier New", monospace;
      font-size: 11px;
    }}
    .hash-code {{
      display: block;
      font-family: "Cascadia Code", Consolas, "Courier New", monospace;
      font-size: 11px;
      background: var(--surface);
      border: 1px solid var(--border-light);
      border-radius: 3px;
      padding: 4px 7px;
      word-break: break-all;
      color: var(--navy-dark);
    }}
    .badge {{
      display: inline-block;
      padding: 2px 7px;
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.04em;
      border-radius: 3px;
      border: 1px solid;
      white-space: nowrap;
      text-transform: uppercase;
    }}
    .score-cell {{
      display: flex;
      align-items: center;
      gap: 7px;
      min-width: 105px;
    }}
    .score-num {{
      font-family: "Cascadia Code", Consolas, "Courier New", monospace;
      font-size: 11px;
      font-weight: 600;
      min-width: 40px;
    }}
    .mini-track {{
      flex: 1;
      height: 6px;
      background: #e2e8f0;
      border-radius: 3px;
      overflow: hidden;
    }}
    .mini-fill {{
      height: 100%;
      border-radius: 3px;
    }}
    .notes-col {{
      font-size: 11px;
      color: var(--muted);
    }}
    .muted {{ color: var(--subtle); }}
    .empty-cell {{ text-align: center; padding: 12px; font-style: italic; }}
    .visual-grid {{
      display: grid;
      gap: 12px;
    }}
    .visual-grid.two-col {{
      grid-template-columns: 1fr 1fr;
    }}
    .visual-grid.one-col {{
      grid-template-columns: 1fr;
      max-width: 420px;
    }}
    .visual-card {{
      margin: 0;
      border: 1px solid var(--border);
      border-radius: 5px;
      background: var(--surface);
      padding: 10px;
    }}
    .visual-card-title {{
      font-size: 11px;
      font-weight: 700;
      color: var(--navy-dark);
      text-transform: uppercase;
      letter-spacing: 0.05em;
      margin-bottom: 7px;
    }}
    .visual-img-wrap {{
      background: #ffffff;
      border: 1px solid var(--border-light);
      border-radius: 3px;
      padding: 4px;
      text-align: center;
    }}
    .visual-img-wrap img {{
      max-width: 100%;
      max-height: 215px;
      height: auto;
      display: inline-block;
      border-radius: 2px;
    }}
    .visual-card figcaption {{
      margin-top: 6px;
      font-size: 10.5px;
      color: var(--muted);
      text-align: center;
    }}
    .meta-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
      margin-bottom: 10px;
    }}
    .meta-box {{
      background: var(--surface);
      border: 1px solid var(--border-light);
      border-radius: 5px;
      padding: 10px 12px;
    }}
    .meta-box-title {{
      font-size: 10.5px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--navy);
      margin-bottom: 6px;
    }}
    .flag-pill {{
      display: inline-block;
      margin: 0 5px 5px 0;
      padding: 2px 7px;
      border-radius: 3px;
      border: 1px solid;
      font-size: 11px;
      font-weight: 600;
    }}
    .clean-list {{
      margin: 0;
      padding-left: 18px;
      font-size: 11.5px;
      color: var(--ink);
    }}
    .clean-list li {{
      margin-bottom: 3px;
    }}
    .ext-link {{
      color: var(--navy);
      text-decoration: underline;
      word-break: break-all;
      font-family: "Cascadia Code", Consolas, "Courier New", monospace;
      font-size: 11px;
    }}
    .signoff-box {{
      margin-top: 20px;
      padding: 12px 14px;
      border: 1px solid var(--border);
      background: var(--surface);
      border-radius: 5px;
      display: grid;
      grid-template-columns: 1.5fr 1fr 1fr;
      gap: 16px;
    }}
    .sig-line {{
      border-bottom: 1px solid #64748b;
      height: 24px;
      margin-bottom: 4px;
    }}
    .sig-label {{
      font-size: 10px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--subtle);
      font-weight: 600;
    }}
    .report-footer {{
      margin-top: 16px;
      padding-top: 10px;
      border-top: 1px solid var(--border);
      font-size: 10px;
      color: var(--muted);
    }}
    .footer-brand-line {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-weight: 600;
      color: var(--navy-dark);
      margin-bottom: 5px;
    }}
    .disclaimer {{
      margin: 0;
      color: var(--subtle);
      line-height: 1.45;
    }}
    .avoid-break {{
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    @media print {{
      html, body {{
        background: #ffffff;
        -webkit-print-color-adjust: exact;
        print-color-adjust: exact;
      }}
      .page {{
        width: auto;
        margin: 0;
        border: none;
        box-shadow: none;
      }}
      .content {{
        padding: 14px 4px 10px 4px;
      }}
      .report-header {{
        padding: 14px 18px;
      }}
    }}
    @media (max-width: 720px) {{
      .report-header, .verdict-card {{ flex-direction: column; align-items: flex-start; }}
      .header-meta, .verdict-score-box {{ text-align: left; }}
      .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }}
      .visual-grid.two-col, .meta-grid, .signoff-box {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <article class="page">
    <header class="report-header">
      <div class="brand-block">
        {_shield_svg()}
        <div>
          <div class="brand-eyebrow">{_esc(BRAND_ORG)} &middot; {_esc(BRAND_PLATFORM)}</div>
          <h1 class="brand-title">{_esc(BRAND_TITLE)}</h1>
          <div class="brand-sub">Digital Media Authenticity &amp; Deepfake Assessment &middot; <strong>Created by {_esc(BRAND_CREATOR)}</strong></div>
        </div>
      </div>
      <div class="header-meta">
        <div class="meta-label">Intake Reference</div>
        <div class="meta-value">{_esc(intake_id)}</div>
        <div class="meta-label">Generated (UTC)</div>
        <div class="meta-value" style="margin-bottom:0;">{_esc(generated_utc)}</div>
      </div>
    </header>

    <div class="content">
      <section class="verdict-card avoid-break">
        <div>
          <div class="verdict-eyebrow">Executive Assessment Verdict &middot; {_esc(verdict_info["code"])}</div>
          <div class="verdict-title">{_esc(verdict_info["label"])}</div>
          <p class="verdict-desc">{_esc(verdict_info["description"])}</p>
        </div>
        <div class="verdict-score-box">
          <div class="verdict-score-num">{_esc(risk_pct_display)}</div>
          <div class="verdict-score-sub">Overall Risk Score</div>
          <div class="risk-track"><div class="risk-fill"></div></div>
          <div class="risk-scale"><span>0% Real</span><span>30%</span><span>50%</span><span>100% AI</span></div>
        </div>
      </section>

      <section class="kpi-grid avoid-break">
        <div class="kpi-tile">
          <div class="kpi-label">Overall Risk</div>
          <div class="kpi-value">{_esc(risk_pct_display)}</div>
          <div class="kpi-sub">Status: {_esc(str(summary.get("status", "N/A")).replace("_", " ").title())}</div>
        </div>
        <div class="kpi-tile">
          <div class="kpi-label">Metadata Anomalies</div>
          <div class="kpi-value">{_esc(anomaly_count, "0")}</div>
          <div class="kpi-sub">Container &amp; EXIF checks</div>
        </div>
        <div class="kpi-tile">
          <div class="kpi-label">AI Signatures</div>
          <div class="kpi-value">{_esc(ai_sig_count, "0")}</div>
          <div class="kpi-sub">{_esc(len(provenance_markers))} provenance marker(s)</div>
        </div>
        <div class="kpi-tile">
          <div class="kpi-label">{_esc(latency_label)}</div>
          <div class="kpi-value">{_esc(latency_display)}</div>
          <div class="kpi-sub">{_esc(len(model_rows_data))} engine row(s) reported</div>
        </div>
      </section>

      <section class="section avoid-break">
        <div class="section-head">
          <h2>Per-Model AI Breakdown</h2>
          <span class="section-tag">Visual, Audio &amp; XAI Engine Telemetry</span>
        </div>
        <table>
          <thead>
            <tr>
              <th style="width:10%;">Modality</th>
              <th style="width:27%;">Model / Engine</th>
              <th style="width:13%;">Status</th>
              <th style="width:17%;">Risk Score</th>
              <th style="width:11%;">Label</th>
              <th style="width:22%;">Notes</th>
            </tr>
          </thead>
          <tbody>{model_rows_html}</tbody>
        </table>
      </section>
      {visual_section_html}
      <section class="section avoid-break">
        <div class="section-head">
          <h2>Chain of Custody (SHA-256)</h2>
          <span class="section-tag">Immutable Evidence Intake Record</span>
        </div>
        <table class="kv-table">
          <tbody>
            <tr><th>Intake ID</th><td class="mono-sm">{_esc(intake_id)}</td></tr>
            <tr><th>Intake Timestamp (UTC)</th><td class="mono-sm">{_esc(utc_ts)}</td></tr>
            <tr><th>Filename</th><td class="mono-sm">{_esc(custody.get("filename", "N/A"))}</td></tr>
            <tr><th>File Size</th><td>{_esc(_format_bytes(custody.get("file_size_bytes")))}</td></tr>
            <tr><th>SHA-256 Digest</th><td><code class="hash-code">{_esc(custody.get("sha256", "N/A"))}</code></td></tr>
            <tr><th>Operator</th><td>{_esc(custody.get("operator", "system"))}</td></tr>
            {source_row_html}
            {notes_row_html}
          </tbody>
        </table>
      </section>

      <section class="section avoid-break">
        <div class="section-head">
          <h2>Container, Metadata &amp; AI Signatures</h2>
          <span class="section-tag">EXIF, C2PA &amp; Provenance Inspection</span>
        </div>
        <div class="meta-grid">
          <div class="meta-box">
            <div class="meta-box-title">Detected AI Generator Signatures</div>
            {_pill_list(ai_signatures, _PALETTE["fake_fg"], _PALETTE["fake_bg"], _PALETTE["fake_border"], "No explicit AI generator signatures detected.")}
          </div>
          <div class="meta-box">
            <div class="meta-box-title">Provenance / C2PA Markers</div>
            {_pill_list(provenance_markers, _PALETTE["susp_fg"], _PALETTE["susp_bg"], _PALETTE["susp_border"], "No C2PA / JUMBF provenance markers detected.")}
          </div>
        </div>
        <table class="kv-table" style="margin-bottom:10px;">
          <tbody>
            <tr><th>Camera Hardware EXIF</th><td>{_esc(exif_status)}</td></tr>
            <tr><th>Forensic Inspection Tools</th><td class="muted">{_esc(tools_status)}</td></tr>
          </tbody>
        </table>
        <div class="meta-grid" style="margin-bottom:0;">
          <div class="meta-box">
            <div class="meta-box-title">Composite Evidence Signals</div>
            <ul class="clean-list">{evidence_list_html}</ul>
          </div>
          <div class="meta-box">
            <div class="meta-box-title">Metadata &amp; Container Anomalies</div>
            <ul class="clean-list">{anomaly_list_html}</ul>
          </div>
        </div>
      </section>

      <section class="section avoid-break">
        <div class="section-head">
          <h2>Frame Risk Timeline</h2>
          <span class="section-tag">Temporal Multimodal Risk Profile</span>
        </div>
        <table>
          <thead>
            <tr>
              <th style="width:10%;">Frame</th>
              <th style="width:13%;">Timestamp</th>
              <th style="width:13%;">Visual Risk</th>
              <th style="width:13%;">Audio Risk</th>
              <th style="width:23%;">Combined Risk</th>
              <th style="width:28%;">Status</th>
            </tr>
          </thead>
          <tbody>{timeline_rows_html}</tbody>
        </table>
      </section>

      <section class="signoff-box avoid-break">
        <div>
          <div class="sig-line"></div>
          <div class="sig-label">Lead Forensic Examiner Signature / Badge ID</div>
        </div>
        <div>
          <div class="sig-line"></div>
          <div class="sig-label">Review Date (UTC)</div>
        </div>
        <div>
          <div class="sig-line" style="font-family:Consolas,monospace;font-size:11px;padding-top:8px;color:#0f2540;">{_esc(intake_id)}</div>
          <div class="sig-label">Case / Intake Reference</div>
        </div>
      </section>

      <footer class="report-footer">
        <div class="footer-brand-line">
          <span>{_esc(BRAND_ORG)} &middot; {_esc(BRAND_PLATFORM)}</span>
          <span>Created by {_esc(BRAND_CREATOR)}</span>
        </div>
        <p class="disclaimer">{_esc(BRAND_DISCLAIMER)}</p>
      </footer>
    </div>
  </article>
</body>
</html>
"""


def save_html_report(report: Dict[str, Any], output_path: str | Path) -> str:
    """Write a self-contained HTML triage report to disk."""
    out = Path(output_path).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html_report(report), encoding="utf-8")
    return str(out)


def _save_pdf_canvas_fallback(report: Dict[str, Any], out: Path) -> str:
    """Minimal branded canvas fallback if Platypus rendering encounters an error."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    custody = report.get("custody") if isinstance(report.get("custody"), dict) else {}
    summary = report.get("summary") if isinstance(report.get("summary"), dict) else {}
    verdict_info = _classify_verdict(summary)

    w, h = A4
    pdf = canvas.Canvas(str(out), pagesize=A4)
    pdf.setTitle(f"{BRAND_TITLE} - {custody.get('intake_id', 'N/A')}")
    pdf.setAuthor(f"{BRAND_ORG} - Created by {BRAND_CREATOR}")

    # Navy header banner
    pdf.setFillColor(colors.HexColor(_PALETTE["navy"]))
    pdf.rect(0, h - 78, w, 78, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(36, h - 28, f"{BRAND_ORG}  |  {BRAND_PLATFORM}")
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(36, h - 50, BRAND_TITLE)
    pdf.setFont("Helvetica", 9.5)
    pdf.drawString(36, h - 66, f"Created by {BRAND_CREATOR}")

    y = h - 110
    pdf.setFillColor(colors.HexColor(_PALETTE["ink"]))
    lines = [
        f"Verdict: {verdict_info['label']} ({verdict_info['code']})",
        f"Overall Risk: {_format_pct(summary.get('overall_risk'))}",
        f"Status: {summary.get('status', 'N/A')}",
        f"Anomaly Count: {summary.get('anomaly_count', 0)}",
        "",
        "Chain of Custody",
        f"Intake ID: {custody.get('intake_id', 'N/A')}",
        f"Timestamp (UTC): {custody.get('utc_timestamp', 'N/A')}",
        f"Filename: {custody.get('filename', 'N/A')}",
        f"File Size: {_format_bytes(custody.get('file_size_bytes'))}",
        f"SHA-256: {custody.get('sha256', 'N/A')}",
    ]
    source_url = _get_source_url(report)
    if source_url:
        lines.append(f"Source URL: {source_url}")

    for line in lines:
        pdf.setFont("Helvetica-Bold" if line in {"Chain of Custody"} else "Helvetica", 10.5)
        pdf.drawString(36, y, line[:105])
        y -= 17

    pdf.setFillColor(colors.HexColor(_PALETTE["ink_subtle"]))
    pdf.setFont("Helvetica", 7.5)
    pdf.drawString(36, 36, f"{BRAND_ORG} · {BRAND_PLATFORM} · Created by {BRAND_CREATOR}")
    pdf.drawString(36, 24, BRAND_DISCLAIMER[:125])
    pdf.save()
    return str(out)


def _build_rl_image(raw_bytes: bytes, max_width: float, max_height: float) -> Optional[Any]:
    """Create an aspect-preserving ReportLab Image flowable from raw image bytes."""
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import Image as RLImage

    try:
        # Normalize exotic formats (e.g. WebP) to PNG via Pillow if available
        buf = io.BytesIO(raw_bytes)
        if raw_bytes.startswith(b"RIFF") and len(raw_bytes) > 12 and raw_bytes[8:12] == b"WEBP":
            try:
                from PIL import Image as PILImage

                with PILImage.open(io.BytesIO(raw_bytes)) as pil_img:
                    png_buf = io.BytesIO()
                    pil_img.convert("RGB").save(png_buf, format="PNG")
                    buf = io.BytesIO(png_buf.getvalue())
            except Exception:
                return None

        reader = ImageReader(buf)
        iw, ih = reader.getSize()
        if iw <= 0 or ih <= 0:
            return None
        scale = min(max_width / float(iw), max_height / float(ih))
        buf.seek(0)
        return RLImage(buf, width=iw * scale, height=ih * scale)
    except Exception:
        return None


def save_pdf_report(report: Dict[str, Any], output_path: str | Path) -> Optional[str]:
    """Generate a publication-grade A4 PDF forensic triage report via ReportLab Platypus.

    Falls back to a branded canvas PDF if Platypus raises unexpectedly, or returns None
    if reportlab is not installed.
    """
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.platypus import (
            HRFlowable,
            KeepTogether,
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
    except ImportError:
        return None

    out = Path(output_path).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    try:
        custody = report.get("custody") if isinstance(report.get("custody"), dict) else {}
        summary = report.get("summary") if isinstance(report.get("summary"), dict) else {}
        metadata = report.get("metadata") if isinstance(report.get("metadata"), dict) else {}
        spectral = report.get("spectral") if isinstance(report.get("spectral"), dict) else {}
        timeline = report.get("timeline") if isinstance(report.get("timeline"), list) else []
        models = report.get("models") if isinstance(report.get("models"), dict) else {}
        xai = models.get("xai") if isinstance(models.get("xai"), dict) else {}

        intake_id = str(custody.get("intake_id", "N/A"))
        utc_ts = str(custody.get("utc_timestamp", "N/A"))
        source_url = _get_source_url(report)
        generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        verdict_info = _classify_verdict(summary)
        overall_risk = _safe_float(summary.get("overall_risk"))
        risk_pct_display = _format_pct(overall_risk) if overall_risk is not None else "N/A"

        anomalies = metadata.get("anomalies") if isinstance(metadata.get("anomalies"), list) else []
        ai_signatures = metadata.get("ai_signatures") if isinstance(metadata.get("ai_signatures"), list) else []
        provenance_markers = (
            metadata.get("provenance_markers") if isinstance(metadata.get("provenance_markers"), list) else []
        )
        evidence_signals = (
            summary.get("evidence_signals") if isinstance(summary.get("evidence_signals"), list) else []
        )
        camera_fields = (
            metadata.get("camera_exif_fields") if isinstance(metadata.get("camera_exif_fields"), list) else []
        )

        # Colors
        c_navy = colors.HexColor(_PALETTE["navy"])
        c_navy_dark = colors.HexColor(_PALETTE["navy_dark"])
        c_ink = colors.HexColor(_PALETTE["ink"])
        c_muted = colors.HexColor(_PALETTE["ink_muted"])
        c_subtle = colors.HexColor(_PALETTE["ink_subtle"])
        c_surface = colors.HexColor(_PALETTE["surface"])
        c_surface_alt = colors.HexColor(_PALETTE["surface_alt"])
        c_border = colors.HexColor(_PALETTE["border"])
        c_border_light = colors.HexColor(_PALETTE["border_light"])

        page_w, page_h = A4
        left_margin = 14 * mm
        right_margin = 14 * mm
        usable_w = page_w - left_margin - right_margin

        # Styles
        s_banner_eyebrow = ParagraphStyle(
            "banner_eyebrow", fontName="Helvetica-Bold", fontSize=7.5, leading=10,
            textColor=colors.HexColor("#cbd5e1"),
        )
        s_banner_title = ParagraphStyle(
            "banner_title", fontName="Helvetica-Bold", fontSize=16.5, leading=20,
            textColor=colors.white,
        )
        s_banner_sub = ParagraphStyle(
            "banner_sub", fontName="Helvetica", fontSize=8.5, leading=11,
            textColor=colors.HexColor("#e2e8f0"),
        )
        s_banner_meta = ParagraphStyle(
            "banner_meta", fontName="Helvetica", fontSize=7.8, leading=10.5,
            textColor=colors.HexColor("#e2e8f0"), alignment=TA_RIGHT,
        )
        s_section = ParagraphStyle(
            "section", fontName="Helvetica-Bold", fontSize=9.5, leading=12,
            textColor=c_navy, spaceBefore=10, spaceAfter=3,
        )
        s_body = ParagraphStyle(
            "body", fontName="Helvetica", fontSize=8.0, leading=11, textColor=c_ink,
        )
        s_body_sm = ParagraphStyle(
            "body_sm", fontName="Helvetica", fontSize=7.3, leading=9.8, textColor=c_muted,
        )
        s_mono = ParagraphStyle(
            "mono", fontName="Courier", fontSize=7.2, leading=9.5, textColor=c_navy_dark,
        )
        s_th = ParagraphStyle(
            "th", fontName="Helvetica-Bold", fontSize=7.3, leading=9.2, textColor=colors.white,
        )
        s_kv_k = ParagraphStyle(
            "kv_k", fontName="Helvetica-Bold", fontSize=7.7, leading=10, textColor=c_navy_dark,
        )
        s_kpi_lbl = ParagraphStyle(
            "kpi_lbl", fontName="Helvetica-Bold", fontSize=6.8, leading=8.5, textColor=c_subtle,
        )
        s_kpi_val = ParagraphStyle(
            "kpi_val", fontName="Helvetica-Bold", fontSize=12.5, leading=15, textColor=c_ink,
        )
        s_kpi_sub = ParagraphStyle(
            "kpi_sub", fontName="Helvetica", fontSize=6.8, leading=8.5, textColor=c_muted,
        )
        s_caption = ParagraphStyle(
            "caption", fontName="Helvetica", fontSize=7.0, leading=9,
            textColor=c_muted, alignment=TA_CENTER,
        )
        s_card_title = ParagraphStyle(
            "card_title", fontName="Helvetica-Bold", fontSize=7.8, leading=10,
            textColor=c_navy_dark, alignment=TA_CENTER,
        )
        s_sig_lbl = ParagraphStyle(
            "sig_lbl", fontName="Helvetica-Bold", fontSize=6.8, leading=8.5,
            textColor=c_subtle, alignment=TA_LEFT,
        )

        # Page X of Y + institutional running footer
        class _NumberedCanvas(rl_canvas.Canvas):
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                super().__init__(*args, **kwargs)
                self._saved_page_states: List[Dict[str, Any]] = []

            def showPage(self) -> None:
                self._saved_page_states.append(dict(self.__dict__))
                self._startPage()

            def save(self) -> None:
                num_pages = len(self._saved_page_states)
                for state in self._saved_page_states:
                    self.__dict__.update(state)
                    self._draw_chrome(num_pages)
                    super().showPage()
                super().save()

            def _draw_chrome(self, total_pages: int) -> None:
                self.saveState()
                # Subtle top rule on continuation pages
                if self._pageNumber > 1:
                    self.setStrokeColor(c_navy)
                    self.setLineWidth(1.2)
                    self.line(left_margin, page_h - 10.5 * mm, page_w - right_margin, page_h - 10.5 * mm)
                    self.setFillColor(c_subtle)
                    self.setFont("Helvetica-Bold", 7)
                    self.drawString(left_margin, page_h - 9.0 * mm, f"{BRAND_ORG}  ·  {BRAND_PLATFORM}  —  {BRAND_TITLE}")
                    self.setFont("Helvetica", 7)
                    self.drawRightString(page_w - right_margin, page_h - 9.0 * mm, f"Intake: {intake_id}")

                # Footer rule + attribution + disclaimer + page counter
                fy = 15.5 * mm
                self.setStrokeColor(c_border)
                self.setLineWidth(0.7)
                self.line(left_margin, fy, page_w - right_margin, fy)

                self.setFillColor(c_navy_dark)
                self.setFont("Helvetica-Bold", 6.8)
                self.drawString(left_margin, fy - 3.6 * mm, f"{BRAND_ORG}  ·  {BRAND_PLATFORM}  ·  Created by {BRAND_CREATOR}")
                self.setFont("Helvetica", 6.8)
                self.drawRightString(page_w - right_margin, fy - 3.6 * mm, f"Page {self._pageNumber} of {total_pages}")

                self.setFillColor(c_subtle)
                self.setFont("Helvetica", 5.8)
                disc_line1 = (
                    "FORENSIC TRIAGE DISCLAIMER: Automated screening results are probabilistic "
                    "investigative indicators, not conclusive judicial proof."
                )
                disc_line2 = (
                    "Independent human examiner review and validated secondary testing are "
                    "required before legal, evidentiary, or disciplinary reliance."
                )
                self.drawString(left_margin, fy - 6.8 * mm, disc_line1)
                self.drawString(left_margin, fy - 9.4 * mm, disc_line2)
                self.restoreState()

        doc = SimpleDocTemplate(
            str(out),
            pagesize=A4,
            leftMargin=left_margin,
            rightMargin=right_margin,
            topMargin=13 * mm,
            bottomMargin=20 * mm,
            title=f"{BRAND_TITLE} - {intake_id}",
            author=f"{BRAND_ORG} - Created by {BRAND_CREATOR}",
            subject=f"Digital Media Forensic Triage ({BRAND_PLATFORM})",
        )

        story: List[Any] = []

        # 1. Branded Navy Header Banner with VH Shield Mark
        shield_cell = Table(
            [[Paragraph("<b>VH</b>", ParagraphStyle("sh", fontName="Helvetica-Bold", fontSize=11, leading=13, textColor=colors.white, alignment=TA_CENTER))]],
            colWidths=[12 * mm],
            rowHeights=[12 * mm],
        )
        shield_cell.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), c_navy_dark),
                    ("BOX", (0, 0), (-1, -1), 1.1, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ]
            )
        )
        banner_table = Table(
            [
                [
                    shield_cell,
                    [
                        Paragraph(f"{_esc(BRAND_ORG).upper()} &nbsp;&middot;&nbsp; {_esc(BRAND_PLATFORM).upper()}", s_banner_eyebrow),
                        Paragraph(_esc(BRAND_TITLE), s_banner_title),
                        Paragraph(f"Created by <b>{_esc(BRAND_CREATOR)}</b>", s_banner_sub),
                    ],
                    Paragraph(
                        f"<font color='#94a3b8'><b>INTAKE ID</b></font><br/>"
                        f"<font face='Courier' size='8.2'><b>{_esc(intake_id)}</b></font><br/>"
                        f"<font color='#94a3b8'><b>GENERATED</b></font><br/>"
                        f"<font face='Courier' size='7.0'>{_esc(generated_utc)}</font>",
                        s_banner_meta,
                    ),
                ]
            ],
            colWidths=[16 * mm, usable_w - 58 * mm, 42 * mm],
        )
        banner_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), c_navy),
                    ("LINEBELOW", (0, 0), (-1, -1), 2.2, colors.HexColor("#94a3b8")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (0, 0), 10),
                    ("RIGHTPADDING", (0, 0), (0, 0), 4),
                    ("LEFTPADDING", (1, 0), (1, 0), 8),
                    ("RIGHTPADDING", (1, 0), (1, 0), 6),
                    ("RIGHTPADDING", (2, 0), (2, 0), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ]
            )
        )
        story.append(banner_table)
        story.append(Spacer(1, 5 * mm))

        # 2. Executive Verdict Box + Risk Bar
        v_fg = colors.HexColor(verdict_info["fg"])
        v_bg = colors.HexColor(verdict_info["bg"])
        v_bar = colors.HexColor(verdict_info["bar"])
        v_border = colors.HexColor(verdict_info["border"])

        bar_total_w = 46 * mm
        fill_frac = overall_risk if overall_risk is not None else 0.0
        fill_w = max(0.8 * mm, bar_total_w * fill_frac) if overall_risk is not None else 0.0
        if fill_w > 0 and fill_w < bar_total_w:
            risk_bar_tbl = Table(
                [["", ""]],
                colWidths=[fill_w, bar_total_w - fill_w],
                rowHeights=[2.6 * mm],
            )
            risk_bar_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, 0), v_bar),
                        ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#e2e8f0")),
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                        ("TOPPADDING", (0, 0), (-1, -1), 0),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                    ]
                )
            )
        else:
            risk_bar_tbl = Table([[""]], colWidths=[bar_total_w], rowHeights=[2.6 * mm])
            risk_bar_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, 0), v_bar if fill_w >= bar_total_w else colors.HexColor("#e2e8f0")),
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                        ("TOPPADDING", (0, 0), (-1, -1), 0),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                    ]
                )
            )

        verdict_left = [
            Paragraph(
                f"<b>EXECUTIVE ASSESSMENT VERDICT &nbsp;&middot;&nbsp; {_esc(verdict_info['code'])}</b>",
                ParagraphStyle("veye", fontName="Helvetica-Bold", fontSize=6.8, leading=9, textColor=v_fg),
            ),
            Paragraph(
                f"<b>{_esc(verdict_info['label'])}</b>",
                ParagraphStyle("vttl", fontName="Helvetica-Bold", fontSize=14.0, leading=17, textColor=v_fg),
            ),
            Paragraph(
                _esc(verdict_info["description"]),
                ParagraphStyle("vdesc", fontName="Helvetica", fontSize=7.5, leading=10, textColor=colors.HexColor("#334155")),
            ),
        ]
        verdict_right = [
            Paragraph(
                f"<b>{_esc(risk_pct_display)}</b>",
                ParagraphStyle("vnum", fontName="Helvetica-Bold", fontSize=17.0, leading=19, textColor=v_fg, alignment=TA_RIGHT),
            ),
            Paragraph(
                "OVERALL RISK SCORE",
                ParagraphStyle("vsub", fontName="Helvetica-Bold", fontSize=6.4, leading=8.5, textColor=c_muted, alignment=TA_RIGHT),
            ),
            Spacer(1, 1.5 * mm),
            risk_bar_tbl,
        ]
        verdict_box = Table(
            [[verdict_left, verdict_right]],
            colWidths=[usable_w - 54 * mm, 54 * mm],
        )
        verdict_box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), v_bg),
                    ("BOX", (0, 0), (-1, -1), 0.75, v_border),
                    ("LINEBEFORE", (0, 0), (0, -1), 3.6, v_bar),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                    ("LEFTPADDING", (0, 0), (0, 0), 11),
                    ("RIGHTPADDING", (1, 0), (1, 0), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(verdict_box)
        story.append(Spacer(1, 4 * mm))

        # 3. 4-Tile KPI Strip
        anomaly_count = summary.get("anomaly_count", len(anomalies))
        ai_sig_count = summary.get("ai_signature_count", len(ai_signatures))
        elapsed_ms = summary.get("elapsed_ms")
        cache_hit = bool(summary.get("cache_hit", False))
        if isinstance(elapsed_ms, (int, float)) and not isinstance(elapsed_ms, bool):
            kpi4_lbl, kpi4_val = "ANALYSIS LATENCY", f"{float(elapsed_ms):.1f} ms"
            kpi4_sub = "SHA-256 cache hit" if cache_hit else "Live pipeline pass"
        else:
            kpi4_lbl = "TIMELINE SAMPLES"
            kpi4_val = f"{len(timeline)} frame(s)"
            kpi4_sub = "Temporal checks"

        kpi_tiles = [
            ("OVERALL RISK", risk_pct_display, str(summary.get("status", "N/A")).replace("_", " ").title()),
            ("ANOMALIES", str(anomaly_count), "Container / EXIF flags"),
            ("AI SIGNATURES", str(ai_sig_count), f"{len(provenance_markers)} provenance marker(s)"),
            (kpi4_lbl, kpi4_val, kpi4_sub),
        ]
        kpi_cells = [
            [Paragraph(lbl, s_kpi_lbl), Paragraph(_esc(val), s_kpi_val), Paragraph(_esc(sub), s_kpi_sub)]
            for lbl, val, sub in kpi_tiles
        ]
        kpi_table = Table([kpi_cells], colWidths=[usable_w / 4.0] * 4)
        kpi_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), c_surface),
                    ("BOX", (0, 0), (-1, -1), 0.5, c_border_light),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, c_border_light),
                    ("LINEABOVE", (0, 0), (-1, 0), 1.6, c_navy),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(kpi_table)

        def _add_section_header(title: str) -> List[Any]:
            return [
                Paragraph(title.upper(), s_section),
                HRFlowable(width="100%", thickness=1.1, color=c_navy, spaceAfter=4),
            ]

        # 4. Per-Model AI Breakdown Table
        model_rows_data = _collect_model_rows(report)
        m_data: List[List[Any]] = [
            [
                Paragraph("MODALITY", s_th),
                Paragraph("MODEL / ENGINE", s_th),
                Paragraph("STATUS", s_th),
                Paragraph("RISK", s_th),
                Paragraph("LABEL", s_th),
                Paragraph("NOTES", s_th),
            ]
        ]
        m_styles: List[Any] = [
            ("BACKGROUND", (0, 0), (-1, 0), c_navy),
            ("GRID", (0, 0), (-1, -1), 0.4, c_border_light),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
        if model_rows_data:
            for idx, r in enumerate(model_rows_data, start=1):
                if r["is_ensemble"]:
                    m_styles.append(("BACKGROUND", (0, idx), (-1, idx), c_surface_alt))
                elif idx % 2 == 0:
                    m_styles.append(("BACKGROUND", (0, idx), (-1, idx), c_surface))
                lbl_fg = _badge_colors(r["label"])[0]
                m_data.append(
                    [
                        Paragraph(f"<b>{_esc(r['modality'])}</b>", s_body_sm),
                        Paragraph(_esc(r["model"]), s_mono),
                        Paragraph(_esc(r["status"]), s_body_sm),
                        Paragraph(f"<b>{_format_pct(r['risk'])}</b>", s_body_sm),
                        Paragraph(f"<font color='{lbl_fg}'><b>{_esc(r['label'])}</b></font>", s_body_sm),
                        Paragraph(_esc(r["notes"]), s_body_sm),
                    ]
                )
        else:
            m_data.append([Paragraph("No model telemetry recorded.", s_body_sm), "", "", "", "", ""])
            m_styles.append(("SPAN", (0, 1), (-1, 1)))

        m_table = Table(
            m_data,
            colWidths=[18 * mm, 54 * mm, 21 * mm, 16 * mm, 20 * mm, usable_w - 129 * mm],
            repeatRows=1,
        )
        m_table.setStyle(TableStyle(m_styles))
        story.append(KeepTogether(_add_section_header("Per-Model AI Breakdown") + [m_table]))

        # 5. Embedded XAI Grad-CAM & 2D FFT Images
        heatmap_raw = _decode_data_image_bytes(
            xai.get("heatmap_data_url") or report.get("heatmap_data_url")
        )
        spectrum_raw = _decode_data_image_bytes(
            spectral.get("spectrum_plot_data_url") or report.get("spectrum_plot_data_url")
        )
        img_cards: List[Any] = []
        max_img_w = (usable_w / 2.0) - 10 * mm if (heatmap_raw and spectrum_raw) else usable_w * 0.65
        max_img_h = 56 * mm

        if heatmap_raw:
            rl_hm = _build_rl_image(heatmap_raw, max_img_w, max_img_h)
            if rl_hm is not None:
                xai_method = str(xai.get("method") or "Grad-CAM Attribution").replace("_", " ")
                xai_stats = xai.get("stats") if isinstance(xai.get("stats"), dict) else {}
                cap = f"Method: {xai_method}"
                if xai_stats.get("hotspot_coverage_ratio") is not None:
                    cap += f" · Hotspots: {_format_pct(xai_stats['hotspot_coverage_ratio'])}"
                card = Table(
                    [
                        [Paragraph("XAI GRAD-CAM HEATMAP", s_card_title)],
                        [rl_hm],
                        [Paragraph(_esc(cap), s_caption)],
                    ],
                    colWidths=[max_img_w + 6 * mm],
                )
                card.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, -1), c_surface),
                            ("BOX", (0, 0), (-1, -1), 0.6, c_border),
                            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                            ("TOPPADDING", (0, 0), (-1, -1), 4),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ]
                    )
                )
                img_cards.append(card)

        if spectrum_raw:
            rl_sp = _build_rl_image(spectrum_raw, max_img_w, max_img_h)
            if rl_sp is not None:
                spec_bits: List[str] = []
                if isinstance(spectral.get("high_freq_energy_ratio"), (int, float)):
                    spec_bits.append(f"HF ratio: {float(spectral['high_freq_energy_ratio']):.4f}")
                if isinstance(spectral.get("mean_log_magnitude"), (int, float)):
                    spec_bits.append(f"Mean log|F|: {float(spectral['mean_log_magnitude']):.2f}")
                if isinstance(spectral.get("shape"), list) and len(spectral["shape"]) == 2:
                    spec_bits.append(f"{spectral['shape'][1]}×{spectral['shape'][0]}")
                cap = " · ".join(spec_bits) or "2D FFT radial spectral profile"
                card = Table(
                    [
                        [Paragraph("2D FFT LOG-MAGNITUDE SPECTRUM", s_card_title)],
                        [rl_sp],
                        [Paragraph(_esc(cap), s_caption)],
                    ],
                    colWidths=[max_img_w + 6 * mm],
                )
                card.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, -1), c_surface),
                            ("BOX", (0, 0), (-1, -1), 0.6, c_border),
                            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                            ("TOPPADDING", (0, 0), (-1, -1), 4),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ]
                    )
                )
                img_cards.append(card)

        if img_cards:
            if len(img_cards) == 2:
                vis_row = Table([img_cards], colWidths=[usable_w / 2.0, usable_w / 2.0])
            else:
                vis_row = Table([img_cards], colWidths=[usable_w])
            vis_row.setStyle(
                TableStyle(
                    [
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 2),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                        ("TOPPADDING", (0, 0), (-1, -1), 2),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ]
                )
            )
            story.append(KeepTogether(_add_section_header("Explainable AI & Spectral Forensics") + [vis_row]))

        # 6. Chain of Custody Table
        coc_rows: List[List[Any]] = [
            [Paragraph("Intake ID", s_kv_k), Paragraph(_esc(intake_id), s_mono)],
            [Paragraph("Timestamp (UTC)", s_kv_k), Paragraph(_esc(utc_ts), s_mono)],
            [Paragraph("Filename", s_kv_k), Paragraph(_esc(custody.get("filename", "N/A")), s_mono)],
            [Paragraph("File Size", s_kv_k), Paragraph(_esc(_format_bytes(custody.get("file_size_bytes"))), s_body)],
            [Paragraph("SHA-256 Digest", s_kv_k), Paragraph(_esc(custody.get("sha256", "N/A")), s_mono)],
            [Paragraph("Operator", s_kv_k), Paragraph(_esc(custody.get("operator", "system")), s_body)],
        ]
        if source_url:
            coc_rows.append([Paragraph("Source URL", s_kv_k), Paragraph(_esc(source_url), s_mono)])
        if custody.get("notes"):
            coc_rows.append([Paragraph("Intake Notes", s_kv_k), Paragraph(_esc(custody.get("notes")), s_body)])

        coc_table = Table(coc_rows, colWidths=[40 * mm, usable_w - 40 * mm])
        coc_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), c_surface),
                    ("GRID", (0, 0), (-1, -1), 0.4, c_border_light),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(KeepTogether(_add_section_header("Chain of Custody (SHA-256)") + [coc_table]))

        # 7. Metadata & AI Signature Flags
        has_exif = metadata.get("has_camera_exif")
        if has_exif is True:
            exif_status = f"Present ({', '.join(str(x) for x in camera_fields)})" if camera_fields else "Present"
        elif has_exif is False:
            exif_status = "Absent (common in synthetic or social-media downloads)"
        else:
            exif_status = "Not evaluated"

        meta_rows = [
            [
                Paragraph("AI Signatures", s_kv_k),
                Paragraph(
                    f"<font color='{_PALETTE['fake_fg']}'><b>{_esc(', '.join(str(x) for x in ai_signatures))}</b></font>"
                    if ai_signatures
                    else "None detected",
                    s_body_sm,
                ),
            ],
            [
                Paragraph("Provenance / C2PA", s_kv_k),
                Paragraph(
                    f"<font color='{_PALETTE['susp_fg']}'><b>{_esc(', '.join(str(x) for x in provenance_markers))}</b></font>"
                    if provenance_markers
                    else "None detected",
                    s_body_sm,
                ),
            ],
            [Paragraph("Camera Hardware EXIF", s_kv_k), Paragraph(_esc(exif_status), s_body_sm)],
            [
                Paragraph("Evidence Signals", s_kv_k),
                Paragraph(
                    "<br/>".join(f"&bull; {_esc(sig)}" for sig in evidence_signals) or "None flagged",
                    s_body_sm,
                ),
            ],
            [
                Paragraph("Container Anomalies", s_kv_k),
                Paragraph(
                    "<br/>".join(f"&bull; {_esc(item)}" for item in anomalies) or "None detected",
                    s_body_sm,
                ),
            ],
        ]
        meta_table = Table(meta_rows, colWidths=[40 * mm, usable_w - 40 * mm])
        meta_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), c_surface),
                    ("GRID", (0, 0), (-1, -1), 0.4, c_border_light),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(KeepTogether(_add_section_header("Container, Metadata & AI Signatures") + [meta_table]))

        # 8. Frame Risk Timeline Table
        max_tl_rows = 60
        tl_data: List[List[Any]] = [
            [
                Paragraph("FRAME", s_th),
                Paragraph("TIME", s_th),
                Paragraph("VISUAL", s_th),
                Paragraph("AUDIO", s_th),
                Paragraph("COMBINED", s_th),
                Paragraph("STATUS", s_th),
            ]
        ]
        tl_styles: List[Any] = [
            ("BACKGROUND", (0, 0), (-1, 0), c_navy),
            ("GRID", (0, 0), (-1, -1), 0.4, c_border_light),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ]
        visible_tl = [row for row in timeline if isinstance(row, dict)][:max_tl_rows]
        if visible_tl:
            for idx, row in enumerate(visible_tl, start=1):
                if idx % 2 == 0:
                    tl_styles.append(("BACKGROUND", (0, idx), (-1, idx), c_surface))
                c_risk = _safe_float(row.get("combined_risk"))
                ts_val = row.get("timestamp_sec")
                ts_str = f"{ts_val}s" if ts_val is not None and ts_val != "" else "—"
                c_color = (
                    _PALETTE["fake_fg"]
                    if c_risk is not None and c_risk >= 0.50
                    else (
                        _PALETTE["susp_fg"]
                        if c_risk is not None and c_risk >= 0.30
                        else _PALETTE["ink"]
                    )
                )
                tl_data.append(
                    [
                        Paragraph(_esc(row.get("frame_index"), "—"), s_mono),
                        Paragraph(_esc(ts_str, "—"), s_mono),
                        Paragraph(_format_pct(row.get("visual_risk")), s_mono),
                        Paragraph(_format_pct(row.get("audio_risk")), s_mono),
                        Paragraph(f"<font color='{c_color}'><b>{_format_pct(c_risk)}</b></font>", s_mono),
                        Paragraph(_esc(_timeline_status_label(row.get("status"))), s_body_sm),
                    ]
                )
            if len(timeline) > max_tl_rows:
                tl_data.append(
                    [Paragraph(f"Showing first {max_tl_rows} of {len(timeline)} frame entries.", s_body_sm), "", "", "", "", ""]
                )
                tl_styles.append(("SPAN", (0, len(tl_data) - 1), (-1, len(tl_data) - 1)))
        else:
            tl_data.append([Paragraph("No frame-level timeline samples recorded.", s_body_sm), "", "", "", "", ""])
            tl_styles.append(("SPAN", (0, 1), (-1, 1)))

        tl_table = Table(
            tl_data,
            colWidths=[18 * mm, 20 * mm, 22 * mm, 22 * mm, 24 * mm, usable_w - 106 * mm],
            repeatRows=1,
        )
        tl_table.setStyle(TableStyle(tl_styles))
        story.append(KeepTogether(_add_section_header("Frame Risk Timeline") + [tl_table]))

        # 9. Examiner Sign-Off Block
        story.append(Spacer(1, 6 * mm))
        sig_table = Table(
            [
                [
                    Paragraph(" ", s_body),
                    Paragraph(" ", s_body),
                    Paragraph(f"<font face='Courier' size='7.5'>{_esc(intake_id)}</font>", s_body),
                ],
                [
                    Paragraph("LEAD FORENSIC EXAMINER SIGNATURE / BADGE ID", s_sig_lbl),
                    Paragraph("REVIEW DATE (UTC)", s_sig_lbl),
                    Paragraph("CASE / INTAKE REFERENCE", s_sig_lbl),
                ],
            ],
            colWidths=[usable_w * 0.48, usable_w * 0.25, usable_w * 0.27],
            rowHeights=[8 * mm, 6 * mm],
        )
        sig_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), c_surface),
                    ("BOX", (0, 0), (-1, -1), 0.5, c_border),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.6, c_subtle),
                    ("VALIGN", (0, 0), (-1, 0), "BOTTOM"),
                    ("VALIGN", (0, 1), (-1, 1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 1), (-1, 1), 3),
                ]
            )
        )
        story.append(KeepTogether([sig_table]))

        doc.build(story, canvasmaker=_NumberedCanvas)
        return str(out)
    except Exception:
        return _save_pdf_canvas_fallback(report, out)

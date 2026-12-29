"""Unified offline-first forensic triage pipeline for VeriTrace DF."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .custody import create_custody_record
from .metadata import inspect_metadata
from .spectral import analyze_image_spectrum

VisualHook = Callable[[Path], Dict[str, Any]]
AudioHook = Callable[[Path], Dict[str, Any]]
XAIHook = Callable[[Path], Dict[str, Any]]

_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff", ".tif"}


class VeriTracePipeline:
    """Combines custody, metadata/AI-signature scan, spectral analysis, and AI hooks."""

    def __init__(
        self,
        visual_hook: Optional[VisualHook] = None,
        audio_hook: Optional[AudioHook] = None,
        xai_hook: Optional[XAIHook] = None,
    ) -> None:
        self.visual_hook = visual_hook
        self.audio_hook = audio_hook
        self.xai_hook = xai_hook

    def hooks_status(self) -> Dict[str, bool]:
        return {
            "visual": self.visual_hook is not None,
            "audio": self.audio_hook is not None,
            "xai": self.xai_hook is not None,
        }

    def _build_timeline_stub(self) -> List[Dict[str, Any]]:
        return [
            {
                "frame_index": idx,
                "timestamp_sec": round(idx * 0.5, 2),
                "visual_risk": 0.0,
                "audio_risk": 0.0,
                "combined_risk": 0.0,
                "status": "stub_no_weights_loaded",
            }
            for idx in range(5)
        ]

    def analyze(
        self,
        file_path: str | Path,
        operator: str = "system",
        notes: str = "",
    ) -> Dict[str, Any]:
        target = Path(file_path).expanduser().resolve()
        custody = create_custody_record(target, operator=operator, notes=notes)
        metadata = inspect_metadata(target)

        if target.suffix.lower() in _IMAGE_EXTENSIONS:
            spectral = analyze_image_spectrum(target).to_dict()
        else:
            spectral = {
                "source": str(target),
                "skipped": True,
                "reason": "Direct 2D FFT applies to image inputs; extract keyframes for video.",
            }

        visual_result = (
            self.visual_hook(target)
            if self.visual_hook is not None
            else {"loaded": False, "model": "visual_hook_stub", "risk_score": None}
        )
        audio_result = (
            self.audio_hook(target)
            if self.audio_hook is not None
            else {"loaded": False, "model": "clovaai/aasist_stub", "risk_score": None}
        )
        xai_result = (
            self.xai_hook(target)
            if self.xai_hook is not None
            else {"loaded": False, "method": "grad_cam_stub", "heatmap_path": None}
        )

        timeline = (
            visual_result.get("timeline")
            if isinstance(visual_result.get("timeline"), list)
            else self._build_timeline_stub()
        )

        # Combine neural scores + forensic provenance evidence (never downplay strong AI tags)
        model_scores = [
            float(s)
            for s in (visual_result.get("risk_score"), audio_result.get("risk_score"))
            if isinstance(s, (int, float))
        ]
        evidence_signals: List[str] = []
        base_risk: Optional[float] = (
            round(max(model_scores), 4) if model_scores else None
        )

        if metadata.ai_signatures:
            evidence_signals.append(f"Explicit AI metadata signature(s): {', '.join(metadata.ai_signatures)}")
            base_risk = max(base_risk or 0.0, 0.90)
        elif metadata.provenance_markers:
            evidence_signals.append(f"Provenance marker(s) detected: {', '.join(metadata.provenance_markers)}")
            if base_risk is not None and base_risk >= 0.25:
                base_risk = min(1.0, round(base_risk + 0.15, 4))

        if metadata.has_camera_exif is False and target.suffix.lower() in _IMAGE_EXTENSIONS:
            evidence_signals.append("No camera hardware EXIF tags found (common in AI images & social-media downloads).")

        overall_risk = round(float(base_risk), 4) if base_risk is not None else None
        if overall_risk is None:
            verdict = "TRIAGE_ONLY"
        elif overall_risk >= 0.50:
            verdict = "LIKELY_FAKE"
        elif overall_risk >= 0.30:
            verdict = "SUSPICIOUS"
        else:
            verdict = "LIKELY_REAL"

        return {
            "service": "veritrace-df",
            "mode": "offline-first-multi-ai",
            "custody": custody.to_dict(),
            "metadata": metadata.to_dict(),
            "spectral": spectral,
            "hooks": self.hooks_status(),
            "models": {
                "visual": visual_result,
                "audio": audio_result,
                "xai": xai_result,
            },
            "timeline": timeline,
            "summary": {
                "overall_risk": overall_risk,
                "verdict": verdict,
                "evidence_signals": evidence_signals,
                "anomaly_count": len(metadata.anomalies),
                "ai_signature_count": len(metadata.ai_signatures),
                "status": "model_scored" if overall_risk is not None else "triage_only",
            },
        }

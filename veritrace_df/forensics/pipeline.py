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

_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff"}


class VeriTracePipeline:
    """Combines custody, metadata, spectral analysis, and pluggable model hooks.

    Supported pluggable hooks (all optional for offline-first operation):
    - ``visual_hook``: e.g. SelfBlendedImages / DeepfakeBench / dfdc_deepfake_challenge
    - ``audio_hook``: e.g. clovaai/aasist (AASIST-L)
    - ``xai_hook``: e.g. Grad-CAM heatmap generator
    """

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
        """Return whether each optional inference hook is loaded."""
        return {
            "visual": self.visual_hook is not None,
            "audio": self.audio_hook is not None,
            "xai": self.xai_hook is not None,
        }

    def _build_timeline_stub(self) -> List[Dict[str, Any]]:
        """Return a deterministic offline timeline stub when weights aren't loaded."""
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
        """Run the full triage pipeline on a single media file."""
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

        risk_scores = [
            s
            for s in (visual_result.get("risk_score"), audio_result.get("risk_score"))
            if isinstance(s, (int, float))
        ]
        overall_risk = round(sum(risk_scores) / len(risk_scores), 4) if risk_scores else None

        return {
            "service": "veritrace-df",
            "mode": "offline-first",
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
                "anomaly_count": len(metadata.anomalies),
                "status": "model_scored" if overall_risk is not None else "triage_only",
            },
        }

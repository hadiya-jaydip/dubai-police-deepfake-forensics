"""Unified offline-first forensic triage pipeline for VeriTrace DF."""

from __future__ import annotations

import copy
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .custody import create_custody_record
from .metadata import inspect_metadata
from .spectral import analyze_image_spectrum

VisualHook = Callable[[Path], Dict[str, Any]]
AudioHook = Callable[[Path], Dict[str, Any]]
XAIHook = Callable[[Path], Dict[str, Any]]

_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff", ".tif"}
_PIPELINE_MODE = "offline-first-multi-ai"
_CACHE_MAX_SIZE = 32
_CACHE_LOCK = threading.Lock()
_RESULT_CACHE: "OrderedDict[Tuple[str, str], Dict[str, Any]]" = OrderedDict()
_UNCACHEABLE_ENGINE_MODES = {"error_file_not_found", "neural_error", "video_decode_error"}


def clear_result_cache() -> None:
    """Clear the in-memory SHA-256 analysis result cache."""
    with _CACHE_LOCK:
        _RESULT_CACHE.clear()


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

    def _cache_mode_key(self) -> str:
        return (
            f"{_PIPELINE_MODE}"
            f":v{int(self.visual_hook is not None)}"
            f"a{int(self.audio_hook is not None)}"
            f"x{int(self.xai_hook is not None)}"
        )

    def analyze(
        self,
        file_path: str | Path,
        operator: str = "system",
        notes: str = "",
        use_cache: bool = True,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        target = Path(file_path).expanduser().resolve()
        custody = create_custody_record(target, operator=operator, notes=notes)
        cache_key = (custody.sha256, self._cache_mode_key())

        if use_cache:
            with _CACHE_LOCK:
                cached = _RESULT_CACHE.get(cache_key)
                if cached is not None:
                    _RESULT_CACHE.move_to_end(cache_key)
                    hit = copy.deepcopy(cached)
            if cached is not None:
                hit["custody"] = custody.to_dict()
                if isinstance(hit.get("spectral"), dict) and "source" in hit["spectral"]:
                    hit["spectral"]["source"] = str(target)
                hit_summary = hit.setdefault("summary", {})
                hit_summary["cache_hit"] = True
                hit_summary["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
                return hit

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

        elif metadata.has_camera_exif is True and not metadata.ai_signatures and base_risk is not None and base_risk < 0.85:
            base_risk = max(0.02, round(base_risk - 0.08, 4))
            evidence_signals.append("Authentic camera hardware EXIF detected (reduced false-positive risk).")

        overall_risk = round(float(base_risk), 4) if base_risk is not None else None
        if overall_risk is None:
            verdict = "TRIAGE_ONLY"
        elif overall_risk >= 0.72:
            verdict = "LIKELY_FAKE"
        elif overall_risk >= 0.45:
            verdict = "SUSPICIOUS"
        else:
            verdict = "LIKELY_REAL"

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        result: Dict[str, Any] = {
            "service": "veritrace-df",
            "mode": _PIPELINE_MODE,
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
                "elapsed_ms": elapsed_ms,
                "cache_hit": False,
            },
        }

        should_cache = (
            use_cache
            and not (isinstance(spectral, dict) and spectral.get("error"))
            and visual_result.get("engine_mode") not in _UNCACHEABLE_ENGINE_MODES
            and audio_result.get("engine_mode") not in _UNCACHEABLE_ENGINE_MODES
        )
        if should_cache:
            snapshot = copy.deepcopy(result)
            with _CACHE_LOCK:
                _RESULT_CACHE[cache_key] = snapshot
                _RESULT_CACHE.move_to_end(cache_key)
                while len(_RESULT_CACHE) > _CACHE_MAX_SIZE:
                    _RESULT_CACHE.popitem(last=False)

        return result

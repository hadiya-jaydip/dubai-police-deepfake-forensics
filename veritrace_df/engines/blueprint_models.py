"""Phase 1 blueprint model registry and lazy-loading adapters for VeriTrace DF.

Models covered (audited against Hugging Face source files):
1. ``faisalishfaq2005/deepfake-detection-efficientnet-vit`` (MIT, 82.4 MB
   ``model.safetensors``) — CPU-usable real PyTorch inference (batch-capable).
2. ``Bombek1/ai-image-detector-siglip-dinov2`` (MIT, 2.11 GB
   ``pytorch_model.pt``) — GPU-preferred lazy adapter (never auto-downloads).
3. ``Reju983/ai-generated-image-detector`` (Apache-2.0, **code-only repo; no
   pretrained weights published on HF**) — delegates to
   ``veritrace_df.forensics.spectral`` FFT analysis unless a local checkpoint
   path is explicitly supplied.
4. ``Speech-Arena-2025/DF_Arena_500M_V_1`` (``license: other`` — Non-Commercial
   for original contributions per ``LICENSE.txt``; 1.75 GB ``pytorch_model.bin``,
   ``id2label: {0: 'spoof', 1: 'bonafide'}``) — GPU-preferred lazy adapter
   (never auto-downloads).

No heavy weights are downloaded on import or at call time unless the caller
explicitly passes ``allow_download=True`` on the lightweight EfficientNet-ViT
adapter.
"""

from __future__ import annotations

import importlib.util
import math
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from veritrace_df.forensics.spectral import analyze_image_spectrum

# ---------------------------------------------------------------------------
# Blueprint model catalog (audited metadata from HF Hub)
# ---------------------------------------------------------------------------

EFFICIENTNET_VIT_ID = "faisalishfaq2005/deepfake-detection-efficientnet-vit"
SIGLIP_DINOV2_ID = "Bombek1/ai-image-detector-siglip-dinov2"
REJU_FREQ_ID = "Reju983/ai-generated-image-detector"
DF_ARENA_ID = "Speech-Arena-2025/DF_Arena_500M_V_1"

_BLUEPRINT_SPECS: List[Dict[str, Any]] = [
    {
        "id": EFFICIENTNET_VIT_ID,
        "key": "efficientnet_vit",
        "modality": "image_video_face",
        "license": "MIT",
        "commercial_use": True,
        "repo_size_mb": 84.40,
        "weights_filename": "model.safetensors",
        "weights_size_mb": 82.44,
        "weights_present_on_hf": True,
        "recommended_device": "cpu_ok",
        "required_packages": ["torch", "torchvision", "safetensors", "PIL"],
        "optional_packages": ["mtcnn"],
        "id2label": {0: "real", 1: "fake"},
        "notes": (
            "ImprovedEfficientViT (EfficientNet-B0 + 6-layer ViT, 20.03M params). "
            "Upstream inference.py uses MTCNN face crops and Normalize([0.5], [0.5]) "
            "at 224x224; this adapter loads efficientnet_b0(weights=None) so "
            "model.safetensors runs 100% offline with strict=True."
        ),
    },
    {
        "id": SIGLIP_DINOV2_ID,
        "key": "siglip_dinov2",
        "modality": "image",
        "license": "MIT",
        "commercial_use": True,
        "repo_size_mb": 2105.50,
        "weights_filename": "pytorch_model.pt",
        "weights_size_mb": 2105.48,
        "weights_present_on_hf": True,
        "recommended_device": "gpu_worker",
        "required_packages": ["torch", "torchvision", "transformers", "timm", "peft", "PIL"],
        "id2label": {0: "real", 1: "ai-generated"},
        "notes": (
            "SigLIP2-SO400M + DINOv2-Large LoRA ensemble (~740M params, bfloat16 SigLIP). "
            "Upstream model.py also fetches base backbones google/siglip2-so400m-patch14-384 "
            "and vit_large_patch14_dinov2.lvd142m unless pre-cached. Requires `peft`."
        ),
    },
    {
        "id": REJU_FREQ_ID,
        "key": "frequency_physics",
        "modality": "image",
        "license": "Apache-2.0",
        "commercial_use": True,
        "repo_size_mb": 0.08,
        "weights_filename": "model_state_dict.pt",
        "weights_size_mb": 0.0,
        "weights_present_on_hf": False,
        "recommended_device": "cpu_ok",
        "required_packages": ["numpy", "PIL"],
        "full_model_packages": ["torch", "torchvision", "transformers"],
        "id2label": {0: "real", 1: "ai_generated"},
        "notes": (
            "Code-only HF repository (no model_state_dict.pt published). Upstream "
            "inference.py warns and falls back to random initialization if weights "
            "are missing. When no local checkpoint_path is supplied, this adapter "
            "delegates to veritrace_df.forensics.spectral 2D FFT analysis."
        ),
    },
    {
        "id": DF_ARENA_ID,
        "key": "df_arena_500m",
        "modality": "audio",
        "license": "other (Non-Commercial for original contributions)",
        "commercial_use": False,
        "repo_size_mb": 1745.06,
        "weights_filename": "pytorch_model.bin",
        "weights_size_mb": 1745.03,
        "weights_present_on_hf": True,
        "recommended_device": "gpu_worker",
        "required_packages": ["torch", "transformers", "einops", "numpy"],
        "id2label": {0: "spoof", 1: "bonafide"},
        "notes": (
            "Non-commercial license (LICENSE.txt Section 2/3 requires separate "
            "commercial agreement from Idiap). Requires `einops` for conformer.py "
            "and config JSON for facebook/wav2vec2-xls-r-300m. Upstream backbone.py "
            "calls x.unsqueeze(0), expecting a 1D (64600,) waveform tensor."
        ),
    },
]

_EFFNET_CACHE: Dict[str, Any] = {"model": None, "device": None, "weights_path": None, "error": None}
_SIGLIP_CACHE: Dict[str, Any] = {"detector": None, "model_path": None, "error": None}
_DF_ARENA_CACHE: Dict[str, Any] = {"model": None, "device": None, "model_path": None, "error": None}
_LOAD_LOCK = threading.Lock()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _pkg_available(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def _missing_packages(pkgs: Sequence[str]) -> List[str]:
    return [p for p in pkgs if not _pkg_available(p)]


def _check_hf_cache_file(repo_id: str, filename: str) -> Optional[str]:
    """Return local cached path for repo_id/filename without hitting the network."""
    if not _pkg_available("huggingface_hub"):
        return None
    try:
        from huggingface_hub import try_to_load_from_cache

        res = try_to_load_from_cache(repo_id=repo_id, filename=filename)
        if isinstance(res, str) and Path(res).is_file():
            return res
    except Exception:
        return None
    return None


def _cuda_available() -> bool:
    if not _pkg_available("torch"):
        return False
    try:
        import torch

        return bool(torch.cuda.is_available())
    except Exception:
        return False


def _select_device(requested: Optional[str] = None) -> str:
    if requested:
        return requested
    return "cuda" if _cuda_available() else "cpu"


def _coerce_pil_rgb(item: Any) -> Any:
    """Convert a PIL Image, path (str/Path), or numpy HWC array to RGB PIL Image."""
    from PIL import Image

    if isinstance(item, Image.Image):
        return item if item.mode == "RGB" else item.convert("RGB")
    if isinstance(item, (str, Path)):
        with Image.open(item) as img:
            return img.convert("RGB").copy()
    # numpy ndarray support
    if hasattr(item, "shape") and hasattr(item, "dtype"):
        import numpy as np

        arr = np.asarray(item)
        if arr.ndim == 2:
            return Image.fromarray(arr).convert("RGB")
        if arr.ndim == 3 and arr.shape[2] in (3, 4):
            return Image.fromarray(arr).convert("RGB")
    raise TypeError(f"Unsupported image input type: {type(item).__name__}")


def _estimate_radial_slope(radial_profile: List[float]) -> Dict[str, Any]:
    """Estimate log-log spectral slope from a radial FFT profile (heuristic only)."""
    if len(radial_profile) < 4:
        return {"log_log_slope": None, "r2": None}
    try:
        import numpy as np

        # Skip DC bin (index 0) and any non-positive bins
        xs: List[float] = []
        ys: List[float] = []
        for idx in range(1, len(radial_profile)):
            val = float(radial_profile[idx])
            if val > 0.0:
                xs.append(math.log(float(idx) / float(len(radial_profile))))
                ys.append(math.log(val))
        if len(xs) < 3:
            return {"log_log_slope": None, "r2": None}
        x_arr = np.asarray(xs, dtype=np.float64)
        y_arr = np.asarray(ys, dtype=np.float64)
        slope, intercept = np.polyfit(x_arr, y_arr, 1)
        y_hat = slope * x_arr + intercept
        ss_res = float(np.sum((y_arr - y_hat) ** 2))
        ss_tot = float(np.sum((y_arr - np.mean(y_arr)) ** 2)) or 1.0
        r2 = 1.0 - (ss_res / ss_tot)
        return {
            "log_log_slope": round(float(slope), 4),
            "r2": round(max(0.0, min(1.0, float(r2))), 4),
            "residual_std": round(float(np.std(y_arr - y_hat)), 4),
            "residual_max": round(float(np.max(np.abs(y_arr - y_hat))), 4),
        }
    except Exception:
        return {"log_log_slope": None, "r2": None}


def _resample_linear_1d(samples: Any, orig_sr: int, target_sr: int) -> Any:
    import numpy as np

    arr = np.asarray(samples, dtype=np.float32).reshape(-1)
    if orig_sr == target_sr or arr.size == 0:
        return arr
    duration = arr.size / float(orig_sr)
    target_len = max(1, int(round(duration * target_sr)))
    x_old = np.linspace(0.0, 1.0, num=arr.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
    return np.interp(x_new, x_old, arr).astype(np.float32)


def _pad_or_trim_repeat(samples: Any, target_len: int = 64_600) -> Any:
    """Match Speech-Arena AntispoofingFeatureExtractor.pad (repeat-tile to 64,600)."""
    import numpy as np

    arr = np.asarray(samples, dtype=np.float32).reshape(-1)
    if arr.size == 0:
        return np.zeros(target_len, dtype=np.float32)
    if arr.size >= target_len:
        return arr[:target_len]
    reps = int(target_len // arr.size) + 1
    return np.tile(arr, reps)[:target_len].astype(np.float32)


def _load_audio_input(wav_path_or_array: Any, sr: int = 16_000, target_sr: int = 16_000) -> Tuple[Any, int]:
    """Load mono float32 waveform at target_sr from path or array without librosa."""
    import numpy as np

    if isinstance(wav_path_or_array, (str, Path)):
        target = Path(wav_path_or_array).expanduser().resolve()
        if not target.is_file():
            raise FileNotFoundError(f"Audio file not found: {target}")
        if _pkg_available("soundfile"):
            import soundfile as sf

            data, orig_sr = sf.read(str(target), dtype="float32", always_2d=True)
            mono = data.mean(axis=1)
            return _resample_linear_1d(mono, int(orig_sr), target_sr), target_sr
        if target.suffix.lower() == ".wav":
            import wave

            with wave.open(str(target), "rb") as wf:
                ch = wf.getnchannels()
                sw = wf.getsampwidth()
                orig_sr = wf.getframerate()
                raw = wf.readframes(wf.getnframes())
            if sw == 2:
                arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            elif sw == 1:
                arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
            elif sw == 4:
                arr = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
            else:
                raise ValueError(f"Unsupported WAV sample width: {sw} bytes")
            if ch > 1:
                usable = (arr.size // ch) * ch
                arr = arr[:usable].reshape(-1, ch).mean(axis=1)
            return _resample_linear_1d(arr, int(orig_sr), target_sr), target_sr
        if _pkg_available("torchaudio"):
            import torchaudio

            wav, orig_sr = torchaudio.load(str(target))
            mono = wav.mean(dim=0).numpy().astype(np.float32)
            return _resample_linear_1d(mono, int(orig_sr), target_sr), target_sr
        raise RuntimeError(f"Cannot decode audio format '{target.suffix}'; install soundfile.")

    arr = np.asarray(wav_path_or_array, dtype=np.float32)
    if arr.ndim == 2:
        # Handle (channels, time) or (time, channels)
        mono = arr.mean(axis=0) if arr.shape[0] <= 8 and arr.shape[0] < arr.shape[1] else arr.mean(axis=1)
    else:
        mono = arr.reshape(-1)
    return _resample_linear_1d(mono, int(sr), target_sr), target_sr


# ---------------------------------------------------------------------------
# Public API 1: Blueprint status
# ---------------------------------------------------------------------------


def get_blueprint_status() -> Dict[str, Any]:
    """Return Phase 1 blueprint metadata, cache presence, and device guidance.

    Never downloads weights or hits the network.
    """
    cuda_ok = _cuda_available()
    models_out: List[Dict[str, Any]] = []
    for spec in _BLUEPRINT_SPECS:
        weights_file = spec["weights_filename"]
        cached_path = (
            _check_hf_cache_file(spec["id"], weights_file)
            if spec["weights_present_on_hf"]
            else None
        )
        missing = _missing_packages(spec["required_packages"])
        models_out.append(
            {
                "id": spec["id"],
                "key": spec["key"],
                "modality": spec["modality"],
                "license": spec["license"],
                "commercial_use": spec["commercial_use"],
                "repo_size_mb": spec["repo_size_mb"],
                "weights_filename": weights_file,
                "weights_size_mb": spec["weights_size_mb"],
                "weights_present_on_hf": spec["weights_present_on_hf"],
                "cached_locally": cached_path is not None,
                "recommended_device": spec["recommended_device"],
                "missing_packages": missing,
                "ready_local": bool(
                    (cached_path is not None or not spec["weights_present_on_hf"])
                    and len(missing) == 0
                ),
                "id2label": spec["id2label"],
                "notes": spec["notes"],
            }
        )

    return {
        "phase": "phase1_blueprint",
        "cuda_available": cuda_ok,
        "runtime_device": "cuda" if cuda_ok else "cpu",
        "models": models_out,
        "summary": {
            "total_models": len(models_out),
            "weights_present_on_hf": sum(1 for m in models_out if m["weights_present_on_hf"]),
            "cached_locally": sum(1 for m in models_out if m["cached_locally"]),
            "cpu_ok_models": [m["id"] for m in models_out if m["recommended_device"] == "cpu_ok"],
            "gpu_worker_models": [m["id"] for m in models_out if m["recommended_device"] == "gpu_worker"],
        },
    }


# ---------------------------------------------------------------------------
# Public API 2: EfficientNet-B0 + ViT (82.4 MB, MIT, CPU-OK, real inference)
# ---------------------------------------------------------------------------


def _build_improved_efficient_vit(embed_dim: int = 384, depth: int = 6, num_heads: int = 4) -> Any:
    """Instantiate ImprovedEfficientViT matching upstream model.py (offline safe)."""
    import torch
    import torch.nn as nn
    import torchvision

    class ImprovedEfficientBackbone(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            # weights=None avoids any IMAGENET1K_V1 download; safetensors supplies all weights
            self.efficientnet = torchvision.models.efficientnet_b0(weights=None)
            self.features = self.efficientnet.features

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.features(x)

    class ImprovedPatchEmbedding(nn.Module):
        def __init__(self, in_channels: int = 1280, dim: int = 384) -> None:
            super().__init__()
            self.proj = nn.Linear(in_channels, dim)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.proj(x.flatten(2).transpose(1, 2))

    class ImprovedViTBlock(nn.Module):
        def __init__(self, dim: int = 384, heads: int = 4, mlp_ratio: int = 4) -> None:
            super().__init__()
            self.norm1 = nn.LayerNorm(dim)
            self.attn = nn.MultiheadAttention(dim, heads, batch_first=True)
            self.norm2 = nn.LayerNorm(dim)
            self.mlp = nn.Sequential(
                nn.Linear(dim, dim * mlp_ratio),
                nn.GELU(),
                nn.Linear(dim * mlp_ratio, dim),
            )
            self.dropout = nn.Dropout(0.2)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            x = x + self.dropout(self.attn(self.norm1(x), self.norm1(x), self.norm1(x))[0])
            x = x + self.dropout(self.mlp(self.norm2(x)))
            return x

    class ImprovedEfficientViT(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.backbone = ImprovedEfficientBackbone()
            self.patch_embed = ImprovedPatchEmbedding(in_channels=1280, dim=embed_dim)
            self.cls_token = nn.Parameter(torch.randn(1, 1, embed_dim))
            self.register_buffer("pos_embed", self._get_sinusoidal_encoding(50, embed_dim))
            self.patch_dropout = nn.Dropout(0.2)
            self.pos_dropout = nn.Dropout(0.2)
            self.blocks = nn.ModuleList([ImprovedViTBlock(embed_dim, num_heads) for _ in range(depth)])
            self.head = nn.Sequential(
                nn.LayerNorm(embed_dim),
                nn.Linear(embed_dim, 128),
                nn.GELU(),
                nn.Dropout(0.3),
                nn.Linear(128, 1),
            )
            nn.init.trunc_normal_(self.cls_token, std=0.02)

        @staticmethod
        def _get_sinusoidal_encoding(seq_len: int, dim: int) -> torch.Tensor:
            pe = torch.zeros(seq_len, dim)
            position = torch.arange(0, seq_len, dtype=torch.float).unsqueeze(1)
            div_term = torch.exp(torch.arange(0, dim, 2).float() * (-math.log(10000.0) / dim))
            pe[:, 0::2] = torch.sin(position * div_term)
            pe[:, 1::2] = torch.cos(position * div_term)
            return pe.unsqueeze(0)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            features = self.backbone(x)
            tokens = self.patch_dropout(self.patch_embed(features))
            cls_tokens = self.cls_token.expand(tokens.shape[0], -1, -1)
            seq = torch.cat((cls_tokens, tokens), dim=1)
            seq = self.pos_dropout(seq + self.pos_embed[:, : seq.size(1), :])
            for block in self.blocks:
                seq = block(seq)
            return self.head(seq[:, 0])

    return ImprovedEfficientViT()


def _load_efficientnet_vit(allow_download: bool = False, device: Optional[str] = None) -> Tuple[Optional[Any], str, Optional[str]]:
    target_device = _select_device(device)
    if _EFFNET_CACHE["model"] is not None and _EFFNET_CACHE["device"] == target_device:
        return _EFFNET_CACHE["model"], target_device, None

    with _LOAD_LOCK:
        if _EFFNET_CACHE["model"] is not None and _EFFNET_CACHE["device"] == target_device:
            return _EFFNET_CACHE["model"], target_device, None

        missing = _missing_packages(["torch", "torchvision", "safetensors", "PIL"])
        if missing:
            err = f"Missing packages: {', '.join(missing)}"
            _EFFNET_CACHE["error"] = err
            return None, target_device, err

        weights_path = _check_hf_cache_file(EFFICIENTNET_VIT_ID, "model.safetensors")
        if weights_path is None:
            if not allow_download:
                err = f"{EFFICIENTNET_VIT_ID} weights (model.safetensors, 82.4 MB) not found in local HF cache."
                _EFFNET_CACHE["error"] = err
                return None, target_device, err
            try:
                from huggingface_hub import hf_hub_download

                weights_path = hf_hub_download(repo_id=EFFICIENTNET_VIT_ID, filename="model.safetensors")
            except Exception as exc:
                err = f"Failed to download model.safetensors: {exc}"
                _EFFNET_CACHE["error"] = err
                return None, target_device, err

        try:
            import torch
            from safetensors.torch import load_file

            if target_device == "cpu":
                torch.set_num_threads(min(4, max(1, os.cpu_count() or 4)))
            model = _build_improved_efficient_vit()
            state_dict = load_file(weights_path, device="cpu")
            model.load_state_dict(state_dict, strict=True)
            model.to(target_device)
            model.eval()
            _EFFNET_CACHE.update(
                {"model": model, "device": target_device, "weights_path": weights_path, "error": None}
            )
            return model, target_device, None
        except Exception as exc:
            err = f"Failed to load ImprovedEfficientViT: {exc}"
            _EFFNET_CACHE["error"] = err
            return None, target_device, err


def score_efficientnet_vit_batch(
    images: list,
    *,
    batch_size: int = 16,
    threshold: float = 0.5,
    device: Optional[str] = None,
    allow_download: bool = False,
) -> Dict[str, Any]:
    """Run batch PyTorch inference using ``faisalishfaq2005/deepfake-detection-efficientnet-vit``.

    Parameters
    ----------
    images:
        List of PIL Images, file paths (``str``/``Path``), or HWC numpy arrays.
    batch_size:
        Mini-batch size for forward passes (default 16).
    threshold:
        Sigmoid probability threshold for ``FAKE`` label (default 0.5).
    device:
        Optional explicit device (``"cuda"`` / ``"cpu"``). Auto-selects CUDA if available.
    allow_download:
        If ``False`` (default), loads strictly from local HF cache.
    """
    t0 = time.perf_counter()
    if not images:
        return {
            "model": EFFICIENTNET_VIT_ID,
            "license": "MIT",
            "loaded": False,
            "device": _select_device(device),
            "engine_mode": "empty_input",
            "batch_size": 0,
            "items": [],
            "risk_score": None,
            "mean_risk_score": None,
            "max_risk_score": None,
            "latency_ms": 0.0,
            "per_image_ms": 0.0,
        }

    model, target_device, err = _load_efficientnet_vit(allow_download=allow_download, device=device)
    if model is None:
        return {
            "model": EFFICIENTNET_VIT_ID,
            "license": "MIT",
            "loaded": False,
            "device": target_device,
            "engine_mode": "unavailable",
            "error": err,
            "batch_size": len(images),
            "items": [],
            "risk_score": None,
            "mean_risk_score": None,
            "max_risk_score": None,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "per_image_ms": 0.0,
        }

    import torch
    from torchvision import transforms

    # Exact preprocessing from upstream inference.py
    preprocess = transforms.Compose(
        [
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5]),
        ]
    )

    items: List[Optional[Dict[str, Any]]] = [None] * len(images)
    valid_indices: List[int] = []
    tensors: List[Any] = []
    for idx, img_in in enumerate(images):
        try:
            pil = _coerce_pil_rgb(img_in)
            tensors.append(preprocess(pil))
            valid_indices.append(idx)
        except Exception as exc:
            items[idx] = {
                "index": idx,
                "logit": None,
                "probability_fake": None,
                "probability_real": None,
                "label": "ERROR",
                "error": str(exc),
            }

    step = max(1, int(batch_size))
    probs_fake: List[float] = []
    t_infer = time.perf_counter()
    with torch.inference_mode():
        for start in range(0, len(tensors), step):
            chunk = torch.stack(tensors[start : start + step]).to(target_device)
            logits = model(chunk).squeeze(-1)
            probs = torch.sigmoid(logits).detach().cpu().tolist()
            logits_list = logits.detach().cpu().tolist()
            if isinstance(probs, float):
                probs = [probs]
                logits_list = [logits_list]
            for offset, (lg, pr) in enumerate(zip(logits_list, probs)):
                orig_idx = valid_indices[start + offset]
                p_fake = float(pr)
                probs_fake.append(p_fake)
                items[orig_idx] = {
                    "index": orig_idx,
                    "logit": round(float(lg), 4),
                    "probability_fake": round(p_fake, 4),
                    "probability_real": round(1.0 - p_fake, 4),
                    "label": "FAKE" if p_fake >= threshold else "REAL",
                    "error": None,
                }

    infer_ms = (time.perf_counter() - t_infer) * 1000.0
    total_ms = (time.perf_counter() - t0) * 1000.0
    mean_risk = round(sum(probs_fake) / len(probs_fake), 4) if probs_fake else None
    max_risk = round(max(probs_fake), 4) if probs_fake else None

    return {
        "model": EFFICIENTNET_VIT_ID,
        "license": "MIT",
        "loaded": True,
        "device": target_device,
        "engine_mode": "pytorch_batch_live",
        "batch_size": len(images),
        "valid_count": len(probs_fake),
        "items": [it for it in items if it is not None],
        "risk_score": mean_risk,
        "mean_risk_score": mean_risk,
        "max_risk_score": max_risk,
        "latency_ms": round(total_ms, 2),
        "inference_ms": round(infer_ms, 2),
        "per_image_ms": round(total_ms / max(1, len(images)), 2),
        "preprocessing": "Resize(224,224) + ToTensor + Normalize([0.5,0.5,0.5],[0.5,0.5,0.5])",
        "note": (
            "Trained on FaceForensics++/Celeb-DF MTCNN face crops (790 real / 790 fake videos). "
            "Full-frame non-face photos are out-of-distribution for these weights."
        ),
    }


# ---------------------------------------------------------------------------
# Public API 3: SigLIP2 + DINOv2 (2.11 GB, MIT, GPU-worker lazy adapter)
# ---------------------------------------------------------------------------


def score_siglip_dinov2(
    image: Any,
    *,
    model_path: Optional[Union[str, Path]] = None,
    device: Optional[str] = None,
) -> Dict[str, Any]:
    """Lazy GPU-preferred adapter for ``Bombek1/ai-image-detector-siglip-dinov2``.

    Never auto-downloads the 2.11 GB checkpoint or base backbones. Reports
    ``loaded: False`` gracefully when weights or required packages (e.g. ``peft``)
    are absent.
    """
    t0 = time.perf_counter()
    target_device = _select_device(device)
    missing = _missing_packages(["torch", "torchvision", "transformers", "timm", "peft", "PIL"])

    resolved_path: Optional[str] = None
    if model_path is not None:
        candidate = Path(model_path).expanduser().resolve()
        if candidate.is_file():
            resolved_path = str(candidate)
    if resolved_path is None:
        resolved_path = _check_hf_cache_file(SIGLIP_DINOV2_ID, "pytorch_model.pt")

    if resolved_path is None or missing:
        reasons: List[str] = []
        if resolved_path is None:
            reasons.append("pytorch_model.pt (2.11 GB) not downloaded to local cache")
        if missing:
            reasons.append(f"missing packages: {', '.join(missing)}")
        return {
            "model": SIGLIP_DINOV2_ID,
            "license": "MIT",
            "loaded": False,
            "engine_mode": "unavailable_gpu_worker_required" if target_device == "cpu" else "unavailable",
            "device": target_device,
            "recommended_device": "gpu_worker",
            "cached_locally": resolved_path is not None,
            "missing_packages": missing,
            "risk_score": None,
            "label": "UNAVAILABLE",
            "note": "; ".join(reasons),
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    # Check upstream model.py availability in local cache (never downloads)
    model_py_path = _check_hf_cache_file(SIGLIP_DINOV2_ID, "model.py")
    if model_py_path is None and model_path is not None:
        sibling = Path(resolved_path).parent / "model.py"
        if sibling.is_file():
            model_py_path = str(sibling)
    if model_py_path is None:
        return {
            "model": SIGLIP_DINOV2_ID,
            "license": "MIT",
            "loaded": False,
            "engine_mode": "unavailable_missing_model_py",
            "device": target_device,
            "recommended_device": "gpu_worker",
            "cached_locally": True,
            "missing_packages": missing,
            "risk_score": None,
            "label": "UNAVAILABLE",
            "note": "pytorch_model.pt found, but upstream model.py is missing from local cache.",
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    try:
        with _LOAD_LOCK:
            if _SIGLIP_CACHE["detector"] is None or _SIGLIP_CACHE["model_path"] != resolved_path:
                spec = importlib.util.spec_from_file_location("bombek_siglip_dinov2_model", model_py_path)
                if spec is None or spec.loader is None:
                    raise RuntimeError("Could not create import spec for model.py")
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                detector = mod.AIImageDetector(model_path=resolved_path, device=target_device)
                _SIGLIP_CACHE.update({"detector": detector, "model_path": resolved_path, "error": None})
        pil = _coerce_pil_rgb(image)
        res = _SIGLIP_CACHE["detector"].predict(pil)
        prob_ai = float(res["probability"])
        return {
            "model": SIGLIP_DINOV2_ID,
            "license": "MIT",
            "loaded": True,
            "engine_mode": "siglip_dinov2_live",
            "device": target_device,
            "recommended_device": "gpu_worker",
            "cached_locally": True,
            "risk_score": round(prob_ai, 4),
            "real_score": round(1.0 - prob_ai, 4),
            "label": "AI-GENERATED" if prob_ai >= 0.5 else "REAL",
            "confidence": round(float(res.get("confidence", max(prob_ai, 1.0 - prob_ai))), 4),
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
    except Exception as exc:
        _SIGLIP_CACHE["error"] = str(exc)
        return {
            "model": SIGLIP_DINOV2_ID,
            "license": "MIT",
            "loaded": False,
            "engine_mode": "load_error",
            "device": target_device,
            "recommended_device": "gpu_worker",
            "cached_locally": True,
            "risk_score": None,
            "label": "ERROR",
            "error": str(exc),
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }


# ---------------------------------------------------------------------------
# Public API 4: Frequency physics (Reju983 code-only repo -> spectral FFT)
# ---------------------------------------------------------------------------


def score_frequency_physics(
    image_path_or_pil: Any,
    *,
    checkpoint_path: Optional[Union[str, Path]] = None,
    high_freq_cutoff: float = 0.5,
    radial_bins: int = 32,
) -> Dict[str, Any]:
    """Document ``Reju983/ai-generated-image-detector`` and run FFT spectral analysis.

    Because the Hugging Face repo publishes **no pretrained weights** (only
    ``detector_config.json``, ``inference.py``, and ``train.py``), calling this
    function without a valid local ``checkpoint_path`` delegates to
    ``veritrace_df.forensics.spectral.analyze_image_spectrum()`` and returns
    signal-level FFT physics telemetry (no random neural weights).
    """
    t0 = time.perf_counter()
    ckpt_exists = bool(checkpoint_path and Path(checkpoint_path).expanduser().is_file())

    def _run_spectral(src_path: Path) -> Dict[str, Any]:
        spec_report = analyze_image_spectrum(
            src_path,
            high_freq_cutoff=high_freq_cutoff,
            radial_bins=radial_bins,
        )
        data = spec_report.to_dict()
        slope_info = _estimate_radial_slope(data.get("radial_profile", []))
        return {
            "model": REJU_FREQ_ID,
            "license": "Apache-2.0",
            "weights_present_on_hf": False,
            "checkpoint_supplied": ckpt_exists,
            "loaded": True,
            "engine_mode": (
                "spectral_fft_fallback_local_ckpt_unwired"
                if ckpt_exists
                else "spectral_fft_physics_delegate"
            ),
            "risk_score": None,
            "high_freq_energy_ratio": round(float(data.get("high_freq_energy_ratio", 0.0)), 4),
            "mean_log_magnitude": round(float(data.get("mean_log_magnitude", 0.0)), 4),
            "std_log_magnitude": round(float(data.get("std_log_magnitude", 0.0)), 4),
            "shape": data.get("shape", []),
            "radial_profile": data.get("radial_profile", []),
            "spectrum_plot_data_url": data.get("spectrum_plot_data_url"),
            "power_law_1f_estimate": slope_info,
            "error": data.get("error"),
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "note": (
                "Reju983/ai-generated-image-detector has NO pretrained weights on HF "
                "(only code/config). Delegated to veritrace_df.forensics.spectral 2D FFT "
                "analysis instead of running randomly initialized SwinV2 weights."
            ),
        }

    try:
        if isinstance(image_path_or_pil, (str, Path)):
            return _run_spectral(Path(image_path_or_pil))
        pil = _coerce_pil_rgb(image_path_or_pil)
        with tempfile.TemporaryDirectory(prefix="vt_fft_") as tmp_dir:
            tmp_png = Path(tmp_dir) / "frame.png"
            pil.save(tmp_png, format="PNG")
            return _run_spectral(tmp_png)
    except Exception as exc:
        return {
            "model": REJU_FREQ_ID,
            "license": "Apache-2.0",
            "weights_present_on_hf": False,
            "checkpoint_supplied": ckpt_exists,
            "loaded": False,
            "engine_mode": "spectral_error",
            "risk_score": None,
            "error": str(exc),
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }


# ---------------------------------------------------------------------------
# Public API 5: DF-Arena 500M audio (1.75 GB, Non-Commercial, GPU-worker)
# ---------------------------------------------------------------------------


def score_df_arena_audio(
    wav_path_or_array: Any,
    sr: int = 16_000,
    *,
    model_path: Optional[Union[str, Path]] = None,
    device: Optional[str] = None,
) -> Dict[str, Any]:
    """Lazy GPU-preferred adapter for ``Speech-Arena-2025/DF_Arena_500M_V_1``.

    ``id2label`` is ``{0: 'spoof', 1: 'bonafide'}``. Never auto-downloads the
    1.75 GB checkpoint.

    License warning: original contributions in ``LICENSE.txt`` are restricted to
    **non-commercial use**; commercial deployment requires a separate license.
    """
    t0 = time.perf_counter()
    target_device = _select_device(device)
    missing = _missing_packages(["torch", "transformers", "einops", "numpy"])
    license_note = (
        "Non-commercial license (LICENSE.txt Sections 2-3): separate commercial "
        "agreement required for commercial products/services."
    )

    resolved_path: Optional[str] = None
    if model_path is not None:
        candidate = Path(model_path).expanduser().resolve()
        if candidate.is_file():
            resolved_path = str(candidate)
    if resolved_path is None:
        resolved_path = _check_hf_cache_file(DF_ARENA_ID, "pytorch_model.bin")

    if resolved_path is None or missing:
        reasons: List[str] = []
        if resolved_path is None:
            reasons.append("pytorch_model.bin (1.75 GB) not downloaded to local cache")
        if missing:
            reasons.append(f"missing packages: {', '.join(missing)}")
        return {
            "model": DF_ARENA_ID,
            "license": "other (Non-Commercial)",
            "commercial_use": False,
            "id2label": {0: "spoof", 1: "bonafide"},
            "loaded": False,
            "engine_mode": "unavailable_gpu_worker_required" if target_device == "cpu" else "unavailable",
            "device": target_device,
            "recommended_device": "gpu_worker",
            "cached_locally": resolved_path is not None,
            "missing_packages": missing,
            "risk_score": None,
            "spoof_probability": None,
            "bonafide_probability": None,
            "label": "UNAVAILABLE",
            "license_warning": license_note,
            "note": "; ".join(reasons),
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    try:
        import torch
        from transformers import AutoModel

        mono_16k, _ = _load_audio_input(wav_path_or_array, sr=sr, target_sr=16_000)
        padded = _pad_or_trim_repeat(mono_16k, target_len=64_600)

        with _LOAD_LOCK:
            if (
                _DF_ARENA_CACHE["model"] is None
                or _DF_ARENA_CACHE["model_path"] != resolved_path
                or _DF_ARENA_CACHE["device"] != target_device
            ):
                local_dir = str(Path(resolved_path).parent)
                model = AutoModel.from_pretrained(
                    local_dir,
                    trust_remote_code=True,
                    local_files_only=True,
                )
                model.to(target_device)
                model.eval()
                _DF_ARENA_CACHE.update(
                    {"model": model, "device": target_device, "model_path": resolved_path, "error": None}
                )

        model = _DF_ARENA_CACHE["model"]
        # Upstream backbone.py calls x.unsqueeze(0), so pass 1D tensor (64600,)
        wav_tensor = torch.from_numpy(padded).to(target_device)
        with torch.inference_mode():
            outputs = model(input_values=wav_tensor)
            logits = outputs["logits"] if isinstance(outputs, dict) else outputs
            if logits.ndim == 1:
                logits = logits.unsqueeze(0)
            probs = torch.softmax(logits, dim=-1).squeeze(0).detach().cpu().tolist()

        p_spoof = float(probs[0])
        p_bonafide = float(probs[1]) if len(probs) > 1 else 1.0 - p_spoof
        return {
            "model": DF_ARENA_ID,
            "license": "other (Non-Commercial)",
            "commercial_use": False,
            "id2label": {0: "spoof", 1: "bonafide"},
            "loaded": True,
            "engine_mode": "df_arena_500m_live",
            "device": target_device,
            "recommended_device": "gpu_worker",
            "cached_locally": True,
            "risk_score": round(p_spoof, 4),
            "spoof_probability": round(p_spoof, 4),
            "bonafide_probability": round(p_bonafide, 4),
            "label": "SPOOF" if p_spoof >= p_bonafide else "BONAFIDE",
            "license_warning": license_note,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
    except Exception as exc:
        _DF_ARENA_CACHE["error"] = str(exc)
        return {
            "model": DF_ARENA_ID,
            "license": "other (Non-Commercial)",
            "commercial_use": False,
            "id2label": {0: "spoof", 1: "bonafide"},
            "loaded": False,
            "engine_mode": "load_error",
            "device": target_device,
            "recommended_device": "gpu_worker",
            "cached_locally": True,
            "risk_score": None,
            "spoof_probability": None,
            "bonafide_probability": None,
            "label": "ERROR",
            "license_warning": license_note,
            "error": str(exc),
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

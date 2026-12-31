# Phase 1 Blueprint Model Audit & Benchmark Report

Audited against live Hugging Face Hub metadata and actual repository source files.
Implemented as lazy, offline-safe adapters in [`veritrace_df/engines/blueprint_models.py`](../veritrace_df/engines/blueprint_models.py).

> [!IMPORTANT]
> **Key Audit Findings (TL;DR)**
> 1. **`Reju983/ai-generated-image-detector` has NO pretrained weights on Hugging Face** (0.08 MB code-only repo). Its upstream `inference.py` prints a warning and silently falls back to **random initialization**. Our adapter delegates to `veritrace_df.forensics.spectral` 2D FFT analysis instead.
> 2. **`faisalishfaq2005/deepfake-detection-efficientnet-vit` (82.4 MB, MIT) runs fast on CPU (~28 ms/image warm)**, **but exhibited 4/4 false positives (0.9114–0.9998) on real full-frame images** across all tested normalizations. **Do NOT fuse it into the default visual ensemble** until calibrated on MTCNN/face-cropped real vs. fake portraits.
> 3. **`Speech-Arena-2025/DF_Arena_500M_V_1` (1.75 GB) is Non-Commercial** (`LICENSE.txt` Sections 2–3 require a separate commercial license agreement from Idiap), requires `einops` (missing in `.venv`), and has a 1D tensor quirk in `backbone.py` (`x.unsqueeze(0)`). Keep isolated behind a `gpu_worker` adapter.
> 4. **`Bombek1/ai-image-detector-siglip-dinov2` (2.11 GB, MIT)** requires `peft` (missing in `.venv`) and instantiates `google/siglip2-so400m-patch14-384` (`bfloat16`) + `vit_large_patch14_dinov2.lvd142m` backbones on load. Target `gpu_worker` only; never auto-download on CPU.

---

## 1. Repository Audit Matrix

| Model ID | Modality | License | Commercial Use | HF Repo Size | Weight File | Weights on HF | Cached Locally | Recommended Device | Missing Deps (`.venv`) | `id2label` |
|---|---|---|---|---:|---|:-:|:-:|---|---|---|
| `faisalishfaq2005/deepfake-detection-efficientnet-vit` | Image / Video face | MIT | Yes | 84.40 MB | `model.safetensors` (82.44 MB) | Yes | **Yes** | `cpu_ok` | None (`mtcnn` optional) | `{0: "real", 1: "fake"}` |
| `Bombek1/ai-image-detector-siglip-dinov2` | Image | MIT | Yes | 2,105.50 MB | `pytorch_model.pt` (2,105.48 MB) | Yes | No | `gpu_worker` | `peft` | `{0: "real", 1: "ai-generated"}` |
| `Reju983/ai-generated-image-detector` | Image | Apache-2.0 | Yes | 0.08 MB | `model_state_dict.pt` (missing) | **No** | No (FFT delegate ready) | `cpu_ok` (FFT) | None for FFT fallback | `{0: "real", 1: "ai_generated"}` |
| `Speech-Arena-2025/DF_Arena_500M_V_1` | Audio | `other` (Non-Commercial) | **No** (separate license) | 1,745.06 MB | `pytorch_model.bin` (1,745.03 MB) | Yes | No | `gpu_worker` | `einops` | `{0: "spoof", 1: "bonafide"}` |

### Environment Snapshot

- Python runtime: `torch 2.16.0+cpu` (`cuda_available: false`), `transformers 5.27.1`, `huggingface_hub 2.8.0`.
- Installed ML packages: `torch`, `torchvision`, `transformers`, `safetensors`, `timm`, `huggingface_hub`, `cv2`, `PIL`, `numpy`, `soundfile`, `torchaudio`.
- Missing optional/model-specific packages: `peft` (Bombek1), `einops` (DF-Arena conformer), `mtcnn` (EfficientNet-ViT upstream video script), `librosa`, `fairseq`.
- **OpenCV note:** `cv2.CascadeClassifier` raised `AttributeError` in the active `.venv` during face-crop testing (`crop_largest_face` in `visual_detector.py` catches exceptions and returns `(None, False)`), so full-frame scoring ran cleanly without crashing.

---

## 2. Source-Code Audit Notes per Model

### 2.1 `faisalishfaq2005/deepfake-detection-efficientnet-vit` (MIT)

- **Architecture:** `ImprovedEfficientViT` (20,026,725 params): `efficientnet_b0.features` (`[B, 1280, 7, 7]` → `[B, 49, 384]`) + CLS token + sinusoidal `pos_embed (1, 50, 384)` + 6× `ImprovedViTBlock(embed_dim=384, num_heads=4, mlp_ratio=4, dropout=0.2)` + MLP head (`384 -> 128 -> 1`).
- **Preprocessing (`inference.py`):** `Resize((224, 224))`, `ToTensor()`, `Normalize(mean=[0.5], std=[0.5])` (broadcast to RGB `[-1, 1]`).
- **Upstream issue #1 (unnecessary download):** `ImprovedEfficientBackbone.__init__` passes `weights=EfficientNet_B0_Weights.IMAGENET1K_V1` even though `model.safetensors` contains every weight tensor. Our adapter passes `weights=None` and loads `model.safetensors` with `strict=True`, making execution 100% offline.
- **Upstream issue #2 (quirky video aggregation):** `inference.py` defines `pred = int(prob.item() > 0.5)`, then sets `predicted_class = 0 if count_of_zeros > 3 else 1` across 20 frames (fixed threshold of 4 real frames rather than majority/mean). Our batch adapter exposes exact per-item logits, `probability_fake`, and `probability_real`.
- **Reported card metrics (unverified):** FaceForensics++ / Celeb-DF (790 real + 790 fake videos), accuracy `0.8864`, precision `0.8920`, recall `0.8792`, F1 `0.8856`.

### 2.2 `Bombek1/ai-image-detector-siglip-dinov2` (MIT)

- **Architecture:** `EnsembleAIDetector` (~740M params, ~8M trainable LoRA params):
  - `google/siglip2-so400m-patch14-384` (`bfloat16`, LoRA r=32, α=64 on `q_proj`, `v_proj`, 1152-dim).
  - `vit_large_patch14_dinov2.lvd142m` (`timm`, `img_size=392`, custom `LoRALinear` r=32, α=64 on `qkv`, 1024-dim).
  - MLP head: `LayerNorm(2176) -> 512 -> 256 -> 1 -> Sigmoid`.
- **Preprocessing:** `AutoProcessor.from_pretrained('google/siglip2-so400m-patch14-384')` for SigLIP2 + `Resize((392, 392), BICUBIC)` with ImageNet normalization for DINOv2.
- **Deployment caveats:**
  - `model.py` downloads **both** base backbones on instantiation unless already cached locally (in addition to the 2.11 GB `pytorch_model.pt`).
  - Requires `peft` (missing in `.venv`).
  - `bfloat16` + `autocast('cuda')` strongly favor a CUDA GPU worker.
  - Card limitations: degrades below `128x128` (~50% accuracy on CIFAKE 32×32) and is not tuned for non-photographic screenshots/graphics.
- **Reported card metrics:** OpenFake val AUC `0.9997` (clean `0.9998`, degraded `0.9995`), cross-dataset average `97.15%` (real avg `96.13%`, AI avg `98.17%`).

### 2.3 `Reju983/ai-generated-image-detector` (Apache-2.0)

- **Files on HF:** `.gitattributes`, `README.md`, `detector_config.json`, `inference.py`, `kaggle_train.ipynb`, `requirements.txt`, `train.py` (total **80,346 bytes / 0.08 MB**).
- **Critical finding:** `model_state_dict.pt` referenced in `inference.py` is **not published** on Hugging Face. Calling upstream `inference.py` without local weights prints `"⚠ No weights found, using random initialization"` and returns meaningless random predictions.
- **Documented architecture (`detector_config.json`):** 4-branch `FrequencyAwareDetector` (~28.6M params): `microsoft/swinv2-tiny-patch4-window8-256` (768d) + 30 fixed SRM high-pass filters (256d) + 32×32 patch 2D DCT bands (22d) + 32-bin azimuthal FFT radial power spectrum / 1/f² deviation (36d).
- **Adapter behavior:** `score_frequency_physics()` refuses to instantiate random weights; when no valid `checkpoint_path` is provided, it delegates to `veritrace_df.forensics.spectral.analyze_image_spectrum()` and appends a log-log radial power-law slope estimate (`log_log_slope`, `r2`, `residual_std`, `residual_max`).

### 2.4 `Speech-Arena-2025/DF_Arena_500M_V_1` (Non-Commercial)

- **License (`LICENSE.txt`):** Upstream MIT portions remain MIT, but **all original contributions and modifications are Non-Commercial only** (academic research, teaching, personal experimentation). Commercial products/services require a separate written license (`ajinkya.kulkarni@idiap.ch`).
- **Architecture:** `wav2vec2-xls-r-300m` SSL backbone (config loaded via `Wav2Vec2Config.from_pretrained("facebook/wav2vec2-xls-r-300m")`, weights stored in `pytorch_model.bin`) + 1D attention layer pooling + `BatchNorm2d` + `SELU` + `FinalConformer` (`emb_size=1024, heads=4, ffmult=4, exp_fac=2, kernel_size=31, n_encoders=4`).
- **Preprocessing (`feature_extraction_antispoofing.py`):** 16 kHz mono waveform, repeat-tile padded or truncated to `64,600` samples (~4.04 s).
- **Upstream bugs / quirks:**
  - `conformer.py` imports `einops` (missing in `.venv`).
  - `backbone.py` executes `self.ssl_model(x.unsqueeze(0))` — it expects a **1D tensor `(64600,)`**, contradicting the `(batch, time)` comment in `modeling_antispoofing.py`. Our adapter passes a 1D tensor directly.
- **Label mapping (`config.json`):** `id2label: {0: "spoof", 1: "bonafide"}` (confirmed in `README.md` example output).
- **Reported card metrics:** Pooled EER `10.88%` (avg `5.78%`), avg accuracy `94.19%` (ASVspoof 2019 `1.09%` EER, In-the-Wild `1.76%` EER, ASVspoof 2024 `12.39%` EER).

---

## 3. Honest CPU Benchmark — `faisalishfaq2005/deepfake-detection-efficientnet-vit`

Executed on CPU (`torch 2.16.0+cpu`, `cuda_available: false`) using exact upstream preprocessing (`Resize(224,224) + ToTensor + Normalize([0.5]*3, [0.5]*3)`).

### 3.1 Per-Image & Batch Results

| Image | Source Type | Resolution | Expected | Logit | `p_fake` | `p_real` | Predicted Label | Total Latency (ms) | Forward Infer (ms) | Outcome |
|---|---|---:|---|---:|---:|---:|---|---:|---:|---|
| `hqdefault.jpg` | Real YouTube thumbnail (`dQw4w9WgXcQ`) | 480×360 | REAL | `5.8805` | `0.9972` | `0.0028` | `FAKE` | 6,064.94 *(cold load)* | 136.69 *(first run)* | **False Positive** |
| `tiger.jpg` | Real photo (`mishig/sample_images`) | 612×408 | REAL | `8.5252` | `0.9998` | `0.0002` | `FAKE` | 34.87 | 30.36 | **False Positive** |
| `teapot.jpg` | Real photo (`mishig/sample_images`) | 694×463 | REAL | `2.3305` | `0.9114` | `0.0886` | `FAKE` | 28.40 | 26.10 | **False Positive** |
| `cats_image.jpeg` | Real photo (`huggingface/cats-image`)* | 640×480 | REAL | `7.0293` | `0.9991` | `0.0009` | `FAKE` | 28.19 | 25.93 | **False Positive** |
| `synthetic_hf_card.png` | Synthetic HF card PNG | 1547×835 | FAKE | `7.6582` | `0.9995` | `0.0005` | `FAKE` | 32.52 | 27.80 | True Positive *(unreliable — all-FAKE bias)* |

*\*Note: `mishig/sample_images/cats_image.jpeg` returned HTTP 404; fetched the canonical `huggingface/cats-image/resolve/main/cats_image.jpeg` sample image instead.*

- **Warm batch-of-5 latency (CPU):** `139.41 ms` total (`128.40 ms` forward pass, **`27.88 ms/image`**). Mean `p_fake = 0.9814`, max `p_fake = 0.9998`.
- **Cold-start overhead:** ~5.93 s for first PyTorch model instantiation, `safetensors` load, and initial CPU kernel warmup.

### 3.2 Normalization Sensitivity Check

To rule out a preprocessing mismatch, all 5 images were re-scored under three normalizations:

| Image | `Normalize([0.5], [0.5])` (upstream) | ImageNet norm (`[0.485, 0.456, 0.406]`) | Raw `[0, 1]` |
|---|---:|---:|---:|
| `hqdefault.jpg` | `0.9972` | `0.9470` | `0.8755` |
| `tiger.jpg` | `0.9998` | `0.9971` | `0.9998` |
| `teapot.jpg` | `0.9114` | `0.5863` | `0.6624` |
| `cats_image.jpeg` | `0.9991` | `0.9973` | `0.9997` |
| `synthetic_hf_card.png` | `0.9995` | `0.7900` | `0.9985` |

**Diagnosis:** Even after varying input scaling across three schemes, every real image scored well above `0.50`. The model exhibits severe out-of-distribution all-FAKE collapse on full-frame images (it was trained exclusively on tight 224×224 MTCNN face crops from FaceForensics++/Celeb-DF).

### 3.3 `Reju983` Delegate — `veritrace_df.forensics.spectral` 2D FFT Telemetry

| Image | Mode | High-Freq Energy Ratio | Radial Log-Log Slope | Fit R² | Latency (ms) |
|---|---|---:|---:|---:|---:|
| `hqdefault.jpg` | `spectral_fft_physics_delegate` | `0.5576` | `-0.1495` | `0.9508` | 53.11 |
| `tiger.jpg` | `spectral_fft_physics_delegate` | `0.5324` | `-0.1747` | `0.9278` | 38.00 |
| `teapot.jpg` | `spectral_fft_physics_delegate` | `0.5178` | `-0.2198` | `0.8908` | 34.60 |
| `cats_image.jpeg` | `spectral_fft_physics_delegate` | `0.5528` | `-0.1660` | `0.9744` | 34.93 |
| `synthetic_hf_card.png` | `spectral_fft_physics_delegate` | `0.4978` | `-0.1620` | `0.9683` | 35.57 |

*(PIL image input verified identically: `hfer = 0.5576`, `81.95 ms` including temp PNG handoff.)*

---

## 4. Public Adapter API (`veritrace_df/engines/blueprint_models.py`)

- `get_blueprint_status() -> Dict[str, Any]`
  - Returns `{phase, cuda_available, runtime_device, models: [{id, key, modality, license, commercial_use, repo_size_mb, weights_filename, weights_size_mb, weights_present_on_hf, cached_locally, recommended_device, missing_packages, ready_local, id2label, notes}], summary}`. Never hits the network.
- `score_efficientnet_vit_batch(images: list, *, batch_size: int = 16, threshold: float = 0.5, device: Optional[str] = None, allow_download: bool = False) -> Dict[str, Any]`
  - Returns `{model, license, loaded, device, engine_mode, batch_size, valid_count, items: [{index, logit, probability_fake, probability_real, label, error}], risk_score, mean_risk_score, max_risk_score, latency_ms, inference_ms, per_image_ms, preprocessing, note}`.
- `score_siglip_dinov2(image: Any, *, model_path: Optional[str | Path] = None, device: Optional[str] = None) -> Dict[str, Any]`
  - Gracefully returns `loaded: False`, `recommended_device: "gpu_worker"`, `missing_packages`, `risk_score: None` when the 2.11 GB weights or `peft` are unavailable.
- `score_frequency_physics(image_path_or_pil: Any, *, checkpoint_path: Optional[str | Path] = None, high_freq_cutoff: float = 0.5, radial_bins: int = 32) -> Dict[str, Any]`
  - Delegates to `veritrace_df.forensics.spectral.analyze_image_spectrum` and returns `{model, license, weights_present_on_hf: False, checkpoint_supplied, loaded, engine_mode, risk_score: None, high_freq_energy_ratio, mean_log_magnitude, std_log_magnitude, shape, radial_profile, spectrum_plot_data_url, power_law_1f_estimate, error, latency_ms, note}`.
- `score_df_arena_audio(wav_path_or_array: Any, sr: int = 16000, *, model_path: Optional[str | Path] = None, device: Optional[str] = None) -> Dict[str, Any]`
  - Gracefully returns `loaded: False`, `commercial_use: False`, `id2label: {0: "spoof", 1: "bonafide"}`, `recommended_device: "gpu_worker"`, `license_warning`, `missing_packages`, `risk_score: None` when the 1.75 GB weights or `einops` are unavailable.

---

## 5. Recommendations for Production Wiring

1. **Keep existing calibrated visual ensemble unchanged** for default verdicts until `Bombek1/ai-image-detector-siglip-dinov2` is deployed on a CUDA GPU worker (with `peft` installed and both base backbones cached).
2. **Expose `faisalishfaq2005/deepfake-detection-efficientnet-vit` strictly as an opt-in / diagnostic face-crop model** — do not auto-score full-frame photos with it.
3. **Do not use `Speech-Arena-2025/DF_Arena_500M_V_1` in commercial deployments** without clearing licensing with Idiap; keep MIT-licensed `AASIST-L` as the commercial-safe audio baseline.
4. **Fix or verify OpenCV build** (`opencv-python` vs headless/corrupt wheel) in `.venv` so `cv2.CascadeClassifier` is available for Haar face cropping.
5. **Treat `Reju983` as an architectural blueprint** for training a frequency-aware model on `CommunityForensics-Small` (Phase 2), while serving live FFT physics telemetry today.

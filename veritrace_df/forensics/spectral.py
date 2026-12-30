"""2D FFT spectral energy analysis for forensic artifact screening."""

from __future__ import annotations

import base64
import io
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class SpectralReport:
    """Summary statistics extracted from a 2D FFT log-magnitude spectrum."""

    source: str
    shape: List[int] = field(default_factory=list)
    mean_log_magnitude: float = 0.0
    std_log_magnitude: float = 0.0
    high_freq_energy_ratio: float = 0.0
    radial_profile: List[float] = field(default_factory=list)
    spectrum_plot_data_url: Optional[str] = None
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)


_MAX_FFT_SIDE = 512


def _load_grayscale(path: str | Path, max_side: Optional[int] = None) -> Any:
    """Load an image file as a float32 grayscale array, optionally downscaling."""
    import numpy as np
    from PIL import Image

    with Image.open(path) as img:
        if max_side is not None and max(img.size) > max_side:
            img.draft("L", (max_side, max_side))
        gray = img.convert("L")
        if max_side is not None and max(gray.size) > max_side:
            gray.thumbnail((max_side, max_side), Image.Resampling.BILINEAR)
        return np.asarray(gray, dtype=np.float32)


def _load_grayscale_with_shape(
    path: str | Path,
    max_side: int = _MAX_FFT_SIDE,
) -> tuple[Any, tuple[int, int]]:
    """Load grayscale float32 array downscaled to max_side, returning (array, (orig_h, orig_w))."""
    import numpy as np
    from PIL import Image

    with Image.open(path) as img:
        orig_w, orig_h = img.size
        if max(orig_w, orig_h) > max_side:
            img.draft("L", (max_side, max_side))
        gray = img.convert("L")
        if max(gray.size) > max_side:
            gray.thumbnail((max_side, max_side), Image.Resampling.BILINEAR)
        return np.asarray(gray, dtype=np.float32), (int(orig_h), int(orig_w))


def compute_log_magnitude_spectrum(image: Any) -> Any:
    """Compute the shifted 2D FFT log-magnitude spectrum of a 2D array."""
    import numpy as np

    fft = np.fft.fft2(image)
    shifted = np.fft.fftshift(fft)
    return np.log1p(np.abs(shifted))


def _radial_profile(
    spectrum: Any,
    bins: int = 32,
    norm_radius: Any = None,
) -> List[float]:
    """Compute mean spectral energy across concentric radial bins."""
    import numpy as np

    if norm_radius is None:
        h, w = spectrum.shape
        cy, cx = h // 2, w // 2
        y, x = np.ogrid[:h, :w]
        radius = np.sqrt((y - cy) ** 2 + (x - cx) ** 2)
        max_radius = float(np.max(radius)) or 1.0
        norm_radius = radius / max_radius

    edges = np.linspace(0.0, 1.0, bins + 1)
    profile: List[float] = []
    for i in range(bins):
        mask = (norm_radius >= edges[i]) & (norm_radius < edges[i + 1])
        profile.append(float(np.mean(spectrum[mask])) if np.any(mask) else 0.0)
    return profile


def analyze_image_spectrum(
    path: str | Path,
    high_freq_cutoff: float = 0.5,
    radial_bins: int = 32,
) -> SpectralReport:
    """Analyze the 2D FFT spectrum of an image file."""
    target = Path(path).expanduser().resolve()
    if not target.is_file():
        return SpectralReport(source=str(target), error=f"File not found: {target}")

    try:
        import numpy as np
    except ImportError:
        return SpectralReport(source=str(target), error="numpy is not installed; run `pip install -r veritrace_df/requirements.txt`.")

    try:
        gray, (orig_h, orig_w) = _load_grayscale_with_shape(target, max_side=_MAX_FFT_SIDE)
    except Exception as exc:
        return SpectralReport(source=str(target), error=f"Failed to load image: {exc}")

    spectrum = compute_log_magnitude_spectrum(gray)
    h, w = spectrum.shape
    cy, cx = h // 2, w // 2
    y, x = np.ogrid[:h, :w]
    radius = np.sqrt((y - cy) ** 2 + (x - cx) ** 2)
    max_radius = float(np.max(radius)) or 1.0
    norm_radius = radius / max_radius
    high_mask = norm_radius >= high_freq_cutoff

    total_energy = float(np.sum(spectrum)) or 1.0
    high_energy = float(np.sum(spectrum[high_mask]))

    # Render compact 2D FFT log-magnitude PNG data URI via Pillow (no matplotlib required)
    plot_url: Optional[str] = None
    try:
        from PIL import Image

        s_min = float(np.min(spectrum))
        s_max = float(np.max(spectrum))
        norm = (spectrum - s_min) / (s_max - s_min if s_max > s_min else 1.0)
        # Magma-like thermal palette
        r = np.clip(1.6 * norm, 0.0, 1.0)
        g = np.clip(2.0 * norm - 0.55, 0.0, 1.0)
        b = np.clip(1.2 - 1.5 * np.abs(norm - 0.35), 0.0, 1.0)
        rgb = (np.stack([r, g, b], axis=-1) * 255.0).astype(np.uint8)
        img_out = Image.fromarray(rgb, mode="RGB")
        img_out.thumbnail((320, 320), Image.Resampling.BILINEAR)
        buf = io.BytesIO()
        img_out.save(buf, format="PNG", compress_level=3)
        plot_url = f"data:image/png;base64,{base64.b64encode(buf.getvalue()).decode('ascii')}"
    except Exception:
        plot_url = None

    return SpectralReport(
        source=str(target),
        shape=[orig_h, orig_w],
        mean_log_magnitude=float(np.mean(spectrum)),
        std_log_magnitude=float(np.std(spectrum)),
        high_freq_energy_ratio=high_energy / total_energy,
        radial_profile=_radial_profile(spectrum, bins=radial_bins, norm_radius=norm_radius),
        spectrum_plot_data_url=plot_url,
    )


def save_spectrum_plot(
    image_path: str | Path,
    output_path: str | Path,
) -> Optional[str]:
    """Export a 2D FFT log-magnitude spectrum PNG using matplotlib if installed."""
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None

    gray = _load_grayscale(image_path)
    spectrum = compute_log_magnitude_spectrum(gray)

    out = Path(output_path).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.imshow(spectrum, cmap="magma")
    ax.set_title("2D FFT Log-Magnitude Spectrum")
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return str(out)

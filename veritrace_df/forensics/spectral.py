"""2D FFT spectral energy analysis for forensic artifact screening."""

from __future__ import annotations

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
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)


def _load_grayscale(path: str | Path) -> Any:
    """Load an image file as a float32 grayscale array."""
    import numpy as np
    from PIL import Image

    with Image.open(path) as img:
        return np.asarray(img.convert("L"), dtype=np.float32)


def compute_log_magnitude_spectrum(image: Any) -> Any:
    """Compute the shifted 2D FFT log-magnitude spectrum of a 2D array."""
    import numpy as np

    fft = np.fft.fft2(image)
    shifted = np.fft.fftshift(fft)
    return np.log1p(np.abs(shifted))


def _radial_profile(spectrum: Any, bins: int = 32) -> List[float]:
    """Compute mean spectral energy across concentric radial bins."""
    import numpy as np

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
        gray = _load_grayscale(target)
    except Exception as exc:
        return SpectralReport(source=str(target), error=f"Failed to load image: {exc}")

    spectrum = compute_log_magnitude_spectrum(gray)
    h, w = spectrum.shape
    cy, cx = h // 2, w // 2
    y, x = np.ogrid[:h, :w]
    radius = np.sqrt((y - cy) ** 2 + (x - cx) ** 2)
    max_radius = float(np.max(radius)) or 1.0
    high_mask = (radius / max_radius) >= high_freq_cutoff

    total_energy = float(np.sum(spectrum)) or 1.0
    high_energy = float(np.sum(spectrum[high_mask]))

    return SpectralReport(
        source=str(target),
        shape=[int(h), int(w)],
        mean_log_magnitude=float(np.mean(spectrum)),
        std_log_magnitude=float(np.std(spectrum)),
        high_freq_energy_ratio=high_energy / total_energy,
        radial_profile=_radial_profile(spectrum, bins=radial_bins),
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

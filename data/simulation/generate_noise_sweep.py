"""Create paired 0%, 5%, and 10% noise variants of four study spectra."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile

import numpy as np

from data.simulation.simulator import Spectrum, save_spectrum


# Configuration: reuse each source's circuit, frequency grid, repeats, and seed.
PROJECT_DIR = Path(__file__).resolve().parents[2]
SOURCE_IDS = (8, 9, 12, 13)
RELATIVE_NOISE_LEVELS = (0.0, 0.05, 0.10)
OUTPUT_DIR = PROJECT_DIR / "data" / "simulation" / "generated" / "noise_sweep_20261202"


def make_variants(source_path: Path, output_dir: Path = OUTPUT_DIR) -> list[Path]:
    """Keep Gaussian draws paired while changing only their relative scale."""
    with np.load(source_path, allow_pickle=False) as source:
        frequency = np.asarray(source["F"], dtype=float)
        clean = np.asarray(source["Z_clean"], dtype=complex)
        source_measurements = np.asarray(source["Z"])
        metadata = json.loads(str(source["metadata_json"].item()))
    if source_measurements.ndim != 3 or source_measurements.shape[:2] != (1, len(frequency)):
        raise ValueError(f"Unexpected source measurement shape: {source_path}")
    if clean.shape != frequency.shape:
        raise ValueError(f"Source frequency and clean impedance differ: {source_path}")
    repeats = source_measurements.shape[2]
    if repeats != metadata["repeats"] or metadata["seed"] is None:
        raise ValueError(f"Source needs a fixed seed and matching repeat count: {source_path}")

    rng = np.random.default_rng(metadata["seed"])
    shape = (len(frequency), repeats)
    standard_noise = rng.normal(size=shape) + 1j * rng.normal(size=shape)
    with source_path.open("rb") as handle:
        source_hash = hashlib.file_digest(handle, "sha256").hexdigest()
    source_label = str(source_path.relative_to(PROJECT_DIR))
    metadata.pop("absolute_noise_ohm", None)  # Older source files may have a noise floor.

    paths = []
    for relative_noise in RELATIVE_NOISE_LEVELS:
        noise_std = relative_noise * np.abs(clean)
        measurements = clean[:, None] + noise_std[:, None] * standard_noise
        variant_metadata = {
            **metadata,
            "relative_noise": relative_noise,
            "noise_model": "independent Gaussian real/imag; sigma=relative*abs(Z_clean)",
            "source_spectrum": source_label,
            "source_sha256": source_hash,
            "paired_gaussian_draws": True,
        }
        spectrum = Spectrum(frequency, clean, measurements, noise_std, variant_metadata)
        label = f"{relative_noise:.2f}".replace(".", "p")
        target = output_dir / f"{source_path.stem}_relnoise_{label}.npz"
        if target.exists():
            with np.load(target, allow_pickle=False) as existing:
                existing_metadata = json.loads(str(existing["metadata_json"].item()))
                if (
                    existing_metadata.get("source_spectrum") != source_label
                    or existing_metadata.get("source_sha256") != source_hash
                    or not np.array_equal(existing["F"], frequency)
                    or not np.array_equal(existing["Z_clean"], clean)
                ):
                    raise ValueError(f"Existing variant has different provenance: {target}")
                matches = (
                    np.array_equal(existing["Z"], measurements[None, :, :])
                    and np.array_equal(existing["noise_std_ohm"], noise_std)
                    and existing_metadata == variant_metadata
                )
            if not matches:
                output_dir.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir=output_dir) as temporary_dir:
                    replacement = save_spectrum(spectrum, Path(temporary_dir) / target.name)
                    replacement.replace(target)
        else:
            saved = save_spectrum(spectrum, target)
            if saved != target:
                raise RuntimeError(f"Target became occupied while saving {target}: {saved}")
        paths.append(target)
    return paths


def main() -> None:
    source_dir = PROJECT_DIR / "data" / "simulation" / "generated"
    for source_id in SOURCE_IDS:
        source = source_dir / f"simulated_spectrum_{source_id:03d}.npz"
        for path in make_variants(source):
            print(path.relative_to(PROJECT_DIR))


if __name__ == "__main__":
    main()

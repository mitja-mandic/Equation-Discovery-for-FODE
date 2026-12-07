"""Create new noise variants of simulation 012 with CPE alpha set to 0.85."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import numpy as np

PROJECT_DIR = Path(__file__).resolve().parents[2]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from Circuit_generation.circuit_class import (  # noqa: E402
    CPE, Parallel, Resistor, Series, SeriesResistance,
)
from data.simulation.simulator import plot_spectrum, save_spectrum, simulate  # noqa: E402


# CONFIGURATION: preserve source parameters except alpha1, frequency grid,
# repeats and seed. Noise is relative only; all levels share Gaussian draws.
SOURCE_PATH = PROJECT_DIR / "data/simulation/generated/simulated_spectrum_012.npz"
OUTPUT_DIR = PROJECT_DIR / "data/simulation/generated/simple_alpha085_20261204"
ALPHA = 0.85
RELATIVE_NOISE_LEVELS = (0.0, 0.05, 0.10, 0.15)
SAVE_PLOTS = True
CIRCUIT = Series(children=(
    SeriesResistance("Rs"),
    Parallel(children=(Resistor("R1"), CPE("Q1", "alpha1"))),
))


def make_variants(source_path: Path, output_dir: Path = OUTPUT_DIR) -> list[Path]:
    """Change only alpha1 and noise level, preserving all existing files.

    Verify the source topology and clean response before generating new spectra.
    Existing output names receive numbered suffixes through ``save_spectrum``.
    """
    with np.load(source_path, allow_pickle=False) as data:
        metadata = json.loads(str(data["metadata_json"]))
        frequency = data["F"].copy()
        clean = data["Z_clean"].copy()
        shape = data["Z"].shape
    if metadata["circuit"] != str(CIRCUIT):
        raise ValueError(f"Expected the simple Rs + (R1 || CPE) circuit: {source_path}")
    if metadata["seed"] is None or shape != (1, len(frequency), metadata["repeats"]):
        raise ValueError(f"Source needs a fixed seed and matching repeat count: {source_path}")
    original = simulate(
        CIRCUIT, metadata["parameters"], frequency,
        repeats=metadata["repeats"], seed=metadata["seed"],
    )
    if not np.array_equal(original.clean_impedance, clean):
        raise ValueError(f"Source parameters do not reproduce the clean response: {source_path}")
    parameters = dict(metadata["parameters"], alpha1=ALPHA)
    source_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
    paths = []
    for level in RELATIVE_NOISE_LEVELS:
        spectrum = simulate(
            CIRCUIT, parameters, frequency, repeats=metadata["repeats"],
            relative_noise=level, seed=metadata["seed"],
        )
        spectrum.metadata.update({
            "source_dataset": source_path.name,
            "source_sha256": source_hash,
            "source_alpha1": metadata["parameters"]["alpha1"],
            "paired_gaussian_draws": True,
        })
        label = f"{level:.2f}".replace(".", "p")
        target = output_dir / f"simulated_simple_alpha085_relnoise_{label}.npz"
        path = save_spectrum(spectrum, target)
        if SAVE_PLOTS:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt

            figure = plot_spectrum(spectrum)
            try:
                figure.savefig(path.with_suffix(".png"), dpi=160)
            finally:
                plt.close(figure)
        paths.append(path)
    return paths


def main() -> None:
    """Generate and print the new simulation paths without starting fits."""
    for path in make_variants(SOURCE_PATH):
        print(path, flush=True)


if __name__ == "__main__":
    main()

"""Reproduce simulations 008/009 with their absolute noise floor set to zero."""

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
    CPE, CircuitNode, Parallel, Resistor, Series, SeriesResistance, Warburg,
)
from data.simulation.simulator import plot_spectrum, save_spectrum, simulate  # noqa: E402


# CONFIGURATION: preserve the generating circuits and all saved noise settings
# except the absolute floor. New files are saved alongside the originals.
GENERATED_DIR = Path(__file__).resolve().parent / "generated"
OUTPUT_SUFFIX = "relative_only_20261201"
SAVE_PLOTS = True
CIRCUITS = {
    "008": Series(children=(
        SeriesResistance("Rs"),
        Parallel(children=(Resistor("R1"), CPE("Q1", "alpha1"))),
        Parallel(children=(Resistor("R2"), CPE("Q2", "alpha2"))),
    )),
    "009": Series(children=(
        SeriesResistance("Rs"),
        Parallel(children=(Resistor("R1"), CPE("Q1", "alpha1"))),
        Warburg("sigma"),
    )),
}


def resimulate_without_absolute_noise(
    source_path: Path, output_path: Path, circuit: CircuitNode,
) -> Path:
    """Verify a saved simulation, then save its relative-noise-only counterpart.

    Frequencies, parameters, repeats and seed come from the source. Refuse an
    inconsistent source or an unknown seed rather than change the random draw.
    Existing datasets and plots are preserved by ``save_spectrum``.
    """
    with np.load(source_path, allow_pickle=False) as data:
        metadata = json.loads(str(data["metadata_json"]))
        frequency = data["F"].copy()
        clean = data["Z_clean"].copy()
        measurements = data["Z"].copy()
    if metadata["circuit"] != str(circuit):
        raise ValueError(f"Generating circuit does not match {source_path}")
    if metadata["seed"] is None:
        raise ValueError("A saved random seed is required to preserve the noise draw")
    options = {
        "repeats": metadata["repeats"],
        "relative_noise": metadata["relative_noise"],
        "seed": metadata["seed"],
    }
    original = simulate(
        circuit, metadata["parameters"], frequency,
        absolute_noise_ohm=metadata["absolute_noise_ohm"], **options,
    )
    if not (
        np.array_equal(original.clean_impedance, clean)
        and np.array_equal(original.measurements[None, :, :], measurements)
    ):
        raise ValueError(f"Saved settings do not exactly reproduce {source_path}")
    spectrum = simulate(
        circuit, metadata["parameters"], frequency,
        absolute_noise_ohm=0.0, **options,
    )
    spectrum.metadata.update({
        "source_dataset": source_path.name,
        "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
        "source_absolute_noise_ohm": metadata["absolute_noise_ohm"],
    })
    path = save_spectrum(spectrum, output_path)
    if SAVE_PLOTS:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        figure = plot_spectrum(spectrum)
        try:
            figure.savefig(path.with_suffix(".png"), dpi=160)
        finally:
            plt.close(figure)
    return path


def main() -> None:
    """Generate and print the two new dataset paths without starting fits."""
    for number, circuit in CIRCUITS.items():
        source = GENERATED_DIR / f"simulated_spectrum_{number}.npz"
        target = GENERATED_DIR / f"simulated_spectrum_{number}_{OUTPUT_SUFFIX}.npz"
        print(resimulate_without_absolute_noise(source, target, circuit), flush=True)


if __name__ == "__main__":
    main()

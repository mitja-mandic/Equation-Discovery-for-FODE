"""Check paired simulation noise variants and their loader compatibility."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from Circuit_generation.circuit_class import Resistor
from data.simulation.generate_noise_sweep import PROJECT_DIR, make_variants
from data.simulation.simulator import save_spectrum, simulate
from fitting_parameters.load_data import load_simulation_ground_truth, load_spectrum


class NoiseSweepTests(unittest.TestCase):
    def test_variants_keep_truth_and_pair_noise_draws(self):
        with tempfile.TemporaryDirectory(dir=PROJECT_DIR) as directory:
            root = Path(directory)
            source = save_spectrum(
                simulate(
                    Resistor("R"), {"R": 2.0}, np.array([1.0, 10.0]),
                    repeats=20, relative_noise=0.15, seed=7,
                ),
                root / "source.npz",
            )
            # Existing study spectra may still contain the retired setting.
            with np.load(source, allow_pickle=False) as data:
                source_data = {key: data[key] for key in data.files}
            source_metadata = json.loads(source_data["metadata_json"].item())
            source_metadata["absolute_noise_ohm"] = 0.05
            source_data["metadata_json"] = json.dumps(source_metadata)
            np.savez_compressed(source, **source_data)

            paths = make_variants(source, root / "variants")
            self.assertEqual(len(paths), 3)
            with np.load(paths[1], allow_pickle=False) as data:
                stale_data = {key: data[key] for key in data.files}
            stale_metadata = json.loads(stale_data["metadata_json"].item())
            stale_metadata["absolute_noise_ohm"] = 0.05
            stale_data["metadata_json"] = json.dumps(stale_metadata)
            stale_data["Z"] = stale_data["Z"] + 0.05
            np.savez_compressed(paths[1], **stale_data)
            self.assertEqual(paths, make_variants(source, root / "variants"))
            draws = []
            for path, level in zip(paths, (0.0, 0.05, 0.10)):
                with np.load(path, allow_pickle=False) as data:
                    metadata = json.loads(str(data["metadata_json"].item()))
                    clean = data["Z_clean"]
                    noise_std = data["noise_std_ohm"]
                    measured = data["Z"][0]
                    self.assertEqual(metadata["relative_noise"], level)
                    self.assertNotIn("absolute_noise_ohm", metadata)
                    self.assertEqual(metadata["parameters"], {"R": 2.0})
                    np.testing.assert_allclose(noise_std, level * np.abs(clean))
                    if level == 0:
                        np.testing.assert_array_equal(measured, np.broadcast_to(clean[:, None], measured.shape))
                    else:
                        draws.append((measured - clean[:, None]) / noise_std[:, None])
                self.assertEqual(load_simulation_ground_truth(path)[2], "R")
                self.assertEqual(len(load_spectrum(path)[0]), 2)
            np.testing.assert_allclose(draws[0], draws[1])


if __name__ == "__main__":
    unittest.main()

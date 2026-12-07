"""Check the alpha-only parameter change, noise pairing and file preservation."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from data.simulation import generate_simple_alpha085 as study
from data.simulation.simulator import save_spectrum, simulate
from fitting_parameters.load_data import load_simulation_ground_truth, load_spectrum


class SimpleAlpha085Tests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.parameters = {"Rs": 0.2, "R1": 0.4, "Q1": 0.2, "alpha1": 0.5}
        self.frequency = np.geomspace(1e-3, 1e4, 25)
        self.source = save_spectrum(
            simulate(
                study.CIRCUIT, self.parameters, self.frequency,
                repeats=20, relative_noise=0.15, seed=42,
            ),
            self.root / "original.npz",
        )
        plots = patch.object(study, "SAVE_PLOTS", False)
        plots.start()
        self.addCleanup(plots.stop)

    def test_variants_change_alpha_and_preserve_paired_relative_noise(self):
        original_bytes = self.source.read_bytes()
        paths = study.make_variants(self.source, self.root / "variants")
        self.assertEqual(len(paths), 4)
        expected = 0.2 + 1 / (1 / 0.4 + 0.2 * (2j * np.pi * self.frequency) ** 0.85)
        draws = []
        saved_bytes = {}
        for path, level in zip(paths, (0.0, 0.05, 0.10, 0.15)):
            with np.load(path, allow_pickle=False) as data:
                metadata = json.loads(str(data["metadata_json"]))
                self.assertEqual(metadata["parameters"], dict(self.parameters, alpha1=0.85))
                self.assertEqual(metadata["relative_noise"], level)
                self.assertNotIn("absolute_noise_ohm", metadata)
                self.assertEqual(metadata["seed"], 42)
                self.assertEqual(metadata["repeats"], 20)
                self.assertEqual(metadata["source_alpha1"], 0.5)
                self.assertEqual(
                    metadata["source_sha256"], hashlib.sha256(original_bytes).hexdigest(),
                )
                np.testing.assert_array_equal(data["F"], self.frequency)
                np.testing.assert_allclose(data["Z_clean"], expected)
                np.testing.assert_allclose(data["noise_std_ohm"], level * np.abs(expected))
                measured = data["Z"][0]
                if level == 0:
                    np.testing.assert_array_equal(
                        measured, np.broadcast_to(data["Z_clean"][:, None], measured.shape),
                    )
                else:
                    draws.append(
                        (measured - data["Z_clean"][:, None]) / data["noise_std_ohm"][:, None]
                    )
            np.testing.assert_allclose(load_simulation_ground_truth(path)[1], expected)
            self.assertEqual(len(load_spectrum(path)[0]), 25)
            saved_bytes[path] = path.read_bytes()
        for draw in draws[1:]:
            np.testing.assert_allclose(draw, draws[0], atol=1e-12)
        repeated = study.make_variants(self.source, self.root / "variants")
        self.assertFalse(set(paths) & set(repeated))
        for path, content in saved_bytes.items():
            self.assertEqual(path.read_bytes(), content)
        self.assertEqual(self.source.read_bytes(), original_bytes)

    def test_inconsistent_source_is_rejected_without_outputs(self):
        with np.load(self.source, allow_pickle=False) as data:
            fields = {key: data[key] for key in data.files}
        fields["Z_clean"] = fields["Z_clean"] + 1
        inconsistent = self.root / "inconsistent.npz"
        np.savez_compressed(inconsistent, **fields)
        with self.assertRaisesRegex(ValueError, "clean response"):
            study.make_variants(inconsistent, self.root / "variants")
        self.assertFalse((self.root / "variants").exists())


if __name__ == "__main__":
    unittest.main()

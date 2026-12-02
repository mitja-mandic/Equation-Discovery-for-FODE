"""Verify paired resimulation and preservation of existing simulation files."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from Circuit_generation.circuit_class import Resistor
from data.simulation import resimulate_008_009_relative_only as regeneration
from data.simulation.simulator import save_spectrum, simulate


class RelativeOnlySimulationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.circuit = Resistor("R")
        self.original = simulate(
            self.circuit, {"R": 2.0}, np.array([1.0, 10.0, 100.0]),
            relative_noise=0.15, absolute_noise_ohm=0.05, repeats=20, seed=42,
        )
        self.source = save_spectrum(self.original, self.root / "original.npz")
        self.target = self.root / "relative_only.npz"
        self.plot_patch = patch.object(regeneration, "SAVE_PLOTS", False)
        self.plot_patch.start()
        self.addCleanup(self.plot_patch.stop)

    def test_only_noise_floor_changes_and_existing_files_are_preserved(self):
        source_bytes = self.source.read_bytes()
        saved = regeneration.resimulate_without_absolute_noise(
            self.source, self.target, self.circuit,
        )
        with np.load(saved, allow_pickle=False) as data:
            metadata = json.loads(str(data["metadata_json"]))
            np.testing.assert_array_equal(data["F"], self.original.frequency_hz)
            np.testing.assert_array_equal(data["Z_clean"], self.original.clean_impedance)
            np.testing.assert_allclose(data["noise_std_ohm"], 0.15 * np.abs(data["Z_clean"]))
            old_draw = (
                self.original.measurements - self.original.clean_impedance[:, None]
            ) / self.original.noise_std_ohm[:, None]
            new_draw = (
                data["Z"][0] - data["Z_clean"][:, None]
            ) / data["noise_std_ohm"][:, None]
            np.testing.assert_allclose(new_draw, old_draw)
            self.assertEqual(metadata["absolute_noise_ohm"], 0.0)
            for key in ("parameters", "relative_noise", "repeats", "seed", "circuit"):
                self.assertEqual(metadata[key], self.original.metadata[key])
            self.assertEqual(metadata["source_dataset"], self.source.name)
            self.assertEqual(metadata["source_absolute_noise_ohm"], 0.05)
            self.assertEqual(metadata["source_sha256"], hashlib.sha256(source_bytes).hexdigest())
        saved_bytes = saved.read_bytes()
        saved.with_suffix(".png").write_bytes(b"existing preview")
        second = regeneration.resimulate_without_absolute_noise(
            self.source, self.target, self.circuit,
        )
        self.assertEqual(second.name, "relative_only_001.npz")
        self.assertEqual(self.source.read_bytes(), source_bytes)
        self.assertEqual(saved.read_bytes(), saved_bytes)
        self.assertEqual(saved.with_suffix(".png").read_bytes(), b"existing preview")

    def test_inconsistent_source_is_rejected_without_writing(self):
        with self.assertRaisesRegex(ValueError, "Generating circuit"):
            regeneration.resimulate_without_absolute_noise(
                self.source, self.target, Resistor("other"),
            )
        self.original.metadata["relative_noise"] = 0.5
        inconsistent = save_spectrum(self.original, self.root / "inconsistent.npz")
        with self.assertRaisesRegex(ValueError, "exactly reproduce"):
            regeneration.resimulate_without_absolute_noise(
                inconsistent, self.target, self.circuit,
            )
        self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()

"""Check topology comparison and score reconstruction used by the p sweep."""

import unittest

import numpy as np

from experiments.analyze_p_sweep import _alpha_fields, _score, _structure
from fitting_parameters.model_selection import compute_bic, compute_weighted_lp


class PSweepTests(unittest.TestCase):
    def test_structure_ignores_parameter_names_and_parallel_order(self):
        truth = "Rs + (R1 || CPE(Q1, alpha1)) + W(sigma)"
        selected = "Rs + W(sigma3) + (CPE(Q2, alpha2) || R4)"
        self.assertEqual(_structure(truth), _structure(selected))

    def test_w_as_cpe_requires_matching_position(self):
        truth = "Rs + (CPE(Q1, alpha1) || (R1 + W(sigma)))"
        replacement = "Rs + (CPE(Q1, alpha1) || (R2 + CPE(Q3, alpha3)))"
        wrong_position = "Rs + (CPE(Q1, alpha1) || R2) + CPE(Q3, alpha3)"
        self.assertNotEqual(_structure(truth), _structure(replacement))
        self.assertEqual(_structure(truth, replace_w=True), _structure(replacement))
        self.assertNotEqual(_structure(truth, replace_w=True), _structure(wrong_position))

    def test_true_half_cpe_can_be_represented_by_w(self):
        truth = "Rs + (R1 || CPE(Q1, alpha1))"
        selected = "Rs + (R2 || W(sigma2))"
        self.assertNotEqual(_structure(truth), _structure(selected))
        self.assertEqual(
            _structure(truth, replace_half_cpe=True, parameters={"alpha1": 0.5}),
            _structure(selected),
        )
        self.assertNotEqual(
            _structure(truth, replace_half_cpe=True, parameters={"alpha1": 0.51}),
            _structure(selected),
        )

    def test_alpha_mark_and_saved_score_formula(self):
        marks, near_half = _alpha_fields(
            "Rs + CPE(Q1, alpha1) + CPE(Q2, alpha2)",
            {"alpha1": 0.502, "alpha2": 0.85},
        )
        self.assertTrue(near_half)
        self.assertIn("alpha1=0.502*", marks)
        self.assertIn("alpha2=0.85", marks)
        measured = np.array([1 + 2j, 2 + 3j])
        predicted = np.array([1.2 + 2.1j, 1.8 + 3.2j])
        error = compute_weighted_lp(measured, predicted, 1, 1, p=0.5)
        self.assertAlmostEqual(
            _score(measured, predicted, np.ones(2), np.ones(2), 0.5, 3),
            compute_bic(4, error, 3),
        )


if __name__ == "__main__":
    unittest.main()

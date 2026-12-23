import unittest
from unittest.mock import patch

import numpy as np

from research.calibration.calibrate import certify, checked_fits
from research.pricing.contracts import nonnegative


class Reconciliation(unittest.TestCase):
    def test_precision_and_structural_zero(self):
        self.assertEqual(nonnegative(-9.87e-11, 3000, False), 0.0)
        self.assertEqual(nonnegative(1e-11, 3000, True), 0.0)
        self.assertEqual(nonnegative(1e-11, 3000, False), 1e-11)
        for x, structural in [(-1e-6, False), (1e-6, True), (np.nan, False)]:
            with self.assertRaises(ValueError):
                nonnegative(x, 3000, structural)

    @patch("research.calibration.calibrate.calibrate")
    def test_auxiliary_failure(self, fit):
        point = {"selected": True, "test_mae": 1.0}
        fit.side_effect = [[point], ValueError("spread")]
        log = []
        self.assertIs(checked_fits(None, None, "2017-05-24", log), point)
        self.assertEqual([x["status"] for x in log], ["accepted", "failed"])

    @patch("research.calibration.calibrate.calibrate")
    def test_no_substitution(self, fit):
        fit.side_effect = [ValueError("points"), [{"selected": True, "test_mae": 1.0}]]
        log = []
        with self.assertRaisesRegex(ValueError, "Primary"):
            checked_fits(None, None, "2018-07-06", log)
        self.assertEqual(log[1]["status"], "accepted")

    @patch("research.calibration.calibrate.calibrate")
    def test_floor_study_keeps_primary(self, fit):
        fit.side_effect = [[{"selected": True, "test_mae": i}] for i in range(4)]
        log = []
        self.assertEqual(checked_fits(None, None, "2022-12-19", log)["test_mae"], 0)
        self.assertEqual([x["rho_floor"] for x in log], [-0.98, -0.98, -0.95, -0.995])

    @patch("research.calibration.calibrate.independent", return_value=np.array([1.0]))
    @patch("research.calibration.calibrate.predict")
    def test_refinement_gate(self, predict, reference):
        predict.side_effect = [
            lambda p: np.array([1.0001]),
            lambda p: np.array([1.00001]),
        ]
        log = {}
        certify(None, None, np.array([1.002]), log)
        self.assertEqual(log["order"], 384)
        self.assertGreater(log["change_288"], 0.001)
        self.assertTrue(reference.call_args.kwargs["adaptive"])

    @patch("research.calibration.calibrate.independent", return_value=np.array([1.0]))
    @patch(
        "research.calibration.calibrate.predict",
        return_value=lambda p: np.array([1.002]),
    )
    def test_stable_but_wrong(self, *_):
        log = {}
        with self.assertRaises(ValueError):
            certify(None, None, np.array([1.002]), log)
        self.assertEqual(log["order"], 1024)

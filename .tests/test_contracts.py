import json
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from research.calibration.calibrate import certify, checked_fits
from research.data.sessions import dates
from research.pricing.baseline import ROOT, compare, reference, verify_inputs
from research.pricing.contracts import contract, nonnegative, targets


class ListedContracts(unittest.TestCase):
    def test_no_reused_strikes_or_distant_expiries(self):
        d = pd.DataFrame({"days": [31, 31, 122], "strike": [99, 103, 100], "spot": 100})
        selected = list(targets(d, True))
        self.assertEqual([r.strike for r, _, _ in selected], [99, 103])

    def test_stratification(self):
        s = pd.DataFrame(
            {"study_close": 100, "VIX": np.tile([13, 17, 25, 40], 40), "df1m": 0.99},
            index=pd.date_range("2015-01-01", periods=160),
        )
        self.assertEqual(len(set(dates(s))), 29)
        with self.assertRaises(ValueError):
            dates(s.assign(VIX=20))

    @unittest.skipUnless(Path("scratch/build/heston").is_file(), "Build C++")
    def test_market_units(self):
        row = pd.Series(
            {
                "days": 30,
                "discount": 0.998,
                "spot": 3000.0,
                "strike": 3100.0,
                "forward": 3003.0,
                "k": np.log(3100 / 3003),
                "mid": 30.0,
                "test": False,
                "expiry": "2020-02-01",
            }
        )
        d = pd.DataFrame(contract(row, [0.04, 2, 0.04, 0.3, -0.7], 4, 54))
        self.assertEqual(len(d), 24)
        np.testing.assert_allclose(
            3000 * np.exp((d.rate - d.yield_rate) * 30 / 365), 3003
        )
        self.assertEqual(d.structural_zero.sum(), 1)
        self.assertTrue(d.loc[d.structural_zero, "heston"].eq(0).all())

    def test_frozen_strata(self):
        design = pd.read_csv("evidence/model_risk/contracts/design.csv")
        self.assertTrue(design.date.is_unique)
        self.assertEqual(design.original.sum(), 5)
        self.assertEqual(
            design.query("not original").groupby("stratum").size().tolist(), [6] * 4
        )

    def test_market_evidence(self):
        cells = pd.read_csv("evidence/model_risk/contracts/cells.csv")
        self.assertTrue(cells.final.le(1e-5).all())
        self.assertTrue((cells.zeros <= cells["sparse"]).all())
        self.assertEqual(cells.rows.sum(), 2688)


class MarketBaseline(unittest.TestCase):
    def test_frozen_dates(self):
        data = reference()
        design = pd.read_csv("evidence/model_risk/contracts/design.csv")
        self.assertEqual(data.index.tolist(), design.date.tolist())
        self.assertEqual(
            data.query("sample=='replay'").index.tolist(), ["2017-05-24", "2018-07-06"]
        )
        self.assertAlmostEqual(data.mean_abs.mean(), 0.18021954813349877)
        self.assertEqual(data["sparse"].sum(), 12)

    def test_input_drift(self):
        meta = json.loads((ROOT / "replay.json").read_text())
        verify_inputs(meta)
        for field in ["panel", "source", "paths", "pilot"]:
            with self.assertRaises(ValueError):
                verify_inputs(dict(meta, **{field: None}))

    def test_duplicate_leg(self):
        meta = json.loads((ROOT / "replay.json").read_text())
        row = {
            "date": "2017-05-24",
            "target_days": 30,
            "target_pct": 100,
            "schedule": "daily",
            "distance": 5,
            "right": "call",
            "side": "up",
            "leg": "in",
        }
        with self.assertRaisesRegex(ValueError, "central legs"):
            compare(pd.DataFrame([row] * 8), None, meta, None)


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

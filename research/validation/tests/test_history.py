import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd

from research.calibration.calibrate import NAMES, Fourier
from research.calibration.challenge import buckets, probability_prices, probe, scenarios
from research.calibration.historical_review import ROOT
from research.calibration.history import checksum, load_month
from research.calibration.reference import independent
from research.pricing.baseline import reference


class HistoricalCalibration(unittest.TestCase):
    def test_mac_sessions(self):
        daily = pd.read_csv("evidence/model_risk/unified/daily.csv", index_col="date")
        pd.testing.assert_frame_equal(
            daily, reference()[daily.columns], check_dtype=False, check_exact=True
        )
        self.assertEqual(pd.read_csv("evidence/model_risk/unified/cells.csv").rows.sum(), 3312)

    def test_checkpoint(self):
        rows = [{"date": "2019-01-02", "status": "excluded", "fits": []}]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "month.json"
            record = {"identity": {}, "sessions": rows, "checksum": checksum(rows)}
            path.write_text(json.dumps(record))
            dates = ["2019-01-02"]
            self.assertEqual(load_month(path, {}, dates), rows)
            for key, scope in [({"panel": "changed"}, dates), ({}, [])]:
                with self.assertRaises(ValueError):
                    load_month(path, key, scope)
            rows[0]["status"] = "accepted"
            for stamp in (record["checksum"], checksum(rows)):
                record["checksum"] = stamp
                path.write_text(json.dumps(record))
                with self.assertRaises(ValueError):
                    load_month(path, {}, dates)

    @unittest.skipUnless(
        any(Path("scratch/build").glob("libfourier.*")), "Build Fourier"
    )
    def test_mutable_grid(self):
        params = (
            pd.read_csv("evidence/model_risk/unified/objectives.csv")
            .iloc[0][NAMES]
            .to_numpy(float)
        )
        model = Fourier()
        strikes = np.linspace(-0.08, 0.08, 31)
        initial = model.price(params, 0.5, strikes)
        strikes[:] = strikes[::-1]
        np.testing.assert_allclose(
            model.price(params, 0.5, strikes), initial[::-1], atol=1e-13, rtol=0
        )
        model.u[:] = model.u[::-1]
        model.w[:] = model.w[::-1]
        np.testing.assert_allclose(
            model.price(params, 0.5, strikes), initial[::-1], atol=1e-13, rtol=0
        )


class CalibrationReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = pd.read_csv(ROOT / "targets.csv")
        cls.frame = pd.DataFrame(
            {
                "days": [30, 30, 90, 90],
                "expiry": pd.Timestamp("2020-01-01")
                + pd.to_timedelta([30, 30, 90, 90], unit="D"),
                "forward": 100.0,
                "discount": 0.99,
                "strike": [98.0, 102.0, 95.0, 105.0],
            }
        )
        cls.frame["k"] = np.log(cls.frame.strike / cls.frame.forward)

    def test_inversion(self):
        for date in ("2020-03-18", "2016-11-23", "2023-08-15"):
            p = self.d[self.d.date == date].iloc[0][NAMES].to_numpy(float)
            np.testing.assert_allclose(
                probability_prices(self.frame, p),
                independent(self.frame, p, adaptive=True),
                rtol=0,
                atol=1e-6,
            )

    def test_reference_order_with_interleaved_expiries(self):
        params = [0.04, 2, 0.04, 0.3, -0.7]
        order = [0, 3, 1, 2]
        interleaved = self.frame.iloc[order].copy()
        interleaved.index = [1, 1, 3, 3]
        expected = independent(self.frame, params)[order]
        for method in (independent, probability_prices):
            with self.subTest(method=method.__name__):
                np.testing.assert_allclose(
                    method(interleaved, params), expected, atol=1e-7, rtol=0
                )
                with self.assertRaisesRegex(ValueError, "maturity"):
                    method(interleaved.assign(days=np.nan), params)

    def test_population(self):
        self.assertEqual(self.d.failed.sum(), 6)
        self.assertEqual(self.d.near.sum(), 55)
        self.assertFalse((self.d.failed & self.d.near).any())
        total = 0
        for r in self.d.itertuples():
            for _, start, (lo, hi) in scenarios(
                r, np.array([getattr(r, n) for n in NAMES])
            ):
                self.assertTrue(
                    np.all(np.asarray(start) >= lo) and np.all(np.asarray(start) <= hi)
                )
                total += 1
        self.assertEqual(total, 348)

    @patch("research.calibration.challenge.independent")
    def test_localize(self, run):
        run.side_effect = [
            None,
            RuntimeError("iterations"),
            None,
            ValueError("failure"),
        ]
        failures = []
        probe(self.frame, None, {}, failures)
        self.assertEqual([r["index"] for r in failures], [1, 3])

    def test_held_out_only(self):
        frame = self.frame.assign(
            test=[False, True, True, False],
            mid=2.0,
            bid=1.0,
            ask=3.0,
            width=2.0,
            spot=100.0,
        )
        result = buckets(frame, np.array([999, 2, 4, 999]))
        self.assertEqual(result.n.sum(), 2)
        self.assertEqual(result.mae.sum(), 2.0)
        self.assertEqual(result.inside.sum(), 1.0)

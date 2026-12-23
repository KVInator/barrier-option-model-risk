import unittest

import numpy as np
import pandas as pd

from research.data.quality import annotate


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.date = pd.Timestamp("2018-02-05")
        days = np.array([35, 37, 39])
        self.data = pd.DataFrame(
            {
                "date": self.date,
                "expiry": self.date + pd.to_timedelta(days, unit="D"),
                "days": days,
                "spot": 100.0,
                "SPX": 100.0,
                "forward": 100 * np.exp(-0.02 * days / 365),
                "discount": 1.0,
                "implied_q": 0.02,
                "status": "accepted",
                "mae": 0.03,
                "held_out": 10,
            }
        )

    def test_linear_basis(self):
        out = annotate(self.data, [])
        self.assertAlmostEqual(out.curve_bp.iloc[1], 0)
        self.assertEqual(out.quality.tolist(), ["warning", "accepted", "warning"])

    def test_expiry_spike(self):
        self.data.loc[1, "forward"] *= np.exp(0.03)
        self.data.loc[1, "implied_q"] -= 0.03 * 365 / 37
        row = annotate(self.data, []).iloc[1]
        self.assertAlmostEqual(row.curve_bp, 300)
        self.assertEqual(row.quality, "review")

    def test_clock_and_rejection(self):
        self.data.loc[0, "status"] = "thin"
        self.assertEqual(
            annotate(self.data, [self.date]).quality.tolist(),
            ["rejected", "review", "review"],
        )

    def test_identity(self):
        self.data.loc[0, "implied_q"] += 0.1
        with self.assertRaises(ValueError):
            annotate(self.data, [])

    def test_time_and_spot(self):
        other = self.data.copy()
        other.date += pd.Timedelta(days=1)
        other.days -= 1
        other.forward *= np.exp(0.004)
        other.implied_q = -365 * np.log(other.forward / 100) / other.days
        other.SPX = 101.0
        out = annotate(pd.concat([self.data, other], ignore_index=True), [])
        self.assertEqual(out.jump_flag.sum(), 3)
        self.assertEqual(out.sign_flip.sum(), 3)

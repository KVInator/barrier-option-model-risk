import unittest

import numpy as np
import pandas as pd

from research.data.carry import discount, estimate
from research.data.market import NODES
from research.data.quality import annotate


class CarryChecks(unittest.TestCase):
    def setUp(self):
        date = pd.Timestamp("2019-01-02")
        self.panel = pd.DataFrame(
            [[0.999, 0.995, 0.99, 0.98]], index=[date], columns=NODES
        )
        k = np.arange(96, 105)
        mid = 0.98 * (101 - k)
        self.pairs = pd.DataFrame(
            {
                "date": date,
                "expiry": date + pd.Timedelta(days=365),
                "spot": 100,
                "strike": k,
                "lower": mid - 0.05,
                "upper": mid + 0.05,
            }
        )

    def test_exact_parity(self):
        row = estimate(self.pairs, self.panel).iloc[0]
        self.assertAlmostEqual(row.forward, 101)
        self.assertAlmostEqual(row.implied_q, -np.log(0.98 * 1.01))
        self.assertAlmostEqual(row.mae, 0)
        self.assertEqual(row.held_out, 3)

    def test_withheld_quotes_do_not_move_fit(self):
        self.pairs.loc[[2, 5], ["lower", "upper"]] += 2
        row = estimate(self.pairs, self.panel).iloc[0]
        self.assertAlmostEqual(row.forward, 101)
        self.assertEqual(row.status, "weak_parity")
        self.assertTrue(pd.isna(row.implied_q))

    def test_short_or_missing(self):
        self.assertEqual(
            estimate(self.pairs.iloc[:7], self.panel).status.iloc[0], "thin"
        )
        self.assertEqual(
            estimate(self.pairs, self.panel * np.nan).status.iloc[0], "missing_curve"
        )

    def test_long_expiry(self):
        self.pairs.expiry += pd.Timedelta(days=1)
        self.assertEqual(
            estimate(self.pairs, self.panel).status.iloc[0], "beyond_curve"
        )

    def test_flat_continuous_rate(self):
        days = np.array([7, 31, 90, 180, 300, 365])
        nodes = np.tile(np.exp(-0.04 * np.array([1 / 12, 0.25, 0.5, 1])), (6, 1))
        np.testing.assert_allclose(discount(days, nodes), np.exp(-0.04 * days / 365))

    def test_spread_units(self):
        self.pairs.loc[2, ["lower", "upper"]] = 0.0
        self.pairs.loc[5, ["lower", "upper"]] += 0.1
        row = estimate(self.pairs, self.panel).iloc[0]
        self.assertEqual(row.spread_count, 2)
        self.assertAlmostEqual(row.median_half_spreads, 1.0)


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

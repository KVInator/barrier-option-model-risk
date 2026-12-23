import unittest
from types import SimpleNamespace

import numpy as np
import QuantLib as ql

from research.calibration.reference import implied
from research.calibration.validation import unpack


class Diagnostics(unittest.TestCase):
    def test_iv_roundtrip(self):
        for k, kind in [(90, ql.Option.Put), (110, ql.Option.Call)]:
            r = SimpleNamespace(
                days=365, forward=100, strike=k, discount=0.99, k=np.log(k / 100)
            )
            self.assertAlmostEqual(
                implied(r, ql.blackFormula(kind, k, 100.0, 0.2, 0.99)), 0.2
            )

    def test_restricted_variance(self):
        for ratio in [0, 0.5, 1]:
            p = unpack([0.04, 2, 0.04, ratio, -0.7])
            self.assertGreaterEqual(p[3], 0.03)
            self.assertLessEqual(p[3] ** 2, 2 * p[1] * p[2] + 1e-14)

    def test_numerical_gate(self):
        from research.calibration.calibrate import verify_prices

        zero = np.zeros(2)
        for gap in (0.007047588, 0.003403071, np.nan, np.inf):
            bad = np.array([0.0, gap])
            with self.assertRaises(ValueError):
                verify_prices(zero, zero, bad)
            with self.assertRaises(ValueError):
                verify_prices(zero, bad, zero)
        verify_prices(zero, zero, np.array([0.0, 0.001]))

    def test_snapshot_partitions(self):
        import pandas as pd

        fits = (
            pd.read_csv("evidence/validation/snapshots.csv")
            .set_index(["date", "objective"])
            .sort_index()
        )
        buckets = pd.read_csv("evidence/validation/mac/buckets.csv")
        for _, group in buckets.groupby("axis"):
            g = (
                group.assign(cost=group.mae * group.n, hits=group.inside * group.n)
                .groupby(["date", "objective"])
                .sum(numeric_only=True)
            )
            np.testing.assert_array_equal(g.n, fits.test_n)
            np.testing.assert_allclose(g.cost / g.n, fits.test_mae, atol=1e-7)
            np.testing.assert_allclose(g.hits, fits.inside_count)

import unittest

import numpy as np
import pandas as pd

from research.pricing.comparison import estimates, matched, terminal_prices
from research.pricing.model_risk import BINARY, price
from research.pricing.reference import Case, analytical, quadrature


class BarrierChecks(unittest.TestCase):
    def test_sampling_filter(self):
        d = estimates(
            pd.DataFrame(
                {"mc": [1.0, 0.0, 1.0], "positive": [29, 0, 30], "se": [0.1, 0.0, 0.1]}
            )
        )
        self.assertEqual(d.lower.count(), 1)
        self.assertAlmostEqual(d.lower.iloc[2], 0.804)

    def test_terminal_control(self):
        row = pd.Series(
            {
                "rate": 0.02,
                "v0": 0.04,
                "kappa": 2.0,
                "theta": 0.04,
                "xi": 0.3,
                "rho": -0.7,
            }
        )
        a = terminal_prices(row, 0.01)
        b = terminal_prices(row, 0.005)
        self.assertTrue(0.1 < matched(row) < 0.3)
        for side in a:
            self.assertGreater(a[side], 0)
            self.assertAlmostEqual(a[side], b[side], delta=1e-5)

    @unittest.skipUnless(BINARY.is_file(), "Build C++ engine")
    def test_deterministic_variance_against_quadrature(self):
        c = Case(100, 100, 95, 105, 0.02, 0.01, 0.2, 30)
        paths = price(c, [0.04, 2, 0.04, 0, -0.7], "qem", 84, 65536, 44, [5])
        for n, g in paths.groupby("obs"):
            reference = quadrature(c, n, 128, analytical(c))
            for row in g.itertuples():
                self.assertAlmostEqual(
                    row.mc,
                    reference[row.right, row.side, row.leg],
                    delta=6 * row.se + 1e-9,
                )
        self.assertTrue(np.all(paths.parity == 0))

    def test_published_monitoring_losses(self):
        prices = pd.read_csv("evidence/pricing/barriers/prices.csv")
        keys = ["date", "distance", "right", "side", "leg"]
        values = prices.pivot(index=keys, columns="obs", values="mc")
        self.assertEqual(values.shape, (120, 3))
        for leg, sign in (("out", 1), ("in", -1)):
            levels = sign * values.xs(leg, level="leg")
            self.assertTrue((levels[1] >= levels[7] - 1e-12).all())
            self.assertTrue((levels[7] >= levels[21] - 1e-12).all())
            losses = prices.pivot(index=keys, columns="obs", values="loss")
            expected = levels.sub(levels[21], axis=0)
            np.testing.assert_allclose(
                losses.xs(leg, level="leg"), expected, atol=1e-12
            )

    def test_published_experiment_design(self):
        runs = pd.read_csv("evidence/pricing/barriers/runs.csv")
        self.assertEqual(len(runs), 45)
        self.assertTrue(runs.seed.is_unique)
        self.assertTrue(runs.parity.eq(0).all())
        contrasts = pd.read_csv("evidence/pricing/barriers/contrasts.csv")
        self.assertTrue(contrasts.seed.isin(runs.seed).all())
        self.assertEqual(contrasts.seed.nunique(), 40)
        self.assertTrue(contrasts.groupby("seed").size().eq(8).all())

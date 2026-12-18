import unittest

import numpy as np
import pandas as pd

from research.comparison import estimates, matched, terminal_prices
from research.model_risk import BINARY, price
from research.reference import Case, analytical, quadrature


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

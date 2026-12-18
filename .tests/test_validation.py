import unittest
from types import SimpleNamespace

import numpy as np
import QuantLib as ql

from research.validation import implied, unpack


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

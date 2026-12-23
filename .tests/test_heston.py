import unittest

import numpy as np
import QuantLib as ql

from research.pricing.heston import PROFILES, STRIKES, reference
from research.pricing.reference import Case


class HestonReference(unittest.TestCase):
    def test_dividend_parity_and_settings(self):
        today = ql.Settings.instance().evaluationDate
        case = Case(100, 100, 95, 105, 0.03, 0.02, 0.2, 90)
        for params in PROFILES.values():
            prices = reference(case, params, 192)
            forward = case.spot * np.exp(-case.dividend * case.years)
            expected = forward - np.array(STRIKES) * np.exp(-case.rate * case.years)
            np.testing.assert_allclose(
                prices[::2] - prices[1::2], expected, atol=1e-10, rtol=0
            )
            self.assertEqual(today, ql.Settings.instance().evaluationDate)

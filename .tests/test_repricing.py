import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from research.calibration.calibrate import NAMES
from research.calibration.reference import independent
from research.pricing.historical_barriers import plans, population
from research.pricing.reprice import compare, decompose


class Repricing(unittest.TestCase):
    def test_eligible_population(self):
        fits = population()
        for name, n in [("points", 1), ("spread", 5)]:
            group = fits[fits.scenario == name]
            self.assertEqual(group.date.nunique(), 2715)
            self.assertEqual(group.verification.eq("alternative").sum(), n)
        self.assertEqual(fits.verification.eq("sensitivity").sum(), 344)

    def test_refinement_design(self):
        self.assertEqual(len(list(plans(False, False))), 1)
        self.assertEqual(list(plans(True, False)), list(plans(False, True)))
        self.assertEqual(len(list(plans(True, True))), 3)

    @unittest.skipUnless(Path("scratch/build/pde").exists(), "Build C++")
    def test_market_match(self):
        fit = population().query("scenario=='points' and date=='2019-01-22'").iloc[0]
        row = pd.Series(
            {
                "days": 31,
                "spot": 2700.0,
                "strike": 2710.0,
                "forward": 2702.0,
                "discount": 0.997,
                "k": np.log(2710 / 2702),
                "mid": 45.0,
                "test": False,
                "expiry": "2019-02-22",
            }
        )
        x = compare(row, fit, 4, 107, "qem", 1024, 48, True)
        expected = independent(
            pd.DataFrame([row]), fit[NAMES].to_numpy(float), adaptive=True
        )[0]
        np.testing.assert_allclose(
            x.query("right=='call'").matched_plain, expected, rtol=0, atol=1e-6
        )
        np.testing.assert_allclose(x.gap100, x.matched100 + x.repricing100, atol=1e-10)
        self.assertEqual(x.pde100.notna().sum(), 4)
        self.assertTrue(x.loc[x.positive < 30, "half95"].isna().all())
        with self.assertRaises(ValueError):
            decompose(x.iloc[:-1])
        x.loc[0, "matched_plain"] += 1
        with self.assertRaises(ValueError):
            decompose(x)

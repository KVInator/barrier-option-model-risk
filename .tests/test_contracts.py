import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from research.data.sessions import dates
from research.pricing.contracts import contract, targets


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
        design = pd.read_csv("evidence/contracts/design.csv")
        self.assertTrue(design.date.is_unique)
        self.assertEqual(design.original.sum(), 5)
        self.assertEqual(
            design.query("not original").groupby("stratum").size().tolist(), [6] * 4
        )

    def test_market_evidence(self):
        cells = pd.read_csv("evidence/contracts/cells.csv")
        self.assertTrue(cells.final.le(1e-5).all())
        self.assertTrue((cells.zeros <= cells["sparse"]).all())
        self.assertEqual(cells.rows.sum(), 2688)

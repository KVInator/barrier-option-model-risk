import unittest
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from research.calibration.calibrate import NAMES
from research.calibration.reference import independent
from research.pricing.barrier_report import contrasts
from research.pricing.historical_barriers import plans, population
from research.pricing.reprice import compare, decompose
from research.validation.payoff_review import LEG, eligibility, pool
from research.validation.reconcile_prices import ROOT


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


class PriceReview(unittest.TestCase):
    def test_parent(self):
        x = pd.DataFrame(
            {
                "scenario": ["points", "spread", "spread_fast", "points_fast"],
                "gap100": [1, 3, 3.25, 2],
                "matched100": [1, 2, 4, 3],
            }
        )
        x = x.assign(
            date="2020-09-02",
            schedule="daily",
            target_days=30,
            target_pct=100,
            distance=5,
            right="call",
            side="up",
            leg="in",
            run="base",
        )
        own = contrasts(x, True).set_index("scenario")
        self.assertEqual(own.loc["spread_fast", "change"], 0.25)
        self.assertEqual(own.loc["spread_fast", "matched_change"], 2)
        self.assertEqual(own.loc["points_fast", "change"], 1)
        self.assertEqual(own.loc["spread", "change"], 2)
        self.assertEqual(
            contrasts(x, False).set_index("scenario").loc["spread_fast", "change"], 2.25
        )
        with self.assertRaisesRegex(ValueError, "Missing parent"):
            contrasts(x.drop(index=1), True)

    def test_nearest_expiry_is_binding(self):
        data = pd.DataFrame(
            {"days": [28, 32, 47], "strike": [103, 100, 100], "spot": 100}
        )
        result = eligibility(data)
        self.assertEqual(result["cause"], "strike")
        self.assertEqual(result["eligible_expiries"], 1)
        self.assertEqual(eligibility(data.iloc[2:])["cause"], "maturity")
        data.loc[0, "strike"] = 102
        self.assertEqual(eligibility(data)["cause"], "eligible")

    def test_replications(self):
        rows = product(
            [3, 5, 10], ["up", "down"], ["put", "call"], ["in", "out"], range(8)
        )
        x = pd.DataFrame(rows, columns=LEG + ["seed"])
        x = x.assign(
            mc100=x.seed % 2, positive=1, se100=1.0, bs100=0.5, matched_bs100=2.0
        )
        result = pool(x)
        self.assertTrue(result.bs100_uplift.eq(0.5).all())
        self.assertTrue(result.matched_bs100_uplift.eq(0).all())
        self.assertAlmostEqual(result.se_high.iloc[0], 8**-0.5)
        self.assertTrue(result.half95_high.isna().all())
        x.loc[0, "seed"] = 1
        with self.assertRaises(ValueError):
            pool(x)

    def test_published_population(self):
        ledger = pd.read_csv(ROOT / "ledger.csv")
        self.assertEqual(len(ledger), 2768)
        self.assertTrue(ledger.date.is_unique)
        self.assertEqual(ledger.reason.isin(["original", "alternative"]).sum(), 2670)
        missing = pd.read_csv(ROOT / "missing_refits.csv")
        self.assertEqual(len(missing), 9)
        self.assertTrue(
            missing.date.isin(pd.read_csv(ROOT / "excluded.csv").date).all()
        )
        core = pd.read_csv(ROOT / "core.csv")
        self.assertEqual(core.rows.sum(), 128160)
        self.assertEqual(core["sparse"].sum() + core.intervals.sum(), core.rows.sum())

import unittest
from itertools import product

import pandas as pd

from research.pricing.barrier_report import contrasts
from research.validation.payoff_review import LEG, eligibility, pool
from research.validation.reconcile_prices import ROOT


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

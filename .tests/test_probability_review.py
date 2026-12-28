import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from research.monitoring.probability_review import overlap, reconcile, verify_hits
from research.validation.validation_register import register, verify


class ReviewTests(unittest.TestCase):
    def test_inclusive_close_and_weekly_rounding(self):
        p = pd.DataFrame(
            {"date": ["a", "b", "c", "d"], "study_close": [100, 94, 100, 105]}
        )
        ledger = pd.DataFrame({"date": ["a"], "sessions": [3]})
        e = pd.DataFrame(
            {
                "i": 0,
                "h": 3,
                "date": "a",
                "rule": ["daily", "weekly", "weekly"],
                "side": ["down", "down", "up"],
                "distance": 5,
                "hit": [1, 0, 1],
                "terminal": [0, 0, 1],
                "obs": [3, 2, 2],
                "observed": [3, 2, 2],
            }
        )
        verify_hits(e, p, ledger)
        with self.assertRaises(ValueError):
            verify_hits(e.assign(hit=1), p, ledger)
        with self.assertRaises(ValueError):
            verify_hits(e.assign(observed=2), p, ledger)

    def test_overlap_rejects_drift(self):
        a = pd.DataFrame({"date": ["a", "b"], "p": [0.1, 0.2]})
        overlap(a.iloc[:1], a, ["date"])
        with self.assertRaises(AssertionError):
            overlap(a.assign(p=0.1), a, ["date"])

    def test_support_and_offsetting_errors(self):
        key = {"date": "a", "side": "down", "distance": 5}
        e = pd.DataFrame(
            [
                {
                    **key,
                    "rule": "daily",
                    "BS": 0.25,
                    "Heston": 0.5,
                    "obs": 2,
                    "paths": 200,
                }
            ]
        )
        leg = {**key, "schedule": "daily", "leg": "in", "right": "put", "positive": 50}
        p = pd.DataFrame(
            [
                {
                    **leg,
                    "paths": 200,
                    "obs": 2,
                    "hits": 100,
                    "gap100": 1.5,
                    "heston100": 2,
                    "bs100": 0.5,
                }
            ]
        )
        c = pd.DataFrame(
            [
                {
                    **leg,
                    "ph": 0.5,
                    "pb": 0.25,
                    "total": 1.5,
                    "activation": 0.75,
                    "conditional": 0.75,
                    "mh": 4,
                    "mb": 2,
                }
            ]
        )
        table, _ = reconcile(e, c, p)
        self.assertEqual(table.supported.tolist(), [1, 1, 0])
        with self.assertRaises(AssertionError):
            reconcile(e, c.assign(activation=1, conditional=0.5), p)

    def test_published_accounting(self):
        root = Path("evidence/validation/challenge")
        s = pd.read_csv(root / "support.csv")
        self.assertEqual(
            s.groupby("minimum").supported.sum().tolist(), [108050, 105777, 102050]
        )
        np.testing.assert_allclose(s.common, s.activation + s.conditional, atol=1e-10)
        x = pd.read_csv(root / "paired.csv")
        self.assertEqual(len(x), 2 * 7 * 3 * 24)
        self.assertTrue((x.low <= x.high).all())


class RegisterTests(unittest.TestCase):
    def test_frozen_evidence(self):
        verify()
        data = register()
        self.assertTrue(data.area.is_unique)
        self.assertEqual(data.query("status=='open'").area.tolist(), ["Hedge ratios"])

    def test_pilot_replay(self):
        data = pd.read_csv(Path("evidence/validation/challenge/calendar.csv"))
        np.testing.assert_allclose(
            data.actual - data.uniform, data["shift"], atol=1e-14
        )
        np.testing.assert_allclose(
            data.uniform - data.baseline, data.replay_error, atol=1e-14
        )
        self.assertTrue(data.groupby(["model", "sub", "side"]).dates.sum().eq(40).all())

    def test_tail_floor_leaves_other_streams_fixed(self):
        for name in ["tails", "matched"]:
            data = pd.read_csv(f"evidence/validation/challenge/{name}.csv").query(
                "paths==16384 and model not in ['Student','Student EWMA']"
            )
            self.assertTrue(
                data.groupby(["side", "model"]).forecast.nunique().eq(1).all()
            )

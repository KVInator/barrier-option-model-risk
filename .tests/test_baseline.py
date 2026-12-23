import json
import unittest

import pandas as pd

from research.pricing.baseline import ROOT, compare, reference, verify_inputs


class MarketBaseline(unittest.TestCase):
    def test_frozen_dates(self):
        data = reference()
        design = pd.read_csv("evidence/contracts/design.csv")
        self.assertEqual(data.index.tolist(), design.date.tolist())
        self.assertEqual(
            data.query("sample=='replay'").index.tolist(), ["2017-05-24", "2018-07-06"]
        )
        self.assertAlmostEqual(data.mean_abs.mean(), 0.18021954813349877)
        self.assertEqual(data["sparse"].sum(), 12)

    def test_input_drift(self):
        meta = json.loads((ROOT / "replay.json").read_text())
        verify_inputs(meta)
        for field in ["panel", "source", "paths", "pilot"]:
            with self.assertRaises(ValueError):
                verify_inputs(dict(meta, **{field: None}))

    def test_duplicate_leg(self):
        meta = json.loads((ROOT / "replay.json").read_text())
        row = {
            "date": "2017-05-24",
            "target_days": 30,
            "target_pct": 100,
            "schedule": "daily",
            "distance": 5,
            "right": "call",
            "side": "up",
            "leg": "in",
        }
        with self.assertRaisesRegex(ValueError, "central legs"):
            compare(pd.DataFrame([row] * 8), None, meta, None)

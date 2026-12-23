import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from research.validation.validation_register import register, verify


class RegisterTests(unittest.TestCase):
    def test_frozen_evidence(self):
        verify()
        data = register()
        self.assertTrue(data.area.is_unique)
        self.assertEqual(data.query("status=='open'").area.tolist(), ["Hedge ratios"])

    def test_pilot_replay(self):
        data = pd.read_csv(Path("evidence/challenge/calendar.csv"))
        np.testing.assert_allclose(
            data.actual - data.uniform, data["shift"], atol=1e-14
        )
        np.testing.assert_allclose(
            data.uniform - data.baseline, data.replay_error, atol=1e-14
        )
        self.assertTrue(data.groupby(["model", "sub", "side"]).dates.sum().eq(40).all())

    def test_tail_floor_leaves_other_streams_fixed(self):
        for name in ["tails", "matched"]:
            data = pd.read_csv(f"evidence/challenge/{name}.csv").query(
                "paths==16384 and model not in ['Student','Student EWMA']"
            )
            self.assertTrue(
                data.groupby(["side", "model"]).forecast.nunique().eq(1).all()
            )

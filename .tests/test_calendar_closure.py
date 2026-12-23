import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from research.monitoring.calendar_check import select_dates
from research.monitoring.calendar_closure import validate_paths
from research.monitoring.calendar_effects import exclusions, interval


class CalendarClosureTests(unittest.TestCase):
    def test_pairs(self):
        n = 32768
        x = pd.DataFrame(
            {
                "calendar_paths": [n],
                "baseline_paths": [16384],
                "actual": [0.5],
                "uniform": [0.5],
                "actual_se": [0.5 / np.sqrt(n - 1)],
                "paired_se": [0.0],
                "paired_var": [0.0],
                "shift": [0.0],
                "baseline": [0.5],
                "replay_error": [0.0],
            }
        )
        validate_paths(x, n)
        with self.assertRaises(ValueError):
            validate_paths(x.assign(calendar_paths=16384), n)
        with self.assertRaises(ValueError):
            v = 1 / (n * (n - 1))
            validate_paths(x.assign(paired_var=v, paired_se=np.sqrt(v)), n)

    def test_blocks(self):
        s = pd.Series(1.0, index=pd.date_range("2020-01-01", periods=8, freq="QS"))
        np.testing.assert_equal(interval(s, 4), [1.0, 1.0])
        with self.assertRaises(ValueError):
            interval(s.drop(s.index[2]), 1)

    def test_first_in_stratum(self):
        x = pd.DataFrame(
            {
                "date": ["2019-04-12", "2019-04-05", "2019-04-08"],
                "obs": 21,
                "observed": [19, 19, 21],
            }
        )
        self.assertEqual(set(select_dates(x, False).date), {"2019-04-05", "2019-04-08"})

    def test_weekend_exclusion(self):
        days = pd.Series([30, 30], index=["2019-04-05", "2019-04-10"])
        x = pd.DataFrame(
            {
                "date": days.index.repeat(2),
                "side": ["down", "up"] * 2,
                "rule": "daily",
                "distance": 5,
                "BS": 0.1,
                "Heston": 0.12,
                "hit": 0,
                "SU EWMA": 0.1,
                "Student EWMA": 0.1,
            }
        )
        missing, s = exclusions(x, days, pd.bdate_range("2019-04-01", "2019-05-31"))
        self.assertEqual(missing.date.tolist(), ["2019-04-05"])
        self.assertEqual(s.dates.tolist(), [2, 1])

    def test_fresh_streams_only(self):
        data = pd.read_csv(Path("evidence/calendar/replay.csv"))
        fresh = data.iloc[1:-1]
        self.assertTrue(data.seed.is_unique)
        self.assertEqual(data.paths.iloc[-1], fresh.paths.sum())
        self.assertEqual(data.hits.iloc[-1], fresh.hits.sum())
        self.assertLess(data.max_reconstruction_error.max(), 1e-9)
        self.assertTrue(
            (fresh.low <= fresh.reference).all()
            and (fresh.high >= fresh.reference).all()
        )

    def test_resolution(self):
        data = pd.read_csv("evidence/calendar/gaps.csv").query("quarters==4")
        self.assertEqual(data.groupby("sub").reversals.sum().tolist(), [2, 0])
        np.testing.assert_allclose(data.actual - data.uniform, data.change, atol=1e-12)

import unittest

import numpy as np
import pandas as pd

from research.distributions.first_passage import Paths
from research.distributions.passage import paired_intervals, summarize


def panel(close):
    return pd.DataFrame(
        {"study_close": close, "High": close, "Low": close, "VIX": 18},
        index=pd.bdate_range("2024-01-29", periods=len(close)),
    )


class PassageTests(unittest.TestCase):
    def test_entry_range_excluded(self):
        x = panel([100] * 5)
        x.iloc[0, 2] = 70
        self.assertEqual(Paths.build(x, 4).touches("down", 10)["range"][0], 0)

    def test_exact_touch_and_recovery(self):
        x = panel([100, 95, 97, 101])
        x.iloc[1, 2] = 90
        times = Paths.build(x, 3).touches("down", 10)
        self.assertEqual(times["range"][0], 1)
        self.assertTrue(summarize(times).recovery.iloc[0])
        self.assertEqual(times["daily"][0], 0)

    def test_calendar_ends(self):
        x = panel([100, 100, 110, 100, 110, 100])
        t = Paths.build(x, 5).touches("up", 10)
        self.assertEqual(
            [int(t[k][0]) for k in ("monthly", "weekly", "daily", "terminal")],
            [2, 4, 2, 0],
        )

    def test_final_touch(self):
        times = Paths.build(panel([100, 100, 100, 90]), 3).touches("down", 10)
        self.assertTrue(all(day[0] == 3 for day in times.values()))

    def test_gaps(self):
        x = panel([100, 100, 100, np.nan, 100, 100, 100])
        p = Paths.build(x, 2)
        self.assertEqual(p.starts.tolist(), [0, 4])
        self.assertEqual(p.disjoint().sum(), 2)

    def test_blocks(self):
        p = Paths.build(panel([100] * 19), 4)
        np.testing.assert_allclose(paired_intervals(p, np.ones((15, 2)), 8, 100), 1)

    def test_monotone_distance(self):
        x = panel([100, 91, 94, 102, 111, 82, 84, 95, 99, 103])
        p = Paths.build(x, 4)
        self.assertTrue((np.diff(p.starts[p.disjoint()]) >= 4).all())
        for side in ["down", "up"]:
            near = p.touches(side, 5)
            far = p.touches(side, 10)
            for k in near:
                hit = far[k] > 0
                self.assertTrue(
                    ((near[k][hit] > 0) & (near[k][hit] <= far[k][hit])).all()
                )

    def test_reject_bad_range(self):
        x = panel([100, 100, 100])
        x.iloc[1, 1] = 99
        with self.assertRaises(ValueError):
            Paths.build(x, 2)


def reference(panel, h, direction, distance):
    results = []
    for start in range(len(panel) - h):
        window = panel.iloc[start : start + h + 1]
        if window.study_close.isna().any():
            continue
        up = direction == "up"
        barrier = round(window.study_close.iloc[0] * 100) * (
            100 + distance if up else 100 - distance
        )

        def touch(price, up=up, barrier=barrier):
            value = round(price * 100) * 100
            return value >= barrier if up else value <= barrier

        record = dict.fromkeys(["daily", "terminal", "range", "weekly", "monthly"], 0)
        for i in range(1, h + 1):
            x = window.iloc[i]
            day = window.index[i]
            end = i == h
            if touch(x.High if up else x.Low) and not record["range"]:
                record["range"] = i
            if touch(x.study_close):
                record["daily"] = record["daily"] or i
                if (
                    end
                    or day.isocalendar()[:2] != window.index[i + 1].isocalendar()[:2]
                ):
                    record["weekly"] = record["weekly"] or i
                if end or day.month != window.index[i + 1].month:
                    record["monthly"] = record["monthly"] or i
                if end:
                    record["terminal"] = i
        results.append(record)
    return pd.DataFrame(results)


class ReferenceChecks(unittest.TestCase):
    def test_scalar_equivalence(self):
        rng = np.random.default_rng(318)
        close = rng.uniform(90, 110, 68).round(2)
        index = pd.bdate_range("2023-12-01", periods=69).delete(10)
        panel = pd.DataFrame(
            {"study_close": close, "High": close + 2, "Low": close - 2, "VIX": 15},
            index=index,
        )
        panel.loc[index[22], "study_close"] = np.nan
        paths = Paths.build(panel, 16)
        for side in ("up", "down"):
            expected = reference(panel, 16, side, 10)
            for name, actual in paths.touches(side, 10).items():
                np.testing.assert_array_equal(expected[name], actual)

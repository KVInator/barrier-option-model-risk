"""Scalar reference independent of the production sliding windows."""

import unittest

import numpy as np
import pandas as pd

from research.distributions.first_passage import Paths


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

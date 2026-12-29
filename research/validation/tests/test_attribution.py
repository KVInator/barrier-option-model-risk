import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from research.risk.attribution import CELL
from research.risk.dependence import blocks, hac


def table(name):
    return pd.read_csv(Path("evidence/model_risk/attribution") / (name + ".csv"))


class Inference(unittest.TestCase):
    def setUp(self):
        self.x = pd.DataFrame({"x": np.arange(17.0)})
        self.y = self.x.x**2

    def test_invalid_block_inputs(self):
        for reason, frame, length in (
            ("unordered", self.x.iloc[::-1], 5),
            ("duplicate", pd.concat([self.x, self.x]), 5),
            ("missing", self.x * np.nan, 5),
            ("oversized", self.x, 18),
        ):
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                blocks(frame, length)

    def test_whole_block(self):
        self.assertEqual(blocks(self.x, 17, draws=10).low.iloc[0], 8)

    def test_remainder(self):
        np.testing.assert_allclose(blocks(self.x * 0 + 2, 5, draws=110).high, 2)

    def test_paired(self):
        r = blocks(self.x.assign(b=-self.x.x), 4, draws=113)
        self.assertAlmostEqual(r.low.iloc[0], -r.high.iloc[1])

    def test_replay(self):
        pd.testing.assert_frame_equal(
            blocks(self.x, 3, draws=30), blocks(self.x, 3, draws=30)
        )

    def test_singular(self):
        with self.assertRaises(ValueError):
            hac(self.x.assign(b=self.x.x), self.y, 3)

    def test_lag(self):
        with self.assertRaises(ValueError):
            hac(self.x, self.y, 17)

    def test_slope(self):
        self.assertAlmostEqual(hac(self.x, self.y, 3).beta.iloc[0], 16 * self.x.x.std())

    def test_bartlett(self):
        a = np.column_stack([np.ones(17), (self.x - self.x.mean()) / self.x.std()])
        w = np.linalg.pinv(a)
        u = self.y.to_numpy() - a @ w @ self.y.to_numpy()
        kernel = np.maximum(
            0, 1 - abs(np.subtract.outer(np.arange(17), np.arange(17))) / 4
        )
        v = (w * u) @ kernel @ (w * u).T
        self.assertAlmostEqual(hac(self.x, self.y, 3).se.iloc[0] ** 2, v[1, 1])


class Evidence(unittest.TestCase):
    def test_grid(self):
        x = table("contracts")
        self.assertEqual(len(x.drop_duplicates(CELL)), 48)
        self.assertTrue(x.rows.eq(2670).all())

    def test_population_totals(self):
        for name, column, total in (
            ("regime", "dates", 2670),
            ("quintile", "rows", 128160),
        ):
            with self.subTest(table=name):
                self.assertEqual(table(name)[column].sum(), total)

    def test_pairs(self):
        x = table("ranks").query("sample=='balanced'")
        self.assertTrue(x.groupby(CELL[1:]).rows.nunique().eq(1).all())

    def test_payoffs(self):
        self.assertEqual(table("transitions")["sparse"].sum(), 101)

    def test_expiries(self):
        self.assertTrue(table("selection").nearest_days.gt(46).all())

    def test_interval(self):
        x = table("intervals").query("contrast=='total'")
        self.assertEqual(len(x), 3)
        np.testing.assert_allclose(x.estimate, table("contracts").mean_abs.mean())

    def test_adjustments(self):
        x = table("regressions")
        self.assertTrue(((x.by >= x.bh) & (x.bh >= x.p - 1e-12)).all())

    def test_tail(self):
        x = table("contracts")
        self.assertTrue((x.es95 >= x.p95).all())

    def test_events(self):
        x = table("events")
        self.assertTrue((x.available <= x.requested).all())
        self.assertEqual(len(x), 14)

    def test_date_join(self):
        self.assertEqual(
            table("boundaries").query("level_1=='total'")["size"].sum(), 2670
        )

    def test_proxy(self):
        self.assertTrue(table("proxy").dates.eq(29).all())

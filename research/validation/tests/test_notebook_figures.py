import unittest

import numpy as np
import pandas as pd

from research.visualisation import notebook_figures as figures


class NotebookFigures(unittest.TestCase):
    def test_observation_schedule(self):
        path = pd.read_csv("evidence/first_passage/rebased.csv", index_col="date").rebased
        rows = figures.allocation(path)
        self.assertEqual(
            rows["First hit"].tolist(),
            ["2020-03-20", "2020-03-13", "None", "2020-03-26"],
        )
        np.testing.assert_allclose(
            rows["In call"] + rows["Out call"], path.iloc[-1] - 100
        )
        self.assertGreater(rows.loc[2, "Out call"], 4)
        self.assertTrue(figures.png(figures.passage(path)).startswith(b"\x89PNG"))

    def test_touch_counts_and_expiry_is_observed(self):
        rows = figures.allocation(pd.Series([100, 95, 105]))
        self.assertEqual(rows["First hit"].tolist(), [1, 2, "None", 2])
        self.assertEqual(rows["In call"].tolist(), [5, 5, 0, 5])
        self.assertEqual(rows["Out call"].tolist(), [0, 0, 5, 0])

    def test_live_put(self):
        grid = figures.spot_grid(0.015, 0.1378).set_index(["leg", "spot"])
        out = grid.loc["Knock-out"]
        np.testing.assert_allclose(
            out + grid.loc["Knock-in"], grid.loc["Vanilla"], atol=1e-9, rtol=0
        )
        self.assertGreater(out.iloc[0].Delta, 0)
        self.assertLess(out.loc[100].Delta, 0)
        self.assertLess(out.loc[100].Vega, 0)

    def test_reject_stencil_across_barrier(self):
        with self.assertRaises(ValueError):
            figures.spot_grid(0.015, 0.1378, 0.25)

    def test_vendor_replay(self):
        rows = pd.read_csv("evidence/first_passage/calendar/vendor.csv")
        self.assertTrue(rows.matches_archive.all())
        self.assertEqual(rows.expiry_rows.sum(), 453)
        for column in ("unix_agrees", "rounded_dte_agrees"):
            self.assertTrue(rows[column].eq(rows.expiry_rows).all())

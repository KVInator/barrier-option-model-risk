import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from research.risk.greek_replay import pool
from research.risk.greek_review import surface
from research.risk.residual import INDEX, ROOT, assess
from research.risk.stencils import Node, Plan

REVIEW_ROOT = Path("evidence/greeks/review")


class Switches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        b = Node(100, 0.02, 0.01, 30 / 365, 0.04, 1, 0.04, 0, 0)
        plan = Plan(b)
        plan.pair("delta", 0.5, lambda h: replace(b, spot=100 + h))
        plan.pair("barrier", 0.5, lambda h: replace(b, shift=h))
        cls.x = plan.execute(100, 21, 21, 4096, 126, audit=True)
        cls.plain = plan.execute(100, 21, 21, 4096, 126)

    def test_unchanged(self):
        pd.testing.assert_frame_equal(self.plain, self.x[self.plain.columns])

    def test_switch_parity(self):
        x = self.x
        np.testing.assert_allclose(x.smooth_value + x.switch_value, x.value, atol=1e-12)
        np.testing.assert_allclose(
            x.groupby(["distance", "side", "right", "metric"]).switch_value.sum(),
            0,
            atol=1e-12,
        )

    def test_support(self):
        x = self.x
        self.assertTrue((x.paid_switches <= x.switches).all())
        self.assertTrue((x.largest_share.between(0, 1)).all())
        self.assertEqual(x.query("metric=='price'").switches.sum(), 0)
        self.assertGreater(x.paid_switches.sum(), 0)

    def test_wall_only(self):
        a = self.x.query("metric=='barrier'")
        self.assertEqual(a.strike_changes.sum(), 0)
        np.testing.assert_allclose(a.smooth_value, 0, atol=1e-12)


class Review(unittest.TestCase):
    def test_pool(self):
        x = pd.DataFrame(
            {
                "value": [1.0, 3.0],
                "paths": [10, 10],
                "se": [0.3, 0.4],
                "switch_value": [0, 0],
                "smooth_value": [1, 3],
                "largest_share": [0.2, 0.4],
                "paid_switches": [1, 2],
            }
        )
        y = pool(x)
        self.assertEqual((y.pooled, y.pooled_se, y.empirical, y.paid), (2, 0.25, 1, 3))

    def test_controls(self):
        c = pd.read_csv(REVIEW_ROOT / "coverage.csv")
        self.assertEqual(
            c.large.sum(), len(pd.read_csv(REVIEW_ROOT / "exceptions.csv"))
        )
        self.assertEqual(c.rows.sum(), 4032)

    def test_mesh(self):
        x = pd.read_csv(REVIEW_ROOT / "pilot_mesh.csv")
        self.assertEqual(len(x), 8)
        np.testing.assert_allclose(x.gap, x.value_fine - x.mesh24, atol=1e-12)

    def test_missing_surface(self):
        x = pd.read_csv("evidence/greeks/vega.csv")
        fits = pd.read_csv("evidence/greeks/fits.csv")
        self.assertEqual(len(surface(x, fits)), 24)
        with self.assertRaises(ValueError):
            surface(x, fits.iloc[:-1])


class Residual(unittest.TestCase):
    def test_complements(self):
        x = pd.read_csv(ROOT / "replication.csv").query("status=='unresolved'")
        self.assertEqual(len(x), 2)
        self.assertAlmostEqual(x.pooled.sum(), 0)
        self.assertEqual(x.date.nunique(), 1)

    def test_selection(self):
        x = pd.read_csv(ROOT / "mesh.csv").query("decision=='unresolved'")
        self.assertEqual((len(x), x.date.nunique(), set(x.side)), (6, 5, {"up"}))

    def test_budget(self):
        x = pd.read_csv(ROOT / "replication.csv")
        np.testing.assert_allclose(x.pooled, x.smooth + x.switching, atol=1e-12)
        self.assertEqual(len(x[x.paths == 1048576]), 7)

    def test_grid(self):
        x = pd.read_csv(ROOT / "mesh.csv").query("date=='2018-02-05'")
        mesh = x[INDEX].assign(
            anchor=x.mesh24, movement=x.mesh_move, small=x.mesh24, large=x.mesh24
        )
        mc = pd.concat(
            [x.assign(trial=i, bump=h) for i in range(4) for h in [0.25, 0.5, 1]]
        )
        self.assertEqual(len(assess(mc, mesh)), 8)
        with self.assertRaises(ValueError):
            assess(mc.iloc[:-1], mesh)

    def test_fit_dates(self):
        x = pd.read_csv(ROOT / "fits.csv")
        self.assertEqual(set(x[x.boundary].date), {"2015-08-24", "2018-02-05"})
        self.assertEqual(len(x), 54)

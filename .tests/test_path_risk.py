import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from research.risk.historical_risk import jobs
from research.risk.risk_design import ROOT
from research.risk.stencils import Node, Plan

BASE = Node(100, 0.03, 0.01, 30 / 365, 0.04, 2, 0.04, 0.35, -0.7)


class Design(unittest.TestCase):
    def test_count(self):
        rows = list(jobs(False))
        self.assertEqual(len(rows), 161)
        self.assertEqual(len({r[0] for r in rows}), 123)

    def test_unique_seeds(self):
        rows = list(jobs(False))
        self.assertEqual(len({r[6] + i for r in rows for i in [0, 1]}), 2 * len(rows))

    def test_years(self):
        d = pd.read_csv(ROOT / "design.csv")
        self.assertEqual(d.date.str[:4].nunique(), 11)
        self.assertEqual(d.deep.sum(), 6)

    def test_annual(self):
        x = pd.read_csv(ROOT / "annual.csv")
        self.assertEqual(x.dates.sum(), 2670)
        self.assertEqual(set(x.year[x.five_minus_ten < 0]), {2020, 2021, 2022})

    def test_bootstrap_reconciliation(self):
        x = pd.read_csv(ROOT / "annual.csv")
        b = pd.read_csv("evidence/attribution/intervals.csv")
        for col, name in [
            ("monitor", "total_monitor"),
            ("matching", "matching"),
            ("five_minus_ten", "total_5_minus_10"),
        ]:
            np.testing.assert_allclose(
                b.estimate[b.contrast == name], np.average(x[col], weights=x.dates)
            )

    def test_vega(self):
        self.assertAlmostEqual(BASE.vol(0.01).initial, 0.21**2)
        self.assertEqual(BASE.vol(0.01).theta, BASE.theta)

    def test_constant(self):
        self.assertAlmostEqual(replace(BASE, xi=0).vol(0.01).theta, 0.21**2)

    def test_domain(self):
        with self.assertRaises(ValueError):
            BASE.vol(-0.25)

    def test_correlation(self):
        plan = Plan(replace(BASE, rho=-0.98))
        plan.stresses()
        self.assertNotIn(("correlation", -0.05), plan.rows)
        self.assertIn(("correlation", 0.05), plan.rows)

    def test_weights(self):
        p = Plan(BASE)
        p.greeks(True)
        for (key, _), w in p.rows.items():
            self.assertAlmostEqual(sum(w.values()), float(key == "price"))

    def test_mixed(self):
        p = Plan(BASE)
        p.greeks(False)
        v = [n.spot * np.sqrt(n.initial) for n in p.nodes]
        self.assertAlmostEqual(
            sum(v[i] * w for i, w in p.rows["vanna", 0.005].items()), 1
        )


@unittest.skipUnless(Path("scratch/build/path_risk").exists(), "Build path_risk")
class Kernel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = Plan(BASE)
        p.greeks(False)
        p.stresses()
        cls.x = p.execute(100, 5, 20, 512, 71)

    def test_inout(self):
        x = self.x.groupby(["metric", "bump", "right", "distance", "side"]).value.sum()
        self.assertLess(x.groupby(level=[0, 1, 2]).std().max(), 1e-8)

    def test_touch(self):
        x = self.x.query(
            "metric=='spot' and bump==5 and side=='up' and distance==5 and leg=='out'"
        )
        y = self.x.query(
            "metric=='price' and side=='up' and distance==5 and leg=='out'"
        )
        np.testing.assert_allclose(x.value, -y.value)

    def test_geometry(self):
        y = self.x.query("metric=='barrier' and leg=='in'")
        self.assertTrue((y.value[y.side == "up"] <= 0).all())
        self.assertTrue((y.value[y.side == "down"] >= 0).all())

    def test_sparse(self):
        self.assertTrue(self.x.loc[self.x.support < 30, "half95"].isna().all())

    def test_duplicate_path(self):
        p = Plan(BASE)
        p.change("null", 1, BASE)
        y = p.execute(99, 4, 8, 80, 55).query("metric=='null'")
        self.assertTrue(y.value.eq(0).all() and y.se.eq(0).all())

    def test_invalid(self):
        with self.assertRaises(ValueError):
            Plan(BASE).execute(100, 3, 10, 50, 55)

    def test_invalid_parameter(self):
        with self.assertRaises(ValueError):
            Plan(replace(BASE, rho=2)).execute(100, 3, 9, 50, 55)


class Diagnostics(unittest.TestCase):
    def test_domain_exclusion(self):
        from research.risk.risk_tables import skipped_shocks

        p = Plan(replace(BASE, initial=0.048**2, rho=-0.98))
        p.stresses()
        rows = pd.DataFrame(list(p.rows) * 24, columns=["metric", "bump"])
        out = skipped_shocks(rows.assign(date="test", schedule="daily", model="Heston"))
        self.assertEqual(
            set(zip(out.metric, out.bump, strict=True)),
            {("vol", -0.05), ("correlation", -0.1), ("correlation", -0.05)},
        )

    def test_surface_pairing(self):
        x = pd.read_csv(ROOT / "vega.csv").pivot(
            index=["side", "right", "leg", "distance"], columns="metric", values="value"
        )
        np.testing.assert_allclose(x.surface - x.initial_vol, x.difference, atol=1e-11)

    def test_pooled_errors(self):
        d = pd.read_csv(ROOT / "delta.csv")
        np.testing.assert_allclose(
            (d.pooled - d.reference) / d.pooled_se, d.z, atol=1e-11
        )

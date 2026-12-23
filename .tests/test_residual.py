import unittest

import numpy as np
import pandas as pd

from research.risk.residual import INDEX, ROOT, assess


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

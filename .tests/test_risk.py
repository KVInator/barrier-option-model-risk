import subprocess
import unittest
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd

from research.validation.budget import verify
from research.validation.replicas import KEY, design
from research.validation.shocks import shifts


class DesignTests(unittest.TestCase):
    def test_stream_partition(self):
        streams = list(design("seeds"))
        self.assertEqual(len(streams), 640)
        self.assertEqual(len({x[5:7] for x in streams}), 640)
        other = [x[6] for x in design("grids")]
        self.assertEqual(len(set(other)), 232)
        self.assertTrue(set(other).isdisjoint(x[6] for x in streams))

    def test_incomplete_runs_rejected(self):
        frame = pd.DataFrame(
            [dict.fromkeys(KEY + ["scheme", "steps", "paths", "seed", "obs"], 1)]
        )
        with self.assertRaises(ValueError):
            verify(frame, "seeds")

    def test_initial_volatility_units(self):
        params = np.array([0.04, 2, 0.04, 0.3, -0.7])
        moves = list(shifts(params))
        self.assertEqual(len(moves), 10)
        self.assertAlmostEqual(moves[0][3][0], 0.19**2)
        self.assertAlmostEqual(moves[1][3][0], 0.21**2)
        self.assertEqual(params[0], 0.04)

    @unittest.skipUnless(Path("scratch/build/sensitivities").is_file(), "Build C++")
    def test_pathwise_greeks(self):
        raw = subprocess.check_output(
            [
                "scratch/build/sensitivities",
                ".03",
                ".04",
                "2",
                ".04",
                ".3",
                "-.7",
                "8192",
                "5",
            ],
            text=True,
        )
        d = pd.read_csv(StringIO(raw))
        self.assertEqual(len(d), 144)
        pairs = d.groupby(["obs", "side", "right", "distance", "bump"])[
            ["delta", "relative", "gamma", "barrier"]
        ].sum()
        np.testing.assert_allclose(pairs.delta, pairs.relative, atol=1e-12)
        np.testing.assert_allclose(pairs.barrier, 0, atol=1e-12)
        self.assertTrue((pairs.gamma >= -1e-12).all())
        self.assertTrue((d.query("side=='up' and leg=='out'").barrier >= 0).all())

    @unittest.skipUnless(Path("scratch/build/coupled").is_file(), "Build C++")
    def test_coupled_marginal_and_parity(self):
        args = [".03", ".04", "2", ".04", ".3", "-.7"]
        raw = subprocess.check_output(
            ["scratch/build/coupled", *args, "336", "4096", "9"], text=True
        )
        data = pd.read_csv(StringIO(raw))
        sums = data.groupby(["coarse", "right", "side"]).change.sum().unstack()
        np.testing.assert_allclose(sums.up, sums.down, atol=1e-12)
        self.assertEqual(len(data), 16)
        self.assertTrue(data.se.gt(0).all())
        from research.validation.replicas import simulate

        p = np.array([0.04, 2, 0.04, 0.3, -0.7])
        # Compare paired changes with independent marginal simulations.
        last = None
        for n in [21, 84, 336]:
            ref = simulate(
                ("case", 0.03, p, "fte", n, 32768, 42 + n, "standard")
            ).query("obs==21")
            if last is not None:
                pair = data.query("fine==@n")
                cols = ["right", "side", "leg"]
                old = last.set_index(cols)
                new = ref.set_index(cols)
                diff = pair.set_index(cols).sort_index()
                se = np.sqrt(new.se**2 + old.se**2 + diff.se**2)
                self.assertTrue(
                    ((new.mc - old.mc - diff.change).abs() <= 6 * se + 1e-12).all()
                )
            last = ref

    def test_retained_decisions(self):
        d = pd.read_csv("evidence/validation/robustness/budget.csv")
        self.assertEqual(len(d), 40)
        self.assertEqual(d.pde.count(), 16)
        self.assertFalse(
            d.loc[
                d.resolved,
                ["sampling_limited", "grid_sensitive", "pde_warning", "grid_sparse"],
            ]
            .any()
            .any()
        )
        self.assertTrue(d.loc[d.resolved, "same_sign"].all())
        self.assertTrue(d.loc[d.feller_sparse, "feller_se"].isna().all())

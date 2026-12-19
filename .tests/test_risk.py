import subprocess
import unittest
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd

from research.budget import verify
from research.replicas import KEY, design
from research.shocks import shifts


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

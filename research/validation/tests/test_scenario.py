"""Compare the flexible observation grid with independent and native controls."""

from unittest import TestCase

import numpy as np

from research.native import barrier_batch, scenario_paths
from research.pricing.reference import Case, analytical, quadrature


class ScenarioPaths(TestCase):
    def test_discrete_reference(self):
        case = Case(100, 100, 95, 105, 0.03, 0.01, 0.2, 30)
        exact = quadrature(case, 5, 192, analytical(case))
        for side, level in [("down", 95), ("up", 105)]:
            for right in ["put", "call"]:
                x, _ = scenario_paths(
                    [100, 0.03, 0.01, 30 / 365, 0.04, 2, 0.04, 0, 0],
                    "qem",
                    5,
                    65536,
                    42,
                    range(1, 6),
                    [100],
                    100,
                    level,
                    side,
                    right,
                )
                hit, pv, _ = x[:, 0].T
                for leg, active in [("in", hit), ("out", 1 - hit)]:
                    paid = active * pv
                    self.assertAlmostEqual(
                        paid.mean(),
                        exact[right, side, leg],
                        delta=5 * paid.std() / 256 + 1e-10,
                    )

    def test_schedule_and_entry(self):
        model = [100, 0.03, 0.01, 30 / 365, 0.04, 2, 0.04, 0.6, -0.7]
        args = (model, "fte", 10, 4096, 42)

        def run(closes):
            return scenario_paths(*args, closes, [95, 100], 100, 95, "down", "put")

        for bad in ([0, 10], [3, 3, 10], [5], []):
            with self.assertRaises(ValueError):
                run(bad)
        paths, trace = run([2, 4, 6, 8, 10])
        ref = (
            barrier_batch(*args, [100], [5], [5])
            .query("side=='down' and right=='put' and leg=='in'")
            .iloc[0]
        )
        self.assertTrue(paths[:, 0, 0].all())
        self.assertEqual(paths[:, 1, 0].sum(), ref.hits)
        self.assertAlmostEqual((paths[:, 1, 0] * paths[:, 1, 1]).mean(), ref.mc)
        self.assertEqual(trace[-1, 0] * np.exp(-0.03 * 30 / 365), paths[0, 1, 2])

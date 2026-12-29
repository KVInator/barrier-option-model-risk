import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr

from research.monitoring.hit_matching import Case, crossing, decompose
from research.monitoring.passage_scores import losses
from research.monitoring.physical import MODELS, History


class PassageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = pd.DataFrame(
            {"log_return": np.sin(np.arange(800) * 0.73) * 0.01, "VIX": 20.0},
            index=pd.bdate_range("2018-01-01", periods=800),
        )
        cls.panel["study_close"] = 100 * np.exp(cls.panel.log_return.cumsum())
        cls.panel["Low"] = cls.panel.study_close * 0.99
        cls.panel["High"] = cls.panel.study_close * 1.01

    def test_no_future_leakage(self):
        changed = self.panel.copy()
        changed.iloc[701:, 0] = 0.4
        a = History(self.panel).paths(700, 21, 100)
        b = History(changed).paths(700, 21, 100)
        np.testing.assert_array_equal(a, b)

    def test_terminal(self):
        h = History(self.panel)
        paths = h.paths(700, 21, 100)
        x = list(
            h.events(
                700,
                21,
                paths,
                [5],
                {"terminal": np.array([20]), "daily": np.arange(21)},
            )
        )
        for a, b in zip(x[:2], x[2:], strict=True):
            self.assertEqual(a[5], a[6])
            self.assertTrue(np.all(np.array(a[9:]) <= b[9:]))

    def test_one_step(self):
        case = Case(100, 100, 95, 105, 0.03, 0.01, 0.2, 30)
        p, _ = crossing(case, 1)
        for name, level, sign in [("down", 0.95, 1), ("up", 1.05, -1)]:
            self.assertAlmostEqual(
                p[name],
                ndtr(sign * np.log(level) / (0.2 * np.sqrt(case.years))),
                places=9,
            )

    def test_more_observations(self):
        c = Case(100, 100, 95, 105, 0.03, 0.01, 0.2, 30)
        for side in ["down", "up"]:
            self.assertGreater(crossing(c, 20)[0][side], crossing(c, 4)[0][side])

    def test_sparse(self):
        x = pd.DataFrame(
            [
                {
                    "leg": "in",
                    "Heston": 0,
                    "BS": 0.02,
                    "spot": 100,
                    "paths": 4096,
                    "positive": 0,
                    "days": 30,
                    "rate": 0.02,
                    "heston": 0,
                    "bs": 0.4,
                }
            ]
        )
        self.assertTrue(decompose(x).activation.isna().all())

    def test_scores(self):
        x = pd.DataFrame({k: [0.0, 1.0] for k in MODELS}).assign(hit=[0, 1], past=504)
        b, l = losses(x, 4096)
        self.assertTrue(np.isfinite(l).all())
        self.assertEqual(b.sum(), 0)

    def test_pilot_attribution(self):
        x = pd.read_csv("evidence/first_passage/pilot/payoff.csv")
        np.testing.assert_allclose(x.common, x.activation + x.conditional, atol=1e-10)
        self.assertEqual(x.rows.sum(), 1920)

    def test_register(self):
        x = pd.read_csv(Path("evidence/greeks/closure/register.csv"))
        self.assertEqual(x.outside.sum(), 4)
        self.assertEqual(len(x.query("decision=='unresolved'")), 2)

    def test_score_identity(self):
        x = pd.read_csv("evidence/first_passage/public/scores.csv")
        self.assertEqual(len(x), 1280)
        np.testing.assert_allclose(
            x.frequency - x.forecast, x.fit_error + x.recovery_error, atol=1e-12
        )
        self.assertTrue((x.recovered >= 0).all())

    def test_matched_intervals(self):
        import tempfile

        from research.monitoring.passage_scores import matched_tables

        x = pd.DataFrame({name: np.full(100, 0.2) for name in MODELS}).assign(
            rule="daily",
            side="down",
            distance=5,
            hit=0,
            terminal=0,
            extreme=0,
            vix=20,
            obs=21,
            observed=21,
            BS=0.2,
            Heston=0.3,
            heston_se=0.01,
            past=504,
            i=np.arange(100),
        )
        c = x.assign(
            schedule="daily",
            right="put",
            leg="in",
            conditional=0.1,
            activation=0.2,
            total=0.3,
        )
        with tempfile.TemporaryDirectory() as folder:
            matched_tables(x, c, Path(folder), 4096)
            result = pd.read_csv(Path(folder) / "measure_intervals.csv")
            self.assertEqual(len(result), 6)
            np.testing.assert_allclose(
                result.query("contrast=='H_minus_B'").estimate, 0.1
            )


class ScheduledHits(unittest.TestCase):
    def test_offsets_and_exact_touches(self):
        from research.monitoring.physical import PassageGrid

        paths = np.random.default_rng(812).normal(0, 0.05, (7, 101, 32))
        paths[:, 0] = 0
        paths[:, 0, 3] = np.log1p(-0.05)
        paths[:, 0, 7] = np.log1p(0.05)
        paths[:, 1, 22:] = 10
        grid = PassageGrid(paths, 21, [3, 5, 10])
        for indices in [np.array([3, 7, 20]), np.arange(21), np.array([20])]:
            observed = paths[:, :, indices]
            actual = grid.counts(indices)
            for i, level in enumerate([0.03, 0.05, 0.1]):
                np.testing.assert_array_equal(
                    actual[0, i], (observed.min(2) <= np.log1p(-level)).sum(1)
                )
                np.testing.assert_array_equal(
                    actual[1, i], (observed.max(2) >= np.log1p(level)).sum(1)
                )

    def test_invalid_offsets_and_paths(self):
        from research.monitoring.physical import PassageGrid

        paths = np.zeros((7, 2, 3))
        grid = PassageGrid(paths, 3, [5])
        for offsets in [[], [0], [-1, 2], [2, 2], [1, 0, 2], [0.0, 2.0], [2**32, 2]]:
            with self.subTest(offsets=offsets), self.assertRaises(ValueError):
                grid.counts(offsets)
        paths[0, 1, 2] = np.nan
        with self.assertRaises(ValueError):
            grid.counts([2])

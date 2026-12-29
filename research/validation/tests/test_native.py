"""Cross-check the native boundary against scalar prices and direct identities."""

from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase

import numpy as np
import pandas as pd

from research.monitoring.hit_matching import decompose
from research.native import barrier_batch, half_widths, monitored, pool_streams, weights

MODEL = [100, 0.03, 0.01, 30 / 365, 0.04, 2, 0.04, 0.9, -0.7]


def batch(**kwargs):
    args = dict(
        model=MODEL,
        scheme="qem",
        steps=42,
        paths=2048,
        seed=42,
        strikes=[100, 95, 100],
        distances=[3, 5],
        schedules=[1, 7, 21],
    )
    return barrier_batch(**(args | kwargs))


class CommonPaths(TestCase):
    def test_scalar_and_paired(self):
        for scheme in ("qem", "fte"):
            data = batch(scheme=scheme)
            base = data.query("strike_index==0").reset_index(drop=True)
            for i, strike in enumerate((100, 95, 100)):
                rows = data[data.strike_index == i].reset_index(drop=True)
                scalar = monitored(
                    MODEL, scheme, 42, 2048, 42, strike, [3, 5], [1, 7, 21]
                )
                pd.testing.assert_frame_equal(
                    rows[scalar.columns], scalar, check_exact=True
                )
                np.testing.assert_allclose(
                    rows.difference, rows.mc - base.mc, atol=1e-12
                )
                if strike == 100:
                    self.assertTrue(rows.difference_se.eq(0).all())
                active = np.where(rows.leg == "in", rows.hits, 2048 - rows.hits)
                np.testing.assert_allclose(
                    rows.conditional_pv.fillna(0) * active / 2048, rows.mc
                )
                self.assertTrue(rows.conditional_pv.isna().eq(active == 0).all())
                self.assertTrue(rows.mean_first_touch.isna().eq(rows.hits == 0).all())

    def test_touch_ordinal_counts_only_closes(self):
        # Nearly deterministic growth reaches 5% at the second of four closes.
        rows = batch(
            model=[100, 0.12, 0, 1, 1e-20, 2, 1e-20, 0, 0],
            steps=16,
            paths=64,
            schedules=[1, 4],
            distances=[5],
            strikes=[100],
        )
        up = rows.query("side=='up'")
        np.testing.assert_array_equal(up.mean_first_touch, np.where(up.obs == 1, 1, 2))
        self.assertTrue(rows.query("side=='down'").mean_first_touch.isna().all())

    def test_stream_isolation(self):
        with ThreadPoolExecutor(3) as pool:
            results = list(pool.map(lambda seed: batch(seed=seed), [21, 22, 21]))
        pd.testing.assert_frame_equal(results[0], results[2], check_exact=True)
        self.assertFalse(results[0].mc.equals(results[1].mc))

    def test_bad_inputs(self):
        for change in (
            dict(strikes=[]),
            dict(strikes=[95, np.nan]),
            dict(schedules=[2, 7]),
            dict(seed=-1),
            dict(seed=2**64),
            dict(steps=2**32),
            dict(paths=1),
            dict(model=MODEL[:-1]),
            dict(distances=[100]),
            dict(scheme="unknown"),
            dict(model=MODEL[:-1] + [1.01]),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                batch(**change)


class Statistics(TestCase):
    def test_replication(self):
        means = np.array([[1.0, 2.0, 6.0], [1.0, 1.0, 1.0]])
        se = np.array([[0.3, 0.4, 0], [0, 0, 0]])
        result = pool_streams(means, se)
        np.testing.assert_allclose(result[:, 0], means.mean(axis=1))
        np.testing.assert_allclose(result[:, 1], means.std(axis=1, ddof=1) / np.sqrt(3))
        np.testing.assert_allclose(result[:, 2], np.linalg.norm(se, axis=1) / 3)
        with self.assertRaises(ValueError):
            pool_streams(means, -se)

    def test_bumps_and_intervals(self):
        for bump in (0, np.nan, 1e-300):
            with self.assertRaises(ValueError):
                weights(2, bump)
        np.testing.assert_allclose(
            half_widths([0.1, 0.1, 0], [29, 30, 31], 1.96), [np.nan, 0.196, np.nan]
        )

    def test_activation_and_payoff(self):
        data = pd.DataFrame(
            dict(
                leg=["in", "out"],
                Heston=0.25,
                BS=0.5,
                spot=200,
                paths=4096,
                positive=80,
                days=30,
                rate=0,
                heston=4,
                bs=6,
            ),
            index=[7, 7],
        )
        x = decompose(data)
        np.testing.assert_allclose(x.mh, [8, 8 / 3])
        np.testing.assert_allclose(x.mb, [6, 6])
        np.testing.assert_allclose(x.activation, [-1.75, 13 / 12])
        np.testing.assert_allclose(x.activation + x.conditional, [-1, -1])
        with self.assertRaises(ValueError):
            decompose(data.assign(Heston=1.1))

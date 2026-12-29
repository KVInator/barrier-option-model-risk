import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd
import QuantLib as ql

from research.calibration.calibrate import Fourier, certify, predict
from research.calibration.reference import implied, independent
from research.calibration.validation import unpack


@unittest.skipUnless(
    any(Path("scratch/build").glob("libfourier.*")), "Build the Fourier library"
)
class FourierChecks(unittest.TestCase):
    def test_calls_and_puts(self):
        frame = pd.DataFrame(
            {
                "days": [30] * 3 + [180] * 3,
                "strike": [90.0, 100.0, 110.0] * 2,
                "forward": 100.0,
                "discount": 0.98,
            }
        )
        frame["k"] = np.log(frame.strike / frame.forward)
        for p in ([0.04, 2, 0.04, 0.3, -0.7], [0.2, 1, 0.05, 1.2, -0.5]):
            expected = independent(frame, p)
            actual = predict(frame, Fourier())(p)
            np.testing.assert_allclose(actual, expected, atol=1e-6, rtol=0)
            np.testing.assert_allclose(
                actual, predict(frame, Fourier(288))(p), atol=1e-6, rtol=0
            )

    def test_batch_matches_uneven_maturities(self):
        grid = pd.DataFrame(
            {
                "days": [21, 21, 90, 300, 300, 300],
                "forward": [98.0, 98.0, 99.0, 102.0, 102.0, 102.0],
                "discount": [0.999, 0.999, 0.995, 0.97, 0.97, 0.97],
                "k": [-0.02, 0.01, 0.0, -0.08, 0.02, 0.05],
            }
        )
        engine = Fourier()
        model = predict(grid, engine)
        params = [0.03, 3.0, 0.09, 0.7, -0.8]
        expected = np.concatenate(
            [
                engine.price(params, days / 365, g.k)
                * (g.forward.iloc[0] * g.discount.iloc[0])
                for days, g in grid.groupby("days")
            ]
        )
        grid.loc[0, "forward"] = 97
        with self.assertRaises(ValueError):
            predict(grid, engine)
        grid.loc[0, "k"] = 0.06
        np.testing.assert_allclose(model(params), expected, rtol=1e-14, atol=1e-14)
        with self.assertRaises(ValueError):
            model([0.04, np.inf, 0.04, 0.3, -0.7])

    def test_invalid(self):
        with self.assertRaises(ValueError):
            Fourier().price([0.04, 2, 0.04, 0, -0.7], 1, [0.0])


class SelectionTests(unittest.TestCase):
    def test_holdout_cannot_move_forward(self):
        from research.calibration.calibrate import select
        from research.data.market import NODES

        date = pd.Timestamp("2019-01-02")
        panel = pd.DataFrame(
            [{**dict.fromkeys(NODES, 1.0), "SPX": 100.0}], index=[date]
        )
        rows = []
        for days in [15, 30, 60, 90, 180, 270, 320]:
            for k in np.linspace(94, 106, 30):
                rows.append(
                    [
                        date,
                        date + pd.Timedelta(days, "D"),
                        100,
                        k,
                        99.9 - k,
                        100.1 - k,
                        2,
                        2.1,
                        2,
                        2.1,
                    ]
                )
        pairs = pd.DataFrame(
            rows,
            columns=[
                "date",
                "expiry",
                "spot",
                "strike",
                "lower",
                "upper",
                "call_bid",
                "call_ask",
                "put_bid",
                "put_ask",
            ],
        )
        before = select(pairs, panel, pd.DatetimeIndex([]))
        pairs.loc[4::5, ["lower", "upper"]] += 50
        after = select(pairs, panel, pd.DatetimeIndex([]))
        self.assertEqual(before.test.sum(), 30)
        np.testing.assert_array_equal(before.forward, after.forward)


class ReferenceRetry(unittest.TestCase):
    @patch("research.calibration.calibrate.independent")
    def test_other_failure_propagates(self, price):
        price.side_effect = [np.ones(1), RuntimeError("invalid model")]
        with self.assertRaisesRegex(RuntimeError, "invalid model"):
            certify(None, None, np.ones(1), {})
        self.assertEqual(price.call_count, 2)

    @patch("research.calibration.calibrate.independent")
    def test_unstable_reference(self, price):
        price.side_effect = [
            np.ones(1),
            RuntimeError("max number of iterations reached"),
            np.ones(1),
            np.array([1.0002]),
        ]
        with self.assertRaisesRegex(ValueError, "Unstable QuantLib"):
            certify(None, None, np.ones(1), {})

    @patch("research.calibration.calibrate.predict")
    @patch("research.calibration.calibrate.independent")
    def test_retry_keeps_repricing_gate(self, price, predict):
        price.side_effect = [
            np.ones(1),
            RuntimeError("max number of iterations reached"),
            np.ones(1),
            np.ones(1),
        ]
        predict.return_value.return_value = np.array([1.01])
        log = {}
        with self.assertRaisesRegex(ValueError, "Repricing gap"):
            certify(None, None, np.ones(1), log)
        self.assertEqual(log["reference_method"], "exp_sinh_1e-11")
        self.assertEqual(
            [c.kwargs["exp_sinh"] for c in price.call_args_list[-2:]], [1e-9, 1e-11]
        )


class Diagnostics(unittest.TestCase):
    def test_iv_roundtrip(self):
        for k, kind in [(90, ql.Option.Put), (110, ql.Option.Call)]:
            r = SimpleNamespace(
                days=365, forward=100, strike=k, discount=0.99, k=np.log(k / 100)
            )
            self.assertAlmostEqual(
                implied(r, ql.blackFormula(kind, k, 100.0, 0.2, 0.99)), 0.2
            )

    def test_restricted_variance(self):
        for ratio in [0, 0.5, 1]:
            p = unpack([0.04, 2, 0.04, ratio, -0.7])
            self.assertGreaterEqual(p[3], 0.03)
            self.assertLessEqual(p[3] ** 2, 2 * p[1] * p[2] + 1e-14)

    def test_numerical_gate(self):
        from research.calibration.calibrate import verify_prices

        zero = np.zeros(2)
        for gap in (0.007047588, 0.003403071, np.nan, np.inf):
            bad = np.array([0.0, gap])
            with self.assertRaises(ValueError):
                verify_prices(zero, zero, bad)
            with self.assertRaises(ValueError):
                verify_prices(zero, bad, zero)
        verify_prices(zero, zero, np.array([0.0, 0.001]))

    def test_snapshot_partitions(self):
        import pandas as pd

        fits = (
            pd.read_csv("evidence/validation/snapshots.csv")
            .set_index(["date", "objective"])
            .sort_index()
        )
        buckets = pd.read_csv("evidence/validation/mac/buckets.csv")
        for _, group in buckets.groupby("axis"):
            g = (
                group.assign(cost=group.mae * group.n, hits=group.inside * group.n)
                .groupby(["date", "objective"])
                .sum(numeric_only=True)
            )
            np.testing.assert_array_equal(g.n, fits.test_n)
            np.testing.assert_allclose(g.cost / g.n, fits.test_mae, atol=1e-7)
            np.testing.assert_allclose(g.hits, fits.inside_count)

import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from research.calibration.calibrate import Fourier, predict
from research.calibration.reference import independent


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

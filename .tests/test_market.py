import unittest

import numpy as np
import pandas as pd

from research.data.market import NODES, TENORS, curves, resolve


class SessionChecks(unittest.TestCase):
    def test_never_span_disputed_close(self):
        frame = pd.DataFrame(
            {
                "Close": [10, 11, 12, 13],
                "SPX": [10, 12, 13, 13],
                "SP500": [10, np.nan, 13, 13],
                "Low": 9,
                "High": 15,
            }
        )
        result = resolve(frame)
        self.assertEqual(result.study_close.iloc[2], 13)
        self.assertTrue(result.log_return.iloc[:3].isna().all())
        self.assertEqual(result.log_return.iloc[3], 0)

    def test_conflicting_range(self):
        df = pd.DataFrame(
            {"Close": [10], "SPX": [13], "SP500": [13], "Low": [9], "High": [11]}
        )
        self.assertTrue(resolve(df).study_close.isna().all())

    def test_lag_and_staleness(self):
        dates = pd.date_range("2020-01-01", periods=11)
        data = pd.DataFrame(
            [[2] * 4, [8] * 4, [1, 1, 1, np.nan]], index=dates[:3], columns=TENORS
        )
        result = curves(dates, data)
        self.assertTrue(pd.isna(result.rate_date.iloc[0]))
        self.assertAlmostEqual(result.df12m.iloc[1], 1 / 1.01**2)
        self.assertEqual(result.rate_date.iloc[3], dates[1])
        self.assertTrue(result[NODES].iloc[-1].isna().all())

import unittest

import numpy as np
import pandas as pd
from scipy import stats

from research.distributions.evaluate import interval
from research.distributions.families import FAMILIES, Fit, fit, objective
from research.distributions.forecast import ks, predict, tasks
from research.distributions.returns import transform


class DistributionTests(unittest.TestCase):
    def setUp(self):
        self.x = np.random.default_rng(712).standard_t(4, 400)
        self.panel = pd.DataFrame(
            {"log_return": self.x, "VIX": np.arange(1, 401)},
            index=pd.bdate_range("2020-01-06", periods=400),
        )

    def test_likelihood(self):
        for params, law in [
            ([1.8, 0.3, np.log(0.4)], stats.t(1.8, 0.3, 0.4)),
            ([-0.7, 1.6, 0.3, np.log(0.4)], stats.johnsonsu(-0.7, 1.6, 0.3, 0.4)),
        ]:
            self.assertAlmostEqual(
                objective(params, self.x), -law.logpdf(self.x).mean(), places=12
            )

    def test_scoring_units(self):
        frame = transform(self.panel)["scaled"]
        model = Fit("Gaussian", (0, 1))
        scores = predict(model, frame)
        np.testing.assert_allclose(
            scores.logscore, stats.norm.logpdf(frame.r, scale=frame.scale)
        )
        np.testing.assert_allclose(scores.q1, stats.norm.ppf(0.01) * frame.scale)

    def test_ks(self):
        for name in FAMILIES:
            model = fit(name, self.x)
            self.assertAlmostEqual(
                ks(self.x, model.law), stats.kstest(self.x, model.law.cdf).statistic
            )

    def test_bad_sample(self):
        for bad in [np.ones(100), np.array([np.nan] * 40), np.arange(20)]:
            with self.assertRaises(ValueError):
                fit("Student", bad)

    def test_no_lookahead(self):
        t = self.panel.index[100]
        first = transform(self.panel)["scaled"].loc[t]
        self.panel.loc[t, ["log_return", "VIX"]] = [3, 1]
        second = transform(self.panel)["scaled"].loc[t]
        self.assertEqual(first.scale, second.scale)
        self.assertEqual(first.vix, second.vix)

    def test_missing_session(self):
        self.panel.iloc[6, 0] = np.nan
        result = transform(self.panel)
        self.assertNotIn(self.panel.index[9], result["weekly"].index)
        self.assertNotIn(self.panel.index[21], result["scaled"].index)

    def test_training_precedes_test(self):
        x = pd.concat([self.panel] * 4, ignore_index=True)
        x.index = pd.bdate_range("2010-01-01", periods=len(x))
        seen = {}
        for series, size, train, test in tasks(transform(x)):
            self.assertEqual(len(train), size)
            self.assertLess(train.index.max(), test.index.min())
            seen.setdefault((series, size), []).extend(test.index)
        self.assertEqual(seen["daily", 252], seen["scaled", 1260])
        self.assertEqual(len(set(seen["daily", 252])), len(seen["daily", 252]))

    def test_block_bootstrap(self):
        np.testing.assert_allclose(interval(np.ones(106), 21), [1, 1])

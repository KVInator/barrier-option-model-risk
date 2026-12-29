"""Special cases and an independent two-observation integration."""

import subprocess
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import QuantLib as ql
from scipy.integrate import quad
from scipy.stats import norm

from research.pricing.convergence import paired, summarize
from research.pricing.heston import PROFILES, STRIKES, reference
from research.pricing.reference import Case, analytical, quadrature
from research.validation.mesh import CONTROL, MESHES, solve


class ReferenceChecks(unittest.TestCase):
    def setUp(self):
        self.case = Case(100, 100, 90, 110, 0.03, 0.01, 0.25, 365)
        self.plain = analytical(self.case)

    def test_terminal_monitoring(self):
        result = quadrature(self.case, 1, 128, self.plain)
        for right, side in [("call", "down"), ("put", "up")]:
            self.assertAlmostEqual(result[right, side, "in"], 0, places=9)
            self.assertAlmostEqual(
                result[right, side, "out"], self.plain[right, side, "vanilla"], places=9
            )

    def test_conditional_vanilla(self):
        c = self.case
        sigma = c.vol * np.sqrt(0.5)
        mu = (c.rate - c.dividend) * 0.5 - 0.5 * sigma**2

        def integrand(z):
            spot = c.spot * np.exp(mu + sigma * z)
            d2 = (np.log(spot / c.strike) + mu) / sigma
            vanilla = spot * np.exp(-c.dividend * 0.5) * norm.cdf(
                d2 + sigma
            ) - c.strike * np.exp(-c.rate * 0.5) * norm.cdf(d2)
            return np.exp(-c.rate * 0.5) * norm.pdf(z) * vanilla

        bound = (np.log(c.low / c.spot) - mu) / sigma
        reference = quad(integrand, bound, 12, epsabs=1e-11, epsrel=1e-11)[0]
        result = quadrature(c, 2, 128, self.plain)
        self.assertAlmostEqual(reference, result["call", "down", "out"], places=9)

    def test_nested_monitoring(self):
        sparse = quadrature(self.case, 3, 128, self.plain)
        dense = quadrature(self.case, 12, 128, self.plain)
        for right in ("call", "put"):
            for side in ("down", "up"):
                k = (right, side, "out")
                self.assertLessEqual(self.plain[k], dense[k] + 1e-10)
                self.assertLessEqual(dense[k], sparse[k] + 1e-10)
                self.assertAlmostEqual(
                    dense[k] + dense[right, side, "in"],
                    self.plain[right, side, "vanilla"],
                )


class HestonReference(unittest.TestCase):
    def test_dividend_parity_and_settings(self):
        today = ql.Settings.instance().evaluationDate
        case = Case(100, 100, 95, 105, 0.03, 0.02, 0.2, 90)
        for params in PROFILES.values():
            prices = reference(case, params, 192)
            forward = case.spot * np.exp(-case.dividend * case.years)
            expected = forward - np.array(STRIKES) * np.exp(-case.rate * case.years)
            np.testing.assert_allclose(
                prices[::2] - prices[1::2], expected, atol=1e-10, rtol=0
            )
            self.assertEqual(today, ql.Settings.instance().evaluationDate)


@unittest.skipUnless(Path("scratch/build/pde").is_file(), "Build the PDE benchmark")
class MeshTests(unittest.TestCase):
    def test_constant_controls(self):
        c = Case(100, 100, 95, 105, 0.03, 0, 0.2, 30)
        plain = analytical(c)
        results = {}
        for n in [0, 21]:
            results[n] = solve(0.03, CONTROL, n, MESHES["medium"])
            ref = quadrature(c, n, 192, plain) if n else plain
            for (s, r), value in results[n].items():
                self.assertAlmostEqual(value, ref[r, s, "out"], delta=0.005)
        for k in results[0]:
            self.assertLess(results[0][k], results[21][k])

    def test_incompatible_grid(self):
        with self.assertRaises(subprocess.CalledProcessError):
            solve(0.03, CONTROL, 13, MESHES["medium"])


class ConvergenceTests(unittest.TestCase):
    def setUp(self):
        self.runs = pd.DataFrame(
            {
                "date": "example",
                "steps": 5,
                "right": "call",
                "side": "down",
                "leg": "out",
                "paths": 4096,
                "seed": [1, 2, 3],
                "grid": [5.0, 6.0, 7.0],
                "bridge": [3.0, 4.0, 5.0],
                "grid_se": [0.0, 1.0, 1.0],
                "bridge_se": 1.0,
                "grid_positive": 40,
                "bridge_positive": [29, 30, 31],
                "discrete": 6.0,
                "continuous": 4.0,
            }
        )

    def test_matching_references_and_invalid_intervals(self):
        summary, detail = summarize(self.runs)
        for table in (summary, detail):
            for row in table.itertuples():
                self.assertAlmostEqual(row.rmse, (2 / 3) ** 0.5)
                self.assertAlmostEqual(row.mean_error, 0)
                self.assertEqual(row.reported, 2)
                self.assertEqual(row.covered, 2)

    def test_shared_noise_cancels(self):
        row = paired(self.runs).iloc[0]
        self.assertEqual(row.target, 2)
        self.assertEqual(row.estimate, 2)
        self.assertEqual(row.lower, row.upper)

    def test_missed_intervals(self):
        self.runs["continuous"] = 10.0
        summary, _ = summarize(self.runs)
        self.assertEqual(summary.set_index("method").loc["bridge", "covered"], 0)

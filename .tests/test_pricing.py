"""Special cases and an independent two-observation integration."""

import unittest

import numpy as np
from scipy.integrate import quad
from scipy.stats import norm

from research.pricing.reference import Case, analytical, quadrature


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

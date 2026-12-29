from dataclasses import replace
from unittest import TestCase

import numpy as np
import pandas as pd

from research.risk.scenario import Experiment, Scenario, run

BASE = Scenario(
    100,
    100,
    95,
    30,
    "down",
    "call",
    "out",
    0.03,
    0.01,
    0.2,
    0.04,
    2,
    0.04,
    0.3,
    -0.7,
    2048,
    42,
    "qem",
    None,
    (1, 2),
    "daily",
    (),
    1,
    0.01,
    -0.08,
    0.15,
)


class ExperimentChecks(TestCase):
    def test_inputs(self):
        for change in (
            {"seed": -1},
            {"v0": 0},
            {"days": 0},
            {"vol": np.nan},
            {"rho": 1},
            {"spot_bump": 50},
            {"vol_bump": 0.2},
            {"steps": 22},
            {"refinements": (1, 1)},
            {"monitoring": "custom", "custom": (3, 4)},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(BASE, **change)
        self.assertEqual(
            replace(BASE, monitoring="custom", custom=(3, 42)).closes("custom", 2),
            [6, 84],
        )

    def test_propagation(self):
        def value(c, model="Heston"):
            return Experiment(c, model).valuation(c.monitoring)[0]

        first = value(BASE)
        for change in (
            {"spot": 99},
            {"level": 96},
            {"strike": 101},
            {"right": "put"},
            {"side": "up", "level": 105},
            {"leg": "in"},
            {"days": 40, "steps": None},
            {"rate": 0.04},
            {"dividend": 0.02},
            {"v0": 0.05},
            {"kappa": 4},
            {"theta": 0.05},
            {"xi": 0.8},
            {"rho": -0.3},
            {"paths": 1024},
            {"seed": 43},
            {"scheme": "fte"},
            {"steps": 84},
            {"monitoring": "weekly"},
            {"monitoring": "custom", "custom": (3, 42)},
        ):
            with self.subTest(change=change):
                self.assertNotEqual(
                    first["price"], value(replace(BASE, **change))["price"]
                )
        changed = replace(BASE, vol=0.25)
        self.assertEqual(first, value(changed))
        self.assertNotEqual(value(BASE, "BS")["price"], value(changed, "BS")["price"])
        self.assertAlmostEqual(
            value(replace(BASE, xi=0))["price"], value(BASE, "BS")["price"]
        )

    def test_tables(self):
        results = run(BASE, {"level": 100})
        p = results["prices"]
        np.testing.assert_allclose(p.knock_in + p.knock_out, p.vanilla)
        self.assertTrue(p.loc[p.scenario == "alternative", "price"].eq(0).all())
        for model in ["BS", "Heston"]:
            grid = results["monitoring"].query("model==@model and steps==42")
            self.assertTrue(grid.hit.is_monotonic_increasing)
            self.assertTrue(grid.price.is_monotonic_decreasing)
        other = run(
            replace(
                BASE, spot_bump=0.5, vol_bump=0.005, spot_shock=-0.02, rho_shift=0.2
            ),
            {},
        )
        for metric in ["delta", "gamma", "vega"]:
            self.assertFalse(np.allclose(other["prices"][metric], p[metric][:2]))
        self.assertFalse(np.allclose(other["stress"].change, results["stress"].change))
        pd.testing.assert_frame_equal(other["trace"], results["trace"])

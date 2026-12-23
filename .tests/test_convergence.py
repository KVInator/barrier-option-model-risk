"""Check reference assignment, uncertainty and paired observations."""

import unittest

import pandas as pd

from research.pricing.convergence import paired, summarize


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

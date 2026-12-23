import subprocess
import unittest
from functools import partial
from unittest.mock import patch

import numpy as np
from scipy.special import ndtr

from research.monitoring.calendar_check import simulate
from research.monitoring.physical import History


class CalendarTests(unittest.TestCase):
    bs = (0.03, 0.01, 0.04, 1, 0.04, 0, 0)

    def test_equal_masks(self):
        for model in [self.bs, [0.03, 0.01, 0.04, 2, 0.02, 0.7, -0.6]]:
            x = simulate(model, 30, 3, [10, 20, 30], 40, 4, 4096)
            np.testing.assert_array_equal(x.actual, x.uniform)
            self.assertTrue((x[["shift", "paired_se"]] == 0).all().all())

    def test_terminal(self):
        x = simulate(self.bs, 30, 1, [30], 104, 1, 65536)
        z = np.log([0.95, 1.05]) / (0.2 * np.sqrt(30 / 365))
        self.assertTrue(
            (abs(x.actual - [ndtr(z[0]), ndtr(-z[1])]) < 5 * x.actual_se).all()
        )

    def test_nested(self):
        x = simulate(self.bs, 30, 1, [2, 6, 10, 30], 81, 2, 4096)
        self.assertTrue((x["shift"] > 0).all())
        np.testing.assert_allclose(x["shift"], x.actual - x.uniform)
        np.testing.assert_allclose(x.paired_se**2, x["shift"] * (1 - x["shift"]) / 4095)

    def test_invalid_dates(self):
        capture = partial(subprocess.check_output, stderr=subprocess.PIPE)
        with patch(
            "research.monitoring.calendar_check.subprocess.check_output", capture
        ):
            for dates in [[1, 1, 30], [0, 30], [2, 12], [31], [4, 3, 30]]:
                with self.assertRaises(subprocess.CalledProcessError) as error:
                    simulate(self.bs, 30, 3, dates, 1, 1, 100)
                expected = (
                    "Expiry must be a session"
                    if dates == [2, 12]
                    else "Unordered close"
                )
                self.assertIn(expected, error.exception.stderr)

    def test_floor(self):
        for floor in [2, 6, np.nan]:
            with self.assertRaises(ValueError):
                History(None, floor=floor)

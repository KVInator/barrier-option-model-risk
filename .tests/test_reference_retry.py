import unittest
from unittest.mock import patch

import numpy as np

from research.calibration.calibrate import certify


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

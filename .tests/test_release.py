import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

from research.release import (
    EVIDENCE,
    compare_history,
    main,
    parity,
    reconcile,
    verify_files,
)
from research.workbook import NotebookRun


class ReleaseTests(unittest.TestCase):
    def test_frozen_results(self):
        self.assertEqual(len(reconcile()), 64)

    def test_evidence_drift(self):
        for actual in ({}, {"a": "changed"}, {"a": "1", "b": "2"}):
            with self.assertRaises(ValueError):
                verify_files({"a": "1"}, actual)

    def test_independent_parity(self):
        prices = pd.read_csv(EVIDENCE / "pricing/prices.csv")
        prices.loc[1, "mc"] += 0.001
        with self.assertRaises(AssertionError):
            parity(prices)

    def test_calibration_drift(self):
        with TemporaryDirectory() as folder:
            data = pd.read_csv(EVIDENCE / "history/objectives.csv")
            data.loc[0, "rho"] += 0.01
            data.to_csv(Path(folder) / "objectives.csv", index=False)
            with self.assertRaises(AssertionError):
                compare_history(Path(folder), True)

    def test_scenario_isolation(self):
        for run in (
            NotebookRun("full"),
            NotebookRun("published", 0.2),
            NotebookRun("interactive", float("nan")),
            NotebookRun("interactive", -0.1),
        ):
            with self.assertRaises(ValueError):
                run.overrides()
        self.assertIn("0.25", NotebookRun("interactive", 0.25).overrides())

    @patch("research.release.reconcile", return_value="expected")
    @patch("research.release.replay")
    def test_missing_panel(self, replay, _):
        with (
            patch("sys.argv", ["release", "public"]),
            patch("sys.stderr"),
            self.assertRaises(SystemExit),
        ):
            main()
        replay.assert_not_called()

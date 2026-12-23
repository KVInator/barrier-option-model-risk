import unittest
from importlib.util import find_spec
from unittest.mock import patch

from research.workbook import BINARY, PANEL, prepare


class TestWorkbook(unittest.TestCase):
    def test_public_evidence(self):
        self.assertEqual(len(prepare("published").verify()), 64)

    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            prepare("refresh")

    @patch(
        "research.workbook.record",
        return_value={
            "manifest": "f",
            "panel": "a",
            "panel_sha256": "b",
            "audit": {"manifest": "f"},
        },
    )
    @patch("research.workbook.digest", return_value="f")
    def test_reject_different_panels(self, *_):
        with self.assertRaisesRegex(ValueError, "Different market panel"):
            prepare("published").verify()

    @patch("research.workbook.subprocess.run")
    @patch("pathlib.Path.is_file", return_value=True)
    def test_archive_required(self, _, run):
        with self.assertRaises(ValueError):
            prepare("full")
        run.assert_not_called()

    @patch("research.workbook.subprocess.run")
    @patch("pathlib.Path.is_file", return_value=True)
    @patch("sys.stdout")
    def test_reproduction_plan(self, _stdout, _, run):
        result = prepare("full", ".")
        self.assertEqual(result.audit, PANEL.parent)
        calls = [call.args[0] for call in run.call_args_list]
        self.assertEqual(
            [cmd[3].split(".")[-1] for cmd in calls],
            [
                "download",
                "audit",
                "diagnose",
                "study",
                "study",
                "passage",
                "benchmark",
                "convergence",
                "heston",
                "calibrate",
                "validation",
                "model_risk",
                "robustness",
            ],
        )
        for command in calls:
            self.assertIsNotNone(find_spec(command[3]), command[3])
        self.assertIn("--finite-variance", calls[4])
        self.assertTrue(all(PANEL in cmd for cmd in calls[3:]))
        self.assertEqual(result.pricing.parent, BINARY.parent.parent)

import sys
import unittest
from importlib import metadata
from importlib.util import find_spec
from unittest.mock import patch

from research.preflight import check_dependencies
from research.workbook import BINARY, PANEL, NotebookRun, prepare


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


class DependencyTests(unittest.TestCase):
    def test_installed_runtime(self):
        check_dependencies()

    @patch("research.preflight.metadata.version")
    def test_report_all_failures(self, version):
        def installed(name):
            if name == "nbformat":
                raise metadata.PackageNotFoundError(name)
            return "0"

        version.side_effect = installed
        with self.assertRaises(SystemExit) as caught:
            NotebookRun().execute()
        message = str(caught.exception)
        self.assertIn("nbformat", message)
        self.assertIn("is missing", message)
        self.assertIn("nbclient", message)
        self.assertIn("found 0", message)
        self.assertIn(sys.executable, message)
        self.assertIn("pip install -r requirements.txt", message)

    def test_kernel_uses_active_python(self):
        import nbformat

        cell = nbformat.v4.new_code_cell('mode = "published"')
        book = nbformat.v4.new_notebook(cells=[cell])

        def inspect(client):
            manager = client.create_kernel_manager()
            self.assertEqual(manager.kernel_spec.argv[0], sys.executable)
            client.nb.cells[0].execution_count = 1

        with (
            patch("nbformat.read", return_value=book),
            patch("nbclient.NotebookClient.execute", inspect),
        ):
            NotebookRun().execute()

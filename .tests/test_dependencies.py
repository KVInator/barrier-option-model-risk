import sys
import unittest
from importlib import metadata
from unittest.mock import patch

from research.preflight import check_dependencies
from research.workbook import NotebookRun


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

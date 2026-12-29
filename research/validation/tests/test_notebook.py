import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

from research.notebook import fingerprint, reproduce, save, selections


class NotebookControls(unittest.TestCase):
    def test_history(self):
        args = ("20-30", "daily", "down", "call", "out", 5)
        x = selections("2019-01-01", "2019-02-28", *args)
        self.assertEqual(len(x["fits"]), 40)
        self.assertEqual(x["selected"].iloc[0].distance, 5)
        other = selections(
            "2020-01-01", "2020-12-31", "40+", "weekly", "up", "put", "in", 10
        )
        for key in x:
            self.assertFalse(x[key].equals(other[key]))
        with self.assertRaises(ValueError):
            selections("2012-01-01", "2012-03-01", *args)

    def test_export(self):
        with (
            TemporaryDirectory() as temp,
            patch("research.notebook.workspace", return_value=Path(temp)),
        ):
            config = {"mode": "published"}
            folder = save(config, {"values": pd.DataFrame({"x": [1.25]})}, [b"figure"])
            meta = json.loads((folder / "run.json").read_text())
            self.assertEqual(meta["sha256"], fingerprint(config))
            self.assertEqual(set(meta["files"]), {"values.csv", "figure-01.png"})

    @patch("research.notebook.subprocess.run")
    def test_private_inputs_before_execution(self, launch):
        for stages in ((), ("probabilities",), ("pricing",)):
            with self.assertRaises(ValueError):
                reproduce("missing", None, "pilot", stages, 2)
        launch.assert_not_called()

    def test_snapshot(self):
        from research.notebook import published_scenario
        from research.risk.scenario import Experiment

        case, alternative, tables = published_scenario()
        self.assertEqual(alternative, {"level": 95.0})
        prices = tables["prices"]
        for model in ("BS", "Heston"):
            actual, _ = Experiment(case, model).valuation(case.monitoring)
            baseline = prices[
                (prices.model == model) & (prices.scenario == "base")
            ].iloc[0]
            for key in ("price", "hit", "vanilla", "se"):
                self.assertAlmostEqual(actual[key], baseline[key], places=9)

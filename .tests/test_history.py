import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from research.calibration.calibrate import NAMES, Fourier
from research.calibration.history import checksum, load_month
from research.pricing.baseline import reference


class HistoricalCalibration(unittest.TestCase):
    def test_mac_sessions(self):
        daily = pd.read_csv("evidence/unified/daily.csv", index_col="date")
        pd.testing.assert_frame_equal(
            daily, reference()[daily.columns], check_dtype=False, check_exact=True
        )
        self.assertEqual(pd.read_csv("evidence/unified/cells.csv").rows.sum(), 3312)

    def test_checkpoint(self):
        rows = [{"date": "2019-01-02", "status": "excluded", "fits": []}]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "month.json"
            record = {"identity": {}, "sessions": rows, "checksum": checksum(rows)}
            path.write_text(json.dumps(record))
            dates = ["2019-01-02"]
            self.assertEqual(load_month(path, {}, dates), rows)
            for key, scope in [({"panel": "changed"}, dates), ({}, [])]:
                with self.assertRaises(ValueError):
                    load_month(path, key, scope)
            rows[0]["status"] = "accepted"
            for stamp in (record["checksum"], checksum(rows)):
                record["checksum"] = stamp
                path.write_text(json.dumps(record))
                with self.assertRaises(ValueError):
                    load_month(path, {}, dates)

    @unittest.skipUnless(
        any(Path("scratch/build").glob("libfourier.*")), "Build Fourier"
    )
    def test_mutable_grid(self):
        params = (
            pd.read_csv("evidence/unified/objectives.csv")
            .iloc[0][NAMES]
            .to_numpy(float)
        )
        model = Fourier()
        strikes = np.linspace(-0.08, 0.08, 31)
        initial = model.price(params, 0.5, strikes)
        strikes[:] = strikes[::-1]
        np.testing.assert_allclose(
            model.price(params, 0.5, strikes), initial[::-1], atol=1e-13, rtol=0
        )
        model.u[:] = model.u[::-1]
        model.w[:] = model.w[::-1]
        np.testing.assert_allclose(
            model.price(params, 0.5, strikes), initial[::-1], atol=1e-13, rtol=0
        )

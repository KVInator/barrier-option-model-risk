import unittest

import numpy as np
import pandas as pd

from research.calibration.fit_review import (
    KEY,
    NAMES,
    baseline,
    differences,
    known_pilot,
    pilot_difference,
)
from research.calibration.identification import geometry, variance
from research.calibration.stability import ROOT, inputs, simulate, summarize


class StabilityTests(unittest.TestCase):
    def test_archived_drift(self):
        fits = pd.read_csv(ROOT / "pilot.csv", float_precision="round_trip").assign(
            status="accepted"
        )
        report = differences(fits, baseline(True))
        self.assertEqual(
            report.status.value_counts().to_dict(), {"PASS": 24, "NUMERICAL DRIFT": 56}
        )
        details = {
            str(k): {"holdout": True, "max_barrier_change": r.prior}
            for k, r in fits.dropna().set_index(KEY).iterrows()
        }
        self.assertTrue(known_pilot(fits, details))
        fits.loc[0, "rho"] += 1e-6
        self.assertFalse(known_pilot(fits, details))
        self.assertFalse(known_pilot(fits, {}))

    def test_pilot_csv_precision(self):
        fits = pd.read_csv(ROOT / "pilot.csv", float_precision="round_trip")
        expected = fits.set_index(KEY).sort_index()
        fits.loc[0, "kappa"] = np.nextafter(fits.loc[0, "kappa"], np.inf)
        self.assertIsNone(pilot_difference(fits.iloc[::-1], expected))
        for field, change in [
            ("test_n", 1e-13),
            ("rho", 1e-10),
            ("theta", np.nan),
            ("xi", np.inf),
        ]:
            with self.subTest(field=field):
                altered = fits.copy()
                altered[field] = altered[field].astype(float)
                altered.loc[0, field] += change
                self.assertIn(field, pilot_difference(altered, expected))
        self.assertIn("keys", pilot_difference(fits.iloc[1:], expected))

    def test_identical_models(self):
        row = inputs().iloc[0].copy()
        for name in NAMES:
            row[name] = row[name + "_old"]
        legs = simulate((row, 1, 5, 65536, 982))
        self.assertEqual(len(legs), 48)
        self.assertTrue(
            legs[["delta", "se", "switches", "paid_switches"]].eq(0).all().all()
        )
        self.assertTrue(summarize(legs).half95.isna().all())

    def test_complementary_changes(self):
        legs = simulate((inputs().iloc[1], 1, 5, 65536, 982))
        pairs = legs.groupby(["paths", "right", "side", "schedule"]).delta.sum()
        for _, g in pairs.groupby(level=[0, 1]):
            np.testing.assert_allclose(g, g.iloc[0], atol=1e-13)

    def test_geometry(self):
        p = np.array([1.0, 2.0])
        g = geometry(lambda x: x, p, np.array([2.0, 2.0]), 1.0)
        self.assertAlmostEqual(g["condition"], 2)
        self.assertAlmostEqual(g["weak_share"], 1)
        self.assertAlmostEqual(variance([0.1, 0, 0.04], 30), 0.1)

    def test_restore_skips_network(self):
        from unittest.mock import patch

        from research.data import download

        with (
            patch("sys.argv", ["download", "--frozen", "local"]),
            patch.object(download, "restore") as restore,
            patch.object(download, "digest", return_value="changed"),
            patch.object(download, "fetch") as fetch,
            self.assertRaises(ValueError),
        ):
            download.main()
        restore.assert_called_once()
        fetch.assert_not_called()

    def test_frozen_analysis(self):
        peaks = pd.read_csv(ROOT / "peaks.csv")
        g = pd.read_csv(ROOT / "geometry.csv")
        self.assertEqual(g.drift.sum(), 56)
        self.assertLess((g.condition / g.condition_half - 1).abs().max(), 1e-6)
        self.assertEqual(len(peaks), 154)
        self.assertEqual(len(peaks[peaks.paths == 262144]), 14)
        self.assertEqual(set(peaks.seed), {982, 1982})
        self.assertTrue(peaks.loc[~peaks.supported, "half95"].isna().all())

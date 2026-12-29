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
    @patch("sys.stdout")
    def test_frozen_results(self, _stdout):
        self.assertEqual(len(reconcile()), 64)

    def test_shared_evidence_populations(self):
        studies = {
            "validation/integration": {"grid": 2, "holdout": 2},
            "validation/orders": {"pilot": 32, "snapshots": 40},
            "validation/shocks": {"pilot": 96, "snapshots": 120},
            "validation/controls": {"reference": 10, "mac": 10},
            "first_passage/calendar/comparison": {"pilot": 12, "historical": 12},
            "first_passage/forecast_alignment": {"pilot": 18, "historical": 18},
            "first_passage/forecast_regimes": {"pilot": 36, "historical": 48},
            "model_risk/review/refit_effects": {"primary": 18, "parent": 18},
            "greeks/review/surface": {"pilot": 72, "review": 144, "expanded": 432},
        }
        for table, expected in studies.items():
            with self.subTest(table=table):
                data = pd.read_csv(EVIDENCE / f"{table}.csv")
                counts = data.study.value_counts(dropna=False)
                self.assertEqual(counts.to_dict(), expected)

    def test_evidence_drift(self):
        for actual in ({}, {"a": "changed"}, {"a": "1", "b": "2"}):
            with self.assertRaises(ValueError):
                verify_files({"a": "1"}, actual)

    def test_independent_parity(self):
        prices = pd.read_csv(EVIDENCE / "pricing/prices.csv")
        prices.loc[1, "mc"] += 0.001
        with self.assertRaises(AssertionError):
            parity(prices)

    @patch("sys.stdout")
    def test_calibration_drift(self, _stdout):
        with TemporaryDirectory() as folder:
            data = pd.read_csv(EVIDENCE / "calibration/history/objectives.csv")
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
    @patch("sys.stdout")
    def test_missing_panel(self, _stdout, replay, _):
        with (
            patch("sys.argv", ["release", "public"]),
            patch("sys.stderr"),
            self.assertRaises(SystemExit),
        ):
            main()
        replay.assert_not_called()

    def test_all_recovery_keys_require_review(self):
        from research.calibration.fit_review import KEY, NAMES, baseline, differences

        frozen = baseline(False)
        actual = frozen[KEY + NAMES].assign(status="accepted")
        report = differences(actual, frozen)
        self.assertEqual(
            report.status.value_counts().to_dict(),
            {"PASS": 5424, "PENDING RECOVERY": 6},
        )

    def test_treasury_join(self):
        import subprocess

        from research.data.download import fetch

        def request(url, path):
            if "," in url:
                raise subprocess.CalledProcessError(22, "curl")
            path.write_text(
                f"observation_date,{path.name}\n2012-12-31,1\n2023-12-29,2\n"
            )

        with (
            TemporaryDirectory() as temp,
            patch("research.data.download.RAW", Path(temp)),
            patch("research.data.download.request", request),
        ):
            fetch(("rates.csv", "combined,series"))
            self.assertEqual(pd.read_csv(Path(temp) / "rates.csv").shape, (2, 5))

    def test_no_build(self):
        from research.preflight import check

        with (
            patch("research.preflight.shutil.which", return_value=None),
            self.assertRaisesRegex(SystemExit, "cmake"),
        ):
            check(True)


class ResearchConclusions(unittest.TestCase):
    def test_matching_across_block_lengths(self):
        root = EVIDENCE / "model_risk/attribution"
        contracts = pd.read_csv(root / "contracts.csv")
        reduction = (contracts.mean_abs - contracts.matched).mean()
        intervals = pd.read_csv(root / "intervals.csv").query("contrast == 'matching'")
        self.assertCountEqual(intervals.block, [5, 21, 63])
        self.assertTrue(intervals.estimate.sub(reduction).abs().lt(1e-12).all())
        self.assertTrue(intervals.low.gt(0).all())
        self.assertAlmostEqual(contracts.matched.mean() / contracts.mean_abs.mean(), 0.955, 3)

    def test_forecast_claim_depends_on_sample(self):
        pairs = pd.read_csv(EVIDENCE / "validation/challenge/paired.csv")
        scores = pairs.query(
            "contrast == 'Student EWMA' and loss == 'brier' and block == 21"
        ).set_index("sample", verify_integrity=True)
        full, omitted = scores.loc["full"], scores.loc["omit 2020"]
        self.assertEqual(full.dates, omitted.dates + scores.loc["2020", "dates"])
        self.assertLess(full.high, 0)
        self.assertLess(omitted.low, 0)
        self.assertGreater(omitted.high, 0)

    def test_identification_and_scope(self):
        geometry = pd.read_csv(EVIDENCE / "reproducibility/geometry.csv")
        flagged = geometry.loc[geometry.drift, "weak_share"]
        self.assertEqual((len(geometry), flagged.count()), (80, 56))
        self.assertAlmostEqual(flagged.median(), 0.9946, 4)
        budget = pd.read_csv(EVIDENCE / "validation/robustness/budget.csv")
        self.assertEqual((budget.resolved.sum(), len(budget)), (24, 40))

    def test_open_sensitivity_cases(self):
        cases = pd.read_csv(EVIDENCE / "greeks/closure/register.csv")
        unresolved = cases.loc[cases.decision == "unresolved"]
        self.assertCountEqual(
            unresolved[["date", "side", "right", "metric"]].itertuples(index=False, name=None),
            [
                ("2018-02-05", "up", "call", "gamma"),
                ("2020-06-08", "up", "call", "gamma"),
            ],
        )

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

from research.data.audit import run


class CalendarRegression(unittest.TestCase):
    def test_extra_vendor_day_does_not_hide_missing_session(self):
        dates = pd.to_datetime(["2019-01-02", "2019-01-03"])
        vendor = pd.to_datetime(["2019-01-01", "2019-01-02"])
        panel = pd.DataFrame(
            {
                "SPX": 100,
                "decision": "agree",
                "log_return": 0,
                "rate_gap": False,
                "close_gap": 0,
                "rate_date": dates - pd.Timedelta(days=1),
                "df1m": 1,
                "df3m": 1,
                "df6m": 1,
                "df12m": 1,
            },
            index=dates,
        )
        stats = pd.DataFrame(
            {"spot": 100, "rows": 9, "pairs": 9, "off_clock": 0}, index=vendor
        )
        pairs = pd.DataFrame(
            {
                "date": vendor.repeat(9),
                "expiry": pd.Timestamp("2019-02-01"),
                "spot": 100,
                "strike": list(range(96, 105)) * 2,
            }
        )
        pairs["lower"] = pairs["upper"] = 100 - pairs.strike
        with (
            TemporaryDirectory() as folder,
            patch("research.data.audit.reconcile", return_value=panel),
            patch("research.data.audit.Archive") as archive,
            patch("research.data.audit.digest", return_value="test"),
            patch(
                "research.data.audit.Path",
                side_effect=lambda x: Path(folder) if x == "scratch" else Path(x),
            ),
        ):
            archive.return_value.select.return_value = ["month"]
            archive.return_value.inspect.return_value = stats, pairs
            report = run(Path(folder), False)
            self.assertEqual(report["rows"], 18)
            self.assertEqual(report["missing_sessions"], 1)
            self.assertEqual(report["off_calendar_rows"], 9)
            self.assertEqual(report["eligible_pairs"], 9)
            self.assertEqual(report["expiry_status"], {"accepted": 1})
            out = Path(folder) / "full"
            self.assertEqual(
                pd.read_csv(out / "off_calendar.csv").date.tolist(), ["2019-01-01"]
            )
            self.assertEqual(
                pd.read_csv(out / "carry.csv").date.tolist(), ["2019-01-02"]
            )

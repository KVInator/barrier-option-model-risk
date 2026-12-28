import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd

from research.data.audit import run
from research.data.chains import Archive, screen
from research.data.market import (
    NODES,
    TENORS,
    curves,
    read_series,
    resolve,
    validate_prices,
)


class Checks(unittest.TestCase):
    def test_missing_month(self):
        with TemporaryDirectory() as folder, self.assertRaises(FileNotFoundError):
            Archive(Path(folder)).select(False)

    def test_corruption(self):
        with TemporaryDirectory() as folder:
            name = "spx_eod_201901.txt"
            (Path(folder) / name).write_text("changed")
            with self.assertRaisesRegex(ValueError, "Checksum"):
                Archive(Path(folder)).inspect(name)

    def test_duplicates(self):
        with TemporaryDirectory() as folder:
            f = Path(folder) / "prices.csv"
            f.write_text("date,X\n2019-01-02,1\n2019-01-02,2\n")
            with self.assertRaises(ValueError):
                read_series(f, ["X"])

    def test_range(self):
        with self.assertRaises(ValueError):
            validate_prices(
                pd.DataFrame([{"Open": 2, "High": 3, "Low": 1, "Close": 4}])
            )

    def test_screens(self):
        df = pd.DataFrame(
            {
                "QUOTE_DATE": "2019-01-02",
                "EXPIRE_DATE": "2019-03-01",
                "QUOTE_UNIXTIME": 1546462800,
                "UNDERLYING_LAST": 100,
                "STRIKE": [98, 99, 100, 101, 102, 103, 103],
                "C_BID": [1, 0, 3, 1, 1, 1, 1],
                "C_ASK": 2,
                "P_BID": 1,
                "P_ASK": [2, 2, 2, None, 2, 2, 2],
            }
        )
        df.loc[4, "QUOTE_UNIXTIME"] -= 60
        result = screen(df)[0].iloc[0]
        self.assertEqual(result.pairs, 1)
        self.assertEqual(result.off_clock, 1)


class SessionChecks(unittest.TestCase):
    def test_never_span_disputed_close(self):
        frame = pd.DataFrame(
            {
                "Close": [10, 11, 12, 13],
                "SPX": [10, 12, 13, 13],
                "SP500": [10, np.nan, 13, 13],
                "Low": 9,
                "High": 15,
            }
        )
        result = resolve(frame)
        self.assertEqual(result.study_close.iloc[2], 13)
        self.assertTrue(result.log_return.iloc[:3].isna().all())
        self.assertEqual(result.log_return.iloc[3], 0)

    def test_conflicting_range(self):
        df = pd.DataFrame(
            {"Close": [10], "SPX": [13], "SP500": [13], "Low": [9], "High": [11]}
        )
        self.assertTrue(resolve(df).study_close.isna().all())

    def test_lag_and_staleness(self):
        dates = pd.date_range("2020-01-01", periods=11)
        data = pd.DataFrame(
            [[2] * 4, [8] * 4, [1, 1, 1, np.nan]], index=dates[:3], columns=TENORS
        )
        result = curves(dates, data)
        self.assertTrue(pd.isna(result.rate_date.iloc[0]))
        self.assertAlmostEqual(result.df12m.iloc[1], 1 / 1.01**2)
        self.assertEqual(result.rate_date.iloc[3], dates[1])
        self.assertTrue(result[NODES].iloc[-1].isna().all())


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

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from research.data.chains import Archive, screen
from research.data.market import read_series, validate_prices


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

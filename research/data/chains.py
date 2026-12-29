"""Check each OptionsDX file against the frozen local volatility study."""

from pathlib import Path

import numpy as np
import pandas as pd

from research.data.market import digest


class Archive:
    def __init__(self, root: Path):
        self.root = root
        self.expected = pd.read_csv("research/config/optionsdx.csv").set_index("file")
        names = pd.date_range("2013-01", "2023-12", freq="MS").strftime(
            "spx_eod_%Y%m.txt"
        )
        if (
            not self.expected.index.equals(names)
            or self.expected.rows.sum() != 14750241
        ):
            raise ValueError("Unexpected archive manifest")

    def select(self, pilot: bool) -> list[str]:
        names = (
            ["spx_eod_201901.txt", "spx_eod_201902.txt"]
            if pilot
            else list(self.expected.index)
        )
        missing = [n for n in names if not (self.root / n).is_file()]
        if missing:
            raise FileNotFoundError(
                f"Missing {len(missing)} files, starting with {missing[0]}"
            )
        return names

    def inspect(self, name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
        path = self.root / name
        expected = self.expected.loc[name]
        if digest(path) != expected.frozen_sha256:
            raise ValueError(f"Checksum mismatch for {name}")
        df = pd.read_csv(path, skipinitialspace=True, low_memory=False)
        df.columns = df.columns.str.strip("[] ")
        if len(df) != expected.rows or df.shape[1] != 33:
            raise ValueError(f"Unexpected dimensions in {name}")
        return screen(df)


def screen(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    date = pd.to_datetime(df.QUOTE_DATE)
    expiry = pd.to_datetime(df.EXPIRE_DATE)
    spot = df.UNDERLYING_LAST
    if (
        not np.isfinite(spot).all()
        or (spot <= 0).any()
        or (spot.groupby(date).nunique() != 1).any()
    ):
        raise ValueError("Invalid or conflicting daily spots")
    quotes = df[["C_BID", "C_ASK", "P_BID", "P_ASK"]].apply(
        pd.to_numeric, errors="coerce"
    )
    clock = (
        pd.to_datetime(df.QUOTE_UNIXTIME, unit="s", utc=True)
        .dt.tz_convert("America/New_York")
        .dt.tz_localize(None)
    )
    regular = clock.eq(date + pd.Timedelta(hours=16))
    valid = regular & np.isfinite(quotes).all(axis=1) & (quotes > 0).all(axis=1)
    valid &= (quotes.C_ASK >= quotes.C_BID) & (quotes.P_ASK >= quotes.P_BID)
    valid &= ~df.duplicated(["QUOTE_DATE", "EXPIRE_DATE", "STRIKE"], keep=False)
    valid &= (df.STRIKE / spot - 1).abs().le(0.10) & (expiry - date).dt.days.ge(7)
    pairs = pd.DataFrame(
        {
            "date": date,
            "expiry": expiry,
            "spot": spot,
            "strike": df.STRIKE,
            "call_bid": quotes.C_BID,
            "call_ask": quotes.C_ASK,
            "put_bid": quotes.P_BID,
            "put_ask": quotes.P_ASK,
            "lower": quotes.C_BID - quotes.P_ASK,
            "upper": quotes.C_ASK - quotes.P_BID,
        }
    ).loc[valid]
    return (
        pd.DataFrame({"spot": spot, "pairs": valid, "off_clock": ~regular})
        .groupby(date)
        .agg(
            spot=("spot", "first"),
            rows=("spot", "size"),
            pairs=("pairs", "sum"),
            off_clock=("off_clock", "sum"),
        )
    ), pairs

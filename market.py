"""Session reconciliation for the historical barrier study."""

from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        h = sha256()
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
        return h.hexdigest()


def read_series(path: Path, columns: list[str], fmt: str = "%Y-%m-%d") -> pd.DataFrame:
    df = pd.read_csv(path, index_col=0)
    df.index = pd.to_datetime(df.index, format=fmt)
    if df.index.has_duplicates or df.index.hasnans:
        raise ValueError(f"Invalid dates in {path.name}")
    return df.sort_index()[columns].astype(float)


def validate_prices(df: pd.DataFrame) -> None:
    if df.empty or not np.isfinite(df).all().all() or (df <= 0).any().any():
        raise ValueError("Missing or invalid prices")
    if (df.High < df.max(axis=1)).any() or (df.Low > df.min(axis=1)).any():
        raise ValueError("Inconsistent trading range")


def reconcile(raw: Path) -> pd.DataFrame:
    prices = read_series(raw / "ohlc.zip", ["Open", "High", "Low", "Close"]).loc[
        "2000":"2025"
    ]
    validate_prices(prices)
    fmt = "%m/%d/%Y"
    ref = read_series(raw / "spx.csv", ["SPX"], fmt).loc["2000":"2025"]
    if not ref.index.equals(prices.index) or len(prices) != 6539:
        raise ValueError("SPX session coverage changed. Review the source calendars.")
    vix = read_series(raw / "vix.csv", ["CLOSE"], fmt).rename(columns={"CLOSE": "VIX"})
    fred = read_series(raw / "fred.csv", ["SP500"])
    rates = read_series(raw / "rates.csv", ["DGS1MO", "DGS3MO", "DGS6MO", "DGS1"])
    panel = prices.join([ref, vix, fred, rates], how="left")
    marks = panel[["SPX", "VIX"]]
    if not np.isfinite(marks).all().all() or (marks <= 0).any().any():
        raise ValueError("Invalid reference marks")
    panel["close_gap"] = panel.Close.round(2) - panel.SPX.round(2)
    panel["rate_gap"] = panel[rates.columns].isna().any(axis=1)
    if panel.loc["2013":"2023", "rate_gap"].all():
        raise ValueError("No usable yield observations")
    return panel

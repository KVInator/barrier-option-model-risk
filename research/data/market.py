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
    rates = read_series(raw / "rates.csv", TENORS)
    panel = prices.join([ref, vix, fred, rates], how="left")
    marks = panel[["SPX", "VIX"]]
    if not np.isfinite(marks).all().all() or (marks <= 0).any().any():
        raise ValueError("Invalid reference marks")
    panel["close_gap"] = panel.Close.round(2) - panel.SPX.round(2)
    panel["rate_gap"] = panel[rates.columns].isna().any(axis=1)
    if panel.loc["2013":"2023", "rate_gap"].all():
        raise ValueError("No usable yield observations")
    return resolve(panel).join(curves(panel.loc["2013":"2023"].index, rates))


def resolve(panel: pd.DataFrame) -> pd.DataFrame:
    """Require two matching marks at cent precision within the daily range."""
    yahoo, cboe, fred = (panel[c].round(2) for c in ["Close", "SPX", "SP500"])
    status = np.select(
        [yahoo.eq(cboe), yahoo.eq(fred), cboe.eq(fred)],
        ["agree", "yahoo_fred", "cboe_fred"],
        default="unresolved",
    )
    chosen = yahoo.where(yahoo.eq(cboe) | yahoo.eq(fred), cboe.where(cboe.eq(fred)))
    outside = chosen.notna() & ~chosen.between(panel.Low.round(2), panel.High.round(2))
    status[outside] = "outside_range"
    close = chosen.mask(outside)
    return panel.assign(
        decision=status, study_close=close, log_return=np.log(close).diff()
    )


TENORS = ["DGS1MO", "DGS3MO", "DGS6MO", "DGS1"]
NODES = ["df1m", "df3m", "df6m", "df12m"]


def curves(sessions: pd.DatetimeIndex, rates: pd.DataFrame) -> pd.DataFrame:
    """Use one complete prior observation for all four tenors."""
    complete = rates[TENORS].replace([np.inf, -np.inf], np.nan).dropna().sort_index()
    picked = pd.merge_asof(
        pd.DataFrame({"date": sessions}),
        complete.rename_axis("rate_date").reset_index(),
        left_on="date",
        right_on="rate_date",
        allow_exact_matches=False,
        tolerance=pd.Timedelta(days=7),
    ).set_index("date")
    if (picked[TENORS] <= -200).any().any():
        raise ValueError("Invalid nominal yield")
    nodes = (1 + picked[TENORS].to_numpy() / 200) ** (
        -2 * np.array([1 / 12, 0.25, 0.5, 1])
    )
    result = picked[["rate_date"]].copy()
    result[NODES] = nodes
    return result

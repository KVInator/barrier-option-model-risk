"""Trace selected expiries to checkpoint and vendor fields without exporting quotes."""

import json
from pathlib import Path

import pandas as pd

from research.data.chains import Archive
from research.data.market import digest
from research.monitoring.calendar_replay import DATE


def checkpoint(folder: Path, month: str):
    path = folder / f"{month}.csv.gz"
    meta = json.loads((folder / f"{month}.json").read_text())
    if digest(path) != meta["digest"] or meta["identity"][
        "evidence/population/points.csv"
    ] != digest(Path("evidence/population/points.csv")):
        raise ValueError("Wrong monthly checkpoint")
    return (
        pd.read_csv(path)
        .query(
            "scenario=='points' and run=='base' and target_days==30 and target_pct==100 and schedule=='daily' and distance==5"
        )
        .drop_duplicates("date")
        .set_index("date")
    )


def inspect_month(archive, folder, month, dates):
    name = f"spx_eod_{month}.txt"
    path = archive.root / name
    if digest(path) != archive.expected.loc[name, "frozen_sha256"]:
        raise ValueError("Wrong vendor file")
    data = pd.read_csv(path, skipinitialspace=True, low_memory=False)
    data.columns = data.columns.str.strip("[] ")
    contracts = checkpoint(folder, month)
    rows = []
    for date in dates:
        r = contracts.loc[date]
        expiry = pd.Timestamp(r.expiry)
        day = data[data.QUOTE_DATE == date]
        group = day[pd.to_datetime(day.EXPIRE_DATE) == expiry]
        unix = (
            pd.to_datetime(group.EXPIRE_UNIX, unit="s", utc=True)
            .dt.tz_convert("America/New_York")
            .dt.strftime("%Y-%m-%d")
        )
        dte = pd.to_numeric(group.DTE, errors="coerce")
        observed = (expiry - pd.Timestamp(date)).days
        rows.append(
            [
                date,
                r.expiry,
                int(r.days),
                observed,
                len(day),
                len(group),
                int(group.STRIKE.eq(r.strike).sum()),
                int(unix.eq(r.expiry).sum()),
                int(dte.round().eq(observed).sum()),
                ",".join(sorted(unix.dropna().unique())),
            ]
        )
    return pd.DataFrame(
        rows,
        columns=[
            "date",
            "checkpoint_expiry",
            "checkpoint_days",
            "calendar_days",
            "day_rows",
            "expiry_rows",
            "selected_strike_rows",
            "unix_agrees",
            "rounded_dte_agrees",
            "unix_dates",
        ],
    )


def trace(root, missing):
    folder = Path("scratch/repricing/months")
    archive = Archive(root)
    frames = [
        inspect_month(archive, folder, month, g.date)
        for month, g in missing.groupby(missing.date.str[:7].str.replace("-", ""))
    ]
    result = pd.concat(frames).merge(
        missing[["date", "expiry"]], on="date", validate="one_to_one"
    )
    result["matches_archive"] = (
        pd.to_datetime(result.checkpoint_expiry) == result.expiry
    )
    return result, checkpoint(folder, "201710").loc[DATE]

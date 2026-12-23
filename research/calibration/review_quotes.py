"""Rebuild held-out quote diagnostics and challenge flagged fits without replacing them."""

import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import pandas as pd

from research.calibration.calibrate import NAMES, Fourier, select
from research.calibration.challenge import buckets, probe, refits, reprice
from research.calibration.historical_review import ROOT, audited, targets
from research.calibration.reference import independent
from research.data.chains import Archive
from research.data.market import digest
from research.data.sessions import study_calendar


def run(path, panel, options, pilot):
    stamp = json.loads((ROOT / "run.json").read_text())
    if digest(path) != stamp["archive"]:
        raise ValueError("Supply the original full history.zip for both modes")
    _, sessions, d, _, _ = audited(path, panel)
    market = pd.read_csv(panel, index_col="date", parse_dates=["date"])
    archive = Archive(options)
    early = study_calendar().early_closes
    engine = Fourier()
    out = Path("scratch/review-pilot" if pilot else "scratch/review")
    out.mkdir(exist_ok=True, parents=True)
    out.with_suffix(".zip").unlink(missing_ok=True)
    checks, private, variants, quotes = [], [], [], []
    flagged = targets(d).set_index(["date", "objective"])
    expected = sessions.set_index("date")
    scope = d[d.date.str[:7].isin(["2019-01", "2019-02"])] if pilot else d
    groups = dict(tuple(scope.groupby("date")))
    seen = set()
    for name in archive.select(pilot):
        print(name, flush=True)
        _, pairs = archive.inspect(name)
        for day, block in pairs.groupby("date"):
            date = day.strftime("%Y-%m-%d")
            if date not in groups:
                continue
            if date in seen:
                raise ValueError("Duplicate session")
            seen.add(date)
            data = select(block, market, early)
            if (
                len(data) != expected.loc[date, "quotes"]
                or data.days.nunique() != expected.loc[date, "expiries"]
            ):
                raise ValueError(f"Changed selection {date}")
            for row in groups[date].itertuples():
                key = {"date": date, "objective": row.objective}
                p = np.array([getattr(row, n) for n in NAMES])
                if row.status == "accepted":
                    values = independent(data, p, adaptive=True)
                    table = buckets(data, values)
                    if table.n.sum() != row.test_n or not np.isclose(
                        np.average(table.mae, weights=table.n),
                        row.test_mae,
                        rtol=0,
                        atol=1e-8,
                    ):
                        raise ValueError(f"Holdout drift {date}")
                    quotes.append(table.assign(**key))
                control = pilot and date == "2019-01-22"
                if (date, row.objective) not in flagged.index and not control:
                    continue
                flags = flagged.loc[(date, row.objective)] if not control else None
                if control or flags.failed or flags.near:
                    before = len(private)
                    if control or flags.failed:
                        probe(data, p, key, private)
                    entry = {
                        **key,
                        "failed_strikes": len(private) - before
                        if control or flags.failed
                        else None,
                    }
                    try:
                        entry.update(reprice(data, p))
                    except (RuntimeError, ValueError) as exc:
                        entry.update(status="unresolved", reason=str(exc))
                    checks.append(entry)
                details = pd.Series(row._asdict())
                details["stress"] = control or flags.stress
                variants.extend(
                    {**key, **item} for item in refits(details, data, p, engine)
                )
    if seen != set(groups) or len(checks) != (
        2 if pilot else stamp["near"] + stamp["failed"]
    ):
        raise ValueError("Incomplete replay")
    pd.DataFrame(private).to_csv(out / "private.csv", index=False)
    tables = {
        "inversion": pd.DataFrame(checks),
        "refits": pd.DataFrame(variants),
        "quotes": pd.concat(quotes),
    }
    meta = {
        "archive": stamp["archive"],
        "pilot": pilot,
        "dates": len(seen),
        "failed_strikes": len(private),
        "checks": len(checks),
        "refits": len(variants),
    }
    with ZipFile(out.with_suffix(".zip"), "w", ZIP_DEFLATED) as z:
        for name, table in tables.items():
            file = out / (name + ".csv")
            table.to_csv(file, index=False)
            z.write(file, file.name)
        z.writestr("run.json", json.dumps(meta, indent=2))
    print(meta)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--options", type=Path, required=True)
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    run(args.history, args.panel, args.options, args.pilot)

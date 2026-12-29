"""Monthly, restartable SPX calibrations with separate objective diagnostics."""

import argparse
import hashlib
import json
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from time import perf_counter
from zipfile import ZIP_DEFLATED, ZipFile

import exchange_calendars as xc
import numpy as np
import pandas as pd
import QuantLib as ql
import scipy

from research import BUILD
from research.calibration.calibrate import NAMES, Fourier, checked_fits, select
from research.data.chains import Archive
from research.data.market import digest
from research.data.sessions import study_calendar


def signature(panel: Path):
    fixed = json.loads(Path("evidence/model_risk/unified/run.json").read_text())
    inputs = {
        "panel": digest(panel),
        "source": digest(Path("research/config/optionsdx.csv")),
    }
    if any(inputs[k] != fixed[k] for k in inputs):
        raise ValueError("Different audited inputs")
    paths = [
        Path("research", name + ".py")
        for name in (
            "__init__",
            "calibration/history",
            "calibration/calibrate",
            "calibration/reference",
            "data/carry",
            "data/quality",
            "data/chains",
            "data/market",
            "data/sessions",
        )
    ]
    paths.append(Path(np.ctypeslib.load_library("libfourier", BUILD)._name))
    return {
        **inputs,
        "implementation": {p.name: digest(p) for p in paths},
        "versions": {m.__name__: m.__version__ for m in (np, pd, scipy, xc, ql)},
    }


def checksum(rows):
    return hashlib.sha256(
        json.dumps(rows, sort_keys=True, default=lambda x: x.item()).encode()
    ).hexdigest()


def load_month(path, identity, dates):
    record = json.loads(path.read_text())
    if (
        record["identity"] != identity
        or record["checksum"] != checksum(record["sessions"])
        or [r["date"] for r in record["sessions"]] != dates
    ):
        raise ValueError(f"Stale checkpoint {path}. Use --fresh to recompute")
    for row in record["sessions"]:
        keys = [(f["objective"], f["rho_floor"]) for f in row["fits"]]
        expected = [("points", -0.98), ("spread", -0.98)]
        if row["date"] == "2022-12-19":
            expected.extend([("points", -0.95), ("points", -0.995)])
        if row["status"] != "excluded" and keys != expected:
            raise ValueError(f"Incomplete checkpoint {path}")
    return record["sessions"]


def month(job):
    name, root, panel_path, folder, identity, fresh = job
    start = perf_counter()
    key = name[8:14]
    panel = pd.read_csv(panel_path, index_col="date", parse_dates=["date"])
    cal = study_calendar()
    dates = (
        cal.sessions[cal.sessions.strftime("%Y%m") == key].strftime("%Y-%m-%d").tolist()
    )
    path = folder / (key + ".json")
    archive = Archive(root)
    if path.exists() and not fresh:
        if digest(root / name) != archive.expected.loc[name, "frozen_sha256"]:
            raise ValueError(f"Changed input {name}")
        load_month(path, identity, dates)
        print(key, "verified checkpoint", flush=True)
        return path, dates
    _, pairs = archive.inspect(name)
    groups = dict(tuple(pairs.groupby("date")))
    engine = Fourier()
    rows = []
    for date in dates:
        log = []
        row = {
            "date": date,
            "vix": float(panel.loc[date, "VIX"]),
            "fits": log,
            "status": "excluded",
            "reason": "",
        }
        rows.append(row)
        quotes = groups.get(pd.Timestamp(date))
        if quotes is None:
            row["reason"] = "No screened pairs"
            continue
        try:
            data = select(quotes, panel, cal.early_closes)
        except ValueError as exc:
            if str(exc) not in {"No eligible expiry", "Need three distinct maturities"}:
                raise
            row["reason"] = str(exc)
            continue
        row.update(expiries=int(data.days.nunique()), quotes=len(data))
        try:
            checked_fits(data, engine, date, log)
        except ValueError:
            if not log or log[0]["status"] != "failed":
                raise
            row.update(status="failed", reason=log[0]["reason"])
        else:
            row["status"] = "accepted"
    temp = path.with_suffix(".tmp")
    temp.write_text(
        json.dumps(
            {"identity": identity, "sessions": rows, "checksum": checksum(rows)},
            default=lambda x: x.item(),
        )
    )
    load_month(temp, identity, dates)
    temp.replace(path)
    print(
        key,
        len(rows),
        "sessions",
        round(perf_counter() - start, 2),
        "seconds",
        flush=True,
    )
    return path, dates


def report(rows, folder, identity):
    fits = pd.DataFrame([fit for row in rows for fit in row["fits"]])
    sessions = pd.DataFrame(rows).drop(columns="fits")
    sessions.to_csv(folder / "sessions.csv", index=False)
    if fits.empty:
        raise ValueError("No fits attempted")
    fits.to_csv(folder / "objectives.csv", index=False)
    primary = fits.reindex(columns=["objective", "rho_floor", "status", "date"]).query(
        "objective=='points' and rho_floor==-0.98 and status=='accepted'"
    )
    if set(primary.date) != set(sessions.query("status=='accepted'").date):
        raise ValueError("Inconsistent session decisions")
    old = pd.read_csv("evidence/model_risk/unified/objectives.csv")
    keys = ["date", "objective", "rho_floor"]
    fields = [*NAMES, "test_mae", "max_reprice", "refinement"]
    baseline = old[old.date.isin(sessions.date)].set_index(keys)
    current = (
        fits.reindex(columns=[*keys, *fields, "status"])
        .set_index(keys)
        .reindex(baseline.index)
    )
    delta = current[fields] - baseline[fields]
    delta["status"] = current.status.fillna("excluded")
    delta.to_csv(folder / "comparison.csv")
    meta = {
        **identity,
        "sessions": len(rows),
        "accepted": len(primary),
        "attempts": len(fits),
        "failed_fits": int(fits.status.ne("accepted").sum()),
        "overlap": len(delta),
    }
    (folder / "run.json").write_text(json.dumps(meta, indent=2) + "\n")
    with ZipFile(folder.with_suffix(".zip"), "w", ZIP_DEFLATED) as z:
        for name in ("sessions.csv", "objectives.csv", "comparison.csv", "run.json"):
            z.write(folder / name, name)
    print({k: v for k, v in meta.items() if k not in identity})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--options", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=2, choices=range(1, 9))
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--fresh", action="store_true")
    args = parser.parse_args()
    identity = signature(args.panel)
    names = Archive(args.options).select(args.pilot)
    folder = Path("scratch/history-pilot" if args.pilot else "scratch/history")
    cache = folder / "months"
    cache.mkdir(exist_ok=True, parents=True)
    folder.with_suffix(".zip").unlink(missing_ok=True)
    (folder / "run.json").unlink(missing_ok=True)
    jobs = [
        (name, args.options, args.panel, cache, identity, args.fresh) for name in names
    ]
    with ProcessPoolExecutor(args.workers, mp_context=mp.get_context("spawn")) as pool:
        rows = [
            r
            for path, dates in pool.map(month, jobs)
            for r in load_month(path, identity, dates)
        ]
    if len(rows) != (40 if args.pilot else 2768):
        raise ValueError("Unexpected session count")
    report(rows, folder, identity)


if __name__ == "__main__":
    main()

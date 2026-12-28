"""Reconcile both archived calendar experiments and replay the BS outlier."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from research.data.market import digest
from research.monitoring.calendar_check import select_dates, summarize
from research.monitoring.calendar_effects import effects, exclusions, reversals
from research.monitoring.calendar_replay import DATE, replay


def validate_paths(x, n):
    if (
        n != 32768
        or not x.calendar_paths.eq(n).all()
        or not x.baseline_paths.eq(16384).all()
    ):
        raise ValueError("Unexpected path budgets")
    for c in ["uniform", "actual"]:
        if not x[c].between(0, 1).all():
            raise ValueError("Invalid hit probability")
        np.testing.assert_allclose(x[c] * n, np.rint(x[c] * n), atol=1e-7, rtol=0)
    for value, expected in [
        (x["shift"], x.actual - x.uniform),
        (x.replay_error, x.uniform - x.baseline),
        (x.actual_se**2, x.actual * (1 - x.actual) / (n - 1)),
        (x.paired_var, x.paired_se**2),
    ]:
        np.testing.assert_allclose(value, expected, atol=1e-12, rtol=0, equal_nan=False)
    switches = n * (x["shift"] ** 2 + (n - 1) * x.paired_var)
    np.testing.assert_allclose(switches, np.rint(switches), atol=1e-6, rtol=0)
    for a, b in [(x.actual, x.uniform), (x.uniform, x.actual)]:
        count = (np.rint(switches) + np.rint(n * (a - b))) / 2
        if not (
            (count % 1 == 0)
            & (count >= 0)
            & (count <= np.rint(a * n))
            & (count <= np.rint((1 - b) * n))
        ).all():
            raise ValueError("Impossible paired hit counts")


def audit(root, mode, index, days, source):
    archive = root / f"calendar-{mode}.zip"
    forecasts = root / f"probability-{mode}.zip"
    with ZipFile(archive) as z:
        meta = json.loads(z.read("run.json"))
        x = pd.read_csv(z.open("detail.csv"))
        summary = pd.read_csv(z.open("summary.csv"))
    if (
        meta["mode"] != mode
        or meta["archive"] != digest(forecasts)
        or meta["archive"] != source["archives"][mode]
        or meta["panel"] != source["panel"]
        or meta["fits"] != digest(Path("evidence/population/points.csv"))
    ):
        raise ValueError("Calendar archive lineage mismatch")
    with ZipFile(forecasts) as z:
        events = pd.read_csv(z.open("events.csv"))
    selected = select_dates(
        events.query("rule=='daily' and distance==5"), mode == "pilot"
    )
    dates = selected.date.unique()
    ends = pd.to_datetime(dates) + pd.to_timedelta(days.loc[dates].to_numpy(), unit="D")
    missing = set(dates[~ends.isin(index)])
    if (
        len(dates) != meta["requested"]
        or missing != set(meta["missing_expiry"])
        or set(x.date) != set(dates) - missing
    ):
        raise ValueError("Calendar selection mismatch")
    if "paths" in x:
        x = x.rename(columns={"paths": "baseline_paths"}).assign(
            calendar_paths=meta["paths"]
        )
    keys = ["date", "side", "model", "sub"]
    if (
        x.duplicated(keys).any()
        or not x.groupby("date").size().eq(6).all()
        or set(zip(x.model, x["sub"], strict=True))
        != {("BS", 4), ("Heston", 4), ("Heston", 8)}
    ):
        raise ValueError("Incomplete simulation grid")
    ref = x[["date", "side"]].merge(
        selected, on=["date", "side"], validate="many_to_one"
    )
    pd.testing.assert_frame_equal(
        x.rename(columns={"baseline_paths": "paths"})[ref.columns],
        ref,
        rtol=0,
        atol=1e-14,
    )
    if (
        not x.seed.eq(93000000 + 100 * x.i + x["sub"] + 20 * (x.model == "BS")).all()
        or not x.baseline.eq(np.where(x.model == "BS", x.BS, x.Heston)).all()
    ):
        raise ValueError("Wrong stream or reference")
    np.testing.assert_array_equal(
        (index[x.i + x.h] - index[x.i]).days, days.loc[x.date]
    )
    validate_paths(x, meta["paths"])
    group = ["group", "model", "sub", "side"]
    pd.testing.assert_frame_equal(
        summarize(x), summary.set_index(group).sort_index(), atol=1e-13, rtol=0
    )
    return x, events, summary


def run(panel, root, original=None):
    source = json.loads(Path("evidence/validation/challenge/run.json").read_text())
    archive = root / "repricing.zip"
    if (
        digest(panel) != source["panel"]
        or digest(archive) != source["archives"]["repricing"]
    ):
        raise ValueError("Unexpected study inputs")
    index = pd.DatetimeIndex(pd.read_csv(panel).date)
    with ZipFile(archive) as z:
        prices = pd.read_csv(z.open("normalized.csv")).query(
            "scenario=='points' and run=='base' and target_days==30 and target_pct==100 and schedule=='daily'"
        )
    days = (
        prices[["date", "days"]]
        .drop_duplicates()
        .set_index("date", verify_integrity=True)
        .days
    )
    pilot, _, ps = audit(root, "pilot", index, days, source)
    full, events, fs = audit(root, "full", index, days, source)
    keys = ["date", "side", "model", "sub"]
    common = full.set_index(keys).index.intersection(pilot.set_index(keys).index)
    if len(common) != 12:
        raise ValueError("Unexpected shared dates")
    pd.testing.assert_frame_equal(
        full.set_index(keys).loc[common],
        pilot.set_index(keys).loc[common],
        check_exact=True,
    )
    missing, sensitivity = exclusions(events, days.loc[events.date.unique()], index)
    tables = effects(full)
    tables["reversals"] = reversals(full)
    tables.update(pilot=ps, historical=fs, exceptions=missing, sensitivity=sensitivity)
    if original:
        from research.monitoring.expiry_review import trace

        tables["vendor"], row = trace(original, missing)
    else:
        row = None
    tables["replay"] = replay(events, full, index, int(days.loc[DATE]), row)
    dest = Path("scratch/calendar-closure")
    dest.mkdir(exist_ok=True)
    manifest = {
        "archives": {m: digest(root / f"calendar-{m}.zip") for m in ["pilot", "full"]},
        "panel": source["panel"],
        "dates": full.date.nunique(),
        "overlap_rows": len(common),
        "original_inputs": original is not None,
        "draws": 20000,
        "seed": 808,
    }
    (dest / "run.json").write_text(json.dumps(manifest, indent=2) + "\n")
    with ZipFile(dest.with_suffix(".zip"), "w") as z:
        z.write(dest / "run.json", "run.json")
        for name, data in tables.items():
            data.to_csv(dest / f"{name}.csv", index=False)
            z.write(dest / f"{name}.csv", f"{name}.csv")
    print(manifest)
    print(tables["gaps"].to_string(index=False))
    print(tables["replay"].to_string(index=False))
    print(dest.with_suffix(".zip"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--archives", type=Path, default=Path("scratch"))
    parser.add_argument("--options", type=Path)
    args = parser.parse_args()
    run(args.panel, args.archives, args.options)

"""Paired uniform versus actual daily close monitoring at 5%."""

import argparse
import json
import subprocess
from io import StringIO
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from research import BUILD
from research.data.market import digest
from research.monitoring.hit_matching import inputs


def simulate(params, days, obs, offsets, seed, subdivisions, paths=32768):
    args = [*params, days, obs, subdivisions, paths, seed, 5, *offsets]
    out = subprocess.check_output([BUILD / "calendar_hits", *map(str, args)], text=True)
    return pd.read_csv(StringIO(out))


def select_dates(x: pd.DataFrame, pilot: bool):
    x = x.copy()
    # First origin in each calendar quarter within each observation-count class.
    x["group"] = x.obs.eq(x.observed).map({True: "equal", False: "different"})
    if not pilot:
        dates = (
            x.sort_values("date")
            .groupby([pd.to_datetime(x.date).dt.to_period("Q"), "group"])
            .date.first()
        )
        x = x[x.date.isin(dates)]
    return x


def summarize(result: pd.DataFrame):
    keys = ["group", "model", "sub", "side"]
    s = result.groupby(keys)[
        ["baseline", "uniform", "actual", "shift", "replay_error", "hit", "SU EWMA"]
    ].mean()
    s["dates"] = result.groupby(keys).size()
    s["mc_se"] = result.groupby(keys).paired_var.sum() ** 0.5 / s.dates
    return s


def run(panel: Path, archive: Path, pilot: bool):
    mode = "pilot" if pilot else "full"
    with ZipFile(archive) as z:
        meta = json.loads(z.read("run.json"))
        if (
            meta["mode"] != mode
            or meta["panel"] != digest(panel)
            or meta["panel"]
            != json.loads(Path("evidence/population/run.json").read_text())["panel"]
        ):
            raise ValueError("Mismatched probability archive")
        x = pd.read_csv(z.open("events.csv")).query("rule=='daily' and distance==5")
    if len(x) != 2 * (40 if pilot else 2649) or x.duplicated(["date", "side"]).any():
        raise ValueError("Incomplete daily sample")
    x = select_dates(x, pilot)
    index = pd.DatetimeIndex(pd.read_csv(panel).date)
    fits = (
        pd.read_csv("evidence/population/points.csv")
        .query("scenario=='points'")
        .set_index("date")
    )
    target = set(x.date)
    rows = []
    skipped = []
    for date, g in inputs(pilot):
        if date not in target:
            continue
        r = g.query("schedule=='daily' and distance==5").iloc[0]
        i = index.get_loc(date)
        end = pd.Timestamp(r.expiry)
        if end not in index:
            skipped.append(date)
            continue
        offsets = (index[i + 1 : index.get_loc(end) + 1] - index[i]).days
        e = x[x.date == date]
        if (
            not (e.observed.eq(len(offsets)) & e.obs.eq(r.obs) & e.i.eq(i)).all()
            or offsets[-1] != r.days
        ):
            raise ValueError("Inconsistent checkpoint schedule")
        fit = fits.loc[date]
        for model, params in [
            ("BS", [r.iv**2, 1, r.iv**2, 0, 0]),
            ("Heston", [fit.v0, fit.kappa, fit.theta, fit.xi, fit.rho]),
        ]:
            for sub in [4, 8] if model == "Heston" else [4]:
                seed = 93000000 + 100 * i + sub + int(model == "BS") * 20
                result = simulate(
                    [r.rate, r.yield_rate, *params],
                    int(r.days),
                    int(r.obs),
                    offsets,
                    seed,
                    sub,
                )
                t = result.merge(e, on="side", validate="one_to_one")
                t["baseline"] = t[model]
                t["replay_error"] = t.uniform - t.baseline
                rows.append(t.assign(model=model, sub=sub, seed=seed))
    if len(rows) != 3 * (len(target) - len(skipped)) or not rows:
        raise ValueError("Incomplete calendar replay")
    result = pd.concat(rows)
    result["paired_var"] = result.paired_se**2
    result = result.rename(columns={"paths": "baseline_paths"}).assign(
        calendar_paths=32768
    )
    s = summarize(result)
    dest = Path("scratch/calendar-" + mode)
    dest.mkdir(exist_ok=True)
    result.to_csv(dest / "detail.csv", index=False)
    s.to_csv(dest / "summary.csv")
    manifest = {
        "mode": mode,
        "requested": len(target),
        "missing_expiry": skipped,
        "paths": 32768,
        "panel": digest(panel),
        "archive": digest(archive),
        "fits": digest(Path("evidence/population/points.csv")),
    }
    (dest / "run.json").write_text(json.dumps(manifest, indent=2) + "\n")
    with ZipFile(dest.with_suffix(".zip"), "w") as z:
        for name in ["run.json", "summary.csv", "detail.csv"]:
            z.write(dest / name, name)
    print(manifest)
    print(s.to_string())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    run(args.panel, args.archive, args.pilot)

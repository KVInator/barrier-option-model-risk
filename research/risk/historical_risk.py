"""Run paired historical sensitivities from private monthly checkpoints."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from research.data.market import digest
from research.risk.risk_design import ROOT
from research.risk.stencils import Node, Plan


def inputs(date, schedule, cache, p):
    key = date[:7].replace("-", "")
    file = cache / (key + ".csv.gz")
    meta = json.loads((cache / (key + ".json")).read_text())
    if meta["digest"] != digest(file) or meta["identity"][
        "evidence/population/points.csv"
    ] != digest(Path("evidence/population/points.csv")):
        raise ValueError("Stale monthly checkpoint")
    x = pd.read_csv(file, float_precision="round_trip").query(
        "date==@date and schedule==@schedule and scenario=='points' and run=='base' and target_days==30 and target_pct==100"
    )
    if (
        len(x) != 24
        or x[["spot", "strike", "rate", "yield_rate", "days", "iv", "steps", "obs"]]
        .drop_duplicates()
        .shape[0]
        != 1
    ):
        raise ValueError("Invalid contract grid")
    r = x.iloc[0]
    args = [100.0, r.rate, r.yield_rate, r.days / 365]
    models = {
        "BS": Node(*args, r.iv**2, 1.0, r.iv**2, 0.0, 0.0),
        "Heston": Node(*args, p.v0, p.kappa, p.theta, p.xi, p.rho),
    }
    return r, models


def simulate(job):
    date, schedule, cache, p, kind, paths, seed, deep = job
    r, models = inputs(date, schedule, cache, p)
    strike = r.strike * 100 / r.spot
    rows = []
    for name, base in models.items():
        plan = Plan(base)
        plan.greeks(deep)
        if kind == "base":
            plan.stresses()
        steps = (r.steps * (2 if kind == "fine" else 1)) if name == "Heston" else r.obs
        stream = seed + int(name == "BS")
        frame = plan.execute(strike, r.obs, steps, paths, stream)
        rows.append(
            frame.assign(
                model=name,
                date=date,
                schedule=schedule,
                run=kind,
                paths=paths,
                steps=steps,
                seed=stream,
            )
        )
    print(date, schedule, kind, flush=True)
    return pd.concat(rows)


def jobs(pilot):
    d = pd.read_csv(ROOT / "design.csv")
    cache = Path(
        "scratch/repricing-pilot/months" if pilot else "scratch/repricing/months"
    )
    fits = (
        pd.read_csv("evidence/population/points.csv")
        .query("scenario=='points'")
        .set_index("date")
    )
    for i, row in enumerate(d.itertuples()):
        if pilot and not row.date.startswith("2019-01"):
            continue
        deep = row.deep or (pilot and row.weekly)
        for j, s in enumerate(["daily", "weekly"] if row.weekly else ["daily"]):
            for k, kind in enumerate(
                ["base", "repeat", "fine"] if deep and not j else ["base"]
            ):
                n = (2048 if pilot else 8192) * (1 if not k else 4 if pilot else 8)
                yield (
                    row.date,
                    s,
                    cache,
                    fits.loc[row.date],
                    kind,
                    n,
                    55000000 + i * 100 + j * 10 + k * 2,
                    deep and not j,
                )


def checkpoint(job, folder, identity):
    date, schedule, cache, _, kind, *_ = job
    key = date[:7].replace("-", "")
    source = cache / (key + ".csv.gz")
    token = identity + digest(source) + digest(cache / (key + ".json"))
    target = folder / f"{date}-{schedule}-{kind}.csv"
    marker = target.with_suffix(".json")
    if (
        target.exists()
        and marker.exists()
        and marker.read_text() == token + digest(target)
    ):
        return pd.read_csv(target, float_precision="round_trip")
    frame = simulate(job)
    frame.to_csv(target, index=False)
    marker.write_text(token + digest(target))
    return frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=2)
    args = parser.parse_args()
    folder = Path("scratch/greeks-pilot" if args.pilot else "scratch/greeks")
    folder.mkdir(exist_ok=True)
    from research.risk.risk_tables import report

    plan = list(jobs(args.pilot))
    cache = folder / "jobs"
    cache.mkdir(exist_ok=True)
    hashes = {
        str(f): digest(f)
        for f in [
            ROOT / "design.csv",
            Path("evidence/population/points.csv"),
            Path("scratch/build/path_risk"),
            Path("research/risk/historical_risk.py"),
            Path("research/risk/stencils.py"),
        ]
    }
    with ThreadPoolExecutor(args.workers) as pool:
        frames = list(
            pool.map(lambda job: checkpoint(job, cache, json.dumps(hashes)), plan)
        )
    x = pd.concat(frames, ignore_index=True)
    tables = report(x, plan)
    run = {
        "inputs": hashes,
        "pilot": args.pilot,
        "dates": x.date.nunique(),
        "jobs": len(plan),
        "rows": len(x),
        "design": digest(ROOT / "design.csv"),
        "binary": digest(Path("scratch/build/path_risk")),
    }
    with ZipFile(folder.with_suffix(".tmp"), "w", ZIP_DEFLATED) as z:
        for name, frame in {"estimates": x, **tables}.items():
            file = folder / (name + ".csv")
            frame.to_csv(file, index=False)
            z.write(file, file.name)
        z.writestr("run.json", json.dumps(run, indent=2))
    folder.with_suffix(".tmp").replace(folder.with_suffix(".zip"))
    print(run)


if __name__ == "__main__":
    main()

"""Run paired historical sensitivities from private monthly checkpoints."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from research import BUILD
from research.data.market import digest
from research.native import LIBRARY
from research.risk.risk_design import ROOT, inputs, jobs
from research.risk.risk_tables import report
from research.risk.stencils import Plan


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

    plan = list(jobs(args.pilot))
    cache = folder / "jobs"
    cache.mkdir(exist_ok=True)
    hashes = {
        str(f): digest(f)
        for f in [
            ROOT / "design.csv",
            Path("evidence/population/points.csv"),
            BUILD / "path_risk",
            LIBRARY,
            Path("research/native.py"),
            Path("research/__init__.py"),
            Path("research/risk/historical_risk.py"),
            Path("research/risk/stencils.py"),
            Path("research/risk/risk_design.py"),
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
        "binary": digest(BUILD / "path_risk"),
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

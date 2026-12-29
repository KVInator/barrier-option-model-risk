"""Price the frozen historical population in restartable monthly jobs."""

import argparse
import json
import multiprocessing as mp
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from research import BUILD
from research.calibration.calibrate import select
from research.data.chains import Archive
from research.data.market import digest
from research.data.sessions import DATES, study_calendar
from research.native import LIBRARY
from research.pricing.contracts import targets
from research.pricing.reprice import compare

ROOT = Path("evidence/population")


def population():
    fits = pd.concat(
        [
            pd.read_csv(ROOT / (name + ".csv"), float_precision="round_trip")
            for name in ("points", "spread")
        ]
    )
    if fits.duplicated(["date", "scenario"]).any() or len(fits) != 5774:
        raise ValueError("Unexpected calibration population")
    return fits


def plans(detail, stress):
    yield "base", "qem", 16384, 168
    if detail or stress:
        yield "refined", "qem", 65536, 336
        yield "euler", "fte", 16384, 336


def session(date, data, fits, index, detail, control):
    selected = list(targets(data, detail))
    primary = fits[fits.scenario == "points"].iloc[0]
    stress = 2 * primary.kappa * primary.theta / primary.xi**2 < 0.1
    errors = []
    prices = []
    core = False
    for j, (row, target, pct) in enumerate(selected):
        central = target == 30 and pct == 100
        core |= central
        for fit in fits.itertuples():
            base = fit.scenario == "points"
            if not central and not base:
                continue
            for schedule, obs in enumerate(
                (round(row.days / 7), round(row.days * 252 / 365))
            ):
                seed = 5300000 + index * 100 + 2 * j + schedule
                for run, scheme, paths, steps in plans(
                    detail and central and base, stress and central and base
                ):
                    labels = {
                        "date": date,
                        "target_days": target,
                        "target_pct": pct,
                        "schedule": ("weekly", "daily")[schedule],
                        "run": run,
                    }
                    try:
                        x = compare(
                            row,
                            fit,
                            obs,
                            seed,
                            scheme,
                            paths,
                            steps,
                            control
                            and base
                            and central
                            and schedule == 1
                            and run == "refined",
                        )
                    except (ValueError, RuntimeError) as exc:
                        errors.append(
                            {**labels, "scenario": fit.scenario, "reason": str(exc)}
                        )
                    else:
                        prices.append(x.assign(**labels))
    if not core:
        errors.append(
            {
                "date": date,
                "scenario": "points",
                "reason": "No eligible central contract",
            }
        )
    return prices, errors


def month(job):
    name, root, panel_path, folder, identity, fresh, pilot = job
    key = name[8:14]
    marker = folder / (key + ".json")
    file = folder / (key + ".csv.gz")
    archive = Archive(root)
    if marker.exists() and not fresh:
        meta = json.loads(marker.read_text())
        if (
            meta["identity"] != identity
            or meta["digest"] != digest(file)
            or digest(root / name) != archive.expected.loc[name, "frozen_sha256"]
        ):
            raise ValueError(f"Stale checkpoint {key}. Inspect inputs before --fresh")
        print(key, "reused", flush=True)
        return marker
    marker.unlink(missing_ok=True)
    panel = pd.read_csv(panel_path, index_col="date", parse_dates=["date"])
    early = study_calendar().early_closes
    _, pairs = archive.inspect(name)
    fits = population()
    detail = set(pd.read_csv("evidence/model_risk/contracts/design.csv").date)
    prices, errors, dates = [], [], []
    for index, date in enumerate(sorted(fits.date.unique())):
        if date.replace("-", "")[:6] != key:
            continue
        dates.append(date)
        data = select(pairs[pairs.date == date], panel, early)
        batch, issues = session(
            date,
            data,
            fits[fits.date == date],
            index,
            date in detail,
            date in DATES or (pilot and date == "2019-01-22"),
        )
        prices.extend(batch)
        errors.extend(issues)
    if not prices:
        raise ValueError(f"No prices {key}")
    pd.concat(prices).to_csv(file, index=False, compression="gzip")
    tmp = marker.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(
            {
                "identity": identity,
                "digest": digest(file),
                "dates": dates,
                "errors": errors,
            }
        )
    )
    tmp.replace(marker)
    print(key, len(dates), "dates", len(errors), "exceptions", flush=True)
    return marker


def execute(panel, root, pilot, workers, fresh):
    for key in (
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "OMP_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
    ):
        os.environ[key] = "1"
    if digest(panel) != json.loads((ROOT / "run.json").read_text())["panel"]:
        raise ValueError("Different market panel")
    folder = Path("scratch/repricing-pilot" if pilot else "scratch/repricing")
    cache = folder / "months"
    cache.mkdir(exist_ok=True, parents=True)
    names = Archive(root).select(pilot)
    files = [
        panel,
        Path("evidence/model_risk/contracts/design.csv"),
        *ROOT.glob("*.csv"),
        *(
            p
            for p in Path("research").rglob("*.py")
            if "tests" not in p.parts
            and p.name
            not in {"barrier_report.py", "reconcile_prices.py", "payoff_review.py"}
        ),
        LIBRARY,
        BUILD / "pde",
        *BUILD.glob("libfourier.*"),
    ]
    identity = {str(f): digest(f) for f in files}
    # Keep the archive key stable for readers of earlier monthly reports.
    identity["config/optionsdx.csv"] = digest(Path("research/config/optionsdx.csv"))
    jobs = [(n, root, panel, cache, identity, fresh, pilot) for n in names]
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("spawn")) as pool:
        markers = list(pool.map(month, jobs))
    from research.pricing.barrier_report import report

    report(folder, markers, pilot)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--options", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2, choices=range(1, 9))
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--fresh", action="store_true")
    args = parser.parse_args()
    execute(args.panel, args.options, args.pilot, args.workers, args.fresh)

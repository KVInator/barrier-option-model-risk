"""Targeted convergence checks on frozen contracts and matched lower barriers."""

import argparse
from dataclasses import replace
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import pandas as pd

from research.risk.greek_replay import KEY, pde, pool, replay
from research.risk.historical_risk import inputs, jobs
from research.risk.stencils import Plan

ROOT = Path("evidence/residual")
INDEX = ["side", "right", "metric"]


def meshes(r, b):
    cases = {
        "anchor": {},
        "space": {"cells": 24},
        "variance": {"levels": 48},
        "time": {"stride": 6},
        "domain": {"width": 1.25},
        "cap": {"ceiling": 1.5},
        "small": {"h": 0.25},
        "large": {"h": 1.0},
    }
    series = {}
    for name, settings in cases.items():
        config = {"cells": 36, "levels": 72, "stride": 12, **settings}
        a = pde(r, b, **config).set_index(INDEX)
        series[name] = a.iloc[:, 0]
    x = pd.DataFrame(series)
    if len(x) != 8 or not np.isfinite(x).all().all():
        raise ValueError("Incomplete PDE sweep")
    x["movement"] = (
        x[["space", "variance", "time", "domain", "cap"]]
        .sub(x.anchor, axis=0)
        .abs()
        .max(axis=1)
    )
    return x.reset_index()


def simulate(r, b, seed, pilot):
    plan = Plan(b)
    for h in (0.25, 0.5, 1.0):
        up, down = replace(b, spot=100 + h), replace(b, spot=100 - h)
        plan.add("delta", h, [(up, 0.5 / h), (down, -0.5 / h)])
        plan.add("gamma", h, [(up, 1 / h**2), (down, 1 / h**2), (b, -2 / h**2)])
    blocks = []
    for i, (factor, n) in enumerate(
        [(2, 65536), (2, 262144), (1, 262144), (4, 262144)]
    ):
        paths = n // 16 if pilot else n
        a = plan.execute(
            100 * r.strike / r.spot,
            r.obs,
            r.steps * factor,
            paths,
            seed + i,
            audit=True,
        )
        blocks.append(
            a.query("distance==5 and leg=='out' and metric!='price'").assign(
                factor=factor, paths=paths, seed=seed + i, trial=i
            )
        )
    return pd.concat(blocks)


def assess(mc, mesh):
    x = mc.query("bump==0.5").pivot(
        index=INDEX, columns="trial", values=["value", "half95", "paid_switches"]
    )
    x.columns = [f"{k}_{i}" for k, i in x.columns]
    y = mesh.merge(x.reset_index(), validate="one_to_one")
    y["gap"] = y.value_3 - y.anchor
    y["sampling"] = (y.value_0 - y.value_1).abs() > np.hypot(y.half95_0, y.half95_1)
    y["time_flag"] = (y.value_3 - y.value_1).abs() > np.hypot(y.half95_3, y.half95_1)
    y["coarse_flag"] = (y.value_2 - y.value_1).abs() > np.hypot(y.half95_2, y.half95_1)
    y["bump_span"] = (y.large - y.small).abs()
    y["bump_flag"] = y.bump_span > y.half95_3 + y.movement
    if len(y) != 8 or len(mc) != 96:
        raise ValueError("Incomplete convergence grid")
    y["decision"] = np.select(
        [
            y.filter(like="half95").isna().any(axis=1) | (y.paid_switches_3 < 30),
            y.movement > y.half95_3,
            y.time_flag,
            y.gap.abs() > y.half95_3 + y.movement,
            y.sampling,
            y.bump_flag,
        ],
        [
            "limited support",
            "mesh sensitive",
            "time flag",
            "unresolved",
            "sampling flag",
            "bump sensitive",
        ],
        default="consistent",
    )
    return y


def extend(r, b, targets, pilot):
    block = 16384 if pilot else 65536
    raw = pd.concat(
        [replay(r, b, targets, 64000000 + i, block).assign(batch=i) for i in range(16)]
    )
    results = []
    for n in (4, 8, 16):
        x = (
            raw[raw.batch < n]
            .groupby(KEY)
            .apply(pool, include_groups=False)
            .reset_index()
        )
        y = targets[KEY + ["date", "reference", "ratio"]].merge(
            x, validate="one_to_one"
        )
        y["half95"] = 1.96 * y.pooled_se
        y["gap"] = y.pooled - y.reference
        y["decision"] = np.select(
            [(y.paid < 30) | (y.pooled_se <= 0), y.gap.abs() > y.half95],
            ["limited support", "unresolved"],
            default="consistent",
        )
        results.append(y)
    return pd.concat(results), raw


def run(pilot):
    targets = pd.read_csv(
        "evidence/greek_review/pilot_replication.csv"
        if pilot
        else ROOT / "replication.csv"
    )
    targets = (
        targets.query("metric=='barrier'")
        if pilot
        else targets.query("status=='unresolved'")
    )
    exceptions = pd.read_csv(ROOT / "mesh.csv").query("decision=='unresolved'")
    dates = set(exceptions.date) | set(targets.date)
    results = {"mesh": [], "mc": [], "decisions": [], "bs": [], "streams": []}
    for i, (date, s, cache, p, kind, _, _, deep) in enumerate(jobs(pilot)):
        if not deep or kind != "base" or (not pilot and date not in dates):
            continue
        print(date, flush=True)
        r, models = inputs(date, s, cache, p)
        if date in set(targets.date):
            a, b = extend(r, models["BS"], targets[targets.date == date], pilot)
            results["bs"].append(a)
            results["streams"].append(b.assign(date=date))
        mesh = meshes(r, models["Heston"])
        mc = simulate(r, models["Heston"], 65000000 + i * 10, pilot)
        for name, x in [("mesh", mesh), ("mc", mc), ("decisions", assess(mc, mesh))]:
            results[name].append(x.assign(date=date))
    tables = {k: pd.concat(v) for k, v in results.items()}
    if not pilot and set(tables["decisions"].date) != dates:
        raise ValueError("Missing historical dates")
    dest = "scratch/residual-pilot.zip" if pilot else "scratch/residual.zip"
    with ZipFile(dest, "w", ZIP_DEFLATED) as z:
        for name, x in tables.items():
            z.writestr(name + ".csv", x.to_csv(index=False))
    print(tables["decisions"].groupby(["side", "decision"]).size())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", action="store_true")
    run(parser.parse_args().pilot)

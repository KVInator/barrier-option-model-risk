"""Replay selected controls without touching the historical simulation cache."""

import argparse
import subprocess
from io import StringIO
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import pandas as pd

from research import BUILD
from research.native import pool_streams
from research.risk.risk_design import inputs, jobs
from research.risk.stencils import Plan

KEY = ["distance", "side", "right", "leg", "metric", "bump"]


def replay(r, base, targets, seed, paths):
    source = Plan(base)
    source.greeks(True)
    nodes = list(source.nodes)
    plan = Plan(base)
    for key in (
        targets[["metric", "bump"]].drop_duplicates().itertuples(index=False, name=None)
    ):
        plan.add(*key, [(nodes[i], w) for i, w in source.rows[key].items()])
    x = plan.execute(100 * r.strike / r.spot, r.obs, r.obs, paths, seed, audit=True)
    out = targets[KEY].merge(x, validate="one_to_one")
    if len(out) != len(targets):
        raise ValueError("Incomplete stencil replay")
    return out.assign(seed=seed, paths=paths)


def pool(x):
    if x.paths.nunique() != 1 or ("seed" in x and not x.seed.is_unique):
        raise ValueError("Require distinct equal-budget replications")
    mean, empirical, propagated = pool_streams([x.value], [x.se])[0]
    return pd.Series(
        {
            "paths": x.paths.sum(),
            "pooled": mean,
            "empirical": empirical,
            "pooled_se": propagated,
            "paid": x.paid_switches.sum(),
            "switching": x.switch_value.mean(),
            "smooth": x.smooth_value.mean(),
            "peak": x.largest_share.max(),
        }
    )


def challenge(r, base, targets, seed):
    original = []
    for (stream, n), block in targets.groupby(["seed", "paths"]):
        original.append(replay(r, base, block, int(stream), int(n)))
    old = pd.concat(original)
    fresh = []
    for i in range(16):
        block = targets if i < 4 else targets[targets.ratio.abs() > 5]
        if block.empty:
            break
        fresh.append(replay(r, base, block, seed + i, 65536).assign(batch=i))
    raw = pd.concat(fresh)
    stats = []
    for count in (4, 16):
        sample = (
            raw if count == 4 else raw.merge(targets.loc[targets.ratio.abs() > 5, KEY])
        )
        if sample.empty:
            continue
        summary = (
            sample[sample.batch < count]
            .groupby(KEY)
            .apply(pool, include_groups=False)
            .reset_index()
        )
        stats.append(summary)
    keys = KEY + ["seed", "paths"]
    result = targets.merge(
        old, on=keys, suffixes=("", "_replay"), validate="one_to_one"
    )
    np.testing.assert_allclose(result.value, result.value_replay, atol=1e-8, rtol=1e-9)
    result = result.rename(columns={"paths": "original_paths"}).merge(
        pd.concat(stats), on=KEY, validate="one_to_many"
    )
    result["z"] = (result.pooled - result.reference) / result.pooled_se.where(
        result.pooled_se > 0
    )
    result["half95_pool"] = 1.96 * result.pooled_se
    result["status"] = np.where(
        result.z.abs() <= 1.96, "sampling-sensitive", "unresolved"
    )
    return result, raw.assign(date=targets.date.iloc[0])


def pde(r, b, cells, *, levels=None, stride=None, width=1.0, ceiling=1.0, h=0.5):
    cap = max(1.0, 4 * b.initial, 5 * b.theta)
    prices = []
    for spot in (100 - h, 100, 100 + h):
        args = [
            b.rate,
            b.initial,
            b.kappa,
            b.theta,
            b.xi,
            b.rho,
            r.obs,
            cells,
            levels or 2 * cells,
            r.obs * (stride or cells // 4),
            width * max(0.5, 5 * np.sqrt(b.initial * b.years)),
            ceiling * cap,
            b.carry,
            b.years,
            100 * r.strike / r.spot,
            spot,
        ]
        text = subprocess.check_output([BUILD / "pde", *map(str, args)], text=True)
        prices.append(
            pd.read_csv(StringIO(text), names=["side", "right", "pv"])
            .set_index(["side", "right"])
            .pv
        )
    lo, mid, hi = prices
    return (
        pd.DataFrame(
            {"delta": (hi - lo) / (2 * h), "gamma": (hi + lo - 2 * mid) / h**2}
        )
        .reset_index()
        .melt(["side", "right"], var_name="metric", value_name=f"mesh{cells}")
    )


def benchmark(r, b, grid, seed):
    keys = ["side", "right", "metric"]
    x = grid.query(
        "model=='Heston' and leg=='out' and distance==5 and metric in ['delta','gamma'] and bump==0.5"
    ).copy()
    if len(x) != 8:
        raise ValueError("Incomplete knockout grid")
    for cells in (12, 24):
        x = x.merge(pde(r, b, cells), on=keys, validate="one_to_one")
    x["mesh_move"] = (x.mesh24 - x.mesh12).abs()
    x["gap"] = x.value_fine - x.mesh24
    x["status"] = np.select(
        [
            x.half95_fine.isna()
            | (x.mesh_move > x.half95_fine)
            | (x.gap.abs() > x.half95_fine + x.mesh_move),
            x.unresolved,
        ],
        ["unresolved", "sampling-sensitive"],
        default="consistent",
    )
    # A third stream on the fine time grid separates repeatability from PDE movement.
    extra = Plan(b)
    extra.spot_derivatives(0.5)
    fresh = extra.execute(
        100 * r.strike / r.spot, r.obs, 2 * r.steps, 131072, seed, audit=True
    )
    x = x.merge(fresh, on=KEY, validate="one_to_one")
    x["new_seed"] = seed
    x["new_paths"] = 131072
    x["new_gap"] = x.value - x.mesh24
    x["decision"] = np.select(
        [
            x.half95.isna()
            | (x.mesh_move > x.half95)
            | (x.new_gap.abs() > x.half95 + x.mesh_move),
            (x.status != "consistent") | (x.paid_switches < 30),
        ],
        ["unresolved", "sampling-sensitive"],
        default="consistent",
    )
    return x


def main(pilot):
    suffix = "-pilot" if pilot else ""
    with ZipFile(f"scratch/greeks{suffix}.zip") as z:
        controls = pd.read_csv(z.open("controls.csv"))
        grid = pd.read_csv(z.open("grid.csv"))
    targets = controls.query("model=='BS' and abs(ratio)>3")
    results, streams, mesh, diagnostics = [], [], [], []
    for i, (date, s, cache, p, kind, job_paths, job_seed, deep) in enumerate(
        jobs(pilot)
    ):
        if not deep or kind != "base":
            continue
        print(date, flush=True)
        r, models = inputs(date, s, cache, p)
        for model, node in models.items():
            plan = Plan(node)
            plan.greeks(True)
            steps = r.obs if model == "BS" else r.steps
            frame = plan.execute(
                100 * r.strike / r.spot,
                r.obs,
                steps,
                job_paths,
                job_seed + int(model == "BS"),
                audit=True,
            )
            diagnostics.append(frame.assign(date=date, model=model))
        block = targets[targets.date == date]
        if len(block):
            a, b = challenge(r, models["BS"], block, 62000000 + i * 100)
            results.append(a)
            streams.append(b)
        mesh.append(
            benchmark(r, models["Heston"], grid[grid.date == date], 63000000 + i)
        )
    summary = pd.concat(results)
    if len(summary[summary.paths == 262144]) != len(targets):
        raise ValueError("Missing exceptions")
    with ZipFile(f"scratch/replay55{suffix}.zip", "w", ZIP_DEFLATED) as z:
        for name, x in [
            ("replication", summary),
            ("streams", pd.concat(streams)),
            ("mesh", pd.concat(mesh)),
            ("diagnostics", pd.concat(diagnostics)),
        ]:
            z.writestr(name + ".csv", x.to_csv(index=False))
    print(summary.groupby(["paths", "status"]).size())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", action="store_true")
    main(parser.parse_args().pilot)

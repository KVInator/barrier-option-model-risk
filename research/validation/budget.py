"""Compare like contracts. Preserve individual uncertainties rather than adding risks."""

import json

import numpy as np
import pandas as pd
from scipy.stats import t

from research.data.market import digest
from research.validation.replicas import BASE, BUDGETS, KEY, ROOT, design


def verify(data, kind):
    expected = {(j[0], j[3], j[4], j[5], j[6]) for j in design(kind)}
    run = ["date", "scheme", "steps", "paths", "seed"]
    if (
        set(data[run].itertuples(index=False, name=None)) != expected
        or data.duplicated(run + KEY[1:] + ["obs"]).any()
    ):
        raise ValueError("Incomplete design or duplicate estimates")
    if (
        data.isna().any().any()
        or not data.parity.eq(0).all()
        or not np.isfinite(data.select_dtypes("number")).all().all()
    ):
        raise ValueError("Invalid estimate")
    for key, g in data.groupby(run):
        obs = (
            {335: {5}, 336: {1, 7, 21, 84, 336}}.get(key[2], {1, 7, 21})
            if kind == "grids" and key[3] == 16384
            else {1, 7, 21}
        )
        if len(g) != 8 * len(obs) or set(g.obs) != obs:
            raise ValueError("Incomplete observations")


def sampled(data):
    prices = pd.read_csv(BASE / "prices.csv").query("distance==5 and obs==21")
    runs = data.query("obs==21").merge(
        prices[KEY + ["bs", "model_gap"]], on=KEY, validate="many_to_one"
    )
    runs["gap"] = runs.mc - runs.bs
    runs["reversal"] = runs.gap * runs.model_gap < 0
    runs["reported"] = (runs.positive >= 30) & (runs.se > 0)
    summary = (
        runs.groupby(KEY + ["paths"])
        .agg(
            mean=("mc", "mean"),
            gap=("gap", "mean"),
            sd=("mc", "std"),
            mean_se=("se", "mean"),
            reversed=("reversal", "sum"),
            reported=("reported", "sum"),
            min_positive=("positive", "min"),
        )
        .reset_index()
    )
    summary["half_width"] = t.ppf(0.975, 31) * summary.sd / np.sqrt(32)
    summary["slope"] = summary.groupby(KEY).sd.transform(
        lambda x: np.polyfit(np.log(BUDGETS), np.log(x), 1)[0]
    )
    summary.to_csv(ROOT / "sampling.csv", index=False)
    hit = data.query("paths==131072 and obs==1").merge(
        pd.read_csv(BASE / "terminal.csv")[KEY + ["reference"]],
        on=KEY,
        validate="many_to_one",
    )
    hit["error"] = hit.mc - hit.reference
    hit["valid"] = (hit.positive >= 30) & (hit.se > 0)
    hit["outside"] = hit.valid & (hit.error.abs() > 1.96 * hit.se)
    check = hit.groupby(KEY).agg(
        error=("error", "mean"),
        se=("se", lambda x: np.linalg.norm(x) / len(x)),
        reported=("valid", "sum"),
        outside=("outside", "sum"),
    )
    check["z"] = check.error / check.se.where(check.reported.eq(32))
    check.to_csv(ROOT / "terminal.csv")
    return summary[summary.paths == max(BUDGETS)].set_index(KEY)


def aggregate(d, keys):
    return d.groupby(KEY + keys).agg(
        mc=("mc", "mean"),
        se=("se", lambda x: np.linalg.norm(x) / len(x)),
        hit=("hits", lambda x: x.mean() / 16384),
        min_positive=("positive", "min"),
        replicas=("seed", "size"),
    )


def diagnostics(data, base):
    grid = (
        aggregate(data.query("obs==21 and paths==32768"), ["scheme", "steps"])
        .drop(columns="hit")
        .join(base[["mean", "sd", "gap"]])
    )
    grid["difference"] = grid.mc - grid["mean"]
    grid["half_width"] = 1.96 * np.hypot(grid.se, grid.sd / np.sqrt(32))
    grid.loc[grid.min_positive < 30, "half_width"] = np.nan
    grid.to_csv(ROOT / "refinement.csv")
    monitor = aggregate(data.query("paths==16384"), ["obs"])
    monitor.to_csv(ROOT / "monitoring.csv")
    change = data.query("paths==16384 and obs==7").copy()
    dense = data.query("paths==16384 and obs==21")
    matched = change.merge(
        dense, on=KEY + ["seed"], suffixes=("_7", "_21"), validate="one_to_one"
    )
    matched["difference"] = matched.mc_21 - matched.mc_7
    base["monitor"] = matched.groupby(KEY).difference.mean()
    base["monitor_se"] = matched.groupby(KEY).difference.sem()
    base["monitor_sensitive"] = base.monitor.abs() > t.ppf(0.975, 7) * base.monitor_se
    # Compare independent runs against the seed mean, not a single fine path set.
    grid["flag"] = (grid.difference.abs() > grid.half_width) & (grid.min_positive >= 30)
    fine = grid.reset_index().query("steps>=336")
    base["grid_sparse"] = fine.groupby(KEY).min_positive.min() < 30
    base["grid_sensitive"] = fine.groupby(KEY).flag.any()
    paired = pd.read_csv(ROOT / "coupled.csv").query("fine>=672")
    if len(paired) != 32 or paired.duplicated(KEY + ["fine"]).any():
        raise ValueError("Incomplete paired comparison")
    paired["warning"] = paired.change.abs() > 1.96 * paired.se
    base["paired_warning"] = (
        paired.groupby(KEY).warning.any().reindex(base.index, fill_value=False)
    )
    base["grid_sensitive"] |= base.paired_warning
    base["max_grid_shift"] = fine.difference.abs().groupby([fine[k] for k in KEY]).max()
    base["same_sign"] = (
        fine.assign(ok=lambda x: (x.gap + x.difference) * x.gap > 0)
        .groupby(KEY)["ok"]
        .all()
    )
    return base


def classify(base):
    contrasts = (
        pd.read_csv(BASE / "contrasts.csv").query("objective=='spread'").set_index(KEY)
    )
    shocks = pd.read_csv(ROOT / "shocks.csv").query("factor=='feller'").set_index(KEY)
    for name, other in [("spread", contrasts), ("feller", shocks)]:
        base[name] = other.mc - base["mean"]
        base[name + "_se"] = np.hypot(other.se, base.sd / np.sqrt(32))
    base["feller_sparse"] = shocks.positive < 30
    base.loc[base.feller_sparse, "feller_se"] = np.nan
    base["calibration_sensitive"] = (base.spread.abs() > 1.96 * base.spread_se) | (
        base.feller.abs() > 1.96 * base.feller_se
    )
    base["sampling_limited"] = (base.gap.abs() <= base.half_width) | (
        base.reported < 32
    )
    base["model_z"] = base.gap / (base.sd / np.sqrt(32))
    base["resolved"] = (
        ~base.grid_sparse
        & ~base.sampling_limited
        & ~base.grid_sensitive
        & base.same_sign
    )
    mesh = pd.read_csv(ROOT / "mesh.csv").query("date!='constant' and obs==21")
    bench = (
        pd.read_csv(BASE / "prices.csv")
        .query("distance==5 and obs==21 and leg=='out'")
        .copy()
    )
    bench = bench.merge(
        pd.read_csv(BASE / "prices.csv").query("distance==5 and obs==21 and leg=='in'")[
            KEY[:-1] + ["bs"]
        ],
        on=KEY[:-1],
        validate="one_to_one",
    )
    bench["vanilla"] = bench.bs_x + bench.bs_y
    mesh = mesh.merge(bench[KEY[:-1] + ["vanilla"]], on=KEY[:-1], validate="one_to_one")
    both = pd.concat(
        [
            mesh.assign(leg="out", pde=mesh.fine),
            mesh.assign(leg="in", pde=mesh.vanilla - mesh.fine),
        ]
    ).set_index(KEY)
    base = base.join(both[["pde", "change", "stable"]])
    base["pde_difference"] = base["mean"] - base.pde
    base["pde_warning"] = base.pde.notna() & (
        ~base.stable.eq(True)
        | ((base.gap - base.pde_difference) * np.sign(base.gap) <= base.change)
        | (base.pde_difference.abs() > base.half_width + base.change)
    )
    base["resolved"] &= ~base.pde_warning
    if (
        len(base) != 40
        or base.pde.count() != 16
        or base[["spread", "feller"]].isna().any().any()
    ):
        raise ValueError("Incomplete comparisons")
    base.join(
        pd.read_csv(ROOT / "carry.csv").set_index(KEY), validate="one_to_one"
    ).to_csv(ROOT / "budget.csv")


def main():
    seeds, grids = [pd.read_csv(ROOT / (name + ".csv")) for name in ("seeds", "grids")]
    verify(seeds, "seeds")
    verify(grids, "grids")
    classify(diagnostics(grids, sampled(seeds)))
    files = ["runs.csv", "prices.csv", "contrasts.csv", "terminal.csv"]
    meta = {
        "inputs": {name: digest(BASE / name) for name in files},
        "seeds": 32,
        "budgets": BUDGETS,
        "grid_runs": len(list(design("grids"))),
        "seed_rows": len(seeds),
    }
    (ROOT / "run.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main()

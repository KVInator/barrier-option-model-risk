"""Post-selection pilot check of both signs and all eight 5% Delta legs."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from research.risk.historical_risk import inputs, jobs
from research.risk.stencils import Plan


def run(folder):
    date, s, cache, p, *_ = next(jobs(True))
    r, models = inputs(date, s, cache, p)
    b = models["BS"]
    plan = Plan(b)
    plan.pair("delta", 0.5, lambda u: replace(b, spot=100 + u))
    keys = ["side", "right", "leg"]
    ref = pd.read_csv(folder / "controls.csv").query(
        "model=='BS' and metric=='delta' and bump==.5 and run=='repeat'"
    )
    results = []
    for seed in range(58000000, 58000016):
        x = plan.execute(100 * r.strike / r.spot, r.obs, r.obs, 16384, seed)
        results.append(x.query("metric=='delta' and distance==5"))
    means = (
        pd.concat(results)
        .groupby(keys)
        .agg(
            pooled=("value", "mean"),
            empirical=("value", "sem"),
            pooled_se=("se", lambda v: np.linalg.norm(v) / len(v)),
        )
        .reset_index()
    )
    out = ref[keys + ["value", "reference", "ratio"]].merge(
        means, on=keys, validate="one_to_one"
    )
    out["z"] = (out.pooled - out.reference) / out.pooled_se
    if len(out) != 8:
        raise ValueError("Incomplete Delta controls")
    out.to_csv(folder / "delta.csv", index=False)
    print(out.to_string(index=False))


if __name__ == "__main__":
    run(Path("scratch/greeks-pilot"))

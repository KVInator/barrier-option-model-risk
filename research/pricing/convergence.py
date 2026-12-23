"""Repeat the matched grid and Brownian bridge experiments across seeds."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t

from research import BUILD
from research.data.market import digest
from research.data.sessions import DATES
from research.pricing.benchmark import run_engine, snapshot
from research.pricing.reference import analytical, quadrature

BUDGETS = (4096, 16384, 65536)
REPEATS = 32
KEYS = ["date", "steps", "right", "side", "leg"]
GROUP = ["steps", "paths", "method"]


def simulations(binary, panel):
    for i, date in enumerate(DATES):
        case = snapshot(panel.loc[date])
        continuous = analytical(case)
        for steps in (5, 21):
            grid = quadrature(case, steps, 256, continuous)
            for j, paths in enumerate(BUDGETS):
                for repeat in range(REPEATS):
                    seed = 5000000 + 100000 * i + 1000 * steps + 100 * j + repeat
                    for key, obs in run_engine(binary, case, steps, paths, seed):
                        if key[2] == "vanilla":
                            continue
                        pv, bridge, se, bridge_se, parity = [
                            float(obs[k])
                            for k in (
                                "mc",
                                "bridge",
                                "se",
                                "bridge_se",
                                "bridge_parity_error",
                            )
                        ]
                        if not np.isfinite(
                            [
                                pv,
                                bridge,
                                se,
                                bridge_se,
                                parity,
                                continuous[key],
                                grid[key],
                            ]
                        ).all():
                            raise ValueError("Nonfinite estimator or reference")
                        sign = 1 if key[2] == "out" else -1
                        if parity > 1e-10 or sign * (pv - bridge) < -1e-10:
                            raise ValueError(
                                f"Monitoring or parity failure at {seed}, {key}"
                            )
                        yield dict(
                            zip(KEYS, [date, steps, *key], strict=True),
                            paths=paths,
                            seed=seed,
                            grid=pv,
                            bridge=bridge,
                            grid_se=se,
                            bridge_se=bridge_se,
                            grid_positive=int(obs["positive"]),
                            bridge_positive=int(obs["bridge_positive"]),
                            discrete=grid[key],
                            continuous=continuous[key],
                            parity=parity,
                        )


def summarize(df):
    """Pool squared errors, retaining the contract as the unit of comparison."""
    frames = []
    for method, ref in [("grid", "discrete"), ("bridge", "continuous")]:
        err = df[method] - df[ref]
        se = df[method + "_se"]
        valid = (df[method + "_positive"] >= 30) & (se > 0)
        frames.append(
            df.assign(
                method=method,
                error=err,
                squared=err**2,
                variance=se**2,
                reported=valid,
                covered=valid & (err.abs() <= 1.96 * se),
            )
        )
    combined = pd.concat(frames)

    def metrics(keys):
        result = combined.groupby(keys).agg(
            estimates=("error", "size"),
            mean_error=("error", "mean"),
            mse=("squared", "mean"),
            mean_variance=("variance", "mean"),
            reported=("reported", "sum"),
            covered=("covered", "sum"),
        )
        result["rmse"] = np.sqrt(result.pop("mse"))
        result["rms_se"] = np.sqrt(result.pop("mean_variance"))
        return result.reset_index()

    return metrics(GROUP), metrics(KEYS + ["paths", "method"])


def paired(df):
    """Estimate the monitoring premium with uncertainty across paired seeds."""
    values = df.assign(gap=df.grid - df.bridge, target=df.discrete - df.continuous)
    table = values.groupby(KEYS + ["paths"]).agg(
        target=("target", "first"),
        estimate=("gap", "mean"),
        sd=("gap", "std"),
        n=("seed", "nunique"),
    )
    half = t.ppf(0.975, table.n - 1) * table.pop("sd") / np.sqrt(table.n)
    return table.assign(
        lower=table.estimate - half, upper=table.estimate + half
    ).reset_index()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--binary", type=Path, default=BUILD / "price")
    args = parser.parse_args()
    out = Path("scratch/convergence")
    out.mkdir(exist_ok=True, parents=True)
    marker = out / "run.json"
    marker.unlink(missing_ok=True)
    panel = pd.read_csv(args.panel, index_col="date")
    runs = pd.DataFrame(simulations(args.binary, panel))
    if (
        runs.seed.nunique() != len(DATES) * 2 * len(BUDGETS) * REPEATS
        or not runs.groupby("seed").size().eq(8).all()
    ):
        raise ValueError("Missing contracts or repeated seed")
    summary, detail = summarize(runs)
    gaps = paired(runs)
    runs.to_csv(out / "seeds.csv", index=False)
    summary.to_csv(out / "summary.csv", index=False)
    detail.to_csv(out / "contracts.csv", index=False)
    gaps.to_csv(out / "paired.csv", index=False)
    report = {
        "panel_sha256": digest(args.panel),
        "repeats": REPEATS,
        "paths": BUDGETS,
        "simulations": runs.seed.nunique(),
        "max_bridge_parity_error": float(runs.parity.max()),
    }
    marker.write_text(json.dumps(report, indent=2) + "\n")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()

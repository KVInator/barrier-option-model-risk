"""Run the C++ engine and compare prices under matching observation rules."""

import argparse
import csv
import json
import subprocess
from dataclasses import astuple
from pathlib import Path

import numpy as np
import pandas as pd
import QuantLib as ql

from research.data.market import digest
from research.pricing.reference import Case, analytical, quadrature
from research.visualisation.pricing_plot import render

DATES = ["2018-12-21", "2019-12-31", "2020-03-16", "2022-06-13", "2023-12-29"]


def run_engine(binary, c, steps, paths, seed):
    values = [*astuple(c)[:-1], c.years, steps, paths, seed]
    proc = subprocess.run(
        [str(binary.resolve()), *map(str, values)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr)
    rows = list(csv.DictReader(proc.stdout.splitlines()))
    if len(rows) != 12:
        raise ValueError("Unexpected engine output")
    for row in rows:
        if float(row["parity_error"]) != 0:
            raise ValueError("Pathwise parity failed")
        if row["leg"] == "vanilla" and row["side"] == "up":
            continue
        key = tuple(row[k] for k in ("right", "side", "leg"))
        yield key, row


def sweep(binary):
    for strike in (80, 90, 100, 110, 120):
        for days, vol, rate, q in [
            (30, 0.15, -0.01, 0.02),
            (180, 0.35, 0.04, 0.015),
            (365, 0.2, 0.05, 0),
            (730, 0.5, 0.025, 0.06),
        ]:
            case = Case(100, strike, 90, 110, rate, q, vol, days)
            reference = analytical(case)
            errors = [
                abs(float(row["continuous"]) - reference[key])
                for key, row in run_engine(binary, case, 1, 2, 0)
            ]
            yield {
                "strike": strike,
                "days": days,
                "vol": vol,
                "rate": rate,
                "q": q,
                "prices": len(errors),
                "max_error": max(errors),
            }


def snapshot(row):
    """Controlled 30-day scenario common to both monitoring studies."""
    return Case(100, 100, 95, 105, -12 * np.log(row.df1m), 0.0, row.VIX / 100, 30)


def benchmark(binary, panel, paths):
    for i, date in enumerate(DATES):
        c = snapshot(panel.loc[date])
        ql_values = analytical(c)
        for steps in (5, 21):
            seed = 41000 + 100 * i + steps
            coarse = quadrature(c, steps, 128, ql_values)
            fine = quadrature(c, steps, 256, ql_values)
            for key, obs in run_engine(binary, c, steps, paths, seed):
                right, side, leg = key
                mc, se, continuous = [float(obs[k]) for k in ("mc", "se", "continuous")]
                gap = mc - fine[key]
                positive = int(obs["positive"])
                reliable = positive >= 30 and se > 0
                yield {
                    "date": date,
                    "vol": c.vol,
                    "rate": c.rate,
                    "steps": steps,
                    "seed": seed,
                    "right": right,
                    "side": side if leg != "vanilla" else "none",
                    "leg": leg,
                    "continuous": continuous,
                    "analytical_error": abs(continuous - ql_values[key]),
                    "discrete": fine[key],
                    "refinement": abs(fine[key] - coarse[key]),
                    "monitoring_effect": fine[key] - continuous,
                    "mc": mc,
                    "se": se,
                    "positive": positive,
                    "parity_error": float(obs["parity_error"]),
                    "hit_frequency": int(obs["hits"]) / paths
                    if leg != "vanilla"
                    else np.nan,
                    "mc_error": gap,
                    "z": gap / se if reliable else np.nan,
                    "lower": mc - 1.96 * se if reliable else np.nan,
                    "upper": mc + 1.96 * se if reliable else np.nan,
                }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--binary", type=Path, default=Path("scratch/build/price"))
    parser.add_argument("--paths", type=int, default=524288)
    args = parser.parse_args()
    if args.paths < 2:
        parser.error("Need at least two paths")
    panel = pd.read_csv(args.panel, index_col="date")
    out = Path("scratch/pricing")
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "run.json"
    marker.unlink(missing_ok=True)
    checks = pd.DataFrame(sweep(args.binary))
    data = pd.DataFrame(benchmark(args.binary, panel, args.paths))
    cols = ["continuous", "analytical_error", "mc", "se", "discrete", "refinement"]
    if (
        not np.isfinite(data[cols]).all().all()
        or not np.isfinite(checks.max_error).all()
    ):
        raise ValueError("Nonfinite price")
    error = max(data.analytical_error.max(), checks.max_error.max())
    if error > 1e-9 or data.refinement.max() > 1e-8:
        raise ValueError(
            f"Reference mismatch {error}, refinement {data.refinement.max()}"
        )
    checks.to_csv(out / "sweep.csv", index=False)
    data.to_csv(out / "prices.csv", index=False)
    render(data, out, args.paths)
    barriers = data[data.leg != "vanilla"]
    report = {
        "panel": digest(args.panel),
        "quantlib": ql.__version__,
        "paths_per_run": args.paths,
        "simulations": len(DATES) * 2,
        "continuous_sweep": int(checks.prices.sum()),
        "max_analytical_error": float(error),
        "max_refinement": float(data.refinement.max()),
        "discrete_barriers": len(barriers),
        "reported_intervals": int(barriers.z.count()),
        "intervals_covering": int(barriers.z.abs().le(1.96).sum()),
        "max_pathwise_parity_error": float(data.parity_error.max()),
    }
    marker.write_text(json.dumps(report, indent=2) + "\n")
    print(marker.read_text())


if __name__ == "__main__":
    main()

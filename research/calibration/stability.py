"""Paired pricing diagnostics on the frozen January-February pilot."""

import subprocess
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd

from research import BUILD
from research.calibration.fit_review import KEY, NAMES, baseline

ROOT = Path("evidence/reproducibility")
OUT = Path("scratch/stability")


def inputs():
    return baseline(True).merge(
        pd.read_csv(ROOT / "pilot.csv", float_precision="round_trip"),
        on=KEY,
        suffixes=("_old", ""),
        validate="one_to_one",
    )


def simulate(job):
    row, months, distance, budget, seed = job
    args = [
        months,
        distance,
        budget,
        seed,
        row.rate,
        *[row[x + s] for s in ("_old", "") for x in NAMES],
    ]
    values = subprocess.check_output([BUILD / "paired", *map(str, args)], text=True)
    frame = pd.read_csv(StringIO(values))
    budgets = [16384, 65536] + ([262144] if budget == 262144 else [])
    keys = ["paths", "schedule", "side", "right", "leg"]
    index = pd.MultiIndex.from_product(
        [
            budgets,
            [1, 7 * months, 21 * months],
            ["down", "up"],
            ["call", "put"],
            ["in", "out"],
        ],
        names=keys,
    )
    if (
        not frame.set_index(keys).sort_index().index.equals(index.sort_values())
        or not np.isfinite(frame.select_dtypes("number")).all().all()
    ):
        raise ValueError("Incomplete paired controls")
    return frame.assign(
        date=row.date,
        objective=row.objective,
        months=months,
        distance=distance,
        seed=seed,
    )


def summarize(frame):
    keys = ["date", "objective", "months", "distance", "seed", "paths"]
    frame = frame.assign(
        magnitude=frame.delta.abs(),
        supported=(frame[["old_paid", "new_paid"]].min(axis=1) >= 30) & (frame.se > 0),
    )
    group = frame.groupby(keys)
    worst = frame.loc[group.magnitude.idxmax()].copy()
    worst["supported_legs"] = group.supported.sum().to_numpy()
    worst["half95"] = (1.96 * worst.se).where(worst.supported)
    return worst.drop(columns="magnitude")


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    rows = [r for _, r in inputs().dropna(subset=["prior"]).iterrows()]
    with ThreadPoolExecutor(max_workers=4) as pool:
        base = pd.concat(
            pool.map(simulate, [(r, 1, 5, 65536, 982) for r in rows]), ignore_index=True
        )
        peaks = (
            base[base.paths == 65536]
            .groupby(KEY[:2])
            .delta.apply(lambda x: x.abs().max())
        )
        jobs = []
        for r in rows:
            if max(r.prior, peaks[r.date, r.objective]) > 0.001:
                jobs.extend((r, 1, 5, 262144, s) for s in (982, 1982))
            if r.prior > 0.001:
                jobs.append((r, 2, 2, 65536, 982))
        extra = pd.concat(pool.map(simulate, jobs), ignore_index=True)
    frame = pd.concat([base, extra], ignore_index=True).drop_duplicates(
        ignore_index=True
    )
    if frame.duplicated(
        [
            "date",
            "objective",
            "months",
            "distance",
            "seed",
            "paths",
            "schedule",
            "side",
            "right",
            "leg",
        ]
    ).any():
        raise ValueError("Nested simulation did not repeat")
    frame.to_csv(OUT / "legs.csv", index=False)
    summarize(frame).to_csv(OUT / "peaks.csv", index=False, float_format="%.12g")


if __name__ == "__main__":
    main()

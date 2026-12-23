"""Repeat the January 2019 daily 5% knockout check with independent streams."""

import argparse
import subprocess
from io import StringIO
from pathlib import Path

import pandas as pd

from research.calibration.calibrate import NAMES
from research.pricing.historical_barriers import population


def repeat(folder):
    _date = "2019-01-22"
    prices = pd.read_csv(folder / "months/201901.csv.gz", float_precision="round_trip")
    row = prices.query(
        "date==@_date and run=='refined' and schedule=='daily' and distance==5"
    ).iloc[0]
    p = (
        population()
        .query("date==@_date and scenario=='points'")
        .iloc[0][NAMES]
        .tolist()
    )
    args = [
        row.rate,
        *p,
        row.obs,
        36,
        144,
        row.obs * 36,
        0.7,
        1.5,
        row.yield_rate,
        row.days / 365,
        100 * row.strike / row.spot,
    ]
    raw = subprocess.check_output(["scratch/build/pde", *map(str, args)], text=True)
    mesh = pd.read_csv(StringIO(raw), names=["side", "right", "fine"])
    runs = []
    for seed in range(891001, 891005):
        args = [
            "qem",
            row.spot,
            row.rate,
            row.yield_rate,
            row.days / 365,
            *p,
            row.steps,
            65536,
            seed,
            f"--obs={row.obs}",
            row.strike,
            5,
        ]
        raw = subprocess.check_output(
            ["scratch/build/heston", *map(str, args)], text=True
        )
        df = pd.read_csv(StringIO(raw)).query("leg=='out'").copy()
        runs.append(
            df.assign(
                seed=seed, mc100=100 * df.mc / row.spot, se100=100 * df.se / row.spot
            )
        )
    result = pd.concat(runs)[["seed", "side", "right", "mc100", "se100"]].merge(
        mesh, on=["side", "right"], validate="many_to_one"
    )
    result.to_csv(folder / "repeat.csv", index=False)
    print(result.groupby(["side", "right"]).agg({"mc100": "mean", "fine": "first"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    repeat(parser.parse_args().folder)

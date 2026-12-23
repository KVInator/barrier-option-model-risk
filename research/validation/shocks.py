"""Initial volatility sensitivities and symmetric Heston parameter stresses."""

import subprocess
from concurrent.futures import ThreadPoolExecutor
from io import StringIO

import numpy as np
import pandas as pd

from research import BUILD
from research.calibration.calibrate import NAMES
from research.validation.replicas import BASE, KEY, ROOT, cases, simulate


def shifts(p):
    for j, name in enumerate(["initial_vol", *NAMES[1:]]):
        size = [0.01, 0.1 * p[1], 0.1 * p[2], 0.1 * p[3], 0.05][j]
        for sign in [-1, 1]:
            x = p.copy()
            x[j] = (np.sqrt(p[0]) + sign * size) ** 2 if j == 0 else p[j] + sign * size
            yield name, sign, size, x


def jobs():
    restricted = (
        pd.read_csv("evidence/validation/mac/feller.csv")
        .query("objective=='points'")
        .set_index("date")
    )
    for i, (date, row) in enumerate(cases().iterrows()):
        for j, (name, sign, size, p) in enumerate(
            [
                *shifts(row[NAMES].values),
                ("feller", 1, 1, restricted.loc[date, NAMES].values),
            ]
        ):
            yield (
                name,
                sign,
                size,
                (
                    date,
                    row.rate,
                    p,
                    "qem",
                    336,
                    65536,
                    2000000 + 100 * i + j,
                    "standard",
                ),
            )


def evaluate(job):
    name, sign, size, args = job
    return simulate(args).query("obs==21").assign(factor=name, sign=sign, size=size)


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        results = pd.concat(pool.map(evaluate, jobs()))
    source = pd.read_csv(BASE / "prices.csv").query("obs==21 and distance==5")
    data = results.merge(
        source[KEY + ["mc", "se"]],
        on=KEY,
        suffixes=("", "_base"),
        validate="many_to_one",
    )
    data["shift"] = data.mc - data.mc_base
    data["shift_se"] = np.hypot(data.se, data.se_base)
    data[
        KEY
        + [
            "factor",
            "sign",
            "size",
            "seed",
            "mc",
            "se",
            "shift",
            "shift_se",
            "positive",
        ]
    ].to_csv(ROOT / "shocks.csv", index=False)
    keys = KEY + ["factor", "size"]
    paired = data.query("sign==-1").merge(
        data.query("sign==1"),
        on=keys,
        suffixes=("_low", "_high"),
        validate="one_to_one",
    )
    paired["slope"] = (paired.mc_high - paired.mc_low) / (2 * paired["size"])
    paired["slope_se"] = np.hypot(paired.se_high, paired.se_low) / (2 * paired["size"])
    paired["resolved"] = (
        (paired.positive_high >= 30)
        & (paired.positive_low >= 30)
        & (paired.slope.abs() > 1.96 * paired.slope_se)
    )
    paired[keys + ["slope", "slope_se", "resolved"]].to_csv(
        ROOT / "slopes.csv", index=False
    )
    greeks = []
    for i, (date, row) in enumerate(cases().iterrows()):
        seed = 2100000 + i
        args = [row.rate, *row[NAMES], 131072, seed]
        raw = subprocess.check_output(
            [BUILD / "sensitivities", *map(str, args)], text=True
        )
        greeks.append(pd.read_csv(StringIO(raw)).assign(date=date, seed=seed))
    pd.concat(greeks).to_csv(ROOT / "greeks.csv", index=False)


if __name__ == "__main__":
    main()

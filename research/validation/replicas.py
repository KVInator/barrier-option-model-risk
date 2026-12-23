"""Independent streams for time grids, common prefixes for path budgets."""

import argparse
import subprocess
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from pathlib import Path

import pandas as pd

from research import BUILD
from research.calibration.calibrate import NAMES
from research.data.sessions import DATES

ROOT = Path("scratch/validation9")
BASE = Path("evidence/barriers")
KEY = ["date", "side", "right", "leg"]
BUDGETS = (4096, 16384, 65536, 131072)


def cases():
    frame = pd.read_csv(BASE / "runs.csv", float_precision="round_trip")
    return (
        frame.query("objective=='points' and scheme=='qem' and bump==0 and steps==336")
        .set_index("date")
        .loc[DATES]
    )


def simulate(job):
    date, rate, params, scheme, steps, paths, seed, schedules = job
    args = [
        scheme,
        100,
        rate,
        0,
        30 / 365,
        *params,
        steps,
        paths,
        seed,
        "--barriers" if schedules == "standard" else schedules,
        100,
        5,
    ]
    raw = subprocess.check_output([BUILD / "heston", *map(str, args)], text=True)
    data = pd.read_csv(StringIO(raw), float_precision="round_trip")
    if not data.parity.eq(0).all() or data.isna().any().any():
        raise ValueError("Invalid simulation")
    return data.assign(date=date, scheme=scheme, steps=steps, paths=paths, seed=seed)


def design(kind):
    for i, (date, row) in enumerate(cases().iterrows()):
        inputs = (date, row.rate, row[NAMES].values)
        offset = 1000000 + i * 100000
        if kind == "seeds":
            for j in range(32):
                for n in BUDGETS:
                    yield *inputs, "qem", 336, n, offset + j, "standard"
        else:
            for k, scheme in enumerate(("qem", "fte")):
                for steps in (21, 84, 336, 672, 1344):
                    if steps > 336 and i not in (1, 2):
                        continue
                    for j in range(4):
                        yield (
                            *inputs,
                            scheme,
                            steps,
                            32768,
                            offset + 10000 + k * 20000 + steps * 10 + j,
                            "standard",
                        )
            for j in range(8):
                for flag in ("--dense", "--five"):
                    yield (
                        *inputs,
                        "qem",
                        336 if flag == "--dense" else 335,
                        16384,
                        offset + 60000 + j + (100 if flag == "--five" else 0),
                        flag,
                    )


def run(kind, workers):
    ROOT.mkdir(parents=True, exist_ok=True)
    target = ROOT / (kind + ".csv")
    with (
        ThreadPoolExecutor(workers) as pool,
        target.with_suffix(".tmp").open("w") as out,
    ):
        for i, frame in enumerate(pool.map(simulate, design(kind))):
            frame.to_csv(out, index=False, header=i == 0)
            if i % 25 == 0:
                print(kind, i, flush=True)
    target.with_suffix(".tmp").replace(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()
    for kind in ("seeds", "grids"):
        run(kind, args.workers)

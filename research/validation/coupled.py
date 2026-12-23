"""Paired successive Euler refinements on identical observation dates."""

import subprocess
from concurrent.futures import ThreadPoolExecutor
from io import StringIO

import pandas as pd

from research.validation.replicas import DATES, NAMES, ROOT, cases


def evaluate(job):
    i, (date, r) = job
    finest = 1344 if date in (DATES[1], DATES[2]) else 336
    seed = 5000000 + i
    args = [r.rate, *r[NAMES], finest, 65536, seed]
    out = subprocess.check_output(["scratch/build/coupled", *map(str, args)], text=True)
    return pd.read_csv(StringIO(out)).assign(date=date, seed=seed)


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        runs = pd.concat(pool.map(evaluate, enumerate(cases().iterrows())))
    runs.to_csv(ROOT / "coupled.csv", index=False)

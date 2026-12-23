"""Paired carry stresses at a fixed variance process and absolute barrier."""

from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from research.calibration.calibrate import NAMES
from research.pricing.model_risk import price
from research.pricing.reference import Case
from research.validation.replicas import KEY, ROOT, cases


def estimate(job):
    date, row, seed = job
    rows = []
    for name, dr, dq in [("base", 0, 0), ("rate", 0.0025, 0), ("yield", 0, 0.0025)]:
        c = Case(100, 100, 95, 105, row.rate + dr, dq, np.sqrt(row.v0), 30)
        data = price(c, row[NAMES].values, "qem", 336, 8192, seed, [5])
        rows.append(data.query("obs==21").assign(date=date, seed=seed, factor=name))
    panel = pd.concat(rows).pivot(index=KEY + ["seed"], columns="factor", values="mc")
    return panel[["rate", "yield"]].sub(panel.base, axis=0).reset_index()


def main():
    jobs = [
        (date, r, 2200000 + 100 * i + j)
        for i, (date, r) in enumerate(cases().iterrows())
        for j in range(8)
    ]
    with ThreadPoolExecutor(4) as pool:
        panel = pd.concat(pool.map(estimate, jobs))
    result = panel.groupby(KEY).agg(
        rate=("rate", "mean"),
        rate_se=("rate", "sem"),
        yield_shift=("yield", "mean"),
        yield_se=("yield", "sem"),
    )
    ROOT.mkdir(parents=True, exist_ok=True)
    result.to_csv(ROOT / "carry.csv")


if __name__ == "__main__":
    main()

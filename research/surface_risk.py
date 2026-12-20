"""Compare frozen-parameter volatility risk with full point-fit recalibration."""

import argparse
import json
from dataclasses import replace
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import exchange_calendars as xc
import numpy as np
import pandas as pd
import QuantLib as ql

from research.calibrate import NAMES, Archive, Fourier, calibrate, select
from research.historical_risk import inputs, jobs
from research.market import digest
from research.stencils import Plan
from research.validation import implied


def refits(data):
    iv = np.array([implied(row, row.mid) for row in data.itertuples()])
    keep = np.isfinite(iv) & (iv > 0.01)
    block = data.loc[keep].copy()
    if block.days.nunique() < 3 or (~block.test).sum() < 30:
        raise ValueError("Insufficient invertible mids")
    for bump in [-0.01, 0, 0.01]:
        block["mid"] = [
            ql.blackFormula(
                ql.Option.Call if r.k >= 0 else ql.Option.Put,
                r.strike,
                r.forward,
                (v + bump) * np.sqrt(r.days / 365),
                r.discount,
            )
            for r, v in zip(block.itertuples(), iv[keep], strict=True)
        ]
        fit = next(
            f
            for f in calibrate(block, Fourier(), objectives=("points",), audit={})
            if f["selected"]
        )
        yield {
            "bump": bump,
            "excluded": int((~keep).sum()),
            **{
                k: fit[k]
                for k in NAMES
                + ["boundary", "max_reprice", "train_n", "test_n", "test_mae"]
            },
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--options", type=Path, required=True)
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    if (
        digest(args.panel)
        != json.loads(Path("evidence/population/run.json").read_text())["panel"]
    ):
        raise ValueError("Changed panel")
    market = pd.read_csv(args.panel, index_col="date", parse_dates=["date"])
    early = xc.get_calendar("XNYS", start="2012-01-01", end="2024-01-01").early_closes
    archive = Archive(args.options)
    results = []
    fits = []
    for date, s, cache, p, kind, paths, seed, deep in jobs(args.pilot):
        if not deep or kind != "base":
            continue
        print(date, flush=True)
        _, pairs = archive.inspect("spx_eod_" + date[:7].replace("-", "") + ".txt")
        data = select(pairs[pairs.date == date], market, early)
        rows = list(refits(data))
        fits.extend(dict(date=date, **f) for f in rows)
        row, models = inputs(date, s, cache, p)

        def node(f, models=models):
            return replace(
                models["Heston"], initial=f["v0"], **{k: f[k] for k in NAMES[1:]}
            )

        plan = Plan(node(rows[1]))
        plan.pair("surface", 0.01, lambda h, rows=rows: node(rows[2 if h > 0 else 0]))
        plan.pair("initial_vol", 0.01, plan.base.vol)
        plan.add(
            "difference",
            0.01,
            [
                (node(rows[2]), 50),
                (node(rows[0]), -50),
                (plan.base.vol(0.01), -50),
                (plan.base.vol(-0.01), 50),
            ],
        )
        results.append(
            plan.execute(
                row.strike * 100 / row.spot, row.obs, row.steps, paths * 2, seed + 30
            ).assign(date=date, seed=seed + 30, paths=paths * 2)
        )
    dest = Path("scratch/surface-pilot.zip" if args.pilot else "scratch/surface.zip")
    with ZipFile(dest, "w", ZIP_DEFLATED) as z:
        z.writestr("fits.csv", pd.DataFrame(fits).to_csv(index=False))
        z.writestr("vega.csv", pd.concat(results).to_csv(index=False))
    print(dest)


if __name__ == "__main__":
    main()

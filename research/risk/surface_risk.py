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

from research.calibration.calibrate import (
    BOUNDS,
    NAMES,
    Archive,
    Fourier,
    calibrate,
    select,
)
from research.calibration.validation import implied
from research.data.market import digest
from research.risk.historical_risk import inputs, jobs
from research.risk.stencils import Plan


def refits(data, width=0.01, floor=0.01, limit=15):
    upper = BOUNDS[1].copy()
    upper[1] = limit
    if not 0 < width <= floor:
        raise ValueError("Invalid surface support")
    iv = np.array([implied(row, row.mid) for row in data.itertuples()])
    keep = np.isfinite(iv) & (iv > floor)
    block = data.loc[keep].copy()
    if block.days.nunique() < 3 or (~block.test).sum() < 30:
        raise ValueError("Insufficient invertible mids")
    for bump in [-width, 0, width]:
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
        audit = {}
        fit = next(
            f
            for f in calibrate(
                block,
                Fourier(),
                objectives=("points",),
                bounds=(BOUNDS[0], upper),
                audit=audit,
            )
            if f["selected"]
        )
        yield {
            "bump": bump,
            "reference_method": audit["reference_method"],
            "reference_refinement": audit["reference_refinement"],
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
    parser.add_argument("--review", action="store_true")
    parser.add_argument("--expanded", action="store_true")
    args = parser.parse_args()
    if args.expanded:
        args.review = True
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
    bound_checks = []
    baseline_fits = []
    for date, s, cache, p, kind, paths, seed, deep in jobs(args.pilot):
        if not deep or kind != "base":
            continue
        if (
            args.expanded
            and not args.pilot
            and date not in {"2015-08-24", "2018-02-05"}
        ):
            continue
        print(date, flush=True)
        _, pairs = archive.inspect("spx_eod_" + date[:7].replace("-", "") + ".txt")
        data = select(pairs[pairs.date == date], market, early)
        budget = paths * (8 if args.review else 2)
        stream = seed + (40 if args.review else 30)
        for width in [0.005, 0.01, 0.02] if args.review else [0.01]:
            rows = list(
                refits(
                    data,
                    width,
                    0.02 if args.review else 0.01,
                    30 if args.expanded else 15,
                )
            )
            fits.extend(dict(date=date, width=width, **f) for f in rows)
            row, models = inputs(date, s, cache, p)

            def node(f, models=models):
                return replace(
                    models["Heston"], initial=f["v0"], **{k: f[k] for k in NAMES[1:]}
                )

            plan = Plan(node(rows[1]))
            plan.pair(
                "surface", width, lambda h, rows=rows: node(rows[2 if h > 0 else 0])
            )
            plan.pair("initial_vol", width, plan.base.vol)
            plan.add(
                "difference",
                width,
                [
                    (node(rows[2]), 0.5 / width),
                    (node(rows[0]), -0.5 / width),
                    (plan.base.vol(width), -0.5 / width),
                    (plan.base.vol(-width), 0.5 / width),
                ],
            )
            if args.expanded:
                baseline = list(refits(data, width, 0.02, 15))
                baseline_fits.extend(
                    dict(date=date, width=width, **f) for f in baseline
                )
                scale = 0.5 / width
                plan.add(
                    "bound_shift",
                    width,
                    [
                        (node(rows[2]), scale),
                        (node(rows[0]), -scale),
                        (node(baseline[2]), -scale),
                        (node(baseline[0]), scale),
                    ],
                )
            results.append(
                plan.execute(
                    row.strike * 100 / row.spot, row.obs, row.steps, budget, stream
                ).assign(date=date, seed=stream, paths=budget)
            )
            if args.expanded:
                frame = results.pop()
                bound_checks.append(frame.query("metric=='bound_shift'"))
                results.append(frame.query("metric!='bound_shift'"))
    dest = Path("scratch/surface-pilot.zip" if args.pilot else "scratch/surface.zip")
    if args.review:
        dest = dest.with_name("review-" + dest.name)
    if args.expanded:
        dest = dest.with_name("expanded-" + dest.name)
    with ZipFile(dest, "w", ZIP_DEFLATED) as z:
        if bound_checks:
            z.writestr("baseline.csv", pd.DataFrame(baseline_fits).to_csv(index=False))
            z.writestr("bound_shift.csv", pd.concat(bound_checks).to_csv(index=False))
        z.writestr("fits.csv", pd.DataFrame(fits).to_csv(index=False))
        z.writestr("vega.csv", pd.concat(results).to_csv(index=False))
        if args.review:
            from research.risk.greek_review import surface

            checks = surface(pd.concat(results), pd.DataFrame(fits))
            z.writestr("checks.csv", checks.to_csv(index=False))
    print(dest)


if __name__ == "__main__":
    main()

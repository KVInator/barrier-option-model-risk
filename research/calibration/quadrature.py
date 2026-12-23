"""Compare Fourier orders against independent vanilla prices."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from research.calibration.calibrate import (
    NAMES,
    Fourier,
    predict,
    select,
    verify_prices,
)
from research.calibration.reference import independent
from research.calibration.validation import shocks
from research.data.chains import Archive
from research.data.sessions import study_calendar


def controls(fits):
    frame = pd.DataFrame(
        {
            "days": np.repeat([21, 30, 60, 90, 180, 270], 17),
            "k": np.tile(np.linspace(-0.08, 0.08, 17), 6),
            "forward": 100.0,
            "discount": 1.0,
        }
    )
    frame["strike"] = 100 * np.exp(frame.k)
    for _, fit in fits.iterrows():
        p = fit[NAMES].to_numpy(float)
        ref = independent(frame, p)
        row = {"date": fit.date, "objective": fit.objective}
        for order in (128, 192, 288, 384):
            error = abs(predict(frame, Fourier(order))(p) - ref)
            row[f"max_{order}"] = error.max()
        for factor, sign, delta in shocks(frame, p, Fourier(384)):
            row[f"{factor}_{sign}"] = abs(delta).mean()
        yield row


def grid():
    days = np.arange(21, 301)
    strikes = np.linspace(-0.085, 0.085, 35)
    frame = pd.DataFrame(
        {
            "days": np.repeat(days, len(strikes)),
            "k": np.tile(strikes, len(days)),
            "discount": 1.0,
            "forward": 3500.0,
        }
    )
    frame["strike"] = frame.forward * np.exp(frame.k)
    return frame


def inspect(frame, p):
    reference = independent(frame, p, adaptive=True)
    values = {n: predict(frame, Fourier(n))(p) for n in [192, 384, 768, 1024]}
    gap, change = verify_prices(values[768], values[1024], reference)
    return {
        "count": len(frame),
        "old_error": max(abs(values[192] - reference)),
        "error_384": max(abs(values[384] - reference)),
        "max_reprice": gap,
        "refinement": change,
        "ql_change": max(abs(independent(frame, p) - reference)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--options", type=Path)
    source.add_argument(
        "--controls",
        action="store_true",
        help="Run the ten snapshot controls instead of the December stress grid",
    )
    parser.add_argument("--panel", type=Path, default=Path("scratch/full/panel.csv"))
    args = parser.parse_args()
    if args.controls:
        snapshots = pd.read_csv("evidence/validation/snapshots.csv")
        result = pd.DataFrame(controls(snapshots))
        result.to_csv("scratch/controls.csv", index=False)
        print(result.iloc[:, :6].to_string(index=False))
        raise SystemExit(0)

    mac = pd.read_csv("evidence/validation/mac/feller.csv")
    name = "recheck.csv"
    if args.options:
        _, pairs = Archive(args.options).inspect("spx_eod_201912.txt")
        panel = pd.read_csv(args.panel, index_col="date", parse_dates=["date"])
        data = select(
            pairs[pairs.date == "2019-12-31"],
            panel,
            study_calendar().early_closes,
        )
        frame = data[data.test]
        if len(frame) != 64:
            raise ValueError("Expected 64 held-out strikes")
        name = "recheck-market.csv"
    else:
        frame = grid()
    results = []
    for _, row in mac[mac.date == "2019-12-31"].iterrows():
        if args.options:
            p = row[NAMES].to_numpy(float)
            legacy = max(abs(independent(frame, p) - predict(frame, Fourier(192))(p)))
            if abs(legacy - row.max_reprice) > 1e-6:
                raise ValueError("Original holdout discrepancy did not reproduce")
        results.append(
            {"objective": row.objective, **inspect(frame, row[NAMES].to_numpy(float))}
        )
    result = pd.DataFrame(results)
    print(result.to_string(index=False))
    result.to_csv(Path("scratch") / name, index=False)

"""Validate retained Heston fits on the original outer holdout."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import QuantLib as ql
from scipy.optimize import least_squares

from research.calibration.calibrate import (
    BOUNDS,
    NAMES,
    STARTS,
    Fourier,
    independent,
    predict,
    select,
    verify_prices,
)
from research.data.chains import Archive
from research.data.market import digest
from research.data.sessions import study_calendar


def implied(row, price):
    kind = ql.Option.Call if row.k >= 0 else ql.Option.Put
    try:
        return ql.blackFormulaImpliedStdDev(
            kind,
            float(row.strike),
            float(row.forward),
            float(price),
            float(row.discount),
            0.0,
            ql.nullDouble(),
            1e-12,
            200,
        ) / np.sqrt(row.days / 365)
    except RuntimeError:
        return np.nan


def unpack(x):
    p = np.array(x, dtype=float)
    p[2] = max(p[2], 0.03**2 / (2 * p[1]))
    cap = min(4.0, np.sqrt(2 * p[1] * p[2]))
    p[3] = 0.03 + x[3] * (cap - 0.03)
    return p


def restricted(model, target, scale):
    low, high = np.array(BOUNDS)
    low[3], high[3] = 0.0, 1.0

    def residual(x):
        p = unpack(x)
        return (model(p) - target) / scale

    fits = []
    for start, ratio in zip(STARTS, (0.5, 0.8, 0.99), strict=True):
        x = np.array(start)
        x[3] = ratio
        fit = least_squares(
            residual, x, bounds=(low, high), x_scale="jac", max_nfev=250
        )
        if fit.success and unpack(fit.x)[3] >= 0.03:
            fits.append(fit)
    if not fits:
        raise ValueError("No feasible Feller fit")
    return unpack(min(fits, key=lambda f: f.cost).x), len(fits)


def shocks(data, p, engine):
    base = predict(data, engine)(p)
    for i, name in enumerate(NAMES):
        for sign in (-1, 1):
            changed = p.copy()
            changed[i] *= 1 + sign * 0.01
            yield name, sign, predict(data, engine)(changed) - base
    for sign in (-1, 1):
        shifted = data.copy()
        shifted["forward"] *= np.exp(-sign * 0.001 * data.days / 365)
        shifted["k"] = np.log(data.strike / shifted.forward)
        # Keep original call/put identity even when the forward crosses strike.
        parity = shifted.discount * (shifted.forward - shifted.strike)
        correction = parity * ((data.k >= 0).astype(int) - (shifted.k >= 0).astype(int))
        yield "yield", sign, predict(shifted, engine)(p) + correction.to_numpy() - base


def buckets(test, prices):
    rows = list(test.itertuples())
    errors = prices - test.mid.to_numpy()
    iv = (
        np.array(
            [
                implied(r, v) - implied(r, r.mid)
                for r, v in zip(rows, prices, strict=True)
            ]
        )
        * 10000
    )
    frame = test.assign(
        error=errors,
        absolute=abs(errors),
        iv=abs(iv),
        inside=(prices >= test.bid) & (prices <= test.ask),
        tenor=pd.cut(test.days, [0, 60, 120, 365], labels=["short", "medium", "long"]),
        money=pd.cut(
            test.k, [-1, -0.025, 0.025, 1], labels=["put wing", "centre", "call wing"]
        ),
    )
    for axis in ("tenor", "money"):
        for label, g in frame.groupby(axis, observed=True):
            yield {
                "axis": axis,
                "bucket": label,
                "n": len(g),
                "width_p10": g.width.quantile(0.1),
                "width_median": g.width.median(),
                "width_p90": g.width.quantile(0.9),
                "bias": g.error.mean(),
                "mae": g.absolute.mean(),
                "iv_n": g.iv.count(),
                "iv_mae_bp": g.iv.mean(),
                "inside": g.inside.mean(),
            }


def validate(data, fit, engine, tables):
    train = data[~data.test]
    test = data[data.test]
    p = fit[NAMES].to_numpy(float)
    key = {"date": fit.date, "objective": fit.objective}
    ref = independent(test, p)
    if (
        len(test) != fit.test_n
        or abs(np.mean(abs(ref - test.mid)) - fit.test_mae) > 1e-5
    ):
        raise ValueError("Holdout differs from fit")
    for row in buckets(test, ref):
        tables["buckets"].append({**key, **row})
    for name, sign, delta in shocks(test, p, engine):
        tables["shocks"].append(
            {
                **key,
                "factor": name,
                "sign": sign,
                "mean_abs": abs(delta).mean(),
                "max_abs": abs(delta).max(),
            }
        )
    for order in (128, 192, 288, 384):
        gap = abs(predict(test, Fourier(order))(p) - ref)
        tables["orders"].append(
            {**key, "order": order, "max_error": gap.max(), "mae": gap.mean()}
        )
    scale = (
        np.maximum(train.width.to_numpy(), 0.5) if fit.objective == "spread" else 1.0
    )
    other, count = restricted(predict(train, engine), train.mid.to_numpy(), scale)
    # Retain the original low-order gap, then verify the selected fit on all strikes.
    reference = independent(data, other, adaptive=True)
    check = reference[data.test.to_numpy()]
    gap, refinement = verify_prices(
        predict(data, Fourier(768))(other),
        predict(data, Fourier(1024))(other),
        reference,
    )
    tables["feller"].append(
        {
            **key,
            **dict(zip(NAMES, other, strict=True)),
            "converged": count,
            "base_mae": fit.test_mae,
            "restricted_mae": np.mean(abs(check - test.mid)),
            "old_holdout_gap": max(abs(check - predict(test, engine)(other))),
            "max_reprice": gap,
            "refinement": refinement,
            "rho_boundary": abs(other[4] - BOUNDS[0][4]) < 1e-6,
        }
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--options", type=Path, required=True)
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    mode = "pilot" if args.pilot else "snapshots"
    source = Path(
        "evidence/calibration" if args.pilot else "scratch/calibration-snapshots"
    )
    meta = json.loads((source / "run.json").read_text())
    if (
        meta["mode"] != mode
        or meta["panel_sha256"] != digest(args.panel)
        or meta["manifest"] != digest(Path("config/optionsdx.csv"))
    ):
        raise ValueError("Panel or manifest mismatch")
    out = Path("scratch") / ("validation-" + mode)
    out.mkdir(exist_ok=True, parents=True)
    marker = out / "run.json"
    marker.unlink(missing_ok=True)
    panel = pd.read_csv(args.panel, index_col="date", parse_dates=["date"])
    archive = Archive(args.options)
    early = study_calendar().early_closes
    engine = Fourier()
    tables = {name: [] for name in ("buckets", "orders", "shocks", "feller")}
    fits = pd.read_csv(source / "fits.csv").query("selected")
    for date, group in fits.groupby("date"):
        print(date, flush=True)
        _, pairs = archive.inspect("spx_eod_" + date[:7].replace("-", "") + ".txt")
        data = select(pairs[pairs.date == date], panel, early)
        for _, fit in group.iterrows():
            validate(data, fit, engine, tables)
    for name, rows in tables.items():
        pd.DataFrame(rows).to_csv(out / (name + ".csv"), index=False)
    marker.write_text(
        json.dumps(
            {
                "mode": mode,
                "panel_sha256": digest(args.panel),
                "fits_sha256": digest(source / "fits.csv"),
                "fits": len(fits),
            },
            indent=2,
        )
        + "\n"
    )
    print(pd.DataFrame(tables["feller"]).to_string(index=False))


if __name__ == "__main__":
    main()

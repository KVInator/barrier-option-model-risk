"""Local Heston identification on the original pilot training sets."""

import argparse
import json
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

from research.calibration.calibrate import Fourier, predict, select
from research.calibration.stability import NAMES, OUT, inputs
from research.data.chains import Archive
from research.data.market import digest


def variance(p, days):
    v, k, t = p[:3]
    x = k * days / 365
    return t + (v - t) * (-np.expm1(-x) / x if x else 1)


def geometry(model, p, q, weights, h=1e-5):
    shifts = np.diag(abs(p) * h)
    jac = np.column_stack(
        [(model(p + d) - model(p - d)) / (2 * h * weights) for d in shifts]
    )
    _, s, v = np.linalg.svd(jac, full_matrices=False)
    move = (q - p) / abs(p)
    length = np.linalg.norm(move)
    return {
        "strong": s[0],
        "weak": s[-1],
        "condition": s[0] / s[-1],
        "weak_share": (v[-1] @ move / length) ** 2 if length else np.nan,
    }


def study(panel, options):
    if (
        digest(panel)
        != json.loads(Path("evidence/history/run.json").read_text())["panel"]
    ):
        raise ValueError("Wrong pilot panel")
    early = xc.get_calendar("XNYS", start="2012-01-01", end="2024-01-01").early_closes
    market = pd.read_csv(panel, index_col="date", parse_dates=["date"])
    archive = Archive(options)
    engine = Fourier()
    fits = inputs()
    for name in archive.select(True):
        _, pairs = archive.inspect(name)
        for date, group in pairs.groupby("date"):
            rows = fits[fits.date == date.strftime("%Y-%m-%d")]
            if rows.empty:
                continue
            data = select(group, market, early)
            train = data.loc[~data.test]
            model = predict(train, engine)
            for _, r in rows.iterrows():
                if len(train) != r.train_n or data.test.sum() != r.test_n:
                    raise ValueError("Pilot quote population changed")
                p = r[[x + "_old" for x in NAMES]].to_numpy(float)
                q = r[NAMES].to_numpy(float)
                weights = (
                    np.maximum(train.width.to_numpy(), 0.5)
                    if r.objective == "spread"
                    else 1.0
                )
                first = geometry(model, p, q, weights)
                second = geometry(model, p, q, weights, 5e-6)
                yield dict(
                    date=r.date,
                    objective=r.objective,
                    drift=pd.notna(r.prior),
                    **first,
                    condition_half=second["condition"],
                    **{
                        f"variance_{d}": variance(q, d) - variance(p, d)
                        for d in (30, 90, 365)
                    },
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--options", type=Path, required=True)
    args = parser.parse_args()
    frame = pd.DataFrame(study(args.panel, args.options))
    if len(frame) != 80:
        raise ValueError("Incomplete pilot")
    OUT.mkdir(exist_ok=True, parents=True)
    frame.to_csv(OUT / "geometry.csv", index=False, float_format="%.12g")

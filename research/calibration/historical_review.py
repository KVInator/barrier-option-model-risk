"""Reproduce the historical calibration audit from the two Mac exports."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from research.calibration.calibrate import NAMES
from research.data.market import digest

ROOT = Path("evidence/calibration/review")
KEY = ["date", "objective", "rho_floor"]


def read(path):
    with ZipFile(path) as z:
        return (
            json.loads(z.read("run.json")),
            *(
                pd.read_csv(z.open(name + ".csv"), float_precision="round_trip")
                for name in ("sessions", "objectives")
            ),
        )


def audited(path, panel):
    meta, sessions, fits = read(path)
    if meta["panel"] != digest(panel) or meta["source"] != digest(
        Path("research/config/optionsdx.csv")
    ):
        raise ValueError("Different panel or manifest")
    market = pd.read_csv(panel, index_col="date").loc["2013":"2023-12-31"]
    if sessions.date.tolist() != list(market.index) or fits.duplicated(KEY).any():
        raise ValueError("Invalid sessions or duplicate fits")
    standard = fits.loc[fits.rho_floor.eq(-0.98)].copy()
    eligible = sessions.loc[sessions.status.ne("excluded"), "date"]
    if set(zip(standard.date, standard.objective, strict=True)) != {
        (d, o) for d in eligible for o in ("points", "spread")
    }:
        raise ValueError("Different objective coverage")
    good = standard.query("status=='accepted'")
    if set(good.query("objective=='points'").date) != set(
        sessions.query("status=='accepted'").date
    ):
        raise ValueError("Invalid primary decisions")
    if (
        not good[["refinement", "max_reprice"]]
        .apply(lambda x: x.between(0, 0.001))
        .all()
        .all()
    ):
        raise ValueError("Invalid numerical acceptance")
    np.testing.assert_allclose(
        good.feller_ratio, 2 * good.kappa * good.theta / good.xi**2, rtol=1e-12
    )
    return meta, sessions, standard, fits, market


def summarize(data, keys):
    return data.groupby(keys, observed=True).agg(
        dates=("date", "size"),
        mae=("test_mae", "median"),
        rmse=("test_rmse", "median"),
        spot_bp=("spot_bp", "median"),
        inside=("test_inside", "median"),
        boundaries=("boundary", "sum"),
        below_feller=("below", "sum"),
        median_condition=("condition", "median"),
        max_condition=("condition", "max"),
        gap=("max_reprice", "max"),
        change=("refinement", "max"),
    )


def review(path, pilot, panel, out):
    meta, s, d, all_fits, market = audited(path, panel)
    pm, ps, pf = read(pilot)
    for k in ("implementation", "versions", "panel", "source"):
        if meta[k] != pm[k]:
            raise ValueError("Different pilot provenance")
    for full, part in ((s, ps), (all_fits, pf)):
        pd.testing.assert_frame_equal(
            full.loc[full.date.isin(ps.date), part.columns].reset_index(drop=True),
            part,
            check_dtype=False,
            check_exact=True,
        )
    old = pd.read_csv(
        "evidence/model_risk/unified/objectives.csv", float_precision="round_trip"
    ).set_index(KEY)
    cols = [*NAMES, "test_mae", "refinement", "max_reprice", "status"]
    pd.testing.assert_frame_equal(
        all_fits.set_index(KEY).loc[old.index, cols],
        old[cols],
        check_exact=True,
        check_dtype=False,
    )
    out.mkdir(parents=True, exist_ok=True)
    good = d.query("status=='accepted'").join(market[["SPX", "VIX"]], on="date")
    good["year"] = good.date.str[:4]
    good["spot_bp"] = 10000 * good.test_mae / good.SPX
    good["below"] = good.feller_ratio.lt(1)
    good["regime"] = pd.cut(
        good.VIX,
        [0, 15, 20, 30, np.inf],
        labels=["low", "moderate", "elevated", "high"],
    )
    good["severity"] = pd.cut(
        good.feller_ratio, [0, 0.1, 0.25, 0.5, 1, np.inf], right=False
    )
    for key in ("year", "regime", "severity", "order"):
        summarize(good, ["objective", key]).to_csv(out / (key + ".csv"))
    summarize(good, "objective").to_csv(out / "overall.csv")
    s.loc[s.status != "accepted"].to_csv(out / "exclusions.csv", index=False)
    p, q = [g.set_index("date") for _, g in good.groupby("objective", sort=True)]
    common = p.index.intersection(q.index)
    delta = (
        p.loc[common, ["test_mae", "test_rmse", "test_inside", "rho"]]
        - q.loc[common, ["test_mae", "test_rmse", "test_inside", "rho"]]
    )
    delta.describe().to_csv(out / "paired.csv")
    flags = targets(d)
    flags.to_csv(out / "targets.csv", index=False)
    report = {
        "archive": digest(path),
        "pilot": digest(pilot),
        "panel": meta["panel"],
        "sessions": len(s),
        "accepted": len(p),
        "matched": len(common),
        "overlap": len(old),
        "lower_mae": int((delta.test_mae < 0).sum()),
        "lower_rmse": int((delta.test_rmse < 0).sum()),
        "higher_spread_containment": int((delta.test_inside < 0).sum()),
        "max_rho_change": delta.rho.abs().max(),
        "near": int(flags.near.sum()),
        "failed": int(flags.failed.sum()),
    }
    (out / "run.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


def targets(data):
    d = data.copy()
    d["failed"] = d.status.eq("failed")
    d["near"] = ~d.failed & d.refinement.gt(0.0009)
    d["stress"] = d.date.isin(
        [
            "2016-11-21",
            "2016-11-22",
            "2016-11-23",
            "2016-11-30",
            "2020-03-18",
            "2020-08-31",
            "2020-09-02",
            "2020-09-03",
            "2020-09-04",
            "2022-12-19",
            "2023-08-15",
        ]
    ) | d.condition.ge(1000)
    return d.loc[
        d.failed | d.near | d.stress | d.boundary,
        [
            *KEY,
            *NAMES,
            "status",
            "reason",
            "condition",
            "active",
            "boundary",
            "max_reprice",
            "refinement",
            "failed",
            "near",
            "stress",
        ],
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("history", "pilot", "panel"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    review(args.history, args.pilot, args.panel, Path("scratch/historical_review"))

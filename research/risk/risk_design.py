"""Freeze dates using calendar and VIX only, before measuring sensitivities."""

import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from research.data.market import digest
from research.risk.stencils import Node

ROOT = Path("evidence/greeks")


def inputs(date, schedule, cache, p):
    key = date[:7].replace("-", "")
    file = cache / (key + ".csv.gz")
    meta = json.loads((cache / (key + ".json")).read_text())
    if meta["digest"] != digest(file) or meta["identity"][
        "evidence/population/points.csv"
    ] != digest(Path("evidence/population/points.csv")):
        raise ValueError("Stale monthly checkpoint")
    x = pd.read_csv(file, float_precision="round_trip").query(
        "date==@date and schedule==@schedule and scenario=='points' and run=='base' and target_days==30 and target_pct==100"
    )
    if (
        len(x) != 24
        or x[["spot", "strike", "rate", "yield_rate", "days", "iv", "steps", "obs"]]
        .drop_duplicates()
        .shape[0]
        != 1
    ):
        raise ValueError("Invalid contract grid")
    r = x.iloc[0]
    args = [100.0, r.rate, r.yield_rate, r.days / 365]
    models = {
        "BS": Node(*args, r.iv**2, 1.0, r.iv**2, 0.0, 0.0),
        "Heston": Node(*args, p.v0, p.kappa, p.theta, p.xi, p.rho),
    }
    return r, models


def jobs(pilot):
    d = pd.read_csv(ROOT / "design.csv")
    cache = Path(
        "scratch/repricing-pilot/months" if pilot else "scratch/repricing/months"
    )
    fits = (
        pd.read_csv("evidence/population/points.csv")
        .query("scenario=='points'")
        .set_index("date")
    )
    for i, row in enumerate(d.itertuples()):
        if pilot and not row.date.startswith("2019-01"):
            continue
        deep = row.deep or (pilot and row.weekly)
        for j, s in enumerate(["daily", "weekly"] if row.weekly else ["daily"]):
            for k, kind in enumerate(
                ["base", "repeat", "fine"] if deep and not j else ["base"]
            ):
                n = (2048 if pilot else 8192) * (1 if not k else 4 if pilot else 8)
                yield (
                    row.date,
                    s,
                    cache,
                    fits.loc[row.date],
                    kind,
                    n,
                    55000000 + i * 100 + j * 10 + k * 2,
                    deep and not j,
                )


def design(panel):
    ledger = pd.read_csv("evidence/price_review/ledger.csv")
    dates = ledger.loc[ledger.reason.isin(["original", "alternative"]), "date"]
    x = pd.read_csv(panel, index_col="date").loc[dates, ["VIX"]]
    picks = set()
    for _, g in x.groupby(x.index.str[:4]):
        ordered = g.sort_values("VIX", kind="stable")
        picks.update(ordered.index[int((j + 0.5) * len(g) / 10)] for j in range(10))
        picks.add(ordered.index[-1])
    events = set(pd.read_csv("config/events.csv").date) & set(dates)
    out = x.loc[sorted(picks | events)].reset_index()
    out["event"] = out.date.isin(events)
    out["weekly"] = out.event | (out.index % 6 == 0)
    out["deep"] = (
        out.event
        | out.date.isin(x.nlargest(1, "VIX").index)
        | out.date.isin(x.nsmallest(1, "VIX").index)
    )
    return out


def annual(folder):
    meta = json.loads(Path("evidence/attribution/run.json").read_text())
    path = folder / "repricing.zip"
    if digest(path) != meta["inputs"]["repricing"]:
        raise ValueError("Different historical archive")
    with ZipFile(path) as z:
        x = (
            pd.read_csv(z.open("normalized.csv"))
            .query(
                "scenario=='points' and run=='base' and target_days==30 and target_pct==100"
            )
            .copy()
        )
    x["year"] = x.date.str[:4]
    x["total"] = x.gap100.abs()
    x["matching"] = x.total - x.matched100.abs()
    d = x.groupby(["year", "distance"]).total.mean().unstack()
    t = x.groupby(["year", "schedule"]).total.mean().unstack()
    return (
        x.groupby("year")
        .agg(dates=("date", "nunique"), matching=("matching", "mean"))
        .assign(monitor=t.daily - t.weekly, five_minus_ten=d[5] - d[10])
        .reset_index()
    )


if __name__ == "__main__":
    import sys

    dest = Path("scratch/design55")
    dest.mkdir(exist_ok=True)
    design(sys.argv[1]).to_csv(dest / "design.csv", index=False)
    annual(Path(sys.argv[2])).to_csv(dest / "annual.csv", index=False)

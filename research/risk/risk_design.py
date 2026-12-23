"""Freeze dates using calendar and VIX only, before measuring sensitivities."""

import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from research.data.market import digest

ROOT = Path("evidence/greeks")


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

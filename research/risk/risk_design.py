"""Freeze dates using calendar and VIX only, before measuring sensitivities."""

import json
from pathlib import Path
from typing import NamedTuple
from zipfile import ZipFile

import pandas as pd

from research.data.market import digest
from research.risk.stencils import Node

ROOT = Path("evidence/greeks")


class RiskJob(NamedTuple):
    """One fixed contract and stream. Reserve the next seed for Black-Scholes."""

    date: str
    schedule: str
    cache: Path
    parameters: pd.Series
    kind: str
    paths: int
    seed: int
    deep: bool


def inputs(date, schedule, cache, parameters):
    """Rebase spot to 100 and use ACT/365 years and annualised variance."""
    key = date[:7].replace("-", "")
    file = cache / (key + ".csv.gz")
    meta = json.loads((cache / (key + ".json")).read_text())
    if meta["digest"] != digest(file) or meta["identity"][
        "evidence/population/points.csv"
    ] != digest(Path("evidence/population/points.csv")):
        raise ValueError("Stale monthly checkpoint")
    contracts = pd.read_csv(file, float_precision="round_trip").query(
        "date==@date and schedule==@schedule and scenario=='points' and run=='base' and target_days==30 and target_pct==100"
    )
    if (
        len(contracts) != 24
        or contracts[
            ["spot", "strike", "rate", "yield_rate", "days", "iv", "steps", "obs"]
        ]
        .drop_duplicates()
        .shape[0]
        != 1
    ):
        raise ValueError(f"Expected 24 matching contracts for {date} {schedule}")
    contract = contracts.iloc[0]
    args = [100.0, contract.rate, contract.yield_rate, contract.days / 365]
    models = {
        "BS": Node(*args, contract.iv**2, 1.0, contract.iv**2, 0.0, 0.0),
        "Heston": Node(
            *args,
            parameters.v0,
            parameters.kappa,
            parameters.theta,
            parameters.xi,
            parameters.rho,
        ),
    }
    return contract, models


def jobs(pilot):
    design_rows = pd.read_csv(ROOT / "design.csv")
    cache = Path(
        "scratch/repricing-pilot/months" if pilot else "scratch/repricing/months"
    )
    fits = (
        pd.read_csv("evidence/population/points.csv")
        .query("scenario=='points'")
        .set_index("date")
    )
    for date_index, row in enumerate(design_rows.itertuples()):
        if pilot and not row.date.startswith("2019-01"):
            continue
        deep = row.deep or (pilot and row.weekly)
        schedules = ("daily", "weekly") if row.weekly else ("daily",)
        for schedule_index, schedule in enumerate(schedules):
            refine = deep and schedule == "daily"
            kinds = ("base", "repeat", "fine") if refine else ("base",)
            for run_index, kind in enumerate(kinds):
                paths = 2048 if pilot else 8192
                if kind != "base":
                    paths *= 4 if pilot else 8
                # Preserve stream assignments even when the pilot skips dates.
                seed = (
                    55_000_000 + date_index * 100 + schedule_index * 10 + run_index * 2
                )
                yield RiskJob(
                    row.date,
                    schedule,
                    cache,
                    fits.loc[row.date],
                    kind,
                    paths,
                    seed,
                    refine,
                )


def design(panel):
    ledger = pd.read_csv("evidence/model_risk/review/ledger.csv")
    dates = ledger.loc[ledger.reason.isin(["original", "alternative"]), "date"]
    x = pd.read_csv(panel, index_col="date").loc[dates, ["VIX"]]
    picks = set()
    for _, g in x.groupby(x.index.str[:4]):
        ordered = g.sort_values("VIX", kind="stable")
        picks.update(ordered.index[int((j + 0.5) * len(g) / 10)] for j in range(10))
        picks.add(ordered.index[-1])
    events = set(pd.read_csv("research/config/events.csv").date) & set(dates)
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
    meta = json.loads(Path("evidence/model_risk/attribution/run.json").read_text())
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

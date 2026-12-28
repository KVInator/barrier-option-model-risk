"""Bind the pricing, calibration and replication exports to their frozen inputs."""

import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from research.data.market import digest
from research.validation.payoff_review import LEG, choose, summary
from research.validation.reconcile_prices import core_rows


def csv(z, name):
    return pd.read_csv(z.open(name + ".csv"), float_precision="round_trip")


def payoff(folder, pilot, source, out):
    suffix = "-pilot" if pilot else ""
    with ZipFile(folder / f"payoff{suffix}.zip") as z:
        run = json.loads(z.read("run.json"))
        c, s, e, table = [
            csv(z, k) for k in ["contracts", "streams", "selection", "summary"]
        ]
    if (
        run["archive"] != digest(folder / f"repricing{suffix}.zip")
        or run["pilot"] != pilot
    ):
        raise ValueError("Wrong parent")
    keys = ["date", "schedule", *LEG]
    dates = choose(source, pilot)
    a = c.set_index(keys).sort_index()
    b = source[source.date.isin(dates)].set_index(keys).sort_index()
    fields = ["positive", "heston100", "bs100", "matched_bs100"]
    pd.testing.assert_frame_equal(a[fields], b[fields], check_exact=True)
    g = s.groupby(keys)
    if (
        len(a) != 48 * len(dates)
        or s.duplicated(keys + ["seed"]).any()
        or not g.size().eq(8).all()
        or not s.groupby("seed").size().eq(24).all()
    ):
        raise ValueError("Invalid seeds")
    eq = np.testing.assert_allclose
    eq(g.mc100.mean(), a.pooled)
    eq(g.positive.sum(), a.positive_high)
    eq(np.sqrt(s.assign(v=s.se100**2).groupby(keys).v.sum()) / 8, a.se_high)
    eq(
        (1.95996398454 * a.se_high).where((a.positive_high >= 30) & (a.se_high > 0)),
        a.half95_high,
    )
    for f in ["bs100", "matched_bs100"]:
        m = s.join(a[f], on=keys)
        eq(
            m.assign(v=(m.mc100 - m[f]).abs()).groupby(keys).v.mean()
            - (a.pooled - a[f]).abs(),
            a[f + "_uplift"],
            atol=1e-13,
        )
    pd.testing.assert_frame_equal(summary(c).astype({"class": object}), table)
    if pilot:
        pd.testing.assert_frame_equal(
            table, pd.read_csv("evidence/model_risk/review/pilot.csv")
        )
    else:
        if (
            sorted(e.date)
            != sorted(pd.read_csv("evidence/model_risk/review/excluded.csv").date)
            or not (
                e.nearest_days.sub(30).abs().gt(16)
                & e.cause.eq("maturity")
                & e.eligible_expiries.eq(0)
            ).all()
        ):
            raise ValueError("Selection mismatch")
        e.to_csv(out / "selection.csv", index=False)
        c.assign(
            sparse=c.positive_high < 30, empty_payoff=c.positive_high == 0
        ).groupby(["schedule", "distance"]).agg(
            rows=("positive", "size"),
            sparse=("sparse", "sum"),
            zeros=("empty_payoff", "sum"),
        ).to_csv(out / "transitions.csv")
    table.to_csv(out / f"payoff{suffix}.csv", index=False)
    return c


def load(folder: Path, out: Path):
    hashes = {
        n: digest(folder / (n + ".zip"))
        for n in ["history", "repricing", "repricing-pilot", "payoff", "payoff-pilot"]
    }
    old = json.loads(Path("evidence/model_risk/review/run.json").read_text())
    if (
        hashes["history"]
        != json.loads(Path("evidence/population/run.json").read_text())["history"]
        or hashes["repricing"] != old["archive"]
        or hashes["repricing-pilot"] != old["pilot_archive"]
    ):
        raise ValueError("Changed frozen inputs")
    with ZipFile(folder / "repricing.zip") as z:
        all_rows = csv(z, "normalized")
    x = core_rows(all_rows)
    y = core_rows(all_rows[all_rows.scenario == "spread"].assign(scenario="points"))
    key = ["date", "schedule", *LEG]
    x = x.merge(
        y[key + ["gap100", "matched100"]],
        on=key,
        suffixes=("", "_spread"),
        validate="one_to_one",
    )
    if len(x) != 128160:
        raise ValueError("Missing spread prices")
    payoff(folder, True, x, out)
    high = payoff(folder, False, x, out)
    with ZipFile(folder / "history.zip") as z:
        days = csv(z, "sessions").set_index("date")
        fits = (
            csv(z, "objectives")
            .query("objective=='points' and rho_floor==-0.98")
            .set_index("date")
        )
    d = (
        days.join(fits, rsuffix="_fit", validate="one_to_one")
        .loc[sorted(x.date.unique())]
        .copy()
    )
    params = ["v0", "kappa", "theta", "xi", "rho"]
    p = (
        pd.read_csv("evidence/population/points.csv")
        .query("scenario=='points'")
        .set_index("date")
    )
    d[params] = p.loc[d.index, params]
    d["days"] = x.groupby("date").days.first()
    t = d.days / 365
    d["half_life"] = np.log(2) / d.kappa
    d["slope"] = d.theta - d.v0
    d["effective"] = np.sqrt(
        d.theta - d.slope * (-np.expm1(-d.kappa * t)) / (d.kappa * t)
    )
    d["scale"] = d.vix / 100 * np.sqrt(t)
    d["feller"] = 2 * d.kappa * d.theta / d.xi**2
    d["log_condition"] = np.log(d.condition)
    d["band"] = pd.cut(
        d.vix,
        [0, 15, 20, 30, 40, np.inf],
        right=False,
        labels=["<15", "15-20", "20-30", "30-40", "40+"],
    )
    d["quintile"], edges = pd.qcut(d.vix, 5, retbins=True, labels=False)
    (out / "run.json").write_text(
        json.dumps(
            {
                "inputs": hashes,
                "dates": len(d),
                "seed": 954,
                "draws": 5000,
                "vix_edges": edges.tolist(),
            },
            indent=2,
        )
        + "\n"
    )
    if not d.boundary.isin([True, False]).all():
        raise ValueError("Unknown parameter status")
    d["boundary"] = d.boundary.astype(bool)
    from research.pricing.barrier_report import contrasts

    starts = contrasts(
        all_rows[all_rows.scenario.isin(["points", "points_fast", "points_slow"])], True
    )
    d["start_move"] = (
        starts[starts.family.isin(["fast", "slow"])].groupby("date").change.max()
    )
    return x, d, high

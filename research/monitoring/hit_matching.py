"""Match historical passage to archived zero-rebate barrier contracts."""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from research.data.market import digest
from research.monitoring.physical import History, frame
from research.pricing.reference import Case, quadrature


@lru_cache(maxsize=32)
def crossing(c, obs):
    previous = quadrature(c, obs, 96, None, survival=True)
    for n in (144, 216, 324, 486):
        current = quadrature(c, obs, n, None, survival=True)
        change = max(abs(previous[k] - v) for k, v in current.items())
        if change < 1e-7 and all(-1e-10 <= v <= 1 + 1e-10 for v in current.values()):
            return {k: float(np.clip(1 - v, 0, 1)) for k, v in current.items()}, change
        previous = current
    raise ValueError("Unstable survival quadrature")


def inputs(pilot):
    cache = Path("scratch/repricing-pilot" if pilot else "scratch/repricing") / "months"
    for file in sorted(cache.glob("*.csv.gz")):
        meta = json.loads(file.with_suffix("").with_suffix(".json").read_text())
        if digest(file) != meta["digest"] or meta["identity"][
            "evidence/population/points.csv"
        ] != digest(Path("evidence/population/points.csv")):
            raise ValueError("Changed contract checkpoint")
        data = pd.read_csv(file).query(
            "scenario=='points' and run=='base' and target_days==30 and target_pct==100"
        )
        yield from data.groupby("date")


def decompose(data):
    x = data.copy()
    x["ph"] = np.where(x.leg == "in", x.Heston, 1 - x.Heston)
    x["pb"] = np.where(x.leg == "in", x.BS, 1 - x.BS)
    x["total"] = 100 * (x.heston - x.bs) / x.spot
    ok = (x.ph * x.paths >= 30) & (x.pb * x.paths >= 30) & (x.positive >= 30)
    discount = np.exp(-x.rate * x.days / 365)
    for name, price, prob in [("mh", x.heston, x.ph), ("mb", x.bs, x.pb)]:
        x[name] = 100 * price / x.spot / discount / prob.where(ok)
    x["activation"] = discount * (x.ph - x.pb) * (x.mh + x.mb) / 2
    x["conditional"] = discount * (x.mh - x.mb) * (x.ph + x.pb) / 2
    np.testing.assert_allclose(
        (x.activation + x.conditional)[ok], x.total[ok], atol=1e-10
    )
    return x


def match(panel, pilot, n):
    history = History(panel)
    rows, prices, ledger = [], [], []
    for date, x in inputs(pilot):
        if (
            len(x) != 48
            or x.duplicated(["side", "distance", "right", "leg", "schedule"]).any()
        ):
            raise ValueError("Invalid contract set")
        r = x.iloc[0]
        i = panel.index.get_loc(date)
        h = panel.index.searchsorted(pd.Timestamp(r.expiry), side="right") - 1 - i
        valid = h > 0 and panel.study_close.iloc[i : i + h + 1].notna().all()
        ledger.append([date, h, "included" if valid else "missing close"])
        if not valid:
            continue
        paths = history.paths(i, h, n)
        for rule, block in x.groupby("schedule"):
            obs = int(block.obs.iloc[0])
            idx = (
                np.unique(np.ceil(np.arange(1, obs + 1) * h / obs).astype(int) - 1)
                if rule == "weekly"
                else np.arange(h)
            )
            rows.extend(history.events(i, h, paths, [3, 5, 10], {rule: idx}))
            for d, g in block.groupby("distance"):
                case = Case(
                    r.spot,
                    r.strike,
                    r.spot * (1 - d / 100),
                    r.spot * (1 + d / 100),
                    r.rate,
                    r.yield_rate,
                    r.iv,
                    int(r.days),
                )
                hit, change = crossing(case, obs)
                prices.append(
                    g.assign(
                        BS=g.side.map(hit),
                        Heston=g.hits / g.paths,
                        refine=change,
                        observed=len(idx),
                    )
                )
    log = pd.DataFrame(ledger, columns=["date", "sessions", "status"])
    eligible = pd.read_csv("evidence/price_review/ledger.csv").query(
        "reason in ['original','alternative']"
    )
    if (
        log.date.duplicated().any()
        or (not pilot and set(log.date) != set(eligible.date))
        or (pilot and len(log) != 40)
    ):
        raise ValueError("Incomplete checkpoint population")
    contracts = decompose(pd.concat(prices))
    keys = ["date", "side", "distance", "schedule"]
    q = (
        contracts[keys + ["BS", "Heston", "obs", "observed", "paths", "refine"]]
        .drop_duplicates()
        .rename(columns={"schedule": "rule"})
    )
    x = frame(rows, panel).merge(q, validate="one_to_one")
    if len(x) != len(rows):
        raise ValueError("Missing comparison")
    x["heston_se"] = np.sqrt(x.Heston * (1 - x.Heston) / x.paths)
    return x, contracts, log

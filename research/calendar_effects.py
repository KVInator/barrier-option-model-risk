"""Date-weighted changes in crossing probabilities and model gaps."""

import numpy as np
import pandas as pd


def interval(series: pd.Series, length: int):
    """Circular calendar-quarter blocks with date weighting inside each draw."""
    q = (
        pd.DataFrame({"total": series, "n": 1})
        .groupby(pd.to_datetime(series.index).to_period("Q"))
        .sum()
    )
    if (
        length < 1
        or len(q) % length
        or not q.index.equals(pd.period_range(q.index.min(), q.index.max(), freq="Q"))
    ):
        raise ValueError("Need consecutive whole quarter blocks")
    starts = np.random.default_rng(808).integers(
        len(q), size=(20000, len(q) // length, 1)
    )
    samples = q.to_numpy()[(starts + np.arange(length)) % len(q)].sum(axis=(1, 2))
    return np.quantile(samples[:, 0] / samples[:, 1], [0.025, 0.975])


def gaps(x):
    rows = []
    for side, g in x.groupby("side"):
        b = g[g.model == "BS"].set_index("date").sort_index()
        for sub, h in g[g.model == "Heston"].groupby("sub"):
            h = h.set_index("date").sort_index()
            pd.testing.assert_index_equal(b.index, h.index)
            uniform = h.uniform - b.uniform
            actual = h.actual - b.actual
            change = actual - uniform
            for length in (1, 4):
                rows.append(
                    [
                        side,
                        sub,
                        length,
                        len(change),
                        uniform.mean(),
                        actual.mean(),
                        change.mean(),
                        np.sqrt((h.paired_var + b.paired_var).sum()) / len(change),
                        *interval(change, length),
                        change[~change.index.str.startswith("2020")].mean(),
                        int((uniform * actual < 0).sum()),
                        int((uniform * actual == 0).sum()),
                    ]
                )
    return pd.DataFrame(
        rows,
        columns=[
            "side",
            "sub",
            "quarters",
            "dates",
            "uniform",
            "actual",
            "change",
            "mc_se",
            "low",
            "high",
            "omit_2020",
            "reversals",
            "ties",
        ],
    )


def effects(x):
    y = x.query("model=='BS' or sub==8").copy()
    y["extra"] = y.observed - y.obs
    k = ["model", "side"]
    y["discord"] = y["shift"] ** 2 + (y.calendar_paths - 1) * y.paired_var
    y["negative"] = y["shift"] < 0

    def table(keys):
        g = y.groupby(keys)
        s = g[["uniform", "actual", "shift", "discord"]].mean()
        s["dates"] = g.size()
        s["negative"] = g.negative.sum()
        s["mc_se"] = g.paired_var.sum() ** 0.5 / s.dates
        return s.reset_index()

    extreme = (
        y.assign(size=y["shift"].abs())
        .sort_values(["size", "date"], ascending=[False, True])
        .groupby(k)
        .head(5)
    )
    h = x[x.model == "Heston"].set_index(["date", "side", "sub"])
    delta = h["shift"].unstack()
    var = h.paired_var.unstack().sum(axis=1)
    move = delta[8] - delta[4]
    group = move.groupby(level="side")
    refine = pd.DataFrame(
        {
            "dates": group.size(),
            "change": group.mean(),
            "mc_se": var.groupby(level="side").sum() ** 0.5 / group.size(),
            "max_abs_z": (move.abs() / np.sqrt(var)).groupby(level="side").max(),
        }
    )
    return {
        "effects": table(k),
        "counts": table([*k, "extra"]),
        "stress": extreme[["date", "vix", *k, "extra", "shift", "paired_se"]],
        "refinement": refine.reset_index(),
        "gaps": gaps(x),
    }


def exclusions(events, days, index):
    expiry = pd.to_datetime(days.index) + pd.to_timedelta(days.to_numpy(), unit="D")
    missing = pd.DataFrame(
        {
            "date": days.index,
            "days": days.to_numpy(),
            "expiry": expiry,
            "previous_session": index[index.searchsorted(expiry, side="right") - 1],
        }
    )
    missing = missing[~expiry.isin(index)]
    rows = []
    for name, x in [
        ("original", events),
        ("session expiry", events[~events.date.isin(missing.date)]),
    ]:
        g = x.query("rule=='daily' and distance==5")
        gap = (g.Heston - g.BS).groupby(g.side).mean()
        score = ((x["SU EWMA"] - x.hit) ** 2 - (x["Student EWMA"] - x.hit) ** 2).mean()
        rows.append([name, x.date.nunique(), gap.down, gap.up, score])
    return missing, pd.DataFrame(
        rows, columns=["sample", "dates", "down", "up", "brier_difference"]
    )


def reversals(x):
    """Keep both resolutions for dates where the estimated ordering changed."""
    keys = ["date", "side"]
    b = x[x.model == "BS"].set_index(keys)
    rows = []
    for sub, h in x[x.model == "Heston"].groupby("sub"):
        h = h.set_index(keys)
        t = pd.DataFrame(
            {
                "uniform_gap": h.uniform - b.uniform,
                "actual_gap": h.actual - b.actual,
                "actual_se": np.hypot(h.actual_se, b.actual_se),
                "change_se": np.sqrt(h.paired_var + b.paired_var),
            }
        )
        t["reversal"] = t.uniform_gap * t.actual_gap < 0
        rows.append(t.assign(sub=sub))
    data = pd.concat(rows)
    return data[data.index.isin(data.index[data.reversal])].reset_index()

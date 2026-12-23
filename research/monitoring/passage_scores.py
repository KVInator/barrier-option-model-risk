"""Paired forecast comparisons and historical probability summaries."""

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

from research.monitoring.physical import MODELS
from research.risk.dependence import blocks


def losses(x, n):
    p = x[MODELS].to_numpy()
    size = np.full_like(p, n)
    size[:, -1] = x.past
    q = (p * size + 0.5) / (size + 1)
    y = x.hit.to_numpy()[:, None]
    return (p - y) ** 2, -y * np.log(q) - (1 - y) * np.log1p(-q)


def calibration(y, p):
    if min(y.sum(), len(y) - y.sum()) < 10 or np.ptp(p) < 1e-8:
        return np.nan, np.nan
    z = np.column_stack([np.ones(len(y)), logit(np.clip(p, 1e-5, 1 - 1e-5))])

    def objective(b):
        a = z @ b
        return (np.logaddexp(0, a) - y * a).sum(), z.T @ (expit(a) - y)

    fit = minimize(objective, [0.0, 1.0], jac=True)
    return fit.x if fit.success and max(abs(fit.x)) < 50 else (np.nan, np.nan)


def inference(x, n):
    rows = []
    for (h, side), g in x.query("rule=='daily' and distance==5").groupby(["h", "side"]):
        g = g.sort_values("i")
        keep = []
        for j, i in enumerate(g.i):
            if not keep or i >= g.i.iloc[keep[-1]] + h:
                keep.append(j)
        for metric, l in zip(["brier", "log"], losses(g, n), strict=True):
            d = pd.DataFrame(
                {
                    "SU - Student": l[:, 2] - l[:, 1],
                    "SU EWMA - Student EWMA": l[:, 5] - l[:, 4],
                    "SU EWMA - empirical": l[:, 5] - l[:, 7],
                }
            )
            lag = int(np.ceil(h / 21))
            v = d.to_numpy() - d.mean().to_numpy()
            variance = (v * v).sum(0)
            for j in range(1, lag + 1):
                variance += 2 * (1 - j / (lag + 1)) * (v[j:] * v[:-j]).sum(0)
            for length in [lag + 1, 2 * (lag + 1)]:
                rows.append(
                    blocks(d, length, draws=2000).assign(
                        h=h,
                        side=side,
                        loss=metric,
                        hac_se=np.sqrt(variance) / len(g),
                        nonoverlap=d.iloc[keep].mean().values,
                        nonoverlap_windows=len(keep),
                    )
                )
    return pd.concat(rows)


def summarize(x, n, dest):
    b, l = losses(x, n)
    data = []
    for j, name in enumerate(MODELS):
        data.append(
            x[
                [
                    "h",
                    "date",
                    "rule",
                    "side",
                    "distance",
                    "hit",
                    "terminal",
                    "extreme",
                    "vix",
                ]
            ].assign(model=name, p=x[name], brier=b[:, j], logloss=l[:, j])
        )
    a = pd.concat(data, ignore_index=True)
    a["recovered"] = a.hit - a.terminal
    a["regime"] = pd.cut(
        a.vix, [0, 15, 25, 40, np.inf], labels=["calm", "middle", "high", "stress"]
    )
    a["bin"] = pd.cut(a.p, [-0.001, 0.01, 0.05, 0.10, 0.20, 0.40, 0.60, 0.80, 1])

    def aggregate(keys, table):
        return (
            table.groupby(keys, observed=True)
            .agg(
                count=("hit", "size"),
                frequency=("hit", "mean"),
                terminal=("terminal", "mean"),
                recovered=("recovered", "mean"),
                extreme=("extreme", "mean"),
                forecast=("p", "mean"),
                brier=("brier", "mean"),
                logloss=("logloss", "mean"),
            )
            .reset_index()
        )

    keys = ["h", "rule", "distance", "side"]
    scores = aggregate(keys + ["model"], a)
    base = scores.query("model=='empirical'")[keys + ["brier"]].rename(
        columns={"brier": "base"}
    )
    scores = scores.merge(base, on=keys)
    scores["skill"] = 1 - scores.brier / scores.base.where(scores.base > 0)
    terminal = scores[scores.rule == "terminal"][
        ["h", "side", "distance", "model", "forecast"]
    ].rename(columns={"forecast": "terminal_prediction"})
    scores = scores.merge(terminal, validate="many_to_one")
    scores["fit_error"] = scores.terminal - scores.terminal_prediction
    scores["recovery_error"] = scores.recovered - (
        scores.forecast - scores.terminal_prediction
    )
    np.testing.assert_allclose(
        scores.fit_error + scores.recovery_error,
        scores.frequency - scores.forecast,
        atol=1e-12,
    )
    scores.to_csv(dest / "scores.csv", index=False)
    focus = a.query("distance==5 and rule=='daily'")
    for key in ["regime", "bin"]:
        aggregate(["h", "side", "model", key], focus).to_csv(
            dest / (key + ".csv"), index=False
        )
    rows = []
    for key, g in focus.groupby(["h", "side", "model"]):
        rows.append([*key, *calibration(g.hit.to_numpy(), g.p.to_numpy())])
    pd.DataFrame(rows, columns=["h", "side", "model", "intercept", "slope"]).to_csv(
        dest / "calibration.csv", index=False
    )
    inference(x, n).to_csv(dest / "intervals.csv", index=False)


def matched_tables(x, c, dest, n):
    b, l = losses(x, n)
    by_model = []
    for j, model in enumerate(MODELS):
        by_model.append(
            x[["rule", "side", "distance"]].assign(
                model=model, brier=b[:, j], logloss=l[:, j]
            )
        )
    pd.concat(by_model).groupby(["rule", "side", "distance", "model"])[
        ["brier", "logloss"]
    ].mean().to_csv(dest / "physical_scores.csv")
    keys = ["rule", "side", "distance"]
    x = x.assign(
        regime=pd.cut(x.vix, [0, 15, 25, 40, np.inf]), aligned=x.obs == x.observed
    )
    for q in ["BS", "Heston"]:
        x[q + "_minus_SU"] = x[q] - x["SU EWMA"]
    x["H_minus_B"] = x.Heston - x.BS
    for extra, name in [
        ([], "measures"),
        (["regime"], "regimes"),
        (["aligned"], "alignment"),
    ]:
        grouped = x.groupby(keys + extra, observed=True)
        summary = grouped[
            MODELS
            + [
                "hit",
                "terminal",
                "extreme",
                "BS",
                "Heston",
                "H_minus_B",
                "BS_minus_SU",
                "Heston_minus_SU",
                "heston_se",
            ]
        ].mean()
        summary["dates"] = grouped.size()
        summary.to_csv(dest / (name + ".csv"))
    intervals = []
    for (rule, side, distance), g in x.groupby(keys):
        pairs = g.sort_values("i").set_index("i")[
            ["H_minus_B", "BS_minus_SU", "Heston_minus_SU"]
        ]
        for length in (21, 42):
            if len(g) >= 2 * length:
                intervals.append(
                    blocks(pairs, length, draws=2000).assign(
                        rule=rule, side=side, distance=distance
                    )
                )
    if intervals:
        pd.concat(intervals).to_csv(dest / "measure_intervals.csv", index=False)
    supported = c.conditional.notna()
    c = c.assign(common=c.total.where(supported))
    c.groupby(["schedule", "side", "distance", "right", "leg"]).agg(
        rows=("total", "size"),
        supported=("common", "count"),
        overall=("total", "mean"),
        common=("common", "mean"),
        activation=("activation", "mean"),
        conditional=("conditional", "mean"),
    ).to_csv(dest / "payoff.csv")

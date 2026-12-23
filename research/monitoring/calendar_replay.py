"""Replay the October BS exception from archived probabilities or original inputs."""

import numpy as np
import pandas as pd
from scipy.optimize import least_squares
from scipy.stats import binomtest

from research.monitoring.calendar_check import simulate
from research.pricing.reference import Case, quadrature

DATE = "2017-10-02"


def recover(events, days):
    """Identify the two BS coefficients without using the 5% reference."""
    t = days / 365

    def probabilities(params, distance, obs):
        carry, vol = params
        width = distance / 100
        case = Case(1.0, 1.0, 1 - width, 1 + width, carry, 0.0, vol, days)
        q = quadrature(case, obs, 144, None, survival=True)
        return np.array([1 - q["down"], 1 - q["up"]])

    def target(g):
        return g.set_index("side").loc[["down", "up"], "BS"].to_numpy()

    fit = events.query("rule=='daily' and distance==3")
    obs = int(fit.obs.iloc[0])
    sol = least_squares(
        lambda p: probabilities(p, 3, obs) - target(fit),
        [0.0, 0.07],
        bounds=([-0.5, 0.005], [0.5, 2]),
        gtol=1e-13,
    )
    if not sol.success or t <= 0 or len(events) != 12:
        raise ValueError("Incomplete BS reconstruction")
    err = max(
        np.max(abs(probabilities(sol.x, d, int(o)) - target(g)))
        for (d, o), g in events.groupby(["distance", "obs"])
    )
    if not err < 1e-9:
        raise ValueError("BS coefficients fail held-out checks")
    return *sol.x, err


def replay(events, detail, index, days, original=None):
    x = events[events.date == DATE]
    carry, vol, err = recover(x, days)
    if original is not None:
        np.testing.assert_allclose(
            [carry, vol],
            [original.rate - original.yield_rate, original.iv],
            rtol=0,
            atol=1e-8,
        )
        carry, vol = original.rate - original.yield_rate, original.iv
    r = detail.query("date==@DATE and side=='down' and model=='BS'").iloc[0]
    i = index.get_loc(DATE)
    offsets = (index[i + 1 : i + int(r.h) + 1] - index[i]).days
    plans = [
        (int(r.seed), 32768),
        *((97000000 + j, n) for j, n in enumerate([262144, 1048576, 1048576, 1048576])),
    ]
    rows = []
    for seed, n in plans:
        s = simulate(
            [carry, 0.0, vol**2, 1.0, vol**2, 0.0, 0.0],
            days,
            int(r.obs),
            offsets,
            seed,
            4,
            n,
        )
        a = s.set_index("side").loc["down"]
        if not rows:
            np.testing.assert_allclose(
                [a.uniform, a.actual], [r.uniform, r.actual], atol=1e-11, rtol=0
            )
        rows.append([seed, n, round(n * a.uniform), a.actual])
    data = pd.DataFrame(rows, columns=["seed", "paths", "hits", "actual"])
    pool = data.iloc[1:]
    data.loc[len(data)] = [
        -1,
        pool.paths.sum(),
        pool.hits.sum(),
        np.average(pool.actual, weights=pool.paths),
    ]
    data = data.astype({"paths": int, "seed": int, "hits": int})
    data["reference"] = r.BS
    data["uniform"] = data.hits / data.paths
    data["shift"] = data.actual - data.uniform
    data["max_reconstruction_error"] = err
    for j, row in enumerate(data.itertuples()):
        test = binomtest(row.hits, row.paths, row.reference)
        ci = test.proportion_ci()
        data.loc[j, ["low", "high", "pvalue"]] = [ci.low, ci.high, test.pvalue]
    return data

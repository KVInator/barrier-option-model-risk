"""Build retrospective samples and strictly lagged one-period forecast inputs."""

import numpy as np
import pandas as pd


def samples(path):
    p = pd.read_csv(path, index_col="date", parse_dates=["date"])
    if p.index.has_duplicates or not p.index.is_monotonic_increasing or len(p) != 6539:
        raise ValueError("Unexpected session index")
    if not np.allclose(
        np.log(p.study_close).diff(), p.log_return, equal_nan=True, atol=1e-12, rtol=0
    ):
        raise ValueError("Return and reconciled close disagree")
    return transform(p)


def transform(p):
    r = p.log_return
    data = pd.DataFrame({"r": r, "vix": p.VIX.shift(1), "scale": 1.0})
    vol = r.shift(1).rolling(21).std()
    result = {
        "daily": data.dropna(),
        "scaled": data.assign(scale=vol.where(vol > 0)).dropna(),
    }
    for label, freq in [("weekly", "W-FRI"), ("monthly", "M")]:
        g = data.groupby(data.index.to_period(freq))
        sums = g.r.sum().where(g.r.count() == g.size())
        agg = pd.DataFrame({"r": sums, "vix": g.vix.first(), "scale": 1.0})
        agg.index = g.apply(lambda u: u.index[-1], include_groups=False).to_numpy()
        if freq == "W-FRI" and agg.index[-1].weekday() != 4:
            agg = agg.iloc[:-1]
        result[label] = agg.dropna()
    return result

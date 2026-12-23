"""Rolling MLE and one-step predictive evaluation."""

import numpy as np
import pandas as pd
from scipy import stats

from research.distributions.families import FAMILIES, TAILS, fit

SCHEDULE = {
    "daily": ([252, 504, 1260], 21),
    "scaled": ([252, 504, 1260], 21),
    "weekly": ([260], 4),
    "monthly": ([120], 1),
}


def predict(model, block):
    law = model.law
    score = law.logpdf(block.r / block.scale) - np.log(block.scale)
    out = block.assign(
        model=model.name, logscore=score, pit=law.cdf(block.r / block.scale)
    )
    for prob, value in zip(TAILS, law.ppf(TAILS), strict=True):
        out[f"q{round(prob * 100)}"] = value * block.scale
    if not np.isfinite(out.select_dtypes("number")).all().all():
        raise RuntimeError("Non-finite forecast")
    return out


def window(task, df_floor=0.5):
    series, size, train, test = task
    x = (train.r / train.scale).to_numpy()
    logs, forecasts = [], []
    for name in FAMILIES:
        row = {
            "series": series,
            "window": size,
            "model": name,
            "through": train.index[-1],
            "start": test.index[0],
            "failure": "",
        }
        try:
            fitted = fit(name, x, df_floor=df_floor)
            row.update(fitted.describe(x))
            forecasts.append(predict(fitted, test).assign(series=series, window=size))
        except (ValueError, RuntimeError, FloatingPointError) as exc:
            row["failure"] = str(exc)
        logs.append(row)
    return logs, pd.concat(forecasts) if len(forecasts) == len(FAMILIES) else None


def tasks(data):
    common = data["scaled"].index.intersection(data["daily"].index)[1260:]
    for name, (sizes, step) in SCHEDULE.items():
        df = data[name]
        targets = common if name in ("daily", "scaled") else df.index[max(sizes) :]
        for size in sizes:
            for i in range(0, len(targets), step):
                dates = targets[i : i + step]
                stop = df.index.get_loc(dates[0])
                yield name, size, df.iloc[stop - size : stop], df.loc[dates]


def ks(sample, law):
    u = law.cdf(np.sort(sample))
    d = np.arange(1, len(u) + 1) / len(u) - u
    return max(d.max(), 1 / len(u) - d.min())


def bootstrap(task):
    model, n, seed = task
    x = model.law.rvs(size=n, random_state=np.random.default_rng(seed))
    try:
        return ks(x, fit(model.name, x).law)
    except RuntimeError:
        return np.nan


def descriptive(pool, data, reps):
    for j, (name, frame) in enumerate(data.items()):
        x = (frame.r / frame.scale).to_numpy()
        for family in FAMILIES:
            model = fit(family, x)
            distance = ks(x, model.law)
            draws = np.array(
                pool.map(
                    bootstrap,
                    [(model, len(x), [37, j, i]) for i in range(reps)],
                    chunksize=8,
                )
            )
            good = np.isfinite(draws).sum()
            yield dict(
                series=name,
                **model.describe(x),
                skew=stats.skew(x, bias=False),
                excess=stats.kurtosis(x, bias=False),
                ks=distance,
                bootstrap_valid=good,
                bootstrap_failed=reps - good,
                iid_p=(1 + (draws >= distance).sum()) / (1 + good) if good else np.nan,
            )

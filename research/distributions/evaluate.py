"""Matched forecast summaries. All loss calculations use original return units."""

from itertools import combinations

import numpy as np
import pandas as pd

from research.distributions.families import FAMILIES, TAILS

KEY = ["series", "window", "model"]


def interval(values, length, reps=2000):
    """Circular moving blocks on paired score differences."""
    n = len(values)
    rng = np.random.default_rng(20261217)
    prefix = np.r_[0, np.cumsum(np.tile(values, 2))]
    starts = rng.integers(0, n, size=(reps, (n + length - 1) // length))
    widths = np.full(starts.shape[1], length)
    widths[-1] = n - length * (len(widths) - 1)
    means = (prefix[starts + widths] - prefix[starts]).sum(axis=1) / n
    return np.quantile(means, [0.025, 0.975])


def differences(pred):
    for (name, size), group in pred.groupby(KEY[:2]):
        wide = group.pivot(index="date", columns="model", values="logscore")
        for ref, alt in combinations(FAMILIES, 2):
            delta = (wide[alt] - wide[ref]).dropna()
            length = {"daily": 21, "scaled": 21, "weekly": 4, "monthly": 3}[name]
            lo, hi = interval(delta.to_numpy(), length)
            yield {
                "series": name,
                "window": size,
                "model": alt,
                "reference": ref,
                "n": len(delta),
                "block": length,
                "mean": delta.mean(),
                "lower": lo,
                "upper": hi,
            }


def tails(pred):
    for key, g in pred.groupby(KEY):
        for prob in TAILS:
            error = g.r - g[f"q{round(prob * 100)}"]
            below = error.lt(0)
            yield dict(
                zip(KEY, key, strict=True),
                probability=prob,
                n=len(g),
                breaches=int(below.sum() if prob < 0.5 else (~below).sum()),
                cdf_error=below.mean() - prob,
                loss_bp=1e4 * (error * (prob - below.astype(float))).mean(),
                pit_quantile_error=g.pit.quantile(prob) - prob,
            )


def evaluate(out):
    pred = pd.read_csv(out / "predictions.csv", parse_dates=["date"])
    fits = pd.read_csv(out / "fits.csv")
    if not pred.groupby(["series", "window", "date"]).model.nunique().eq(3).all():
        raise ValueError("Unmatched predictions")
    scores = pred.groupby(KEY).agg(
        n=("date", "size"),
        start=("date", "min"),
        end=("date", "max"),
        mean_logscore=("logscore", "mean"),
    )
    scores.to_csv(out / "scores.csv")
    pd.DataFrame(differences(pred)).to_csv(out / "paired.csv", index=False)
    pd.DataFrame(tails(pred)).to_csv(out / "tails.csv", index=False)
    regime = pd.cut(pred.vix, [0, 20, 30, np.inf], labels=["<=20", "20-30", ">30"])
    pred.groupby([*KEY, regime], observed=True).logscore.agg(["size", "mean"]).to_csv(
        out / "regimes.csv"
    )
    fits.groupby(KEY).agg(
        attempts=("start", "size"),
        failures=("failure", "count"),
        boundary=("boundary", "sum"),
        scale_median=("scale", "median"),
        scale_std=("scale", "std"),
        shape1_median=("shape1", "median"),
        shape1_std=("shape1", "std"),
        shape2_median=("shape2", "median"),
        shape2_std=("shape2", "std"),
    ).to_csv(out / "stability.csv")

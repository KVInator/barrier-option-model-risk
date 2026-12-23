"""Inference on ordered session observations."""

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control, norm


def blocks(frame, length, seed=954, draws=5000):
    x = frame.to_numpy(float)
    n = len(x)
    if (
        not 1 <= length <= n
        or not frame.index.is_monotonic_increasing
        or not frame.index.is_unique
        or not np.isfinite(x).all()
    ):
        raise ValueError("Expected complete ordered dates")
    rng = np.random.default_rng(seed)
    sums = np.vstack([np.zeros(x.shape[1]), x.cumsum(axis=0)])
    count, left = divmod(n, length)
    result = []
    for offset in range(0, draws, 100):
        size = min(draws - offset, 100)
        i = rng.integers(n - length + 1, size=(size, count))
        total = (sums[i + length] - sums[i]).sum(axis=1)
        if left:
            j = rng.integers(n - left + 1, size=size)
            total += sums[j + left] - sums[j]
        result.append(total / n)
    low, high = np.quantile(np.vstack(result), [0.025, 0.975], axis=0)
    return pd.DataFrame(
        {
            "contrast": frame.columns,
            "estimate": x.mean(axis=0),
            "low": low,
            "high": high,
            "block": length,
        }
    )


def hac(x, y, lag):
    if not 0 <= lag < len(x) or x.std().min() <= 0:
        raise ValueError("Invalid design")
    z = (x - x.mean()) / x.std()
    a = np.column_stack([np.ones(len(x)), z])
    beta, _, rank, _ = np.linalg.lstsq(a, y, rcond=None)
    if rank != a.shape[1]:
        raise ValueError("Singular design")
    errors = np.asarray(y) - a @ beta
    score = a * errors[:, None]
    meat = score.T @ score
    for k in range(1, lag + 1):
        cross = score[k:].T @ score[:-k]
        meat += (1 - k / (lag + 1)) * (cross + cross.T)
    inv = np.linalg.inv(a.T @ a)
    se = np.sqrt(np.diag(inv @ meat @ inv))[1:]
    p = 2 * norm.sf(abs(beta[1:] / se))
    return pd.DataFrame(
        {
            "feature": x.columns,
            "n": len(y),
            "lag": lag,
            "beta": beta[1:],
            "se": se,
            "p": p,
            "bh": false_discovery_control(p),
            "by": false_discovery_control(p, method="by"),
            "vif": np.diag(np.linalg.inv(z.corr())),
            "r2": 1 - errors @ errors / np.sum((y - np.mean(y)) ** 2),
        }
    )

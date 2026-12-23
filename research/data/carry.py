"""Parity estimates and held-out strike diagnostics."""

import numpy as np
import pandas as pd

from research.data.market import NODES


def discount(days: np.ndarray, nodes: np.ndarray) -> np.ndarray:
    """Log-linear discount interpolation along each quote's curve."""
    t = days / 365
    if ((t <= 0) | (t > 1) | ~np.isfinite(t)).any() or (nodes <= 0).any():
        raise ValueError("Invalid discount inputs")
    grid = np.array([0, 1 / 12, 0.25, 0.5, 1])
    j = grid.searchsorted(t) - 1
    w = (t - grid[j]) / (grid[j + 1] - grid[j])
    logs = np.log(np.column_stack([np.ones(len(days)), nodes]))
    rows = np.arange(len(days))
    return np.exp((1 - w) * logs[rows, j] + w * logs[rows, j + 1])


def estimate(pairs: pd.DataFrame, panel: pd.DataFrame) -> pd.DataFrame:
    """One row per screened date and expiry, including rejected groups."""
    keys = ["date", "expiry"]
    p = pairs.sort_values([*keys, "strike"]).join(panel[NODES], on="date")
    p["days"] = (p.expiry - p.date).dt.days
    supported = p.days.between(7, 365)
    p["discount"] = np.nan
    p.loc[supported, "discount"] = discount(
        p.loc[supported, "days"].to_numpy(), p.loc[supported, NODES].to_numpy()
    )
    p["mid"] = (p.lower + p.upper) / 2
    p["candidate"] = p.strike + p.mid / p.discount
    groups = p.groupby(keys)
    test = groups.cumcount() % 3 == 2
    p["train"] = p.candidate.mask(test)
    forward = groups.train.transform("median")
    predicted = p.discount * (forward - p.strike)
    p["error"] = (predicted - p.mid).abs().where(test)
    half_width = (p.upper - p.lower) / 2
    p["scaled"] = p.error / half_width.where(half_width > 0)
    p["inside"] = predicted.between(p.lower - 1e-9, p.upper + 1e-9).where(
        test & predicted.notna()
    )
    result = groups.agg(
        spot=("spot", "first"),
        days=("days", "first"),
        discount=("discount", "first"),
        n=("strike", "size"),
        held_out=("error", "count"),
        forward=("train", "median"),
        mae=("error", "mean"),
        spread_count=("scaled", "count"),
        median_half_spreads=("scaled", "median"),
        band_fraction=("inside", "mean"),
    )
    result["status"] = np.select(
        [
            result.days.gt(365),
            result.discount.isna(),
            result.n.lt(8),
            result.forward.le(0) | result.forward.isna(),
            result.band_fraction.lt(0.5),
        ],
        ["beyond_curve", "missing_curve", "thin", "invalid_forward", "weak_parity"],
        default="accepted",
    )
    result["implied_q"] = (
        -np.log(
            (result.discount * result.forward / result.spot).where(
                result.status.eq("accepted")
            )
        )
        * 365
        / result.days
    )
    return result.reset_index()

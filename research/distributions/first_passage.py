"""First observed touches on fixed-horizon historical SPX paths."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view as windows


def first(hit: np.ndarray) -> np.ndarray:
    """One-based first session, zero means right censored at maturity."""
    return np.where(hit.any(axis=1), hit.argmax(axis=1) + 1, 0)


def period_ends(dates: pd.DatetimeIndex, frequency: str) -> np.ndarray:
    periods = dates.to_period(frequency)
    return np.r_[periods[:-1] != periods[1:], True]


@dataclass
class Paths:
    horizon: int
    total: int
    starts: np.ndarray
    vix: np.ndarray
    close: np.ndarray
    high: np.ndarray
    low: np.ndarray
    weekly: np.ndarray
    monthly: np.ndarray

    @classmethod
    def build(cls, panel: pd.DataFrame, h: int, column: str = "study_close"):
        if (
            h < 1
            or h >= len(panel)
            or not panel.index.is_monotonic_increasing
            or panel.index.has_duplicates
        ):
            raise ValueError("Invalid calendar or horizon")
        if not np.isfinite(panel.VIX).all() or (panel.VIX <= 0).any():
            raise ValueError("Invalid entry volatility")
        values = panel[[column, "High", "Low"]].to_numpy(float)
        valid = np.isfinite(values).all(axis=1)
        c, hi, lo = np.rint(values[valid] * 100).T
        if (lo <= 0).any() or (lo > c).any() or (hi < c).any():
            raise ValueError("Invalid price range")
        starts = np.flatnonzero(windows(valid, h + 1).all(axis=1))
        if not len(starts):
            raise ValueError("No complete windows")

        def prices(i):
            return np.rint(100 * windows(values[:, i], h + 1)[starts]).astype(np.int64)

        def schedule(freq):
            mask = windows(period_ends(panel.index, freq), h + 1)[starts, 1:]
            mask[:, -1] = True
            return mask

        return cls(
            h,
            len(panel) - h,
            starts,
            panel.VIX.to_numpy()[starts],
            prices(0),
            prices(1)[:, 1:],
            prices(2)[:, 1:],
            schedule("W-FRI"),
            schedule("M"),
        )

    def touches(self, direction: str, distance: int) -> dict[str, np.ndarray]:
        if (
            direction not in ("down", "up")
            or not 0 < distance < 100
            or not isinstance(distance, int)
        ):
            raise ValueError("Expected up/down and an integer distance in (0,100)")
        sign = 1 if direction == "up" else -1
        barrier = self.close[:, [0]] * (100 + sign * distance)
        daily = sign * (100 * self.close[:, 1:] - barrier) >= 0
        extreme = self.high if sign == 1 else self.low
        return {
            "terminal": daily[:, -1].astype(int) * self.horizon,
            "monthly": first(daily & self.monthly),
            "weekly": first(daily & self.weekly),
            "daily": first(daily),
            "range": first(sign * (100 * extreme - barrier) >= 0),
        }

    def disjoint(self) -> np.ndarray:
        keep = np.zeros(len(self.starts), bool)
        available = 0
        for i, start in enumerate(self.starts):
            if start >= available:
                keep[i] = True
                available = start + self.horizon
        return keep

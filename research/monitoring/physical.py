"""Walk-forward probabilities of bounded close-to-close passage events."""

import ctypes as ct
from functools import lru_cache

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view as windows

from research import BUILD
from research.distributions.families import fit
from research.distributions.first_passage import period_ends

MODELS = [
    "Gaussian",
    "Student",
    "SU",
    "Gaussian EWMA",
    "Student EWMA",
    "SU EWMA",
    "blocks",
    "empirical",
]


@lru_cache
def kernel():
    lib = np.ctypeslib.load_library("libphysical", BUILD)
    real = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
    integer = np.ctypeslib.ndpointer(dtype=np.intc, flags="C_CONTIGUOUS")
    lib.physical.argtypes = [
        ct.c_int,
        ct.c_int,
        ct.c_uint64,
        real,
        real,
        ct.c_int,
        real,
    ]
    lib.physical.restype = ct.c_int
    lib.passage_counts.argtypes = [
        real,
        ct.c_int,
        ct.c_int,
        ct.c_int,
        integer,
        ct.c_int,
        real,
        ct.c_int,
        integer,
    ]
    lib.passage_counts.restype = ct.c_int
    return lib


class PassageGrid:
    """Shared log thresholds for the simulated and empirical paths."""

    def __init__(self, paths, horizon, distances):
        paths = np.asarray(paths)
        if (
            paths.ndim != 3
            or paths.shape[0] != len(MODELS) - 1
            or not 1 <= paths.shape[1] <= np.iinfo(np.intc).max
            or not 1 <= horizon <= paths.shape[2] <= 252
        ):
            raise ValueError("Invalid passage dimensions")
        self.paths = np.ascontiguousarray(paths, dtype=np.float64)
        self.horizon = horizon
        self.distances = tuple(distances)
        if not 1 <= len(self.distances) <= 99 or not all(
            0 < d < 100 for d in self.distances
        ):
            raise ValueError("Invalid barrier distances")
        fractions = np.asarray(self.distances, dtype=float) / 100
        self.levels = np.log1p(np.stack([-fractions, fractions]))

    def counts(self, offsets):
        offsets = np.asarray(offsets)
        if (
            offsets.ndim != 1
            or not np.issubdtype(offsets.dtype, np.integer)
            or not 1 <= offsets.size <= self.horizon
            or offsets[0] < 0
            or offsets[-1] != self.horizon - 1
            or np.any(offsets[1:] <= offsets[:-1])
        ):
            raise ValueError("Require increasing offsets through maturity")
        indices = np.ascontiguousarray(offsets, dtype=np.intc)
        hits = np.empty((*self.levels.shape, self.paths.shape[0]), dtype=np.intc)
        if kernel().passage_counts(
            self.paths,
            *self.paths.shape,
            indices,
            len(indices),
            self.levels,
            len(self.distances),
            hits,
        ):
            raise ValueError("Invalid monitored path")
        return hits


def shapes(x, floor=2.01):
    student = fit("Student", x, df_floor=floor)
    su = fit("Johnson SU", x)
    a, b, loc, scale = su.params
    return [
        student.params[0],
        a,
        b,
        (su.law.mean() - loc) / scale,
        su.law.std() / scale,
    ], (student.boundary, su.boundary)


class History:
    def __init__(self, panel, *, floor=2.01):
        if not 2 < floor <= 5:
            raise ValueError("Require finite variance and feasible Student starts")
        self.floor = floor
        self.boundaries = {}
        self.p = panel
        self.r = panel.log_return.to_numpy()
        self.vol = np.sqrt(
            panel.log_return.pow(2).ewm(alpha=0.06, adjust=False, ignore_na=True).mean()
        ).to_numpy()
        self.week = period_ends(panel.index, "W-FRI")
        self.month = period_ends(panel.index, "M")
        self.fits = {}

    def paths(self, i, h, n, *, seed=71000000):
        origin = i - i % 21
        if origin not in self.fits:
            r = self.r[1 : origin + 1]
            v = self.vol[:origin]
            valid = np.isfinite(r) & (v > 0)
            x = r[valid][-504:]
            if len(x) < 504:
                raise ValueError("Short estimation history")
            fixed, a = shapes(x, self.floor)
            scaled, b = shapes((r[valid] / v[valid])[-504:], self.floor)
            self.boundaries[origin] = [*a, *b]
            self.fits[origin] = [
                x.mean(),
                x.std(),
                *fixed,
                *scaled,
                int(any(a)),
                int(any(b)),
            ]
        mu, sd, *params = self.fits[origin]
        past = self.r[: i + 1]
        blocks = windows(past, 5)
        blocks = np.ascontiguousarray(blocks[np.isfinite(blocks).all(1)][-504:])
        pars = np.array([mu, sd, self.vol[i], *params[:-2]])
        if not np.isfinite(pars).all() or len(pars) != 13:
            raise ValueError("Invalid parameters")
        out = np.empty((7, n, h))
        if kernel().physical(n, h, seed + i * 10, pars, blocks, len(blocks), out):
            raise ValueError("Invalid physical path")
        return out

    def events(self, i, h, paths, distances, schedules):
        past = windows(self.r[: i + 1], h)
        sample = past[np.isfinite(past).all(1)][-504:].cumsum(1)
        if len(sample) < 30:
            raise ValueError("Thin empirical sample")
        marks = self.p.iloc[i : i + h + 1]
        grid = PassageGrid(paths, h, distances)
        actual = np.rint(100 * marks.study_close.to_numpy()).astype(np.int64)
        sizes = np.r_[np.full(len(MODELS) - 1, paths.shape[1]), len(sample)]
        extremes = (marks.Low.iloc[1:].min(), marks.High.iloc[1:].max())
        for rule, idx in schedules.items():
            counts = grid.counts(idx)
            for direction, (side, sign) in enumerate([("down", -1), ("up", 1)]):
                peak = sign * (sign * actual[1:][idx]).max()
                extreme = extremes[direction]
                empirical = (sign * sample[:, idx]).max(1)
                for j, distance in enumerate(grid.distances):
                    level = sign * grid.levels[direction, j]
                    line = actual[0] * (100 + sign * distance)
                    hits = np.r_[counts[direction, j], (empirical >= level).sum()]
                    yield [
                        i,
                        h,
                        rule,
                        side,
                        distance,
                        int(sign * (100 * peak - line) >= 0),
                        int(sign * (100 * actual[-1] - line) >= 0),
                        int(sign * (100 * round(extreme * 100) - line) >= 0),
                        len(sample),
                        *list(hits / sizes),
                    ]

    def fixed(self, n):
        rows = []
        for i in np.flatnonzero(self.month):
            if i < 630:
                continue
            available = min(252, len(self.p) - i - 1)
            if available < 21:
                continue
            paths = self.paths(i, available, n)
            for h in [21, 63, 126, 252]:
                if h > available or self.p.study_close.iloc[i : i + h + 1].isna().any():
                    continue
                rules = {"daily": np.arange(h), "terminal": np.array([h - 1])}
                for name, mask in [("weekly", self.week), ("monthly", self.month)]:
                    rules[name] = np.union1d(
                        np.flatnonzero(mask[i + 1 : i + h + 1]), [h - 1]
                    )
                rows.extend(self.events(i, h, paths, [5, 10, 15, 20, 30], rules))
        return frame(rows, self.p)


def frame(rows, panel):
    x = pd.DataFrame(
        rows,
        columns=[
            "i",
            "h",
            "rule",
            "side",
            "distance",
            "hit",
            "terminal",
            "extreme",
            "past",
            *MODELS,
        ],
    )
    x["date"] = panel.index[x.i].strftime("%Y-%m-%d")
    x["vix"] = panel.VIX.to_numpy()[x.i]
    return x

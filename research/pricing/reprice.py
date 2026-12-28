"""Discrete barrier differences per 100 spot with and without vanilla matching."""

import subprocess
from functools import lru_cache

import numpy as np
import pandas as pd

from research import BUILD
from research.calibration.calibrate import NAMES, Fourier
from research.calibration.reference import implied
from research.native import half_widths
from research.pricing.contracts import contract


@lru_cache(maxsize=2)
def engine(order):
    return Fourier(order)


def match(row, p):
    def vanilla(order):
        return (
            row.discount
            * row.forward
            * engine(order).price(p, row.days / 365, [row.k])[0]
        )

    price = vanilla(1024)
    change = abs(price - vanilla(768))
    vol = implied(row, price)
    if not np.isfinite([change, vol]).all() or change > 0.001 or vol <= 0:
        raise ValueError("Unresolved vanilla match")
    return price, vol, change


def decompose(frame):
    x = frame.copy()
    scale = 100 / x.spot
    x["matched100"] = (x.heston - x.matched_bs) * scale
    x["repricing100"] = (x.matched_bs - x.bs) * scale
    x["se100"] = x.se * scale
    x["sparse"] = x.positive.lt(30)
    x["half95"] = half_widths(x.se100, x.positive)
    x["residual100"] = (x.vanilla - x.matched_plain) * scale
    x["vanilla_se100"] = x.vanilla_se * scale
    if (
        len(x) != 24
        or x.duplicated(["distance", "right", "side", "leg"]).any()
        or not np.isfinite(
            x[
                [
                    "se",
                    "heston",
                    "matched100",
                    "repricing100",
                    "gap100",
                    "residual100",
                    "vanilla_se",
                ]
            ]
        )
        .all()
        .all()
    ):
        raise ValueError("Incomplete pricing vector")
    if (x.gap100 - x.matched100 - x.repricing100).abs().max() > 1e-9:
        raise ValueError("Decomposition failed")
    pair = x.groupby(["distance", "right", "side"])
    if (
        len(pair) != 12
        or (pair.matched100.sum() - pair.residual100.first()).abs().max() > 1e-8
    ):
        raise ValueError("Matched parity failed")
    return x


def pde(row, p, obs, rate, yield_rate):
    values = {}
    for cells, levels, mult in [(12, 48, 12), (24, 96, 24)]:
        args = [
            rate,
            *p,
            obs,
            cells,
            levels,
            obs * mult,
            0.7,
            max(1.5, 3 * p[0], 3 * p[2]),
            yield_rate,
            row.days / 365,
            100 * row.strike / row.spot,
        ]
        raw = subprocess.check_output([BUILD / "pde", *map(str, args)], text=True)
        for line in raw.splitlines():
            side, right, val = line.split(",")
            values.setdefault((side, right), []).append(float(val))
    return values


def compare(row, fit, obs, seed, scheme, paths, steps, check=False):
    p = np.array([getattr(fit, n) for n in NAMES])
    price, vol, change = match(row, p)
    x = decompose(
        pd.DataFrame(
            contract(
                row,
                p,
                obs,
                seed,
                scheme=scheme,
                paths=paths,
                minimum=steps,
                matched_iv=vol,
            )
        )
    )
    otm = x.right.eq("call" if row.k >= 0 else "put")
    if (x.loc[otm, "matched_plain"] - price).abs().max() > 1e-6:
        raise ValueError("IV round trip failed")
    x["pde100"] = x["mesh_change"] = np.nan
    if check:
        values = pde(row, p, obs, x.rate.iloc[0], x.yield_rate.iloc[0])
        for (side, right), (a, b) in values.items():
            mask = (
                x.side.eq(side) & x.right.eq(right) & x.distance.eq(5) & x.leg.eq("out")
            )
            x.loc[mask, ["pde100", "mesh_change"]] = [b, abs(b - a)]
    return x.assign(
        paths=paths,
        scheme=scheme,
        matched_iv=vol,
        match_refinement=change,
        scenario=fit.scenario,
        verification=fit.verification,
        feller=2 * p[1] * p[2] / p[3] ** 2,
    )

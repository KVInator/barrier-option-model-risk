"""Independent checks of continuous and discrete European barrier prices."""

from dataclasses import dataclass

import numpy as np
import QuantLib as ql
from scipy.special import roots_legendre


@dataclass(frozen=True)
class Case:
    spot: float
    strike: float
    low: float
    high: float
    rate: float
    dividend: float
    vol: float
    days: int

    @property
    def years(self):
        return self.days / 365


def analytical(c):
    today = ql.Date(2, 1, 2024)
    previous = ql.Settings.instance().evaluationDate
    ql.Settings.instance().evaluationDate = today
    try:
        daycount = ql.Actual365Fixed()

        def flat(r):
            return ql.YieldTermStructureHandle(ql.FlatForward(today, r, daycount))

        process = ql.BlackScholesMertonProcess(
            ql.QuoteHandle(ql.SimpleQuote(c.spot)),
            flat(c.dividend),
            flat(c.rate),
            ql.BlackVolTermStructureHandle(
                ql.BlackConstantVol(today, ql.NullCalendar(), c.vol, daycount)
            ),
        )
        values = {}
        for name, right in [("call", ql.Option.Call), ("put", ql.Option.Put)]:
            payoff = ql.PlainVanillaPayoff(right, c.strike)
            exercise = ql.EuropeanExercise(today + c.days)
            vanilla = ql.VanillaOption(payoff, exercise)
            vanilla.setPricingEngine(ql.AnalyticEuropeanEngine(process))
            for side, level in [("down", c.low), ("up", c.high)]:
                values[name, side, "vanilla"] = vanilla.NPV()
                for leg in ("in", "out"):
                    kind = getattr(ql.Barrier, side.title() + leg.title())
                    option = ql.BarrierOption(kind, level, 0.0, payoff, exercise)
                    option.setPricingEngine(ql.AnalyticBarrierEngine(process))
                    values[name, side, leg] = option.NPV()
        return values
    finally:
        ql.Settings.instance().evaluationDate = previous


def quadrature(c, steps, order, plain, *, survival=False):
    """Propagate the surviving log-price density, with a split at the strike."""
    t = c.years
    drift = (c.rate - c.dividend - c.vol**2 / 2) * t
    width = c.vol * np.sqrt(t)
    scale = width / np.sqrt(steps)
    limit = abs(drift) + 12 * width + width**2
    z, w = roots_legendre(order)

    def density(dx):
        return np.exp(-0.5 * ((dx - drift / steps) / scale) ** 2) / (
            np.sqrt(2 * np.pi) * scale
        )

    values = {}
    for side, lo, hi in [
        ("down", np.log(c.low / c.spot), limit),
        ("up", -limit, np.log(c.high / c.spot)),
    ]:
        split = np.clip(np.log(c.strike / c.spot), lo, hi)
        nodes, weights = [], []
        for a, b in [(lo, split), (split, hi)]:
            if a < b:
                nodes.append((a + b + (b - a) * z) / 2)
                weights.append((b - a) * w / 2)
        x = np.concatenate(nodes)
        weights = np.concatenate(weights)
        mass = density(x) * weights
        transition = density(x[:, None] - x[None, :]) * weights[:, None]
        for _ in range(steps - 1):
            mass = transition @ mass
        if survival:
            values[side] = float(mass.sum())
            continue
        for name, sign in [("call", 1), ("put", -1)]:
            payoff = np.maximum(sign * (c.spot * np.exp(x) - c.strike), 0)
            out = float(np.exp(-c.rate * t) * (mass @ payoff))
            vanilla = plain[name, side, "vanilla"]
            values[name, side, "out"] = out
            values[name, side, "in"] = vanilla - out
            values[name, side, "vanilla"] = vanilla
    return values

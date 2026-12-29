"""A fixed-contract experiment. All prices use the entered spot units."""

from dataclasses import dataclass, replace
from math import exp, isfinite, sqrt

import numpy as np
import pandas as pd

from research import native
from research.pricing.reference import Case, analytical


@dataclass(frozen=True)
class Scenario:
    spot: float
    strike: float
    level: float
    days: int
    side: str
    right: str
    leg: str
    rate: float
    dividend: float
    vol: float
    v0: float
    kappa: float
    theta: float
    xi: float
    rho: float
    paths: int
    seed: int
    scheme: str
    steps: int | None
    refinements: tuple
    monitoring: str
    custom: tuple
    spot_bump: float
    vol_bump: float
    spot_shock: float
    rho_shift: float

    def __post_init__(self):
        for name, values in {
            "side": ("up", "down"),
            "right": ("call", "put"),
            "leg": ("in", "out"),
            "scheme": ("qem", "fte"),
            "monitoring": ("daily", "weekly", "dense", "custom"),
        }.items():
            if getattr(self, name) not in values:
                raise ValueError(f"{name} must be one of {values}")
        if type(self.days) is int and self.steps is None:
            object.__setattr__(self, "steps", 2 * self.sessions)
        for name, lo, hi in [
            ("days", 1, 3650),
            ("steps", 1, 4096),
            ("paths", 2, 65536),
            ("seed", 0, 2**64 - 1),
        ]:
            x = getattr(self, name)
            if type(x) is not int or not lo <= x <= hi:
                raise ValueError(f"{name} must be an integer in [{lo}, {hi}]")
        for name in [
            "spot",
            "strike",
            "level",
            "rate",
            "dividend",
            "vol",
            "v0",
            "kappa",
            "theta",
            "xi",
            "rho",
            "spot_bump",
            "vol_bump",
            "spot_shock",
            "rho_shift",
        ]:
            x = getattr(self, name)
            if type(x) not in (float, int) or not isfinite(x):
                raise ValueError(f"{name} must be finite")
            if (
                name
                in [
                    "spot",
                    "strike",
                    "level",
                    "vol",
                    "v0",
                    "kappa",
                    "theta",
                    "spot_bump",
                    "vol_bump",
                ]
                and x <= 0
            ):
                raise ValueError(f"{name} must be positive")
        if self.xi < 0 or max(abs(self.rho), abs(self.rho + self.rho_shift)) > 1:
            raise ValueError("Require xi >= 0 and both base and shifted rho in [-1,1]")
        if self.spot_shock <= -1 or 2 * self.spot_bump >= 0.8 * self.spot:
            raise ValueError("Spot shock and double bump must preserve positive spots")
        if 2 * self.vol_bump >= 0.75 * min(self.vol, sqrt(self.v0)):
            raise ValueError("Reduce vol_bump to keep the volatility sweep positive")
        for name in ("refinements", "custom"):
            seq = getattr(self, name)
            if (
                not isinstance(seq, tuple)
                or any(type(i) is not int or i < 1 for i in seq)
                or tuple(sorted(set(seq))) != seq
            ):
                raise ValueError(
                    f"{name} must be a strictly increasing tuple of positive integers"
                )
        if (
            not self.refinements
            or self.refinements[0] != 1
            or self.steps * self.refinements[-1] > 100000
            or self.steps * self.paths * sum(self.refinements) > 100_000_000
        ):
            raise ValueError(
                "Start refinements at 1 and limit the grid to 100,000 steps and 100M path steps"
            )
        if self.monitoring == "custom" and (
            not self.custom or self.custom[-1] != self.steps
        ):
            raise ValueError("Custom closes must end at steps")
        if self.steps % self.sessions:
            raise ValueError(
                f"steps must be a multiple of {self.sessions} for the daily grid"
            )

    @property
    def sessions(self):
        return max(1, round(self.days * 252 / 365))

    def closes(self, rule, factor=1):
        if rule == "dense":
            return range(1, self.steps * factor + 1)
        if rule == "custom":
            return [i * factor for i in self.custom]
        stride = self.steps * factor // self.sessions
        return [
            *range(
                stride * (5 if rule == "weekly" else 1),
                self.steps * factor,
                stride * (5 if rule == "weekly" else 1),
            ),
            self.steps * factor,
        ]

    def continuous(self):
        down = self.side == "down"
        touched = self.spot <= self.level if down else self.spot >= self.level
        c = Case(
            self.spot,
            self.strike,
            self.level if down and not touched else 0.9 * self.spot,
            self.level if not down and not touched else 1.1 * self.spot,
            self.rate,
            self.dividend,
            self.vol,
            self.days,
        )
        values = analytical(c)
        plain = values[self.right, self.side, "vanilla"]
        value = (
            (plain if self.leg == "in" else 0.0)
            if touched
            else values[self.right, self.side, self.leg]
        )
        return {"continuous_bs": value, "vanilla_bs": plain}


def estimate(values):
    return values.mean(axis=0), values.std(axis=0, ddof=1) / sqrt(len(values))


def difference(order, h, *nodes):
    return sum(w * x for w, x in zip(native.weights(order, h), nodes, strict=True))


class Experiment:
    """Reuse multiplicative stock paths across spot nodes at a fixed barrier."""

    def __init__(self, case: Scenario, model: str):
        self.case = case
        self.model = model
        self.vol = case.vol if model == "BS" else sqrt(case.v0)

    def simulate(self, spots, *, vol=None, rule=None, factor=1, rho=None):
        c = self.case
        variance = (self.vol if vol is None else vol) ** 2
        params = (
            [variance, c.kappa, c.theta, c.xi, c.rho if rho is None else rho]
            if self.model == "Heston"
            else [variance, 1, variance, 0, 0]
        )
        paths, trace = native.scenario_paths(
            [c.spot, c.rate, c.dividend, c.days / 365, *params],
            c.scheme,
            c.steps * factor,
            c.paths,
            c.seed,
            c.closes(rule or c.monitoring, factor),
            spots,
            c.strike,
            c.level,
            c.side,
            c.right,
        )
        hit, plain, discounted = paths.transpose(2, 0, 1)
        paid = plain * (hit if c.leg == "in" else 1 - hit)
        return paid, hit, plain, discounted, trace

    def valuation(self, rule, factor=1):
        c = self.case
        paid, hit, plain, stock, trace = self.simulate(
            [c.spot], rule=rule, factor=factor
        )
        inside = plain * hit
        outside = plain * (1 - hit)
        np.testing.assert_array_equal(inside + outside, plain)
        price, se = estimate(paid[:, 0])
        forward, se_stock = estimate(stock[:, 0])
        support = np.count_nonzero(paid)
        return {
            "model": self.model,
            "rule": rule,
            "steps": c.steps * factor,
            "checks": len(c.closes(rule, factor)),
            "price": price,
            "se": se,
            "positive": support,
            "half95": native.half_widths([se], [support])[0],
            "hit": hit.mean(),
            "knock_in": inside.mean(),
            "knock_out": outside.mean(),
            "vanilla": plain.mean(),
            "carry_error": forward - c.spot * exp(-c.dividend * c.days / 365),
            "carry_se": se_stock,
        }, trace

    def risk(self, *, summary_only=False):
        c = self.case
        h, b = c.spot_bump, c.vol_bump
        grid = np.linspace(0.8 * c.spot, 1.2 * c.spot, 17)
        grid[8] = c.spot
        spots = np.r_[grid, grid + h, grid - h]
        base, plus, minus = np.split(self.simulate(spots)[0], 3, axis=1)
        delta = difference(1, h, plus, minus)
        gamma = difference(2, h, plus, minus, base)
        curves = pd.DataFrame({"spot": grid, "model": self.model})
        for label, x in (("price", base), ("delta", delta), ("gamma", gamma)):
            curves[label], curves[label + "_se"] = estimate(x)
            curves[label + "_n"] = np.count_nonzero(x, axis=0)
        curves["crosses"] = (grid - h <= c.level) & (grid + h >= c.level)
        pivot = np.searchsorted(grid, c.spot)
        center = base[:, pivot]
        bumps = []
        for scale in (1,) if summary_only else (0.5, 1, 2):
            dx, dv = h * scale, b * scale
            high, low = self.simulate([c.spot + dx, c.spot - dx])[0].T
            up, down = [
                self.simulate([c.spot], vol=self.vol + sign * dv)[0][:, 0]
                for sign in (1, -1)
            ]
            for metric, x in (
                ("delta", difference(1, dx, high, low)),
                ("gamma", difference(2, dx, high, low, center)),
                ("vega", 0.01 * difference(1, dv, up, down)),
            ):
                value, se = estimate(x)
                bumps.append(
                    {
                        "model": self.model,
                        "scale": scale,
                        "bump": dv if metric == "vega" else dx,
                        "metric": metric,
                        "value": value,
                        "se": se,
                        "nonzero": np.count_nonzero(x),
                    }
                )
        if summary_only:
            return pd.DataFrame(bumps)
        surface = []
        for vol in np.linspace(0.75 * self.vol, 1.25 * self.vol, 7):
            pv = self.simulate(grid, vol=vol)[0]
            up, down = [
                self.simulate([c.spot], vol=vol + sign * b)[0][:, 0] for sign in (1, -1)
            ]
            vega, se = estimate(0.01 * difference(1, b, up, down))
            price, error = estimate(pv)
            surface.append(
                pd.DataFrame(
                    {
                        "model": self.model,
                        "vol": vol,
                        "spot": grid,
                        "price": price,
                        "se": error,
                        "vega": vega,
                        "vega_se": se,
                        "vega_n": np.count_nonzero(up - down),
                    }
                )
            )
        move = c.spot * c.spot_shock
        shock = self.simulate([c.spot + move])[0][:, 0] - center
        local = move * delta[:, pivot] + 0.5 * move**2 * gamma[:, pivot]
        stress = []
        for name, change in [
            ("spot", shock),
            ("Taylor", local),
            ("residual", shock - local),
        ]:
            value, se = estimate(change)
            stress.append(
                {"model": self.model, "shock": name, "change": value, "se": se}
            )
        if self.model == "Heston":
            shift = self.simulate([c.spot], rho=c.rho + c.rho_shift)[0][:, 0] - center
            value, se = estimate(shift)
            stress.append(
                {"model": self.model, "shock": "rho", "change": value, "se": se}
            )
        return curves, pd.DataFrame(bumps), pd.concat(surface), pd.DataFrame(stress)


def run(case: Scenario, alternative: dict) -> dict[str, pd.DataFrame]:
    """Compare an optional second contract using the same computational budget."""
    if set(alternative) - {
        "spot",
        "strike",
        "level",
        "side",
        "leg",
        "right",
        "vol",
        "rate",
        "dividend",
        "v0",
        "kappa",
        "theta",
        "xi",
        "rho",
        "monitoring",
    }:
        raise ValueError("Unknown alternative input or change of numerical budget")
    cases = {"base": case}
    if alternative:
        cases["alternative"] = replace(case, **alternative)
    if not native.LIBRARY.is_file():
        raise FileNotFoundError(
            "Build scratch/build with CMake before running the interactive lab"
        )
    prices, monitoring, traces, risks = [], [], [], []
    for name, c in cases.items():
        for model in ("BS", "Heston"):
            engine = Experiment(c, model)
            row, trace = engine.valuation(c.monitoring)
            risk = engine.risk() if name == "base" else None
            if risk is not None:
                risks.append(risk)
                traces.append(
                    pd.DataFrame(
                        {
                            "model": model,
                            "step": np.arange(len(trace)),
                            "spot": trace[:, 0],
                            "variance": trace[:, 1],
                        }
                    )
                )
                for rule in dict.fromkeys(["weekly", "daily", "dense", c.monitoring]):
                    for f in c.refinements if rule in (c.monitoring, "dense") else (1,):
                        monitoring.append(engine.valuation(rule, f)[0])
                local = risk[1]
            else:
                local = engine.risk(summary_only=True)
            prices.append(
                dict(
                    scenario=name,
                    **row,
                    **c.continuous(),
                    **local[local.scale == 1].set_index("metric").value.to_dict(),
                )
            )
    result = pd.DataFrame(prices)
    for key in ("price", "hit", "delta", "gamma", "vega"):
        result[key + "_change"] = result[key] - result.groupby("model")[key].transform(
            "first"
        )
    tables = {
        key: pd.concat(frames, ignore_index=True)
        for key, frames in zip(
            ["curves", "bumps", "surface", "stress"], zip(*risks), strict=True
        )
    }
    return dict(
        prices=result,
        monitoring=pd.DataFrame(monitoring),
        trace=pd.concat(traces, ignore_index=True),
        **tables,
    )

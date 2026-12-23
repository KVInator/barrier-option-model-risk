"""Finite differences on fixed historical strikes and discrete observation grids."""

import subprocess
from dataclasses import astuple, dataclass, replace
from io import StringIO

import numpy as np
import pandas as pd

from research import BUILD


@dataclass(frozen=True)
class Node:
    spot: float
    rate: float
    carry: float
    years: float
    initial: float
    kappa: float
    theta: float
    xi: float
    rho: float
    shift: float = 0.0
    scale: float = 1.0

    def vol(self, bump):
        sigma = np.sqrt(self.initial) + bump
        if sigma <= 0:
            raise ValueError("Nonpositive volatility")
        return replace(
            self, initial=sigma**2, theta=self.theta if self.xi else sigma**2
        )


class Plan:
    def __init__(self, base):
        self.base = base
        self.nodes = {}
        self.rows = {}
        self.add("price", 0, [(base, 1.0)])

    def add(self, name, bump, terms):
        weights = {}
        for node, w in terms:
            i = self.nodes.setdefault(node, len(self.nodes))
            weights[i] = weights.get(i, 0) + w
        self.rows[name, bump] = weights

    def pair(self, name, h, fn):
        self.add(name, h, [(fn(h), 0.5 / h), (fn(-h), -0.5 / h)])

    def greeks(self, deep):
        b = self.base
        spot = lambda h: replace(b, spot=100 + h)
        for h in [0.25, 0.5, 1.0] if deep else [0.5]:
            self.pair("delta", h, spot)
            self.pair("moving", h, lambda u: replace(spot(u), scale=1 + u / 100))
            self.pair("barrier", h, lambda u: replace(b, shift=u))
            self.add(
                "gamma", h, [(spot(h), 1 / h**2), (spot(-h), 1 / h**2), (b, -2 / h**2)]
            )
            v = h / 100
            self.pair("vega", v, b.vol)
            self.add(
                "volga",
                v,
                [(b.vol(v), 1 / v**2), (b.vol(-v), 1 / v**2), (b, -2 / v**2)],
            )
            self.add(
                "vanna",
                v,
                [
                    (replace(b.vol(j * v), spot=100 + i * h), i * j / (4 * h * v))
                    for i in [-1, 1]
                    for j in [-1, 1]
                ],
            )
            self.pair("rate", v, lambda u: replace(b, rate=b.rate + u))
            self.pair("theta_day", h, lambda u: replace(b, years=b.years - u / 365))
        if b.xi:
            for field in ["initial", "theta", "kappa", "xi", "rho"]:
                value = getattr(b, field)
                bump = (
                    min(0.01, (1 - abs(value)) / 2) if field == "rho" else value * 0.02
                )
                self.pair(
                    field,
                    bump,
                    lambda u, field=field, value=value: replace(
                        b, **{field: value + u}
                    ),
                )

    def stresses(self):
        b = self.base
        for sign in [-1, 1]:
            for h in [1, 3, 5]:
                self.change("spot", sign * h, replace(b, spot=100 + sign * h))
            for h in [0.01, 0.02, 0.05]:
                if np.sqrt(b.initial) + sign * h > 0:
                    self.change("vol", sign * h, b.vol(sign * h))
            for h in [0.0025, 0.005, 0.01]:
                self.change("rates", sign * h, replace(b, rate=b.rate + sign * h))
                if h < 0.01:
                    self.change(
                        "dividend", sign * h, replace(b, carry=b.carry + sign * h)
                    )
            for h in [1, 2]:
                self.change("level", sign * h, replace(b, shift=sign * h))
            if b.xi:
                for h in [0.1, 0.25]:
                    for field in ["initial", "kappa", "theta", "xi"]:
                        self.change(
                            field + "_rel",
                            sign * h,
                            replace(b, **{field: getattr(b, field) * (1 + sign * h)}),
                        )
                    corr = b.rho + sign * (0.05 if h == 0.1 else 0.1)
                    if abs(corr) < 1:
                        self.change(
                            "correlation",
                            sign * (0.05 if h == 0.1 else 0.1),
                            replace(b, rho=corr),
                        )
            shock = replace(b.vol(-sign * 0.03), spot=100 + sign * 5)
            self.change("joint", 5 * sign, shock)
        if b.xi:
            self.change(
                "skew_stress",
                -5,
                replace(
                    b.vol(0.05), spot=95, xi=b.xi * 1.25, rho=b.rho - 0.5 * (1 + b.rho)
                ),
            )
            self.change("reversion", 1, replace(b, kappa=2 * b.kappa))

    def change(self, name, h, node):
        self.add(name, h, [(node, 1), (self.base, -1)])

    def execute(self, strike, obs, steps, paths, seed, *, audit=False):
        lines = [f"{len(self.nodes)} {len(self.rows)}"]
        lines.extend(" ".join(map(str, astuple(n))) for n in self.nodes)
        lines.extend(
            str(len(w)) + " " + " ".join(f"{i} {v}" for i, v in w.items())
            for w in self.rows.values()
        )
        proc = subprocess.run(
            [
                BUILD / "path_risk",
                *map(str, [strike, obs, steps, paths, seed]),
                *(["audit"] if audit else []),
            ],
            input="\n".join(lines),
            capture_output=True,
            check=False,
            text=True,
        )
        if proc.returncode:
            raise ValueError(proc.stderr)
        x = pd.read_csv(StringIO(proc.stdout))
        if (
            len(x) != 24 * len(self.rows)
            or not np.isfinite(x[["value", "se"]]).all().all()
        ):
            raise ValueError("Invalid risk estimates")
        x[["metric", "bump"]] = pd.DataFrame([list(self.rows)[i] for i in x["index"]])
        x["half95"] = (1.95996398454 * x.se).where((x.support >= 30) & (x.se > 0))
        return x.drop(columns="index")

"""Location-scale likelihoods for physical log returns."""

from dataclasses import dataclass

import numpy as np
from scipy import optimize, special, stats

FAMILIES = {"Gaussian": stats.norm, "Student": stats.t, "Johnson SU": stats.johnsonsu}
TAILS = np.array([0.01, 0.05, 0.95, 0.99])


@dataclass(frozen=True)
class Fit:
    name: str
    params: tuple[float, ...]
    boundary: bool = False
    iterations: int = 0

    @property
    def law(self):
        return FAMILIES[self.name](*self.params)

    def describe(self, x):
        ll = float(self.law.logpdf(x).sum())
        k = len(self.params)
        return {
            "model": self.name,
            "n": len(x),
            "loc": self.params[-2],
            "scale": self.params[-1],
            "shape1": self.params[0] if k > 2 else np.nan,
            "shape2": self.params[1] if k == 4 else np.nan,
            "boundary": self.boundary,
            "iterations": self.iterations,
            "loglik": ll,
            "aic": 2 * k - 2 * ll,
            "bic": k * np.log(len(x)) - 2 * ll,
        }


def objective(params, x):
    """Mean negative log density on centred, unit-variance observations."""
    loc, log_scale = params[-2:]
    z = (x - loc) * np.exp(-log_scale)
    if len(params) == 3:
        nu = params[0]
        return (
            log_scale
            + special.betaln(nu / 2, 0.5)
            + 0.5 * np.log(nu)
            + 0.5 * (nu + 1) * np.log1p(z * z / nu).mean()
        )
    gamma, delta = params[:2]
    u = gamma + delta * np.arcsinh(z)
    return (
        log_scale
        - np.log(delta)
        + 0.5 * (np.log(2 * np.pi) + (np.log1p(z * z) + u * u).mean())
    )


def fit(name: str, sample: np.ndarray, *, df_floor: float = 0.5) -> Fit:
    x = np.asarray(sample, dtype=float)
    if (
        name not in FAMILIES
        or x.ndim != 1
        or x.size < 30
        or not np.isfinite(x).all()
        or x.std() <= 0
    ):
        raise ValueError(
            "Need a known family and at least 30 finite nonconstant observations"
        )
    mu, sigma = x.mean(), x.std()
    if name == "Gaussian":
        return Fit(name, (mu, sigma))
    bounds = [(-10, 10), (-6, 5)]
    if name == "Student":
        bounds = [(df_floor, 200), *bounds]
        starts = [[5, 0, -0.25], [20, 0, 0]]
    else:
        bounds = [(-12, 12), (0.15, 20), *bounds]
        starts = [[0, 1, 0, -0.5], [0, 3, 0, 1]]
    results = [
        optimize.minimize(
            objective,
            start,
            args=((x - mu) / sigma,),
            method="L-BFGS-B",
            bounds=bounds,
            options={"maxiter": 400, "ftol": 1e-11},
        )
        for start in starts
    ]
    valid = [r for r in results if r.success and np.isfinite(r.fun)]
    if not valid:
        raise RuntimeError(f"{name} fit failed: {results[-1].message}")
    best = min(valid, key=lambda r: r.fun)
    edge = any(
        min(v - lo, hi - v) < 1e-5 for v, (lo, hi) in zip(best.x, bounds, strict=True)
    )
    params = (*best.x[:-2], mu + sigma * best.x[-2], sigma * np.exp(best.x[-1]))
    return Fit(name, params, edge, best.nit)

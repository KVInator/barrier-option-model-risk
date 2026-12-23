"""Independent probability inversion and fixed-parameter calibration challenges."""

import numpy as np
import pandas as pd
from scipy.integrate import quad_vec
from scipy.optimize import least_squares

from research.calibration.calibrate import (
    BOUNDS,
    NAMES,
    Fourier,
    predict,
    verify_prices,
)
from research.calibration.reference import independent


def probability_prices(frame, p):
    """Integrate the two Heston tail probabilities on the positive half-line."""
    v, kappa, theta, xi, rho = p
    if frame.days.isna().any():
        raise ValueError("Missing inversion maturity")
    results = np.empty(len(frame))
    for days, positions in frame.groupby("days", sort=False).indices.items():
        g = frame.iloc[positions]
        t = days / 365
        k = g.k.to_numpy()
        scale = g.forward.iloc[0] * g.discount.iloc[0]

        def phi(z, t=t):
            b = kappa - 1j * rho * xi * z
            d = np.sqrt(b * b + xi**2 * z * (z + 1j))
            ratio = (b - d) / (b + d)
            e = np.exp(-d * t)
            c = (b - d) * t - 2 * np.log((1 - ratio * e) / (1 - ratio))
            return np.exp(
                (kappa * theta * c + v * (b - d) * (1 - e) / (1 - ratio * e)) / xi**2
            )

        def integrand(u, k=k, phi=phi):
            return (np.exp(-1j * u * k) * (phi(u - 1j) - np.exp(k) * phi(u))).imag / u

        integral, error, info = quad_vec(
            integrand,
            0,
            np.inf,
            epsabs=1e-10,
            epsrel=1e-10,
            norm="max",
            full_output=True,
        )
        if not info.success or not np.isfinite(error) or error * scale / np.pi > 1e-5:
            raise ValueError("Unresolved probability integral")
        results[positions] = scale * (integral / np.pi - 0.5 * np.abs(np.expm1(k)))
    return results


def probe(data, p, key, failures):
    """Retain private strike diagnostics even when multiple options fail."""
    for i, row in data.iterrows():
        try:
            independent(data.loc[[i]], p, adaptive=True)
        except (RuntimeError, ValueError) as exc:
            failures.append(
                {
                    **key,
                    "index": i,
                    "expiry": row.expiry,
                    "strike": row.strike,
                    "days": row.days,
                    "reason": str(exc),
                }
            )


def reprice(data, p):
    ref = probability_prices(data, p)
    coarse = predict(data, Fourier(768))(p)
    fine = predict(data, Fourier(1024))(p)
    stats = {
        "gap": float(np.max(abs(ref - fine))),
        "change": float(np.max(abs(fine - coarse))),
    }
    try:
        verify_prices(fine, coarse, ref)
    except ValueError:
        return {**stats, "status": "unresolved"}
    err = ref[data.test] - data.loc[data.test, "mid"]
    return {
        **stats,
        "status": "verified",
        "test_mae": err.abs().mean(),
        "test_rmse": np.sqrt((err**2).mean()),
    }


def scenarios(row, p):
    if row.stress:
        yield "slow", [0.015, 0.3, 0.25, 0.55, -0.55], BOUNDS
        yield "fast", [0.12, 12, 0.025, 2.5, -0.94], BOUNDS
    if row.boundary:
        for name in row.active.split("|"):
            i = NAMES.index(name)
            lo, hi = map(list, BOUNDS)
            if abs(p[i] - lo[i]) < abs(p[i] - hi[i]):
                lo[i] = -0.995 if name == "rho" else lo[i] / 2
            else:
                hi[i] = min(0.95, hi[i] * 1.5) if name == "rho" else hi[i] * 1.5
            yield "relax_" + name, p, (lo, hi)


def refits(row, data, p, engine):
    train = data.loc[~data.test]
    scale = (
        np.maximum(train.width.to_numpy(), 0.5) if row.objective == "spread" else 1.0
    )
    model = predict(train, engine)
    target = train.mid.to_numpy()

    def residual(x):
        return (model(x) - target) / scale

    for label, start, bounds in scenarios(row, p):
        result = {"scenario": label, "status": "unresolved"}
        try:
            fit = least_squares(
                residual, start, bounds=bounds, x_scale="jac", max_nfev=250
            )
            result.update(
                dict(zip(NAMES, fit.x, strict=True)),
                cost=fit.cost,
                cost_change=fit.cost - row.cost,
                converged=fit.success,
                condition=np.linalg.cond(fit.jac * fit.x),
            )
            if fit.success:
                score = independent(data, fit.x, adaptive=True)
                fine = predict(data, Fourier(768))(fit.x)
                verify_prices(fine, predict(data, Fourier(576))(fit.x), score)
                mae = np.mean(abs(score[data.test] - data.loc[data.test, "mid"]))
                result.update(
                    status="verified", test_mae=mae, mae_change=mae - row.test_mae
                )
            else:
                result["reason"] = fit.message
        except (ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
            result["reason"] = str(exc)
        yield result


def buckets(data, values):
    held = data[data.test].copy()
    held["tenor"] = pd.cut(
        held.days, [0, 45, 120, 300], labels=["short", "medium", "long"]
    )
    held["wing"] = pd.cut(
        held.k, [-np.inf, -0.025, 0.025, np.inf], labels=["put", "central", "call"]
    )
    held["width_bp"] = 10000 * held.width / held.spot
    held["absolute"] = abs(values[data.test] - held.mid)
    held["inside"] = (values[data.test] >= held.bid) & (values[data.test] <= held.ask)
    return (
        held.groupby(["tenor", "wing"], observed=True)
        .agg(
            n=("mid", "size"),
            width=("width", "median"),
            width_bp=("width_bp", "median"),
            mae=("absolute", "mean"),
            inside=("inside", "mean"),
        )
        .reset_index()
    )

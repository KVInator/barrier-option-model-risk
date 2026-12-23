"""Market Heston calibration on archived SPX bid and ask pairs."""

import argparse
import ctypes
import json
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd
import QuantLib as ql
from scipy.optimize import least_squares
from scipy.special import roots_legendre

from research.data.carry import estimate
from research.data.chains import Archive
from research.data.market import digest
from research.data.quality import annotate
from research.pricing.benchmark import DATES

PILOT = ["2019-01-02", "2019-01-16", "2019-02-01", "2019-02-15"]
NAMES = ["v0", "kappa", "theta", "xi", "rho"]
BOUNDS = ([0.001, 0.1, 0.001, 0.03, -0.98], [1.5, 15, 1.5, 4, 0.2])
STARTS = [
    [0.04, 2, 0.04, 0.4, -0.7],
    [0.12, 0.6, 0.08, 1.2, -0.4],
    [0.025, 6, 0.05, 0.8, -0.85],
]


class Fourier:
    def __init__(self, order=192):
        library = np.ctypeslib.load_library("libfourier", "scratch/build")
        self.fn = library.otm
        array = np.ctypeslib.ndpointer(np.float64, ndim=1, flags="C_CONTIGUOUS")
        self.fn.argtypes = [
            array,
            ctypes.c_double,
            ctypes.c_int,
            array,
            ctypes.c_int,
            array,
            array,
            array,
        ]
        self.fn.restype = ctypes.c_int
        self.batch = library.surface_otm
        offsets = np.ctypeslib.ndpointer(np.intc, ndim=1, flags="C_CONTIGUOUS")
        self.batch.argtypes = [
            array,
            ctypes.c_int,
            offsets,
            array,
            array,
            ctypes.c_int,
            array,
            ctypes.c_int,
            array,
            array,
            array,
        ]
        self.batch.restype = ctypes.c_int
        x, w = roots_legendre(order)
        self.u = 8 * (1 + x) / (1 - x)
        self.w = w * 16 / (1 - x) ** 2

    def price(self, p, t, k):
        k = np.ascontiguousarray(k, dtype=float)
        p = np.ascontiguousarray(p, dtype=float)
        result = np.empty_like(k)
        if (
            p.shape != (5,)
            or k.ndim != 1
            or len(self.w) != len(self.u)
            or self.fn(p, t, len(k), k, len(self.u), self.u, self.w, result)
        ):
            raise ValueError("Invalid Fourier input or output")
        return result


def select(pairs, panel, early):
    pairs = pairs.sort_values(["date", "expiry", "strike"]).copy()
    # Split before the separate parity fit and its internal validation.
    pairs["test"] = pairs.groupby(["date", "expiry"]).cumcount() % 5 == 4
    carry = estimate(pairs.loc[~pairs.test], panel).merge(
        panel[["SPX"]], left_on="date", right_index=True
    )
    good = annotate(carry, early).query("quality == 'accepted'")
    frames = []
    for _, row in good.query("21 <= days <= 300").iterrows():
        q = pairs.loc[(pairs.expiry == row.expiry) & (pairs.date == row.date)].copy()
        q["k"] = np.log(q.strike / row.forward)
        for field in ("bid", "ask"):
            q[field] = np.where(q.k >= 0, q["call_" + field], q["put_" + field])
        q["mid"] = (q.ask + q.bid) / 2
        q["width"] = q.ask - q.bid
        q = q[(q.k.abs() <= 0.085) & (q.width <= 0.35 * q.mid) & (q.mid >= 0.5)]
        if (~q.test).sum() < 10:
            continue
        frames.append(
            q.assign(days=row.days, forward=row.forward, discount=row.discount)
        )
    if not frames:
        raise ValueError("No eligible expiry")
    data = pd.concat(frames)
    days = data.days.unique()
    chosen = np.unique(
        [days[abs(days - target).argmin()] for target in (30, 60, 90, 180, 270)]
    )
    if len(chosen) < 3:
        raise ValueError("Need three distinct maturities")
    return data[data.days.isin(chosen)].reset_index(drop=True)


class CalibrationSurface:
    """Freeze the screened grid once for repeated parameter trials."""

    def __init__(self, frame: pd.DataFrame, engine: Fourier):
        if frame.empty or not frame.days.is_monotonic_increasing:
            raise ValueError("Sort nonempty quotes by maturity before pricing")
        days, start = np.unique(frame.days.to_numpy(float), return_index=True)
        self.ends = np.asarray([*start[1:], len(frame)], dtype=np.intc)
        self.years = days / 365
        self.strikes = np.ascontiguousarray(frame.k.to_numpy(dtype=float, copy=True))
        self.engine = engine
        forward, discount = (
            frame.forward.to_numpy(float),
            frame.discount.to_numpy(float),
        )
        first = np.repeat(start, self.ends - start)
        for values in (forward, discount):
            if not (
                np.isfinite(values).all()
                and (values > 0).all()
                and np.array_equal(values, values[first])
            ):
                raise ValueError(
                    "Require one positive forward and discount per maturity"
                )
        self.scales = forward[start] * discount[start]

    def __call__(self, parameters):
        p = np.ascontiguousarray(parameters, dtype=float)
        prices = np.empty_like(self.strikes)
        engine = self.engine
        if (
            p.shape != (5,)
            or len(engine.u) != len(engine.w)
            or engine.batch(
                p,
                len(self.ends),
                self.ends,
                self.years,
                self.scales,
                len(prices),
                self.strikes,
                len(engine.u),
                engine.u,
                engine.w,
                prices,
            )
        ):
            raise ValueError("Invalid Fourier surface")
        return prices


def predict(frame, engine):
    return CalibrationSurface(frame, engine)


def independent(frame, p, *, adaptive=False, exp_sinh=None):
    v0, kappa, theta, xi, rho = map(float, p)
    today = ql.Settings.instance().evaluationDate
    zero = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.0, ql.Actual365Fixed()))
    values = []
    for days, g in frame.groupby("days", sort=False):
        f = float(g.forward.iloc[0])
        process = ql.HestonProcess(
            zero, zero, ql.QuoteHandle(ql.SimpleQuote(f)), v0, kappa, theta, xi, rho
        )
        settings = (1e-10, 10000) if adaptive else (192,)
        if exp_sinh is not None:
            settings = (
                ql.AnalyticHestonEngine.OptimalCV,
                ql.FourierIntegration.expSinh(exp_sinh),
                1e-12,
            )
        engine = ql.AnalyticHestonEngine(ql.HestonModel(process), *settings)
        for row in g.itertuples():
            option = ql.VanillaOption(
                ql.PlainVanillaPayoff(
                    ql.Option.Call if row.k >= 0 else ql.Option.Put, float(row.strike)
                ),
                ql.EuropeanExercise(today + int(days)),
            )
            option.setPricingEngine(engine)
            values.append(row.discount * option.NPV())
    return np.array(values)


def verify_prices(values, refined, reference):
    """Reject either discrepancy above one thousandth of an index point."""
    gap = np.max(np.abs(reference - values))
    change = np.max(np.abs(refined - values))
    if not np.isfinite([gap, change]).all() or max(gap, change) > 1e-3:
        raise ValueError(f"Repricing gap {gap}, refinement {change}")
    return gap, change


def certify(data, p, values, audit):
    """Hold fitted parameters fixed. Keep each attempted integration error."""
    original = independent(data, p)
    audit["legacy_gap"] = float(np.max(abs(values - original)))
    audit.update(reference_method="adaptive", reference_refinement=None)
    try:
        check = independent(data, p, adaptive=True)
    except RuntimeError as exc:
        if "max number of iterations reached" not in str(exc).lower():
            raise
        # Price the entire unchanged panel with a separate QuantLib integration rule.
        coarse = independent(data, p, exp_sinh=1e-9)
        check = independent(data, p, exp_sinh=1e-11)
        movement = float(np.max(np.abs(check - coarse)))
        audit.update(reference_method="exp_sinh_1e-11", reference_refinement=movement)
        if not np.isfinite(movement) or movement > 1e-4:
            raise ValueError(f"Unstable QuantLib fallback: {movement}") from exc
    audit["reference_change"] = float(np.max(abs(check - original)))
    for order in (288, 384, 576, 768, 1024):
        refined = predict(data, Fourier(order))(p)
        audit.update(
            order=order,
            max_reprice=float(np.max(abs(check - refined))),
            refinement=float(np.max(abs(values - refined))),
        )
        audit[f"gap_{order}"] = audit["max_reprice"]
        audit[f"change_{order}"] = audit["refinement"]
        try:
            gap, change = verify_prices(refined, values, check)
        except ValueError:
            if order == 1024:
                raise
            values = refined
        else:
            return check, gap, change


def checked_fits(data, engine, date, log):
    """An auxiliary failure cannot veto a validated primary fit."""
    primary = None
    for objective, floor in [
        ("points", -0.98),
        ("spread", -0.98),
        ("points", -0.95),
        ("points", -0.995),
    ]:
        if floor != -0.98 and date != "2022-12-19":
            continue
        entry = {
            "date": date,
            "objective": objective,
            "rho_floor": floor,
            "status": "failed",
        }
        log.append(entry)
        lower = BOUNDS[0].copy()
        lower[-1] = floor
        try:
            attempts = list(
                calibrate(
                    data,
                    engine,
                    objectives=(objective,),
                    bounds=(lower, BOUNDS[1]),
                    audit=entry,
                )
            )
            selected = next(r for r in attempts if r["selected"])
        except (
            ValueError,
            RuntimeError,
            FloatingPointError,
            np.linalg.LinAlgError,
        ) as exc:
            entry["reason"] = str(exc)
            continue
        entry.update(status="accepted", test_mae=selected["test_mae"])
        entry.update(
            {k: v for k, v in selected.items() if k.startswith(("train_", "test_"))}
        )
        if objective == "points" and floor == -0.98:
            primary = selected
    if primary is None:
        raise ValueError("Primary fit failed, see objectives.csv")
    return primary


def calibrate(
    data, engine, *, objectives=("spread", "points"), bounds=BOUNDS, audit=None
):
    if not data.test.any():
        raise ValueError("No eligible holdout")
    train = data.loc[~data.test]
    model = predict(train, engine)
    full = predict(data, engine)
    for objective in objectives:
        scale = (
            np.maximum(train.width.to_numpy(), 0.5) if objective == "spread" else 1.0
        )
        target = train.mid.to_numpy()

        def residual(p, target=target, scale=scale):
            return (model(p) - target) / scale

        attempts = []
        for start in STARTS:
            attempts.append(
                least_squares(
                    residual, start, bounds=bounds, x_scale="jac", max_nfev=250
                )
            )
        if not any(r.success for r in attempts):
            raise RuntimeError(f"No converged fit for {objective}")
        best = min((r for r in attempts if r.success), key=lambda r: r.cost)
        p = best.x
        values = full(p)
        if audit is None:
            check = independent(data, p)
            gap, refinement = verify_prices(
                values, predict(data, Fourier(288))(p), check
            )
        else:
            audit.update(
                dict(zip(NAMES, p, strict=True)),
                cost=best.cost,
                converged=sum(bool(r.success) for r in attempts),
                evaluations=sum(r.nfev for r in attempts),
                active="|".join(
                    name
                    for name, flag in zip(NAMES, best.active_mask, strict=True)
                    if flag
                ),
                feller_ratio=2 * p[1] * p[2] / p[3] ** 2,
                start=next(i for i, r in enumerate(attempts) if r is best),
                boundary=bool(np.any(best.active_mask)),
                condition=np.linalg.cond(best.jac * p),
            )
            check, gap, refinement = certify(data, p, values, audit)
        scores = {}
        for label, mask in [("train", ~data.test), ("test", data.test)]:
            err = check[mask] - data.mid[mask]
            scores[label + "_n"] = len(err)
            scores[label + "_mae"] = err.abs().mean()
            scores[label + "_rmse"] = np.sqrt((err**2).mean())
            scores[label + "_inside"] = (
                (check[mask] >= data.bid[mask]) & (check[mask] <= data.ask[mask])
            ).mean()
        for i, r in enumerate(attempts):
            yield {
                "objective": objective,
                "start": i,
                "success": r.success,
                "selected": r is best,
                "cost": r.cost,
                "boundary": bool(np.any(r.active_mask)),
                "condition": np.linalg.cond(r.jac * np.asarray(r.x)),
                **dict(zip(NAMES, r.x, strict=True)),
                **(
                    {"max_reprice": gap, "refinement": refinement, **scores}
                    if r is best
                    else {}
                ),
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--options", type=Path, required=True)
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    mode = "pilot" if args.pilot else "snapshots"
    out = Path("scratch") / ("calibration-" + mode)
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "run.json"
    marker.unlink(missing_ok=True)
    panel = pd.read_csv(args.panel, index_col="date", parse_dates=["date"])
    archive = Archive(args.options)
    engine = Fourier()
    early = xc.get_calendar("XNYS").early_closes
    records = []
    previous_file = None
    for date in PILOT if args.pilot else DATES:
        name = "spx_eod_" + date[:7].replace("-", "") + ".txt"
        if name != previous_file:
            _, pairs = archive.inspect(name)
            previous_file = name
        data = select(pairs[pairs.date == date], panel, early)
        print(date, len(data), flush=True)
        for record in calibrate(data, engine):
            records.append(
                {
                    "date": date,
                    "vix": panel.loc[date, "VIX"],
                    "expiries": data.days.nunique(),
                    **record,
                }
            )
    fits = pd.DataFrame(records)
    fits.to_csv(out / "fits.csv", index=False)
    report = {
        "mode": mode,
        "panel_sha256": digest(args.panel),
        "manifest": digest(Path("config/optionsdx.csv")),
        "attempts": len(fits),
        "failed": int((~fits.success).sum()),
        "max_reprice": float(fits.max_reprice.max()),
    }
    marker.write_text(json.dumps(report, indent=2) + "\n")
    print(
        fits.loc[
            fits.selected,
            [
                "date",
                "vix",
                "objective",
                "test_n",
                "test_mae",
                "test_inside",
                "condition",
            ],
        ].to_string(index=False)
    )
    print(marker.read_text())


if __name__ == "__main__":
    main()

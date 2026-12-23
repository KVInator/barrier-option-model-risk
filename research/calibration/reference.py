"""Independent QuantLib vanilla checks on the forward and ACT/365 clock."""

import numpy as np
import QuantLib as ql


def independent(frame, p, *, adaptive=False, exp_sinh=None):
    """Return discounted OTM prices in input order, even for interleaved expiries."""
    v0, kappa, theta, xi, rho = map(float, p)
    today = ql.Settings.instance().evaluationDate
    zero = ql.YieldTermStructureHandle(ql.FlatForward(today, 0.0, ql.Actual365Fixed()))
    if frame.days.isna().any():
        raise ValueError("Missing reference maturity")
    values = np.empty(len(frame))
    for days, positions in frame.groupby("days", sort=False).indices.items():
        g = frame.iloc[positions]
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
        for position, row in zip(positions, g.itertuples(), strict=True):
            option = ql.VanillaOption(
                ql.PlainVanillaPayoff(
                    ql.Option.Call if row.k >= 0 else ql.Option.Put, float(row.strike)
                ),
                ql.EuropeanExercise(today + int(days)),
            )
            option.setPricingEngine(engine)
            values[position] = row.discount * option.NPV()
    return values


def implied(row, price):
    kind = ql.Option.Call if row.k >= 0 else ql.Option.Put
    try:
        return ql.blackFormulaImpliedStdDev(
            kind,
            float(row.strike),
            float(row.forward),
            float(price),
            float(row.discount),
            0.0,
            ql.nullDouble(),
            1e-12,
            200,
        ) / np.sqrt(row.days / 365)
    except RuntimeError:
        return np.nan

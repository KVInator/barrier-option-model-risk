"""Paired risk comparisons and independent finite-bump controls."""

import numpy as np
import pandas as pd
import QuantLib as ql

from research.calibration.calibrate import Fourier
from research.pricing.reference import Case, quadrature
from research.risk.stencils import Plan

KEY = ["date", "schedule", "distance", "right", "side", "leg", "metric", "bump"]
GREEKS = [
    "delta",
    "gamma",
    "barrier",
    "moving",
    "vega",
    "volga",
    "vanna",
    "rate",
    "theta_day",
    "rho",
    "xi",
    "kappa",
    "theta",
    "initial",
]


def control(job):
    from research.risk.historical_risk import inputs

    date, schedule, cache, p, *_ = job
    r, models = inputs(date, schedule, cache, p)
    strike = 100 * r.strike / r.spot
    output = []
    for model, base in models.items():
        plan = Plan(base)
        plan.greeks(True)
        for order in [128, 192] if model == "BS" else [768, 1024]:
            values = []
            if model == "Heston":
                engine = Fourier(order)
            for n in plan.nodes:
                if model == "BS":
                    case = Case(
                        n.spot,
                        strike,
                        95 * n.scale + n.shift,
                        105 * n.scale + n.shift,
                        n.rate,
                        n.carry,
                        np.sqrt(n.initial),
                        n.years * 365,
                    )
                    forward = n.spot * np.exp((n.rate - n.carry) * n.years)
                    plain = {
                        (right, side, "vanilla"): ql.blackFormula(
                            kind,
                            strike,
                            forward,
                            np.sqrt(n.initial * n.years),
                            np.exp(-n.rate * n.years),
                        )
                        for right, kind in [
                            ("call", ql.Option.Call),
                            ("put", ql.Option.Put),
                        ]
                        for side in ["up", "down"]
                    }
                    prices = quadrature(case, r.obs, order, plain)
                else:
                    f = n.spot * np.exp((n.rate - n.carry) * n.years)
                    df = np.exp(-n.rate * n.years)
                    otm = (
                        df
                        * f
                        * engine.price(
                            [n.initial, n.kappa, n.theta, n.xi, n.rho],
                            n.years,
                            [np.log(strike / f)],
                        )[0]
                    )
                    prices = {
                        (right, side, "vanilla"): otm + df * max(0, sign * (f - strike))
                        for side in ["up", "down"]
                        for right, sign in [("call", 1), ("put", -1)]
                    }
                values.append(prices)
            for i, ((metric, bump), weights) in enumerate(plan.rows.items()):
                for right, side, leg in values[0]:
                    if model == "BS" and leg == "vanilla":
                        continue
                    v = sum(w * values[j][right, side, leg] for j, w in weights.items())
                    output.append(
                        [
                            date,
                            schedule,
                            5,
                            right,
                            side,
                            leg,
                            metric,
                            bump,
                            model,
                            order,
                            v,
                        ]
                    )
    table = pd.DataFrame(output, columns=KEY + ["model", "order", "reference"])
    return (
        table.groupby(KEY + ["model"])
        .reference.agg(reference="last", coarse="first")
        .reset_index()
    )


def validate(x, jobs):
    refs = pd.concat([control(j) for j in jobs if j[4] == "base" and j[-1]])
    subset = x.query("distance==5 and schedule=='daily' and date in @refs.date").copy()
    h = subset.query("model=='Heston'").assign(leg="vanilla")
    # Sum marginal SEs as an upper bound, since the two legs share paths.
    h = (
        h.groupby(KEY + ["model", "run"])
        .agg(value=("value", "sum"), se=("se", "sum"), support=("support", "sum"))
        .reset_index()
    )
    both = pd.concat([h, subset[subset.model == "BS"]])
    check = both.merge(refs, on=KEY + ["model"], validate="many_to_one")
    if len(check) != 3 * len(refs):
        raise ValueError("Missing controls")
    check["error"] = check.value - check.reference
    check["refinement"] = (check.reference - check.coarse).abs()
    check["ratio"] = check.error / check.se.where(
        (check.se > 0) & (check.support >= 30)
    )
    return check


def skipped_shocks(base):
    requested = {
        "correlation": [-0.1, -0.05, 0.05, 0.1],
        "vol": [-0.05, -0.02, -0.01, 0.01, 0.02, 0.05],
    }
    missing = []
    for (date, schedule, model), g in base.groupby(["date", "schedule", "model"]):
        for name, levels in requested.items():
            if name == "correlation" and model == "BS":
                continue
            for level in levels:
                n = ((g.metric == name) & (g.bump == level)).sum()
                if n == 0:
                    missing.append((date, schedule, model, name, level))
                elif n != 24:
                    raise ValueError("Incomplete stress grid")
    return pd.DataFrame(
        missing, columns=["date", "schedule", "model", "metric", "bump"]
    )


def report(x, jobs):
    if x.duplicated(KEY + ["model", "run"]).any():
        raise ValueError("Duplicate estimate")
    base = x[x.run == "base"].copy()
    b = base[base.model == "BS"]
    h = base[base.model == "Heston"]
    fields = KEY + ["value", "se", "half95"]
    pair = b[fields].merge(
        h[fields], on=KEY, suffixes=("_bs", "_h"), validate="one_to_one"
    )
    if len(pair[pair.metric != "vol"]) != len(b[b.metric != "vol"]):
        raise ValueError("Missing comparator")
    pair["difference"] = pair.value_h - pair.value_bs
    pair["half95"] = 1.95996398454 * np.hypot(pair.se_h, pair.se_bs).where(
        pair.half95_h.notna() & pair.half95_bs.notna()
    )
    pair["outside"] = (pair.difference.abs() > pair.half95).where(pair.half95.notna())
    summary = (
        pair.assign(magnitude=pair.difference.abs())
        .groupby(["schedule", "metric", "bump", "distance"])
        .agg(
            n=("difference", "size"),
            signed=("difference", "mean"),
            mean_abs=("magnitude", "mean"),
            reported=("half95", "count"),
            outside=("outside", "sum"),
        )
        .reset_index()
    )
    stress = base[~base.metric.isin(GREEKS + ["price"])].copy()
    stress["usd"] = stress.value * 100000
    stress["usd_half95"] = stress.half95 * 100000
    stress["breach"] = (
        stress.metric.isin(["joint", "spot", "skew_stress"])
        & (stress.bump.abs() >= stress.distance)
        & ((stress.bump > 0) == (stress.side == "up"))
    )
    common = pair[pair.metric.isin(["price", "vol", "joint", "spot", "rates", "level"])]
    changes = common[common.metric != "price"].merge(
        common[common.metric == "price"][KEY[:-2] + ["difference"]],
        on=KEY[:-2],
        suffixes=("", "_base"),
        validate="many_to_one",
    )
    changes["after"] = (changes.difference + changes.difference_base).abs()
    changes["before"] = changes.difference_base.abs()
    reversal = (
        changes.groupby(["date", "schedule", "metric", "bump", "distance"])[
            ["before", "after"]
        ]
        .mean()
        .unstack()
    )
    reversal = (
        reversal.xs(5, level=1, axis=1) - reversal.xs(10, level=1, axis=1)
    ).reset_index()
    reversal["flip"] = reversal.before * reversal.after < 0
    conv = x[x.run != "base"].merge(
        base[KEY + ["model", "value", "se", "half95"]],
        on=KEY + ["model"],
        suffixes=("", "_base"),
        validate="many_to_one",
    )
    conv["move"] = conv.value - conv.value_base
    conv["half_move"] = np.hypot(conv.half95, conv.half95_base)
    keys = KEY + ["model"]
    refined = x[x.run == "fine"].merge(
        x[x.run == "repeat"],
        on=keys,
        suffixes=("_fine", "_repeat"),
        validate="one_to_one",
    )
    refined["move"] = refined.value_fine - refined.value_repeat
    refined["half_move"] = np.hypot(refined.half95_fine, refined.half95_repeat)
    refined["unresolved"] = refined.half_move.isna() | (
        refined.move.abs() > refined.half_move
    )
    return {
        "skipped": skipped_shocks(base),
        "grid": refined,
        "comparisons": pair,
        "summary": summary,
        "stress": stress,
        "reversals": reversal,
        "controls": validate(x, jobs),
        "convergence": conv,
    }

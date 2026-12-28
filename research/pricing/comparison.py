"""Independent prices and sampling uncertainty for the discrete barrier study."""

import numpy as np
import pandas as pd
import QuantLib as ql

from research.calibration.calibrate import NAMES
from research.calibration.reference import independent
from research.native import half_widths
from research.pricing.reference import Case, analytical, quadrature

KEY = ["date", "obs", "distance", "right", "side", "leg"]
CHECK_PATHS = 32768


def matched(row):
    """Fit a flat volatility to the same model's ATM vanilla value."""
    discount = np.exp(-row.rate * 30 / 365)
    forward = 100 / discount
    frame = pd.DataFrame(
        [
            {
                "strike": 100,
                "forward": forward,
                "discount": discount,
                "k": np.log(discount),
                "days": 30,
            }
        ]
    )
    price = independent(frame, row[NAMES].to_numpy(float), adaptive=True)[0]
    right = ql.Option.Put if discount < 1 else ql.Option.Call
    std = ql.blackFormulaImpliedStdDev(
        right,
        100.0,
        forward,
        float(price),
        float(discount),
        0.0,
        ql.nullDouble(),
        1e-12,
        200,
    )
    return std / np.sqrt(30 / 365)


def reference(date, row):
    vol = matched(row)
    for distance in (3, 5, 10):
        case = Case(100, 100, 100 - distance, 100 + distance, row.rate, 0, vol, 30)
        plain = analytical(case)
        for obs in (1, 7, 21):
            fine = quadrature(case, obs, 256, plain)
            coarse = quadrature(case, obs, 128, plain)
            for (right, side, leg), value in fine.items():
                if leg == "vanilla":
                    continue
                yield dict(
                    zip(KEY, [date, obs, distance, right, side, leg], strict=True),
                    atm_vol=vol,
                    bs=value,
                    bs_change=abs(value - coarse[right, side, leg]),
                    vanilla_ref=plain[right, side, "vanilla"],
                )


def crosscheck(row, seed):
    """A second implementation and RNG on the same 21-step QE-M grid."""
    today = ql.Settings.instance().evaluationDate

    def flat(r):
        return ql.YieldTermStructureHandle(
            ql.FlatForward(today, float(r), ql.Actual365Fixed())
        )

    process = ql.HestonProcess(
        flat(row.rate),
        flat(0),
        ql.QuoteHandle(ql.SimpleQuote(100.0)),
        *row[NAMES].to_numpy(float),
        ql.HestonProcess.QuadraticExponentialMartingale,
    )
    normal = ql.GaussianRandomSequenceGenerator(
        ql.UniformRandomSequenceGenerator(42, ql.UniformRandomGenerator(seed))
    )
    generator = ql.GaussianMultiPathGenerator(
        process, ql.TimeGrid(30 / 365, 21), normal, False
    )
    paths = np.empty((CHECK_PATHS, 22))
    for i in range(CHECK_PATHS):
        sample = generator.next()
        paths[i] = list(sample.value()[0])
    for right, sign in (("call", 1), ("put", -1)):
        pv = np.exp(-row.rate * 30 / 365) * np.maximum(sign * (paths[:, -1] - 100), 0.0)
        for side, hit in (
            ("down", paths.min(axis=1) <= 95),
            ("up", paths.max(axis=1) >= 105),
        ):
            for leg, active in (("in", hit), ("out", ~hit)):
                y = pv * active
                yield {
                    "date": row.date,
                    "right": right,
                    "side": side,
                    "leg": leg,
                    "ql_seed": seed,
                    "ql_price": y.mean(),
                    "ql_se": y.std(ddof=1) / np.sqrt(len(y)),
                    "ql_positive": np.count_nonzero(y),
                }


def estimates(data):
    half = half_widths(data.se, data.positive, 1.96)
    return data.assign(lower=data.mc - half, upper=data.mc + half)


def terminal_prices(row, spacing):
    """Use call and put strike derivatives for terminal-only activation."""
    discount = np.exp(-row.rate * 30 / 365)
    forward = 100 / discount
    strikes = np.array(
        [95 - spacing, 95, 95 + spacing, 105 - spacing, 105, 105 + spacing]
    )
    frame = pd.DataFrame(
        {
            "strike": strikes,
            "days": 30,
            "forward": forward,
            "discount": discount,
            "k": np.log(strikes / forward),
        }
    )
    puts_left, put, puts_right, calls_left, call, calls_right = independent(
        frame, row[NAMES].to_numpy(float), adaptive=True
    )
    return {
        "down": put + 5 * (puts_right - puts_left) / (2 * spacing),
        "up": call + 5 * (calls_left - calls_right) / (2 * spacing),
    }


def terminal_check(prices, dates):
    table = prices.query("distance==5 and obs==1").copy()
    for _, row in dates.iterrows():
        for spacing, column in ((0.01, "coarse"), (0.005, "reference")):
            active = terminal_prices(row, spacing)
            for index, option in table[table.date == row.date].iterrows():
                possible = (option.right == "call") == (option.side == "up")
                knock_in = active[option.side] if possible else 0.0
                table.loc[index, column] = (
                    knock_in if option.leg == "in" else option.vanilla_ref - knock_in
                )
    table["change"] = (table.reference - table.coarse).abs()
    table["error"] = table.mc - table.reference
    table["z"] = table.error / table.se.where(table.lower.notna())
    if not np.isfinite(table.reference).all() or table.change.max() > 1e-4:
        raise ValueError("Unstable terminal digital")
    return table[
        [
            "date",
            "right",
            "side",
            "leg",
            "mc",
            "se",
            "reference",
            "error",
            "change",
            "z",
        ]
    ]


def report(raw, out, paths):
    base = raw.query("objective=='points' and scheme=='qem' and steps==336 and bump==0")
    dates = base.drop_duplicates("date")
    bs = pd.DataFrame(
        item for _, row in dates.iterrows() for item in reference(row.date, row)
    )
    prices = estimates(base).merge(bs, on=KEY, validate="one_to_one")
    if (
        len(prices) != len(base)
        or not np.isfinite(prices.bs_change).all()
        or prices.bs_change.max() > 1e-8
    ):
        raise ValueError("Discrete reference failed")
    prices["model_gap"] = prices.mc - prices.bs
    prices["hit_rate"] = prices.hits / paths
    prices["vanilla_error"] = prices.vanilla - prices.vanilla_ref
    prices["loss_half_width"] = (1.96 * prices.loss_se).where(
        prices.loss_positive >= 30
    )
    prices[
        KEY
        + [
            "atm_vol",
            "mc",
            "se",
            "lower",
            "upper",
            "positive",
            "bs",
            "bs_change",
            "model_gap",
            "hit_rate",
            "loss",
            "loss_half_width",
            "vanilla_error",
            "vanilla_se",
        ]
    ].to_csv(out / "prices.csv", index=False)
    terminal_check(prices, dates).to_csv(out / "terminal.csv", index=False)
    runs = raw.drop_duplicates("seed")
    runs[
        [
            "date",
            "objective",
            "scheme",
            "bump",
            "steps",
            "seed",
            "rate",
            *NAMES,
            "negative",
            "zero",
            "parity",
        ]
    ].to_csv(out / "runs.csv", index=False)
    main = raw.query("distance==5 and obs==21")
    fine = prices.query("distance==5 and obs==21")
    compare = main.merge(
        fine[KEY + ["mc", "se", "positive"]],
        on=KEY,
        suffixes=("", "_base"),
        validate="many_to_one",
    )
    compare = compare.query(
        "objective!='points' or scheme!='qem' or steps!=336 or bump!=0"
    ).copy()
    compare["delta"] = compare.mc - compare.mc_base
    half = 1.96 * np.hypot(compare.se, compare.se_base)
    compare["half_width"] = half.where(
        (compare.positive >= 30)
        & (compare.positive_base >= 30)
        & (compare.se > 0)
        & (compare.se_base > 0)
    )
    compare[
        [
            "seed",
            "date",
            "right",
            "side",
            "leg",
            "scheme",
            "steps",
            "objective",
            "bump",
            "mc",
            "se",
            "delta",
            "half_width",
        ]
    ].to_csv(out / "contrasts.csv", index=False)
    other = pd.DataFrame(
        item
        for i, (_, row) in enumerate(dates.iterrows())
        for item in crosscheck(row, 900000 + i)
    )
    keys = ["date", "right", "side", "leg"]
    coarse = main.query("scheme=='qem' and steps==21")
    check = other.merge(
        coarse[keys + ["mc", "se", "positive"]], on=keys, validate="one_to_one"
    )
    if len(check) != 40:
        raise ValueError("Incomplete QuantLib check")
    check["z"] = ((check.mc - check.ql_price) / np.hypot(check.se, check.ql_se)).where(
        (check.positive >= 30) & (check.ql_positive >= 30)
    )
    check.to_csv(out / "independent.csv", index=False)

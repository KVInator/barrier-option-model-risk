"""Test separate space, time and domain errors on 30-day knockout prices."""

import subprocess
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import QuantLib as ql

from research import BUILD
from research.calibration.calibrate import NAMES
from research.data.sessions import DATES
from research.pricing.reference import Case, analytical, quadrature
from research.validation.replicas import ROOT, cases

# Log distance in cells, variance intervals, time steps, log half-width, variance cap
MESHES = {
    "coarse": (10, 32, 168, 0.55, 1.0),
    "medium": (20, 64, 336, 0.55, 1.0),
    "fine": (30, 96, 672, 0.55, 1.0),
    "time": (30, 96, 336, 0.55, 1.0),
    "space": (20, 64, 672, 0.55, 1.0),
    "domain": (30, 120, 672, 0.75, 1.5625),
}
CONTROL = (0.04, 2, 0.04, 0, 0)


def solve(rate, params, obs, mesh):
    result = subprocess.check_output(
        [BUILD / "pde", *map(str, (rate, *params, obs, *mesh))],
        text=True,
        stderr=subprocess.PIPE,
    )
    return {
        (side, right): float(val)
        for side, right, val in (s.split(",") for s in result.splitlines())
    }


def continuous(rate, params, scale):
    today = ql.Settings.instance().evaluationDate

    def flat(r):
        return ql.YieldTermStructureHandle(
            ql.FlatForward(today, r, ql.Actual365Fixed())
        )

    process = ql.HestonProcess(
        flat(rate), flat(0.0), ql.QuoteHandle(ql.SimpleQuote(100)), *params
    )
    engine = ql.FdHestonBarrierEngine(
        ql.HestonModel(process), 100 * scale, 120 * scale, 50 * scale, 2
    )
    values = {}
    for side, barrier, kind in [
        ("down", 95, ql.Barrier.DownOut),
        ("up", 105, ql.Barrier.UpOut),
    ]:
        for right, option in [("call", ql.Option.Call), ("put", ql.Option.Put)]:
            contract = ql.BarrierOption(
                kind,
                barrier,
                0,
                ql.PlainVanillaPayoff(option, 100),
                ql.EuropeanExercise(today + 30),
            )
            contract.setPricingEngine(engine)
            values[side, right] = contract.NPV()
    return values


def experiment(date, rate, params, obs):
    with ThreadPoolExecutor(3) as pool:
        values = dict(
            zip(
                MESHES,
                pool.map(lambda mesh: solve(rate, params, obs, mesh), MESHES.values()),
                strict=True,
            )
        )
    if date == "constant":
        c = Case(100, 100, 95, 105, rate, 0, 0.2, 30)
        plain = analytical(c)
        bench = quadrature(c, obs, 256, plain) if obs else plain
        values["reference"] = {(s, r): bench[r, s, "out"] for s, r in values["fine"]}
    elif not obs:
        values["ql_coarse"] = continuous(rate, params, 1)
        values["reference"] = continuous(rate, params, 2)
    for side, right in values["fine"]:
        row = {key: v[side, right] for key, v in values.items()}
        change = max(
            abs(row[k] - row["fine"]) for k in ("medium", "time", "space", "domain")
        )
        yield dict(date=date, obs=obs, side=side, right=right, change=change, **row)


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    rows = []
    scenarios = [("constant", 0.03, CONTROL)] + [
        (date, r.rate, r[NAMES].values)
        for date, r in cases().loc[[DATES[1], DATES[3]]].iterrows()
    ]
    for date, rate, params in scenarios:
        for obs in (21, 0):
            rows.extend(experiment(date, rate, params, obs))
            print(date, obs, flush=True)
    frame = pd.DataFrame(rows)
    control = frame[frame.date == "constant"]
    if (control.fine - control.reference).abs().max() > 0.005:
        raise ValueError("PDE constant-volatility controls failed")
    frame["stable"] = frame.change.le(0.01) & frame.fine.ge(0)
    continuous_rows = frame.obs.eq(0) & frame.date.ne("constant")
    frame.loc[continuous_rows, "stable"] &= (
        (frame.fine - frame.reference).abs() <= 0.01
    ) & ((frame.ql_coarse - frame.reference).abs() <= 0.01)
    frame.to_csv(ROOT / "mesh.csv", index=False)


if __name__ == "__main__":
    main()

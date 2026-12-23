"""Validate C++ Heston vanilla estimators against QuantLib Fourier prices."""

import argparse
import json
import subprocess
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd
import QuantLib as ql

from research import BUILD
from research.data.market import digest
from research.data.sessions import DATES
from research.pricing.benchmark import snapshot

STRIKES = (95, 100, 105)
PATHS = 131072
PROFILES = {"regular": (2.0, 0.04, 0.3, -0.7), "stress": (1.0, 0.04, 0.9, -0.7)}


def reference(case, params, order):
    kappa, theta, xi, rho = params
    today = ql.Date(2, 1, 2024)
    previous = ql.Settings.instance().evaluationDate
    ql.Settings.instance().evaluationDate = today
    try:

        def flat(rate):
            return ql.YieldTermStructureHandle(
                ql.FlatForward(today, rate, ql.Actual365Fixed())
            )

        process = ql.HestonProcess(
            flat(case.rate),
            flat(case.dividend),
            ql.QuoteHandle(ql.SimpleQuote(case.spot)),
            case.vol**2,
            kappa,
            theta,
            xi,
            rho,
        )
        engine = ql.AnalyticHestonEngine(ql.HestonModel(process), order)
        prices = []
        for strike in STRIKES:
            for right in (ql.Option.Call, ql.Option.Put):
                option = ql.VanillaOption(
                    ql.PlainVanillaPayoff(right, strike),
                    ql.EuropeanExercise(today + case.days),
                )
                option.setPricingEngine(engine)
                prices.append(option.NPV())
        return np.array(prices)
    finally:
        ql.Settings.instance().evaluationDate = previous


def run(binary, case, params, scheme, steps, paths, seed):
    args = [
        scheme,
        case.spot,
        case.rate,
        case.dividend,
        case.years,
        case.vol**2,
        *params,
        steps,
        paths,
        seed,
        *STRIKES,
    ]
    output = subprocess.check_output(
        [str(binary.resolve()), *map(str, args)], text=True
    )
    frame = pd.read_csv(StringIO(output), float_precision="round_trip")
    if list(zip(frame.strike, frame.right, strict=True)) != [
        (k, r) for k in STRIKES for r in ("call", "put")
    ]:
        raise ValueError("Unexpected Heston output order")
    if not np.isfinite(frame.drop(columns="right")).all().all():
        raise ValueError("Nonfinite simulation")
    return frame


def study(panel, binary):
    for i, date in enumerate(DATES):
        case = snapshot(panel.loc[date])
        for j, (profile, params) in enumerate(PROFILES.items()):
            ref = reference(case, params, 192)
            change = abs(ref - reference(case, params, 128))
            if not np.isfinite(change).all() or change.max() > 1e-6:
                raise ValueError(f"Unstable reference {date} {profile} {change.max()}")
            for steps in (1, 8, 64):
                for k, scheme in enumerate(("fte", "qem")):
                    seed = 600000 + i * 10000 + j * 1000 + steps * 2 + k
                    df = run(binary, case, params, scheme, steps, PATHS, seed)
                    kappa, theta, xi, rho = params
                    df = df.assign(
                        date=date,
                        profile=profile,
                        scheme=scheme,
                        steps=steps,
                        seed=seed,
                        rate=case.rate,
                        v0=case.vol**2,
                        kappa=kappa,
                        theta=theta,
                        xi=xi,
                        rho=rho,
                        reference=ref,
                        refinement=change,
                        error=df.mc - ref,
                        spot_error=df.discounted_spot
                        - case.spot * np.exp(-case.dividend * case.years),
                        variance_error=df.terminal_v
                        - (theta + (case.vol**2 - theta) * np.exp(-kappa * case.years)),
                    )
                    half = (1.96 * df.se).where((df.positive >= 30) & (df.se > 0))
                    yield df.assign(lower=df.mc - half, upper=df.mc + half)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    args = parser.parse_args()
    out = Path("scratch/heston")
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "run.json"
    marker.unlink(missing_ok=True)
    data = pd.concat(
        study(pd.read_csv(args.panel, index_col="date"), BUILD / "heston"),
        ignore_index=True,
    )
    data.to_csv(out / "vanilla.csv", index=False)
    report = {
        "panel_sha256": digest(args.panel),
        "paths": PATHS,
        "runs": data.seed.nunique(),
        "quantlib": ql.__version__,
        "max_refinement": float(data.refinement.max()),
        "reported": int(data.lower.count()),
        "covered": int(data.reference.between(data.lower, data.upper).sum()),
    }
    marker.write_text(json.dumps(report, indent=2) + "\n")
    print(marker.read_text())


if __name__ == "__main__":
    main()

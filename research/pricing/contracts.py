"""Reconstruct listed vanilla inputs and attach hypothetical single barriers."""

import argparse
import json
import subprocess
from dataclasses import replace
from io import StringIO
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

from research.calibration.calibrate import NAMES, PILOT, Fourier, checked_fits, select
from research.calibration.validation import implied
from research.data.chains import Archive
from research.data.market import digest
from research.data.sessions import dates
from research.pricing.benchmark import DATES
from research.pricing.reference import Case, analytical, quadrature


def targets(data, detail):
    chosen = set()
    for target in (30, 60, 90) if detail else (30,):
        days = min(data.days.unique(), key=lambda d: (abs(d - target), d))
        if abs(days - target) > 16:
            continue
        block = data[data.days == days]
        for pct in (95, 100, 105) if detail else (100,):
            distance = abs(block.strike / block.spot - pct / 100)
            idx = distance.idxmin()
            if distance[idx] <= 0.02 + 1e-14 and idx not in chosen:
                chosen.add(idx)
                yield block.loc[idx], target, pct


def nonnegative(raw: float, spot: float, structural: bool) -> float:
    """Allow only cancellation at a small multiple of spot precision."""
    tol = 512 * np.finfo(float).eps * spot
    if not np.isfinite(raw) or raw < -tol or (structural and abs(raw) > tol):
        raise ValueError(f"Barrier bound violation {raw} (tolerance {tol})")
    return 0.0 if structural or raw < 0 else raw


def resolved(c, obs):
    vanilla = analytical(c)
    fine, coarse = (quadrature(c, obs, n, vanilla) for n in (192, 128))
    initial = max(abs(fine[key] - coarse[key]) for key in fine)
    for order in (256, 384, 512):
        change = max(abs(fine[key] - coarse[key]) for key in fine)
        if change <= 1e-5:
            break
        coarse, fine = fine, quadrature(c, obs, order, vanilla)
    final = max(abs(fine[key] - coarse[key]) for key in fine)
    return fine, coarse, initial, final


def contract(
    row, params, obs, seed, *, scheme="qem", paths=16384, minimum=168, matched_iv=None
):
    t = row.days / 365
    r = -np.log(row.discount) / t
    q = r - np.log(row.forward / row.spot) / t
    vol = implied(row, row.mid)
    if not np.isfinite(vol) or vol <= 0:
        raise ValueError("Invalid listed implied volatility")
    steps = obs * int(np.ceil(minimum / obs))
    args = [
        scheme,
        row.spot,
        r,
        q,
        t,
        *params,
        steps,
        paths,
        seed,
        f"--obs={obs}",
        row.strike,
        3,
        5,
        10,
    ]
    raw = subprocess.check_output(["scratch/build/heston", *map(str, args)], text=True)
    sim = pd.read_csv(StringIO(raw))
    if len(sim) != 24 or not sim.parity.eq(0).all():
        raise ValueError("Invalid allocations")
    sim["distance"] = np.rint(100 * abs(sim.level / row.spot - 1)).astype(int)
    for d, chunk in sim.groupby("distance"):
        c = Case(
            row.spot,
            row.strike,
            row.spot * (1 - d / 100),
            row.spot * (1 + d / 100),
            r,
            q,
            vol,
            int(row.days),
        )
        fine, coarse, initial, final = resolved(c, obs)
        if matched_iv is not None:
            matched, _, _, change = resolved(replace(c, vol=matched_iv), obs)
            if change > 1e-5:
                raise ValueError("Unstable matched quadrature")
        for a in chunk.itertuples():
            key = (a.right, a.side, a.leg)
            structural = a.leg == "out" and (
                (a.right == "call" and a.side == "up" and row.strike >= a.level)
                or (a.right == "put" and a.side == "down" and row.strike <= a.level)
            )
            raw_price = fine[key]
            bs = nonnegative(raw_price, row.spot, structural)
            if a.mc < 0 or (structural and a.mc != 0):
                raise ValueError("Invalid simulated payoff")
            if not np.isfinite(bs) or abs(raw_price - coarse[key]) > 1e-5:
                raise ValueError("Unstable market quadrature")
            extra = {}
            if matched_iv is not None:
                extra = {
                    "matched_bs": nonnegative(matched[key], row.spot, structural),
                    "match_change": change,
                    "vanilla": a.vanilla,
                    "vanilla_se": a.vanilla_se,
                    "matched_plain": matched[a.right, a.side, "vanilla"],
                    "zero": a.zero,
                    "negative": a.negative,
                    "hits": a.hits,
                    "parity": a.parity,
                }
            yield {
                **extra,
                "initial_change": initial,
                "final_change": final,
                "days": row.days,
                "strike": row.strike,
                "spot": row.spot,
                "expiry": row.expiry,
                "forward": row.forward,
                "rate": r,
                "yield_rate": q,
                "iv": vol,
                "held_out": row.test,
                "obs": obs,
                "steps": steps,
                "seed": seed,
                "distance": d,
                "right": a.right,
                "side": a.side,
                "leg": a.leg,
                "heston": a.mc,
                "se": a.se,
                "positive": a.positive,
                "bs": bs,
                "gap100": 100 * (a.mc - bs) / row.spot,
                "structural_zero": structural,
                "bs_raw": raw_price,
                "roundoff_adjusted": raw_price != bs,
            }


def sample(panel, pilot):
    if not pilot:
        return dates(panel)
    jan_feb = panel.loc["2019-01":"2019-02"].index.strftime("%Y-%m-%d")
    pool = jan_feb[~jan_feb.isin(PILOT)]
    return sorted(PILOT + pool[np.linspace(0, len(pool) - 1, 20, dtype=int)].tolist())


def summaries(frame, folder):
    """Keep aggregate evidence public and the strike panel local."""
    detail = frame.assign(
        absolute=frame.gap100.abs(),
        sparse=frame.positive.lt(30),
        refined=frame.initial_change.gt(1e-5),
    )
    detail.groupby(["target_days", "target_pct", "schedule", "distance"]).agg(
        rows=("date", "size"),
        dates=("date", "nunique"),
        mean_abs=("absolute", "mean"),
        sparse=("sparse", "sum"),
        zeros=("structural_zero", "sum"),
        refined=("refined", "sum"),
        initial=("initial_change", "max"),
        final=("final_change", "max"),
    ).to_csv(folder / "cells.csv")
    daily = detail.query(
        "target_days==30 and target_pct==100 and schedule=='daily' and distance==5"
    )
    daily.groupby("date").agg(
        mean_abs=("absolute", "mean"),
        max_abs=("absolute", "max"),
        rate=("rate", "first"),
        days=("days", "first"),
        iv=("iv", "first"),
        sparse=("sparse", "sum"),
    ).to_csv(folder / "daily.csv")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--options", type=Path)
    source.add_argument("--extract", type=Path)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--pilot", action="store_true")
    scope.add_argument(
        "--unified",
        action="store_true",
        help="Compare 29 dates with the frozen Mac results",
    )
    scope.add_argument(
        "--replay",
        action="store_true",
        help="Only the two exclusions and the correlation boundary",
    )
    args = parser.parse_args()
    folder = Path("scratch") / ("contracts-pilot" if args.pilot else "contracts")
    if args.replay:
        folder = Path("scratch/contracts-replay")
    if args.unified:
        folder = Path("scratch/contracts-unified")
        folder.with_suffix(".zip").unlink(missing_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    marker = folder / "run.json"
    marker.unlink(missing_ok=True)
    panel = pd.read_csv(args.panel, index_col="date", parse_dates=["date"])
    sessions = sample(panel, args.pilot)
    if not args.pilot:
        expected = pd.read_csv("evidence/contracts/design.csv")
        if sessions != expected.date.tolist():
            raise ValueError("Panel changes the frozen selection of 29 dates")
    indices = {date: i for i, date in enumerate(sessions)}
    if args.replay:
        sessions = ["2017-05-24", "2018-07-06", "2022-12-19"]
    archive = Archive(args.options)
    if args.extract:
        pairs = pd.read_csv(
            args.extract, parse_dates=["date", "expiry"], float_precision="round_trip"
        )
        if set(pairs.date.dt.strftime("%Y-%m-%d")) != set(sessions):
            raise ValueError("Screened extract must cover the entire selected date set")
        quotes = pairs[["call_bid", "call_ask", "put_bid", "put_ask", "spot", "strike"]]
        if (
            not np.isfinite(quotes).all().all()
            or (quotes <= 0).any().any()
            or (pairs.call_bid > pairs.call_ask).any()
            or (pairs.put_bid > pairs.put_ask).any()
            or (pairs.groupby("date").spot.nunique() != 1).any()
            or (pairs.expiry - pairs.date).dt.days.lt(7).any()
            or (pairs.strike / pairs.spot - 1).abs().gt(0.10).any()
            or not np.allclose(
                pairs.lower, pairs.call_bid - pairs.put_ask, atol=1e-10, rtol=0
            )
            or not np.allclose(
                pairs.upper, pairs.call_ask - pairs.put_bid, atol=1e-10, rtol=0
            )
        ):
            raise ValueError("Invalid prices or parity bands in screened extract")
        if pairs.duplicated(["date", "expiry", "strike"]).any():
            raise ValueError("Duplicate strikes in screened extract")
    else:
        required = {
            "spx_eod_" + date[:7].replace("-", "") + ".txt" for date in sessions
        }
        missing = sorted(
            file for file in required if not (args.options / file).is_file()
        )
        if missing:
            raise FileNotFoundError(
                f"Missing {len(missing)} selected months, starting with {missing[0]}"
            )
    early = xc.get_calendar("XNYS", start="2012-01-01", end="2024-01-01").early_closes
    engine = Fourier()
    diagnostics = []
    records = []
    status = []
    month = None
    for date in sessions:
        i = indices[date]
        print(date, flush=True)
        if args.options and date[:7] != month:
            month = date[:7]
            _, pairs = archive.inspect("spx_eod_" + month.replace("-", "") + ".txt")
        report = {"date": date, "vix": panel.loc[date, "VIX"], "status": "accepted"}
        status.append(report)
        try:
            data = select(pairs[pairs.date == date], panel, early)
            fit = checked_fits(data, engine, date, diagnostics)
            pd.DataFrame(diagnostics).to_csv(folder / "objectives.csv", index=False)
            report.update(
                {
                    k: fit[k]
                    for k in NAMES
                    + ["test_mae", "condition", "boundary", "max_reprice"]
                }
            )
            front = data[
                data.days == min(data.days.unique(), key=lambda x: abs(x - 30))
            ]
            wings = [front.loc[(front.k - k).abs().idxmin()] for k in (-0.05, 0.05)]
            report["iv_skew"] = implied(wings[0], wings[0].mid) - implied(
                wings[1], wings[1].mid
            )
            selected = list(targets(data, date in (PILOT if args.pilot else DATES)))
            if not selected:
                raise ValueError("No eligible contract")
        except (ValueError, RuntimeError) as e:
            report["status"] = str(e)
            print(date, e, flush=True)
            continue
        for j, (row, days, pct) in enumerate(selected):
            for k, obs in enumerate([round(row.days / 7), round(row.days * 252 / 365)]):
                seed = 3000000 + i * 100 + j * 2 + k
                for result in contract(row, [fit[n] for n in NAMES], obs, seed):
                    records.append(
                        dict(
                            date=date,
                            target_days=days,
                            target_pct=pct,
                            schedule=("weekly", "daily")[k],
                            **result,
                        )
                    )
    pd.DataFrame(diagnostics).to_csv(folder / "objectives.csv", index=False)
    frame = pd.DataFrame(records)
    pd.DataFrame(status).to_csv(folder / "sessions.csv", index=False)
    if frame.empty:
        raise ValueError("No accepted sessions")
    frame.to_csv(folder / "prices.csv", index=False)
    summaries(frame, folder)
    meta = {
        "panel": digest(args.panel),
        "source": digest(args.extract or Path("config/optionsdx.csv")),
        "pilot": args.pilot,
        "requested": len(status),
        "priced": frame.date.nunique(),
        "rows": len(frame),
        "paths": 16384,
        "adjusted": int(frame.roundoff_adjusted.sum()),
        "largest_adjustment": float((frame.bs_raw - frame.bs).abs().max()),
    }
    if args.unified:
        from research.pricing.baseline import compare

        compare(frame, pd.read_csv(folder / "daily.csv"), meta, folder)
    marker.write_text(json.dumps(meta, indent=2) + "\n")
    if args.unified:
        from zipfile import ZIP_DEFLATED, ZipFile

        with ZipFile(folder.with_suffix(".zip"), "w", ZIP_DEFLATED) as bundle:
            for name in (
                "objectives.csv",
                "sessions.csv",
                "daily.csv",
                "cells.csv",
                "changes.csv",
                "run.json",
            ):
                bundle.write(folder / name, name)
    print(meta)


if __name__ == "__main__":
    main()

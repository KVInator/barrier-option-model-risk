"""Compare independent streams and their pooled estimate on frozen contracts."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from research.native import half_widths, monitored, pool_streams

FIT = ["v0", "kappa", "theta", "xi", "rho"]
LEG = ["distance", "side", "right", "leg"]
BLOCK = 16384
STREAMS = 8


def stream(job):
    row, p, seed = job
    x = monitored(
        [row.spot, row.rate, row.yield_rate, row.days / 365, *p],
        "qem",
        row.steps,
        BLOCK,
        seed,
        row.strike,
        (3, 5, 10),
        (row.obs,),
    )
    if (
        len(x) != 24
        or x.parity.ne(0).any()
        or not np.isfinite(x[["mc", "se"]]).all().all()
    ):
        raise ValueError("Invalid replication")
    return x.assign(
        distance=np.rint(abs(x.level / row.spot - 1) * 100).astype(int),
        mc100=x.mc * 100 / row.spot,
        se100=x.se * 100 / row.spot,
        seed=seed,
    )[LEG + ["mc100", "se100", "positive", "seed"]]


def pool(x):
    stats = x.groupby(LEG).agg(
        positive_high=("positive", "sum"),
        replicas=("seed", "nunique"),
    )
    if (
        len(stats) != 24
        or not stats.replicas.eq(STREAMS).all()
        or len(x) != 24 * STREAMS
    ):
        raise ValueError("Incomplete replication")
    ordered = x.sort_values(LEG + ["seed"])
    pooled = pool_streams(
        *(
            ordered[k].to_numpy().reshape(len(stats), STREAMS)
            for k in ("mc100", "se100")
        )
    )
    stats["pooled"], stats["se_high"] = pooled[:, 0], pooled[:, 2]
    stats = stats[["pooled", "positive_high", "replicas", "se_high"]]
    stats["half95_high"] = half_widths(stats.se_high, stats.positive_high)
    for name in ("bs100", "matched_bs100"):
        stats[name + "_uplift"] = (x.mc100 - x[name]).abs().groupby(
            [x[k] for k in LEG]
        ).mean() - (stats.pooled - x.groupby(LEG)[name].first()).abs()
    return stats.reset_index()


def choose(core, pilot):
    if pilot:
        return ["2019-01-02", "2019-02-01"]
    chosen = set()
    for schedule in ("daily", "weekly"):
        g = core[core.schedule == schedule]
        for sample in [g[g.positive == 0], g[g.positive.between(1, 29)], g]:
            dates = sorted(set(sample.date) - chosen)
            if len(dates) < 4:
                raise ValueError("Insufficient dates")
            for part in np.array_split(dates, 4):
                chosen.add(str(part[len(part) // 2]))
    return sorted(chosen)


def repeat(core, folder, pilot, workers):
    params = (
        pd.read_csv("evidence/population/points.csv", float_precision="round_trip")
        .query("scenario=='points'")
        .set_index("date")
    )
    output = []
    streams = []
    with ThreadPoolExecutor(workers) as executor:
        for date in choose(core, pilot):
            print(date, flush=True)
            month = folder / "months" / (date[:7].replace("-", "") + ".csv.gz")
            data = pd.read_csv(month, float_precision="round_trip")
            for j, schedule in enumerate(("daily", "weekly")):
                ref = core[(core.date == date) & (core.schedule == schedule)]
                local = data.query(
                    "date==@date and schedule==@schedule and scenario=='points' and run=='base' and target_days==30 and target_pct==100"
                )
                if len(ref) != 24 or len(local) != 24:
                    raise ValueError("Incomplete original grid")
                check = local.merge(
                    ref[LEG + ["heston100", "bs100", "matched_bs100"]],
                    on=LEG,
                    validate="one_to_one",
                )
                if len(check) != 24:
                    raise ValueError("Contract key mismatch")
                np.testing.assert_allclose(
                    check[["heston", "bs", "matched_bs"]].to_numpy()
                    * 100
                    / check.spot.to_numpy()[:, None],
                    check[["heston100", "bs100", "matched_bs100"]],
                    rtol=0,
                    atol=1e-9,
                )
                row = local.iloc[0]
                start = 10000000 + params.index.get_loc(date) * 20 + 10 * j
                jobs = [
                    (row, params.loc[date, FIT].to_numpy(float), start + i)
                    for i in range(STREAMS)
                ]
                runs = pd.concat(executor.map(stream, jobs), ignore_index=True)
                streams.append(runs.assign(date=date, schedule=schedule))
                detail = runs.merge(
                    ref[LEG + ["bs100", "matched_bs100"]],
                    on=LEG,
                    validate="many_to_one",
                )
                high = pool(detail).merge(
                    ref[LEG + ["positive", "heston100", "bs100", "matched_bs100"]],
                    on=LEG,
                    validate="one_to_one",
                )
                output.append(high.assign(date=date, schedule=schedule))
    return pd.concat(output), pd.concat(streams)


def eligibility(data):
    from research.pricing.contracts import targets

    nearest = min(data.days.unique(), key=lambda n: (abs(n - 30), n))
    distances = (data.strike / data.spot - 1).abs().groupby(data.days).min()
    viable = distances[(abs(distances.index - 30) <= 16) & (distances <= 0.02 + 1e-14)]
    reason = (
        "eligible"
        if list(targets(data, False))
        else ("maturity" if abs(nearest - 30) > 16 else "strike")
    )
    return {
        "nearest_days": int(nearest),
        "nearest_distance": distances.loc[nearest],
        "eligible_expiries": len(viable),
        "cause": reason,
    }


def investigate(root, panel, dates):
    from research.calibration.calibrate import select
    from research.data.chains import Archive
    from research.data.sessions import study_calendar

    market = pd.read_csv(panel, index_col="date", parse_dates=["date"])
    early = study_calendar().early_closes
    archive = Archive(root)
    records = []
    for month, days in dates.groupby(dates.str[:7]):
        _, pairs = archive.inspect("spx_eod_" + month.replace("-", "") + ".txt")
        for day in days:
            data = select(pairs[pairs.date == day], market, early)
            result = eligibility(data)
            if result["cause"] == "eligible":
                raise ValueError(f"Selection drift on {day}")
            records.append({"date": day, **result})
    return pd.DataFrame(records)


def summary(high):
    x = high.copy()
    x["class"] = pd.cut(
        x.positive, [-1, 0, 29, np.inf], labels=["zero", "sparse positive", "regular"]
    )
    x["still_zero"] = x.positive_high == 0
    x["still_sparse"] = x.positive_high < 30
    x["change"] = (x.heston100 - x.pooled).abs()
    x["total"] = (x.pooled - x.bs100).abs()
    x["matched"] = (x.pooled - x.matched_bs100).abs()
    return (
        x.groupby("class", observed=True)
        .agg(
            rows=("pooled", "size"),
            still_zero=("still_zero", "sum"),
            still_sparse=("still_sparse", "sum"),
            mean_change=("change", "mean"),
            total=("total", "mean"),
            matched=("matched", "mean"),
            total_uplift=("bs100_uplift", "mean"),
            matched_uplift=("matched_bs100_uplift", "mean"),
        )
        .reset_index()
    )


def main():
    import json
    from zipfile import ZIP_DEFLATED, ZipFile

    from research.data.market import digest
    from research.validation.reconcile_prices import ROOT, core_rows

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--options", type=Path, required=True)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--workers", type=int, default=2, choices=range(1, 9))
    args = parser.parse_args()
    folder = Path("scratch/repricing-pilot" if args.pilot else "scratch/repricing")
    source = folder.with_suffix(".zip")
    meta = json.loads((ROOT / "run.json").read_text())
    if (
        digest(source) != meta["pilot_archive" if args.pilot else "archive"]
        or digest(args.panel)
        != json.loads(Path("evidence/population/run.json").read_text())["panel"]
    ):
        raise ValueError("Use the original Mac exports and market panel")
    with ZipFile(source) as z:
        manifest = json.loads(z.read("run.json"))
        if (
            digest(Path("evidence/population/points.csv")) != manifest["population"]
            or digest(Path("research/config/optionsdx.csv")) != manifest["manifest"]
        ):
            raise ValueError("Changed fit or option manifest")
        core = core_rows(
            pd.read_csv(z.open("normalized.csv"), float_precision="round_trip")
        )
        excluded = pd.read_csv(z.open("exceptions.csv"))
    dest = Path("scratch/payoff-pilot.zip" if args.pilot else "scratch/payoff.zip")
    traces = (
        investigate(args.options, args.panel, excluded.date)
        if not args.pilot
        else pd.DataFrame(columns=["date", "cause"])
    )
    high, streams = repeat(core, folder, args.pilot, args.workers)
    stats = summary(high)
    with ZipFile(dest.with_suffix(".tmp"), "w", ZIP_DEFLATED) as z:
        for name, table in [
            ("summary", stats),
            ("contracts", high),
            ("streams", streams),
            ("selection", traces),
        ]:
            z.writestr(name + ".csv", table.to_csv(index=False))
        z.writestr(
            "run.json",
            json.dumps(
                {
                    "archive": digest(source),
                    "pilot": args.pilot,
                    "paths": BLOCK * STREAMS,
                    "dates": high.date.nunique(),
                }
            ),
        )
    dest.with_suffix(".tmp").replace(dest)
    print(stats.to_string(index=False))
    if not traces.empty:
        print(traces.cause.value_counts())


if __name__ == "__main__":
    main()

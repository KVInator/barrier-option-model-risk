"""Historical disagreement per 100 spot on the frozen matched grid."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from research.risk.attribution_sample import LEG, load
from research.risk.dependence import blocks, hac

CELL = ["schedule", *LEG]
FEATURES = [
    "vix",
    "v0",
    "theta",
    "kappa",
    "xi",
    "rho",
    "half_life",
    "slope",
    "effective",
    "feller",
    "train_mae",
    "test_mae",
    "test_rmse",
    "test_inside",
    "condition",
    "boundary",
    "start_move",
    "quotes",
    "expiries",
    "days",
]


def describe(g):
    a = g.total
    k = int(np.ceil(0.05 * len(a)))
    return pd.Series(
        {
            "rows": len(g),
            "dates": g.date.nunique(),
            "signed": g.gap100.mean(),
            "mean_abs": a.mean(),
            "median": a.median(),
            "rms": np.sqrt((a**2).mean()),
            "p75": a.quantile(0.75),
            "p90": a.quantile(0.9),
            "p95": a.quantile(0.95),
            "p99": a.quantile(0.99),
            "maximum": a.max(),
            "es95": a.nlargest(k).mean(),
            "matched": g.matched.mean(),
            "vanilla": g.repricing100.abs().mean(),
            "positive": (g.gap100 > 0).mean(),
            "flip": (g.gap100 * g.matched100 < 0).mean(),
            "reported": g.valid.sum(),
            "outside": (a > g.half95).sum(),
            "mean_se": g.se100.mean(),
            "median_abs_z": (a / g.se100.where(g.valid)).median(),
        }
    )


def group(x, keys):
    return (
        x.groupby(keys, observed=True)
        .apply(describe, include_groups=False)
        .reset_index()
    )


def populations(x):
    yield "full", x
    for n in [30, 50, 100]:
        yield f"min{n}", x[x.valid & (x.positive >= n)]
    yield (
        "balanced",
        x[
            x.groupby(["date", "distance", "side", "right", "leg"]).valid.transform(
                "all"
            )
        ],
    )


def study(x, d, h, out):
    x = x.join(d[["band", "quintile", "scale"]], on="date")
    x["total"] = x.gap100.abs()
    x["matched"] = x.matched100.abs()
    x["valid"] = x.half95.notna()
    x["log_distance"] = abs(
        np.log1p(np.where(x.side == "up", 1, -1) * x.distance / 100)
    )
    x["units"] = x.log_distance / x.scale
    x["bucket"] = pd.cut(x.units, [0, 0.5, 1, 1.5, 2, 3, np.inf])
    x["spread"] = x.gap100_spread.abs()
    x["objective_move"] = (x.gap100_spread - x.gap100).abs()
    x["flip"] = x.gap100 * x.matched100 < 0

    def save(name, df):
        df.to_csv(out / (name + ".csv"), index=False)

    for name, keys in [
        ("contracts", CELL),
        ("regime", ["band"]),
        ("regime_grid", ["band", "schedule", "distance"]),
        ("quintile", ["quintile"]),
        ("distance", ["bucket"]),
    ]:
        save(name, group(x, keys))
    for name, keys in [
        ("samples", []),
        ("ranks", CELL),
        ("slices", ["band", "schedule", "distance"]),
    ]:
        save(
            name,
            pd.concat(
                [
                    group(g.assign(sample=label), ["sample", *keys])
                    for label, g in populations(x)
                ]
            ),
        )
    iv = pd.read_csv("evidence/model_risk/unified/daily.csv").set_index("date")
    sub = x.join(iv.iv, on="date", how="inner")
    sub["contract_units"] = sub.log_distance / (sub.iv * np.sqrt(sub.days / 365))
    save(
        "proxy",
        sub.groupby(["distance", "side"])
        .agg(
            dates=("date", "nunique"),
            vix_units=("units", "mean"),
            iv_units=("contract_units", "mean"),
        )
        .reset_index(),
    )
    metrics = ["total", "matched", "spread", "objective_move", "flip", "valid", "se100"]
    daily = x.groupby("date")[metrics].mean()
    d = d.join(daily, validate="one_to_one")
    d["quarter"] = d.index.str[:4] + "Q" + pd.to_datetime(d.index).quarter.astype(str)
    save(
        "quarters",
        d.groupby("quarter")[metrics + ["vix", "rho", "xi", "kappa"]]
        .mean()
        .reset_index(),
    )
    save(
        "environment",
        d.groupby("band", observed=True)[FEATURES + metrics].median().reset_index(),
    )
    days = d.reindex(pd.read_csv("evidence/model_risk/review/ledger.csv").date)
    events = []
    for row in pd.read_csv("research/config/events.csv").itertuples():
        i = days.index.get_loc(row.date)
        for label, g in [
            ("before", days.iloc[i - 10 : i]),
            ("window", days.iloc[i : i + 11]),
        ]:
            events.append(
                dict(
                    date=row.date,
                    event=row.event,
                    period=label,
                    available=g.total.count(),
                    requested=len(g),
                    **g[metrics + ["vix"]].mean(),
                )
            )
    save("events", pd.DataFrame(events))
    contrasts = daily[["total", "matched"]].copy()
    contrasts["matching"] = daily.total - daily.matched
    contrasts["objective"] = daily.total - daily.spread
    for metric in ["total", "matched"]:
        by = x.pivot_table(index="date", columns="schedule", values=metric)
        contrasts[metric + "_monitor"] = by.daily - by.weekly
        dist = x.pivot_table(index="date", columns="distance", values=metric)
        for n in [3, 10]:
            contrasts[metric + "_5_minus_" + str(n)] = dist[5] - dist[n]
        restricted = x[x.valid].groupby("date")[metric].mean()
        contrasts[metric + "_restriction"] = daily[metric] - restricted
    save("intervals", pd.concat([blocks(contrasts, n) for n in [5, 21, 63]]))
    save(
        "features",
        pd.concat(
            [
                d.groupby(pd.qcut(d[f], 4, duplicates="drop"), observed=True)
                .agg(
                    n=("total", "size"),
                    low=(f, "min"),
                    high=(f, "max"),
                    total=("total", "mean"),
                    matched=("matched", "mean"),
                )
                .reset_index(drop=True)
                .assign(feature=f)
                for f in FEATURES
                if d[f].nunique() > 4
            ]
        ),
    )
    associations = []
    fits = []
    for target in ["total", "matched", "objective_move"]:
        for f in FEATURES:
            z = d[[f, target, "scale"]].dropna().astype(float)
            a = z[[f, target]].to_numpy()
            controls = np.column_stack([np.ones(len(z)), z.scale])
            residual = a - controls @ np.linalg.lstsq(controls, a, rcond=None)[0]
            associations.append(
                {
                    "target": target,
                    "feature": f,
                    "n": len(a),
                    "pearson": z[f].corr(z[target]),
                    "spearman": z[f].corr(z[target], method="spearman"),
                    "partial": np.corrcoef(residual.T)[0, 1],
                }
            )
        for subset, g in [("all", d), ("interior", d[~d.boundary])]:
            cols = [
                "vix",
                "days",
                "v0",
                "kappa",
                "theta",
                "xi",
                "rho",
                "test_mae",
                "log_condition",
            ]
            g = g.dropna(subset=cols)
            for lag in [5, 21, 63]:
                fits.append(
                    hac(g[cols], g[target], lag).assign(target=target, sample=subset)
                )
    save("associations", pd.DataFrame(associations))
    save("regressions", pd.concat(fits))
    save(
        "boundaries",
        d.groupby("boundary")[["total", "matched", "objective_move", "test_mae"]]
        .agg(["size", "mean"])
        .stack(level=0, future_stack=True)
        .reset_index(),
    )
    h = h.assign(
        original=(h.heston100 - h.bs100).abs(),
        higher=(h.pooled - h.bs100).abs(),
        original_match=(h.heston100 - h.matched_bs100).abs(),
        higher_match=(h.pooled - h.matched_bs100).abs(),
    )
    save(
        "repeat",
        h.groupby(["schedule", "distance"])[
            ["original", "higher", "original_match", "higher_match"]
        ]
        .mean()
        .reset_index(),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("scratch"))
    folder = parser.parse_args().folder
    out = Path("scratch/attribution")
    out.mkdir(parents=True, exist_ok=True)
    study(*load(folder, out), out)
    print(pd.read_csv(out / "samples.csv").to_string(index=False))


if __name__ == "__main__":
    main()

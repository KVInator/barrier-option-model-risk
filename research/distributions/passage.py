"""Compare terminal distributions and observed crossings on identical entry dates."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from research.data.market import digest
from research.distributions.families import FAMILIES, fit
from research.distributions.first_passage import Paths
from research.visualisation.passage_plot import plot

HORIZONS = (21, 63, 126, 252)
DISTANCES = (5, 10, 15, 20, 30)


def paired_intervals(paths, events, length, reps=2000):
    """Circular blocks of calendar entry slots, retaining gaps in eligibility."""
    n = paths.total
    x = np.zeros((n, events.shape[1] + 1), dtype=int)
    x[paths.starts, 0] = 1
    x[paths.starts, 1:] = events
    rng = np.random.default_rng([303, paths.horizon, length])
    prefix = np.vstack(
        [np.zeros(x.shape[1], dtype=int), np.tile(x, (2, 1)).cumsum(axis=0)]
    )
    idx = rng.integers(0, n, (reps, (n + length - 1) // length))
    widths = np.full(idx.shape[1], length)
    widths[-1] = n - length * (len(widths) - 1)
    counts = np.zeros((reps, x.shape[1]), int)
    for col, w in enumerate(widths):
        start = idx[:, col]
        counts += prefix[start + w] - prefix[start]
    if not counts[:, 0].all():
        raise ValueError("Empty resample")
    return np.quantile(counts[:, 1:] / counts[:, [0]], [0.025, 0.975], axis=0)


def summarize(times):
    flags = {k: v > 0 for k, v in times.items()}
    for name in ("monthly", "weekly", "daily", "range"):
        if (flags["terminal"] & ~flags[name]).any() or (
            flags[name] & ~flags["range"]
        ).any():
            raise ValueError("Inconsistent touch")
    flags.update(
        recovery=flags["range"] & ~flags["terminal"],
        close_miss=flags["range"] & ~flags["daily"],
        weekly_miss=flags["range"] & ~flags["weekly"],
        monthly_miss=flags["range"] & ~flags["monthly"],
    )
    return pd.DataFrame(flags)


def study(panel, out):
    records, regimes, intervals, models, distributions, passage = [], [], [], [], [], []
    for h in HORIZONS:
        p = Paths.build(panel, h)
        alt = Paths.build(panel, h, "Close")
        disjoint = p.disjoint()
        r = np.log(p.close[:, -1] / p.close[:, 0])
        laws = {}
        for name in FAMILIES:
            model = fit(name, r)
            laws[name] = model.law
            models.append({"h": h, **model.describe(r)})
        for side in ("down", "up"):
            for distance in DISTANCES:
                key = {"h": h, "side": side, "distance_pct": distance}
                times = p.touches(side, distance)
                events = summarize(times)
                full = summarize(alt.touches(side, distance))
                hit = events["range"].mean()
                terminal = events.terminal.mean()
                records.append(
                    {
                        **key,
                        "possible": p.total,
                        "n": len(events),
                        **events.mean().to_dict(),
                        "hits": int(events["range"].sum()),
                        "recoveries": int(events.recovery.sum()),
                        "recovered_given_hit": events.recovery.mean() / hit
                        if hit
                        else np.nan,
                        "disjoint_n": int(disjoint.sum()),
                        "disjoint_hit": events["range"][disjoint].mean(),
                        "disjoint_gap": events.recovery[disjoint].mean(),
                        "vendor_n": len(full),
                        "vendor_hit": full["range"].mean(),
                        "vendor_gap": full.recovery.mean(),
                    }
                )
                for label, mask in [
                    ("<=20", p.vix <= 20),
                    ("20-30", (p.vix > 20) & (p.vix <= 30)),
                    (">30", p.vix > 30),
                ]:
                    regimes.append(
                        {
                            **key,
                            "entry_vix": label,
                            "n": int(mask.sum()),
                            **events[mask].mean().to_dict(),
                        }
                    )
                for length in [h, 2 * h]:
                    bounds = paired_intervals(p, events.to_numpy(), length)
                    for metric, (lo, hi) in zip(events, bounds.T, strict=True):
                        intervals.append(
                            {
                                **key,
                                "block": length,
                                "metric": metric,
                                "mean": events[metric].mean(),
                                "lower": lo,
                                "upper": hi,
                            }
                        )
                threshold = np.log1p((-1 if side == "down" else 1) * distance / 100)
                for name, law in laws.items():
                    prob = law.cdf(threshold) if side == "down" else law.sf(threshold)
                    distributions.append(
                        {
                            **key,
                            "model": name,
                            "fitted_terminal": prob,
                            "observed_terminal": terminal,
                            "terminal_error": prob - terminal,
                            "observed_hit": hit,
                            "recovery_gap": hit - terminal,
                        }
                    )
                for monitor, days in times.items():
                    observed = days[days > 0]
                    quant = (
                        np.quantile(observed, [0.25, 0.5, 0.75], method="inverted_cdf")
                        if len(observed)
                        else [np.nan] * 3
                    )
                    passage.append(
                        {
                            **key,
                            "monitor": monitor,
                            "hits": len(observed),
                            "censored": len(days) - len(observed),
                            "p25": quant[0],
                            "median": quant[1],
                            "p75": quant[2],
                            **{
                                f"by_{t}": (observed <= t).sum() / len(days)
                                for t in [5, 10, *HORIZONS]
                                if t <= h
                            },
                        }
                    )
    for name, rows in [
        ("crossings", records),
        ("regimes", regimes),
        ("intervals", intervals),
        ("fits", models),
        ("terminal", distributions),
        ("first", passage),
    ]:
        pd.DataFrame(rows).to_csv(out / f"{name}.csv", index=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    path = parser.parse_args().panel
    panel = pd.read_csv(path, index_col="date", parse_dates=["date"])
    if len(panel) != 6539 or panel.index.hasnans:
        raise ValueError("Expected the complete audited SPX panel")
    out = Path("scratch/passage")
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "run.json"
    marker.unlink(missing_ok=True)
    study(panel, out)
    plot(out)
    marker.write_text(
        json.dumps(
            {
                "panel_sha256": digest(path),
                "sessions": len(panel),
                "scenarios": 40,
                "reps": 2000,
            },
            indent=2,
        )
        + "\n"
    )
    print(
        pd.read_csv(out / "crossings.csv")
        .query("distance_pct==10")[
            ["h", "side", "n", "terminal", "daily", "range", "recovery"]
        ]
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()

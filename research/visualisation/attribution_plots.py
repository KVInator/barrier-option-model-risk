"""Four related exhibits with three panels each."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def exhibit(folder, part):
    def read(name):
        return pd.read_csv(folder / (name + ".csv"))

    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6), layout="constrained")
    a, b, c = axes
    blue, rust = "#145778", "#bc501e"
    for ax in axes:
        ax.set_axisbelow(True)
        ax.grid(axis="y", alpha=0.21)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=8)
        ax.set_prop_cycle(color=[blue, rust, "#51855c"])
    if part == 1:
        q = read("quarters")
        a.plot(q.total, label="Market IV")
        a.plot(q.matched, label="Matched IV")
        a.set_xticks(range(0, 44, 8), range(2013, 2024, 2))
        a.legend(fontsize=8)
        v = read("regime")
        b.bar(v.band, v.mean_abs, color=blue)
        b.scatter(v.band, v.matched, color=rust, label="Matched IV")
        b.legend(fontsize=8)
        g = read("regime_grid").query("schedule=='daily'")
        for n, t in g.groupby("distance"):
            c.plot(t.band, t.mean_abs, "o-", label=f"{n}%")
        c.legend(fontsize=8)
        titles = [
            "Quarterly mean absolute gap",
            "Mean absolute gap by VIX",
            "Daily barriers by VIX",
        ]
    elif part == 2:
        t = read("contracts").query("schedule=='daily' and distance==5")
        a.barh(
            t.side + " " + t.right + " " + t.leg,
            t.signed,
            color=np.where(t.signed > 0, blue, rust),
        )
        e = read("events").pivot(index="date", columns="period", values="total")
        b.scatter(e.before, e.index, label="Before")
        b.scatter(e.window, e.index, label="Window")
        b.legend(fontsize=8)
        v = read("distance")
        c.plot(v.mean_abs, "o-")
        c.set_xticks(range(len(v)), v.bucket, rotation=35, ha="right")
        titles = [
            "Daily 5% signed gaps",
            "Event mean absolute gaps",
            "Absolute gap by VIX units",
        ]
    elif part == 3:
        t = read("associations").query("target=='total'").head(9)
        for f in ["pearson", "partial"]:
            a.scatter(t[f], t.feature, label=f)
        a.legend(fontsize=7)
        r = read("regressions").query("target=='total' and sample=='all' and lag==21")
        b.errorbar(r.beta, r.feature, xerr=1.96 * r.se, fmt="o")
        b.axvline(0, color="grey", lw=0.8)
        q = read("quarters")
        c.scatter(q.rho, q.objective_move, s=16)
        c.set_xlabel("Quarterly mean correlation parameter")
        titles = [
            "Raw and scale-adjusted r",
            "HAC coefficients ± 1.96 SE",
            "Absolute fit change by quarter",
        ]
    else:
        s = read("samples")
        a.barh(s["sample"], s.mean_abs)
        v = read("transitions")
        for name, g in v.groupby("schedule"):
            b.plot(g.distance, g["sparse"], "o-", label=name)
        b.legend(fontsize=8)
        b.set_xticks([3, 5, 10], ["3%", "5%", "10%"])
        t = read("intervals").query(
            "contrast in ['matching','total_monitor','total_5_minus_10']"
        )
        for i, (name, g) in enumerate(t.groupby("contrast")):
            c.vlines(np.arange(3) + i * 4, g.low, g.high, color=blue)
            c.scatter(np.arange(3) + i * 4, g.estimate, s=10)
        c.axhline(0, color="grey", lw=0.8)
        c.set_xticks([1, 5, 9], ["Matching", "5% − 10%", "Daily − weekly"])
        titles = [
            "Absolute gap by filter",
            "Sparse legs after pooling",
            "95% intervals • 5, 21, 63 days",
        ]
    for ax, title in zip(axes, titles, strict=True):
        ax.set_title(title, fontsize=10, loc="left")
    return fig


if __name__ == "__main__":
    from pathlib import Path

    path = Path("scratch/attribution")
    with plt.rc_context({"svg.hashsalt": "954", "svg.fonttype": "none"}):
        exhibit(path, 1).savefig(path / "regimes.svg", metadata={"Date": None})

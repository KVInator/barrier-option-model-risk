"""Build shareable tables and four three-panel risk figures."""

from pathlib import Path
from zipfile import ZipFile

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from research.risk.risk_design import ROOT


def export():
    folder = Path("scratch/greeks-pilot")
    out = Path("scratch/exhibits55")
    out.mkdir(exist_ok=True)

    def read(name):
        return pd.read_csv(folder / (name + ".csv"))

    def save(name, frame):
        frame.to_csv(out / (name + ".csv"), index=False)

    save("delta", read("delta"))
    save("reversals", read("reversals"))
    save("summary", read("summary"))
    save(
        "controls",
        read("controls")
        .groupby(["model", "run"])
        .agg(
            rows=("value", "size"),
            reported=("ratio", "count"),
            worst=("ratio", lambda x: x.abs().max()),
            refinement=("refinement", "max"),
        )
        .reset_index(),
    )
    save(
        "grid",
        read("grid")
        .groupby(["model", "metric"])
        .agg(
            rows=("move", "size"),
            unresolved=("unresolved", "sum"),
            mean_abs=("move", lambda x: x.abs().mean()),
        )
        .reset_index(),
    )
    x = read("estimates").query(
        "date=='2019-01-03' and schedule=='daily' and side=='down' and right=='put' and leg=='in'"
    )
    save("put", x)
    with ZipFile("scratch/surface-pilot.zip") as z:
        for name in ["fits", "vega"]:
            save(name, pd.read_csv(z.open(name + ".csv")))


def chart(folder, part):
    def read(name):
        return pd.read_csv(folder / (name + ".csv"))

    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6), layout="constrained")
    blue, rust = "#13597c", "#c35420"
    for a in axes:
        a.set_prop_cycle(color=[blue, rust, "#388768"])
        a.set_axisbelow(True)
        a.grid(axis="y", alpha=0.22)
        a.spines[["top", "right"]].set_visible(False)
        a.tick_params(labelsize=8)
    put = read("put")
    if part == 1:
        t = pd.read_csv(ROOT / "annual.csv")
        for a, f, title in zip(
            axes,
            ["matching", "monitor", "five_minus_ten"],
            ["Market IV − matched IV", "Daily − weekly", "5% − 10% barriers"],
            strict=True,
        ):
            a.bar(t.year, t[f], color=np.where(t[f] > 0, blue, rust))
            a.set_xticks(range(2013, 2024, 2))
            a.set_title(title, fontsize=11)
        fig.suptitle("Annual differences in mean absolute model gap per 100 spot")
    elif part == 2:
        for a, metric in zip(axes, ["delta", "gamma", "vega"], strict=True):
            for model, g in put.query(
                "metric==@metric and distance==5 and run=='fine'"
            ).groupby("model"):
                a.errorbar(g.bump, g.value, yerr=g.half95, fmt="o-", label=model)
            a.set_title(metric.title())
            a.set_xlabel("Volatility bump" if metric == "vega" else "Spot bump")
        axes[0].legend(fontsize=8)
        fig.suptitle(
            "5% down-and-in put • 3 January 2019 • pointwise 95% sampling intervals"
        )
    elif part == 3:
        for a, metric, title in zip(
            axes,
            ["spot", "joint", "vol"],
            ["Spot points", "Spot points with opposite vol shock", "Volatility units"],
            strict=True,
        ):
            for model, g in put.query("metric==@metric and distance==5").groupby(
                "model"
            ):
                g = g.sort_values("bump")
                a.errorbar(
                    g.bump, g.value * 100, yerr=g.half95 * 100, fmt="o-", label=model
                )
            a.set_title(title, fontsize=10)
        axes[0].legend(fontsize=8)
        fig.suptitle(
            "5% down-and-in put • change in USD thousands on $10m • 3 January 2019"
        )
    else:
        a, b, c = axes
        d = read("delta")
        for f in ["value", "pooled"]:
            a.scatter(
                d[f] - d.reference,
                d.side + " " + d.right + " " + d.leg,
                label="First repeat" if f == "value" else "Pooled",
            )
        a.legend(fontsize=7)
        a.set_title("BS Delta error", fontsize=10)
        t = read("vega").query(
            "side=='down' and right=='put' and leg=='in' and metric in ['initial_vol','surface']"
        )
        for name, g in t.groupby("metric"):
            b.errorbar(g.distance, g.value, yerr=g.half95, label=name, fmt="o-")
        b.legend(fontsize=7)
        b.set_title("Down-in Vega by distance (%)", fontsize=10)
        q = read("grid").query("model=='Heston'")
        c.barh(q.metric, q.unresolved / q.rows)
        c.set_title("Heston unresolved fraction", fontsize=10)
    return fig


if __name__ == "__main__":
    export()
    folder = Path("scratch/exhibits55")
    for i in range(1, 5):
        fig = chart(folder, i)
        fig.savefig(folder / f"panel{i}.png", dpi=105)
        plt.close(fig)

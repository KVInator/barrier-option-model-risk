"""Aggregate-only monitoring and recovery figure."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def plot(out):
    table = pd.read_csv(out / "crossings.csv")
    ci = pd.read_csv(out / "intervals.csv")
    example = table.query("h==63 and side=='down' and distance_pct==10").iloc[0]
    with plt.rc_context(
        {
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.edgecolor": "#bbc8d0",
            "text.color": "#17364b",
            "axes.labelcolor": "#17364b",
            "svg.fonttype": "none",
            "svg.hashsalt": "barrier03",
        }
    ):
        fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.9))
        fig.subplots_adjust(left=0.125, right=0.97, bottom=0.23, top=0.74, wspace=0.34)
        fig.text(
            0.035,
            0.90,
            "SPX  |  What a terminal close misses",
            fontsize=19,
            weight="bold",
        )
        fig.text(
            0.035, 0.825, "Barriers 10% from entry  •  Historical sessions, 2000–2025"
        )
        a.set_title("Lower barrier over 63 sessions", loc="left", weight="bold")
        values = (
            example[["range", "daily", "weekly", "monthly", "terminal"]].astype(float)
            * 100
        )
        bars = a.barh(
            range(5),
            values,
            color=["#00786f", "#517694", "#517694", "#517694", "#bb5024"],
            height=0.62,
        )
        a.set_yticks(
            range(5), ["Daily low", "Daily close", "Week-end", "Month-end", "Terminal"]
        )
        a.invert_yaxis()
        a.set_xticks([0, 5, 10, 15, 20])
        a.set_xlim(0, 23)
        a.bar_label(bars, fmt="%.2f%%", padding=3)
        a.set_xlabel("Windows with a recorded hit (%)")
        b.set_title("Hit and back inside at maturity", loc="left", weight="bold")
        for side, shift, color in [("down", -0.1, "#00786f"), ("up", 0.1, "#bb5024")]:
            rows = ci.query(
                "block==h and side==@side and metric=='recovery' and distance_pct==10"
            )
            b.errorbar(
                np.arange(len(rows)) + shift,
                100 * rows["mean"],
                yerr=100
                * np.array([rows["mean"] - rows.lower, rows.upper - rows["mean"]]),
                fmt="o",
                capsize=4,
                color=color,
                label="Lower" if side == "down" else "Upper",
            )
        b.set_xticks(range(len(rows)), rows.h)
        b.set_xlim(-0.5, 3.5)
        b.set_ylim(bottom=0)
        b.set_xlabel("Horizon (trading sessions)")
        b.set_ylabel("All eligible windows (%)")
        b.legend(frameon=False, loc="upper left")
        fig.text(
            0.035,
            0.055,
            "Bars include maturity. Whiskers show pointwise 95% block intervals. Daily ranges cannot identify intraday timing.",
            fontsize=9,
        )
        path = out / "passage.svg"
        fig.savefig(path, metadata={"Date": None})
        plt.close(fig)
        path.write_text(
            "\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n"
        )

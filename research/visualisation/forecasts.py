"""Generate a forecast comparison and full-sample Q-Q diagnostic."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from research.distributions.families import FAMILIES

COLORS = ["#697b91", "#b85227", "#00776c"]


def plot(out, data):
    fits = pd.read_csv(out / "descriptive.csv")
    pairs = pd.read_csv(out / "paired.csv")
    tails = pd.read_csv(out / "tails.csv")
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.edgecolor": "#b6c3cf",
            "text.color": "#122e45",
            "axes.labelcolor": "#122e45",
            "svg.fonttype": "none",
            "svg.hashsalt": "spx",
        }
    )
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    fig.subplots_adjust(left=0.115, right=0.975, bottom=0.2, top=0.74, wspace=0.4)
    fig.text(
        0.035,
        0.9,
        "SPX  |  Daily forecasts on matched dates",
        fontsize=18,
        weight="bold",
    )
    x = pairs.query(
        "reference=='Student' and series in ['daily','scaled']"
    ).sort_values(["series", "window"])
    ax = axes[0]
    for i, row in enumerate(x.itertuples()):
        color = COLORS[0 if i < 3 else 2]
        ax.plot([row.lower, row.upper], [i, i], color=color, lw=2)
        ax.plot(row.mean, i, "o", color=color)
    ax.axvline(0, c="#334155", ls=":", zorder=0)
    ax.set_yticks(
        range(6),
        [f"{'Raw' if i < 3 else 'Scaled'}   {v}" for i, v in enumerate(x.window)],
    )
    ax.set_ylim(5.6, -0.6)
    ax.set_title("Johnson SU minus Student’s t", loc="left", weight="bold")
    ax.set_xlabel("Mean log score difference  •  95% block intervals")
    ax = axes[1]
    ax.set_title("Lower 1% tail  •  504 observations", loc="left", weight="bold")
    for i, model in enumerate(FAMILIES):
        y = tails.query(
            "model==@model and probability==.01 and window==504"
        ).sort_values("series")
        rect = ax.bar(
            np.arange(2) + (i - 1) * 0.24,
            100 * y.breaches / y.n,
            0.215,
            label=model,
            color=COLORS[i],
        )
        ax.bar_label(rect, fmt="%.2f", fontsize=9, padding=3)
    ax.axhline(1, ls=":", c="#122e45")
    ax.set_xticks([0, 1], ["Raw", "Lagged volatility scaling"])
    ax.set_ylim(0, 4.0)
    ax.set_ylabel("Observed breaches (%)")
    ax.legend(frameon=False, ncol=3, fontsize=8, loc="upper center")
    fig.text(
        0.035,
        0.035,
        "Higher scores favour Johnson SU. The dotted line on the right marks the nominal 1% frequency.",
        fontsize=10,
    )
    fig.savefig(out / "forecasts.svg", metadata={"Date": None})
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    fig.subplots_adjust(left=0.09, right=0.97, bottom=0.18, top=0.86, wspace=0.35)
    probs = np.linspace(0.001, 0.999, 151)
    for ax, series, title in zip(
        axes,
        ["daily", "scaled"],
        ["Daily log returns", "Volatility-scaled returns"],
        strict=True,
    ):
        frame = data[series]
        obs = np.quantile(frame.r / frame.scale, probs)
        ax.plot(obs, obs, ls=":", c="#122e45")
        for color, (model, family) in zip(COLORS, FAMILIES.items(), strict=True):
            row = fits.query("series==@series and model==@model").iloc[0]
            args = row[["shape1", "shape2", "loc", "scale"]].dropna().to_numpy(float)
            ax.plot(family.ppf(probs, *args), obs, color=color, label=model, lw=1.6)
        ax.set_title(title, loc="left", weight="bold")
        ax.set(xlabel="Fitted quantile", ylabel="Empirical quantile")
        ax.legend(frameon=False)
    fig.savefig(out / "qq.svg", metadata={"Date": None})
    plt.close(fig)
    for name in ("forecasts.svg", "qq.svg"):
        path = out / name
        path.write_text(
            "\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n"
        )

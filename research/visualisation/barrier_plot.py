"""Render the model-gap decomposition from the published comparison table."""

from pathlib import Path

import matplotlib as mpl
import numpy as np
import pandas as pd
from matplotlib.figure import Figure


def decomposition(prices):
    calls = prices.query("right=='call' and side=='up' and leg=='out' and distance==5")
    gap = calls.pivot(index="date", columns="obs", values="model_gap")
    return pd.DataFrame(
        {"terminal": gap[1], "crossings": gap[21] - gap[1], "total": gap[21]}
    )


def draw(prices):
    parts = decomposition(prices)
    fig = Figure(figsize=(9, 4.1), layout="constrained")
    ax = fig.subplots()
    y = np.arange(len(parts))
    ax.barh(
        y - 0.16, parts.terminal, 0.29, label="Terminal payoff gap", color="#214568"
    )
    ax.barh(
        y + 0.16,
        parts.crossings,
        0.29,
        label="Additional effect of earlier hits",
        color="#00847c",
    )
    ax.scatter(
        parts.total, y, marker="D", s=36, color="#bc4e28", label="21-date gap", zorder=4
    )
    ax.set_yticks(y, parts.index)
    ax.invert_yaxis()
    ax.axvline(0, color="#657985", lw=0.8)
    ax.spines[:].set_visible(False)
    ax.grid(axis="x", alpha=0.15)
    ax.set_axisbelow(True)
    ax.set_title(
        "Up-and-out call at 105   /   Heston minus Black–Scholes",
        loc="left",
        weight="bold",
        color="#214568",
        pad=14,
    )
    ax.set_xlabel(
        "Price difference per 100 spot   ·   30 days, strike 100, matched vanilla value"
    )
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3, frameon=False)
    return ax


if __name__ == "__main__":
    folder = Path("scratch/barriers")
    with mpl.rc_context({"svg.hashsalt": "barrier", "svg.fonttype": "none"}):
        draw(pd.read_csv(folder / "prices.csv")).figure.savefig(
            folder / "gap.svg", metadata={"Date": None}
        )

"""Rebuild the README figures from the published study."""

from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from research.visualisation.notebook_figures import (
    BLUE, INK, RED, TEAL, allocation, greeks, spot_grid,
)

EVIDENCE = Path("evidence")
OUTPUT = Path("docs/figures")


def panel(heading, height=3.6):
    figure = Figure(figsize=(10, height))
    axis = figure.add_axes([0.075, 0.15, 0.88, 0.63])
    figure.text(0.04, 0.89, heading, color=INK, size=16, weight="bold")
    axis.spines[:].set_visible(False)
    axis.tick_params(length=0, pad=7, colors=INK)
    axis.grid(axis="y", color="#DFE7EA")
    axis.set_axisbelow(True)
    return figure, axis


def monitoring():
    path = pd.read_csv(EVIDENCE / "first_passage/rebased.csv", index_col="date").rebased
    barrier = 95
    legs = allocation(path, low=barrier).query("Barrier == 'Down'")
    figure, axis = panel("One SPX path, two observation schedules", 4)
    axis.set_position([0.075, 0.17, 0.54, 0.58])
    figure.text(
        0.04,
        0.81,
        "March 2020   /   Initial spot and call strike 100   /   Lower barrier 95",
        color=INK,
    )
    x = np.arange(len(path))
    observed = np.union1d(x[5::5], x[-1])
    axis.axhspan(88, barrier, color="#FFF1EB")
    axis.axhline(barrier, ls="--", color=RED)
    axis.plot(x, path, ".-", color=INK, lw=2, ms=9)
    axis.scatter(
        observed, path.iloc[observed], s=110, color=TEAL, edgecolor="white", zorder=4
    )
    hit = path.index.get_loc(legs.iloc[0]["First hit"])
    axis.scatter(hit, path.iloc[hit], s=80, color=RED, zorder=4)
    axis.text(hit - 0.4, 91, "First breach", ha="right", color=RED, weight="bold")
    ticks = [0, 2, 5, 6, 9, 11, 13]
    axis.set_xticks(ticks, [path.index[i][-2:] for i in ticks])
    axis.set(ylim=(88, 111), yticks=[90, 95, 100, 105, 110])
    figure.text(0.075, 0.035, "Day of March", color=INK)
    figure.text(0.32, 0.035, "●  Every fifth close + expiry", color=TEAL)
    for y, (_, row) in zip([0.67, 0.34], legs.iterrows(), strict=True):
        daily = row.Stride == 1
        figure.text(
            0.66,
            y,
            "Every close" if daily else "Every fifth + expiry",
            color=RED if daily else TEAL,
            weight="bold",
            size=13,
        )
        for offset, leg in enumerate(["In call", "Out call"], 1):
            figure.text(
                0.66, y - offset * 0.095, "Knock-" + leg.split()[0].lower(), color=INK
            )
            figure.text(
                0.95,
                y - offset * 0.095,
                f"{row[leg]:.2f}",
                ha="right",
                color=INK,
                weight="bold",
            )
    return figure


def disagreement():
    data = pd.read_csv(EVIDENCE / "model_risk/attribution/quarters.csv")
    figure, axis = panel("Quarterly mean absolute barrier price gap per 100 spot")
    axis.plot(data.total, "o-", color=INK, ms=4, label="Market implied volatility")
    axis.plot(data.matched, "s--", color=TEAL, ms=4, label="Vanilla-matched volatility")
    axis.set_xticks(data.index[::4], data.quarter[::4].str[:4])
    axis.set_ylim(bottom=0)
    axis.legend(loc="lower left", frameon=False, ncol=2)
    return figure


def activation():
    data = pd.read_csv(EVIDENCE / "validation/challenge/measures.csv")
    daily = data.query("rule == 'daily'").sort_values(["side", "distance"])
    figure, axis = panel("Daily barrier hit probability under each pricing model")
    x = np.arange(len(daily))
    for field, label, color, shift in [
        ("BS", "Black–Scholes", BLUE, -0.17),
        ("Heston", "Heston", TEAL, 0.17),
    ]:
        bars = axis.bar(
            x + shift, daily[field] * 100, width=0.32, color=color, label=label
        )
        axis.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=9, color=INK)
    axis.set_xticks(
        x, [f"{row.side.title()} {row.distance}%" for row in daily.itertuples()]
    )
    axis.set_yticks(range(0, 41, 10), [f"{v}%" for v in range(0, 41, 10)])
    axis.set_ylim(0, 44)
    axis.legend(loc="upper right", frameon=False)
    return figure


def put_sensitivities():
    """Illustrative live put with fixed inputs, independent of historical fits."""
    return greeks(spot_grid(rate=0.05, vol=0.20))


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for plot in (monitoring, disagreement, activation, put_sensitivities):
        plot().savefig(OUTPUT / f"{plot.__name__}.png", dpi=180, facecolor="white")

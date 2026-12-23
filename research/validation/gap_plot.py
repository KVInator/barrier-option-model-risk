"""Figures and descriptive first-passage comparisons for the validation report."""

from pathlib import Path

import matplotlib as mpl
import pandas as pd
from matplotlib.figure import Figure

from research.validation.replicas import ROOT


def history(folder: Path, passage: Path):
    daily = pd.read_csv(passage / "crossings.csv").query("h==21 and distance_pct==5")
    jsu = pd.read_csv(passage / "terminal.csv").query(
        "h==21 and distance_pct==5 and model=='Johnson SU'"
    )
    market = pd.read_csv("evidence/validation/snapshots.csv").query(
        "objective=='points'"
    )
    observed = pd.read_csv(passage / "regimes.csv").query("h==21 and distance_pct==5")
    risk = pd.read_csv(folder / "monitoring.csv").query(
        "right=='call' and leg=='out' and obs in [1,21]"
    )
    risk = (
        risk.pivot(index=["date", "side"], columns="obs", values="hit")
        .rename(columns={1: "q_terminal", 21: "q_grid"})
        .reset_index()
    )
    risk = risk.merge(market[["date", "vix"]], on="date", validate="many_to_one")
    risk["entry_vix"] = pd.cut(
        risk.vix, [0, 20, 30, float("inf")], labels=["<=20", "20-30", ">30"]
    )
    joined = risk.merge(
        observed[["side", "entry_vix", "n", "terminal", "daily", "range"]],
        on=["side", "entry_vix"],
        validate="many_to_one",
    )
    physical = daily[["side", "terminal", "daily", "range"]].merge(
        jsu[["side", "fitted_terminal"]], on="side", validate="one_to_one"
    )
    return physical, joined


def plot(frame):
    fig = Figure(figsize=(10, 4.1), layout="constrained")
    ax = fig.subplots()
    cols = ["side", "right", "leg"]
    gap = frame.pivot(index="date", columns=cols, values="gap")
    mask = frame.pivot(index="date", columns=cols, values="resolved")
    limit = gap.abs().max().max()
    ax.imshow(gap, cmap="RdBu", vmin=-limit, vmax=limit, aspect="auto")
    ax.set_xticks(range(8), [f"{s.title()} {l}\n{r}" for s, r, l in gap.columns])
    ax.set_yticks(range(len(gap)), gap.index)
    for i, row in enumerate(gap.values):
        for j, val in enumerate(row):
            ax.text(
                j,
                i,
                f"{val:+.3f}" + ("" if mask.iloc[i, j] else " *"),
                ha="center",
                va="center",
                color="white" if abs(val) > 0.6 * limit else "#122945",
                fontsize=10,
            )
    ax.set_title(
        "Heston minus matched Black–Scholes   /   21 observations, barriers at 95 or 105",
        loc="left",
        pad=14,
        weight="bold",
        color="#183b5e",
    )
    ax.set_xlabel(
        "Price per 100 spot    ·    * numerical checks inconclusive    ·    Blue indicates higher Heston values",
        labelpad=13,
    )
    ax.tick_params(length=0, pad=7)
    ax.spines[:].set_visible(False)
    return ax


if __name__ == "__main__":
    with mpl.rc_context({"svg.hashsalt": "risk", "svg.fonttype": "none"}):
        plot(pd.read_csv(ROOT / "budget.csv")).figure.savefig(
            ROOT / "gaps.svg", metadata={"Date": None}
        )
        path = ROOT / "gaps.svg"
        path.write_text(
            "\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n"
        )

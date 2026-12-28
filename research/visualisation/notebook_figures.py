"""Figures and worked examples for the research notebook."""

from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from research.data.market import digest
from research.pricing.reference import Case, analytical

INK = "#18334B"
TEAL = "#00796F"
RED = "#C54D28"
BLUE = "#3669BE"
GOLD = "#A26B12"
COLORS = [TEAL, RED, BLUE, GOLD]


def canvas(n=2, height=3.55):
    fig = Figure(figsize=(10, height), layout="constrained")
    axes = fig.subplots(1, n, squeeze=False)[0]
    for ax in axes:
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, labelsize=9, colors=INK, pad=6)
        ax.grid(axis="y", color="#DFE6ED", linewidth=0.7)
        ax.set_axisbelow(True)
    return fig, axes


def title(ax, label):
    ax.set_title(label, loc="left", color=INK, fontsize=12, fontweight="bold", pad=13)


def png(fig):
    stream = BytesIO()
    fig.savefig(stream, format="png", dpi=110, facecolor="white")
    return stream.getvalue()


def historical_path(panel: Path):
    import json

    if (
        digest(panel)
        != json.loads(Path("evidence/first_passage/calendar/run.json").read_text())["panel"]
    ):
        raise ValueError("Expected the frozen panel")
    close = (
        pd.read_csv(panel, index_col="date").study_close.loc["2020-03-12":].iloc[:14]
    )
    if close.isna().any() or len(close) != 14:
        raise ValueError("Incomplete close window")
    return (100 * close / close.iloc[0]).rename("rebased")


def allocation(path, low=95, high=105, strike=100):
    if not 0 < low < path.iloc[0] < high or strike <= 0 or not np.isfinite(path).all():
        raise ValueError("Require a finite path starting between positive barriers")
    rows = []
    for stride in [1, 5]:
        idx = np.union1d(np.arange(stride, len(path), stride), [len(path) - 1])
        for side, mask in [("Down", path <= low), ("Up", path >= high)]:
            touches = idx[mask.iloc[idx].to_numpy()]
            call = max(0, path.iloc[-1] - strike)
            rows.append(
                [
                    stride,
                    side,
                    path.index[touches[0]] if len(touches) else "None",
                    call if len(touches) else 0,
                    0 if len(touches) else call,
                ]
            )
    return pd.DataFrame(
        rows, columns=["Stride", "Barrier", "First hit", "In call", "Out call"]
    )


def passage(path, low=95, high=105):
    fig, axes = canvas()
    t = np.arange(len(path))
    for ax, stride in zip(axes, [1, 5], strict=True):
        idx = np.union1d(t[::stride], [t[-1]])
        title(ax, "Every close" if stride == 1 else "Every fifth close plus expiry")
        ax.axhspan(low, high, color="#EEF5F6")
        ax.plot(t, path, color=INK if stride == 1 else "#B0C0CC", lw=1.8)
        ax.scatter(idx, path.iloc[idx], color=INK, zorder=4, s=28)
        for barrier, sign, color in [(high, 1, RED), (low, -1, TEAL)]:
            ax.axhline(barrier, ls="--", color=color)
            hit = idx[(sign * (path.iloc[idx] - barrier) >= 0).to_numpy()]
            if len(hit):
                i = hit[0]
                ax.scatter(
                    i, path.iloc[i], s=105, color=color, edgecolor="white", zorder=5
                )
                ax.annotate(
                    f"Hit on day {i}",
                    (i, path.iloc[i]),
                    xytext=((32 if i == 1 else -30 if sign < 0 else 0), sign * 14),
                    textcoords="offset points",
                    ha="center",
                    va="center",
                    color=color,
                    weight="bold",
                    fontsize=9,
                )
            else:
                ax.text(
                    10,
                    barrier - 2,
                    "No observed hit",
                    ha="center",
                    color=color,
                    weight="bold",
                )
        ax.set(
            xticks=idx if stride > 1 else [0, 3, 6, 9, 13],
            xlabel="Session after entry",
            ylim=(86, 114),
            xlim=(-1, 14),
            yticks=[90, 95, 100, 105, 110],
        )
    axes[0].set_ylabel("SPX rebased to 100")
    return fig


def spot_grid(rate, vol, bump=0.05):
    """Central differences for a live, continuously monitored lower put."""

    def values(s, v):
        prices = analytical(Case(s, 100, 95, 130, rate, 0, v, 30))
        return np.array(
            [prices["put", "down", leg] for leg in ("vanilla", "in", "out")]
        )

    if not 0 < bump < 0.2 or vol <= 0.005:
        raise ValueError("Stencil must remain in the live region")
    rows = []
    for s in np.linspace(95.2, 112, 85):
        p = values(s, vol)
        plus, minus = values(s + bump, vol), values(s - bump, vol)
        vega = values(s, vol + 0.005) - values(s, vol - 0.005)
        for leg, vector in zip(
            ["Vanilla", "Knock-in", "Knock-out"],
            np.array(
                [p, (plus - minus) / (2 * bump), (plus + minus - 2 * p) / bump**2, vega]
            ).T,
            strict=True,
        ):
            rows.append([s, leg, *vector])
    return pd.DataFrame(
        rows, columns=["spot", "leg", "Value", "Delta", "Gamma", "Vega"]
    )


def greeks(grid):
    fig = Figure(figsize=(10, 6), layout="constrained")
    axes = fig.subplots(2, 2).flat
    for ax, metric in zip(axes, ["Value", "Delta", "Gamma", "Vega"], strict=True):
        title(ax, metric if metric != "Vega" else "Vega per volatility point")
        ax.spines[:].set_visible(False)
        ax.grid(axis="y", color="#DFE6ED")
        ax.axhline(0, color="#9BACBA", lw=0.9)
        ax.axvline(95, color=RED, ls=":", lw=2)
        ax.axvline(100, color=INK, ls=":", lw=1)
        for label, color, style in [
            ("Vanilla", INK, "--"),
            ("Knock-in", BLUE, "-"),
            ("Knock-out", TEAL, "-"),
        ]:
            g = grid[grid.leg == label]
            ax.plot(g.spot, g[metric], style, color=color, label=label, lw=2)
        ax.set(xticks=[95, 100, 105, 110], xlim=(94.6, 112))
        ax.tick_params(length=0, labelsize=9)
        if metric == "Value":
            ax.legend(frameon=False, fontsize=9)
        if metric in ["Gamma", "Vega"]:
            ax.set_xlabel("Spot while the option is live")
    return fig


def probabilities(x):
    fig, axes = canvas()
    for ax, side in zip(axes, ["down", "up"], strict=True):
        g = x.query("rule=='daily' and side==@side").sort_values("distance")
        title(ax, side.title() + " barrier  /  hit probability (%)")
        for j, (col, label) in enumerate(
            [
                ("hit", "Observed"),
                ("SU EWMA", "SU EWMA"),
                ("BS", "BS"),
                ("Heston", "Heston"),
            ]
        ):
            ax.bar(
                np.arange(3) + (j - 1.5) * 0.2,
                100 * g[col],
                0.18,
                color=[INK, TEAL, BLUE, RED][j],
                label=label,
            )
        ax.set(
            xticks=range(3),
            xticklabels=["3%", "5%", "10%"],
            ylim=(0, 51),
            xlabel="Distance from spot",
        )
        ax.legend(ncol=2, frameon=False, fontsize=8, loc="upper right")
    return fig


def forecast(x, scores):
    fig, (a, b) = canvas()
    title(a, "Forecast ranking  /  mean Brier loss")
    title(b, "SU EWMA less Student EWMA")
    d = (
        x.query("block==42 and loss=='brier' and contrast=='Student EWMA'")
        .set_index("sample")
        .loc[["full", "omit 2020", "2021-23"]]
    )
    b.axvline(0, color=INK, ls="--")
    for j, r in enumerate(d.itertuples()):
        b.plot([r.low, r.high], [j, j], color=BLUE, lw=3)
        b.scatter(r.estimate, j, color=INK, zorder=3)
    b.set(
        yticks=[0, 1, 2],
        yticklabels=["All dates", "Omit 2020", "2021–23"],
        ylim=(2.6, -0.6),
        xlabel="Loss difference with 95% block interval",
    )
    b.tick_params(axis="x", labelrotation=20)
    scores = scores.groupby("model").brier.mean().sort_values()
    a.barh(scores.index, scores, color=[TEAL] + [INK] * 7)
    a.invert_yaxis()
    a.set_xlim(0, 0.16)
    a.bar_label(a.containers[0], fmt="%.4f", padding=4, fontsize=8)
    return fig


def convergence(x, monitor):
    fig, (a, b) = canvas()
    title(a, "Sampling error  /  21 observations")
    for name, color in [("grid", BLUE), ("bridge", TEAL)]:
        g = x.query("steps==21 and method==@name").sort_values("paths")
        a.loglog(g.paths, g.rmse, "o-", label=name.title(), color=color, lw=2)
    a.loglog(
        g.paths,
        g.rmse.iloc[0] * np.sqrt(g.paths.iloc[0] / g.paths),
        ":",
        color=INK,
        label="Inverse square root",
    )
    a.set(
        xlabel="Paths",
        ylabel="RMSE per 100 spot",
        xticks=g.paths,
        xticklabels=["4,096", "16,384", "65,536"],
    )
    a.set_yticks([0.02, 0.04, 0.08], ["0.02", "0.04", "0.08"])
    a.minorticks_off()
    a.legend(frameon=False, fontsize=8)
    title(b, "Same path law  /  different monitoring")
    for leg, color in [("in", TEAL), ("out", RED)]:
        g = monitor.query(
            "date=='2019-12-31' and side=='up' and right=='call' and leg==@leg"
        ).sort_values("obs")
        b.plot(g.obs, g.mc, "o-", color=color, lw=2, label="Knock-" + leg)
    b.set(xscale="log", xlabel="Observations", ylabel="Heston call per 100 spot")
    b.set_xticks(g.obs, [str(i) for i in g.obs])
    b.minorticks_off()
    b.legend(frameon=False)
    return fig


def geometry(payoff, budget):
    fig, (a, b) = canvas(height=4)
    title(a, "Downside 5%  /  mean contribution")
    g = payoff.query("schedule=='daily' and side=='down' and distance==5")
    y = np.arange(len(g))
    a.axvline(0, color=INK, lw=1)
    a.barh(y - 0.14, g.activation, 0.26, color=BLUE, label="Activation")
    a.barh(y + 0.14, g.conditional, 0.26, color=TEAL, label="Conditional payoff")
    a.scatter(g.common, y, color=INK, marker="D", label="Total", zorder=4)
    a.set(
        yticks=y,
        yticklabels=g.right + " " + g.leg,
        ylim=(4.5, -0.7),
        xlabel="Heston less BS per 100 spot",
    )
    a.legend(ncol=3, loc="lower center", fontsize=8, frameon=False)
    title(b, "Numerical checks  /  40 contracts")
    labels = ["down call", "down put", "up call", "up put"]
    for j, label in enumerate(labels):
        side, right = label.split()
        for k, leg in enumerate(["in", "out"]):
            rows = budget[
                (budget.side == side) & (budget.right == right) & (budget.leg == leg)
            ].sort_values("date")
            for i, r in enumerate(rows.itertuples()):
                b.scatter(
                    i,
                    2 * j + k,
                    c=r.gap if r.resolved else 0,
                    cmap="RdBu_r",
                    vmin=-0.5,
                    vmax=0.5,
                    s=920,
                    marker="s",
                )
                b.text(
                    i,
                    2 * j + k,
                    f"{r.gap:+.2f}".replace("0.", ".") if r.resolved else "×",
                    ha="center",
                    va="center",
                    color="white" if r.resolved and abs(r.gap) > 0.26 else INK,
                    fontsize=9 if r.resolved else 14,
                )
    b.grid(False)
    b.set(
        xlim=(-0.5, 4.5),
        ylim=(7.5, -0.5),
        yticks=range(8),
        yticklabels=[s + " " + k for s in labels for k in ["in", "out"]],
        xticks=range(5),
        xticklabels=pd.to_datetime(rows.date).dt.strftime("%b %y"),
        xlabel="Red = positive    Blue = negative    × = inconclusive",
    )
    return fig


def tails(fits, counts):
    from scipy.stats import johnsonsu, norm, t

    fig, (a, b) = canvas()
    title(a, "Fitted daily returns  /  left tail")
    for model, law, color in zip(
        ["Gaussian", "Student", "Johnson SU"], [norm, t, johnsonsu], COLORS
    ):
        row = fits.query("series=='daily' and model==@model").iloc[0]
        args = row[["shape1", "shape2"]].dropna().tolist()
        z = np.linspace(-0.065, -0.01, 120)
        a.semilogy(
            z * 100,
            law.cdf(z, *args, loc=row["loc"], scale=row.scale),
            color=color,
            label=model,
            lw=2,
        )
    a.set(xlabel="Daily log return (%)", ylabel="Probability at or below return")
    a.legend(frameon=False)
    title(b, "5% lower barrier  /  crossing frequency")
    g = counts.query("side=='down' and distance_pct==5").sort_values("h")
    for key, label, color in zip(
        ["terminal", "weekly", "daily", "range"],
        ["Terminal", "Weekly", "Daily", "High / low"],
        COLORS,
        strict=True,
    ):
        b.plot(g.h, 100 * g[key], "o-", label=label, color=color, lw=2)
    b.set(xticks=g.h, xlabel="Sessions", ylabel="Historical frequency (%)")
    b.legend(frameon=False, fontsize=8, ncol=2, loc="lower right")
    return fig


def reliability(g, delta):
    fig, (a, b) = canvas()
    title(a, "Down-and-out put  /  Delta")
    d = delta.query("side=='down' and right=='put' and leg=='out'").iloc[0]
    a.axvline(0, color=INK, lw=1)
    a.axvline(d.reference, color=BLUE, ls="--", label="Discrete quadrature")
    for j, (v, se) in enumerate(
        [(d.value, abs((d.value - d.reference) / d.ratio)), (d.pooled, d.pooled_se)]
    ):
        a.errorbar(v, j, xerr=1.96 * se, color=[RED, TEAL][j], fmt="o", capsize=5, lw=2)
    a.set(
        yticks=[0, 1],
        yticklabels=["8,192", "262,144"],
        ylim=(1.65, -0.55),
        xlabel="Delta with nominal 95% sampling interval",
        ylabel="Paths",
    )
    a.legend(frameon=False, loc="lower left", fontsize=9)
    title(b, "Gamma noise  /  fixed barrier")
    d = g.query("obs==21 and distance==5").groupby("bump").gamma_se.median()
    b.bar(range(len(d)), d, color=TEAL, width=0.58)
    b.set(
        xticks=range(len(d)),
        xticklabels=d.index,
        xlabel="Spot bump in points",
        ylabel="Median Gamma standard error",
    )
    return fig

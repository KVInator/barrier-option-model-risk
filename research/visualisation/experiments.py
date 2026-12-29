"""Figures for the fixed research controls and the selected scenario."""

import numpy as np

from research.visualisation.notebook_figures import BLUE, INK, RED, TEAL, canvas, title


def twins():
    fig, axes = canvas()
    for ax, values in zip(
        axes, ([100, 96, 92, 99, 104, 110], [100, 96, 88, 99, 104, 110]), strict=True
    ):
        s = np.asarray(values)
        hit = np.flatnonzero(s <= 90)
        title(ax, "Knocked out · payoff 0" if hit.size else "Survives · payoff 10")
        ax.axhspan(84, 90, color="#FFF1EB")
        ax.axhline(90, color=RED, ls="--", label="Barrier 90")
        ax.axhline(100, color=INK, ls=":", label="Strike 100")
        ax.plot(s, "o-", color=TEAL, lw=2)
        ax.scatter(hit, s[hit], color=RED, s=90, zorder=4)
        ax.set(xlabel="Observation", ylabel="Spot", ylim=(84, 114))
        ax.legend(frameon=False, loc="upper left")
    return fig


def paths(case, trace):
    fig, (a, b) = canvas()
    title(a, "First simulated trajectory")
    title(b, "Annual variance state")
    for (name, x), color in zip(trace.groupby("model"), [TEAL, BLUE], strict=True):
        t = x.step * case.days / case.steps
        a.plot(t, x.spot, color=color, label=name, lw=1.2)
        b.plot(t, x.variance, color=color, label=name, lw=1.2)
        checks = np.r_[0, list(case.closes(case.monitoring))]
        s = x.spot.to_numpy()[checks]
        hits = np.flatnonzero(
            s <= case.level if case.side == "down" else s >= case.level
        )
        if hits.size:
            i = hits[0]
            a.scatter(
                checks[i] * case.days / case.steps,
                s[i],
                color=color,
                edgecolor="white",
                s=90,
                zorder=4,
            )
    a.axhline(case.level, ls="--", color=RED, label="Barrier")
    for ax in (a, b):
        ax.legend(frameon=False, ncol=3, fontsize=8)
        ax.set_xlabel("Calendar days")
    a.set_ylabel("Spot")
    b.set_ylabel("Variance")
    return fig


def exposure(case, curves):
    fig, axes = canvas(3, 3.4)
    for ax, key in zip(axes, ["price", "delta", "gamma"], strict=True):
        title(ax, key.title())
        for (name, g), color in zip(curves.groupby("model"), [TEAL, BLUE], strict=True):
            values = g[key]
            err = (1.96 * g[key + "_se"]).where(g[key + "_n"] >= 30)
            ax.plot(g.spot, values, ".-", color=color, label=name)
            ax.fill_between(g.spot, values - err, values + err, alpha=0.14, color=color)
            if key != "price":
                ax.scatter(
                    g.spot[g.crosses],
                    values[g.crosses],
                    marker="x",
                    color=RED,
                    zorder=5,
                )
        if curves.spot.min() <= case.level <= curves.spot.max():
            ax.axvline(case.level, ls="--", color=RED, lw=1)
        ax.set_xlabel("Spot")
    axes[0].legend(frameon=False)
    return fig


def volatility(surface):
    fig, axes = canvas(2)
    for (name, g), ax, color in zip(
        surface.groupby("model"), axes, [TEAL, BLUE], strict=True
    ):
        v = g.drop_duplicates("vol")
        title(
            ax, "BS Vega" if name == "BS" else "Heston initial volatility sensitivity"
        )
        err = (1.96 * v.vega_se).where(v.vega_n >= 30)
        ax.axhline(0, color=INK, lw=0.8)
        ax.plot(100 * v.vol, v.vega, "o-", color=color)
        ax.fill_between(
            100 * v.vol, v.vega - err, v.vega + err, color=color, alpha=0.16
        )
        ax.set(xlabel="Volatility (%)", ylabel="Price change per vol point")
    return fig


def heatmaps(surface):
    fig, axes = canvas()
    for (name, g), ax in zip(surface.groupby("model"), axes, strict=True):
        data = g.pivot(index="vol", columns="spot", values="price")
        title(ax, name + " · option value")
        ax.grid(False)
        im = ax.pcolormesh(
            data.columns,
            100 * data.index,
            data,
            shading="nearest",
            vmin=0,
            vmax=max(surface.price.max(), 1e-10),
            cmap="viridis",
        )
        ax.set(
            xlabel="Spot",
            ylabel="Flat volatility (%)" if name == "BS" else "Initial volatility (%)",
        )
    fig.colorbar(im, ax=axes.tolist(), label="Price")
    return fig


def convergence(bumps):
    fig, axes = canvas(3, 3.25)
    for ax, (metric, data) in zip(axes, bumps.groupby("metric"), strict=True):
        title(ax, metric.title())
        for (name, g), color in zip(data.groupby("model"), [TEAL, BLUE], strict=True):
            ax.errorbar(
                g.bump,
                g.value,
                yerr=(1.96 * g.se).where(g.nonzero >= 30),
                color=color,
                label=name,
                fmt=".-",
                capsize=3,
            )
        ax.set_xlabel("Volatility bump (decimal)" if metric == "vega" else "Spot bump")
    axes[0].legend(frameon=False)
    return fig


def schedules(frame, steps):
    fig, axes = canvas()
    for ax, key in zip(axes, ["price", "hit"], strict=True):
        title(ax, "Option value" if key == "price" else "Observed hit probability")
        for (model, g), color in zip(
            frame[frame.steps == steps].groupby("model"), [TEAL, BLUE], strict=True
        ):
            ax.errorbar(
                g.rule,
                g[key],
                yerr=g.half95 if key == "price" else None,
                fmt="o",
                label=model,
                color=color,
                capsize=4,
            )
        ax.legend(frameon=False)
    return fig


def historical(cuts):
    fig, (a, b) = canvas()
    x = cuts["fits"]
    title(a, "Point fits · initial volatility")
    a.plot(
        np.arange(len(x)),
        100 * np.sqrt(x.v0),
        color=TEAL,
        lw=1,
        marker="." if len(x) < 10 else None,
    )
    ticks = np.unique(np.linspace(0, len(x) - 1, min(4, len(x))).astype(int))
    a.set_xticks(ticks, x.date.iloc[ticks], fontsize=8)
    a.set_ylabel("Annual volatility (%)")
    title(b, "Mean absolute price gap per 100")
    for key, color, name in [
        ("contract", INK, "Selected leg · all dates"),
        ("regime", BLUE, "VIX band · all legs"),
    ]:
        g = cuts[key]
        b.plot(g.distance, g.mean_abs, "o-", label=name, color=color)
    choice = cuts["selected"]
    b.scatter(
        choice.distance,
        choice.mean_abs,
        s=100,
        edgecolor=RED,
        facecolor="none",
        zorder=4,
    )
    b.set(xlabel="Barrier distance (%)", xticks=[3, 5, 10])
    b.legend(frameon=False, fontsize=9)
    return fig


def comparison(x, y, panels):
    """Paired diagnostic panels sharing one observation key."""
    fig, axes = canvas()
    for ax, (heading, unit, series) in zip(axes, panels, strict=True):
        title(ax, heading)
        for (key, label), color in zip(series, [TEAL, BLUE, RED]):
            ax.plot(x, y[key], "o-", color=color, label=label, ms=4)
        ax.set_ylabel(unit)
        ax.legend(frameon=False, fontsize=8)
        ax.tick_params(axis="x", labelrotation=25, labelsize=8)
    return fig

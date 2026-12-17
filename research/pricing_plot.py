"""Draw the matched-convention comparison from the benchmark export."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def render(data, out, paths):
    frame = data.query("right=='call' and side=='down' and leg=='out'")
    with plt.rc_context(
        {
            "svg.fonttype": "none",
            "svg.hashsalt": "pricing04",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.edgecolor": "#bbc8d0",
            "font.size": 10,
            "text.color": "#18344d",
        }
    ):
        fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.9))
        fig.subplots_adjust(top=0.74, left=0.17, right=0.97, wspace=0.38, bottom=0.24)
        fig.text(
            0.03,
            0.9,
            "Down-and-out call  |  Monitoring effect and simulation error",
            fontsize=18,
            weight="bold",
        )
        fig.text(
            0.03,
            0.815,
            f"30 days   /   spot and strike 100   /   lower barrier 95   /   {paths:,} paths per grid",
        )
        for ax in [a, b]:
            ax.axvline(0, color="#9aafbc", lw=1)
            ax.set_ylim(4.6, -0.6)
        for steps, offset, col in [(5, -0.12, "#bd5726"), (21, 0.12, "#04776f")]:
            g = frame[frame.steps == steps]
            y = np.arange(len(g)) + offset
            a.scatter(
                g.monitoring_effect, y, s=30, color=col, label=f"{steps} observations"
            )
            b.errorbar(
                g.mc_error,
                y,
                xerr=g.se * 1.96,
                color=col,
                fmt="o",
                capsize=3,
                markersize=4,
            )
        a.set_yticks(
            range(len(g)),
            [f"{d}   {v:.1%}" for d, v in zip(g.date, g.vol, strict=True)],
        )
        a.set_title("Discrete minus continuous", loc="left", weight="bold")
        a.legend(loc="upper right", frameon=False, fontsize=9)
        b.set_title("Monte Carlo minus discrete reference", loc="left", weight="bold")
        b.set_yticks([])
        a.set_xlabel("Price difference per 100 spot")
        b.set_xlabel("Pricing error with 95% intervals")
        fig.text(
            0.03,
            0.052,
            "VIX supplies a flat volatility proxy for each historical date. The horizontal scales differ.",
            fontsize=10,
        )
        path = out / "monitoring.svg"
        fig.savefig(path, metadata={"Date": None})
        plt.close(fig)
        path.write_text(
            "\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n"
        )

"""Rebuild the cross-study validation register from published aggregates."""

import json
from pathlib import Path

import pandas as pd

from research.market import digest

ROOT = Path("evidence")


def register(root: Path = ROOT) -> pd.DataFrame:
    rows = []

    def record(area, source, question, criterion, value, status, limit):
        path = root / source
        rows.append(
            [area, question, criterion, value, status, limit, source, digest(path)]
        )

    def meta(path):
        return json.loads((root / path).read_text())

    def read(path):
        return pd.read_csv(root / path)

    p = meta("pricing/run.json")
    q = meta("challenge/run.json")
    calendar = meta("challenge/calendar.json")
    historical = meta("calendar/run.json")
    if (
        not historical["original_inputs"]
        or historical["panel"] != q["panel"]
        or q["panel"] != p["panel"]
        or calendar["panel"] != q["panel"]
        or calendar["archive"] != q["archives"]["pilot"]
        or q["archives"]["repricing"] != meta("price_review/run.json")["archive"]
    ):
        raise ValueError("Evidence lineage mismatch")
    x = meta("full/summary.json")
    record(
        "Inputs",
        "full/summary.json",
        "Are daily closes usable?",
        "Two feeds agree to cents within range",
        f"{x['close_decisions']['unresolved']} unresolved of {x['sessions']}",
        "limited",
        "Exclude affected windows. Feeds can share upstream sources.",
    )
    x = meta("full/diagnostics.json")
    record(
        "Carry",
        "full/diagnostics.json",
        "Does inferred carry survive the quality screen?",
        "Audit parity bands and spot-source sensitivity",
        f"{x['quality']['accepted']} accepted groups and {x['sign_flips']} sign flips",
        "limited",
        "Settlement conventions and Treasury proxy remain uncertain.",
    )
    x = (
        read("passage/crossings.csv")
        .query("h==21 and side=='down' and distance_pct==5")
        .iloc[0]
    )
    record(
        "First passage",
        "passage/crossings.csv",
        "Can terminal losses substitute for touching?",
        "Compare the same 21-session windows at 5% down",
        f"{x.terminal:.2%} terminal vs {x.daily:.2%} daily close vs {x.range:.2%} range",
        "limited",
        "High and low do not reveal the time or order of crossings.",
    )
    x = read("challenge/boundaries.csv")
    record(
        "Physical laws",
        "challenge/boundaries.csv",
        "Do innovation fits remain interior?",
        "Flag any fitted parameter within 1e-5 of a bound",
        f"{x.student.sum()} Student and {x.su.sum()} SU fixed flags in {len(x)} fits",
        "limited",
        "Bounded events only. Neither log law supplies a finite exponential moment.",
    )
    x = read("challenge/paired.csv").query(
        "block==42 and contrast=='Student EWMA' and loss=='brier'"
    )
    n = x[x["sample"].str.startswith("omit")].high.ge(0).sum()
    record(
        "Forecasts",
        "challenge/paired.csv",
        "Does SU EWMA consistently beat Student EWMA?",
        "Upper paired 95% endpoint below zero across year omissions",
        f"{n} omissions fail the screen",
        "limited",
        "Overlapping dates and exploratory selection preclude a universal ranking.",
    )
    x = read("challenge/platform.csv")
    record(
        "Portability",
        "challenge/platform.csv",
        "Are public scores identical across platforms?",
        "Maximum absolute cell Brier difference",
        f"{x.brier.max():.6g}",
        "limited",
        "Retain platform-specific Monte Carlo results.",
    )
    if p["max_analytical_error"] > 1e-10 or p["max_pathwise_parity_error"] > 1e-10:
        raise ValueError("BS reference or parity failed")
    record(
        "BS analytics",
        "pricing/run.json",
        "Do continuous prices agree with QuantLib?",
        "Absolute difference below 1e-10 for numerical agreement",
        f"{p['max_analytical_error']:.3g} maximum over {p['continuous_sweep']} contracts",
        "checked",
        "Continuous monitoring and zero rebate only.",
    )
    record(
        "BS Monte Carlo",
        "pricing/run.json",
        "Do matched discrete references lie in sampling intervals?",
        "Count nominal 95% intervals and check pathwise parity",
        f"{p['intervals_covering']}/{p['reported_intervals']} covered and {p['max_pathwise_parity_error']} max parity error",
        "checked",
        "Dependent contracts. Coverage is descriptive.",
    )
    x = meta("convergence/run.json")
    record(
        "Bridge",
        "convergence/run.json",
        "Are complementary bridge weights consistent?",
        "Compare with simulated vanilla on each path",
        f"{x['max_bridge_parity_error']:.3g} max residual across {x['simulations']} runs",
        "checked",
        "Conditional crossing under constant volatility only.",
    )
    x = meta("heston/run.json")
    record(
        "Heston simulation",
        "heston/run.json",
        "Do sampling intervals absorb time error?",
        "Compare nominal 95% intervals with Fourier values",
        f"{x['covered']}/{x['reported']} covered",
        "limited",
        "Require grid refinement. Sampling SE omits discretisation.",
    )
    x = read("historical_review/overall.csv")
    record(
        "Calibration",
        "historical_review/overall.csv",
        "Can both objectives reproduce numerical controls?",
        "Repricing and refinement below 0.001 SPX points on retained fits",
        f"Maximum {x.gap.max():.6g} gap and {x.change.max():.6g} refinement",
        "checked" if max(x.gap.max(), x.change.max()) < 0.001 else "open",
        "Separate numerical stability from held-out midpoint error.",
    )
    x = meta("historical_review/run.json")
    record(
        "Selection",
        "historical_review/run.json",
        "Are objectives comparable?",
        "Require successful fits on both sides",
        f"{x['matched']} matched dates and {x['failed']} failed fits",
        "limited",
        "Retain failures and describe selection.",
    )
    x = read("robustness/mesh.csv")
    record(
        "PDE",
        "robustness/mesh.csv",
        "Do independent knockout controls pass?",
        "0.005 constant and 0.01 Heston per 100 spot",
        f"{x.stable.sum()}/{len(x)} stable",
        "checked" if x.stable.all() else "open",
        "Absolute checks cannot establish accuracy for tiny legs.",
    )
    x = read("robustness/budget.csv")
    record(
        "Model gap",
        "robustness/budget.csv",
        "Can the difference be separated from numerical movement?",
        "Use the frozen seed and grid decision rule",
        f"{x.resolved.sum()}/{len(x)} resolved and median sampling slope {x.slope.median():.3f}",
        "limited",
        "Calibration and observation changes share a baseline.",
    )
    x = meta("price_review/run.json")["original"]
    record(
        "Historical prices",
        "price_review/run.json",
        "Does in-out parity hold after repricing?",
        "Pathwise equality and complete contract sets",
        f"{x['max_parity']} maximum error over {x['core']} core rows with {x['sparse_core']} sparse",
        "limited",
        "No direct exotic quote benchmark.",
    )
    record(
        "Measure comparison",
        "challenge/run.json",
        "Are event and contract samples aligned?",
        "Match all included dates and count schedule differences",
        f"{q['included']}/{q['requested']} retained and {q['mismatch_dates']} count differences",
        "limited",
        "A Q minus P spread cannot identify a risk premium.",
    )
    record(
        "Attribution",
        "challenge/run.json",
        "Does activation plus conditional payoff recover price gaps?",
        "Absolute residual below 1e-10 per 100 on supported rows",
        f"{q['max_split_error']:.3g} maximum on {q['supported']}/{q['contracts']}",
        "checked" if q["max_split_error"] <= 1e-10 else "open",
        "Identity only. Thin legs have no conditional split.",
    )
    x = read("calendar/gaps.csv").query("quarters==4")
    fine = x.query("sub==8")
    coarse = x.query("sub==4")
    record(
        "Calendar",
        "calendar/gaps.csv",
        "Does monitoring change the estimated model ordering?",
        "Compare both schedules on the same paths at each resolution",
        f"{fine.reversals.sum()} fine and {coarse.reversals.sum()} coarse reversals in {fine.dates.sum()} comparisons",
        "limited",
        "Selected dates only. Small gaps can change sign within sampling error.",
    )
    x = read("calendar/sensitivity.csv")
    record(
        "Expiry screening",
        "calendar/sensitivity.csv",
        "Do non-session expiries drive the 5% gap?",
        "Remove only inconsistent expiries and retain original estimates",
        f"{int(x.dates.iloc[0] - x.dates.iloc[1])} exclusions and {x[['down', 'up']].diff().abs().max().max():.6g} maximum probability movement",
        "limited",
        "Vendor fields agree. Sunday settlement remains unverified.",
    )
    r = read("calendar/replay.csv").iloc[-1]
    record(
        "BS replay",
        "calendar/replay.csv",
        "Does the selected miss persist on fresh draws?",
        "Exact 95% binomial interval for pooled fresh streams",
        f"{int(r.hits)} hits in {int(r.paths)} paths against {r.reference:.7f}",
        "checked" if r.low <= r.reference <= r.high else "open",
        "Original checkpoint inputs. Conditional test of one simulation.",
    )
    x = read("closure/register.csv")
    record(
        "Hedge ratios",
        "closure/register.csv",
        "Are knockout sensitivities numerically stable?",
        "Compare mesh movement and paired stencil noise",
        f"{(x.decision == 'consistent').sum()}/{len(x)} consistent and {(x.decision == 'unresolved').sum()} unresolved",
        "open",
        "Withhold unresolved upper knockout call Gamma from hedging.",
    )
    x = read("closure/shifts.csv")
    record(
        "Stress",
        "closure/shifts.csv",
        "Is refitted surface Vega insensitive to the kappa cap?",
        "Compare cap changes with paired sampling intervals",
        f"{x.outside.sum()}/{x.reported.sum()} outside",
        "limited",
        "Two selected stress dates. Preserve original cap.",
    )
    return pd.DataFrame(
        rows,
        columns=[
            "area",
            "question",
            "criterion",
            "outcome",
            "status",
            "restriction",
            "source",
            "sha256",
        ],
    )


def budget(root: Path = ROOT):
    x = pd.read_csv(root / "robustness/budget.csv")
    cols = [
        "date",
        "side",
        "right",
        "leg",
        "gap",
        "half_width",
        "max_grid_shift",
        "pde_difference",
        "change",
        "spread",
        "feller",
        "monitor",
        "rate",
        "yield_shift",
        "resolved",
    ]
    return x[cols].rename(
        columns={"change": "pde_movement", "half_width": "sampling_half95"}
    )


def verify(root: Path = ROOT):
    for name, calc in [("register", register), ("budget", budget)]:
        pd.testing.assert_frame_equal(
            calc(root), pd.read_csv(root / f"challenge/{name}.csv"), check_exact=True
        )


if __name__ == "__main__":
    dest = Path("scratch/validation-register")
    dest.mkdir(exist_ok=True)
    for name, calc in [("register", register), ("budget", budget)]:
        calc().to_csv(dest / f"{name}.csv", index=False)
    print(register().status.value_counts())

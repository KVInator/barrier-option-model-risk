"""Rebuild the cross-study validation register from published aggregates."""

import json
from pathlib import Path

import pandas as pd

from research.data.market import digest

ROOT = Path("evidence")


class ValidationRegister:
    """Read one evidence tree and preserve the source of each decision."""

    def __init__(self, root: Path):
        self.root = root
        self.rows = []
        self.pricing = self.meta("pricing/run.json")
        self.challenge = self.meta("validation/challenge/run.json")
        self.check_lineage()

    def record(self, area, source, question, criterion, value, status, limit):
        self.rows.append(
            [
                area,
                question,
                criterion,
                value,
                status,
                limit,
                source,
                digest(self.root / source),
            ]
        )

    def meta(self, path):
        return json.loads((self.root / path).read_text())

    def read(self, path):
        return pd.read_csv(self.root / path)

    def check_lineage(self):
        calendar = self.meta("validation/challenge/calendar.json")
        historical = self.meta("first_passage/calendar/run.json")
        if (
            not historical["original_inputs"]
            or historical["panel"] != self.challenge["panel"]
            or self.challenge["panel"] != self.pricing["panel"]
            or calendar["panel"] != self.challenge["panel"]
            or calendar["archive"] != self.challenge["archives"]["pilot"]
            or self.challenge["archives"]["repricing"]
            != self.meta("model_risk/review/run.json")["archive"]
        ):
            raise ValueError("Evidence lineage mismatch")

    def inputs(self):
        summary = self.meta("data/summary.json")
        self.record(
            "Inputs",
            "data/summary.json",
            "Are daily closes usable?",
            "Two feeds agree to cents within range",
            f"{summary['close_decisions']['unresolved']} unresolved of {summary['sessions']}",
            "limited",
            "Exclude affected windows. Feeds can share upstream sources.",
        )
        quality = self.meta("data/diagnostics.json")
        self.record(
            "Carry",
            "data/diagnostics.json",
            "Does inferred carry survive the quality screen?",
            "Audit parity bands and spot-source sensitivity",
            f"{quality['quality']['accepted']} accepted groups and {quality['sign_flips']} sign flips",
            "limited",
            "Settlement conventions and Treasury proxy remain uncertain.",
        )

    def forecasts(self):
        passage = (
            self.read("first_passage/crossings.csv")
            .query("h==21 and side=='down' and distance_pct==5")
            .iloc[0]
        )
        self.record(
            "First passage",
            "first_passage/crossings.csv",
            "Can terminal losses substitute for touching?",
            "Compare the same 21-session windows at 5% down",
            f"{passage.terminal:.2%} terminal vs {passage.daily:.2%} daily close vs {passage.range:.2%} range",
            "limited",
            "High and low do not reveal the time or order of crossings.",
        )
        boundaries = self.read("validation/challenge/boundaries.csv")
        self.record(
            "Physical laws",
            "validation/challenge/boundaries.csv",
            "Do innovation fits remain interior?",
            "Flag any fitted parameter within 1e-5 of a bound",
            f"{boundaries.student.sum()} Student and {boundaries.su.sum()} SU fixed flags in {len(boundaries)} fits",
            "limited",
            "Bounded events only. Neither log law supplies a finite exponential moment.",
        )
        paired = self.read("validation/challenge/paired.csv").query(
            "block==42 and contrast=='Student EWMA' and loss=='brier'"
        )
        misses = paired[paired["sample"].str.startswith("omit")].high.ge(0).sum()
        self.record(
            "Forecasts",
            "validation/challenge/paired.csv",
            "Does SU EWMA consistently beat Student EWMA?",
            "Upper paired 95% endpoint below zero across year omissions",
            f"{misses} omissions fail the screen",
            "limited",
            "Overlapping dates and exploratory selection preclude a universal ranking.",
        )
        platform = self.read("validation/challenge/platform.csv")
        self.record(
            "Portability",
            "validation/challenge/platform.csv",
            "Are public scores identical across platforms?",
            "Maximum absolute cell Brier difference",
            f"{platform.brier.max():.6g}",
            "limited",
            "Retain platform-specific Monte Carlo results.",
        )

    def pricing_checks(self):
        if (
            self.pricing["max_analytical_error"] > 1e-10
            or self.pricing["max_pathwise_parity_error"] > 1e-10
        ):
            raise ValueError("BS reference or parity failed")
        self.record(
            "BS analytics",
            "pricing/run.json",
            "Do continuous prices agree with QuantLib?",
            "Absolute difference below 1e-10 for numerical agreement",
            f"{self.pricing['max_analytical_error']:.3g} maximum over {self.pricing['continuous_sweep']} contracts",
            "checked",
            "Continuous monitoring and zero rebate only.",
        )
        self.record(
            "BS Monte Carlo",
            "pricing/run.json",
            "Do matched discrete references lie in sampling intervals?",
            "Count nominal 95% intervals and check pathwise parity",
            f"{self.pricing['intervals_covering']}/{self.pricing['reported_intervals']} covered and {self.pricing['max_pathwise_parity_error']} max parity error",
            "checked",
            "Dependent contracts. Coverage is descriptive.",
        )
        convergence = self.meta("pricing/convergence/run.json")
        self.record(
            "Bridge",
            "pricing/convergence/run.json",
            "Are complementary bridge weights consistent?",
            "Compare with simulated vanilla on each path",
            f"{convergence['max_bridge_parity_error']:.3g} max residual across {convergence['simulations']} runs",
            "checked",
            "Conditional crossing under constant volatility only.",
        )
        heston = self.meta("pricing/heston/run.json")
        self.record(
            "Heston simulation",
            "pricing/heston/run.json",
            "Do sampling intervals absorb time error?",
            "Compare nominal 95% intervals with Fourier values",
            f"{heston['covered']}/{heston['reported']} covered",
            "limited",
            "Require grid refinement. Sampling SE omits discretisation.",
        )

    def calibration(self):
        fits = self.read("calibration/review/overall.csv")
        self.record(
            "Calibration",
            "calibration/review/overall.csv",
            "Can both objectives reproduce numerical controls?",
            "Repricing and refinement below 0.001 SPX points on retained fits",
            f"Maximum {fits.gap.max():.6g} gap and {fits.change.max():.6g} refinement",
            "checked" if max(fits.gap.max(), fits.change.max()) < 0.001 else "open",
            "Separate numerical stability from held-out midpoint error.",
        )
        history = self.meta("calibration/review/run.json")
        self.record(
            "Selection",
            "calibration/review/run.json",
            "Are objectives comparable?",
            "Require successful fits on both sides",
            f"{history['matched']} matched dates and {history['failed']} failed fits",
            "limited",
            "Retain failures and describe selection.",
        )

    def barriers(self):
        mesh = self.read("validation/robustness/mesh.csv")
        self.record(
            "PDE",
            "validation/robustness/mesh.csv",
            "Do independent knockout controls pass?",
            "0.005 constant and 0.01 Heston per 100 spot",
            f"{mesh.stable.sum()}/{len(mesh)} stable",
            "checked" if mesh.stable.all() else "open",
            "Absolute checks cannot establish accuracy for tiny legs.",
        )
        comparisons = self.read("validation/robustness/budget.csv")
        self.record(
            "Model gap",
            "validation/robustness/budget.csv",
            "Can the difference be separated from numerical movement?",
            "Use the frozen seed and grid decision rule",
            f"{comparisons.resolved.sum()}/{len(comparisons)} resolved and median sampling slope {comparisons.slope.median():.3f}",
            "limited",
            "Calibration and observation changes share a baseline.",
        )
        prices = self.meta("model_risk/review/run.json")["original"]
        self.record(
            "Historical prices",
            "model_risk/review/run.json",
            "Does in-out parity hold after repricing?",
            "Pathwise equality and complete contract sets",
            f"{prices['max_parity']} maximum error over {prices['core']} core rows with {prices['sparse_core']} sparse",
            "limited",
            "No direct exotic quote benchmark.",
        )

    def probabilities(self):
        self.record(
            "Measure comparison",
            "validation/challenge/run.json",
            "Are event and contract samples aligned?",
            "Match all included dates and count schedule differences",
            f"{self.challenge['included']}/{self.challenge['requested']} retained and {self.challenge['mismatch_dates']} count differences",
            "limited",
            "A Q minus P spread cannot identify a risk premium.",
        )
        self.record(
            "Attribution",
            "validation/challenge/run.json",
            "Does activation plus conditional payoff recover price gaps?",
            "Absolute residual below 1e-10 per 100 on supported rows",
            f"{self.challenge['max_split_error']:.3g} maximum on {self.challenge['supported']}/{self.challenge['contracts']}",
            "checked" if self.challenge["max_split_error"] <= 1e-10 else "open",
            "Identity only. Thin legs have no conditional split.",
        )

    def calendar(self):
        gaps = self.read("first_passage/calendar/gaps.csv").query("quarters==4")
        fine = gaps.query("sub==8")
        coarse = gaps.query("sub==4")
        self.record(
            "Calendar",
            "first_passage/calendar/gaps.csv",
            "Does monitoring change the estimated model ordering?",
            "Compare both schedules on the same paths at each resolution",
            f"{fine.reversals.sum()} fine and {coarse.reversals.sum()} coarse reversals in {fine.dates.sum()} comparisons",
            "limited",
            "Selected dates only. Small gaps can change sign within sampling error.",
        )
        sensitivity = self.read("first_passage/calendar/sensitivity.csv")
        self.record(
            "Expiry screening",
            "first_passage/calendar/sensitivity.csv",
            "Do non-session expiries drive the 5% gap?",
            "Remove only inconsistent expiries and retain original estimates",
            f"{int(sensitivity.dates.iloc[0] - sensitivity.dates.iloc[1])} exclusions and {sensitivity[['down', 'up']].diff().abs().max().max():.6g} maximum probability movement",
            "limited",
            "Vendor fields agree. Sunday settlement remains unverified.",
        )
        replay = self.read("first_passage/calendar/replay.csv").iloc[-1]
        self.record(
            "BS replay",
            "first_passage/calendar/replay.csv",
            "Does the selected miss persist on fresh draws?",
            "Exact 95% binomial interval for pooled fresh streams",
            f"{int(replay.hits)} hits in {int(replay.paths)} paths against {replay.reference:.7f}",
            "checked" if replay.low <= replay.reference <= replay.high else "open",
            "Original checkpoint inputs. Conditional test of one simulation.",
        )

    def sensitivities(self):
        decisions = self.read("greeks/closure/register.csv")
        self.record(
            "Hedge ratios",
            "greeks/closure/register.csv",
            "Are knockout sensitivities numerically stable?",
            "Compare mesh movement and paired stencil noise",
            f"{(decisions.decision == 'consistent').sum()}/{len(decisions)} consistent and {(decisions.decision == 'unresolved').sum()} unresolved",
            "open",
            "Withhold unresolved upper knockout call Gamma from hedging.",
        )
        shifts = self.read("greeks/closure/shifts.csv")
        self.record(
            "Stress",
            "greeks/closure/shifts.csv",
            "Is refitted surface Vega insensitive to the kappa cap?",
            "Compare cap changes with paired sampling intervals",
            f"{shifts.outside.sum()}/{shifts.reported.sum()} outside",
            "limited",
            "Two selected stress dates. Preserve original cap.",
        )


def register(root: Path = ROOT) -> pd.DataFrame:
    report = ValidationRegister(root)
    report.inputs()
    report.forecasts()
    report.pricing_checks()
    report.calibration()
    report.barriers()
    report.probabilities()
    report.calendar()
    report.sensitivities()
    return pd.DataFrame(
        report.rows,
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
    comparison = pd.read_csv(root / "validation/robustness/budget.csv")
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
    return comparison[cols].rename(
        columns={"change": "pde_movement", "half_width": "sampling_half95"}
    )


def verify(root: Path = ROOT):
    for name, calc in [("register", register), ("budget", budget)]:
        pd.testing.assert_frame_equal(
            calc(root), pd.read_csv(root / f"validation/challenge/{name}.csv"), check_exact=True
        )


if __name__ == "__main__":
    dest = Path("scratch/validation-register")
    dest.mkdir(exist_ok=True, parents=True)
    report = register()
    report.to_csv(dest / "register.csv", index=False)
    budget().to_csv(dest / "budget.csv", index=False)
    print(report.status.value_counts())

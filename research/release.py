"""Check the frozen study and independently replay selected release controls."""

import argparse
import json
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import pandas as pd

from research.chains import Archive
from research.market import digest
from research.workbook import NotebookRun, prepare, record

EVIDENCE = Path("evidence")


def inventory():
    return {str(p): digest(p) for p in sorted(EVIDENCE.rglob("*")) if p.is_file()}


def verify_files(expected, actual):
    changed = sorted(
        k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k)
    )
    if changed:
        raise ValueError(f"Evidence drift in {len(changed)} files: {changed[:5]}")


def parity(prices):
    """Reconstruct complementary prices without reading the engine's parity flag."""
    for metric in ("continuous", "discrete", "mc"):
        table = prices.pivot(
            index=["date", "steps", "right"], columns=["side", "leg"], values=metric
        )
        vanilla = table["none", "vanilla"]
        for side in ("down", "up"):
            np.testing.assert_allclose(
                table[side, "in"] + table[side, "out"],
                vanilla,
                atol=1e-10,
                rtol=0,
                equal_nan=False,
            )
    inside = prices.query("leg=='in'")
    if (inside.discrete > inside.continuous + 1e-10).any():
        raise ValueError("Discrete knock-in exceeds continuous price")


def reconcile():
    verify_files(json.loads(Path("config/evidence.json").read_text()), inventory())
    panel = prepare("published").verify()
    ledger = pd.read_csv(EVIDENCE / "price_review/ledger.csv").set_index(
        "date", verify_integrity=True
    )
    population = (
        pd.read_csv(EVIDENCE / "population/points.csv")
        .query("scenario=='points'")
        .set_index("date", verify_integrity=True)
    )
    eligible = ledger[
        ledger.reason.isin(["original", "alternative", "No eligible central contract"])
    ]
    pd.testing.assert_index_equal(
        population.index.sort_values(), eligible.index.sort_values()
    )
    priced = eligible[eligible.reason != "No eligible central contract"]
    if (
        len(ledger) != 2768
        or len(priced) != 2670
        or not population.loc[priced.index, "verification"].eq(priced.reason).all()
    ):
        raise ValueError("Changed historical selection")
    cells = pd.read_csv(EVIDENCE / "attribution/contracts.csv").set_index(
        ["schedule", "distance", "side", "right", "leg"], verify_integrity=True
    )
    full = (
        pd.read_csv(EVIDENCE / "attribution/samples.csv")
        .set_index("sample")
        .loc["full"]
    )
    if (
        len(cells) != 48
        or not cells.rows.eq(len(priced)).all()
        or cells.rows.sum() != full.rows
    ):
        raise ValueError("Incomplete contract grid")
    for metric in ("signed", "mean_abs", "matched", "vanilla"):
        np.testing.assert_allclose(
            cells[metric].to_numpy().mean(), full[metric], rtol=0, atol=1e-12
        )
    parity(pd.read_csv(EVIDENCE / "pricing/prices.csv"))
    measures = pd.read_csv(EVIDENCE / "challenge/measures.csv")
    np.testing.assert_allclose(
        measures.Heston - measures.BS,
        measures.H_minus_B,
        atol=1e-12,
        rtol=0,
        equal_nan=False,
    )
    payoff = pd.read_csv(EVIDENCE / "challenge/payoff.csv")
    np.testing.assert_allclose(
        payoff.activation + payoff.conditional,
        payoff.common,
        rtol=0,
        atol=1e-12,
        equal_nan=False,
    )
    gaps = pd.read_csv(EVIDENCE / "calendar/gaps.csv")
    np.testing.assert_allclose(
        gaps.actual - gaps.uniform, gaps.change, atol=1e-12, rtol=0, equal_nan=False
    )
    print(
        f"Verified frozen evidence: {len(ledger)} sessions, {len(priced)} priced, {int(full.rows)} rows"
    )
    return panel


def compare_history(folder, pilot):
    fits = pd.read_csv(folder / "objectives.csv")
    if pilot:
        keys = ["date", "objective", "rho_floor"]
        reference = pd.read_csv(EVIDENCE / "history/objectives.csv").set_index(
            keys, verify_integrity=True
        )
        actual = fits.set_index(keys, verify_integrity=True)
        columns = [
            "status",
            "train_n",
            "test_n",
            "test_mae",
            "test_rmse",
            "test_inside",
            "v0",
            "theta",
            "rho",
            "xi",
            "kappa",
        ]
        pd.testing.assert_frame_equal(
            actual[columns].sort_index(),
            reference[columns].sort_index(),
            atol=1e-7,
            rtol=1e-5,
            check_dtype=False,
        )
    else:
        baseline = record(EVIDENCE / "historical_review")
        meta = record(folder)
        if (
            meta["sessions"],
            meta["accepted"],
            meta["failed_fits"],
            meta["attempts"],
        ) != (baseline["sessions"], baseline["accepted"], baseline["failed"], 5432):
            raise ValueError("Historical fit counts changed")
        standard = fits.query("rho_floor==-0.98")
        for objective in ("points", "spread"):
            current = (
                standard[standard.objective == objective]
                .set_index("date", verify_integrity=True)
                .sort_index()
            )
            frozen = pd.read_csv(EVIDENCE / "population" / f"{objective}.csv")
            expected = (
                frozen[frozen.scenario == objective]
                .set_index("date", verify_integrity=True)
                .sort_index()
            )
            pd.testing.assert_index_equal(current.index, expected.index)
            accepted = expected.verification.eq("original")
            if not current.status.eq("accepted").equals(accepted):
                raise ValueError(f"Changed {objective} acceptance")
            columns = ["v0", "kappa", "theta", "xi", "rho"]
            pd.testing.assert_frame_equal(
                current.loc[accepted, columns],
                expected.loc[accepted, columns],
                atol=1e-7,
                rtol=1e-5,
            )


def replay(root, mode, panel, options):
    def run(module, *args):
        start = perf_counter()
        subprocess.run(
            [sys.executable, "-B", "-m", "research." + module, panel, *args],
            cwd=root,
            check=True,
        )
        print(f"{module} elapsed {perf_counter() - start:.2f}s", flush=True)

    if mode == "public":
        run("benchmark")
        pricing = root / "scratch/pricing"
        stats = record(pricing)
        if not (
            stats["max_analytical_error"] < 1e-10
            and stats["max_refinement"] < 1e-8
            and stats["max_pathwise_parity_error"] == 0
        ):
            raise ValueError("Pricing controls failed")
        keys = ["date", "steps", "right", "side", "leg"]

        def prices(folder):
            return (
                pd.read_csv(folder / "prices.csv")
                .set_index(keys, verify_integrity=True)
                .sort_index()
            )

        reference = prices(EVIDENCE / "pricing")
        fresh = prices(pricing)
        parity(fresh.reset_index())
        pd.testing.assert_frame_equal(
            fresh[["continuous", "discrete"]],
            reference[["continuous", "discrete"]],
            atol=1e-8,
            rtol=0,
        )
        if not np.isfinite(fresh[["mc", "se"]]).all().all() or (fresh.se < 0).any():
            raise ValueError("Invalid simulated estimates")
        if (
            (fresh.mc - reference.mc).abs()
            > 6 * np.hypot(fresh.se, reference.se) + 1e-10
        ).any():
            raise ValueError("Review MC movement beyond six combined standard errors")
        print(
            "Maximum MC price movement",
            np.max(np.abs(fresh.mc.to_numpy() - reference.mc.to_numpy())),
        )
        run("probabilities", "public")
        folder = root / "scratch/probability-public"
        if record(folder) != record(EVIDENCE / "probability-public"):
            raise ValueError("Public design changed")

        def scores(path):
            return (
                pd.read_csv(path / "scores.csv")
                .set_index(
                    ["h", "rule", "distance", "side", "model"], verify_integrity=True
                )
                .sort_index()
            )

        old, new = scores(EVIDENCE / "probability-public"), scores(folder)
        cols = ["count", "frequency", "terminal", "recovered"]
        pd.testing.assert_frame_equal(old[cols], new[cols], atol=1e-12, rtol=0)
        if not new.brier.between(0, 1).all():
            raise ValueError("Invalid Brier score")
        movement = (new.brier - old.brier).abs().groupby(level="model").max()
        envelope = (
            pd.read_csv(EVIDENCE / "challenge/platform.csv").set_index("model").brier
        )
        print("Maximum Brier movement", movement.max())
        if (movement > envelope.loc[movement.index] + 1e-10).any():
            raise ValueError(
                "Review Brier movement beyond recorded platform differences"
            )
    else:
        pilot = mode == "pilot"
        run("history", "--options", options, *(["--pilot"] if pilot else []))
        compare_history(
            root / ("scratch/history-pilot" if pilot else "scratch/history"), pilot
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode",
        choices=["offline", "public", "pilot", "history", "published", "interactive"],
    )
    parser.add_argument("--panel", type=Path)
    parser.add_argument("--options", type=Path)
    parser.add_argument("--embedded", action="store_true")
    parser.add_argument("--volatility", type=float)
    args = parser.parse_args()
    if args.volatility is not None and args.mode != "interactive":
        parser.error("--volatility requires interactive mode")
    print(platform.system(), platform.machine(), platform.python_version(), flush=True)
    expected = reconcile()
    if args.mode in ("published", "interactive"):
        output = NotebookRun(args.mode, args.volatility).execute(embedded=args.embedded)
        if not output:
            raise ValueError("Missing final notebook output")
        print(str(output)[:500])
        return
    if args.mode == "offline":
        return
    if not args.panel or not args.panel.is_file() or digest(args.panel) != expected:
        parser.error("Supply --panel with the original audited panel.csv")
    if args.mode != "public":
        if not args.options:
            parser.error("Supply --options pointing to the monthly archive")
        Archive(args.options).select(args.mode == "pilot")
    with TemporaryDirectory() as directory:
        root = Path(directory)
        for name in ("config", "research", "evidence", "scratch/build"):
            source = Path(name).resolve(strict=True)
            (root / name).parent.mkdir(exist_ok=True)
            (root / name).symlink_to(source, target_is_directory=True)
        replay(
            root,
            args.mode,
            args.panel.resolve(),
            args.options.resolve() if args.options else None,
        )


if __name__ == "__main__":
    main()

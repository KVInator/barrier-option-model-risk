"""Audit the frozen Mac outputs without running new simulations."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from research.data.market import digest
from research.pricing.barrier_report import KEY, contrasts, sensitivity, summarize

ROOT = Path("evidence/model_risk/review")


def core_rows(x):
    return x.query(
        "target_days==30 and target_pct==100 and run=='base' and scenario=='points'"
    ).copy()


def review(full, pilot, out):
    with ZipFile(full) as z, ZipFile(pilot) as p:
        meta = json.loads(z.read("run.json"))
        x = pd.read_csv(z.open("normalized.csv"), float_precision="round_trip")
        sample = pd.read_csv(p.open("normalized.csv"), float_precision="round_trip")
        excluded = pd.read_csv(z.open("exceptions.csv"))
        mesh = pd.read_csv(z.open("pde.csv"))
        old = pd.read_csv(
            z.open(
                "primary_relative.csv"
                if "primary_relative.csv" in z.namelist()
                else "alternatives.csv"
            )
        )
        pilot_meta = json.loads(p.read("run.json"))
    if (
        meta["pilot"]
        or not pilot_meta["pilot"]
        or len(sample) != 4320
        or sample.date.nunique() != 40
    ):
        raise ValueError("Wrong pilot or historical archive")
    pd.testing.assert_frame_equal(
        x[x.date.isin(sample.date)].reset_index(drop=True), sample, check_exact=True
    )
    files = {
        "population": "evidence/population/points.csv",
        "spread_population": "evidence/population/spread.csv",
        "manifest": "research/config/optionsdx.csv",
    }
    if any(
        meta[k] != pilot_meta[k] or meta[k] != digest(Path(name))
        for k, name in files.items()
    ):
        raise ValueError("Changed population")
    core = core_rows(x)
    dates = set(pd.read_csv(files["population"]).date)
    missing = dates - set(core.date)
    if (
        missing != set(excluded.date)
        or len(missing) != 45
        or not excluded.reason.eq("No eligible central contract").all()
    ):
        raise ValueError("Unreconciled exclusions")
    if (
        len(x) != 287376
        or x.duplicated(KEY + ["scenario", "run"]).any()
        or len(core) != 128160
        or not core.groupby("date").size().eq(48).all()
    ):
        raise ValueError("Incomplete grid")
    if (
        not np.isfinite(
            x[
                [
                    "heston100",
                    "bs100",
                    "matched_bs100",
                    "gap100",
                    "matched100",
                    "repricing100",
                    "residual100",
                    "se100",
                ]
            ]
        )
        .all()
        .all()
    ):
        raise ValueError("Non-finite price or error")
    expected = np.where(
        (x.positive >= 30) & (x.se100 > 0), 1.95996398454 * x.se100, np.nan
    )
    np.testing.assert_allclose(x.half95, expected, atol=1e-12, rtol=0)
    if len(mesh) != 20 or mesh.duplicated(KEY).any() or not mesh.se100.gt(0).all():
        raise ValueError("Invalid mesh controls")
    np.testing.assert_allclose(
        mesh.mc100 - mesh.pde100, mesh.difference, rtol=0, atol=1e-12
    )
    for field, bs in [("gap100", "bs100"), ("matched100", "matched_bs100")]:
        np.testing.assert_allclose(x.heston100 - x[bs], x[field], atol=1e-10, rtol=0)
    np.testing.assert_allclose(
        x.gap100, x.matched100 + x.repricing100, atol=1e-10, rtol=0
    )
    pairs = x.groupby(KEY[:-1] + ["scenario", "run"])
    if not pairs.size().eq(2).all() or set(x.leg) != {"in", "out"}:
        raise ValueError("Broken in/out pair")
    np.testing.assert_allclose(
        pairs.matched100.sum(), pairs.residual100.first(), atol=1e-8, rtol=0
    )
    out.mkdir(parents=True, exist_ok=True)
    primary = sensitivity(x, False)
    pd.testing.assert_frame_equal(primary[old.columns], old, rtol=1e-10, atol=1e-12)
    primary.to_csv(out / "primary_relative.csv", index=False)
    sensitivity(x, True).to_csv(out / "alternatives.csv", index=False)
    changes = contrasts(x, True)
    variants = changes[changes.scenario.str.contains("_")]
    expected = pd.concat(
        [pd.read_csv(files[key]) for key in ("population", "spread_population")]
    )
    refs = expected[expected.scenario.str.contains("_")][["date", "scenario"]].copy()
    count = variants.groupby(["date", "scenario"]).size().rename("rows")
    refs = refs.merge(
        count.reset_index(), how="outer", validate="one_to_one", indicator=True
    )
    if (refs._merge == "right_only").any() or not refs.rows.fillna(0).eq(
        np.where(refs.date.isin(missing), 0, 48)
    ).all():
        raise ValueError("Incomplete sensitivity coverage")
    refs[refs.rows.isna()][["date", "scenario"]].to_csv(
        out / "missing_refits.csv", index=False
    )
    variants.nlargest(20, "change")[
        KEY + ["scenario", "parent", "change", "matched_change"]
    ].to_csv(out / "largest.csv", index=False)
    mesh.assign(standardized=mesh.difference / mesh.se100).to_csv(
        out / "mesh.csv", index=False
    )
    core["sparse"] = core.positive < 30
    core["zero_payoff"] = core.positive == 0
    core["matched_noise"] = core.matched100.abs() <= core.half95
    core["year"] = core.date.str[:4]
    summarize(core, ["schedule", "distance"]).to_csv(out / "core.csv", index=False)
    central = core.query("schedule=='daily' and distance==5")
    summarize(central, ["year"]).to_csv(out / "years.csv", index=False)
    summarize(central, ["side", "right", "leg"]).to_csv(out / "legs.csv", index=False)
    core.groupby(["schedule", "distance"]).agg(
        zeros=("zero_payoff", "sum"),
        sparse=("sparse", "sum"),
        reported=("half95", "count"),
        matched_inside_zero=("matched_noise", "sum"),
    ).to_csv(out / "sampling.csv")
    excluded[["date", "reason"]].to_csv(out / "excluded.csv", index=False)
    stages = pd.read_csv("evidence/calibration/review/exclusions.csv")
    stages = stages[stages.status == "excluded"][["date", "reason"]]
    ledger = pd.concat(
        [
            stages,
            excluded[["date", "reason"]],
            central[["date", "verification"]]
            .drop_duplicates()
            .rename(columns={"verification": "reason"}),
        ]
    ).sort_values("date")
    if ledger.date.nunique() != 2768 or len(ledger) != 2768:
        raise ValueError("Calendar mismatch")
    ledger.to_csv(out / "ledger.csv", index=False)
    result = {
        "archive": digest(full),
        "pilot_archive": digest(pilot),
        "pilot_rows": len(sample),
        "refits_priced": len(variants.drop_duplicates(["date", "scenario"])),
        "zeros": int(core.zero_payoff.sum()),
        "original": meta,
    }
    (out / "run.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("full", type=Path)
    parser.add_argument("pilot", type=Path)
    args = parser.parse_args()
    review(args.full, args.pilot, Path("scratch/price_review"))

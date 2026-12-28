"""Summarise matched model risk without exporting listed strikes or quote panels."""

import json
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

KEY = [
    "date",
    "target_days",
    "target_pct",
    "schedule",
    "distance",
    "right",
    "side",
    "leg",
]


def summarize(x, groups):
    return (
        x.assign(
            total=x.gap100.abs(),
            matched=x.matched100.abs(),
            repricing=x.repricing100.abs(),
        )
        .groupby(groups)
        .agg(
            dates=("date", "nunique"),
            rows=("gap100", "size"),
            signed=("gap100", "mean"),
            mean_abs=("total", "mean"),
            matched_abs=("matched", "mean"),
            repricing_abs=("repricing", "mean"),
            mean_se=("se100", "mean"),
            sparse=("sparse", "sum"),
            intervals=("half95", "count"),
        )
        .reset_index()
    )


def contrasts(x, own):
    ref = x.query("run=='base' and scenario in ['points','spread']").rename(
        columns={"scenario": "parent"}
    )
    other = x[(x.run != "base") | (x.scenario != "points")].copy()
    other["parent"] = "points"
    if own:
        other.loc[other.scenario.str.startswith("spread_"), "parent"] = "spread"
    keys = KEY + ["parent"]
    paired = other.merge(
        ref[keys + ["gap100", "matched100"]],
        on=keys,
        how="left",
        suffixes=("", "_base"),
        validate="many_to_one",
    )
    if paired[["gap100_base", "matched100_base"]].isna().any().any():
        raise ValueError("Missing parent valuation")
    paired["family"] = paired.scenario.str.replace("^(points|spread)_", "", regex=True)
    paired["change"] = (paired.gap100 - paired.gap100_base).abs()
    paired["matched_change"] = (paired.matched100 - paired.matched100_base).abs()
    return paired


def sensitivity(x, own):
    return (
        contrasts(x, own)
        .groupby(["family", "run", "schedule"])
        .agg(
            rows=("change", "size"),
            dates=("date", "nunique"),
            mean_abs_change=("change", "mean"),
            median_change=("change", "median"),
            max_change=("change", "max"),
            matched_change=("matched_change", "mean"),
        )
        .reset_index()
    )


def report(folder, markers, pilot):
    records = [json.loads(m.read_text()) for m in markers]
    dates = [day for record in records for day in record["dates"]]
    if len(set(dates)) != len(dates) or len(dates) != (40 if pilot else 2715):
        raise ValueError("Incomplete date coverage")
    errors = pd.DataFrame(
        [item for r in records for item in r["errors"]],
        columns=[
            "date",
            "scenario",
            "reason",
            "schedule",
            "target_days",
            "target_pct",
            "run",
        ],
    )
    x = pd.concat(
        [pd.read_csv(m.with_suffix(".csv.gz")) for m in markers], ignore_index=True
    )
    if x.duplicated([*KEY, "scenario", "run"]).any():
        raise ValueError("Duplicate contract")
    base = x.query("scenario=='points' and run=='base'")
    core = base.query("target_days==30 and target_pct==100")
    control = core.query("schedule=='daily' and distance==5")
    if control.empty:
        raise ValueError("No central valuations")
    primary = sensitivity(x, False)
    alt = sensitivity(x, True)
    check = x[x.pde100.notna()].copy()
    check["mc100"] = 100 * check.heston / check.spot
    check["difference"] = check.mc100 - check.pde100
    for col in ("heston", "bs", "matched_bs"):
        x[col + "100"] = 100 * x[col] / x.spot
    cols = KEY + [
        "heston100",
        "bs100",
        "matched_bs100",
        "hits",
        "held_out",
        "days",
        "final_change",
        "match_change",
        "scenario",
        "run",
        "verification",
        "paths",
        "obs",
        "steps",
        "seed",
        "gap100",
        "matched100",
        "repricing100",
        "se100",
        "half95",
        "positive",
        "residual100",
        "vanilla_se100",
        "feller",
        "zero",
        "negative",
        "structural_zero",
    ]
    info = {
        "pilot": pilot,
        "population": records[0]["identity"]["evidence/population/points.csv"],
        "spread_population": records[0]["identity"]["evidence/population/spread.csv"],
        "manifest": records[0]["identity"]["config/optionsdx.csv"],
        "requested": len(dates),
        "priced": core.date.nunique(),
        "complete_dates": int(core.groupby("date").size().eq(48).sum()),
        "core": len(core),
        "central": len(control),
        "all_rows": len(x),
        "exceptions": len(errors),
        "max_decomposition_error": float(
            (x.gap100 - x.matched100 - x.repricing100).abs().max()
        ),
        "max_parity": float(x.parity.max()),
        "max_match_refinement": float(x.match_refinement.max()),
        "sparse_core": int(core["sparse"].sum()),
    }
    prior = pd.read_csv("evidence/model_risk/unified/daily.csv")[["date", "mean_abs"]]
    daily = summarize(control, ["date", "verification"])
    overlap = daily.merge(
        prior, on="date", suffixes=("_new", "_prior"), validate="one_to_one"
    )
    overlap["change"] = overlap.mean_abs_new - overlap.mean_abs_prior
    tables = {
        "overlap": overlap,
        "core": summarize(core, ["schedule", "distance"]),
        "cells": summarize(base, KEY[1:]),
        "daily": daily,
        "alternatives": alt,
        "primary_relative": primary,
        "exceptions": errors,
        "pde": check[KEY + ["pde100", "mc100", "difference", "mesh_change", "se100"]],
        "normalized": x[cols],
    }
    temporary = folder.with_suffix(".zip.tmp")
    with ZipFile(temporary, "w", ZIP_DEFLATED) as z:
        for name, df in tables.items():
            file = folder / (name + ".csv")
            df.to_csv(file, index=False)
            z.write(file, file.name)
        meta = folder / "run.json"
        meta.write_text(json.dumps(info, indent=2) + "\n")
        z.write(meta, meta.name)
    temporary.replace(folder.with_suffix(".zip"))
    print(info)

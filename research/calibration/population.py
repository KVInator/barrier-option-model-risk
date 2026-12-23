"""Freeze primary, recovered and independently verified sensitivity parameters."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from research.calibration.calibrate import NAMES
from research.calibration.historical_review import ROOT, audited
from research.data.market import digest


def freeze(history, review, panel, out):
    _, _, fits, _, _ = audited(history, panel)
    original = json.loads((ROOT / "run.json").read_text())
    with ZipFile(review) as archive:
        if (
            json.loads(archive.read("run.json"))["archive"] != digest(history)
            or digest(history) != original["archive"]
        ):
            raise ValueError("Different history")
        inv, variants, quotes = [
            pd.read_csv(archive.open(x + ".csv"), float_precision="round_trip")
            for x in ("inversion", "refits", "quotes")
        ]
    keys = ["date", "objective"]
    flagged = pd.read_csv(ROOT / "targets.csv")
    expected = flagged.query("near or failed")
    if (
        len(inv) != 61
        or set(map(tuple, inv[keys].values)) != set(map(tuple, expected[keys].values))
        or not inv.status.eq("verified").all()
        or not inv[["gap", "change"]].apply(lambda s: s.between(0, 0.001)).all().all()
    ):
        raise ValueError("Incomplete inversion review")
    if (
        len(variants) != 348
        or variants.duplicated(keys + ["scenario"]).any()
        or variants.status.eq("verified").sum() != 344
    ):
        raise ValueError("Unexpected refits")
    recovered = fits.status.eq("failed")
    if not set(map(tuple, fits.loc[recovered, keys].values)) == set(
        map(tuple, inv.loc[inv.failed_strikes.eq(1), keys].values)
    ):
        raise ValueError("Unverified recovery")
    fits["verification"] = np.where(recovered, "alternative", "original")
    fits["scenario"] = fits.objective
    alternatives = variants.query("status=='verified'").copy()
    alternatives["scenario"] = alternatives.objective + "_" + alternatives.scenario
    alternatives["verification"] = "sensitivity"
    book = pd.concat([fits, alternatives], ignore_index=True)
    if (
        not np.isfinite(book[NAMES]).all().all()
        or book.duplicated(["date", "scenario"]).any()
    ):
        raise ValueError("Invalid parameters")
    quotes["hits"] = quotes.n * quotes.inside
    quotes["error"] = quotes.n * quotes.mae
    grouped = quotes.groupby(keys)[["n", "hits", "error"]].sum()
    old = fits[~recovered].set_index(keys)
    if not grouped.index.equals(old.sort_index().index):
        raise ValueError("Different quote sample")
    np.testing.assert_allclose(
        grouped.error / grouped.n, old.sort_index().test_mae, rtol=0, atol=1e-10
    )
    np.testing.assert_allclose(
        grouped.hits / grouped.n, old.sort_index().test_inside, rtol=0, atol=1e-10
    )
    out.mkdir(exist_ok=True, parents=True)
    quotes["year"] = quotes.date.str[:4]
    cells = quotes.groupby(["year", "objective", "tenor", "wing"]).agg(
        n=("n", "sum"),
        width_bp=("width_bp", "median"),
        hits=("hits", "sum"),
        error=("error", "sum"),
    )
    cells.assign(inside=cells.hits / cells.n, mae=cells.error / cells.n).to_csv(
        out / "quotes.csv"
    )
    inv.to_csv(out / "inversion.csv", index=False)
    variants.to_csv(out / "refits.csv", index=False)
    for label, g in book.groupby("objective"):
        g[["date", "scenario", "verification", *NAMES]].to_csv(
            out / (label + ".csv"), index=False
        )
    (out / "run.json").write_text(
        json.dumps(
            {
                "history": digest(history),
                "review": digest(review),
                "panel": digest(panel),
                "sessions": fits.date.nunique(),
                "verified_refits": len(alternatives),
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("history", "review", "panel"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    freeze(args.history, args.review, args.panel, Path("scratch/population"))

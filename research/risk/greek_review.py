"""Reconcile archived estimates, finite bumps and independently refitted surfaces."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from research.data.market import digest
from research.risk.risk_tables import KEY


def surface(values, fits):
    values = values[values.metric != "price"]
    keys = ["date", "distance", "side", "right", "leg", "bump"]
    x = values.pivot(index=keys, columns="metric", values="value").reset_index()
    np.testing.assert_allclose(x.surface - x.initial_vol, x.difference, atol=1e-10)
    x = x.merge(
        values.query("metric=='difference'")[keys + ["half95"]], validate="one_to_one"
    )
    if len(x) * 3 != len(values) or len(x) != 24 * x.groupby(["date", "bump"]).ngroups:
        raise ValueError("Missing Vega legs")
    fits = fits.copy()
    if "width" not in fits:
        fits["width"] = 0.01
    flags = []
    for (date, width), g in fits.groupby(["date", "width"]):
        if sorted(g.bump) != [-width, 0, width]:
            raise ValueError("Incomplete surface fit")
        flags.append(
            {
                "date": date,
                "bump": width,
                "boundary": g.boundary.any(),
                "excluded": g.excluded.max(),
            }
        )
    x = x.merge(pd.DataFrame(flags), how="left", validate="many_to_one")
    if x.boundary.isna().any():
        raise ValueError("Missing refit")
    x["opposite"] = x.surface * x.initial_vol < 0
    x["outside"] = x.difference.abs() > x.half95
    return x


def stability(grid):
    x = grid.copy()
    x["flag"] = x.half_move.isna() | (x.move.abs() > x.half_move)
    if not x.flag.equals(x.unresolved):
        raise ValueError("Grid flag mismatch")
    x["sign_change"] = x.value_fine * x.value_repeat < 0
    x["absolute_move"] = x.move.abs()
    return x.groupby(["model", "metric", "bump"], as_index=False).agg(
        rows=("flag", "size"),
        reported=("half_move", "count"),
        flags=("flag", "sum"),
        sign_changes=("sign_change", "sum"),
        median_move=("absolute_move", "median"),
    )


def review(folder, dest):
    dest.mkdir(exist_ok=True, parents=True)

    def save(name, x):
        x.to_csv(dest / (name + ".csv"), index=False)

    with ZipFile(folder / "greeks.zip") as z:

        def read(name):
            return pd.read_csv(z.open(name + ".csv"))

        meta = json.loads(z.read("run.json"))
        if meta["pilot"] or meta["design"] != digest(
            Path("evidence/greeks/design.csv")
        ):
            raise ValueError("Unexpected design")
        x = read("estimates")
        keys = KEY + ["model", "run"]
        if (
            len(x) != meta["rows"]
            or x.duplicated(keys).any()
            or x.date.nunique() != meta["dates"]
        ):
            raise ValueError("Incomplete historical risk archive")
        c = read("controls").query("model=='BS'").copy()
        np.testing.assert_allclose(c.value - c.reference, c.error, atol=1e-11)
        c["miss"] = c.ratio.abs() > 1.95996398454
        c["large"] = c.ratio.abs() > 3
        save("exceptions", c[c.large].sort_values("ratio", key=abs, ascending=False))
        save(
            "coverage",
            c.groupby(["metric", "run"])
            .agg(
                rows=("ratio", "size"),
                reported=("ratio", "count"),
                miss=("miss", "sum"),
                large=("large", "sum"),
            )
            .reset_index(),
        )
        save("stability", stability(read("grid")))
        pairs = read("comparisons").query("metric=='delta' and bump==0.5").copy()
        pairs["absolute"] = (pairs.value_h - pairs.value_bs).abs()
        save(
            "delta",
            pairs.groupby(["schedule", "side", "right", "leg"])
            .absolute.agg(["size", "mean", "median"])
            .reset_index(),
        )
        flips = read("reversals")
        if not (flips.flip == (flips.before * flips.after < 0)).all():
            raise ValueError("Ranking mismatch")
        save(
            "ranking",
            flips.groupby(["schedule", "metric", "bump"])
            .flip.agg(["size", "sum"])
            .reset_index(),
        )
    with ZipFile(folder / "surface.zip") as z:
        fits = pd.read_csv(z.open("fits.csv"))
        save("fits", fits)
        save("surface", surface(pd.read_csv(z.open("vega.csv")), fits))
    meta["archives"] = {f: digest(folder / f) for f in ["greeks.zip", "surface.zip"]}
    (dest / "run.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    review(args.folder, Path("scratch/greek-review"))

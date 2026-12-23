"""Retain the Mac exception trail, including simultaneous numerical flags."""

import sys
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from research.risk.residual import ROOT, assess


def close(folder, dest):
    dest.mkdir(exist_ok=True, parents=True)
    with ZipFile(folder / "residual.zip") as z:
        mc, mesh, bs, streams = [
            pd.read_csv(z.open(n + ".csv")) for n in ("mc", "mesh", "bs", "streams")
        ]
    for r in bs.itertuples():
        sample = streams[(streams.batch < r.paths / 65536) & (streams.leg == r.leg)]
        np.testing.assert_allclose(
            [r.pooled, r.pooled_se],
            [sample.value.mean(), np.linalg.norm(sample.se) / len(sample)],
        )
    bs.to_csv(dest / "bs.csv", index=False)
    checks = pd.concat(
        [
            assess(mc[mc.date == date], g.drop(columns="date")).assign(date=date)
            for date, g in mesh.groupby("date")
        ]
    )
    keys = ["date", "side", "right", "metric"]
    original = pd.read_csv(ROOT / "mesh.csv")[
        keys + ["value_fine", "mesh24", "decision", "value"]
    ].rename(columns={"decision": "prior", "value": "replay"})
    checks = checks.merge(original, on=keys, validate="one_to_one")
    if len(checks) != 40:
        raise ValueError("Incomplete residual review")
    checks["outside"] = checks.gap.abs() > checks.half95_3 + checks.movement
    checks.to_csv(dest / "register.csv", index=False)
    with ZipFile(folder / "expanded-review-surface.zip") as z:
        old, new, shift = [
            pd.read_csv(z.open(n + ".csv")) for n in ("baseline", "fits", "bound_shift")
        ]
        new.merge(
            old,
            on=["date", "width", "bump"],
            suffixes=("_30", "_15"),
            validate="one_to_one",
        ).to_csv(dest / "limits.csv", index=False)
        shift.assign(outside=shift.value.abs() > shift.half95).groupby(
            ["date", "bump"]
        ).agg(
            rows=("value", "size"),
            reported=("half95", "count"),
            outside=("outside", "sum"),
            low=("value", "min"),
            high=("value", "max"),
        ).to_csv(dest / "shifts.csv")
    with ZipFile(folder / "expanded-review-surface-pilot.zip") as z:
        x = pd.read_csv(z.open("fits.csv"))
        x[x.reference_method != "adaptive"].to_csv(dest / "retry.csv", index=False)


if __name__ == "__main__":
    close(Path(sys.argv[1]), Path("scratch/closure"))

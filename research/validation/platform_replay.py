"""Repeat the two December 2019 sampling exceptions without recycling seeds."""

import argparse
import json
import zipfile
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

from research.calibration.calibrate import NAMES
from research.pricing.comparison import crosscheck
from research.validation.replicas import BASE, ROOT, cases, simulate


def repeat():
    date = "2019-12-31"
    row = cases().reset_index().query("date==@date").iloc[0]
    rows = []
    for i in range(32):
        seed = 4000000 + i
        ref = next(
            a
            for a in crosscheck(row, seed + 100)
            if a["right"] == "call" and a["side"] == "down" and a["leg"] == "in"
        )
        mc = (
            simulate(
                (date, row.rate, row[NAMES].values, "qem", 21, 32768, seed, "standard")
            )
            .query("obs==21 and side=='down' and right=='call' and leg=='in'")
            .iloc[0]
        )
        rows.append(
            dict(
                **ref,
                seed=seed,
                mc=mc.mc,
                se=mc.se,
                z=(mc.mc - ref["ql_price"]) / np.hypot(mc.se, ref["ql_se"]),
            )
        )
    pd.DataFrame(rows).to_csv(ROOT / "repeat.csv", index=False)


def reconcile(path):
    rows = []
    with zipfile.ZipFile(path) as archive:
        if json.loads(archive.read("run.json")) != json.loads(
            (BASE / "run.json").read_text()
        ):
            raise ValueError("Different study inputs")
        for file in ["prices", "runs", "terminal", "contrasts", "independent"]:
            local = pd.read_csv(
                BytesIO(archive.read(file + ".csv")), float_precision="round_trip"
            )
            prior = pd.read_csv(BASE / (file + ".csv"), float_precision="round_trip")
            if not local.isna().equals(prior.isna()):
                raise ValueError("Missingness changed")
            for column in prior:
                if prior[column].dtype.kind != "f":
                    pd.testing.assert_series_equal(local[column], prior[column])
                else:
                    error = (local[column] - prior[column]).abs().max()
                    rows.append(
                        {
                            "file": file,
                            "column": column,
                            "n": len(local),
                            "max_change": error,
                        }
                    )
    pd.DataFrame(rows).to_csv(ROOT / "mac.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mac", type=Path)
    args = parser.parse_args()
    ROOT.mkdir(parents=True, exist_ok=True)
    if args.mac:
        reconcile(args.mac)
    repeat()

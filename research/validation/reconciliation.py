"""Audit the pre-patch Mac archive without exporting individual strikes."""

import argparse
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from research.calibration.calibrate import NAMES, Fourier, certify, predict
from research.calibration.quadrature import grid
from research.data.market import digest
from research.pricing.contracts import nonnegative


def reconcile(path: Path, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path) as z:

        def table(folder, name):
            return pd.read_csv(
                z.open(f"scratch/{folder}/{name}.csv"), float_precision="round_trip"
            )

        if json.loads(z.read("scratch/validation9/run.json")) != json.loads(
            Path("evidence/validation/robustness/run.json").read_text()
        ):
            raise ValueError("Baseline mismatch")
        differences = []
        for folder, reference in [
            ("validation9", "validation/robustness"),
            ("contracts-pilot", "model_risk/contracts"),
        ]:
            for file in sorted(Path("evidence", reference).glob("*.csv")):
                if file.stem in {"mac", "design"}:
                    continue
                a = table(folder, file.stem)
                b = pd.read_csv(file, float_precision="round_trip")
                if not a.isna().equals(b.isna()):
                    raise ValueError(f"Layout mismatch {file}")
                for col in a:
                    if a[col].dtype.kind == "f":
                        difference = (a[col] - b[col]).abs().max()
                    else:
                        difference = (
                            ~(a[col].eq(b[col]) | (a[col].isna() & b[col].isna()))
                        ).sum()
                    if difference:
                        differences.append(
                            {
                                "table": file.stem,
                                "column": col,
                                "maximum_or_count": difference,
                            }
                        )
        pd.DataFrame(differences).to_csv(out / "platform.csv", index=False)
        sessions = table("contracts", "sessions")
        daily = table("contracts", "daily")
        design = pd.read_csv("evidence/model_risk/contracts/design.csv")
        if not sessions.date.equals(design.date):
            raise ValueError("Different selection")
        full = design.merge(sessions, on="date", validate="one_to_one").merge(
            daily, on="date", how="left", validate="one_to_one"
        )
        if not full.status.eq("accepted").equals(full.mean_abs.notna()):
            raise ValueError("Invalid coverage")
        full.to_csv(out / "extended.csv", index=False)
        reports = []
        for key in ("contracts-pilot", "contracts"):
            df = table(key, "prices")
            meta = json.loads(z.read(f"scratch/{key}/run.json"))
            if len(df) != meta["rows"] or df.date.nunique() != meta["priced"]:
                raise ValueError("Count mismatch")
            np.testing.assert_allclose(
                df.gap100, 100 * (df.heston - df.bs) / df.spot, atol=1e-12, rtol=0
            )
            new = np.array(
                [nonnegative(r.bs, r.spot, r.structural_zero) for r in df.itertuples()]
            )
            reports.append(
                {
                    **meta,
                    "negatives": int((df.bs < 0).sum()),
                    "adjustments": int((new != df.bs).sum()),
                    "max_adjustment": abs(new - df.bs).max(),
                }
            )
        (out / "archive.json").write_text(
            json.dumps({"archive": digest(path), "samples": reports}, indent=2) + "\n"
        )


def stress(out: Path):
    """Replay the documented short-maturity slice of the 2019 control grid."""
    data = grid().query("days<=35")
    rows = []
    for _, r in (
        pd.read_csv("evidence/validation/mac/feller.csv")
        .query("date=='2019-12-31'")
        .iterrows()
    ):
        params = r[NAMES].to_numpy(float)
        log = {"objective": r.objective, "rows": len(data)}
        certify(data, params, predict(data, Fourier())(params), log)
        rows.append(log)
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out / "stress.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?")
    args = parser.parse_args()
    folder = Path("scratch/reconciliation")
    stress(folder)
    if args.archive:
        reconcile(args.archive, folder)

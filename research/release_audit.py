"""Reconcile the archived 55b0459 Mac runs without changing either baseline."""

import argparse
import ast
import json
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from research.fit_review import KEY, METRICS, baseline, differences
from research.market import digest
from research.stability import OUT, ROOT


def require(ok, label):
    if not ok:
        raise ValueError(label)


def audit(path):
    with ZipFile(path) as z:

        def read(name, pilot=False):
            prefix = (
                "pilot/scratch/history-pilot" if pilot else "history/scratch/history"
            )
            raw = z.read(f"scratch/release/{prefix}/{name}")
            if name.endswith(".json"):
                return json.loads(raw)

            return pd.read_csv(BytesIO(raw))

        full = read("objectives.csv")
        pilot = read("objectives.csv", True)
        meta = read("run.json")
        frozen = json.loads(Path("evidence/history/run.json").read_text())
        for field in ("source", "panel"):
            require(
                meta[field] == read("run.json", True)[field] == frozen[field], field
            )
        sessions = read("sessions.csv").set_index("date", verify_integrity=True)
        ledger = pd.read_csv("evidence/price_review/ledger.csv").set_index("date")
        eligible = ledger.reason.isin(
            ["original", "alternative", "No eligible central contract"]
        )
        require(
            sessions.status.eq("accepted").sort_index().equals(eligible.sort_index()),
            "Session population",
        )
        standard = full[full.rho_floor == -0.98]
        require(len(full) == 5432 and full.status.eq("accepted").all(), "Fit attempts")
        require(
            set(
                full.loc[full.rho_floor != -0.98, KEY].itertuples(
                    index=False, name=None
                )
            )
            == {("2022-12-19", "points", floor) for floor in (-0.95, -0.995)},
            "Correlation controls",
        )
        require(
            len(pilot) == 80 and pilot.status.eq("accepted").all(), "Pilot attempts"
        )
        a = pilot.set_index(KEY, verify_integrity=True)[METRICS]
        require(
            a.equals(standard.set_index(KEY).loc[a.index, METRICS]),
            "Pilot/history mismatch",
        )
        require(
            a.equals(
                pd.read_csv(ROOT / "pilot.csv", float_precision="round_trip")
                .set_index(KEY)
                .loc[a.index, METRICS]
            ),
            "Pilot freeze",
        )
        results = {}
        for small in (True, False):
            table = differences(
                pilot if small else standard, baseline(small)
            ).set_index(KEY)
            details = {
                ast.literal_eval(k): v for k, v in read("recovery.json", small).items()
            }
            flagged = table[table.status != "PASS"]
            require(set(details) == set(flagged.index), "Challenge coverage")
            require(len(details) == (56 if small else 6), "Unexpected challenges")
            expected_status = "NUMERICAL DRIFT" if small else "PENDING RECOVERY"
            require(flagged.status.eq(expected_status).all(), "Unexpected verdict")
            for v in details.values():
                require(
                    all(
                        abs(v["fresh"][metric] - v["original"][metric]) <= 0.001
                        for metric in ("test_mae", "test_rmse")
                    ),
                    "Holdout movement",
                )
                require(
                    all(v[k]["status"] == "verified" for k in ("fresh", "original")),
                    "Independent reference",
                )
                if not small:
                    require(
                        v["verified"]
                        and v["method"] == "exp_sinh_1e-11"
                        and v["max_barrier_change"] == 0,
                        "Recovery",
                    )
            results["pilot" if small else "history"] = {
                "comparisons": len(table),
                "challenged": len(details),
                "max_gap": max(v["fresh"]["gap"] for v in details.values()),
                "max_change": max(v["fresh"]["change"] for v in details.values()),
            }
        near = pd.read_csv("evidence/historical_review/targets.csv").set_index(KEY)
        require(set(near[near.failed].index) == set(details), "Failure keys")
        records = standard.set_index(KEY).loc[list(details)]
        require(
            records.reference_refinement.between(0, 1e-4).all(), "Reference refinement"
        )
        results.update(
            archive=digest(path),
            sessions=len(sessions),
            eligible=int(eligible.sum()),
            near=int(near.near.sum()),
            max_refinement=float(records.reference_refinement.max()),
        )
        return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    report = audit(parser.parse_args().archive)
    OUT.mkdir(exist_ok=True, parents=True)
    (OUT / "audit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)

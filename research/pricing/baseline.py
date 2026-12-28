"""Freeze the Mac replay separately from a single-pass reproduction."""

import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from research.data.market import digest

ROOT = Path("evidence/validation/reconciliation")
FIELDS = ["mean_abs", "max_abs", "rate", "days", "iv", "sparse"]


def reference():
    prior = pd.read_csv(ROOT / "extended.csv").set_index("date")
    replay = pd.read_csv(ROOT / "replay.csv").set_index("date")
    missing = prior.index[prior.status != "accepted"]
    if set(replay.index) != {*missing, "2022-12-19"} or not replay.index.is_unique:
        raise ValueError("Unexpected replay dates")
    result = prior[["stratum", *FIELDS]].copy()
    np.testing.assert_allclose(
        result.loc["2022-12-19", FIELDS].astype(float),
        replay.loc["2022-12-19", FIELDS].astype(float),
        rtol=0,
        atol=1e-12,
    )
    result.loc[missing, FIELDS] = replay.loc[missing, FIELDS]
    result["sample"] = np.where(result.index.isin(missing), "replay", "original")
    if (
        len(result) != 29
        or not result.index.is_unique
        or not np.isfinite(result[FIELDS]).all().all()
    ):
        raise ValueError("Incomplete combined evidence")
    return result


def verify_inputs(meta):
    old = json.loads((ROOT / "archive.json").read_text())["samples"][-1]
    if any(meta[k] != old[k] for k in ("panel", "source", "paths", "pilot")):
        raise ValueError("Different market inputs or path budget")


def freeze(path: Path, out: Path):
    with ZipFile(path) as z:
        meta = json.loads(z.read("run.json"))
        verify_inputs(meta)
        daily = pd.read_csv(z.open("daily.csv"))
        fits = pd.read_csv(z.open("objectives.csv"))
        sessions = pd.read_csv(z.open("sessions.csv"))
        cells = pd.read_csv(z.open("cells.csv"))
    if (meta["requested"], meta["priced"], meta["rows"], cells.rows.sum()) != (
        3,
        3,
        144,
        144,
    ):
        raise ValueError("Incomplete replay")
    if not daily.date.equals(sessions.date) or not sessions.status.eq("accepted").all():
        raise ValueError("Replay coverage mismatch")
    expected = {(d, o, -0.98) for d in daily.date for o in ("points", "spread")}
    expected.update(("2022-12-19", "points", x) for x in (-0.95, -0.995))
    keys = fits[["date", "objective", "rho_floor"]]
    if (
        keys.duplicated().any()
        or set(keys.itertuples(index=False, name=None)) != expected
    ):
        raise ValueError("Missing or duplicate calibration")
    if (
        not fits.status.eq("accepted").all()
        or not fits[["max_reprice", "refinement"]]
        .apply(lambda x: x.between(0, 0.001))
        .all()
        .all()
    ):
        raise ValueError("Uncertified replay")
    out.mkdir(parents=True, exist_ok=True)
    daily.to_csv(out / "replay.csv", index=False)
    fits.to_csv(out / "objectives.csv", index=False)
    (out / "replay.json").write_text(
        json.dumps(dict(meta, archive=digest(path)), indent=2) + "\n"
    )


def compare(frame, daily, meta, folder):
    verify_inputs(meta)
    base = reference()
    central = frame.query(
        "target_days==30 and target_pct==100 and schedule=='daily' and distance==5"
    )
    keys = ["date", "right", "side", "leg"]
    if central.duplicated(keys).any() or not central.groupby("date").size().eq(8).all():
        raise ValueError("Incomplete central legs")
    np.testing.assert_allclose(
        central.gap100,
        100 * (central.heston - central.bs) / central.spot,
        atol=1e-12,
        rtol=0,
    )
    current = daily.set_index("date", verify_integrity=True)
    if (
        not current.index.equals(base.index)
        or not np.isfinite(current[FIELDS]).all().all()
    ):
        raise ValueError("Unified study needs all 29 central observations")
    delta = current[FIELDS] - base[FIELDS]
    delta.to_csv(folder / "changes.csv")
    print("Maximum absolute changes", delta.abs().max().to_dict())


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    freeze(parser.parse_args().archive, Path("scratch/baseline"))

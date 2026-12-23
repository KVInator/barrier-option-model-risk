"""Matched discrete single-barrier experiments under calibrated Heston."""

import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd

from research import BUILD
from research.calibration.calibrate import NAMES
from research.data.market import digest
from research.data.sessions import DATES
from research.pricing.benchmark import snapshot

PATHS = 131072
DISTANCES = (3, 5, 10)
FITS = Path("evidence/validation/snapshots.csv")
BINARY = BUILD / "heston"


def price(case, params, scheme, steps, paths, seed, distances=DISTANCES):
    args = [
        scheme,
        case.spot,
        case.rate,
        case.dividend,
        case.years,
        *params,
        steps,
        paths,
        seed,
        "--barriers",
        case.strike,
        *distances,
    ]
    output = subprocess.check_output(
        [str(BINARY.resolve()), *map(str, args)], text=True
    )
    data = pd.read_csv(StringIO(output), float_precision="round_trip")
    if (
        len(data) != 24 * len(distances)
        or not data.parity.eq(0).all()
        or not np.isfinite(data.select_dtypes("number")).all().all()
    ):
        raise ValueError("Incomplete or invalid barrier run")
    data["distance"] = (100 * (data.level / case.spot - 1).abs()).round(8)
    return data


def scenarios(panel, fits):
    for i, date in enumerate(DATES):
        c = snapshot(panel.loc[date])
        for j, (objective, scheme, bump, grids) in enumerate(
            [
                ("points", "qem", 0, (21, 84, 336)),
                ("points", "fte", 0, (21, 84, 336)),
                ("spread", "qem", 0, (336,)),
                ("points", "qem", -1, (336,)),
                ("points", "qem", 1, (336,)),
            ]
        ):
            fit = fits.loc[(date, objective)]
            params = fit[NAMES].to_numpy(float).copy()
            params[0] = (np.sqrt(params[0]) + bump * 0.01) ** 2
            for n in grids:
                yield (
                    date,
                    c,
                    params,
                    objective,
                    scheme,
                    bump,
                    n,
                    800000 + 10000 * i + 1000 * j + n,
                )


def run(job):
    date, c, p, objective, scheme, bump, n, seed = job
    data = price(c, p, scheme, n, PATHS, seed)
    print(date, objective, scheme, bump, n, flush=True)
    return data.assign(
        date=date,
        objective=objective,
        scheme=scheme,
        bump=bump,
        steps=n,
        seed=seed,
        rate=c.rate,
        **dict(zip(NAMES, p, strict=True)),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--fits", type=Path, default=FITS)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    out = Path("scratch/barriers")
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "run.json"
    marker.unlink(missing_ok=True)
    panel = pd.read_csv(args.panel, index_col="date")
    fits = pd.read_csv(args.fits)
    if "selected" in fits:
        fits = fits[fits.selected]
    fits = fits.set_index(["date", "objective"], verify_integrity=True)
    with ThreadPoolExecutor(args.workers) as pool:
        raw = pd.concat(pool.map(run, scenarios(panel, fits)), ignore_index=True)
    raw.to_csv(out / "paths.csv", index=False)
    from research.pricing.comparison import report

    report(raw, out, PATHS)
    meta = {
        "panel_sha256": digest(args.panel),
        "fits_sha256": digest(args.fits),
        "paths": PATHS,
        "runs": raw.seed.nunique(),
        "prices": len(raw),
        "max_parity": float(raw.parity.max()),
    }
    marker.write_text(json.dumps(meta, indent=2) + "\n")
    print(marker.read_text())


if __name__ == "__main__":
    main()

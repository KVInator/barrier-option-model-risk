"""Reproduce the v0.2 experiment from an audited public or full panel."""

import argparse
import json
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import pandas as pd

from research.data.market import digest
from research.distributions.evaluate import evaluate
from research.distributions.forecast import descriptive, tasks, window
from research.distributions.returns import samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument(
        "--finite-variance",
        action="store_true",
        help="Restrict Student degrees of freedom to at least 2.01",
    )
    args = parser.parse_args()
    data = samples(args.panel)
    minimum = 2.01 if args.finite_variance else 0.5
    out = Path("scratch/finite-study" if args.finite_variance else "scratch/study")
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "run.json"
    marker.unlink(missing_ok=True)
    with Pool(args.workers) as pool:
        logs, blocks = zip(
            *pool.map(partial(window, df_floor=minimum), tasks(data), chunksize=5),
            strict=True,
        )
        fits = pd.DataFrame([row for group in logs for row in group])
        fits.to_csv(out / "fits.csv", index=False)
        pred = pd.concat(blocks)
        pred.to_csv(out / "predictions.csv", index_label="date")
        if not args.finite_variance:
            pd.DataFrame(descriptive(pool, data, 199)).to_csv(
                out / "descriptive.csv", index=False
            )
    evaluate(out)
    if not args.finite_variance:
        from research.visualisation.forecasts import plot

        plot(out, data)
    report = {
        "panel_sha256": digest(args.panel),
        "student_df_floor": minimum,
        "rolling_fits": len(fits),
        "failed": int(fits.failure.ne("").sum()),
        "boundary": int(fits.boundary.sum()),
        "predictions": len(pred),
    }
    marker.write_text(json.dumps(report, indent=2) + "\n")
    print(marker.read_text())


if __name__ == "__main__":
    main()

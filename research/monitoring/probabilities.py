"""Run the public probability panel or join private historical checkpoints."""

import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from research.data.market import digest
from research.monitoring.hit_matching import match
from research.monitoring.passage_scores import matched_tables, summarize
from research.monitoring.physical import History

N = 4096


def publish(panel, mode, tables):
    dest = Path("scratch") / ("probability-" + mode)
    dest.mkdir(exist_ok=True, parents=True)
    if mode == "public":
        events, fits = tables
        summarize(events, N, dest)
        fits.index.name = "session"
        fits.columns = [
            "mu",
            "sigma",
            "df",
            "gamma",
            "delta",
            "raw_mean",
            "raw_sd",
            "scaled_df",
            "scaled_gamma",
            "scaled_delta",
            "scaled_mean",
            "scaled_sd",
            "boundary",
            "scaled_boundary",
        ]
        fits.to_csv(dest / "fits.csv")
        detail = {"events": events}
    else:
        events, c, ledger = tables
        matched_tables(events, c, dest, N)
        ledger.to_csv(dest / "ledger.csv", index=False)
        detail = {
            "events": events,
            "decomposition": c[
                [
                    "date",
                    "side",
                    "distance",
                    "schedule",
                    "right",
                    "leg",
                    "activation",
                    "conditional",
                    "total",
                    "ph",
                    "pb",
                    "mh",
                    "mb",
                    "positive",
                ]
            ],
        }
    meta = {
        "mode": mode,
        "panel": digest(panel),
        "paths": N,
        "dates": events.date.nunique(),
        "rows": len(events),
        "seed_base": 71000000,
    }
    if mode != "public":
        meta.update(
            requested=len(ledger),
            priced=len(c),
            supported=int(c.conditional.count()),
            max_refinement=float(events.refine.max()),
            count_mismatches=int((events.obs != events.observed).sum()),
        )
    (dest / "run.json").write_text(json.dumps(meta, indent=2) + "\n")
    with ZipFile(dest.with_suffix(".zip"), "w", ZIP_DEFLATED) as z:
        for file in sorted(dest.iterdir()):
            if file.suffix in {".csv", ".json"}:
                z.write(file, file.name)
        for name, data in detail.items():
            z.writestr(name + ".csv", data.to_csv(index=False))
    print(meta)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("mode", choices=["public", "pilot", "full"])
    args = parser.parse_args()
    if (
        digest(args.panel)
        != json.loads(Path("evidence/population/run.json").read_text())["panel"]
    ):
        raise ValueError("Expected frozen study panel")
    p = pd.read_csv(args.panel, index_col="date", parse_dates=["date"])
    if args.mode == "public":
        history = History(p)
        events = history.fixed(N)
        tables = (events, pd.DataFrame.from_dict(history.fits, orient="index"))
    else:
        tables = match(p, args.mode == "pilot", N)
    publish(args.panel, args.mode, tables)


if __name__ == "__main__":
    main()

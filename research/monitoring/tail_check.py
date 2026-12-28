"""Challenge physical rare-event forecasts at fixed month-end origins."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from research.data.market import digest
from research.monitoring.passage_scores import losses
from research.monitoring.physical import MODELS, History, frame


def challenge(panel: Path, dest: Path, archive: Path | None = None):
    if (
        digest(panel)
        != json.loads(Path("evidence/first_passage/public/run.json").read_text())["panel"]
    ):
        raise ValueError("Changed study panel")
    p = pd.read_csv(panel, index_col="date", parse_dates=["date"])
    history = History(p)
    origins = [
        i
        for i in np.flatnonzero(history.month)
        if 630 <= i <= len(p) - 22 and p.study_close.iloc[i : i + 22].notna().all()
    ]
    horizons = dict.fromkeys(origins, 21)
    if archive:
        with ZipFile(archive) as z:
            meta = json.loads(z.read("run.json"))
            if meta["panel"] != digest(panel) or meta["mode"] != "full":
                raise ValueError("Wrong matched population")
            events = (
                pd.read_csv(z.open("events.csv"))
                .query("rule=='daily' and distance==10 and side=='down'")
                .sort_values("i")
            )
        if len(events) != 2649 or events.date.duplicated().any():
            raise ValueError("Incomplete tail sample")
        sample = events.groupby(events.date.str[:7]).head(1)
        horizons = dict(zip(sample.i, sample.h, strict=True))
    results = []
    for floor, seed, n in [
        (2.01, 71000000, 4096),
        (2.01, 81000000, 4096),
        (2.01, 81000000, 16384),
        (3.0, 81000000, 16384),
    ]:
        if floor != history.floor:
            history = History(p, floor=floor)
        rows = []
        for i, h in horizons.items():
            paths = history.paths(i, h, n, seed=seed)
            rows.extend(history.events(i, h, paths, [10], {"daily": np.arange(h)}))
        x = frame(rows, p)
        for side, g in x.groupby("side"):
            b, l = losses(g, n)
            for j, m in enumerate(MODELS):
                results.append(
                    [
                        floor,
                        seed,
                        n,
                        side,
                        m,
                        len(g),
                        g.hit.mean(),
                        g[m].mean(),
                        (g[m] == 0).sum(),
                        b[:, j].mean(),
                        l[:, j].mean(),
                    ]
                )
        if seed == 71000000 and not archive:
            fits = pd.read_csv("evidence/first_passage/public/fits.csv")
            for i in fits.session:
                if i not in history.fits:
                    history.paths(i, 1, 1)
            flags = pd.DataFrame.from_dict(
                history.boundaries,
                orient="index",
                columns=["student", "su", "scaled_student", "scaled_su"],
            ).sort_index()
            flags.index.name = "session"
            np.testing.assert_array_equal(flags.index, fits.session)
            for a, b, c in [
                ("student", "su", "boundary"),
                ("scaled_student", "scaled_su", "scaled_boundary"),
            ]:
                np.testing.assert_array_equal(flags[a] | flags[b], fits[c])
            dest.mkdir(parents=True, exist_ok=True)
            flags.to_csv(dest / "boundaries.csv")
    table = pd.DataFrame(
        results,
        columns=[
            "floor",
            "seed",
            "paths",
            "side",
            "model",
            "dates",
            "realised",
            "forecast",
            "zero",
            "brier",
            "logloss",
        ],
    )
    dest.mkdir(parents=True, exist_ok=True)
    table.to_csv(dest / ("matched.csv" if archive else "tails.csv"), index=False)
    print(table.query("side=='down' and model in ['Student','SU EWMA']"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--matched", type=Path)
    args = parser.parse_args()
    challenge(args.panel, Path("scratch/tail-check"), args.matched)

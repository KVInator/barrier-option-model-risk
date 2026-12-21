"""Challenge physical rare-event forecasts at fixed month-end origins."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from research.market import digest
from research.passage_scores import losses
from research.physical import MODELS, History, frame


def challenge(panel: Path, dest: Path):
    if (
        digest(panel)
        != json.loads(Path("evidence/probability-public/run.json").read_text())["panel"]
    ):
        raise ValueError("Changed study panel")
    p = pd.read_csv(panel, index_col="date", parse_dates=["date"])
    history = History(p)
    origins = [
        i
        for i in np.flatnonzero(history.month)
        if 630 <= i <= len(p) - 22 and p.study_close.iloc[i : i + 22].notna().all()
    ]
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
        for i in origins:
            paths = history.paths(i, 21, n, seed=seed)
            rows.extend(history.events(i, 21, paths, [10], {"daily": np.arange(21)}))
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
        if seed == 71000000:
            fits = pd.read_csv("evidence/probability-public/fits.csv")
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
        columns="floor seed paths side model dates realised forecast zero brier logloss".split(),
    )
    table.to_csv(dest / "tails.csv", index=False)
    print(table.query("side=='down' and model in ['Student','SU EWMA']"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    challenge(parser.parse_args().panel, Path("scratch/tail-check"))

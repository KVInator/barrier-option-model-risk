"""Audit archived probabilities against the frozen panel and repricing population."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from research.data.market import digest
from research.monitoring.passage_scores import losses, matched_tables
from research.monitoring.physical import MODELS
from research.risk.dependence import blocks

KEY = ["date", "side", "distance", "rule"]
LEGS = ["date", "side", "distance", "schedule", "right", "leg"]


def load(path: Path, mode: str, panel: str):
    with ZipFile(path) as z:
        meta = json.loads(z.read("run.json"))
        e = pd.read_csv(z.open("events.csv"))
        public = mode == "public"
        keys = KEY + ["h"] if public else KEY
        if (
            meta["mode"] != mode
            or meta["panel"] != panel
            or meta["paths"] != 4096
            or meta["seed_base"] != 71000000
            or meta["rows"] != len(e)
            or meta["dates"] != e.date.nunique()
            or e.duplicated(keys).any()
            or not e[MODELS + ([] if public else ["BS", "Heston"])]
            .apply(lambda s: s.between(0, 1))
            .all()
            .all()
            or not e[["hit", "terminal", "extreme"]].isin([0, 1]).all().all()
            or (e.hit < e.terminal).any()
        ):
            raise ValueError(f"Invalid {mode} events")
        if public:
            scores = pd.read_csv(z.open("scores.csv"))
            return e, scores
        c = pd.read_csv(z.open("decomposition.csv"))
        ledger = pd.read_csv(z.open("ledger.csv"))
        if (
            len(c) != 4 * len(e)
            or c.duplicated(LEGS).any()
            or ledger.date.duplicated().any()
            or not e.groupby("date").size().eq(12).all()
            or set(e.date) != set(ledger.query("status=='included'").date)
            or len(ledger) != meta["requested"]
            or len(c) != meta["priced"]
            or c.conditional.count() != meta["supported"]
            or (e.obs != e.observed).sum() != meta["count_mismatches"]
            or not e.refine.between(0, 1e-7).all()
        ):
            raise ValueError("Incomplete contracts or ledger")
        return e, c, ledger


def paired(x):
    b, l = losses(x, 4096)
    rows = []
    for name, values in [("brier", b), ("logloss", l)]:
        daily = pd.DataFrame(values, columns=MODELS).groupby(x.date.to_numpy()).mean()
        year = daily.index.str[:4].astype(int)
        contrasts = daily.drop(columns="SU EWMA").rsub(daily["SU EWMA"], axis=0)
        samples = {"full": contrasts, "2021-23": contrasts[year >= 2021]}
        for y in year.unique():
            samples[str(y)] = contrasts[year == y]
            samples[f"omit {y}"] = contrasts[year != y]
        for label, data in samples.items():
            for length in (21, 42, 84):
                if len(data) >= 2 * length:
                    rows.append(
                        blocks(data, length, seed=808).assign(
                            sample=label, loss=name, dates=len(data)
                        )
                    )
    return pd.concat(rows)


def check_public(x, scores):
    keys = ["h", "rule", "distance", "side", "model"]
    base = (
        pd.read_csv("evidence/first_passage/public/scores.csv")
        .set_index(keys)
        .sort_index()
    )
    mac = scores.set_index(keys).sort_index()
    pd.testing.assert_index_equal(base.index, mac.index)
    b, l = losses(x, 4096)
    calc = pd.concat(
        [
            x[keys[:-1]].assign(model=m, brier=b[:, j], logloss=l[:, j])
            for j, m in enumerate(MODELS)
        ]
    )
    means = calc.groupby(keys)[["brier", "logloss"]].mean()
    pd.testing.assert_frame_equal(means, mac[means.columns], rtol=0, atol=1e-12)
    np.testing.assert_allclose(
        base[["frequency", "count"]], mac[["frequency", "count"]], atol=1e-12, rtol=0
    )
    return (mac[means.columns] - base[means.columns]).abs().groupby("model").max()


def overlap(pilot, full, keys):
    a = pilot.set_index(keys).sort_index()
    b = full.set_index(keys).loc[a.index]
    pd.testing.assert_frame_equal(a, b, check_exact=True)


def reconcile(e, c, prices):
    x = c.merge(prices, on=LEGS, validate="one_to_one", suffixes=("", "_source"))
    x = x.merge(
        e[KEY + ["BS", "Heston", "paths", "obs"]].rename(columns={"rule": "schedule"}),
        on=LEGS[:4],
        suffixes=("", "_event"),
        validate="many_to_one",
    )
    if (
        len(x) != len(c)
        or not (
            x.positive.eq(x.positive_source)
            & x.paths.eq(x.paths_event)
            & x.obs.eq(x.obs_event)
        ).all()
    ):
        raise ValueError("Incomplete or mismatched price join")
    np.testing.assert_allclose(x.hits / x.paths, x.Heston, rtol=0, atol=1e-14)
    for prob, model in [(x.ph, x.Heston), (x.pb, x.BS)]:
        np.testing.assert_allclose(
            prob, np.where(x.leg == "in", model, 1 - model), rtol=0, atol=1e-14
        )
    np.testing.assert_allclose(x.total, x.gap100, rtol=0, atol=1e-10)
    support = np.minimum.reduce([x.ph * x.paths, x.pb * x.paths, x.positive])
    ok = support >= 30
    for col in ["activation", "conditional", "mh", "mb"]:
        np.testing.assert_array_equal(x[col].notna(), ok)
    y = x[ok]
    np.testing.assert_allclose(
        y.activation + y.conditional, y.total, atol=1e-10, rtol=0
    )
    independent = (y.ph - y.pb) * (y.heston100 / y.ph + y.bs100 / y.pb) / 2
    np.testing.assert_allclose(y.activation, independent, rtol=0, atol=1e-10)
    tables = []
    for n in (30, 50, 100):
        keep = support >= n
        t = x.assign(
            common=x.total.where(keep),
            a=x.activation.where(keep),
            m=x.conditional.where(keep),
        )
        tables.append(
            t.groupby(LEGS[1:])
            .agg(
                rows=("total", "size"),
                supported=("common", "count"),
                overall=("total", "mean"),
                common=("common", "mean"),
                activation=("a", "mean"),
                conditional=("m", "mean"),
            )
            .assign(minimum=n)
        )
    return pd.concat(tables).reset_index(), {
        "max_gap_error": float((x.total - x.gap100).abs().max()),
        "max_split_error": float((y.activation + y.conditional - y.total).abs().max()),
    }


def verify_hits(events, panel, ledger):
    """Rebuild close hits directly from integer price ratios, including expiry."""
    closes = np.rint(panel.study_close.to_numpy() * 100)
    sessions = ledger.set_index("date").sessions
    for (i, rule), g in events.groupby(["i", "rule"]):
        date = panel.date.iloc[i]
        h = int(sessions.loc[date])
        obs = int(g.obs.iloc[0])
        if (
            rule not in ("weekly", "daily")
            or obs < 1
            or h < 1
            or not (g.date.eq(date) & g.h.eq(h) & g.obs.eq(obs)).all()
        ):
            raise ValueError("Unexpected observation window")
        offsets = (
            np.arange(1, h + 1)
            if rule == "daily"
            else np.unique((np.arange(1, obs + 1) * h + obs - 1) // obs)
        )
        if not g.observed.eq(len(offsets)).all():
            raise ValueError("Wrong session count")
        path = closes[i + offsets]
        sign = np.where(g.side == "down", -1, 1)
        level = closes[i] * (100 + sign * g.distance.to_numpy())
        extreme = np.where(sign < 0, path.min(), path.max())
        if not (
            np.array_equal(sign * (100 * extreme - level) >= 0, g.hit)
            and np.array_equal(sign * (100 * path[-1] - level) >= 0, g.terminal)
        ):
            raise ValueError(f"Incorrect passage label on {date}")


def review(root: Path, panel: Path):
    fingerprint = digest(panel)
    if (
        fingerprint
        != json.loads(Path("evidence/population/run.json").read_text())["panel"]
    ):
        raise ValueError("Unexpected panel")
    sources = {m: root / f"probability-{m}.zip" for m in ["public", "pilot", "full"]}
    public, scores = load(sources["public"], "public", fingerprint)
    pilot, pc, pl = load(sources["pilot"], "pilot", fingerprint)
    e, c, ledger = load(sources["full"], "full", fingerprint)
    platform = check_public(public, scores)
    overlap(pilot, e, KEY)
    overlap(pc, c, LEGS)
    overlap(pl, ledger, ["date"])
    archive = root / "repricing.zip"
    if (
        digest(archive)
        != json.loads(Path("evidence/model_risk/review/run.json").read_text())["archive"]
    ):
        raise ValueError("Unexpected historical repricing archive")
    with ZipFile(archive) as z:
        prices = pd.read_csv(z.open("normalized.csv")).query(
            "scenario=='points' and run=='base' and target_days==30 and target_pct==100"
        )
    if set(prices.date) != set(ledger.date) or len(pl) != 40 or len(ledger) != 2670:
        raise ValueError("Incomplete population")
    p = pd.read_csv(panel)
    missing = []
    for r in ledger.itertuples():
        i = p.date.searchsorted(r.date)
        window = p.iloc[i : i + r.sessions + 1]
        bad = window.loc[window.study_close.isna(), "date"].tolist()
        if (
            len(window) != r.sessions + 1
            or window.date.iloc[0] != r.date
            or r.status != ("missing close" if bad else "included")
        ):
            raise ValueError("Invalid exclusion")
        if bad:
            missing.append([r.date, ",".join(bad)])
    verify_hits(e, p, ledger)
    support, checks = reconcile(e, c, prices)
    dest = Path("scratch/probability-review")
    dest.mkdir(exist_ok=True)
    matched_tables(e, c, dest, 4096)
    paired(e).to_csv(dest / "paired.csv", index=False)
    platform.to_csv(dest / "platform.csv")
    support.to_csv(dest / "support.csv", index=False)
    pd.DataFrame(missing, columns=["date", "missing"]).to_csv(
        dest / "excluded.csv", index=False
    )
    summary = dict(
        panel=fingerprint,
        archives={k: digest(v) for k, v in {**sources, "repricing": archive}.items()},
        public=len(public),
        pilot=len(pilot),
        requested=len(ledger),
        included=e.date.nunique(),
        events=len(e),
        contracts=len(c),
        supported=int(c.conditional.count()),
        mismatch_dates=e.loc[e.obs != e.observed, "date"].nunique(),
        max_refinement=e.refine.max(),
        **checks,
    )
    (dest / "run.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--archives", type=Path, default=Path("scratch"))
    args = parser.parse_args()
    review(args.archives, args.panel)

"""Validate an existing audit folder and create a separate quality panel."""

import argparse
import json
from pathlib import Path

import exchange_calendars as xc
import pandas as pd

from research.data.market import digest
from research.data.quality import aggregate, annotate
from research.visualisation.carry_plot import render


def run(folder: Path) -> dict:
    summary = folder / "summary.json"
    meta = json.loads(summary.read_text())
    mode = meta["mode"]
    if mode not in {"pilot", "full"}:
        raise ValueError("Supply a pilot or full options audit")

    def read(name):
        return pd.read_csv(folder / f"{name}.csv", parse_dates=["date"])

    panel, chains, off, carry = map(read, ["panel", "chains", "off_calendar", "carry"])
    carry["expiry"] = pd.to_datetime(carry.expiry)
    start, end = (
        ("2019-01-01", "2019-02-28")
        if mode == "pilot"
        else ("2013-01-01", "2023-12-31")
    )
    cal = xc.get_calendar("XNYS", start=start, end=end)
    dates = cal.sessions_in_range(cal.first_session, cal.last_session)
    if not dates.equals(pd.DatetimeIndex(chains.date)) or off.date.isin(dates).any():
        raise ValueError("Calendar mismatch")
    pd.testing.assert_frame_equal(
        panel[panel.date.isin(dates)].reset_index(drop=True), chains[panel.columns]
    )
    if (
        not (carry.expiry - carry.date).dt.days.eq(carry.days).all()
        or not carry.date.isin(dates).all()
    ):
        raise ValueError("Invalid expiry or session")
    counts = carry.groupby("date").n.sum().reindex(dates, fill_value=0)
    if not (counts.to_numpy() == chains.pairs.fillna(0).to_numpy()).all():
        raise ValueError("Daily screened totals differ")
    checks = {
        "rows": int(chains.rows.sum() + off.rows.sum()),
        "eligible_pairs": int(carry.n.sum()),
        "held_out_pairs": int(carry.held_out.sum()),
        "expiry_status": carry.status.value_counts().to_dict(),
        "off_calendar_sessions": len(off),
        "sessions": len(panel),
        "manifest": digest(Path("research/config/optionsdx.csv")),
    }
    for key, value in checks.items():
        if meta[key] != value:
            raise ValueError(f"Mismatched {key}")
    flagged = annotate(carry, cal.early_closes)
    a = flagged[flagged.status == "accepted"].copy()
    out = Path("scratch") / f"quality-{mode}"
    out.mkdir(parents=True, exist_ok=True)
    flagged.to_csv(out / "classified.csv", index=False)
    groups = {
        "year": a.date.dt.year,
        "maturity": pd.cut(
            a.days,
            [6, 14, 30, 60, 90, 180, 365],
            labels=["7-14", "15-30", "31-60", "61-90", "91-180", "181-365"],
        ),
        "vix": pd.cut(
            a.VIX, [0, 20, 30, float("inf")], labels=["<=20", "20-30", ">30"]
        ),
    }
    for name, group in groups.items():
        aggregate(a, group).to_csv(out / f"{name}.csv", index_label=name)
    render(out, "2013–2023" if mode == "full" else "Jan–Feb 2019")
    metrics = {
        "mode": mode,
        "accepted_dates": int(a.loc[a.quality == "accepted", "date"].nunique()),
        "quality": flagged.quality.value_counts().to_dict(),
        "early_sessions": int(a.loc[a.early_close.eq(True), "date"].nunique()),
        "early_groups": int(a.early_close.sum()),
        "curve_flags": int(a.curve_flag.sum()),
        "jump_flags": int(a.jump_flag.sum()),
        "extremes": int(a.extreme.sum()),
        "negative_vendor": int(a.negative.sum()),
        "negative_cboe": int(a.q_cboe.lt(0).sum()),
        "sign_flips": int(a.sign_flip.sum()),
        "spread_count": int(carry.spread_count.sum())
        if "spread_count" in carry
        else None,
        "audit": checks,
    }
    (out / "diagnostics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(json.dumps(run(parser.parse_args().folder), indent=2))

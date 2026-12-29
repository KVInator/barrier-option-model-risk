"""Run from the repository root after downloading public inputs."""

import argparse
import json
from pathlib import Path

import pandas as pd

from research.data.carry import estimate
from research.data.chains import Archive
from research.data.download import RAW
from research.data.market import digest, reconcile


def split_sessions(
    daily: pd.DataFrame, calendar: pd.DatetimeIndex
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Retain unmatched vendor dates separately, without shifting any marks."""
    match = daily.index.isin(calendar)
    return daily.loc[match], daily.loc[~match]


def run(options: Path | None, pilot: bool) -> dict:
    mode = "public" if options is None else ("pilot" if pilot else "full")
    out = Path("scratch") / mode
    out.mkdir(parents=True, exist_ok=True)
    summary = out / "summary.json"
    summary.unlink(missing_ok=True)
    panel = reconcile(RAW)
    window = panel.loc["2013":"2023"]
    report = {
        "mode": mode,
        "close_decisions": panel.decision.value_counts().to_dict(),
        "usable_returns": int(panel.log_return.count()),
        "missing_curves": int(window.rate_date.isna().sum()),
        "sessions": len(panel),
        "close_disagreements": int(panel.close_gap.ne(0).sum()),
        "max_abs_gap": round(float(panel.close_gap.abs().max()), 2),
        "calibration_sessions": len(window),
        "rate_gaps": int(window.rate_gap.sum()),
        "inputs": {
            name: digest(RAW / name)
            for name in json.loads(Path("research/config/sources.json").read_text())
        },
    }
    if options is not None:
        archive = Archive(options)
        files = archive.select(pilot)
        reference = window.loc["2019-01":"2019-02"] if pilot else window
        counts, estimates, exclusions = [], [], []
        for name in files:
            daily, pairs = archive.inspect(name)
            matched, excluded = split_sessions(daily, reference.index)
            counts.append(matched)
            exclusions.append(excluded)
            estimates.append(
                estimate(pairs.loc[pairs.date.isin(matched.index)], reference)
            )
        stats = pd.concat(counts, verify_integrity=True)
        carry = pd.concat(estimates, ignore_index=True)
        excluded = pd.concat(exclusions, verify_integrity=True)
        excluded.to_csv(out / "off_calendar.csv", index_label="date")
        joined = reference.join(stats)
        joined["vendor_gap"] = joined.spot.round(2) - joined.SPX.round(2)
        joined.to_csv(out / "chains.csv", index_label="date")
        carry.merge(
            joined.reset_index(names="date"),
            on="date",
            validate="many_to_one",
            suffixes=("", "_daily"),
        ).drop(columns=["spot_daily"]).to_csv(out / "carry.csv", index=False)
        accepted = carry.loc[carry.status.eq("accepted")]
        if accepted.empty:
            raise ValueError("No supported parity estimates")
        report.update(
            expiry_status=carry.status.value_counts().to_dict(),
            accepted_sessions=int(accepted.date.nunique()),
            median_accepted_q=float(accepted.implied_q.median()),
            negative_q=int(accepted.implied_q.lt(0).sum()),
            q_range=[float(accepted.implied_q.min()), float(accepted.implied_q.max())],
            median_accepted_mae=float(accepted.mae.median()),
            scored_median_mae=float(carry.mae.median()),
            scored_median_band_fraction=float(carry.band_fraction.median()),
            held_out_pairs=int(carry.held_out.sum()),
            files=len(files),
            rows=int(stats.rows.sum() + excluded.rows.sum()),
            off_calendar_sessions=len(excluded),
            off_calendar_rows=int(excluded.rows.sum()),
            sessions_with_chains=len(stats),
            missing_sessions=len(reference) - len(stats),
            eligible_pairs=int(stats.pairs.sum()),
            off_clock_sessions=int(stats.off_clock.gt(0).sum()),
            manifest=digest(Path("research/config/optionsdx.csv")),
        )
    panel.to_csv(out / "panel.csv", index_label="date")
    summary.write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--options", type=Path)
    parser.add_argument(
        "--pilot", action="store_true", help="Only January and February 2019"
    )
    args = parser.parse_args()
    if args.pilot and not args.options:
        parser.error("--pilot requires --options")
    print(json.dumps(run(args.options, args.pilot), indent=2))

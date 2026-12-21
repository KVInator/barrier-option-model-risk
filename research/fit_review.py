"""Compare replayed fits by key and independently challenge recoveries."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from research.calibrate import NAMES

KEY = ["date", "objective", "rho_floor"]
BASE = Path("evidence")
METRICS = ["train_n", "test_n", "test_mae", "test_rmse", "test_inside", *NAMES]


def baseline(pilot):
    if pilot:
        expected = pd.read_csv(BASE / "history/objectives.csv")
        expected["recovery"] = False
        return expected
    parts = []
    for name in ("points", "spread"):
        data = pd.read_csv(BASE / f"population/{name}.csv")
        parts.append(
            data[data.scenario == name].assign(objective=name, rho_floor=-0.98)
        )
    expected = pd.concat(parts, ignore_index=True)
    expected["recovery"] = expected.verification.eq("alternative")
    return expected


def differences(actual, expected):
    joined = expected.merge(
        actual,
        on=KEY,
        how="outer",
        indicator=True,
        validate="one_to_one",
        suffixes=("_old", ""),
    )
    result = joined[KEY].copy()
    drift = pd.Series(False, index=joined.index)
    for field in METRICS:
        if field not in expected:
            continue
        old, new = joined[field + "_old"], joined[field]
        result[field + "_change"] = new - old
        drift |= ~np.isclose(
            new, old, rtol=0 if field.endswith("_n") else 1e-5, atol=1e-7
        )
    result["status"] = np.where(drift, "NUMERICAL DRIFT", "PASS")
    result.loc[joined.recovery.eq(True), "status"] = "PENDING RECOVERY"
    result.loc[(joined._merge != "both") | (joined.status != "accepted"), "status"] = (
        "REGRESSION"
    )
    return result


def challenge(row, panel, pairs, current, frozen, early):
    from research.calibrate import select
    from research.challenge import reprice

    date = pd.Timestamp(row.date)
    data = select(pairs[pairs.date == date], panel, early)
    params = current[NAMES].to_numpy(float)
    check = reprice(data, params)
    previous = reprice(data, frozen[NAMES].to_numpy(float))
    method = current.reference_method
    stable = method == "adaptive" or (
        method == "exp_sinh_1e-11" and 0 <= current.reference_refinement <= 1e-4
    )
    independent = (
        stable
        and check["status"] == previous["status"] == "verified"
        and all(0 <= current[x] <= 0.001 for x in ("refinement", "max_reprice"))
    )
    parameters = np.allclose(
        params, frozen[NAMES].to_numpy(float), rtol=1e-5, atol=1e-7
    )
    holdout = independent and all(
        abs(check[x] - previous[x]) <= 0.001 for x in ("test_mae", "test_rmse")
    )
    from research.model_risk import price
    from research.reference import Case

    rate = -12 * np.log(panel.loc[date, "df1m"])
    case = Case(100, 100, 95, 105, rate, 0, np.sqrt(params[0]), 30)

    def marks(vector):
        return (
            price(case, vector, "qem", 84, 16384, 981, [5])
            .set_index(["obs", "right", "side", "leg"])
            .mc
        )

    change = (marks(params) - marks(frozen[NAMES].to_numpy(float))).abs().max()
    return {
        "max_barrier_change": float(change),
        "method": method,
        "verified": bool(parameters and holdout),
        "independent": bool(independent),
        "parameters": bool(parameters),
        "holdout": bool(holdout),
        "fresh": check,
        "original": previous,
    }


def pilot_difference(fits):
    """Compare against the re-serialized Mac snapshot at CSV precision."""
    mac = pd.read_csv(BASE / "stability/pilot.csv", float_precision="round_trip")
    expected = mac.set_index(KEY, verify_integrity=True).sort_index()
    current = fits.set_index(KEY, verify_integrity=True).sort_index()
    if not current.index.equals(expected.index):
        return "pilot keys differ"
    for field in METRICS:
        x = current[field].to_numpy(float)
        y = expected[field].to_numpy(float)
        valid = np.isfinite(x) & np.isfinite(y)
        if field.endswith("_n"):
            valid &= x == y
        else:
            valid &= np.isclose(x, y, rtol=1e-14, atol=1e-16)
        if not valid.all():
            i = np.flatnonzero(~valid)[0]
            return f"{expected.index[i]} {field}: observed {x[i]!s}, expected {y[i]!s}"
    return None


def known_pilot(fits, details):
    """Allow only the archived alternate pilot with independent diagnostics."""
    if pilot_difference(fits):
        return False
    mac = pd.read_csv(
        BASE / "stability/pilot.csv", float_precision="round_trip"
    ).set_index(KEY)
    expected = {str(k) for k in mac.index[mac.prior.notna()]}
    return set(details) == expected and all(
        v.get("holdout")
        and np.isfinite(v["max_barrier_change"])
        and abs(v["max_barrier_change"] - mac.loc[k, "prior"]) <= 1e-9
        for k in mac.index[mac.prior.notna()]
        for v in [details[str(k)]]
    )


def compare_history(folder, pilot, panel=None, options=None):
    fits = pd.read_csv(folder / "objectives.csv")
    expected = baseline(pilot)
    report = differences(fits[fits.rho_floor == -0.98], expected)
    review = folder / "comparison-release.csv"
    report.to_csv(review, index=False)
    details = {}
    if not pilot or (panel is not None and report.status.eq("NUMERICAL DRIFT").any()):
        import exchange_calendars as xc

        from research.chains import Archive

        early = xc.get_calendar(
            "XNYS", start="2012-01-01", end="2024-01-01"
        ).early_closes
        market = pd.read_csv(panel, index_col="date", parse_dates=["date"])
        actual = fits.set_index(KEY, verify_integrity=True)
        original = expected.set_index(KEY)
        candidates = report.status.eq("PENDING RECOVERY")
        if pilot:
            candidates = report.status.eq("NUMERICAL DRIFT")
        archive = Archive(options)
        loaded = None
        for i, row in report[candidates].iterrows():
            key = tuple(row[KEY])
            try:
                month = pd.Timestamp(row.date).strftime("spx_eod_%Y%m.txt")
                if month != loaded:
                    _, pairs = archive.inspect(month)
                    loaded = month
                outcome = challenge(
                    row,
                    market,
                    pairs,
                    actual.loc[key],
                    original.loc[key],
                    early,
                )
            except (ValueError, RuntimeError, ArithmeticError) as error:
                outcome = {"verified": False, "error": str(error)}
            details[str(key)] = outcome
            if pilot:
                continue
            report.loc[i, "status"] = (
                "VERIFIED RECOVERY" if outcome["verified"] else "REGRESSION"
            )
        (folder / "recovery.json").write_text(json.dumps(details, indent=2))
        report.to_csv(review, index=False)
    counts = report.status.value_counts().to_dict()
    extra = fits[fits.rho_floor != -0.98]
    extras = set(extra[KEY].itertuples(index=False, name=None))
    controls = (
        set()
        if pilot
        else {("2022-12-19", "points", floor) for floor in (-0.95, -0.995)}
    )
    if (
        extras != controls
        or len(extra) != len(controls)
        or not extra.status.eq("accepted").all()
    ):
        counts["REGRESSION"] = counts.get("REGRESSION", 0) + 1
    meta = json.loads((folder / "run.json").read_text()) if not pilot else {}
    if not pilot and (
        meta["sessions"],
        meta["accepted"],
        meta["attempts"],
        meta["failed_fits"],
        len(fits),
        len(details),
    ) != (2768, 2715, 5432, 0, 5432, 6):
        counts["REGRESSION"] = counts.get("REGRESSION", 0) + 1
    print(counts, review)
    (folder / "verdict.json").write_text(json.dumps(counts, indent=2))
    if pilot and "REGRESSION" not in counts and details and known_pilot(fits, details):
        print("Archived pilot reproduced with parameter drift. See docs/stability.md")
        return "REPRODUCED WITH DRIFT"
    if "REGRESSION" in counts or "NUMERICAL DRIFT" in counts:
        raise AssertionError(f"Review {review} before accepting the run")

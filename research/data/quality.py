"""Screen the forward curve separately from annualised implied carry."""

import numpy as np
import pandas as pd


def annotate(frame: pd.DataFrame, early: pd.DatetimeIndex) -> pd.DataFrame:
    a = frame.loc[frame.status.eq("accepted")].sort_values(["date", "expiry"]).copy()
    log_basis = np.log(a.discount * a.forward / a.spot)
    if not np.isfinite(log_basis).all() or not np.allclose(
        -365 * log_basis / a.days, a.implied_q, rtol=0, atol=1e-10
    ):
        raise ValueError("Inconsistent carry identity")
    a["basis_bp"] = 10000 * log_basis
    a["early_close"] = a.date.isin(early)
    a["q_cboe"] = a.implied_q + 365 * np.log(a.SPX / a.spot) / a.days
    a["negative"] = a.implied_q.lt(0)
    a["extreme"] = a.implied_q.abs().gt(0.10)
    a["sign_flip"] = a.negative.ne(a.q_cboe.lt(0))
    a["mae_bp"] = 10000 * a.mae / a.spot
    # Leave the test expiry out of its local interpolation.
    curve = a.groupby("date")[["days", "basis_bp"]]
    left, right = curve.shift(), curve.shift(-1)
    w = (a.days - left.days) / (right.days - left.days)
    a["curve_bp"] = a.basis_bp - (left.basis_bp + w * (right.basis_bp - left.basis_bp))
    prior = a.groupby("expiry")[["basis_bp", "date"]].shift()
    age = (a.date - prior.date).dt.days
    a["change_bp"] = (a.basis_bp - prior.basis_bp).where(age.between(1, 4))
    med = a.groupby("date").curve_bp.transform("median")
    deviation = (a.curve_bp - med).abs()
    mad = deviation.groupby(a.date).transform("median")
    a["robust_z"] = deviation / (1.4826 * mad.where(mad > 0))
    a["curve_flag"] = a.curve_bp.abs().gt(25) | (
        a.curve_bp.abs().gt(10) & a.robust_z.gt(6)
    )
    a["jump_flag"] = a.change_bp.abs().gt(25)
    review = a.early_close | a.curve_flag | a.jump_flag | a.extreme
    warning = a.negative | a.sign_flip | a.curve_bp.isna() | a.held_out.lt(5)
    a["quality"] = np.select(
        [review, warning], ["review", "warning"], default="accepted"
    )
    result = frame.merge(
        a[["date", "expiry", *a.columns.difference(frame.columns)]],
        on=["date", "expiry"],
        how="left",
        validate="one_to_one",
    )
    result["quality"] = result.quality.fillna("rejected")
    return result


def aggregate(a: pd.DataFrame, group: pd.Series) -> pd.DataFrame:
    return a.groupby(group, observed=True).agg(
        estimates=("days", "size"),
        negative=("negative", "sum"),
        negative_rate=("negative", "mean"),
        median_q=("implied_q", "median"),
        minimum_q=("implied_q", "min"),
        maximum_q=("implied_q", "max"),
        extreme=("extreme", "sum"),
        median_mae_bp=("mae_bp", "median"),
        p05_band=("band_fraction", lambda x: x.quantile(0.05)),
        review=("quality", lambda x: x.eq("review").sum()),
    )

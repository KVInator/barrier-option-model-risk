"""Fixed-grid numerical controls using the ten rounded Mac calibrations."""

from pathlib import Path

import numpy as np
import pandas as pd

from research.calibration.calibrate import NAMES, Fourier, independent, predict
from research.calibration.validation import shocks


def controls(fits):
    frame = pd.DataFrame(
        {
            "days": np.repeat([21, 30, 60, 90, 180, 270], 17),
            "k": np.tile(np.linspace(-0.08, 0.08, 17), 6),
            "forward": 100.0,
            "discount": 1.0,
        }
    )
    frame["strike"] = 100 * np.exp(frame.k)
    for _, fit in fits.iterrows():
        p = fit[NAMES].to_numpy(float)
        ref = independent(frame, p)
        row = {"date": fit.date, "objective": fit.objective}
        for order in (128, 192, 288, 384):
            error = abs(predict(frame, Fourier(order))(p) - ref)
            row[f"max_{order}"] = error.max()
        for factor, sign, delta in shocks(frame, p, Fourier(384)):
            row[f"{factor}_{sign}"] = abs(delta).mean()
        yield row


if __name__ == "__main__":
    path = Path("evidence/validation/snapshots.csv")
    result = pd.DataFrame(controls(pd.read_csv(path)))
    result.to_csv("scratch/controls.csv", index=False)
    print(result.iloc[:, :6].to_string(index=False))

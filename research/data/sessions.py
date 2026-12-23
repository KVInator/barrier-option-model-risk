"""Select dates before observing vanilla calibration or exotic prices."""

import numpy as np
import pandas as pd

from research.pricing.benchmark import DATES


def dates(panel: pd.DataFrame) -> list[str]:
    universe = panel.loc["2013":"2023"].dropna(subset=["study_close", "VIX", "df1m"])
    universe = universe[~universe.index.strftime("%Y-%m-%d").isin(DATES)]
    chosen = set(DATES)
    for _, group in universe.groupby(
        pd.cut(universe.VIX, [0, 15, 20, 30, np.inf]), observed=False
    ):
        if len(group) < 6:
            raise ValueError("Insufficient VIX stratum")
        for block in np.array_split(group.index.to_numpy(), 6):
            chosen.add(pd.Timestamp(block[len(block) // 2]).strftime("%Y-%m-%d"))
    return sorted(chosen)

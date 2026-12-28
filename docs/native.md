# Native barrier valuation

Use a batch when contracts share the model, expiry, seed, time grid and monitoring convention. Changing strikes reuses the same simulated terminal spots and barrier events. Changing a barrier only changes which leg receives the payoff. In the historical study, distinct seeds identify distinct experiments. The single-strike adapter preserves those assignments.

## Run a paired valuation

Build from the repository root with the Python environment active.

```sh
cmake -S . -B scratch/build -DCMAKE_BUILD_TYPE=Release
cmake --build scratch/build --parallel
python -B -m research.preflight --built
```

The example prices three strikes under a single Heston calibration. The synthetic market uses spot 100 and 30 calendar days to expiry.

```python
from research.native import barrier_batch

prices = barrier_batch(
    model=[100, 0.03, 0.01, 30 / 365, 0.04, 2, 0.04, 0.3, -0.7],
    scheme="qem",
    steps=84,
    paths=16384,
    seed=800021,
    strikes=[95, 100, 105],
    distances=[3, 5, 10],
    schedules=[1, 7, 21],
)
calls = prices.query("obs == 21 and right == 'call' and side == 'down' and leg == 'out'")
print(calls[["strike", "level", "mc", "se", "difference", "difference_se"]])
```

The nine inputs are spot, annual continuous rate, annual continuous dividend yield, years, initial variance, mean reversion, long-run variance, volatility of variance and correlation. Use `qem` or `fte`. Distances are percentages of initial spot. Each distance defines two separate single barriers. The nested observation counts must increase, each dividing the next, with the final count dividing the time grid. Entry and expiry are included. This interface models equally spaced observations. The separate calendar experiment retains its actual session schedule.

## Interpreting a row

- `strike_index` preserves order and duplicates. For each schedule, level, right and leg, `difference` subtracts the price at strike index zero. The engine accumulates each path's discounted payoff difference before estimating its standard error. Adding marginal variances would discard the covariance from common draws.
- `hits` counts paths touching the barrier. `mean_first_touch` averages the first scheduled observation number over hit paths. Entry has index zero. A missing value indicates no hits or disabled timing. The price-only adapter uses extrema at scheduled closes.
- `conditional_pv` divides the leg value by the fraction of paths on which it was active. This includes active paths expiring out of the money. An empty conditioning set yields a missing value. Historical attribution separately removes discounting and normalises to 100 spot.
- `half95` is the normal interval half-width for the individual leg. It requires at least 30 positive payoffs and positive standard error. The price study keeps its published 1.96 multiplier. Repricing and risk use 1.95996398454. These intervals describe sampling uncertainty only.
- Pooled independent replications of equal size report both the standard error across stream means and the root sum of squared within-stream errors divided by stream count. Paired estimates use pathwise differences instead.

The C++ library streams moments and retains storage proportional to the contract grid. Python owns the buffers and receives one table per batch, capped at one million leg rows. The native calls share no random state. Rebuild after updating the code and restart any notebook kernel that loaded a previous shared library. Repricing and historical risk checkpoints fingerprint the new binary. Keep older checkpoints separate.

## Validation against 8790500

Linux x86-64, GCC 14.2, Release, Python 3.12.16, one OpenBLAS thread. Each timing is the median of seven alternating trials after warm-up, including conversion to a DataFrame. The baseline ran the original Heston executable once per strike and parsed CSV with round-trip precision. Single strikes use the new price-only adapter. The three-strike call also measures first-touch and paired statistics.

| Paths | Strikes | Original, ms | Native, ms |
|---:|---|---:|---:|
| 4,096 | 100 | 30.21 | 30.44 |
| 16,384 | 95, 100, 105 | 365.83 | 135.40 |
| 65,536 | 100 | 497.80 | 493.38 |

The three-strike case was 2.70 times faster. Single-strike timing was effectively unchanged. These measurements use the first [archived run](../evidence/barriers/runs.csv) for the rate and five variance parameters, with spot 100, zero yield, 30/365 years, 84 steps, QE-M and the example seed, distances and schedules. They do not measure full historical pipeline speed.

All 45 archived parameter and seed combinations were replayed at 4,096 paths each. All 3,240 rows matched the original executable exactly on the 17 common columns. Two fixed risk examples at 1,024 paths produced 3,336 rows. The largest absolute change in interval half-width was 9.1 × 10⁻¹³ from rounding. The other fields matched exactly. The private archive and full simulation budgets were outside this replay.

The [native tests](../.tests/monitored.cpp) price a vertical spread directly to check paired uncertainty. The [interface tests](../.tests/test_native.py) cover both schemes, duplicated strikes, deterministic touch timing, sparse support, invalid inputs, concurrent streams and attribution identities. QuantLib, independent quadrature, PDE and calendar controls remain separate. No calibration, implied volatility, curve or distribution fitting algorithm changed.

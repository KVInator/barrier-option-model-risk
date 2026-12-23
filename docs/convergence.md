# Continuous monitoring and repeated simulation | v0.5

For the 16 March 2020 down-and-out call, replacing continuous monitoring by 21 observation dates adds 1.752382 per 100 spot. The paired simulation estimates 1.756437 at 65,536 paths per seed. Its 95% interval runs from 1.746734 to 1.766140. At 16,384 paths the interval misses above the target. All three budgets are retained.

## Design

Use the five [pricing snapshots](pricing.md), 30-day expiry, spot and strike 100, separate barriers at 95 and 105, zero dividends and zero rebate. For each date and each of 5 and 21 steps, simulate 32 seeds per path count. For zero-based date index i in chronological order, budget index j in ascending order and repeat k from 0 to 31, the seed is 5000000 + 100000i + 1000 steps + 100j + k. Different budgets use distinct streams. All eight barrier legs and both methods share paths within a run.

The grid estimator checks endpoints and is benchmarked against 256-node-per-segment quadrature. The bridge estimator uses conditional crossing probabilities between endpoints and is benchmarked against QuantLib continuous values. See [notebook section 4](../notebooks/barrier_option_model_risk.ipynb) for the derivation and calculations. The grid reference has residual numerical error. The analytical reference assumes continuous diffusion with constant coefficients. Neither estimator addresses jumps, stochastic volatility or a changing barrier.

## Reading the evidence

* [Summary](../evidence/convergence/summary.csv) pools 40 contracts times 32 seeds for each method, budget and grid. RMSE is the square root of the mean squared deviation from the matching reference. RMS SE is the square root of the mean squared path-based standard error. Both use price units per 100 spot. Complementary legs share vanilla error, so signed pooled means can coincide even if individual errors differ.
* [Contract results](../evidence/convergence/contracts.csv) break those aggregates down by date, right, direction and leg. Intervals use the estimate plus or minus 1.96 standard errors when at least 30 discounted contributions are positive and SE is positive. A tiny bridge weight can count as positive. This filter cannot rule out skew or unreliable rare-event inference. All estimates enter RMSE, including those with suppressed intervals.
* [Paired differences](../evidence/convergence/paired.csv) subtract bridge from grid within seed. Report the average and a two-sided Student interval with 31 degrees of freedom using the across-seed sample deviation divided by the square root of 32. The target subtracts the continuous reference from the discrete one. These are pointwise intervals without a multiple-testing adjustment.
* [Run record](../evidence/convergence/run.json) identifies the audited panel, budgets, seed count and maximum absolute pathwise bridge parity residual. Roundoff arises because first-hit and survival weights are accumulated separately. The study rejects residuals above 1e-10 and monitoring order violations beyond the same tolerance.

The 5-step and 21-step bridge log RMSE slopes are −0.520 and −0.477. The grid slopes are −0.526 and −0.468. These are descriptive fits across three budgets. They do not establish an asymptotic rate. The grids describe different discrete contracts. Direct RMSE ratios across methods cannot isolate an efficiency gain.

## Reproduction

Build the [C++ executable](../README.md#run-the-c-engine) and use the audited daily panel. The convergence command needs only the five snapshots. A public panel also works, though its file hash may differ. The private option archive is unnecessary for this command.

```sh
python -B -m research.pricing.convergence scratch/full/panel.csv
```

The command writes the four tables and run record under scratch/convergence, including a local seeds.csv with per-seed estimates, standard errors, counts and references. The run record appears last. The published results used Python 3.12, GCC 14.2 in Release mode and the pinned dependencies. Math libraries can change last digits.

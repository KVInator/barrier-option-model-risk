# Does matching the vanilla price remove barrier model risk?

On 31 December 2019 the two models agree on the 30-day vanilla call struck at 100. Add a knockout at 105 and monitor it 21 times. The Heston estimate is 1.23301 (95% sampling interval 1.22595 to 1.24006), compared with 0.73670 under Black–Scholes at 11.8488% volatility. This is the largest absolute difference among the 40 central cases, selected after seeing the results.

| Up-and-out call per 100 spot | Heston | Black–Scholes | Heston minus Black–Scholes |
|---|---:|---:|---:|
| Observe at expiry only | 1.26240 | 0.89858 | 0.36382 |
| Amount lost by adding earlier observations | 0.02940 | 0.16188 | −0.13248 |
| Observe 21 times | 1.23301 | 0.73670 | 0.49630 |

The terminal payoff already differs because matching one vanilla leaves the distribution above 105 unconstrained. Earlier observations remove more value under Black–Scholes, adding 0.13248 to the gap. The Heston loss has a paired sampling half-width of 0.00188. This split measures the incremental effect of monitoring under each distribution. It does not isolate a pure change in path dynamics at a fixed terminal distribution.

![Up-and-out call decomposition across five dates](../evidence/barriers/gap.svg)

## Inputs and contracts

Use the [ten unconstrained snapshot fits](../evidence/validation/snapshots.csv) from the Mac calibration, at the precision recorded there. The five dates span 21 December 2018, 31 December 2019, 16 March 2020, 13 June 2022 and 29 December 2023. The point objective is the baseline. Spread weighting provides a second calibration for each date. See [fit quality and limitations](validation_calibration.md).

* Hold spot and strike at 100, maturity at 30/365 years and continuous yield at zero. Set the flat rate to −12 log(df1m) from the lagged Treasury proxy. This standardises carry across models on each date. The calibration used parity forwards. These scenarios do not reconstruct traded barrier quotes or reproduce the original forward curves.
* Price European calls and puts with one upper or lower barrier, knock-in or knock-out, zero rebate and distances of 3%, 5% and 10% from spot. A touch counts. Check inception and then 1, 7 or 21 equally spaced times including expiry. The grids are nested and use the same paths. They are not exchange calendars.
* Match the Heston at-the-money vanilla using adaptive QuantLib Fourier integration and inversion of the Black formula. Put–call parity matches the other right. Compute discrete Black–Scholes prices by Gaussian quadrature. The maximum change from 128 to 256 nodes was below 1.7 × 10⁻¹². The historical VIX proxy used in earlier experiments plays no role in this match.
* Simulate Heston with [martingale QE and full truncation Euler](heston.md). The solver advances between observations without triggering a barrier. There is no continuous Heston estimate or GBM bridge adjustment. On each path the discounted vanilla payoff goes to exactly one leg. The largest pathwise parity residual was zero. This identity also holds for a consistently misclassified hit, so separate checks matter.

## What changes the result?

The central comparison holds the 21 observations and 5% distance fixed across five dates and eight legs. Each row reports the mean absolute difference from point-calibrated 336-step QE-M over those same 40 cases. The last column counts absolute differences exceeding 1.96 sampling standard errors.

| Alternative | Mean absolute difference | Outside sampling band |
|---|---:|---:|
| Matched Black–Scholes | 0.12693 | 33 |
| QE-M, 21 steps | 0.00835 | 2 |
| QE-M, 84 steps | 0.00745 | 3 |
| Euler, 21 steps | 0.02135 | 13 |
| Euler, 84 steps | 0.01197 | 2 |
| Euler, 336 steps | 0.00838 | 1 |
| Spread-weighted fit | 0.02008 | 15 |
| Initial volatility down one point | 0.04892 | 33 |
| Initial volatility up one point | 0.05922 | 33 |

For the shocks, replace initial variance by (√v₀ ± 0.01)² and hold everything else fixed. Changing objective replaces the entire fitted parameter vector. These effects overlap. The mean absolute contrast includes sampling noise and the fine grid retains discretisation error. For example, the March 2020 down-and-out call gap of −0.02259 is smaller than its 0.03052 sampling standard error.

Across the unshocked point fits, raw negative Euler updates averaged 5.89%, 3.31% and 2.04% at 21, 84 and 336 steps. Full truncation uses the positive part in the coefficients. QE-M can instead put mass at zero. Neither diagnostic by itself measures price bias.

## Independent checks and uncertainty

* **Expiry alone.** For a 105 up-and-in call use C(105) − 5 C′(105), and for a 95 down-and-in put use P(95) + 5 P′(95). The opposite knock-ins are zero. Subtract from the vanilla for knock-outs. Centred strike differences of adaptive QuantLib prices changed by at most 0.00000162 when halving spacing from 0.01 to 0.005. Of 30 scored comparisons, 29 fell inside the sampling band. The December 2019 down-and-out put had z = −2.05. [Terminal results](../evidence/barriers/terminal.csv)
* **Earlier hits.** QuantLib generated 32,768 independent QE-M paths per date using seed 900000 plus the date index. Compare with the C++ 21-step run on the same 21 observation dates. Of 38 scored differences, 37 were within the combined band. Two were sparse. The December 2019 down-and-in call had z = 2.06. Both implementations can share time-step bias. [Path comparison](../evidence/barriers/independent.csv)
* **Constant variance.** Automated checks compare the limiting process against geometric Brownian motion and discrete Gaussian quadrature. Additional tests check nested monitoring, inception touches, in-out parity and the published loss identities.

Intervals use estimate ± 1.96 sample standard errors. The baseline reports 324 of 360 intervals, withholding those with fewer than 30 positive payoffs or zero standard error. A sparse sample can still have poor normal coverage. For independent runs combine standard errors in quadrature. For monitoring, estimate the payoff transferred from out to in relative to 21 observations on each shared path. The loss interval requires 30 positive transfers. The loss is repeated on both legs.

Each configuration has one seed. Legs sharing paths and contrasts sharing a baseline are dependent. Counts are descriptive without multiplicity adjustment. Intervals exclude calibration uncertainty, reference error and time discretisation. Five selected dates cannot establish which model prices barrier markets more accurately.

## Reproduction

[Build the C++ targets](../README.md#run-the-c-engine) and install the Python requirements. With an audited panel run

```sh
python -B -m research.pricing.model_risk scratch/full/panel.csv
python -B -m research.visualisation.barrier_plot
```

The default uses retained parameters and also accepts scratch/public/panel.csv. To use fresh local fits, append `--fits scratch/calibration-snapshots/fits.csv` to the first command. Full precision and optimiser differences can move results. Each run replaces outputs under scratch/barriers. Check the [completion record](../evidence/barriers/run.json) for both input hashes. Random streams may differ across C++ libraries.

The [run table](../evidence/barriers/runs.csv) gives every parameter and seed. For zero-based date index i, configuration j and step count n, the seed is 800000 + 10000i + 1000j + n. In order, j covers point QE-M, point Euler, spread QE-M, lower volatility and higher volatility. The last three use 336 steps. Each of 45 runs uses 131,072 paths and generates 72 rows. Local paths.csv contains 3,240 aggregate estimates. The repository retains [360 baseline estimates](../evidence/barriers/prices.csv) and [320 central contrasts](../evidence/barriers/contrasts.csv).

For a standalone engine check, the following illustrative parameters exercise all eight legs. Steps must be a multiple of 21. After the flag supply strike and one or more percentage distances.

```sh
scratch/build/heston qem 100 0.03 0 0.0821917808219178 0.04 2 0.04 0.3 -0.7 336 131072 42 --barriers 100 3 5 10
```

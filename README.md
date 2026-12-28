# Barrier Option Pricing and Model Risk under Black–Scholes and Heston

**v0.9.9.5** · [Research conclusions and supporting evidence](docs/validation.md#research-conclusions) · [Native batch pricing and benchmarks](docs/architecture.md#native-barrier-valuation) · [Architecture and command map](docs/architecture.md#execution-paths) · [Calibration reproducibility](docs/calibration.md#identification-and-reproducibility) · [Verify a clean checkout](docs/reproduction.md#execution-and-verification) · [Read the executed research notebook](notebooks/barrier_option_model_risk.ipynb) · [Numerical engineering audit](docs/architecture.md#numerical-safeguards-and-benchmarks)

## Does the calendar change the model comparison?

Across 87 selected dates, using actual closes narrowed the 5% downside Heston minus Black–Scholes hit probability gap from 4.802 to 4.729 percentage points. The fine simulation retained all 174 directional rankings. The coarse run reversed two small gaps within sampling uncertainty.

[Calendar reconciliation](docs/validation.md#calendar-and-expiry-reconciliation) · [Paired intervals](evidence/first_passage/calendar/gaps.csv) · [October replay](evidence/first_passage/calendar/replay.csv)

## Which model differences survive validation?

Across 2,649 SPX dates the daily 5% downside hit probability averaged 22.42% under Heston and 17.69% under Black–Scholes. The upper barrier reversed the ordering. The models use the same uniform pricing schedule. Historical observations use actual closes.

| Daily barrier | Realised | Johnson SU EWMA | Black–Scholes | Heston |
|---|---:|---:|---:|---:|
| 5% lower | 14.46% | 12.85% | 17.69% | 22.42% |
| 5% upper | 16.50% | 20.41% | 17.98% | 12.46% |

The physical forecast advantage over Student EWMA depends heavily on 2020. In a separate 40-contract pricing challenge, 24 differences cleared the sampling, grid and applicable PDE checks. Two upper knock-out call Gamma estimates remain unresolved.

[Validation assessment and reproduction](docs/validation.md#evidence-and-use-restrictions) · [Register](evidence/validation/challenge/register.csv) · [Numerical budget](evidence/validation/challenge/budget.csv) · [Full probability comparison](evidence/validation/challenge/measures.csv)

## Can Johnson SU forecast barrier crossings?

Across 253 eligible month-end origins, a 5% lower barrier was hit at a daily close within 21 sessions 15.81% of the time. Johnson SU with changing volatility predicted 16.58% on average. Its Brier score of 0.12893 beat the empirical baseline of 0.14607. The paired comparison with Student-t was inconclusive. At 252 sessions the empirical baseline did better.

[Walk-forward design and commands](docs/distributions.md#physical-and-risk-neutral-probabilities) · [Scores](evidence/first_passage/public/scores.csv) · [Paired intervals](evidence/first_passage/public/intervals.csv) · [40-date pricing pilot](evidence/first_passage/pilot/payoff.csv)

## When does barrier risk change sign?

The mean absolute 5% barrier gap exceeded the 10% gap in eight of eleven years. The ordering reversed in 2020, 2021 and 2022. A separate two-date sensitivity pilot found a down-and-out put Delta with the wrong sign at 8,192 paths. A fresh 262,144-path estimate of +0.01657 agreed with discrete quadrature at +0.01649. Section 7 retains both results. The 123-date study found 28 Black–Scholes sensitivities or prices beyond three estimated standard errors. [The residual checks](docs/sensitivities.md#residual-exceptions) examine the remaining complementary put pair and six unresolved upper-barrier Heston comparisons.

[Annual evidence](evidence/greeks/annual.csv) · [Sensitivity and stress protocol](docs/sensitivities.md#exposure-design) · [Delta follow-up](evidence/greeks/delta.csv) · [Frozen design](evidence/greeks/design.csv)

## What remains after matching vanilla prices?

Across **2,670 SPX sessions** and 128,160 hypothetical barrier valuations, the mean absolute Heston versus Black–Scholes gap fell from **0.16642 to 0.15900 per 100 spot** after matching the corresponding vanilla. The paired reduction was 0.00743 with a 95% moving-block interval of 0.00538 to 0.00991. This measures historical disagreement between models. Observed exotic prices are unavailable.

![Historical absolute price differences by quarter, VIX and daily barrier distance](evidence/model_risk/attribution/regimes.svg)

Daily monitoring produced greater average disagreement than weekly monitoring. The ordering of 5% and 10% barriers remains uncertain. Excluding sparse payoffs raises the mean to 0.19041, so the primary sample retains them. The 40+ VIX band contains only 35 dates.

[Historical study and reproduction](docs/model_risk.md#attribution-and-inference) · [48 contract configurations](evidence/model_risk/attribution/contracts.csv) · [Paired intervals](evidence/model_risk/attribution/intervals.csv) · [Calibration diagnostics](evidence/model_risk/attribution/regressions.csv)

## Which barrier price differences survive numerical validation?

Across five SPX calibrations and eight single-barrier variants, **24 of 40** Heston versus Black–Scholes differences passed the numerical checks. Sixteen of those 24 still moved materially relative to sampling uncertainty under another calibration. Mean absolute disagreement was **0.12528 per 100 spot** at 21 observations and 5% barrier distance.

![Signed model differences with unresolved contracts marked](evidence/validation/robustness/gaps.svg)

For the December 2019 up-and-out call, 32 independent streams gave a Heston mean of 1.23161 (95% sampling half-width 0.00138). A separate C++ finite-difference solver gave 1.22894, with a maximum refinement change of 0.00359. The matched flat-volatility price was 0.73670. PDE checks cover two dates. The remaining dates rely on simulation controls.

[Validation report](docs/validation.md#numerical-validation) · [Contract decisions](evidence/validation/robustness/budget.csv) · [Mesh checks](evidence/validation/robustness/mesh.csv) · [Greeks](evidence/validation/robustness/greeks.csv) · [Reproduce the study](docs/validation.md#reproduction)

A second experiment reconstructs listed vanilla inputs and attaches hypothetical barriers. It covers 24 sessions in January and February 2019, with 2,688 prices. The [wider Mac study](evidence/validation/reconciliation/extended.csv) priced 27 of 29 dates. Both excluded dates were in the lowest VIX band. The mean absolute central gap was 0.17987 per 100 spot over the 27 accepted dates. The [replay](docs/validation.md#unified-comparison) recovered both missing dates. Combining the original 27 with the two recoveries gives 0.18022 per 100 spot across 29 selected dates. A [single Mac run](evidence/model_risk/unified/run.json) reproduced all 174 daily summary fields exactly.

## How much disagreement remains after vanilla matching?

The [2013–2023 review](docs/model_risk.md#selection-and-pricing-controls) reconciles 2,670 complete sessions and 45 contract exclusions. Across 21,360 daily 5% legs the mean absolute gap was **0.20184 per 100 spot** before vanilla matching and **0.19598** afterwards. Sampling intervals were withheld on 1,562 of those legs. The [full grid](evidence/model_risk/review/core.csv) includes weekly monitoring and two more barrier distances. These are hypothetical barrier valuations on historical vanilla inputs.

In the January–February 2019 pilot, daily 5% barriers gave a mean absolute gap of **0.20520 per 100 spot** against market implied volatility and **0.18795** after matching the Heston vanilla. This covers 320 legs on 40 dates. Twenty legs had fewer than 30 positive payoffs. The pilot does not estimate long-run effects. [Protocol and full-run commands](docs/model_risk.md#historical-repricing) · [All six monitoring and distance combinations](evidence/model_risk/pilot/core.csv)

## Historical calibration

Across 2,768 SPX sessions in 2013–2023, 2,714 point fits passed verification. Of these, 2,694 fell below the Feller threshold. On the 2,709 dates with both fits, point weighting gave lower held-out RMSE on 2,613. Median daily point-fit MAE rose from 1.99 spot basis points at VIX ≤15 to 5.85 above 30. These are vanilla fit diagnostics. [Historical engine](docs/calibration.md#daily-calibration) · [Calibration review](docs/calibration.md#historical-diagnostics) · [Results](evidence/calibration/review/overall.csv)

## Original single-run comparison

On 31 December 2019 a 30-day up-and-out call with strike 100, barrier 105 and 21 observations was worth **1.2330 under Heston** (95% sampling interval 1.22595 to 1.24006) and **0.7367 under Black–Scholes**. Both models matched the same vanilla price. Of the 0.4963 difference, 0.3638 was already present with expiry-only monitoring. Earlier observations added 0.1325.

![Terminal and earlier monitoring effects for five SPX calibrations](evidence/pricing/barriers/gap.svg)

This was the largest of 40 differences at 5% barrier distance and 21 observations. Across five dates and eight legs, the mean absolute model gap was **0.12693** per 100 spot. Switching calibration objective moved prices by 0.02008 on average. Switching simulation scheme at 336 steps moved them by 0.00838. These standardised contracts use calibrated SPX parameters. No observed exotic prices enter the comparison.

[Methods and independent checks](docs/model_risk.md#vanilla-matching) · [360 prices](evidence/pricing/barriers/prices.csv) · [320 sensitivity comparisons](evidence/pricing/barriers/contrasts.csv) · [Seeds and parameters](evidence/pricing/barriers/runs.csv)

## Calibration across market regimes

Across five SPX snapshots, spread weighting produced mean daily held-out MAE of 1.3236 points versus 1.3479 for raw price fitting. Both fits placed 41 of 45 withheld prices inside the spread on 16 March 2020, the date with the largest absolute errors. The Mac run covered 1,548 options including 308 held out.

Enforcing the Feller condition increased held-out MAE for all ten snapshot fits and all eight pilot fits. Two December 2019 constrained fits breached the original numerical threshold. Higher-order checks passed on both the controlled grid and the [original strikes](docs/calibration.md#original-strike-check). [Calibration validation](docs/calibration.md#calibration-validation) · [Mac results](evidence/validation/snapshots.csv) · [Constrained refits](evidence/validation/feller.csv)

## Calibration pilot

The market calibration pilot uses 1,387 SPX options across four January and February 2019 sessions. We withheld 275 strikes before estimating forwards. The C++ Fourier pricer agreed with QuantLib within 0.000014 index points, yet only about 27% of withheld prices fell inside the quoted spread.

| Objective | Mean training MAE | Mean held-out MAE | Held-out inside spread |
|---|---:|---:|---:|
| Price points | 1.0715 | 1.0694 | 27.38% |
| Spread weighted | 1.1948 | 1.1988 | 27.05% |

Each session receives equal weight. Errors are in SPX points. The separate [five-date diagnostics](evidence/validation/mac) preserve the submitted Mac run.

[Calibration and reproduction](docs/calibration.md#market-calibration) · [All 24 fits](evidence/calibration/fits.csv) · [Run record](evidence/calibration/run.json)

## Heston vanilla validation

The C++ Heston engine compares full truncation Euler with martingale quadratic exponential (QE-M). Across 60 runs, each with 131,072 paths, the one-step Euler sampling intervals missed 57 of 60 vanilla references. At 64 steps they missed one.

| Steps | Euler mean absolute error | QE-M mean absolute error | Euler intervals covering | QE-M intervals covering |
|---:|---:|---:|---:|---:|
| 1 | 0.16972 | 0.01480 | 3/60 | 50/60 |
| 8 | 0.03249 | 0.01584 | 37/60 | 57/60 |
| 64 | 0.01060 | 0.00900 | 59/60 | 57/60 |

Each column compares simulated prices with QuantLib Fourier values for five historical snapshots and two assumed parameter sets. The six payoffs in each run share paths. These vanilla tests precede calibration and Heston barrier pricing.

[Heston methods and CLI](docs/pricing.md#heston-simulation) · [All 360 comparisons](evidence/pricing/heston/vanilla.csv) · [Run record](evidence/pricing/heston/run.json)

## Black–Scholes monitoring

The C++20 engine prices continuously monitored barriers with Brownian bridge weights on the same paths used for discrete monitoring. Across 960 seeded runs, 7,292 of 7,680 nominal 95% bridge intervals contained the continuous reference (94.95%). Eight legs share each run, so these observations are dependent.

| Paths per seed | Bridge RMSE, 5 steps | Bridge RMSE, 21 steps |
|---:|---:|---:|
| 4,096 | 0.08760 | 0.08463 |
| 16,384 | 0.03789 | 0.04266 |
| 65,536 | 0.02071 | 0.02257 |

Each cell pools 32 seeds across five SPX snapshots and eight barrier variants. [Convergence methodology](docs/pricing.md#bridge-and-grid-convergence) · [Matched errors](evidence/pricing/convergence/summary.csv) · [Paired monitoring intervals](evidence/pricing/convergence/paired.csv)

## Discrete and continuous contracts

The C++20 engine prices all eight European single-barrier call and put variants. For the 16 March 2020 scenario, the down-and-out call was worth **4.2597** with continuous monitoring and **6.0121** at 21 observation dates. Monte Carlo returned **5.9927** (95% interval 5.9533 to 6.0321) for the latter contract.

![Observation effects and Monte Carlo errors](evidence/pricing/monitoring.svg)

These are model values on a normalised spot of 100. Five historical VIX and Treasury snapshots supply proxy inputs. Across 200 analytical checks the maximum absolute difference from QuantLib was 3.20 × 10⁻¹⁴. Of 80 discrete barrier estimates, 77 nominal 95% intervals contained the quadrature value.

[Methods and validation](docs/pricing.md#blackscholes-benchmarks) · [Full pricing table](evidence/pricing/prices.csv) · [Analytical sweep](evidence/pricing/sweep.csv) · [Run record](evidence/pricing/run.json)

## Research notebook

The [executed notebook](notebooks/barrier_option_model_risk.ipynb) opens with one question. Who receives a 4.19-point call payoff when SPX falls through a barrier and recovers before the next check?

| Sections | What to look for |
|---|---|
| 1–3 | Follow [March 2020 closes](evidence/first_passage/rebased.csv) under two schedules, then compare first passage, Johnson SU forecasts and risk-neutral hit probabilities. |
| 4–6 | Separate monitoring effects from simulation error, inspect Heston calibration and split the price gap into activation and conditional payoff contributions. |
| 7–8 | Trace a put’s Delta, Gamma and Vega as spot approaches knock-out. Check the sign against independent estimates and inspect the calendar and numerical limitations. |
| 9 | Run an editable contract and a calibrated Heston snapshot. |

The default run re-evaluates the Johnson SU tail, integrates the discrete barrier price, checks parity and repeats the Delta calculation at half the bump. Historical comparisons use the versioned evidence.

To reproduce the opening path from the audited panel, call `research.visualisation.notebook_figures.historical_path(Path("scratch/full/panel.csv"))` from the repository root. It returns the first 14 study closes starting 12 March 2020, rebased to 100.

To rerun, install the [project dependencies](#reproduce) including the notebook runtime. In VS Code select that Python environment as the kernel, open the notebook and choose **Run All**. Start in the repository root or the notebooks directory.

```sh
python -m pip check
python -B -m research.preflight
```

| Notebook mode | Inputs and behaviour |
|---|---|
| `published` (default) | Reads tracked aggregates offline and checks the option manifest and shared panel fingerprints. No build or private files required. |
| `interactive` | Also runs the [compiled engine](#run-the-c-engine) in section 9 with editable contract, grid, path count and seed. The same cell also prices a selected Heston snapshot and distance. The historical comparison stays fixed. |
| `full` | Requires the compiled engine and the OptionsDX directory in `archive`. Downloads missing public inputs, reruns the audit, diagnostics, both distribution specifications, passage, benchmark, convergence and Heston validation followed by five-date calibration, diagnostics and barrier comparison, then repeats the fixed validation study and both listed-contract samples. Later historical studies and calendar checks use frozen evidence. |

Full mode replaces working results under `scratch/`. Preserve prior runs before starting. Keep private paths and custom outputs out of the published notebook.

### Run the C++ engine

From the repository root with CMake 3.20+ and a C++20 compiler, run

```sh
cmake -S . -B scratch/build -DCMAKE_BUILD_TYPE=Release
cmake --build scratch/build --parallel
scratch/build/price 100 100 95 105 0.03 0.01 0.20 1 252 65536 42
```

The executable takes spot, strike, lower and upper levels, rate, dividend yield, volatility, years, steps, paths and seed. The mc and se columns refer to the discrete grid. The bridge and bridge_se columns estimate continuous monitoring. The continuous column is analytical. Hits count observed grid touches. For the historical study install the Python requirements and use an audited panel. See [reproduction](#reproduce).

### Reproduce numerical validation without private quotes

After the build and Python setup, run the following at the repository root. The simulation has four nested path budgets across 32 seeds and can take several minutes. The [notebook](notebooks/barrier_option_model_risk.ipynb) displays the retained results immediately.

```sh
python -B -m research.validation.robustness
```

## Historical first passage

The first-passage study measures how often a terminal return misses a barrier crossing. In 5,114 overlapping 63-session SPX windows, 967 touched a barrier 10% below the starting close. Only 336 finished at or below it. The other 631 accounted for **65.25% of observed hits**.

![First passage and recovery under five monitoring conventions](evidence/first_passage/passage.svg)

Johnson SU estimated a 5.78% terminal breach frequency against 6.57% observed. Daily lows recorded hits in 18.91% of windows. Even an exact terminal frequency would omit the 12.34 percentage points attributable to recovery. The paired 95% block interval for that gap was 8.02 to 16.88 points.

[Historical barrier study](docs/distributions.md#historical-first-passage-and-recovery) · [All 40 scenarios](evidence/first_passage/crossings.csv) · [First hits](evidence/first_passage/first.csv) · [Terminal fits](evidence/first_passage/terminal.csv)

## Return distributions

Across 4,512 daily forecasts, volatility-scaled Johnson SU produced 49 lower 1% breaches against roughly 45 expected. Student’s t produced 80 and Gaussian 105. Student’s t had marginally lower quantile loss in this 504-observation comparison.

![Matched daily forecasts and downside tail accuracy](evidence/distributions/forecasts.svg)

Johnson SU gained 0.00480 log-score units per forecast over Student’s t after volatility scaling (95% paired block interval 0.00167 to 0.00787). With raw returns the corresponding interval included zero. Weekly and monthly results also remain inconclusive.

[Study, methods and reproduction](docs/distributions.md#distribution-fitting-and-forecasts) · [Forecast evidence](evidence/distributions) · [Q-Q plots](evidence/distributions/qq.svg)

## Reproduce

Use Python 3.12 and the [clean checkout instructions](docs/reproduction.md) for installation, CMake builds and notebook execution. With the pinned dependencies installed, verify the frozen study from the repository root.

```sh
python -B -m research.release offline
python -B -m research.release published
```

Both commands work without private quotes. See [market data and provenance](docs/data.md), the [evidence catalogue](docs/evidence.md) and [references](docs/references.md) for inputs, definitions and limitations.

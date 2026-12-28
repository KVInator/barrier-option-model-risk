# Barrier Option Pricing and Model Risk under Black–Scholes and Heston

**v0.9.9.2** · [Native batch pricing and benchmarks](docs/native.md) · [Architecture and command map](docs/architecture.md) · [Calibration reproducibility](docs/stability.md) · [Verify a clean checkout](docs/release.md) · [Read the executed research notebook](notebooks/barrier_option_model_risk.ipynb) · [Numerical engineering audit](docs/engineering.md)

## Does the calendar change the model comparison?

Across 87 selected dates, using actual closes narrowed the 5% downside Heston minus Black–Scholes hit probability gap from 4.802 to 4.729 percentage points. The fine simulation retained all 174 directional rankings. The coarse run reversed two small gaps within sampling uncertainty.

[Calendar reconciliation](docs/calendar.md) · [Paired intervals](evidence/calendar/gaps.csv) · [October replay](evidence/calendar/replay.csv)

## Which model differences survive validation?

Across 2,649 SPX dates the daily 5% downside hit probability averaged 22.42% under Heston and 17.69% under Black–Scholes. The upper barrier reversed the ordering. The models use the same uniform pricing schedule. Historical observations use actual closes.

| Daily barrier | Realised | Johnson SU EWMA | Black–Scholes | Heston |
|---|---:|---:|---:|---:|
| 5% lower | 14.46% | 12.85% | 17.69% | 22.42% |
| 5% upper | 16.50% | 20.41% | 17.98% | 12.46% |

The physical forecast advantage over Student EWMA depends heavily on 2020. In a separate 40-contract pricing challenge, 24 differences survived numerical checks. Two upper knock-out call Gamma estimates remain unresolved.

[Validation assessment and reproduction](docs/assessment.md) · [Register](evidence/challenge/register.csv) · [Numerical budget](evidence/challenge/budget.csv) · [Full probability comparison](evidence/challenge/measures.csv)

## Can Johnson SU forecast barrier crossings?

Across 253 eligible month-end origins, a 5% lower barrier was hit at a daily close within 21 sessions 15.81% of the time. Johnson SU with changing volatility predicted 16.58% on average. Its Brier score of 0.12893 beat the empirical baseline of 0.14607. The paired comparison with Student-t was inconclusive. At 252 sessions the empirical baseline did better.

[Walk-forward design and commands](docs/probabilities.md) · [Scores](evidence/probability-public/scores.csv) · [Paired intervals](evidence/probability-public/intervals.csv) · [40-date pricing pilot](evidence/probability-pilot/payoff.csv)

## When does barrier risk change sign?

The mean absolute 5% barrier gap exceeded the 10% gap in eight of eleven years. The ordering reversed in 2020, 2021 and 2022. A separate two-date sensitivity pilot found a down-and-out put Delta with the wrong sign at 8,192 paths. A fresh 262,144-path estimate of +0.01657 agreed with discrete quadrature at +0.01649. Section 7 retains both results. The 123-date study found 28 Black–Scholes sensitivities or prices beyond three estimated standard errors. [The residual checks](docs/residual.md) examine the remaining complementary put pair and six unresolved upper-barrier Heston comparisons.

[Annual evidence](evidence/greeks/annual.csv) · [Sensitivity and stress protocol](docs/greeks.md) · [Delta follow-up](evidence/greeks/delta.csv) · [Frozen design](evidence/greeks/design.csv)

## What remains after matching vanilla prices?

Across **2,670 SPX sessions** and 128,160 hypothetical barrier valuations, the mean absolute Heston versus Black–Scholes gap fell from **0.16642 to 0.15900 per 100 spot** after matching the corresponding vanilla. The paired reduction was 0.00743 with a 95% moving-block interval of 0.00538 to 0.00991. This measures historical disagreement between models. Observed exotic prices are unavailable.

![Historical absolute price differences by quarter, VIX and daily barrier distance](evidence/attribution/regimes.svg)

Daily monitoring produced greater average disagreement than weekly monitoring. The ordering of 5% and 10% barriers remains uncertain. Excluding sparse payoffs raises the mean to 0.19041, so the primary sample retains them. The 40+ VIX band contains only 35 dates.

[Historical study and reproduction](docs/attribution.md) · [48 contract configurations](evidence/attribution/contracts.csv) · [Paired intervals](evidence/attribution/intervals.csv) · [Calibration diagnostics](evidence/attribution/regressions.csv)

## Which barrier price differences survive numerical validation?

Across five SPX calibrations and eight single-barrier variants, **24 of 40** Heston versus Black–Scholes differences passed the numerical checks. Sixteen of those 24 still moved materially relative to sampling uncertainty under another calibration. Mean absolute disagreement was **0.12528 per 100 spot** at 21 observations and 5% barrier distance.

![Signed model differences with unresolved contracts marked](evidence/robustness/gaps.svg)

For the December 2019 up-and-out call, 32 independent streams gave a Heston mean of 1.23161 (95% sampling half-width 0.00138). A separate C++ finite-difference solver gave 1.22894, with a maximum refinement change of 0.00359. The matched flat-volatility price was 0.73670. PDE checks cover two dates. The remaining dates rely on simulation controls.

[Validation report](docs/model_validation.md) · [Contract decisions](evidence/robustness/budget.csv) · [Mesh checks](evidence/robustness/mesh.csv) · [Greeks](evidence/robustness/greeks.csv) · [Reproduce the study](docs/model_validation.md#reproduction)

A second experiment reconstructs listed vanilla inputs and attaches hypothetical barriers. It covers 24 sessions in January and February 2019, with 2,688 prices. The [wider Mac study](evidence/reconciliation/extended.csv) priced 27 of 29 dates. Both excluded dates were in the lowest VIX band. The mean absolute central gap was 0.17987 per 100 spot over the 27 accepted dates. The [replay](docs/model_validation.md#unified-comparison) recovered both missing dates. Combining the original 27 with the two recoveries gives 0.18022 per 100 spot across 29 selected dates. A [single Mac run](evidence/unified/run.json) reproduced all 174 daily summary fields exactly.

## How much disagreement remains after vanilla matching?

The [2013–2023 review](docs/repricing_review.md) reconciles 2,670 complete sessions and 45 contract exclusions. Across 21,360 daily 5% legs the mean absolute gap was **0.20184 per 100 spot** before vanilla matching and **0.19598** afterwards. Sampling intervals were withheld on 1,562 of those legs. The [full grid](evidence/price_review/core.csv) includes weekly monitoring and two more barrier distances. These are hypothetical barrier valuations on historical vanilla inputs.

In the January–February 2019 pilot, daily 5% barriers gave a mean absolute gap of **0.20520 per 100 spot** against market implied volatility and **0.18795** after matching the Heston vanilla. This covers 320 legs on 40 dates. Twenty legs had fewer than 30 positive payoffs. The pilot does not estimate long-run effects. [Protocol and full-run commands](docs/repricing.md) · [All six monitoring and distance combinations](evidence/repricing/core.csv)

## Historical calibration

Across 2,768 SPX sessions in 2013–2023, 2,714 point fits passed verification. Of these, 2,694 fell below the Feller threshold. On the 2,709 dates with both fits, point weighting gave lower held-out RMSE on 2,613. Median daily point-fit MAE rose from 1.99 spot basis points at VIX ≤15 to 5.85 above 30. These are vanilla fit diagnostics. [Historical engine](docs/history.md) · [Calibration review](docs/historical_review.md) · [Results](evidence/historical_review/overall.csv)

## Original single-run comparison

On 31 December 2019 a 30-day up-and-out call with strike 100, barrier 105 and 21 observations was worth **1.2330 under Heston** (95% sampling interval 1.22595 to 1.24006) and **0.7367 under Black–Scholes**. Both models matched the same vanilla price. Of the 0.4963 difference, 0.3638 was already present with expiry-only monitoring. Earlier observations added 0.1325.

![Terminal and earlier monitoring effects for five SPX calibrations](evidence/barriers/gap.svg)

This was the largest of 40 differences at 5% barrier distance and 21 observations. Across five dates and eight legs, the mean absolute model gap was **0.12693** per 100 spot. Switching calibration objective moved prices by 0.02008 on average. Switching simulation scheme at 336 steps moved them by 0.00838. These standardised contracts use calibrated SPX parameters. No observed exotic prices enter the comparison.

[Methods and independent checks](docs/model_risk.md) · [360 prices](evidence/barriers/prices.csv) · [320 sensitivity comparisons](evidence/barriers/contrasts.csv) · [Seeds and parameters](evidence/barriers/runs.csv)

## Calibration across market regimes

Across five SPX snapshots, spread weighting produced mean daily held-out MAE of 1.3236 points versus 1.3479 for raw price fitting. Both fits placed 41 of 45 withheld prices inside the spread on 16 March 2020, the date with the largest absolute errors. The Mac run covered 1,548 options including 308 held out.

Enforcing the Feller condition increased held-out MAE for all ten snapshot fits and all eight pilot fits. Two December 2019 constrained fits breached the original numerical threshold. Higher-order checks passed on both the controlled grid and the [original strikes](docs/validation_calibration.md#original-strike-check). [Calibration validation](docs/validation_calibration.md) · [Mac results](evidence/validation/snapshots.csv) · [Constrained refits](evidence/validation/feller.csv)

## Calibration pilot

The market calibration pilot uses 1,387 SPX options across four January and February 2019 sessions. We withheld 275 strikes before estimating forwards. The C++ Fourier pricer agreed with QuantLib within 0.000014 index points, yet only about 27% of withheld prices fell inside the quoted spread.

| Objective | Mean training MAE | Mean held-out MAE | Held-out inside spread |
|---|---:|---:|---:|
| Price points | 1.0715 | 1.0694 | 27.38% |
| Spread weighted | 1.1948 | 1.1988 | 27.05% |

Each session receives equal weight. Errors are in SPX points. The separate [five-date diagnostics](evidence/validation/mac) preserve the submitted Mac run.

[Calibration and reproduction](docs/calibration.md) · [All 24 fits](evidence/calibration/fits.csv) · [Run record](evidence/calibration/run.json)

## Heston vanilla validation

The C++ Heston engine compares full truncation Euler with martingale quadratic exponential (QE-M). Across 60 runs, each with 131,072 paths, the one-step Euler sampling intervals missed 57 of 60 vanilla references. At 64 steps they missed one.

| Steps | Euler mean absolute error | QE-M mean absolute error | Euler intervals covering | QE-M intervals covering |
|---:|---:|---:|---:|---:|
| 1 | 0.16972 | 0.01480 | 3/60 | 50/60 |
| 8 | 0.03249 | 0.01584 | 37/60 | 57/60 |
| 64 | 0.01060 | 0.00900 | 59/60 | 57/60 |

Each column compares simulated prices with QuantLib Fourier values for five historical snapshots and two assumed parameter sets. The six payoffs in each run share paths. These vanilla tests precede calibration and Heston barrier pricing.

[Heston methods and CLI](docs/heston.md) · [All 360 comparisons](evidence/heston/vanilla.csv) · [Run record](evidence/heston/run.json)

## Black–Scholes monitoring

The C++20 engine prices continuously monitored barriers with Brownian bridge weights on the same paths used for discrete monitoring. Across 960 seeded runs, 7,292 of 7,680 nominal 95% bridge intervals contained the continuous reference (94.95%). Eight legs share each run, so these observations are dependent.

| Paths per seed | Bridge RMSE, 5 steps | Bridge RMSE, 21 steps |
|---:|---:|---:|
| 4,096 | 0.08760 | 0.08463 |
| 16,384 | 0.03789 | 0.04266 |
| 65,536 | 0.02071 | 0.02257 |

Each cell pools 32 seeds across five SPX snapshots and eight barrier variants. [Convergence methodology](docs/convergence.md) · [Matched errors](evidence/convergence/summary.csv) · [Paired monitoring intervals](evidence/convergence/paired.csv)

## Discrete and continuous contracts

The C++20 engine prices all eight European single-barrier call and put variants. For the 16 March 2020 scenario, the down-and-out call was worth **4.2597** with continuous monitoring and **6.0121** at 21 observation dates. Monte Carlo returned **5.9927** (95% interval 5.9533 to 6.0321) for the latter contract.

![Observation effects and Monte Carlo errors](evidence/pricing/monitoring.svg)

These are model values on a normalised spot of 100. Five historical VIX and Treasury snapshots supply proxy inputs. Across 200 analytical checks the maximum absolute difference from QuantLib was 3.20 × 10⁻¹⁴. Of 80 discrete barrier estimates, 77 nominal 95% intervals contained the quadrature value.

[Methods and validation](docs/pricing.md) · [Full pricing table](evidence/pricing/prices.csv) · [Analytical sweep](evidence/pricing/sweep.csv) · [Run record](evidence/pricing/run.json)

## Research notebook

The [executed notebook](notebooks/barrier_option_model_risk.ipynb) opens with one question. Who receives a 4.19-point call payoff when SPX falls through a barrier and recovers before the next check?

| Sections | What to look for |
|---|---|
| 1–3 | Follow [March 2020 closes](evidence/passage/rebased.csv) under two schedules, then compare first passage, Johnson SU forecasts and risk-neutral hit probabilities. |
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
ctest --test-dir scratch/build --output-on-failure
scratch/build/price 100 100 95 105 0.03 0.01 0.20 1 252 65536 42
```

The executable takes spot, strike, lower and upper levels, rate, dividend yield, volatility, years, steps, paths and seed. The mc and se columns refer to the discrete grid. The bridge and bridge_se columns estimate continuous monitoring. The continuous column is analytical. Hits count observed grid touches. For the historical study install the Python requirements and use an audited panel. See [reproduction](#reproduce).

### Reproduce numerical validation without private quotes

After the build and Python setup, run the following at the repository root. The simulation has four nested path budgets across 32 seeds and can take several minutes. The [notebook](notebooks/barrier_option_model_risk.ipynb) displays the retained results immediately.

```sh
python -B -m research.validation.robustness
```

## Historical first passage

The v0.3 study measures how often a terminal return misses a barrier crossing. In 5,114 overlapping 63-session SPX windows, 967 touched a barrier 10% below the starting close. Only 336 finished at or below it. The other 631 accounted for **65.25% of observed hits**.

![First passage and recovery under five monitoring conventions](evidence/passage/passage.svg)

Johnson SU estimated a 5.78% terminal breach frequency against 6.57% observed. Daily lows recorded hits in 18.91% of windows. Even an exact terminal frequency would omit the 12.34 percentage points attributable to recovery. The paired 95% block interval for that gap was 8.02 to 16.88 points.

[Historical barrier study](docs/passage.md) · [All 40 scenarios](evidence/passage/crossings.csv) · [First hits](evidence/passage/first.csv) · [Terminal fits](evidence/passage/terminal.csv)

## Return distributions

Across 4,512 daily forecasts, volatility-scaled Johnson SU produced 49 lower 1% breaches against roughly 45 expected. Student’s t produced 80 and Gaussian 105. Student’s t had marginally lower quantile loss in this 504-observation comparison.

![Matched daily forecasts and downside tail accuracy](evidence/returns/forecasts.svg)

Johnson SU gained 0.00480 log-score units per forecast over Student’s t after volatility scaling (95% paired block interval 0.00167 to 0.00787). With raw returns the corresponding interval included zero. Weekly and monthly results also remain inconclusive.

[Study, methods and reproduction](docs/distributions.md) · [Forecast evidence](evidence/returns) · [Q-Q plots](evidence/returns/qq.svg)

## Market data validation

The earlier v0.1.2 audit examines implied carry before pricing. Of 75,093 SPX date-expiry groups that passed within-expiry parity, 1,628 need review. Among expiries 7–14 days away, 17.82% produced negative annualised yields, compared with zero of 15,383 beyond 180 days.

![Negative implied yield frequencies by maturity and VIX](evidence/full/negative.svg)

| Classification | Groups | Intended use |
|---|---:|---|
| Accepted | 63,892 | Unflagged candidates on 2,718 dates |
| Warning | 9,573 | Retain for sensitivity analysis |
| Review | 1,628 | Inspect before use |
| Rejected | 12,063 | Outside support or failed original screen |

The [full audit](evidence/full/summary.json) covers 132 months, 14,750,241 raw records and 1,843,328 withheld strike pairs. The [quality report](evidence/full/diagnostics.json) records the full v0.1.2 macOS run at c11fb5f. All 1,843,328 withheld pairs had positive parity band widths. This measures coverage of the spread calculation. Error magnitudes require the per-expiry data. [Two-month pilot](evidence/pilot-quality.json)

[Annual results](evidence/full/year.csv) · [Maturities](evidence/full/maturity.csv) · [VIX buckets](evidence/full/vix.csv) · [Diagnostic rules and limitations](docs/validation.md)

[Recorded pilot and input hashes](evidence/pilot.json) · [Source URLs](config/sources.json) · [Monthly fingerprints](config/optionsdx.csv)

## Reproduce

Run at the repository root with Python 3.11 or 3.12 and curl. The unit tests require no market files.

```sh
python3 -m venv scratch/venv
source scratch/venv/bin/activate
python -m pip install -r requirements.txt
python -B -m unittest discover -s .tests
python -B -m research.data.download
python -B -m research.data.audit
python -B -m research.pricing.benchmark scratch/public/panel.csv
python -B -m research.pricing.convergence scratch/public/panel.csv
python -B -m research.pricing.heston scratch/public/panel.csv
python -B -m research.pricing.model_risk scratch/public/panel.csv
python -B -m research.visualisation.barrier_plot
python -B -m research.distributions.passage scratch/public/panel.csv
python -B -m research.distributions.study scratch/public/panel.csv
```

Obtain [OptionsDX SPX End of Day](https://www.optionsdx.com/product/spx-option-chain/) monthly files separately. Point to the existing unmodified archive for the [local volatility study](https://github.com/KVInator/local-vol-spx/blob/main/docs/data.md) or another directory with the same files.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.data.audit --options "$archive" --pilot
python -B -m research.data.diagnose scratch/pilot
python -B -m research.data.audit --options "$archive"
python -B -m research.data.diagnose scratch/full
```

With existing v0.1.1 outputs, run only the final diagnose command after updating dependencies. It preserves the inputs and writes scratch/quality-full/classified.csv, diagnostic tables, diagnostics.json and negative.svg. Use quality for downstream selection. The original status column describes within-expiry checks only.

The pilot requires only spx_eod_201901.txt and spx_eod_201902.txt. Full mode requires every month from January 2013 through December 2023 (14,750,241 rows in the reference manifest). A missing file, changed hash or unexpected dimensions stops the run. Only the file names, checksums and row counts from the prior audit are included. Keep raw inputs private.

## Reading the outputs

Each run writes under scratch/public, scratch/pilot or scratch/full. Use summary.json as the completion marker. The downloader reuses scratch/raw files. Archive that directory before refreshing. Live providers may revise history or roll the FRED SP500 window, so compare fingerprints before comparing counts.

* panel.csv aligns Yahoo Finance OHLC via Kaggle with Cboe SPX and VIX closes and FRED observations by date. Close gaps are Yahoo minus Cboe after rounding both to two decimals. The optional FRED SP500 column supports further review. The original fields remain unchanged. Daily highs and lows do not reconstruct crossing times.
* DGS1MO, DGS3MO, DGS6MO and DGS1 are annual Treasury yields in percent. The derived curve uses the convention below. Missing dates are never filled using future observations.
* chains.csv adds each session's vendor spot, vendor minus Cboe close, raw rows, qualifying pairs and off-clock rows. A blank option record means no session data. Zero pairs means observations failed the screen.
* A pair requires a 16:00 New York timestamp, unique date-expiry-strike key, finite positive bids and asks on both sides, uncrossed markets, at least seven calendar days to expiry and strike within 10% of spot. Locked positive markets pass. The diagnostic stage separately flags scheduled early closes even when vendor timestamps read 16:00. Eligibility does not establish liquidity or put-call parity.

The files leave SPX versus SPXW identity and AM versus PM settlement unresolved. Review timing, carry and quote quality before calibration. The current Black–Scholes scenarios use explicit contract assumptions. The calibration pilot uses the stated settlement approximations. The cross-model experiment standardises carry and observation dates.

## Estimation conventions

1. **Prices.** The study_close column requires two matching closes to cents inside the rounded daily range. The decision column records the agreeing sources or reason for exclusion. Feeds may share upstream data. Agreement is a screening rule. No return crosses a missing close. Keep the complete calendar when computing rolling statistics. The largest raw disagreement was 31.09 points on 22 December 2000.
2. **Discounts.** Each 2013–2023 session uses the most recent strictly prior complete FRED observation within seven calendar days. The rate_date field records that date. Treat annual Treasury percentage yields as nominal semiannual zero-rate proxies, giving D(t) = (1 + y/200)^(-2t) at 1, 3, 6 and 12 months. Interpolate log discounts from D(0) = 1 on ACT/365 fixed. No extrapolation. This approximation omits par bootstrapping, OIS basis and vintage revisions.
3. **Forwards.** Within each date and expiry, reserve every third strike in ascending order starting at strike number three. Estimate F as the median of K + (Cmid − Pmid)/D on remaining strikes. Predict D(F − K) on held-out strikes. Measure absolute midpoint errors in index points and coverage within [Cbid − Pask, Cask − Pbid]. A minimum of eight pairs and 50% held-out coverage are research choices. Wide spreads can make this screen permissive. The holdout is used for screening and cannot independently establish pricing accuracy.
4. **Carry.** In carry.csv each date-expiry joins the daily market panel. For status accepted, implied_q = −ln(DF/S)/t uses the contemporaneous OptionsDX spot and calendar days to expiry. Units are continuous annual decimals. Check quality before using forwards. Retain all rejected rows for diagnostics. Expiries with no screened quotes have no row. The pilot range was −5.08% to 8.47%. Short maturities magnify small spot and timing differences. No clipping or automatic substitution is applied.

The pilot verifies two monthly hashes. The full command requires 130 additional local files. It writes scratch/full/summary.json only after successful processing. A public-only run produces the daily panel without option estimates.

### Calendar reconciliation in v0.1.1

The audit writes vendor-only dates and counts to off_calendar.csv. Raw rows include those records. Session, eligible pair and carry statistics use only matched dates. Missing reference sessions remain blank in chains.csv. No dates are shifted. The earlier [archive review](https://github.com/KVInator/local-vol-spx/blob/main/docs/data.md) found 10 extra dates and 24 missing sessions. These are historical checks, not hard-coded exclusions.

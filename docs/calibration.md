# Heston calibration and identification

[Market calibration](#market-calibration) · [Calibration validation](#calibration-validation) · [Daily calibration](#daily-calibration) · [Historical diagnostics](#historical-diagnostics) · [Identification and reproducibility](#identification-and-reproducibility)

[Evidence catalogue](evidence.md) · [References](references.md) · [Reproduction](reproduction.md)

Estimate five parameters from screened vanilla prices and hold out strikes for evaluation. The empirical question is whether similar vanilla errors identify similar barrier prices. The four-date pilot, five market snapshots and full historical population have different denominators.

## Market calibration

Can Heston reproduce SPX midpoints at strikes excluded from both forward estimation and calibration? The [published fit table](../evidence/calibration/fits.csv) retains three starts per objective for four sessions, including the nonselected solutions. These 2019 dates cover VIX closes of 14.91 to 23.22. Only one exceeds 20. The five-date study in the reproduction section extends the range. The [Mac results and diagnostics](calibration.md#calibration-validation) cover this extension.

### Quote and curve controls

Use the audited [archive fingerprints](../research/config/optionsdx.csv), existing 16:00 New York paired quote filters and [lagged Treasury discounts](data.md#estimation-conventions). Within each date and expiry reserve every fifth sorted strike starting with number five. Refit parity using the remaining strikes and the existing internal every-third split. Retain only accepted [carry quality](data.md#implied-carry-validation). This recalculation prevents the outer test midpoints entering the forward. It can change the forward relative to the original all-strike audit. Each calibration is a single-session snapshot, so the prior-session jump diagnostic is unavailable. Treat unresolved settlement conventions as a limitation.

Use 21–300 calendar days, absolute log strike over forward at most 0.085, OTM midpoint at least 0.50 and width at most 35% of midpoint. Choose puts below the forward and calls elsewhere. Require ten training observations per expiry and choose the nearest eligible maturities to 30, 60, 90, 180 and 270 days, dropping duplicates. Require at least three maturities. This holdout measures interpolation conditional on screening. It cannot establish out-of-time performance.

### Estimation

The [C++ library](../cpp/models/fourier.cpp) integrates the shifted log-forward characteristic function using 192 Gauss–Legendre nodes with the map u = 8(1+x)/(1−x). It reuses each transform across strikes. The [Python runner](../research/calibration/calibrate.py) uses bounded nonlinear least squares with Jacobian scaling and up to 250 function evaluations per start. Fit one vector per date and objective. In order of initial variance, mean reversion, long-run variance, volatility of variance and correlation, the bounds are

| | v0 | κ | θ | ξ | ρ |
|---|---:|---:|---:|---:|---:|
| Lower | .001 | .1 | .001 | .03 | −.98 |
| Upper | 1.5 | 15 | 1.5 | 4 | .2 |
| Start 0 | .04 | 2 | .04 | .4 | −.7 |
| Start 1 | .12 | .6 | .08 | 1.2 | −.4 |
| Start 2 | .025 | 6 | .05 | .8 | −.85 |

Feller compliance is not imposed. Minimise half the sum of squared midpoint residuals in points or divided by max(quoted width, 0.50). Select the lowest converged cost within each objective. Compare objectives on the same unscaled holdout. Cost magnitudes across objectives have different units. The condition number uses the residual Jacobian with columns scaled by fitted parameters. It measures local conditioning and cannot establish global uniqueness. Boundary flags use the optimiser's active set.

### Independent checks

QuantLib prices a zero-rate Heston option on each fitted forward. Multiplying by the corresponding discount recovers the present value under deterministic carry. The two implementations share the market inputs and Heston model. The largest difference is 0.00001363 points. Increasing the C++ order to 288 changes prices by at most 0.00001392. The runner stops above 0.001 for either check. Neither test bounds all numerical error.

Reported MAE, RMSE and bid–ask inclusion use QuantLib prices. The 1,112 training observations and 275 test observations are reused across objectives. Equal-date mean test MAE is 1.0694 points under the points objective and 1.1988 under spread weighting. Equal-date inclusion is 27.38% and 27.05%. This weak spread fit warrants caution in downstream model comparisons. Carry, quote timing and settlement assumptions can contribute alongside model limitations. The small dependent sample does not justify a general winner.

### Reproduction

After the [Release build](../README.md#run-the-c-engine) and full audit, run from the root.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.calibration.calibrate scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.calibration.calibrate scratch/full/panel.csv --options "$archive"
```

The first command uses January and February 2019. The second uses December 2018, December 2019, March 2020, June 2022 and December 2023, matching the earlier pricing snapshots. Only those monthly files are needed for each command. Keep raw quotes private. Each command writes fits.csv and then run.json beneath scratch/calibration-pilot or scratch/calibration-snapshots. The pilot evidence uses Python 3.12, GCC 14.2 and pinned requirements. Small platform differences can change the selected start among close solutions.

## Calibration validation

### Evidence and scope

The [Mac snapshot summary](../evidence/validation/snapshots.csv) transcribes the selected fits from the archived calibration run at 7b0491c. Parameters and errors are rounded. Inside counts use the reported fractions and denominators. All 30 starts converged across five sessions, two losses and three starts. The recorded panel and manifest hashes match the [pilot record](../evidence/calibration/run.json). The [snapshot diagnostics](../evidence/validation/mac) and tables marked `study=snapshots` preserve the five-date run, including its two original numerical exceptions. The separate quote diagnostics use the four 2019 pilot dates with the [original split](calibration.md#market-calibration). No raw option files are redistributed.

| Objective | Mean daily MAE | Mean daily inclusion | Pooled inclusion |
|---|---:|---:|---:|
| Points | 1.3479 | 44.80% | 125/308 |
| Spread | 1.3236 | 53.19% | 151/308 |

On 16 March 2020 both fits put 41 of 45 withheld options inside the spread despite the largest daily absolute errors. Wider spreads could explain this. The March short, medium and long median widths were 6.80, 6.61 and 12.905 points, each the widest in its group. This supports the spread explanation without establishing causality. Neither loss wins on every date. On 29 December 2023 the mean reversion estimates are 1.889 and 4.407 despite a test MAE difference of only 0.040 points.

### Diagnostics on actual withheld quotes

The runner reconstructs the sample from checksum-verified months and checks the held-out count and QuantLib MAE against each retained fit. The pilot reads published fits. Snapshot mode reads the previous local calibration. All figures below refer to the pilot.

* [Residuals](../evidence/validation/buckets.csv) split separately by calendar days (up to 60, 61–120, above 120) and log strike over forward (up to −0.025, through +0.025, above +0.025). Each row reports full spread percentiles, signed model minus midpoint bias, MAE, inclusion and absolute Black implied volatility error in basis points. Invert both prices with matching carry. Failed inversions are excluded from IV metrics and counted by n minus iv_n. Avoid summing across both partitions.
* [Local sensitivities](../evidence/validation/shocks.csv) change each parameter multiplicatively by ±1% or the annual continuous dividend yield by ±10 bp. Update the forward by exp(−Δq T), keeping discount and strikes fixed. Use parity if the original option switches moneyness. This measures a fixed-parameter carry shock without recalibration. Mean absolute changes average 0.2393 SPX points across both signs and all eight carry comparisons. Parameter shocks measure local exposure, not a confidence region.
* [Feller refits](../evidence/validation/feller.csv) preserve the original objectives, bounds, strike assignments and three initial vectors except for volatility of variance. Use fractions 0.50, 0.80 and 0.99 of the interval from 0.03 to min(4, √(2κθ)). Floor θ at 0.03²/(2κ) when needed for feasibility. Select the lowest converged training cost. All 24 starts converged. Held-out MAE rose in all eight fits. The January 16 points fit reached the correlation bound of −0.98. The largest restricted repricing gap was 0.000642 points.
* [Integration orders](../evidence/validation/orders.csv) compare the C++ library against QuantLib on the original test strikes. The largest discrepancy decreased from 0.000196 at order 128 to 7.73 × 10⁻⁹ at 384. This does not bound shared numerical error.

### Independent numerical controls

Filter the [shared tables](evidence.md#shared-tables) by `study`. Orders and shocks distinguish pilot dates from snapshots. Controls compare the reference and Mac runs on identical snapshot vectors. Integration separates the synthetic grid from the market holdout.

[Controls](../evidence/validation/controls.csv) reuse the ten rounded snapshot vectors on a standardized grid. Use forward 100, discount 1, 17 equally spaced log strikes from −0.08 to 0.08 and maturities 21, 30, 60, 90, 180 and 270 days. Maximum absolute errors compare against QuantLib. Remaining columns give mean absolute shock effects in normalized units at order 384. These are numerical scenarios, separate from market residuals.

December 2019 drives the largest normalized discrepancy at orders 192 and 384. Increasing the order lowers the overall maximum from 1.93 × 10⁻⁵ to 2.23 × 10⁻⁷. The original Mac run's maximum of 0.000390 is in index points on actual strikes and includes training quotes.

### Downstream decisions

Use the unconstrained points fit as the absolute-price baseline and the spread fit as a parallel sensitivity. Pass both through identical carry, maturity and barrier conventions. Keep the Feller restriction as a separate challenge. All ten original fits violate the sufficient positivity condition. Use QE-M with explicit time refinement and an Euler comparison before attributing a barrier difference to model choice. Keep the two objectives visible even where one fits better. No barrier valuation is validated by these vanilla checks alone.

### Run from the repository root

After the Release build and [five-date calibration](calibration.md#reproduction), run

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.calibration.validation scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.calibration.validation scratch/full/panel.csv --options "$archive"
python -B -m research.calibration.quadrature --controls
```

The first two commands write buckets.csv, shocks.csv, orders.csv, feller.csv and run.json under scratch/validation-pilot and scratch/validation-snapshots. The final command needs no archive and writes scratch/controls.csv. Full notebook mode regenerates local snapshot fits before diagnostics. Published mode preserves the pilot and the original Mac summary separately.

### Five-date diagnostics

Both the maturity and moneyness partitions reproduce the held-out MAEs and inclusion counts for all ten selected fits. All 308 implied volatility pairs per objective inverted successfully. Equal-weight averages across date and objective cells give short, medium and long IV errors of 42.64, 19.99 and 27.74 volatility basis points. The corresponding put wing, centre and call wing errors are 28.96, 25.07 and 30.37. Initial variance shocks produced the largest mean absolute response among the relative parameter shocks (0.575 points). The ±10 bp yield shock averaged 0.276 points.

The constrained refits increased equal-date MAE from 1.3479 to 3.0015 for points and 1.3236 to 3.0657 for spread weighting. All ten solutions reached the Feller boundary to numerical precision. Five reached the correlation floor. In March 2020 both constraints were active under both losses. These differences include their interaction. The selected unconstrained vectors in snapshots.csv remain rounded research inputs. Use the original full-precision selected rows from scratch/calibration-snapshots/fits.csv for downstream calculations, with the points baseline and spread challenger on matching terms. Keep the constrained solutions for sensitivity only.

### Numerical acceptance

The tolerance remains 0.001 SPX points for both maximum independent discrepancy and quadrature refinement. Nonfinite discrepancies fail. Unconstrained fits retain 192 and 288 nodes. Constrained calibration still uses 192 nodes in the optimizer. Its final check now uses 768 and 1,024 nodes across training and withheld strikes, with adaptive QuantLib integration as reference. The [pilot rerun](../evidence/validation/pilot-recheck.csv) passed all eight cases. This validates the price at each selected vector. It does not establish convergence of the optimizer under a changed quadrature order.

The original December 2019 holdout discrepancies were 0.007048 and 0.003403. The [stress check](../evidence/validation/integration.csv) evaluates both retained parameter vectors at every integer maturity from 21 to 300 days and 35 equally spaced log strikes from −0.085 to 0.085, forward 3,500 and unit discount. The largest discrepancy against adaptive QuantLib fell from 0.01154 at 192 nodes to 0.000044 at 768. Maximum refinement was 0.000035. The fixed-order QuantLib reference itself moved by up to 0.000440. These are discrete numerical controls. No original December strikes were present in the ZIP.

### Original-strike check

After rebuilding, run the control grid and the independent market replay from the repository root.

```sh
python -B -m research.calibration.quadrature
python -B -m research.calibration.quadrature --options "$HOME/GitHub/local-vol-spx/scratch/data/raw"
```

The second command uses only the verified December 2019 file and scratch/full/panel.csv. It checks 64 holdout strikes, reproduces the archived 192-node discrepancy within 0.000001 and tests the revised tolerance without refitting. Results go to scratch/recheck-market.csv. The [Mac replay](../evidence/validation/integration.csv) on cf4bf70 passed all 128 comparisons. The retained console values are rounded to six decimal places. The largest refined gap was 0.000011 points.

## Daily calibration

From the repository root after the Release build, use the full audited panel for both commands. The pilot requires two verified monthly files. The full run requires all 132.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.calibration.history scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.calibration.history scratch/full/panel.csv --options "$archive" --workers 2
```

Each process reads one month at a time. The default is two workers. Use one to reduce memory use. Avoid concurrent runs in the same folder. Restart the same command after interruption. Completed month files are replaced atomically and checked against their contents, session dates, panel, archive manifest, source modules, numerical library and dependency versions. Raw monthly hashes are checked again on reuse. An unfinished month runs again. Use `--fresh` to recompute the selected scope after a rebuild or code change.

### Population and decisions

Record each of the 2,768 XNYS sessions from 2013 through 2023, including dates without screened pairs. The earlier 2,718 dates had at least one quality-accepted expiry before the calibration split. Here every fifth strike within expiry is withheld before parity estimation. As in the 29-date comparison, quality checks use a single session, so the cross-date jump flag is inactive. Require at least three eligible maturities from the [existing selection](calibration.md#market-calibration). No time-series smoothing or previous-day starting values enter the fit.

Use point loss as primary and spread weighting as a separate sensitivity. Keep three starts and the original bounds. The additional December 2022 floors remain diagnostics. Record the number of converged starts, total optimizer function evaluations, selected parameters, active bounds, scaled Jacobian condition number, training and held-out errors in index points and fractions inside quotes. A failed primary remains failed even if the spread fit passes. An excluded session never reached calibration.

The C++ transform already batches strikes by maturity. At order 192 a worker caches phases for up to eight grids of at most 512 strikes each. Any change in integration nodes or log strikes requires a matching grid or recomputation. Higher orders bypass the cache. Independent QuantLib repricing and order changes must each be at most 0.001 index points with parameters held fixed. Review both columns, including near misses. These checks do not bound estimation uncertainty.

### Evidence

The [pilot](../evidence/calibration/history/run.json) covers 40 sessions. Median held-out bid-ask containment was 22.22% for points and 24.99% for spread weighting. All 80 fits had 2κθ/ξ² below one. Retain them for variance discretisation checks. Numerical acceptance alone says little about quote fit. Restarting with January cached and February recomputed with one worker reproduced the two-worker objectives file byte for byte.

Inspect scratch/history-pilot.zip or scratch/history.zip. Each contains run.json, sessions.csv, objectives.csv and comparison.csv. The last table reports fresh minus archived parameters and diagnostics for overlapping date, objective and floor combinations. Missing comparisons retain a status. Only 22 January 2019 overlaps the pilot and the Mac study. The largest absolute held-out MAE change there was about 0.00000733 points. Differences across platforms and fits need review before using the full results. Keep monthly checkpoints and licensed quotes local.

## Historical diagnostics

### What the archive establishes

The [Mac baseline](../evidence/calibration/review/run.json) retains 2,714 accepted point fits. Of 2,768 sessions, 24 lacked screened pairs, 21 had no eligible expiry and eight lacked three maturities. All six failed fits had three converged starts. Their logs stop after fixed-order reference pricing and before the adaptive reference returned. Five affect spread weighting only. The point fit for 15 August 2023 remains excluded. Never substitute the other objective.

The standard comparison uses the −0.98 floor. Two additional December 2022 diagnostics enter only the prior-run reconciliation. Every pilot record matches on shared fields. The 60 archived comparison fits agree on parameters, status, held-out MAE and both numerical gates. The strike holdout tests interpolation within each session. It provides no forecast evidence.

| Daily summary | Points | Spread |
|---|---:|---:|
| Accepted sessions | 2,714 | 2,710 |
| Median held-out MAE in spot bp | 2.483 | 2.526 |
| Median held-out bid-ask containment | 37.50% | 39.54% |
| Active bounds | 107 | 77 |
| Feller ratio below one | 2,694 | 2,696 |

Annual and VIX tables give equal weight to days. The [year table](../evidence/calibration/review/year.csv) shows the containment decline before 2020 and the 2020 error peak. Quote widths, contract mix and model limitations may all contribute. The [regime table](../evidence/calibration/review/regime.csv) uses upper-inclusive VIX cuts at 15, 20 and 30. The [severity table](../evidence/calibration/review/severity.csv) uses descriptive, lower-inclusive bins for 2κθ/ξ². Twelve primary ratios fall below 0.1. Carry these cases into variance simulation checks.

### Independent challenges

The [selection](../evidence/calibration/review/targets.csv) is retrospective. Keep the baseline fixed.

* Revisit all six failures strike by strike with adaptive QuantLib. Only the local private.csv records offending strikes. Separately check the six and 55 accepted fits with refinement above 0.0009. Integrate the difference of the two Heston probability integrands on the positive half-line by adaptive SciPy quadrature. The implementation uses the characteristic function at u and u−i, while the C++ Lewis engine uses u−i/2. Both assume the same model. Reject an unsuccessful integral or an estimated error above 0.00001 point. Require both the gap to order 1024 and the change from 768 to 1024 to be at most 0.001 point. Record unresolved cases. These checks hold parameters fixed.
* Challenge every active bound separately, restarting at the fitted vector. Halve an active lower bound or multiply an upper bound by 1.5, with a separate correlation floor of −0.995. The 184 boundary fits produce 188 perturbations.
* Add slow and fast mean-reversion starts for 80 fits, covering condition numbers of at least 1,000 and selected dates in November 2016, March and August–September 2020, December 2022 and August 2023. Retain convergence, training cost changes, parameters and held-out scores. Check each converged alternative against adaptive QuantLib and orders 576 and 768. A missing MAE difference for an originally failed fit reflects the missing baseline score.
* Reconstruct accepted held-out sets for each objective. Compare counts and average absolute error with the archive. Report cell counts, median full width in points and spot basis points, mean error magnitude and containment. Tenors split at 45 and 120 days. Log strike over forward splits at −0.025 and 0.025. Cutoffs belong to the lower bucket. The selection still conditions on quote quality. Changes in these cells alone cannot identify vendor effects.

The two-month control run reproduced 40 sessions and checked both 22 January 2019 fits. Maximum inversion discrepancy was 2.11e−10 points. Four additional starts passed. The complete quote replay still needs the original archive.

### Reproduction

Run from the project root with the Release binaries. Keep the original history.zip unchanged. The first command regenerates summary tables in scratch/historical_review. The next two use that same full ZIP, including in pilot mode.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.calibration.historical_review scratch/history.zip scratch/history-pilot.zip scratch/full/panel.csv
python -B -m research.calibration.review_quotes scratch/history.zip scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.calibration.review_quotes scratch/history.zip scratch/full/panel.csv --options "$archive"
```

The two replay commands create scratch/review-pilot.zip and scratch/review.zip with inversion, refit and held-out bucket summaries. The replay runs sequentially with no checkpoint reuse. It leaves historical checkpoints untouched. Inspect status columns before interpreting any changes. Raw chains and private strike identifiers stay local.

### Independent inversion and refits

The [inversion results](../evidence/population/inversion.csv) verified all 61 fixed parameter vectors. Each of the six previous failures reproduced on one strike. Of 348 alternatives, 344 passed. The November 2016 fast start exhausted its evaluation budget, the September 2020 relaxed correlation fit breached the pricing gate and both extra August 2023 point starts hit the adaptive iteration limit. Preserve all four exceptions. Of 187 verified relaxations, 140 lowered held-out MAE. This sample deliberately targets binding constraints.

The [held-out cells](../evidence/population/quotes.csv) reconcile 308,517 quote evaluations across the two objectives, with shared quotes counted for each fit. Giving the nine cells equal weight, point-fit containment fell from 77.26% in 2015 to 47.26% in 2016. Median normalised widths narrowed in all nine cells. This motivates the [vanilla-matching study](model_risk.md#historical-repricing) without establishing a causal explanation.

## Identification and reproducibility

### Reconcile populations before comparing prices

The Mac release archive from 55b0459 contains 2,768 sessions. The ledger reconciles 53 input exclusions, 45 dates without eligible central maturity and 2,670 priced dates. Two objectives on 2,715 dates give 5,430 standard comparisons. Two additional point fits change the correlation bound on 19 December 2022. They count towards 5,432 attempts only.

Of the standard comparisons, 5,424 passed directly. The six alternative references match the original failed keys. All used exp-sinh at 1e-11, with maximum reference refinement 1.65e-10, independent gap 9.06e-9 or less, and zero measured barrier movement on the original screen. The previous 55 near-threshold flags remain in the historical review. This audit checks archived diagnostics and keys. Repeating all calibrations requires all 132 private files.

### A reproducible discrepancy

All 80 pilot fits match the corresponding Mac history on five parameters, quote counts, held-out MAE, RMSE and containment. Against the older Linux pilot, 24 passed and 56 exceeded the existing tolerances (relative 1e-5, absolute 1e-7, exact counts). Kappa exceeded tolerance 56 times, theta 26 and xi 14. Selected starts changed 53 times. Maximum absolute cost movement was below 7.49e-7. Maximum held-out MAE and RMSE movements were 0.0000162 and 0.0000371 points, rounded up. Counts and containment were unchanged. Both sets of independent checks verified all 56. Code fingerprints and platform differ. The comparison cannot isolate compiler, optimiser or source effects.

The release runner keeps every original flag. REPRODUCED WITH DRIFT requires the complete archived alternative on the compared fields, the same challenge keys, independent verification, held-out MAE and RMSE changes within 0.001 and reproduction of each seed-981 screen within 1e-9 point. This last bound checks repeatability of recorded outputs. It does not establish economic equivalence. Unrecognised drift stops the run for review.

### Local identification

For original parameters p, perturb each coordinate by h times its absolute value. Differentiate training residuals by central differences in these relative coordinates. Weight by inverse quoted width floored at 0.5 for the spread objective, or unity for points. Halving h from 1e-5 changes condition numbers by less than 1e-6 in relative terms. The median condition numbers were 63.63 for flagged and 63.11 for unflagged fits. The weakest right singular vector accounts for a median 99.46% of squared relative movement among flagged fits versus 82.75% elsewhere. This local, coordinate-dependent diagnostic does not establish global uniqueness.

Expected average variance over T years equals theta plus (v0 minus theta) times (1 minus exp(-kappa T)) divided by kappa T. Across all 80 fits the maximum absolute changes at 30, 90 and 365 days were below 1.35e-7, 1.98e-7 and 7.94e-7 variance units respectively.

### Paired barrier study

Spot and strike 100, zero dividends, the date's one-month rate held flat, 30/365 years, barriers at 95 and 105. Each fit pair shares fixed random draws per QE-M step even when variance branches differ. Compare Mac minus Linux discounted cash flows on each path, using 84 steps and 1, 7 or 21 equally spaced observations including maturity. Each schedule includes calls and puts, both directions and both legs. The 60-day stress doubles the steps and uses 1, 14 or 42 observations and barriers at 98 and 102.

| Design | Fits | Paths per seed | Largest absolute change per 100 |
|---|---:|---:|---:|
| Original seed 981 screen | 56 | 16,384 | 0.00288685 |
| Aligned seed 982 | 56 | 16,384 | 0.00031165 |
| Aligned seed 982 | 56 | 65,536 | 0.00018103 |
| Escalated seeds 982 and 1982 | 7 | 262,144 | 0.00008152 |
| 60-day stress, seed 982 | 7 | 65,536 | 0.00012407 |

Escalate if either original or aligned 65,536-path screen exceeds 0.001. Only the seven original cases qualified. Changing seed and draw alignment together prevents attributing the differences solely to alignment. Budgets within each stream are nested. Peaks are selected across legs and schedules. Their 1.96 SE half-widths use the sample variance of paired differences divided by path count, and require at least 30 positive payoffs in both models and nonzero SE. These are nominal individual diagnostics, without simultaneous coverage. Among escalated peak legs at most four paths changed hit status per run. Rare switches can dominate uncertainty even when payoffs are frequent. No equivalence, general hedge stability or historical repricing claim follows.

### Reproduce after building

Run from the repository root. The first command needs only committed inputs. The second needs the audited panel and two pilot months. Outputs go under scratch/stability. Compare peaks.csv, and geometry.csv with [the frozen results](../evidence/reproducibility). legs.csv contains 3,696 individual comparisons including nested budgets.

```sh
python -B -m research.calibration.stability
python -B -m research.calibration.identification scratch/public/panel.csv --options "$archive"
```

The pilot.csv reference retains Mac fit summaries, rates and the original screen magnitudes for flagged cases. Blank prior values identify unscreened fits. No raw chains are distributed.

The [archive reconciliation](../evidence/reproducibility/audit.json) records the original Mac ZIP fingerprint and counts. Its [one-time verifier](https://github.com/KVInator/barrier-option-model-risk/blob/0eb48e9/research/release_audit.py) remains available at the original revision. New runs use the [release checks](reproduction.md#execution-and-verification). The comparison to the re-serialized Mac pilot allows 1e-14 relative plus 1e-16 absolute for finite continuous fields to accommodate CSV rounding. Keys and quote counts remain exact.

# Historical calibration review

## What the archive establishes

The [Mac baseline](../evidence/historical_review/run.json) retains 2,714 accepted point fits. Of 2,768 sessions, 24 lacked screened pairs, 21 had no eligible expiry and eight lacked three maturities. All six failed fits had three converged starts. Their logs stop after fixed-order reference pricing and before the adaptive reference returned. Five affect spread weighting only. The point fit for 15 August 2023 remains excluded. Never substitute the other objective.

The standard comparison uses the −0.98 floor. Two additional December 2022 diagnostics enter only the prior-run reconciliation. Every pilot record matches on shared fields. The 60 archived comparison fits agree on parameters, status, held-out MAE and both numerical gates. The strike holdout tests interpolation within each session. It provides no forecast evidence.

| Daily summary | Points | Spread |
|---|---:|---:|
| Accepted sessions | 2,714 | 2,710 |
| Median held-out MAE in spot bp | 2.483 | 2.526 |
| Median held-out bid-ask containment | 37.50% | 39.54% |
| Active bounds | 107 | 77 |
| Feller ratio below one | 2,694 | 2,696 |

Annual and VIX tables give equal weight to days. The [year table](../evidence/historical_review/year.csv) shows the containment decline before 2020 and the 2020 error peak. Quote widths, contract mix and model limitations may all contribute. The [regime table](../evidence/historical_review/regime.csv) uses upper-inclusive VIX cuts at 15, 20 and 30. The [severity table](../evidence/historical_review/severity.csv) uses descriptive, lower-inclusive bins for 2κθ/ξ². Twelve primary ratios fall below 0.1. Carry these cases into variance simulation checks.

## Independent challenges

The [selection](../evidence/historical_review/targets.csv) is retrospective. Keep the baseline fixed.

* Revisit all six failures strike by strike with adaptive QuantLib. Only the local private.csv records offending strikes. Separately check the six and 55 accepted fits with refinement above 0.0009. Integrate the difference of the two Heston probability integrands on the positive half-line by adaptive SciPy quadrature. The implementation uses the characteristic function at u and u−i, while the C++ Lewis engine uses u−i/2. Both assume the same model. Reject an unsuccessful integral or an estimated error above 0.00001 point. Require both the gap to order 1024 and the change from 768 to 1024 to be at most 0.001 point. Record unresolved cases. These checks hold parameters fixed.
* Challenge every active bound separately, restarting at the fitted vector. Halve an active lower bound or multiply an upper bound by 1.5, with a separate correlation floor of −0.995. The 184 boundary fits produce 188 perturbations.
* Add slow and fast mean-reversion starts for 80 fits, covering condition numbers of at least 1,000 and selected dates in November 2016, March and August–September 2020, December 2022 and August 2023. Retain convergence, training cost changes, parameters and held-out scores. Check each converged alternative against adaptive QuantLib and orders 576 and 768. A missing MAE difference for an originally failed fit reflects the missing baseline score.
* Reconstruct accepted held-out sets for each objective. Compare counts and average absolute error with the archive. Report cell counts, median full width in points and spot basis points, mean error magnitude and containment. Tenors split at 45 and 120 days. Log strike over forward splits at −0.025 and 0.025. Cutoffs belong to the lower bucket. The selection still conditions on quote quality. Changes in these cells alone cannot identify vendor effects.

The two-month control run reproduced 40 sessions and checked both 22 January 2019 fits. Maximum inversion discrepancy was 2.11e−10 points. Four additional starts passed. The complete quote replay still needs the original archive.

## Reproduction

Run from the project root with the Release binaries. Keep the original history.zip unchanged. The first command regenerates summary tables in scratch/historical_review. The next two use that same full ZIP, including in pilot mode.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.calibration.historical_review scratch/history.zip scratch/history-pilot.zip scratch/full/panel.csv
python -B -m research.calibration.review_quotes scratch/history.zip scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.calibration.review_quotes scratch/history.zip scratch/full/panel.csv --options "$archive"
```

The two replay commands create scratch/review-pilot.zip and scratch/review.zip with inversion, refit and held-out bucket summaries. The replay runs sequentially with no checkpoint reuse. It leaves historical checkpoints untouched. Inspect status columns before interpreting any changes. Raw chains and private strike identifiers stay local.

## Completed Mac replay

The [inversion results](../evidence/population/inversion.csv) verified all 61 fixed parameter vectors. Each of the six previous failures reproduced on one strike. Of 348 alternatives, 344 passed. The November 2016 fast start exhausted its evaluation budget, the September 2020 relaxed correlation fit breached the pricing gate and both extra August 2023 point starts hit the adaptive iteration limit. Preserve all four exceptions. Of 187 verified relaxations, 140 lowered held-out MAE. This sample deliberately targets binding constraints.

The [held-out cells](../evidence/population/quotes.csv) reconcile 308,517 quote evaluations across the two objectives, with shared quotes counted for each fit. Giving the nine cells equal weight, point-fit containment fell from 77.26% in 2015 to 47.26% in 2016. Median normalised widths narrowed in all nine cells. This motivates the [vanilla-matching study](repricing.md) without establishing a causal explanation.

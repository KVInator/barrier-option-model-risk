# Market calibration | v0.7

Can Heston reproduce SPX midpoints at strikes excluded from both forward estimation and calibration? The [published fit table](../evidence/calibration/fits.csv) retains three starts per objective for four sessions, including the nonselected solutions. These 2019 dates cover VIX closes of 14.91 to 23.22. Only one exceeds 20. The five-date study in the reproduction section extends the range. The [Mac results and diagnostics](validation_calibration.md) cover this extension.

## Quote and curve controls

Use the audited [archive fingerprints](../config/optionsdx.csv), existing 16:00 New York paired quote filters and [lagged Treasury discounts](../README.md#estimation-conventions). Within each date and expiry reserve every fifth sorted strike starting with number five. Refit parity using the remaining strikes and the existing internal every-third split. Retain only accepted [carry quality](validation.md). This recalculation prevents the outer test midpoints entering the forward. It can change the forward relative to the original all-strike audit. Each calibration is a single-session snapshot, so the prior-session jump diagnostic is unavailable. Treat unresolved settlement conventions as a limitation.

Use 21–300 calendar days, absolute log strike over forward at most 0.085, OTM midpoint at least 0.50 and width at most 35% of midpoint. Choose puts below the forward and calls elsewhere. Require ten training observations per expiry and choose the nearest eligible maturities to 30, 60, 90, 180 and 270 days, dropping duplicates. Require at least three maturities. This holdout measures interpolation conditional on screening. It cannot establish out-of-time performance.

## Estimation

The [C++ library](../cpp/models/fourier.cpp) integrates the shifted log-forward characteristic function using 192 Gauss–Legendre nodes with the map u = 8(1+x)/(1−x). It reuses each transform across strikes. The [Python runner](../research/calibration/calibrate.py) uses bounded nonlinear least squares with Jacobian scaling and up to 250 function evaluations per start. Fit one vector per date and objective. In order of initial variance, mean reversion, long-run variance, volatility of variance and correlation, the bounds are

| | v0 | κ | θ | ξ | ρ |
|---|---:|---:|---:|---:|---:|
| Lower | .001 | .1 | .001 | .03 | −.98 |
| Upper | 1.5 | 15 | 1.5 | 4 | .2 |
| Start 0 | .04 | 2 | .04 | .4 | −.7 |
| Start 1 | .12 | .6 | .08 | 1.2 | −.4 |
| Start 2 | .025 | 6 | .05 | .8 | −.85 |

Feller compliance is not imposed. Minimise half the sum of squared midpoint residuals in points or divided by max(quoted width, 0.50). Select the lowest converged cost within each objective. Compare objectives on the same unscaled holdout. Cost magnitudes across objectives have different units. The condition number uses the residual Jacobian with columns scaled by fitted parameters. It measures local conditioning and cannot establish global uniqueness. Boundary flags use the optimiser's active set.

## Independent checks

QuantLib prices a zero-rate Heston option on each fitted forward. Multiplying by the corresponding discount recovers the present value under deterministic carry. The two implementations share the market inputs and Heston model. The largest difference is 0.00001363 points. Increasing the C++ order to 288 changes prices by at most 0.00001392. The runner stops above 0.001 for either check. Neither test bounds all numerical error.

Reported MAE, RMSE and bid–ask inclusion use QuantLib prices. The 1,112 training observations and 275 test observations are reused across objectives. Equal-date mean test MAE is 1.0694 points under the points objective and 1.1988 under spread weighting. Equal-date inclusion is 27.38% and 27.05%. This weak spread fit warrants caution in downstream model comparisons. Carry, quote timing and settlement assumptions can contribute alongside model limitations. The small dependent sample does not justify a general winner.

## Reproduction

After the [Release build](../README.md#run-the-c-engine) and full audit, run from the root.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.calibration.calibrate scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.calibration.calibrate scratch/full/panel.csv --options "$archive"
```

The first command uses January and February 2019. The second uses December 2018, December 2019, March 2020, June 2022 and December 2023, matching the earlier pricing snapshots. Only those monthly files are needed for each command. Keep raw quotes private. Each command writes fits.csv and then run.json beneath scratch/calibration-pilot or scratch/calibration-snapshots. The pilot evidence uses Python 3.12, GCC 14.2 and pinned requirements. Small platform differences can change the selected start among close solutions.

# Heston calibration validation | v0.7.2

## Evidence and scope

The [Mac snapshot summary](../evidence/validation/snapshots.csv) transcribes the selected fits from the user-supplied v0.7 run at 7b0491c. Parameters and errors are rounded. Inside counts use the reported fractions and denominators. All 30 starts converged across five sessions, two losses and three starts. The supplied panel and manifest hashes match the [pilot record](../evidence/calibration/run.json). The [six Mac outputs](../evidence/validation/mac) preserve the supplied five-date run, including its two original numerical exceptions. The separate quote diagnostics use the four 2019 pilot dates with the [original split](calibration.md). No raw option files are redistributed.

| Objective | Mean daily MAE | Mean daily inclusion | Pooled inclusion |
|---|---:|---:|---:|
| Points | 1.3479 | 44.80% | 125/308 |
| Spread | 1.3236 | 53.19% | 151/308 |

On 16 March 2020 both fits put 41 of 45 withheld options inside the spread despite the largest daily absolute errors. Wider spreads could explain this. The March short, medium and long median widths were 6.80, 6.61 and 12.905 points, each the widest in its group. This supports the spread explanation without establishing causality. Neither loss wins on every date. On 29 December 2023 the mean reversion estimates are 1.889 and 4.407 despite a test MAE difference of only 0.040 points.

## Diagnostics on actual withheld quotes

The runner reconstructs the sample from checksum-verified months and checks the held-out count and QuantLib MAE against each retained fit. The pilot reads published fits. Snapshot mode reads the previous local calibration. All figures below refer to the pilot.

* [Residuals](../evidence/validation/buckets.csv) split separately by calendar days (up to 60, 61–120, above 120) and log strike over forward (up to −0.025, through +0.025, above +0.025). Each row reports full spread percentiles, signed model minus midpoint bias, MAE, inclusion and absolute Black implied volatility error in basis points. Invert both prices with matching carry. Failed inversions are excluded from IV metrics and counted by n minus iv_n. Avoid summing across both partitions.
* [Local sensitivities](../evidence/validation/shocks.csv) change each parameter multiplicatively by ±1% or the annual continuous dividend yield by ±10 bp. Update the forward by exp(−Δq T), keeping discount and strikes fixed. Use parity if the original option switches moneyness. This measures a fixed-parameter carry shock without recalibration. Mean absolute changes average 0.2393 SPX points across both signs and all eight carry comparisons. Parameter shocks measure local exposure, not a confidence region.
* [Feller refits](../evidence/validation/feller.csv) preserve the original objectives, bounds, strike assignments and three initial vectors except for volatility of variance. Use fractions 0.50, 0.80 and 0.99 of the interval from 0.03 to min(4, √(2κθ)). Floor θ at 0.03²/(2κ) when needed for feasibility. Select the lowest converged training cost. All 24 starts converged. Held-out MAE rose in all eight fits. The January 16 points fit reached the correlation bound of −0.98. The largest restricted repricing gap was 0.000642 points.
* [Integration orders](../evidence/validation/orders.csv) compare the C++ library against QuantLib on the original test strikes. The largest discrepancy decreased from 0.000196 at order 128 to 7.73 × 10⁻⁹ at 384. This does not bound shared numerical error.

## Independent numerical controls

[Controls](../evidence/validation/controls.csv) reuse the ten rounded snapshot vectors on a standardized grid. Use forward 100, discount 1, 17 equally spaced log strikes from −0.08 to 0.08 and maturities 21, 30, 60, 90, 180 and 270 days. Maximum absolute errors compare against QuantLib. Remaining columns give mean absolute shock effects in normalized units at order 384. These are numerical scenarios, separate from market residuals.

December 2019 drives the largest normalized discrepancy at orders 192 and 384. Increasing the order lowers the overall maximum from 1.93 × 10⁻⁵ to 2.23 × 10⁻⁷. The original Mac run's maximum of 0.000390 is in index points on actual strikes and includes training quotes.

## Downstream decisions

Use the unconstrained points fit as the absolute-price baseline and the spread fit as a parallel sensitivity. Pass both through identical carry, maturity and barrier conventions. Keep the Feller restriction as a separate challenge. All ten original fits violate the sufficient positivity condition. Use QE-M with explicit time refinement and an Euler comparison before attributing a barrier difference to model choice. Keep the two objectives visible even where one fits better. No barrier valuation is validated by these vanilla checks alone.

## Run from the repository root

After the Release build and [five-date calibration](calibration.md#reproduction), run

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.calibration.validation scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.calibration.validation scratch/full/panel.csv --options "$archive"
python -B -m research.calibration.quadrature --controls
```

The first two commands write buckets.csv, shocks.csv, orders.csv, feller.csv and run.json under scratch/validation-pilot and scratch/validation-snapshots. The final command needs no archive and writes scratch/controls.csv. Full notebook mode regenerates local snapshot fits before diagnostics. Published mode preserves the pilot and the original Mac summary separately.

## Five-date diagnostics

Both the maturity and moneyness partitions reproduce the held-out MAEs and inclusion counts for all ten selected fits. All 308 implied volatility pairs per objective inverted successfully. Equal-weight averages across date and objective cells give short, medium and long IV errors of 42.64, 19.99 and 27.74 volatility basis points. The corresponding put wing, centre and call wing errors are 28.96, 25.07 and 30.37. Initial variance shocks produced the largest mean absolute response among the relative parameter shocks (0.575 points). The ±10 bp yield shock averaged 0.276 points.

The constrained refits increased equal-date MAE from 1.3479 to 3.0015 for points and 1.3236 to 3.0657 for spread weighting. All ten solutions reached the Feller boundary to numerical precision. Five reached the correlation floor. In March 2020 both constraints were active under both losses. These differences include their interaction. The selected unconstrained vectors in snapshots.csv remain rounded research inputs. Use the original full-precision selected rows from scratch/calibration-snapshots/fits.csv for downstream calculations, with the points baseline and spread challenger on matching terms. Keep the constrained solutions for sensitivity only.

## Numerical acceptance

The tolerance remains 0.001 SPX points for both maximum independent discrepancy and quadrature refinement. Nonfinite discrepancies fail. Unconstrained fits retain 192 and 288 nodes. Constrained calibration still uses 192 nodes in the optimizer. Its final check now uses 768 and 1,024 nodes across training and withheld strikes, with adaptive QuantLib integration as reference. The [pilot rerun](../evidence/validation/pilot-recheck.csv) passed all eight cases. This validates the price at each selected vector. It does not establish convergence of the optimizer under a changed quadrature order.

The original December 2019 holdout discrepancies were 0.007048 and 0.003403. The [stress check](../evidence/validation/recheck.csv) evaluates both retained parameter vectors at every integer maturity from 21 to 300 days and 35 equally spaced log strikes from −0.085 to 0.085, forward 3,500 and unit discount. The largest discrepancy against adaptive QuantLib fell from 0.01154 at 192 nodes to 0.000044 at 768. Maximum refinement was 0.000035. The fixed-order QuantLib reference itself moved by up to 0.000440. These are discrete numerical controls. No original December strikes were present in the ZIP.

## Original-strike check

After rebuilding, run the control grid and the independent market replay from the repository root.

```sh
python -B -m research.calibration.quadrature
python -B -m research.calibration.quadrature --options "$HOME/GitHub/local-vol-spx/scratch/data/raw"
```

The second command uses only the verified December 2019 file and scratch/full/panel.csv. It checks 64 holdout strikes, reproduces the archived 192-node discrepancy within 0.000001 and tests the revised tolerance without refitting. Results go to scratch/recheck-market.csv. The [Mac replay](../evidence/validation/recheck-market.csv) on cf4bf70 passed all 128 comparisons. The retained console values are rounded to six decimal places. The largest refined gap was 0.000011 points.

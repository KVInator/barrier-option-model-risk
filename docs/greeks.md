# Historical sensitivity and stress protocol

## Which results have been measured?

The [annual contrasts](../evidence/greeks/annual.csv) use all 2,670 priced sessions from the frozen historical archive. Within each year, subtract mean absolute gaps in the order indicated by the column. Matching and daily minus weekly are positive in all eleven years. The 5% minus 10% difference is negative in 2020, 2021 and 2022. These are retrospective patterns. A sign switch under a controlled shock can illustrate a mechanism but cannot establish what caused the historical reversal.

The [design](../evidence/greeks/design.csv) fixes 123 dates before simulation. Within each year sort priced dates by VIX, select the midpoint rank of each tenth and the maximum, add eligible event anchors and deduplicate. Use daily observations for all dates and weekly observations on every sixth sorted date starting at zero plus events (26 dates). Six daily dates receive the larger experiment, the eligible anchors plus any selected global extremes. This stratified stress sample overweights extremes. It cannot estimate unconditional historical frequencies.

The initial pilot covers the two January 2019 dates in this design, 3 and 15 January. The first includes weekly, larger-budget, finer-grid and recalibration controls. The [123-date results and independent controls](greek_review.md) use the private monthly strike records.

## Contract and estimators

Normalize spot to 100, preserve strike divided by initial spot, and use the original days/365, rate, continuous yield, observation counts, strike IV and point-fit parameters. The cash strike and barriers remain fixed when spot moves, except for the moving-barrier comparison. Observe immediately and at equal times including expiry. Touch counts. A shock to 95 immediately activates a down-and-in at 95 and extinguishes its out leg. This assumes a live instrument before the shock.

The C++ engine evaluates linear combinations of discounted path payoffs before computing sample means and standard errors. Each node in a model starts with the same seed. Aligned QE-M consumes a normal and a uniform for the variance transition regardless of branch, followed by the independent return normal. This preserves the original pricing engine's random sequence outside the new mode. BS uses exact lognormal transitions at observation times. Different seeds separate models, schedules and runs. Price differences across models combine SEs in quadrature. The normal 95% half-width is withheld when fewer than 30 paths have any positive node payoff in the stencil or estimated error is zero. This support criterion does not count barrier switches. Rare switches and heavy tails can still cause undercoverage.

| Output | Perturbation and units |
|---|---|
| delta, gamma | Symmetric first and second differences per normalized spot point, half-width 0.5 |
| moving | Delta with barrier scaled by shocked spot divided by 100 |
| barrier | Move the absolute level up and down by 0.5 on either side |
| vega, volga | First and second derivatives per decimal volatility, half-width 0.005. BS shifts flat IV, Heston shifts initial standard deviation only |
| vanna | Four corners in spot and volatility with the same widths |
| rate | Interest-rate Rho per decimal rate at fixed yield, half-width 50 bp |
| theta_day | Negative maturity derivative per calendar day using ±0.5 day, fixed observation count rescaled over remaining time |
| initial, theta, kappa, xi | Heston partial derivatives per parameter unit, symmetric 2% relative step. Theta here denotes long-run variance |
| rho | Spot-variance correlation derivative, step 0.01 or half the distance to the nearest bound |

Deep runs use half, standard and double widths for the first seven rows. These are finite-bump measurements. A discontinuous payoff can produce a noisy small-bump Gamma and biased large-bump Gamma. No automatic extrapolation or sign decision is applied.

## Stress and exposure

Stress values are shocked minus base prices. Spot moves by ±1, 3 and 5 points, volatility by ±1, 2 and 5 volatility points, rates by ±25, 50 and 100 bp, yield by ±25 and 50 bp and the barrier by ±1 and 2 points. Heston variance parameters, mean reversion and vol of vol move individually by ±10% and 25%. Correlation moves by ±0.05 and 0.10. Skip nonpositive volatility or correlations outside the open unit interval in absolute value. The skipped table records the affected model and schedule.

Joint shocks move spot by ±5 and volatility by ∓3 points. The skew stress takes spot to 95, raises initial volatility by five points, increases vol of vol by 25% and moves correlation halfway toward −1. The reversion scenario doubles kappa. These are illustrative scenarios. USD changes multiply normalized price changes by 100,000 for a $10 million spot-normalized exposure. Neither executable quotes nor hedging P&L are available.

For each common shock, reconstruct the signed model gap by adding the paired model change to the base gap before taking magnitudes. The reversal table compares mean magnitudes across eight legs at 5% and 10%. Flip is descriptive and carries no significance test.

## Checks and adverse results

Full base runs use 8,192 paths. Repeat and fine use 65,536 independent paths each with the original and doubled Heston integration grids at unchanged monitoring times. BS repeats use the same observation grid. The pilot uses 2,048 and 8,192. Grid flags mark unavailable intervals or a movement larger than the combined sampling half-width. The [pilot](../evidence/greeks/grid.csv) flags 59 of 792 Heston rows and 70 of 672 BS rows. Passing this check does not bound residual bias.

For 5% barriers compare identical BS stencils with discrete density quadrature (128 and 192 nodes per segment), using QuantLib vanilla values. For Heston, sum in and out sensitivities and compare with Fourier vanilla stencils at orders 768 and 1024. The sum of marginal SEs bounds the sampling SE of the sum. The Heston check cannot detect errors that merely redistribute value between legs. Inspect refinement and error separately. The control table includes correlated rows and duplicate vanilla checks by direction.

A 3 January 2019 down-and-out put Delta of −0.011357 differed from the quadrature value +0.016494 by −3.77 estimated SEs. The [post-selection repeat](../evidence/greeks/delta.csv) pools 16 new streams of 16,384 paths using seeds 58000000–58000015. Delta was +0.016570 with pooled SE 0.001429. Keep the original miss. The follow-up is conditional on selecting the discrepancy.

For surface risk invert eligible OTM mids. Retain the common subset with finite IV above 1%, preserve the held-out split and carry, shift IV by −1, 0 and +1 point, reconstruct mids and independently refit the point objective with three starts. Compare the two-sided derivative against initial-volatility Vega around the zero-shift refit on common paths. This is a parallel quote scenario without a guarantee of static arbitrage freedom. For the 5% down-and-in put the difference was 2.08246 ± 0.38294 per unit volatility (95% simulation interval). This excludes estimation uncertainty in fitted parameters.

## Reproduction

Use the Release build and pinned environment from the README. Keep the existing monthly checkpoints under scratch/repricing/months and scratch/repricing-pilot/months. New runs use independent directories and resume completed jobs after checking source and binary fingerprints.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.risk.risk_design scratch/full/panel.csv scratch
python -B -m research.risk.historical_risk --pilot
python -B -m research.risk.surface_risk scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.risk.delta_review
python -B -m research.risk.risk_exhibits
python -B -m research.risk.historical_risk --workers 2
python -B -m research.risk.surface_risk scratch/full/panel.csv --options "$archive"
```

The design rebuild writes scratch/design55. The runner consumes the committed design. Pilot exhibits go to scratch/exhibits55. The two full commands generate scratch/greeks.zip and scratch/surface.zip. Keep the raw option files and private checkpoints local.

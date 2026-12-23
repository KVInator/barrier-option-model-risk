# Historical barrier repricing

## Population and selection

The [Mac calibration review](../evidence/population/run.json) verified all six previously failed parameter vectors and 55 near-threshold fits by alternative inversion. Each prior failure affected one strike. The maximum gap over the 61 checks was 2.88e−7 points or less. The original 2,714 accepted primary dates remain identifiable by verification=original. The 15 August 2023 point fit and five other spread fits carry verification=alternative. Both primary and spread series now cover 2,715 dates before contract screening. The four [unresolved refits](../evidence/population/refits.csv) stay excluded. No held-out score selects a replacement fit.

For each date reuse the original strike split, parity curve and eligible maturities. Choose the nearest expiry to 30 days within 16 days and nearest strike to spot within two percentage points. Use the eligible OTM vanilla midpoint to infer one flat volatility for that strike, applying parity to the other right. The underlying inputs are observed or inferred. Barriers are hypothetical European contracts with zero rebate. Observe on equally spaced times including maturity, rounding days/7 and days × 252/365 for weekly and daily schedules. These are calendar approximations. Compare both rights, up and down, in and out, at 3%, 5% and 10% from spot. This gives at most 48 primary rows per date. The 29 preselected sessions also target 60 and 90 days and 95% and 105% strikes. Duplicate contracts are used once. Additional targets outside the windows are skipped.

## Matching and error controls

Hold strike, maturity, observation times, discount and forward fixed. Reprice the corresponding Heston vanilla by Fourier inversion at orders 768 and 1024. Require agreement within 0.001 index points. Invert the latter price to obtain the matched volatility and require the OTM Black–Scholes round trip to within 0.000001 point. Evaluate both Black–Scholes barriers by discrete quadrature with the existing 0.00001 point refinement check.

With Heston estimate H, market-volatility value M and matched value B, report signed differences per 100 spot.

| Field | Value |
|---|---|
| gap100 | 100(H − M)/spot |
| matched100 | 100(H − B)/spot |
| repricing100 | 100(B − M)/spot |

Only signed differences add. Matching one vanilla leaves distributional and path effects jointly present. For each in/out pair, matched differences must sum to the simulated vanilla minus the matched analytical vanilla, within 1e−8 per 100. That residual contains sampling and time discretisation errors. Pathwise allocation must give zero parity error. Half widths use 1.96 simulation standard errors for the total and matched differences, conditional on the inputs and numerical grid. Suppress intervals with fewer than 30 positive payoffs or zero sample error. Zero payoffs can reflect structure or sparse sampling.

## Sensitivities

The base C++ QE-M simulation uses 16,384 paths and at least 168 steps aligned to observations. Seeds depend on the position in the full frozen date list, selected contract and schedule. The same seed is used across fits. Weekly and daily samples use different seeds. Spread fits and verified sensitivity fits run on the core contract grid. Changes are descriptive. Shared seeds alone do not provide paired standard errors.

For the 29 dates and any primary Feller ratio below 0.1, repeat the central strike and maturity at all barrier distances with at least 336 steps, using QE-M with 65,536 paths and full truncation Euler with 16,384. The refined comparison changes both budget and grid. It cannot isolate a pure bias estimate. Record zero and negative variance fractions. For the five original snapshots also compare refined daily knockouts at 5% against two independent finite-difference meshes using actual maturity, yield and normalized strike. The pilot uses 22 January 2019. Mesh changes measure sensitivity, not a certified bound. Review discrepancies against both mesh change and MC standard error.

## Execution

Run from the root after a Release build. The [frozen inputs](../evidence/population) mean no calibration rerun is needed. To reconstruct those tables separately, run `python -B -m research.calibration.population scratch/history.zip scratch/review.zip scratch/full/panel.csv` and compare scratch/population.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.pricing.historical_barriers scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.pricing.historical_barriers scratch/full/panel.csv --options "$archive" --workers 2
```

Use the same command after interruption. Each completed month is checked against its file digest, inputs, Python pricing code and binaries. Use --fresh only after inspecting changed inputs. Keep monthly strike records private. The summary ZIP includes normalized model differences, diagnostic counts, Monte Carlo uncertainty, daily central means, grouped sensitivity changes, exceptions and PDE checks. Inspect complete_dates and exceptions before using results. Primary rows alone define the core study. Daily central means use the 5% barriers and eight legs. The full archive requires all 132 monthly files.

## Follow-up to the January control

The original down-and-out put estimate differed from the second PDE mesh by −0.00845 per 100, about −2.48 sampling standard errors. Because this discrepancy prompted the follow-up, retain the original row. Run `python -B -m research.validation.knockout_check scratch/repricing-pilot` after the pilot to repeat all four knockouts on four new streams of 65,536 paths and a third mesh (36 barrier cells, 144 variance intervals and 36 time steps per observation). The [repeat](../evidence/repricing/repeat.csv) gave 0.324612 for that put versus 0.325435 on the third mesh. The pooled standard error is the root sum of squared stream errors divided by four, 0.001726. All four repeat means were within 0.69 pooled standard errors of that mesh. This is a selected diagnostic on one date.

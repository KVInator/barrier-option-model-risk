# Barrier model risk

[Vanilla matching](#vanilla-matching) · [Historical repricing](#historical-repricing) · [Selection and pricing controls](#selection-and-pricing-controls) · [Attribution and inference](#attribution-and-inference)

[Evidence catalogue](evidence.md) · [References](references.md) · [Reproduction](reproduction.md)

Across 2,670 dates and 48 contracts per date, the mean absolute gap was 0.166423 per 100 initial spot. Matching one vanilla reduced it to 0.158996. Each absolute value is taken before averaging. The two means do not yield an additive decomposition. The five-date example below explains the mechanism before the historical study measures it.

## Vanilla matching

On 31 December 2019 the two models agree on the 30-day vanilla call struck at 100. Add a knockout at 105 and monitor it 21 times. The Heston estimate is 1.23301 (95% sampling interval 1.22595 to 1.24006), compared with 0.73670 under Black–Scholes at 11.8488% volatility. This is the largest absolute difference among the 40 central cases, selected after seeing the results.

| Up-and-out call per 100 spot | Heston | Black–Scholes | Heston minus Black–Scholes |
|---|---:|---:|---:|
| Observe at expiry only | 1.26240 | 0.89858 | 0.36382 |
| Amount lost by adding earlier observations | 0.02940 | 0.16188 | −0.13248 |
| Observe 21 times | 1.23301 | 0.73670 | 0.49630 |

The terminal payoff already differs because matching one vanilla leaves the distribution above 105 unconstrained. Earlier observations remove more value under Black–Scholes, adding 0.13248 to the gap. The Heston loss has a paired sampling half-width of 0.00188. This split measures the incremental effect of monitoring under each distribution. It does not isolate a pure change in path dynamics at a fixed terminal distribution.

![Up-and-out call decomposition across five dates](../evidence/pricing/barriers/gap.svg)

### Inputs and contracts

Use the [ten unconstrained snapshot fits](../evidence/validation/snapshots.csv) from the Mac calibration, at the precision recorded there. The five dates span 21 December 2018, 31 December 2019, 16 March 2020, 13 June 2022 and 29 December 2023. The point objective is the baseline. Spread weighting provides a second calibration for each date. See [fit quality and limitations](calibration.md#calibration-validation).

* Hold spot and strike at 100, maturity at 30/365 years and continuous yield at zero. Set the flat rate to −12 log(df1m) from the lagged Treasury proxy. This standardises carry across models on each date. The calibration used parity forwards. These scenarios do not reconstruct traded barrier quotes or reproduce the original forward curves.
* Price European calls and puts with one upper or lower barrier, knock-in or knock-out, zero rebate and distances of 3%, 5% and 10% from spot. A touch counts. Check inception and then 1, 7 or 21 equally spaced times including expiry. The grids are nested and use the same paths. They are not exchange calendars.
* Match the Heston at-the-money vanilla using adaptive QuantLib Fourier integration and inversion of the Black formula. Put–call parity matches the other right. Compute discrete Black–Scholes prices by Gaussian quadrature. The maximum change from 128 to 256 nodes was below 1.7 × 10⁻¹². The historical VIX proxy used in earlier experiments plays no role in this match.
* Simulate Heston with [martingale QE and full truncation Euler](pricing.md#heston-simulation). The solver advances between observations without triggering a barrier. There is no continuous Heston estimate or GBM bridge adjustment. On each path the discounted vanilla payoff goes to exactly one leg. The largest pathwise parity residual was zero. This identity also holds for a consistently misclassified hit, so separate checks matter.

### What changes the result?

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

### Independent checks and uncertainty

* **Expiry alone.** For a 105 up-and-in call use C(105) − 5 C′(105), and for a 95 down-and-in put use P(95) + 5 P′(95). The opposite knock-ins are zero. Subtract from the vanilla for knock-outs. Centred strike differences of adaptive QuantLib prices changed by at most 0.00000162 when halving spacing from 0.01 to 0.005. Of 30 scored comparisons, 29 fell inside the sampling band. The December 2019 down-and-out put had z = −2.05. [Terminal results](../evidence/pricing/barriers/terminal.csv)
* **Earlier hits.** QuantLib generated 32,768 independent QE-M paths per date using seed 900000 plus the date index. Compare with the C++ 21-step run on the same 21 observation dates. Of 38 scored differences, 37 were within the combined band. Two were sparse. The December 2019 down-and-in call had z = 2.06. Both implementations can share time-step bias. [Path comparison](../evidence/pricing/barriers/independent.csv)
* **Constant variance.** Automated checks compare the limiting process against geometric Brownian motion and discrete Gaussian quadrature. Additional tests check nested monitoring, inception touches, in-out parity and the published loss identities.

Intervals use estimate ± 1.96 sample standard errors. The baseline reports 324 of 360 intervals, withholding those with fewer than 30 positive payoffs or zero standard error. A sparse sample can still have poor normal coverage. For independent runs combine standard errors in quadrature. For monitoring, estimate the payoff transferred from out to in relative to 21 observations on each shared path. The loss interval requires 30 positive transfers. The loss is repeated on both legs.

Each configuration has one seed. Legs sharing paths and contrasts sharing a baseline are dependent. Counts are descriptive without multiplicity adjustment. Intervals exclude calibration uncertainty, reference error and time discretisation. Five selected dates cannot establish which model prices barrier markets more accurately.

### Reproduction

[Build the C++ targets](../README.md#run-the-c-engine) and install the Python requirements. With an audited panel run

```sh
python -B -m research.pricing.model_risk scratch/full/panel.csv
python -B -m research.visualisation.barrier_plot
```

The default uses retained parameters and also accepts scratch/public/panel.csv. To use fresh local fits, append `--fits scratch/calibration-snapshots/fits.csv` to the first command. Full precision and optimiser differences can move results. Each run replaces outputs under scratch/barriers. Check the [completion record](../evidence/pricing/barriers/run.json) for both input hashes. Random streams may differ across C++ libraries.

The [run table](../evidence/pricing/barriers/runs.csv) gives every parameter and seed. For zero-based date index i, configuration j and step count n, the seed is 800000 + 10000i + 1000j + n. In order, j covers point QE-M, point Euler, spread QE-M, lower volatility and higher volatility. The last three use 336 steps. Each of 45 runs uses 131,072 paths and generates 72 rows. Local paths.csv contains 3,240 aggregate estimates. The repository retains [360 baseline estimates](../evidence/pricing/barriers/prices.csv) and [320 central contrasts](../evidence/pricing/barriers/contrasts.csv).

For a standalone engine check, the following illustrative parameters exercise all eight legs. Steps must be a multiple of 21. After the flag supply strike and one or more percentage distances.

```sh
scratch/build/heston qem 100 0.03 0 0.0821917808219178 0.04 2 0.04 0.3 -0.7 336 131072 42 --barriers 100 3 5 10
```

## Historical repricing

### Population and selection

The [Mac calibration review](../evidence/population/run.json) verified all six previously failed parameter vectors and 55 near-threshold fits by alternative inversion. Each prior failure affected one strike. The maximum gap over the 61 checks was 2.88e−7 points or less. The original 2,714 accepted primary dates remain identifiable by verification=original. The 15 August 2023 point fit and five other spread fits carry verification=alternative. Both primary and spread series now cover 2,715 dates before contract screening. The four [unresolved refits](../evidence/population/refits.csv) stay excluded. No held-out score selects a replacement fit.

For each date reuse the original strike split, parity curve and eligible maturities. Choose the nearest expiry to 30 days within 16 days and nearest strike to spot within two percentage points. Use the eligible OTM vanilla midpoint to infer one flat volatility for that strike, applying parity to the other right. The underlying inputs are observed or inferred. Barriers are hypothetical European contracts with zero rebate. Observe on equally spaced times including maturity, rounding days/7 and days × 252/365 for weekly and daily schedules. These are calendar approximations. Compare both rights, up and down, in and out, at 3%, 5% and 10% from spot. This gives at most 48 primary rows per date. The 29 preselected sessions also target 60 and 90 days and 95% and 105% strikes. Duplicate contracts are used once. Additional targets outside the windows are skipped.

### Matching and error controls

Hold strike, maturity, observation times, discount and forward fixed. Reprice the corresponding Heston vanilla by Fourier inversion at orders 768 and 1024. Require agreement within 0.001 index points. Invert the latter price to obtain the matched volatility and require the OTM Black–Scholes round trip to within 0.000001 point. Evaluate both Black–Scholes barriers by discrete quadrature with the existing 0.00001 point refinement check.

With Heston estimate H, market-volatility value M and matched value B, report signed differences per 100 spot.

| Field | Value |
|---|---|
| gap100 | 100(H − M)/spot |
| matched100 | 100(H − B)/spot |
| repricing100 | 100(B − M)/spot |

Only signed differences add. Matching one vanilla leaves distributional and path effects jointly present. For each in/out pair, matched differences must sum to the simulated vanilla minus the matched analytical vanilla, within 1e−8 per 100. That residual contains sampling and time discretisation errors. Pathwise allocation must give zero parity error. Half widths use 1.96 simulation standard errors for the total and matched differences, conditional on the inputs and numerical grid. Suppress intervals with fewer than 30 positive payoffs or zero sample error. Zero payoffs can reflect structure or sparse sampling.

### Sensitivities

The base C++ QE-M simulation uses 16,384 paths and at least 168 steps aligned to observations. Seeds depend on the position in the full frozen date list, selected contract and schedule. The same seed is used across fits. Weekly and daily samples use different seeds. Spread fits and verified sensitivity fits run on the core contract grid. Changes are descriptive. Shared seeds alone do not provide paired standard errors.

For the 29 dates and any primary Feller ratio below 0.1, repeat the central strike and maturity at all barrier distances with at least 336 steps, using QE-M with 65,536 paths and full truncation Euler with 16,384. The refined comparison changes both budget and grid. It cannot isolate a pure bias estimate. Record zero and negative variance fractions. For the five original snapshots also compare refined daily knockouts at 5% against two independent finite-difference meshes using actual maturity, yield and normalized strike. The pilot uses 22 January 2019. Mesh changes measure sensitivity, not a certified bound. Review discrepancies against both mesh change and MC standard error.

### Execution

Run from the root after a Release build. The [frozen inputs](../evidence/population) mean no calibration rerun is needed. To reconstruct those tables separately, run `python -B -m research.calibration.population scratch/history.zip scratch/review.zip scratch/full/panel.csv` and compare scratch/population.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.pricing.historical_barriers scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.pricing.historical_barriers scratch/full/panel.csv --options "$archive" --workers 2
```

Use the same command after interruption. Each completed month is checked against its file digest, inputs, Python pricing code and binaries. Use --fresh only after inspecting changed inputs. Keep monthly strike records private. The summary ZIP includes normalized model differences, diagnostic counts, Monte Carlo uncertainty, daily central means, grouped sensitivity changes, exceptions and PDE checks. Inspect complete_dates and exceptions before using results. Primary rows alone define the core study. Daily central means use the 5% barriers and eight legs. The full archive requires all 132 monthly files.

### Follow-up to the January control

The original down-and-out put estimate differed from the second PDE mesh by −0.00845 per 100, about −2.48 sampling standard errors. Because this discrepancy prompted the follow-up, retain the original row. Run `python -B -m research.validation.knockout_check scratch/repricing-pilot` after the pilot to repeat all four knockouts on four new streams of 65,536 paths and a third mesh (36 barrier cells, 144 variance intervals and 36 time steps per observation). The [repeat](../evidence/model_risk/pilot/repeat.csv) gave 0.324612 for that put versus 0.325435 on the third mesh. The pooled standard error is the root sum of squared stream errors divided by four, 0.001726. All four repeat means were within 0.69 pooled standard errors of that mesh. This is a selected diagnostic on one date.

## Selection and pricing controls

### Coverage and identities

The [ledger](../evidence/model_risk/review/ledger.csv) covers all 2,768 exchange sessions in 2013–2023. Screening removed 24 dates without screened pairs, 21 without an eligible expiry and eight without three distinct maturities. The verified alternative point fit for 15 August 2023 remains identifiable. Of 2,715 calibration dates, 2,670 supplied every one of the 48 central legs. All 45 [exceptions](../evidence/model_risk/review/excluded.csv) reported no eligible central contract, including 26 in December. This clustering limits interpretation of calendar effects. The original exception log does not distinguish maturity from strike failures.

The [archive record](../evidence/model_risk/review/run.json) identifies both Mac exports. All 4,320 normalized pilot rows match exactly. Across 287,376 historical rows, the review checks key uniqueness, in/out membership, interval availability, normalized differences and the signed decomposition. Matched in/out gaps sum to the simulated vanilla residual. The original engine reported zero pathwise parity error. The exports cannot independently replay individual paths.

Across the [128,160 primary valuations](../evidence/model_risk/review/core.csv), mean absolute gaps were 0.16642 against market IV and 0.15900 after matching one vanilla, per 100 spot. For daily 5% barriers the corresponding figures were 0.20184 and 0.19598. Absolute components need not add. These descriptive means include sparse outcomes and sampling noise. They cannot identify mispricing against traded barriers. [Annual](../evidence/model_risk/review/years.csv) and [leg](../evidence/model_risk/review/legs.csv) tables use daily 5% barriers only.

### Reference fit correction

The [primary comparison](../evidence/model_risk/review/refit_effects.csv) measures every change from the point fit. For a spread refit that includes changing the calibration objective. The [parent comparison](../evidence/model_risk/review/refit_effects.csv) pairs each perturbed fit with its unperturbed objective on identical contract keys. The direct spread versus points comparison stays intact. A missing parent fails the calculation. The audit accounts for 335 of 344 verified refits priced and [nine on five excluded dates](../evidence/model_risk/review/missing_refits.csv). Four additional unverified fits remain outside this denominator.

| Daily mean absolute change per 100 | Primary | Own parent |
|---|---:|---:|
| Fast start | 0.022130 | 0.003984 |
| Slow start | 0.018002 | 0.000039 |

The [largest parent change](../evidence/model_risk/review/largest.csv) occurred on 2 September 2020. The point fit had κ of 0.821 and ρ of −0.98. A fast start reached κ of 15 and ρ of −0.823. The daily 5% up-and-in call moved by 0.81926, or 0.53766 after vanilla matching. The [refit](../evidence/population/refits.csv) increased training cost by 491.64 while reducing held-out MAE by 0.843 index points. Keep the training choice fixed. Shared random seeds offer no paired standard error in this export.

### Numerical uncertainty

In the [20 daily knockout controls](../evidence/model_risk/review/mesh.csv), the largest absolute Monte Carlo minus PDE discrepancy was 1.54444 simulation standard errors. Four mesh changes exceeded one simulation standard error. Mesh movement measures refinement sensitivity and cannot certify a bound. These five snapshots do not validate every historical contract.

The [sampling table](../evidence/model_risk/review/sampling.csv) counts 16,873 primary rows with fewer than 30 positive payoffs. Of 6,553 with no positive payoffs, 6,000 were at 10% distance. None of the core rows was flagged structurally zero. Intervals containing zero are counted only among reported intervals. A suppressed interval conveys no evidence of agreement.

For each selected date and schedule, rerun the original grid and fixed point parameters with eight separate 16,384-path streams. Average each leg and combine stream standard errors by root sum of squares divided by eight. Withhold 95% half-widths below 30 pooled positives or with zero sample error. Uplift is the mean absolute stream gap minus the absolute pooled gap for the same comparator. Convexity makes this nonnegative up to rounding. It measures finite-budget sensitivity and cannot estimate bias against an exact Heston price on its own.

The [pilot](../evidence/model_risk/review/pilot.csv) uses 2 January and 1 February 2019. Two zero legs stayed zero, four of nine sparse positive legs stayed sparse and all 85 regular legs exceeded the threshold. The historical follow-up selects four dates each from dates with a zero, dates with a sparse positive and remaining dates, first daily then weekly, without replacement. Each group takes the middle element of each of four chronological partitions. Both schedules run on all 24 dates, giving 1,152 legs. This targeted selection depends on the original payoffs and cannot estimate population frequencies.

### Reproduce from the original exports

Keep the original ZIPs and private monthly checkpoints in place. A new historical run replaces the archives and changes their hashes. The first command below reads the existing exports and writes scratch/price_review. The follow-up requires the exact Mac archive fingerprints, panel, monthly checkpoints and Release heston binary. The full command also inspects the relevant checksum-verified OptionsDX months. It records the nearest maturity, its minimum relative strike distance and how many expiries meet both windows. The original nearest-expiry rule stays fixed even if another expiry qualifies.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.validation.reconcile_prices scratch/repricing.zip scratch/repricing-pilot.zip
python -B -m research.validation.payoff_review scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.validation.payoff_review scratch/full/panel.csv --options "$archive" --workers 2
```

Inspect scratch/payoff-pilot.zip and scratch/payoff.zip for selection traces, stream estimates, contract summaries and run metadata. The [completed attribution study](model_risk.md#attribution-and-inference) reconciles all 45 exclusions and the 24-date run.

## Attribution and inference

The [historical grid](../evidence/model_risk/attribution/contracts.csv) holds spot, carry, maturity, strike and monitoring times fixed within each comparison. It uses actual SPX vanilla inputs with hypothetical zero-rebate barriers. All price differences are per 100 spot. There are no observed barrier transaction prices. A smaller disagreement cannot identify the better model.

### Population and definitions

The [pricing protocol](model_risk.md#historical-repricing) defines Heston H, market-IV Black–Scholes M and Heston vanilla-matched Black–Scholes B. Each of 2,670 dates has both rights, directions, activation types and schedules at three distances. Use H minus M for signed gaps and its magnitude for total disagreement. Matched and vanilla magnitudes use H minus B and B minus M. Only signed values add. The matched difference still includes terminal distribution, path and numerical effects. In/out cancellation makes signed pooling especially misleading.

The [full sample](../evidence/model_risk/attribution/samples.csv) has median absolute disagreement 0.07240, 95th percentile 0.57144 and mean of the largest 5% of observations 0.74345. ES95 takes the largest ceiling of 5% of rows, with equal weights. It measures a tail of model differences, not realised losses. Positive counts the fraction with H above M. Flip counts strict sign changes after matching (11.97% overall). Outside counts total intervals excluding zero among reportable rows. The z statistic scales by simulation error only. Sparse observations remain in primary prices.

### Date-level inference

Average the 48 legs on each date before inference. For comparisons, difference within date first. The [interval table](../evidence/model_risk/attribution/intervals.csv) uses 5,000 moving-block replicates per length, NumPy default_rng seed 954, sampling overlapping contiguous sequences of priced dates with replacement. A final shorter block fills the remainder. Left-out exchange sessions are skipped. All columns share draws. Report marginal percentile intervals at 2.5% and 97.5%. Temporal stability is an assumption. Long regimes, changes in contract availability and the sample endpoints can affect coverage. These intervals quantify historical variation conditional on the computed prices. They do not independently propagate simulation, numerical grid or calibration errors.

| Comparison of mean absolute gaps | Estimate | 95% interval, 21 sessions |
|---|---:|---:|
| Market IV | 0.16642 | 0.15947 to 0.17402 |
| Matched IV | 0.15900 | 0.15303 to 0.16557 |
| Market minus matched | 0.00743 | 0.00538 to 0.00991 |
| Point minus spread fit | 0.00290 | 0.00175 to 0.00399 |
| Daily minus weekly | 0.01364 | 0.01303 to 0.01426 |
| 5% minus 3% | 0.07854 | 0.07076 to 0.08596 |
| 5% minus 10% | 0.00900 | −0.01285 to 0.02742 |

Daily minus weekly remains positive at 5 and 63 sessions. The 5% versus 10% ordering remains unresolved throughout. Schedule changes alter the contract. They cannot estimate continuous-monitoring bias directly. Objective contrasts compare gap magnitudes. Objective move instead averages absolute changes in Heston price between fits.

### Environments and geometry

[Fixed VIX bands](../evidence/model_risk/attribution/regime.csv) include the lower endpoint. [Quintiles](../evidence/model_risk/attribution/quintile.csv) use full-sample empirical cutoffs with right endpoints included. Both are descriptive. Mean absolute gaps rise from 0.13635 below 15 to 0.20878 at 30–40, then fall to 0.16041 at 40+ (35 dates). The 99th percentile at 40+ is 0.97467. A simple monotone stress rule misses these changes.

The [event calendar](../research/config/events.csv) records sources and anchors fixed before the window calculation. Compare ten exchange sessions before each date against the date and ten subsequent sessions. Report available observations without replacing missing ones. These selected windows are exploratory. For example the [February 2018 window](../evidence/model_risk/attribution/events.csv) rises from 0.12441 to 0.23819 while March 2020 falls from 0.18299 to 0.14023. No counterfactual is available.

Divide absolute log barrier-to-spot distance by decimal VIX times the square root of actual days over 365. This proxy differs from contract IV in tenor and strike coverage. For the [29-date IV check](../evidence/model_risk/attribution/proxy.csv), the mean 5% downside distance is 0.918 VIX units versus 1.104 contract-IV units using the same repricing maturity. The normalized export lacks a full daily ATM series. Do not interpret proxy buckets as precise ATM distances.

### Parameter and fit diagnostics

The primary join uses point fits at the original −0.98 correlation floor only. Other floors on 19 December 2022 are challenges. The recovered 15 August 2023 fit contributes prices but lacks original score fields. Require complete regression inputs, leaving 2,669 dates. Quote counts are retained vanilla observations across expiries. The history export lacks distinct strike counts.

[Feature buckets](../evidence/model_risk/attribution/features.csv) use available quartiles with duplicate breaks removed. Half-life is log(2)/κ in years, slope is θ minus initial variance and effective volatility is the square root of expected average variance under the Heston mean reversion equation. The Feller ratio is 2κθ/ξ². Start movement is the largest absolute parent change across available point fast and slow challenges, observed on only 34 selected dates. [Associations](../evidence/model_risk/attribution/associations.csv) include Pearson, Spearman and Pearson after linear removal of the volatility-time scale from both variables. Held-out MAE has correlations 0.612 and 0.473 with total disagreement. Index-point errors also reflect the index level and market environment.

[Regressions](../evidence/model_risk/attribution/regressions.csv) fit OLS with intercept, sample-standardized predictors and unscaled outcomes. Use Bartlett Newey–West errors at lags 5, 21 and 63 without a finite-sample correction. Two-sided normal tests use Benjamini–Hochberg and Benjamini–Yekutieli adjustments within each nine-slope specification. Other specifications are robustness checks, not additional independent confirmations. Primary total-gap coefficients include +0.01995 for vol of vol and −0.01605 for correlation. VIX and initial variance have variance inflation factors above six. Joint estimation, collinearity and regime dependence limit causal interpretation. Interior fits exclude active boundaries. Average objective movement is 0.06294 on 106 boundary dates versus 0.01800 elsewhere.

### Selection and replication

All [45 exclusions](../evidence/model_risk/attribution/selection.csv) failed the maturity window. The [Mac replication](../evidence/model_risk/attribution/payoff.csv) leaves 101 of 1,152 targeted legs sparse, including 41 with zero positives. Eight streams share the grid but use distinct seeds. [Original versus pooled prices](../evidence/model_risk/attribution/repeat.csv) describe selected dates only. See the [selection design](model_risk.md#selection-and-pricing-controls).

The min30, min50 and min100 filters require a reported interval and at least the indicated positive count. Balanced retains only corresponding daily and weekly pairs when both report. The row-weighted min30 mean rises to 0.19041. The bootstrap restriction contrast instead gives dates equal weight and subtracts the filtered mean from the full one. Comparing [48 cell means](../evidence/model_risk/attribution/ranks.csv) gives Spearman rank correlations of 0.960 at min30 and 0.909 at min100 versus full. The largest full mean is 0.52309 on daily 10% down-and-in puts. Inspect cell counts before comparing filtered ranks. Some min30 cells retain just 36 dates.

### Reproduction

From the repository root with the pinned requirements, keep history.zip, repricing.zip, repricing-pilot.zip, payoff.zip and payoff-pilot.zip together under scratch. The first three must match the frozen Mac exports. Replication checks compare original legs, seeds, stream estimates, standard errors, intervals and pooled summaries. Input fingerprints are recorded in run.json.

```sh
python -B -m research.risk.attribution scratch
python -B -m research.visualisation.attribution_plots
python -B -m unittest discover -s research/validation/tests
```

Compare scratch/attribution against evidence/model_risk/attribution with floating-point tolerance. The notebook reads published aggregates and needs no private archives. The figures use the same plotting module.

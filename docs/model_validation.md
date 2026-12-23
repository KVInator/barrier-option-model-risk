# Independent numerical validation of single-barrier prices

## Decision and intended use

**24 of 40 matched price differences passed the numerical checks.** These comparisons support research into model dependence under specified contracts. Sixteen remain inconclusive. Sixteen of the 24 that passed also showed sensitivity to the calibration choice. The checks establish neither executable exotic prices nor a preferred model for hedging.

The strongest example is a 30-day call struck at 100 with an upper knockout at 105 on 31 December 2019. At 21 observation dates, matched Black–Scholes gives 0.73670. The 32-seed QE-M mean is 1.23161 with a 95% sampling half-width of 0.00138. The discrete Heston PDE gives 1.22894. Its largest refinement change is 0.00359. The model gap of 0.49490 survives both checks. Changing to spread weighting moves the simulation by −0.05777. Enforcing Feller moves it by +0.20873. These effects share a baseline and cannot be summed as independent errors.

![Model differences and unresolved contracts](../evidence/robustness/gaps.svg)

The March 2020 snapshot has the highest VIX, yet its mean absolute difference across eight legs is 0.03899 versus 0.24649 in December 2019. A stress date alone does not identify the largest model exposure. The chart shows unrounded decisions with rounded prices. [Contract-level evidence](../evidence/robustness/budget.csv)

## Inputs and scope

The [original study](model_risk.md) specifies touch, discounting, zero rebates, schedules and volatility matching. The five retained SPX calibrations remain fixed, including in full notebook mode. This isolates numerical variation from refitting. Each date uses the point objective, lagged rate, spot and strike of 100, zero dividend yield, 30/365 years and single barriers at 95 or 105. A flat volatility matches the Heston vanilla at the same strike. Both rights, directions and activation rules share paths. A call and its knock-in and knock-out decomposition are dependent observations.

The separate listed-contract experiment uses actual vanilla midpoints, strikes, expiries and parity forwards. Its price gap includes vanilla fit residuals. Comparing its magnitude directly with the controlled experiment would confound the data, the payoff and the matching rule. The [data audit](validation.md) and [calibration checks](validation_calibration.md) apply. Vendor timestamps, settlement conventions and a proxy Treasury discount curve limit market interpretation.

## Verification and uncertainty

### Sampling

The [Mac replay](../evidence/robustness/mac.csv) compares the v0.8 archive with the frozen tables. Identical input hashes and matching keys precede the numerical comparison. Maximum absolute changes were 7.11 × 10⁻¹⁵ for baseline simulations and 2.93 × 10⁻⁹ for scenario prices. This comparison predates the new experiments.

[Sampling evidence](../evidence/robustness/sampling.csv) uses 32 independent streams per date with 336 QE-M steps. The four budgets restart each stream, so the smaller runs are prefixes. Seed = 1000000 + 100000i + j for chronological date index i and replicate j starting at zero. The log of across-seed sample dispersion is regressed on log path count separately for each contract. The median slope was −0.507. At 131,072 paths the average empirical dispersion was 0.00906 versus 0.00918 reported. Reversals count changes of sign relative to the v0.8 estimate.

A two-sided t interval with 31 degrees of freedom uses dispersion divided by √32. It describes the mean under a fixed discretisation. Individual normal intervals require positive standard error and at least 30 positive payoffs. At 4,096 paths 1,193 of 1,280 central estimates met this screen. At 131,072 all did. Among the expiry-only checks 911 of 960 scored intervals covered the [Fourier digital reference](../evidence/robustness/terminal.csv). Ten structurally zero cases per seed receive no score.

The December 2019 down-and-out put missed the terminal reference once in 32 runs, pooled z = −0.83. For the down-and-in call, 32 independent pairs of C++ and QuantLib runs at 21 steps and 32,768 paths each produced pooled z = −1.06. One pair reached −3.64. Both implementations use the same scheme, so shared time-step bias survives this test. [All pairs](../evidence/robustness/repeat.csv)

### Time steps and observation rules

[Independent runs](../evidence/robustness/refinement.csv) use four batches of 32,768 paths per scheme and grid. Keep observations fixed at 21 and vary solver steps through 21, 84 and 336. Extend to 672 and 1,344 on the low-volatility December 2019 and stressed March 2020 dates. The December fit also has high volatility of variance. Each contrast subtracts the 32-seed mean. Independent standard errors combine in quadrature. A change smaller than sampling noise cannot certify convergence.

[Coupled Euler](../evidence/robustness/coupled.csv) uses 65,536 paths per date. Sum each fine driver over the coarse interval and divide by the square root of the ratio. This preserves the Gaussian marginals while coupling the paths. Compute changes and standard errors from discounted pathwise differences. Three of 16 changes from 336 to 672 steps exceeded 1.96 paired standard errors. None of 16 did from 672 to 1,344. Sparse, discontinuous payoffs can make this approximation unreliable. QE-M uses separate streams across grids because its conditional sampling branch can change.

[Monitoring](../evidence/robustness/monitoring.csv) uses eight batches of 16,384 paths. One, seven, 21, 84 and 336 observations share 336-step simulations. Five observations use independent 335-step runs and are descriptive only. Average hit frequencies rise from 21.32% at expiry to 36.02% at 21 dates and 40.38% at 336 dates. These are equally spaced observations, independent of exchange calendars. Prices for dense grids still differ from continuous prices.

### Finite differences

For x = log(S/100), the backward generator has drift (r − v/2, κ(θ − v)), diffusion coefficients v/2 and ξ²v/2, mixed coefficient ρξv and discount term −r. The independent C++ solver uses Douglas alternating directions with weight 0.65 and explicit mixed derivative. In time to expiry, solve

```text
(I − 0.65 Δt Aₓ)(I − 0.65 Δt Aᵥ) ΔU = Δt (Aₓ + Aᵥ + Aₓᵥ) U
```

The directional solves use tridiagonal elimination. Discounting belongs to the spot direction. The uniform log grid places the discrete barrier halfway between nodes. Project the payoff at maturity and remove activated nodes after each contractual interval. Continuous knockouts use a truncated domain with a zero boundary on the barrier at every step. Knock-ins follow from a separately matched Fourier vanilla by parity. No bridge is assumed.

Variance nodes follow vⱼ = cap (j/J)². At zero and at the cap use inward drift and omit second and mixed variance derivatives. At distant log endpoints retain discounting and variance evolution only. Locally increase the directional diffusion just enough to keep off-diagonal weights nonnegative where drift dominates. Linear interpolation gives the initial variance value. These boundary and mixed derivative approximations motivate domain and mesh tests. See [in ’t Hout and Foulon on Heston ADI methods](https://www.math.ualberta.ca/ijnam/Volume-7-2010/No-2-10/2010-02-06.pdf). The mesh and boundary choices here are implementation specific.

| Mesh | Cells to barrier¹ | Variance intervals | Steps | Log half-width | Variance cap |
|---|---:|---:|---:|---:|---:|
| Coarse | 10 | 32 | 168 | 0.55 | 1 |
| Medium | 20 | 64 | 336 | 0.55 | 1 |
| Fine | 30 | 96 | 672 | 0.55 | 1 |
| Time | 30 | 96 | 336 | 0.55 | 1 |
| Space | 20 | 64 | 672 | 0.55 | 1 |
| Domain | 30 | 120 | 672 | 0.75 | 1.5625 |

¹ Add half a cell for discrete monitoring. The fine grid change is the maximum absolute difference from medium, time, space and domain variants. It is a diagnostic, not an upper error bound.

Eight constant-variance controls use 20% volatility and 3% rates. The largest discrepancy against discrete quadrature or continuous analytics was 0.00112, below the 0.005 check. December 2019 and June 2022 cover different skew and variance conditions. All 16 knockout surfaces passed the 0.01 mesh check. The eight continuous controls also require the QuantLib coarse-to-fine change and cross-engine gap each to stay within 0.01. QuantLib uses 100/120/50 time, spot and variance sizes, then twice each size with two damping steps. The largest cross-engine difference was 0.00800. These tolerances are absolute fractions of one price point per 100 spot. They cannot support claims of accuracy for very small legs. [Mesh results](../evidence/robustness/mesh.csv)

### Sensitivities

* [Parameter shocks](../evidence/robustness/shocks.csv) use separate 65,536-path runs on both sides. Change initial volatility by ±0.01, correlation by ±0.05 and κ, θ and ξ by ±10% separately. A [slope](../evidence/robustness/slopes.csv) divides the price difference by twice the absolute bump. Initial volatility is √v₀. It is distinct from quoted market vega. The shock table subtracts the original single run. The decision table subtracts the new seed mean.
* The spread objective and constrained fit move all five parameters jointly. Fit conditioning appears in the calibration evidence. These are alternative fits, not a distribution over parameters. Two constrained prices had fewer than 30 positive observations and receive no uncertainty flag from that comparison.
* [Greeks](../evidence/robustness/greeks.csv) use 131,072 common paths, 336 steps, seven or 21 observations, distances of 3%, 5% and 10%, and spot or barrier bumps of 0.25, 0.5 and 1. Strike stays fixed. Report central first and second differences with pathwise standard errors. Relative delta scales the barrier with spot. Absolute delta holds it fixed. Increasing a lower barrier has the opposite direction to moving it farther away. At 5% and 21 observations the median gamma standard error rose from 0.00296 to 0.02269 as the bump fell from 1 to 0.25. Small bumps amplify activation noise.
* The budget columns rate and yield_shift measure separate +25 bp shocks to continuous carry inputs. Eight common-stream batches of 8,192 paths give the standard error of each paired mean. There is no recalibration.

## Decision rules

The [budget](../evidence/robustness/budget.csv) applies the following descriptive screens to each contract. Counts overlap. The rules were developed during the study and have no familywise error guarantee. Sampling z uses the standard error of the 32-seed mean. The equations use full precision.

1. Six gaps fail to clear the 95% sampling half-width. Require all 32 central estimates to pass the positive-count and standard-error screen.
2. Require the same sign under both schemes on every tested grid of 336 steps or finer. Exclude a comparison if any such batch has fewer than 30 positive paths. Flag a change beyond 1.96 combined standard errors, including successive coupled refinements above 336 steps. Ten contracts have a grid flag.
3. Where a PDE is available, require mesh stability, the same gap direction beyond the mesh change and absolute simulation disagreement no larger than the sampling half-width plus the mesh change. This is a conservative comparison rule, not a confidence interval. Twelve of the 24 passing legs have a PDE check. The rest rely on simulation diagnostics alone.
4. Flag a calibration shift beyond 1.96 combined standard errors under either eligible fit. Flag a 21-versus-seven monitoring change beyond a 95% paired t interval with seven degrees of freedom. Calibration and monitoring describe different economic assumptions and do not veto a numerical result. Thirty contracts show a calibration flag and all 40 a monitoring flag.

## Listed inputs and historical returns

The [pilot](../evidence/contracts) comprises four original dates and 20 evenly spaced indices among the remaining January and February 2019 sessions. Use the original selection, forward estimation, strike split and point fits. The strike used to invert a vanilla midpoint can be in training or held out. No exotic price enters estimation. Select the nearest eligible maturity within 16 days and nearest distinct strike within two percentage points of target spot moneyness. The four original dates use 30, 60 and 90 days and 95%, 100% and 105%. Others use 30 days and ATM. Apply one implied volatility across both rights at the selected strike using parity. Flat rate = −log(D)/T and yield = rate − log(F/S)/T.

Use 16,384 paths and the smallest multiple of the observation count at least 168. Observation counts round days/7 and days × 252/365. All schedules include expiry. Compare quadrature orders 128 and 192 and refine through 256, 384 and 512 as needed. Sixteen of 2,688 estimates required refinement beyond 192. The largest change fell from 0.00001217 to 0.00000670 index points across the panel, within the unchanged 0.00001 tolerance. Of 330 rows with fewer than 30 positive payoffs, 68 were structurally zero. Retain them in descriptive summaries.

The [daily central mean](../evidence/contracts/daily.csv) was 0.20378 per 100 spot across 24 dates and eight legs. Ten of those 192 estimates were sparse. The Spearman correlation of daily mean absolute gaps with VIX was −0.69. Entry VIX ranged from 13.51 to 25.45. The sample is short with overlapping expiries. No general stress relationship follows. The separate [29-date design](../evidence/contracts/design.csv) adds six time-stratified dates per VIX band to the five original cases. Exclude the originals before splitting each band chronologically into six blocks and taking the middle session. Retain calibration failures in sessions.csv. The [original Mac outcomes](../evidence/reconciliation/extended.csv) include 27 accepted sessions and two exclusions. See the reconciliation below.

Over 21 historical sessions a 5% downside terminal breach occurred in 10.08% of eligible windows. Johnson SU estimates 9.63%. Daily closes touched in 19.08% and daily ranges in 23.17%. Compare [historical passage](passage.md) with the risk-neutral hit frequencies in notebook section 3. The VIX split supplies context. Historical windows overlap and 21 trading sessions differ from 30 calendar days. Neither historical fit quality nor probability disagreement identifies a tradable pricing error.

## Reproduction

Use the [build and environment instructions](../README.md#reproduce). The reference run used Linux, GCC 14.2, C++20 Release, Python 3.12 and the pinned numerical dependencies. Each engine uses explicit seeds. The [design](../research/validation/replicas.py) specifies every stream. Floating-point and library differences can move marginal classifications.

```sh
python -B -m research.validation.robustness
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.pricing.contracts scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.pricing.contracts scratch/full/panel.csv --options "$archive"
```

The first command uses tracked data and writes scratch/validation9. Optionally append `--mac scratch/barrier-results.zip` to reproduce the archived v0.8 comparison. The other commands need two and 26 verified monthly files respectively. Outputs are under scratch/contracts-pilot and scratch/contracts. Keep local strike panels private. Run the notebook in published mode for a quick offline review. Full mode also rebuilds all earlier experiments from the 132-month archive. Preserve existing scratch results first.

## Market reconciliation

The v0.9.4 [Mac archive fingerprint and price audit](../evidence/reconciliation/archive.json) covers 2,688 pilot and 3,216 extended estimates. [Platform differences](../evidence/reconciliation/platform.csv) are maximum absolute differences for floating columns and mismatch counts otherwise. Unchanged columns are omitted. The 40 numerical decisions agree. The largest coupled change differed by 0.0001033, about 0.032 of its sampling standard error.

| Entry VIX | Priced / selected | Mean absolute central gap per 100 spot |
|---|---:|---:|
| ≤15 | 6 / 8 | 0.21302 |
| (15, 20] | 6 / 6 | 0.26896 |
| (20, 30] | 6 / 6 | 0.17393 |
| >30 | 9 / 9 | 0.10234 |

Each date contributes the average absolute difference for eight legs near 30 days and ATM with 5% barriers and daily observation. Ten of 216 estimates had fewer than 30 positive payoffs. The 27-date mean was 0.17987. The descriptive VIX rank correlation was −0.719. Nonrandom sampling and missing low-volatility sessions limit interpretation. No claim of causality or historical generality follows.

### Numerical exceptions

On 24 May 2017 the original maximum repricing and order changes were 0.001780 and 0.001818 points. On 6 July 2018 they were 0.000965 and 0.001015. The old loop visited spread weighting first and could reject a date before fitting points. The archive lacks the failed vectors and objective labels. Neither cause nor recovery is established by the aggregate data.

The contracts runner now validates both objectives independently. Only the point fit controls inclusion. Each selected vector stays fixed after optimisation at 192 nodes. Retain the old comparison and reprice against adaptive QuantLib at 288, 384, 576, 768 and 1,024 nodes as needed. Stop when both the discrepancy against QuantLib and the change since the preceding order are at most 0.001 SPX points. This certifies repricing at the selected vector, without reoptimising at the higher order. The older standalone calibration study keeps its original fixed-order policy for reproduction.

All 48 [pilot fits](../evidence/reconciliation/pilot.csv) passed at 288. On 525 controlled strikes and maturities per objective from the December 2019 restricted fits, both [stress controls](../evidence/reconciliation/stress.csv) required 576 nodes. These cases test refinement independently of the original missing dates. On 19 December 2022 the primary fit reached the −0.98 correlation floor. The replay also fits floors of −0.95 and −0.995 and records conditioning, parameters and holdout error. Alternative bounds never replace the primary result.

Six pilot and fourteen extended Black–Scholes estimates were slightly negative. The largest magnitude was 9.86 × 10⁻¹¹ points. Preserve bs_raw in private prices.csv. Map negative values within 512 times double precision epsilon times spot to zero, and require structurally impossible surviving payoffs to lie within that tolerance. Retain tiny positive nonstructural values. Reject material violations. The quadrature gate still uses raw prices.

### Reproduction

Run at the repository root after building. The first command reproduces the stress controls alone. Supply the original v09-results.zip as its optional argument to rebuild the Mac reconciliation. The second command reads only three verified months and writes scratch/contracts-replay, preserving the original date indices and simulation seeds. The complete 29-date command above remains available.

```sh
python -B -m research.validation.reconciliation
python -B -m research.pricing.contracts scratch/full/panel.csv --options "$HOME/GitHub/local-vol-spx/scratch/data/raw" --replay
```

Inspect objectives.csv for the per-objective status, selected parameters when available, correlation floor and integration history. Review sessions.csv and run.json before interpreting price summaries. Keep prices.csv and the raw archive private. The archived replay used the original monthly files.

### Unified comparison

The [Mac replay](../evidence/reconciliation/replay.json) supplied 144 valuations. The [fit history](../evidence/reconciliation/objectives.csv) matches the original May 2017 spread and July 2018 point discrepancies. Both May objectives and the July point fit required order 384. All eight fits passed the unchanged 0.001 point checks. The December 2022 point estimate reached each floor tested. Held-out MAE moved from 1.54868 at −0.95 to 1.53725 at −0.995. The spread fit gave 1.51975 at an interior correlation of −0.88931. Retain −0.98 as the primary floor.

The baseline uses 27 original dates plus two recoveries. December 2022 agrees within 1e-12 on all six daily fields and enters once. The mean absolute gap across the 29 daily means is 0.18022 per 100 spot. Twelve of 232 legs have fewer than 30 positive payoffs. This selected sample cannot establish historical prevalence.

Run from the repository root after building. The first command needs the original replay ZIP only to regenerate the tracked replay tables under scratch/baseline. The second independently reconstructs the 29 sessions from the monthly archive.

```sh
python -B -m research.pricing.baseline scratch/v0941-replay.zip
python -B -m research.pricing.contracts scratch/full/panel.csv --options "$HOME/GitHub/local-vol-spx/scratch/data/raw" --unified
```

The second command writes scratch/contracts-unified and bundles six summary files in scratch/contracts-unified.zip. Individual prices stay local. Inspect changes.csv for signed differences (fresh minus combined) and objectives.csv for failed auxiliary fits. Completion requires 29 daily records and eight distinct central legs per date. A completed run may still have differences requiring review.

The [completed Mac run](../evidence/unified/run.json) priced 3,312 rows. All 60 fit checks passed. The [differences](../evidence/unified/changes.csv) are zero for all six fields on all 29 dates. This verifies the daily summaries only.

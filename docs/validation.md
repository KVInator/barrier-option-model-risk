# Independent checks and limits of use

[Research conclusions](#research-conclusions) · [Evidence and use restrictions](#evidence-and-use-restrictions) · [Numerical validation](#numerical-validation) · [Calendar and expiry reconciliation](#calendar-and-expiry-reconciliation)

[Evidence catalogue](evidence.md) · [References](references.md) · [Reproduction](reproduction.md)

## Evidence and use restrictions

The models support comparative research on zero-rebate European barriers. The strongest evidence concerns numerical agreement under matched contract assumptions. No traded barrier quotes were observed. This is a developer-led review using independent numerical references. It cannot establish fair market prices, executable hedges or independent institutional approval.

The [validation register](../evidence/validation/challenge/register.csv) links each question to a test, outcome, use restriction and source fingerprint. Seven checks met their stated criteria, fourteen constrain interpretation and one remains open. These counts describe different questions of unequal importance. They are not a score.

## Research conclusions

**Vanilla matching leaves most of the observed barrier disagreement in place.** Across the historical grid, matching reduced the mean absolute gap by 0.00743 per 100 spot, from 0.16642 to 0.15900. The remaining mean is about 95.5% of the original mean. This ratio compares two aggregates. It cannot assign 95.5% of a price to stochastic volatility or establish which model was closer to a market quote.

The distinction follows from the payoff. Let $X$ be the discounted vanilla payoff and $A$ the event of an observed touch. For each pricing model the knock-in value is $E_Q[X 1_A] = E_Q[X]Q(A) + \operatorname{Cov}_Q(X,1_A)$. Matching one vanilla fixes the first expectation. The touch probability and the dependence between touch and terminal payoff can both change. At zero rebate, complementary legs sum to the same vanilla under identical observation and settlement rules. Opposite signed leg differences can therefore cancel even when both absolute differences are large.

### Claims and supporting evidence

The table identifies the population, statistic and qualification for each main conclusion. The [register](../evidence/validation/challenge/register.csv) records the separate numerical acceptance rules. Its source fingerprints are checked during [offline verification](reproduction.md#execution-and-verification).

| Question | Finding and source | Scope of inference |
|---|---|---|
| 1. How accurate is Black–Scholes pricing? | The [continuous sweep](../evidence/pricing/sweep.csv) covers 200 prices with maximum absolute QuantLib difference 3.20 × 10⁻¹⁴. In the [discrete benchmark](../evidence/pricing/prices.csv), 77 of 80 nominal 95% intervals covered the reference. | The first comparison checks formula implementation. The second checks sampling against a matched discrete contract. The selected, dependent intervals cannot establish universal coverage. |
| 2. What changes with monitoring? | On 16 March 2020 the [down-and-out call](../evidence/pricing/prices.csv) at spot 100 rose from 4.2597 under continuous observation to 6.0121 with 21 observations. | A path may cross and recover between closes. A finer simulation grid changes numerical resolution. Adding contractual observations changes the payoff. See the separate [calendar comparison](../evidence/first_passage/calendar/gaps.csv) on 87 dates. |
| 3. How well does Heston fit vanillas? | Original point fits had [median daily held-out MAE](../evidence/calibration/review/overall.csv) of 0.7172 SPX points and median spread containment of 37.5%. Points beat spread weighting on RMSE on [2,613 of 2,709 paired dates](../evidence/calibration/review/run.json). | Held-out strikes test interpolation within screened surfaces. Quote widths affect containment. Neither statistic tests future prices. |
| 4. What survives matching? | The [48 configurations](../evidence/model_risk/attribution/contracts.csv) each cover 2,670 dates. The [paired 95% interval](../evidence/model_risk/attribution/intervals.csv) for the reduction is 0.00538 to 0.00991 using 21-session blocks. | The paired statistic averages absolute gaps within date before subtraction. Blocks keep all legs together. A positive historical reduction leaves model specification, calibration and numerical effects intertwined. |
| 5. Does activation explain the gap? | On [2,649 matched dates](../evidence/validation/challenge/measures.csv), Heston minus Black–Scholes daily hit probabilities were +4.73 percentage points at 5% down and −5.52 at 5% up. For the lower knock-in call, [2,647 supported dates](../evidence/validation/challenge/payoff.csv) give +0.00168 from activation and +0.04036 from conditional payoff per 100 spot. | The symmetric split uses common support. A probability shift alone misses changes in payoff severity. The two model probabilities use the uniform schedule. |
| 6. Where are differences largest? | The [VIX group means](../evidence/model_risk/attribution/regime.csv) peak at 0.20878 per 100 spot in the 30–40 band across 99 dates. The 40+ band averages 0.16041 across 35 dates. | The ordering is non-monotone. Small stress samples, contract selection and changing market conditions preclude a causal VIX interpretation. |
| 7. How stable are risk estimates? | The [weakest Jacobian direction](../evidence/reproducibility/geometry.csv) accounts for a median 99.46% of squared relative parameter movement among 56 flagged pilot fits. Separately, [74 of 141 reported surface Vega comparisons](../evidence/greeks/closure/shifts.csv) exceeded paired sampling intervals on two stress dates. | Local identification depends on coordinate scaling. Refitting under a changed cap is a different experiment from bumping initial variance. Neither study measures realised hedge loss. |
| 8. Does Johnson SU improve forecasts? | For unscaled daily returns with 504-observation windows the [SU minus Student log score](../evidence/distributions/paired.csv) was +0.00165 across 4,512 forecasts, with a 95% interval spanning zero. Scaling raised the gap to +0.00480 (0.00167 to 0.00787). The [EWMA hit forecast Brier difference](../evidence/validation/challenge/paired.csv) was −0.000719 across 2,649 dates. | Higher log scores and lower Brier losses are favourable. The notebook uses 42-session blocks for this comparison. Using 21-session blocks and omitting 2020 gives −0.000229 with a 95% interval of −0.000679 to +0.000258. The evidence for superiority depends on the outcome, scale and sample. |
| 9. Which differences survive numerical challenge? | [24 of 40](../evidence/validation/robustness/budget.csv) selected date and contract cases cleared the sampling, grid and applicable PDE checks. Only [263 of 360](../evidence/pricing/heston/run.json) Heston vanilla intervals covered the Fourier reference across schemes and grids. | The remaining 16 price contrasts are inconclusive. Sampling intervals omit time discretisation bias. The 24/40 fraction cannot be extrapolated to all historical legs. |
| 10. What limits use? | [32 of 40 sensitivity cases](../evidence/greeks/closure/register.csv) were consistent. Two upper knock-out call Gamma cases remained unresolved on 5 February 2018 and 8 June 2020. | Withhold these Gamma estimates from hedge interpretation. The other six flagged cases retain their numerical warnings. The price comparison uses direct valuations and does not depend on these stencils. |

### Population and decision boundaries

The [input audit](../evidence/data/summary.json) counts 14,750,241 raw records, including off-calendar rows. The [session ledger](../evidence/model_risk/review/ledger.csv) starts with 2,768 sessions. Input screens excluded 53. The original calibration accepted 2,714 point fits. [Rechecking six failed objective fits](../evidence/reproducibility/audit.json) gave 2,715 eligible dates across both objectives. A further 45 dates lacked the required maturity. The resulting 128,160 hypothetical contract-date observations share market inputs and paths within dates. They do not represent independent trades.

Keeping sparse legs gives the headline estimate. Requiring at least 30 positive payoffs raises the [mean absolute difference](../evidence/model_risk/attribution/samples.csv) to 0.19041 across 111,287 rows. The filter changes the contract mix. An unreported interval cannot be interpreted as zero uncertainty.

**Use decision.** The evidence supports controlled comparison of model values, monitoring conventions and historical forecast scores. Physical forecasts are assessed against realised outcomes. Risk-neutral hit probabilities weight payoffs under specified pricing assumptions. Their difference from realised frequencies cannot by itself diagnose mispricing. The [data conventions](data.md) leave settlement identity and funding basis approximate. Independent numerical methods share those assumptions. Market validation would require matched exotic quotes, and hedge validation would require a separately specified trading and cost experiment.

### Model inventory and use limits

| Component | Input and intended use | Main challenge | Use boundary |
|---|---|---|---|
| Historical first passage | Screened SPX closes and ranges | Terminal loss versus path touch and recovery | Range data cannot establish intraday order |
| Physical forecasts | Rolling returns, fixed scale or EWMA, Gaussian, Student-t and Johnson SU, block and empirical baselines | Paired Brier and smoothed log losses on future closes | Bounded events only for heavy-tailed log innovations |
| Market inputs | SPX options, prior Treasury proxies, parity carry, VIX regimes | Source agreement, held-out parity, coverage and calendar ledger | Settlement identity and discount basis remain approximate |
| Black–Scholes | Constant volatility, deterministic carry | QuantLib continuous formula, discrete density integration, grid and bridge Monte Carlo | Match monitoring conventions before comparing errors |
| Heston calibration | Vanilla quotes and common forwards | C++ Fourier integration, QuantLib, objective and bound changes | Held-out vanilla errors cannot validate exotic prices |
| Heston paths | Point-fit baseline, QE-M and full truncation controls | Seed dispersion, time refinement and knockout PDE | Grid bias lies outside sampling intervals |
| Sensitivities | Fixed levels, finite bumps, common random numbers and surface refits | Switch counts, mesh, seed, time and cap changes | Selected stresses cannot estimate unconditional hedge losses |

### Does Johnson SU improve prediction?

The [historical count](../evidence/first_passage/crossings.csv) for a 5% downside barrier over 21 sessions is 10.08% at maturity, 19.08% at daily closes and 23.17% using daily ranges across 5,796 windows. The [month-end forecast study](distributions.md#physical-and-risk-neutral-probabilities) and the matched contract study use different entry dates and horizons. Their frequencies need not agree.

The [archive check](../evidence/validation/challenge/run.json) recomputes public losses, checks the pilot against the full sample, rebuilds daily and weekly hits from integer-cent closes, and joins both legs to archived prices and hit counts. One unresolved close on 31 May 2016 removes [21 windows](../evidence/validation/challenge/excluded.csv). All 480 pilot events and 1,920 pilot leg rows reproduce exactly. The remaining 2,649 dates supply 31,788 events. The 127,152 corresponding prices agree with the earlier gaps to 1.21 × 10⁻¹⁵ per 100 spot.

Average the twelve losses within each date before comparing models. This preserves the dependence among distances, sides and schedules. The [paired study](../evidence/validation/challenge/paired.csv) uses 5,000 moving-block draws with seed 808, lengths 21, 42 and 84 eligible dates, and a separately sampled short final block. The middle length spans roughly two contract horizons. Exclusions and omitted years compress time. Intervals condition on forecasts and simulations. No adjustment for searching across models or windows is applied.

| SU EWMA less Student EWMA | Dates | Brier difference | 95% interval, 42 dates per block |
|---|---:|---:|---:|
| All | 2,649 | −0.000719 | [−0.001373, −0.000111] |
| Omit 2020 | 2,412 | −0.000229 | [−0.000682, +0.000256] |
| 2021–2023 | 723 | −0.000631 | [−0.001481, +0.000211] |

SU EWMA averaged 0.112503 against 0.113222 for Student EWMA and 0.119521 for empirical frequency. It led [ten of twelve cells](../evidence/validation/challenge/physical_scores.csv). The 237 dates in 2020 accounted for 71.04% of the sum of paired Brier differences. Omitting 2019, 2020 or 2022 individually brings zero inside the 42-date interval. The post-2020 log-loss interval still favours SU EWMA. This is a retrospective stability check.

#### Rare hits and shape constraints

Fixed Student-t had the lowest Brier loss for both lower 10% cells despite underpredicting daily hits. Its mean daily probability was 1.06% against 3.10% realised. SU EWMA predicted 3.08% and had lower daily log loss, 0.1472 versus 0.1792. Brier loss penalises confident mistakes differently from log loss.

The [month-end](../evidence/validation/challenge/tails.csv) and [first eligible date per month](../evidence/validation/challenge/matched.csv) experiments change the seed base from 71 to 81 million, then increase paths from 4,096 to 16,384, then raise the Student floor from 2.01 to 3.0. Each run uses the original origin offset and training rule. The first sample has 253 origins at 21 sessions. The second has 131 actual contract horizons with just four lower 10% hits. On the latter, increasing paths reduced zero Student estimates from four to zero with the second seed. Raising the floor increased mean probability from 1.05% to 2.43% but worsened log loss from 0.1808 to 0.1948. A closer average frequency does not establish better timing.

Of [281 refits](../evidence/validation/challenge/boundaries.csv), Student and SU flagged 35 and six fixed fits, then 24 and 19 scaled fits. Flags overlap and refer to any optimiser bound. Across [public platform comparisons](../evidence/validation/challenge/platform.csv), the largest absolute Brier movements were 0.001354 for fixed Student and 0.001151 for blocks. SU EWMA moved at most 0.00000355. Standard-library random generators and fitted parameters can differ across environments. The historical paired study uses a single Mac run throughout.

### What changes between measures?

| Daily 5% barrier | Realised | SU EWMA under P | BS under Q | Heston under Q | Heston less BS, 42-date interval |
|---|---:|---:|---:|---:|---:|
| Lower | 14.46% | 12.85% | 17.69% | 22.42% | +4.73 pp [4.06, 5.30] |
| Upper | 16.50% | 20.41% | 17.98% | 12.46% | −5.52 pp [−6.24, −4.76] |

The [measure intervals](../evidence/validation/challenge/measure_intervals.csv) retain the original uniform Q grid. The lower 5% Heston minus BS difference changes from +7.12 percentage points at VIX up to 15 to −5.08 above 40, with only 35 overlapping dates in the latter [regime](../evidence/first_passage/forecast_regimes.csv). At 3% down even the full-sample difference is negative. Differences depend on contract and regime. They mix assumptions about dynamics, measure and timing. They cannot identify a risk premium.

#### Paired calendar experiment

On 1,450 dates the daily counts differ. Each date contributes six daily events, giving 8,700 mismatches. Even equal counts leave timing differences. Use the union of uniform observation times and actual post-entry close dates through expiry. Integer ticks avoid rounding dates together. Reject a missing expiry session and record it separately. Preserve ACT/365 calendar gaps including weekends. This models successive close dates without intraday or early-close timestamps.

For each 5% barrier, observe both rules on the same path. Run 32,768 paths with four subdivisions per union interval, then eight under Heston with an independent stream. The BS control uses the deterministic variance limit. The seed is 93,000,000 plus 100 times the panel index plus subdivisions, adding 20 for BS. Report actual minus uniform hit probabilities and paired SE. Combine independent date simulation variances for the mean. This SE excludes historical sampling and calibration uncertainty. Compare the simulated uniform grid with the archived baseline separately using replay_error. The latter includes grid and sampling effects.

In the [40-date pilot](../evidence/validation/challenge/calendar.csv), eight-substep Heston lower shifts averaged −0.273 percentage points on 27 equal-count dates and −0.277 on 13 different-count dates. The respective Monte Carlo SEs were 0.017 and 0.023 percentage points. The historical extension selects the first eligible date per quarter per count class, 44 of each before expiry screening. The [historical reconciliation](validation.md#calendar-and-expiry-reconciliation) covers 87 dates. No pilot correction is extrapolated.

#### Conditional payoff and support

The [decomposition](../evidence/validation/challenge/payoff.csv) uses the symmetric split in the [probability protocol](distributions.md#physical-and-risk-neutral-probabilities). For the daily lower 5% knock-in put, activation and conditional payoff contribute +0.2673 and +0.1252 per 100 spot. For the knock-out put the contributions are −0.0308 and −0.3147. For the knock-out call they nearly cancel at −0.0645 and +0.0701. Maximum reconstruction residual is 2.78 × 10⁻¹⁵. This checks the arithmetic only.

The minimum of positive Heston payoffs and both effective leg counts must reach 30. This guard limits division by tiny probabilities without guaranteeing precision. Tightening to 50 and 100 retains 105,777 and 102,050 rows versus 108,050 initially. At 10% only 6,122 of 21,192 knock-ins qualify initially, falling to 3,810 at 100. Compare the [same supported rows](../evidence/validation/challenge/support.csv) when adding components. Keep all-row price differences visible.

### Numerical limits and decisions

The [40-contract budget](../evidence/validation/challenge/budget.csv) is in price points per 100 spot. A missing PDE value means the contract was outside the PDE subset. In the 31 December 2019 upper knock-out call, the matched model gap was +0.49490, the seed mean sampling half-width 0.00138, maximum grid shift 0.00501, MC less PDE +0.00267 and PDE movement 0.00359. Spread weighting changed the estimate by −0.05777 and imposing Feller by +0.20873. The monitoring column compares 21 versus seven observations. Rate and yield columns separately bump carry by 25 bp. These effects share inputs and cannot be summed as independent uncertainties.

Use the original [numerical screens](validation.md#numerical-validation) for model comparisons. Only 24 of 40 cleared them. The [Greek follow-up](sensitivities.md#residual-exceptions) left upper knock-out call Gamma unresolved on 5 February 2018 and 8 June 2020. Retain both exceptions until independent mesh and time refinement and fresh switching-path evidence agree at fixed bumps. Do not infer hedge sizes from those rows. Retain the original calibration cap and report expanded bounds separately.

### Reproduction

With the Release build and pinned requirements, run the following from the repository root. The register and notebook read published aggregates without private data. The other commands require the frozen panel, the three [probability archives](distributions.md#physical-and-risk-neutral-probabilities), the original repricing.zip and the corresponding monthly checkpoint folders. Keep all raw archives in scratch.

```bash
export OPENBLAS_NUM_THREADS=1
python -B -m research.validation.validation_register
python -B -m research.monitoring.probability_review scratch/full/panel.csv
python -B -m research.monitoring.tail_check scratch/full/panel.csv
python -B -m research.monitoring.tail_check scratch/full/panel.csv --matched scratch/probability-full.zip
python -B -m research.monitoring.calendar_check scratch/full/panel.csv scratch/probability-pilot.zip --pilot
python -B -m research.monitoring.calendar_check scratch/full/panel.csv scratch/probability-full.zip
```

The local output folders are validation-register, probability-review, tail-check, calendar-pilot and calendar-full under scratch. The calendar commands also write ZIPs containing simulation detail, summary and provenance. The review checks the original repricing archive hash. A repacked ZIP has a different fingerprint even if its tables are unchanged.

## Numerical validation

### Decision and intended use

**24 of 40 matched price differences passed the numerical checks.** These comparisons support research into model dependence under specified contracts. Sixteen remain inconclusive. Sixteen of the 24 that passed also showed sensitivity to the calibration choice. The checks establish neither executable exotic prices nor a preferred model for hedging.

The strongest example is a 30-day call struck at 100 with an upper knockout at 105 on 31 December 2019. At 21 observation dates, matched Black–Scholes gives 0.73670. The 32-seed QE-M mean is 1.23161 with a 95% sampling half-width of 0.00138. The discrete Heston PDE gives 1.22894. Its largest refinement change is 0.00359. The model gap of 0.49490 survives both checks. Changing to spread weighting moves the simulation by −0.05777. Enforcing Feller moves it by +0.20873. These effects share a baseline and cannot be summed as independent errors.

![Model differences and unresolved contracts](../evidence/validation/robustness/gaps.svg)

The March 2020 snapshot has the highest VIX, yet its mean absolute difference across eight legs is 0.03899 versus 0.24649 in December 2019. A stress date alone does not identify the largest model exposure. The chart shows unrounded decisions with rounded prices. [Contract-level evidence](../evidence/validation/robustness/budget.csv)

### Inputs and scope

The [original study](model_risk.md#vanilla-matching) specifies touch, discounting, zero rebates, schedules and volatility matching. The five retained SPX calibrations remain fixed, including in full notebook mode. This isolates numerical variation from refitting. Each date uses the point objective, lagged rate, spot and strike of 100, zero dividend yield, 30/365 years and single barriers at 95 or 105. A flat volatility matches the Heston vanilla at the same strike. Both rights, directions and activation rules share paths. A call and its knock-in and knock-out decomposition are dependent observations.

The separate listed-contract experiment uses actual vanilla midpoints, strikes, expiries and parity forwards. Its price gap includes vanilla fit residuals. Comparing its magnitude directly with the controlled experiment would confound the data, the payoff and the matching rule. The [data audit](data.md#implied-carry-validation) and [calibration checks](calibration.md#calibration-validation) apply. Vendor timestamps, settlement conventions and a proxy Treasury discount curve limit market interpretation.

### Verification and uncertainty

#### Sampling

The [Mac replay](../evidence/validation/robustness/mac.csv) compares the single-run archive with the frozen tables. Identical input hashes and matching keys precede the numerical comparison. Maximum absolute changes were 7.11 × 10⁻¹⁵ for baseline simulations and 2.93 × 10⁻⁹ for scenario prices. This comparison predates the new experiments.

[Sampling evidence](../evidence/validation/robustness/sampling.csv) uses 32 independent streams per date with 336 QE-M steps. The four budgets restart each stream, so the smaller runs are prefixes. Seed = 1000000 + 100000i + j for chronological date index i and replicate j starting at zero. The log of across-seed sample dispersion is regressed on log path count separately for each contract. The median slope was −0.507. At 131,072 paths the average empirical dispersion was 0.00906 versus 0.00918 reported. Reversals count changes of sign relative to the single-run estimate.

A two-sided t interval with 31 degrees of freedom uses dispersion divided by √32. It describes the mean under a fixed discretisation. Individual normal intervals require positive standard error and at least 30 positive payoffs. At 4,096 paths 1,193 of 1,280 central estimates met this screen. At 131,072 all did. Among the expiry-only checks 911 of 960 scored intervals covered the [Fourier digital reference](../evidence/validation/robustness/terminal.csv). Ten structurally zero cases per seed receive no score.

The December 2019 down-and-out put missed the terminal reference once in 32 runs, pooled z = −0.83. For the down-and-in call, 32 independent pairs of C++ and QuantLib runs at 21 steps and 32,768 paths each produced pooled z = −1.06. One pair reached −3.64. Both implementations use the same scheme, so shared time-step bias survives this test. [All pairs](../evidence/validation/robustness/repeat.csv)

#### Time steps and observation rules

[Independent runs](../evidence/validation/robustness/refinement.csv) use four batches of 32,768 paths per scheme and grid. Keep observations fixed at 21 and vary solver steps through 21, 84 and 336. Extend to 672 and 1,344 on the low-volatility December 2019 and stressed March 2020 dates. The December fit also has high volatility of variance. Each contrast subtracts the 32-seed mean. Independent standard errors combine in quadrature. A change smaller than sampling noise cannot certify convergence.

[Coupled Euler](../evidence/validation/robustness/coupled.csv) uses 65,536 paths per date. Sum each fine driver over the coarse interval and divide by the square root of the ratio. This preserves the Gaussian marginals while coupling the paths. Compute changes and standard errors from discounted pathwise differences. Three of 16 changes from 336 to 672 steps exceeded 1.96 paired standard errors. None of 16 did from 672 to 1,344. Sparse, discontinuous payoffs can make this approximation unreliable. QE-M uses separate streams across grids because its conditional sampling branch can change.

[Monitoring](../evidence/validation/robustness/monitoring.csv) uses eight batches of 16,384 paths. One, seven, 21, 84 and 336 observations share 336-step simulations. Five observations use independent 335-step runs and are descriptive only. Average hit frequencies rise from 21.32% at expiry to 36.02% at 21 dates and 40.38% at 336 dates. These are equally spaced observations, independent of exchange calendars. Prices for dense grids still differ from continuous prices.

#### Finite differences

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

Eight constant-variance controls use 20% volatility and 3% rates. The largest discrepancy against discrete quadrature or continuous analytics was 0.00112, below the 0.005 check. December 2019 and June 2022 cover different skew and variance conditions. All 16 knockout surfaces passed the 0.01 mesh check. The eight continuous controls also require the QuantLib coarse-to-fine change and cross-engine gap each to stay within 0.01. QuantLib uses 100/120/50 time, spot and variance sizes, then twice each size with two damping steps. The largest cross-engine difference was 0.00800. These tolerances are absolute fractions of one price point per 100 spot. They cannot support claims of accuracy for very small legs. [Mesh results](../evidence/validation/robustness/mesh.csv)

#### Sensitivities

* [Parameter shocks](../evidence/validation/robustness/shocks.csv) use separate 65,536-path runs on both sides. Change initial volatility by ±0.01, correlation by ±0.05 and κ, θ and ξ by ±10% separately. A [slope](../evidence/validation/robustness/slopes.csv) divides the price difference by twice the absolute bump. Initial volatility is √v₀. It is distinct from quoted market vega. The shock table subtracts the original single run. The decision table subtracts the new seed mean.
* The spread objective and constrained fit move all five parameters jointly. Fit conditioning appears in the calibration evidence. These are alternative fits, not a distribution over parameters. Two constrained prices had fewer than 30 positive observations and receive no uncertainty flag from that comparison.
* [Greeks](../evidence/validation/robustness/greeks.csv) use 131,072 common paths, 336 steps, seven or 21 observations, distances of 3%, 5% and 10%, and spot or barrier bumps of 0.25, 0.5 and 1. Strike stays fixed. Report central first and second differences with pathwise standard errors. Relative delta scales the barrier with spot. Absolute delta holds it fixed. Increasing a lower barrier has the opposite direction to moving it farther away. At 5% and 21 observations the median gamma standard error rose from 0.00296 to 0.02269 as the bump fell from 1 to 0.25. Small bumps amplify activation noise.
* The budget columns rate and yield_shift measure separate +25 bp shocks to continuous carry inputs. Eight common-stream batches of 8,192 paths give the standard error of each paired mean. There is no recalibration.

### Decision rules

The [budget](../evidence/validation/robustness/budget.csv) applies the following descriptive screens to each contract. Counts overlap. The rules were developed during the study and have no familywise error guarantee. Sampling z uses the standard error of the 32-seed mean. The equations use full precision.

1. Six gaps fail to clear the 95% sampling half-width. Require all 32 central estimates to pass the positive-count and standard-error screen.
2. Require the same sign under both schemes on every tested grid of 336 steps or finer. Exclude a comparison if any such batch has fewer than 30 positive paths. Flag a change beyond 1.96 combined standard errors, including successive coupled refinements above 336 steps. Ten contracts have a grid flag.
3. Where a PDE is available, require mesh stability, the same gap direction beyond the mesh change and absolute simulation disagreement no larger than the sampling half-width plus the mesh change. This is a conservative comparison rule, not a confidence interval. Twelve of the 24 passing legs have a PDE check. The rest rely on simulation diagnostics alone.
4. Flag a calibration shift beyond 1.96 combined standard errors under either eligible fit. Flag a 21-versus-seven monitoring change beyond a 95% paired t interval with seven degrees of freedom. Calibration and monitoring describe different economic assumptions and do not veto a numerical result. Thirty contracts show a calibration flag and all 40 a monitoring flag.

### Listed inputs and historical returns

The [pilot](../evidence/model_risk/contracts) comprises four original dates and 20 evenly spaced indices among the remaining January and February 2019 sessions. Use the original selection, forward estimation, strike split and point fits. The strike used to invert a vanilla midpoint can be in training or held out. No exotic price enters estimation. Select the nearest eligible maturity within 16 days and nearest distinct strike within two percentage points of target spot moneyness. The four original dates use 30, 60 and 90 days and 95%, 100% and 105%. Others use 30 days and ATM. Apply one implied volatility across both rights at the selected strike using parity. Flat rate = −log(D)/T and yield = rate − log(F/S)/T.

Use 16,384 paths and the smallest multiple of the observation count at least 168. Observation counts round days/7 and days × 252/365. All schedules include expiry. Compare quadrature orders 128 and 192 and refine through 256, 384 and 512 as needed. Sixteen of 2,688 estimates required refinement beyond 192. The largest change fell from 0.00001217 to 0.00000670 index points across the panel, within the unchanged 0.00001 tolerance. Of 330 rows with fewer than 30 positive payoffs, 68 were structurally zero. Retain them in descriptive summaries.

The [daily central mean](../evidence/model_risk/contracts/daily.csv) was 0.20378 per 100 spot across 24 dates and eight legs. Ten of those 192 estimates were sparse. The Spearman correlation of daily mean absolute gaps with VIX was −0.69. Entry VIX ranged from 13.51 to 25.45. The sample is short with overlapping expiries. No general stress relationship follows. The separate [29-date design](../evidence/model_risk/contracts/design.csv) adds six time-stratified dates per VIX band to the five original cases. Exclude the originals before splitting each band chronologically into six blocks and taking the middle session. Retain calibration failures in sessions.csv. The [original Mac outcomes](../evidence/validation/reconciliation/extended.csv) include 27 accepted sessions and two exclusions. See the reconciliation below.

Over 21 historical sessions a 5% downside terminal breach occurred in 10.08% of eligible windows. Johnson SU estimates 9.63%. Daily closes touched in 19.08% and daily ranges in 23.17%. Compare [historical passage](distributions.md#historical-first-passage-and-recovery) with the risk-neutral hit frequencies in notebook section 3. The VIX split supplies context. Historical windows overlap and 21 trading sessions differ from 30 calendar days. Neither historical fit quality nor probability disagreement identifies a tradable pricing error.

### Reproduction

Use the [build and environment instructions](../README.md#reproduce). The reference run used Linux, GCC 14.2, C++20 Release, Python 3.12 and the pinned numerical dependencies. Each engine uses explicit seeds. The [design](../research/validation/replicas.py) specifies every stream. Floating-point and library differences can move marginal classifications.

```sh
python -B -m research.validation.robustness
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.pricing.contracts scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.pricing.contracts scratch/full/panel.csv --options "$archive"
```

The first command uses tracked data and writes scratch/validation9. Optionally append `--mac scratch/barrier-results.zip` to reproduce the archived comparison. The other commands need two and 26 verified monthly files respectively. Outputs are under scratch/contracts-pilot and scratch/contracts. Keep local strike panels private. Run the notebook in published mode for a quick offline review. Full mode also rebuilds all earlier experiments from the 132-month archive. Preserve existing scratch results first.

### Market reconciliation

The [Mac archive fingerprint and price audit](../evidence/validation/reconciliation/archive.json) covers 2,688 pilot and 3,216 extended estimates. [Platform differences](../evidence/validation/reconciliation/platform.csv) are maximum absolute differences for floating columns and mismatch counts otherwise. Unchanged columns are omitted. The 40 numerical decisions agree. The largest coupled change differed by 0.0001033, about 0.032 of its sampling standard error.

| Entry VIX | Priced / selected | Mean absolute central gap per 100 spot |
|---|---:|---:|
| ≤15 | 6 / 8 | 0.21302 |
| (15, 20] | 6 / 6 | 0.26896 |
| (20, 30] | 6 / 6 | 0.17393 |
| >30 | 9 / 9 | 0.10234 |

Each date contributes the average absolute difference for eight legs near 30 days and ATM with 5% barriers and daily observation. Ten of 216 estimates had fewer than 30 positive payoffs. The 27-date mean was 0.17987. The descriptive VIX rank correlation was −0.719. Nonrandom sampling and missing low-volatility sessions limit interpretation. No claim of causality or historical generality follows.

#### Numerical exceptions

On 24 May 2017 the original maximum repricing and order changes were 0.001780 and 0.001818 points. On 6 July 2018 they were 0.000965 and 0.001015. The old loop visited spread weighting first and could reject a date before fitting points. The archive lacks the failed vectors and objective labels. Neither cause nor recovery is established by the aggregate data.

The contracts runner now validates both objectives independently. Only the point fit controls inclusion. Each selected vector stays fixed after optimisation at 192 nodes. Retain the old comparison and reprice against adaptive QuantLib at 288, 384, 576, 768 and 1,024 nodes as needed. Stop when both the discrepancy against QuantLib and the change since the preceding order are at most 0.001 SPX points. This certifies repricing at the selected vector, without reoptimising at the higher order. The older standalone calibration study keeps its original fixed-order policy for reproduction.

All 48 [pilot fits](../evidence/validation/reconciliation/pilot.csv) passed at 288. On 525 controlled strikes and maturities per objective from the December 2019 restricted fits, both [stress controls](../evidence/validation/reconciliation/stress.csv) required 576 nodes. These cases test refinement independently of the original missing dates. On 19 December 2022 the primary fit reached the −0.98 correlation floor. The replay also fits floors of −0.95 and −0.995 and records conditioning, parameters and holdout error. Alternative bounds never replace the primary result.

Six pilot and fourteen extended Black–Scholes estimates were slightly negative. The largest magnitude was 9.86 × 10⁻¹¹ points. Preserve bs_raw in private prices.csv. Map negative values within 512 times double precision epsilon times spot to zero, and require structurally impossible surviving payoffs to lie within that tolerance. Retain tiny positive nonstructural values. Reject material violations. The quadrature gate still uses raw prices.

#### Reproduction

Run at the repository root after building. The first command reproduces the stress controls alone. Supply the original v09-results.zip as its optional argument to rebuild the Mac reconciliation. The second command reads only three verified months and writes scratch/contracts-replay, preserving the original date indices and simulation seeds. The complete 29-date command above remains available.

```sh
python -B -m research.validation.reconciliation
python -B -m research.pricing.contracts scratch/full/panel.csv --options "$HOME/GitHub/local-vol-spx/scratch/data/raw" --replay
```

Inspect objectives.csv for the per-objective status, selected parameters when available, correlation floor and integration history. Review sessions.csv and run.json before interpreting price summaries. Keep prices.csv and the raw archive private. The archived replay used the original monthly files.

#### Unified comparison

The [Mac replay](../evidence/validation/reconciliation/replay.json) supplied 144 valuations. The [fit history](../evidence/validation/reconciliation/objectives.csv) matches the original May 2017 spread and July 2018 point discrepancies. Both May objectives and the July point fit required order 384. All eight fits passed the unchanged 0.001 point checks. The December 2022 point estimate reached each floor tested. Held-out MAE moved from 1.54868 at −0.95 to 1.53725 at −0.995. The spread fit gave 1.51975 at an interior correlation of −0.88931. Retain −0.98 as the primary floor.

The baseline uses 27 original dates plus two recoveries. December 2022 agrees within 1e-12 on all six daily fields and enters once. The mean absolute gap across the 29 daily means is 0.18022 per 100 spot. Twelve of 232 legs have fewer than 30 positive payoffs. This selected sample cannot establish historical prevalence.

Run from the repository root after building. The first command needs the original replay ZIP only to regenerate the tracked replay tables under scratch/baseline. The second independently reconstructs the 29 sessions from the monthly archive.

```sh
python -B -m research.pricing.baseline scratch/v0941-replay.zip
python -B -m research.pricing.contracts scratch/full/panel.csv --options "$HOME/GitHub/local-vol-spx/scratch/data/raw" --unified
```

The second command writes scratch/contracts-unified and bundles six summary files in scratch/contracts-unified.zip. Individual prices stay local. Inspect changes.csv for signed differences (fresh minus combined) and objectives.csv for failed auxiliary fits. Completion requires 29 daily records and eight distinct central legs per date. A completed run may still have differences requiring review.

The [completed Mac run](../evidence/model_risk/unified/run.json) priced 3,312 rows. All 60 fit checks passed. The [differences](../evidence/model_risk/unified/changes.csv) are zero for all six fields on all 29 dates. This verifies the daily summaries only.

## Calendar and expiry reconciliation

Across 87 selected SPX dates, actual close dates narrowed the mean 5% downside Heston minus Black–Scholes hit probability gap from +4.802 to +4.729 percentage points. The upper gap narrowed from −5.309 to −5.243 points. These are paired monitoring effects on simulated pricing probabilities. They do not measure traded option mispricing.

### Which comparisons survive?

The [design](validation.md#paired-calendar-experiment) takes the first eligible date per quarter in each observation-count class. One of 88 selected dates had no expiry session. The [pilot](../evidence/first_passage/calendar/comparison.csv) and [historical run](../evidence/first_passage/calendar/comparison.csv) share two dates and reproduce all twelve common records. The combined evidence must not count these twice. Each row carries a 16,384-path historical baseline and a separate 32,768-path calendar simulation. The reader accepts the old paths column as baseline_paths and reads calendar_paths from the manifest.

| Barrier | Fine change in gap, pp | Four-quarter 95% interval, pp | Without 2020, pp |
|---|---:|---:|---:|
| Down | −0.0730 | [−0.1003, −0.0447] | −0.0635 |
| Up | +0.0660 | [+0.0395, +0.0925] | +0.0686 |

Each [change](../evidence/first_passage/calendar/gaps.csv) compares actual with uniform dates on the same simulated paths within each model. Separate streams across models allow addition of paired simulation variances. For historical uncertainty, resample one or four consecutive quarters circularly until reaching 44 quarters. Divide the sampled sum by its sampled date count. Report percentile intervals from 20,000 draws with seed 808 reset for each comparison. Dates are equally weighted. This conditions on the stratification and fitted models. The historical results do not justify a constant correction to other contracts.

Eight Heston subdivisions per union interval produced no sign changes across 174 comparisons. Four subdivisions produced [two reversals](../evidence/first_passage/calendar/reversals.csv), on 4 January 2023 down and 6 January 2023 up. Their actual gaps were −0.061 and +0.067 pp against respective simulation SEs of 0.368 and 0.368 pp. The signs are weakly determined. Changing subdivisions also changes seeds. The [refinement differences](../evidence/first_passage/calendar/refinement.csv) in mean calendar shift were +0.0102 and −0.0095 pp respectively.

### Timing and stress

[Count groups](../evidence/first_passage/calendar/counts.csv) contain 12 dates with one fewer observation, 44 equal, 27 with one more and four with two more. With equal counts the lower Heston shift averaged −0.221 pp. With one more it averaged −0.174 pp. Moving observations breaks nesting, so counts alone cannot order touch probabilities. Group comparisons also reflect different dates.

In the [fine downside Heston experiment](../evidence/first_passage/calendar/effects.csv), 2.324% of paths switched hit status on average, versus a net decline of 0.222 pp. For paired indicator difference D, the fraction switching is the sample average of D squared. Recover it as mean(D) squared plus (n−1) times the squared paired SE. The audit checks that both directions yield feasible integer counts. The [largest shifts](../evidence/first_passage/calendar/stress.csv) include −1.010 pp on 3 April 2020 for Heston down. Ranking by absolute shift is descriptive.

### Exceptions and replay

The [four valuation dates](../evidence/first_passage/calendar/exceptions.csv) imply 5 December 2018 twice and Sundays 5 and 12 May 2019. Only the 5 April 2019 origin entered the quarterly selection. Preserve all original observations. Excluding four from the 2,649-date comparison [moves each mean gap](../evidence/first_passage/calendar/sensitivity.csv) by less than 0.002 pp. The previous session is recorded for diagnosis only. The [vendor trace](../evidence/first_passage/calendar/vendor.csv) found all 453 expiry rows consistent with New York timestamps and rounded DTE, with one selected strike per origin. [Cboe’s closure notice](https://cdn.cboe.com/resources/schedule_update/2018/Cboe-to-Observe-National-Day-of-Mourning-on-Wednesday-December-5-2018.pdf) moved Wednesday weekly PM index settlement calculations to Tuesday 4 December. The archive cannot resolve the specific series or either Sunday settlement. Field agreement alone cannot establish contractual settlement.

On 2 October 2017, the uniform BS downside simulation produced 139 hits in 32,768 paths against a 0.55708% reference. The original exact two-sided p-value was 0.000943, or about 0.164 after multiplying by 174 BS comparisons. The date was selected after inspection.

The published [replay](../evidence/first_passage/calendar/replay.csv) uses the original checkpoint after checking carry and volatility against a reconstruction from the archived daily upper and lower 3% probabilities and the recorded 30-day maturity. The 5% observation plays no role in fitting. Order-144 quadrature reproduces all twelve archived references within 1.22 × 10⁻¹³, below the 10⁻⁹ reconstruction guard. This checks consistency with the original integration method. It cannot independently validate market inputs.

The original seed reproduces both hit counts. Four independent streams starting at 97000000 supply 262,144 paths followed by three runs of 1,048,576. Seed −1 denotes the pooled fresh draws only. Their 19,089 hits in 3,407,872 paths give 0.56014% with an exact 95% binomial interval of [0.55225%, 0.56812%]. This supports sampling variation as an explanation. The interval concerns the uniform probability only.

### Reproduce

Use the existing Release build, frozen panel and original probability, calendar and repricing ZIPs in scratch. The archive-only command reads the supplied outputs and runs only the targeted BS replay.

```bash
export OPENBLAS_NUM_THREADS=1
python -B -m research.monitoring.calendar_closure scratch/full/panel.csv
```

For the original-input check use the following command instead. It verifies the two monthly OptionsDX files against the manifest, reads the November 2018 and April 2019 repricing checkpoints, and compares the October 2017 checkpoint carry and IV with the reconstruction within 10⁻⁸ before replaying the original inputs.

```bash
python -B -m research.monitoring.calendar_closure scratch/full/panel.csv \
  --options "$HOME/GitHub/local-vol-spx/scratch/data/raw"
```

Both commands write scratch/calendar-closure.zip. The second includes vendor.csv with aggregate field checks only. Neither updates the original archives. The [published manifest](../evidence/first_passage/calendar/run.json) distinguishes the archive-only computation from the original-input run.

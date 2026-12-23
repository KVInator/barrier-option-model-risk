# What the barrier evidence supports

The models support comparative research on zero-rebate European barriers. The strongest evidence concerns numerical agreement under matched contract assumptions. No traded barrier quotes were observed. This is a developer-led review using independent numerical references. It cannot establish fair market prices, executable hedges or independent institutional approval.

The [validation register](../evidence/challenge/register.csv) links each question to a test, outcome, use restriction and source fingerprint. Seven checks met their stated criteria, fourteen constrain interpretation and one remains open. These counts describe different questions of unequal importance. They are not a score.

## Model inventory and use limits

| Component | Input and intended use | Main challenge | Use boundary |
|---|---|---|---|
| Historical first passage | Screened SPX closes and ranges | Terminal loss versus path touch and recovery | Range data cannot establish intraday order |
| Physical forecasts | Rolling returns, fixed scale or EWMA, Gaussian, Student-t and Johnson SU, block and empirical baselines | Paired Brier and smoothed log losses on future closes | Bounded events only for heavy-tailed log innovations |
| Market inputs | SPX options, prior Treasury proxies, parity carry, VIX regimes | Source agreement, held-out parity, coverage and calendar ledger | Settlement identity and discount basis remain approximate |
| Black–Scholes | Constant volatility, deterministic carry | QuantLib continuous formula, discrete density integration, grid and bridge Monte Carlo | Match monitoring conventions before comparing errors |
| Heston calibration | Vanilla quotes and common forwards | C++ Fourier integration, QuantLib, objective and bound changes | Held-out vanilla errors cannot validate exotic prices |
| Heston paths | Point-fit baseline, QE-M and full truncation controls | Seed dispersion, time refinement and knockout PDE | Grid bias lies outside sampling intervals |
| Sensitivities | Fixed levels, finite bumps, common random numbers and surface refits | Switch counts, mesh, seed, time and cap changes | Selected stresses cannot estimate unconditional hedge losses |

## Does Johnson SU improve prediction?

The [historical count](../evidence/passage/crossings.csv) for a 5% downside barrier over 21 sessions is 10.08% at maturity, 19.08% at daily closes and 23.17% using daily ranges across 5,796 windows. The [month-end forecast study](probabilities.md) and the matched contract study use different entry dates and horizons. Their frequencies need not agree.

The [archive check](../evidence/challenge/run.json) recomputes public losses, checks the pilot against the full sample, rebuilds daily and weekly hits from integer-cent closes, and joins both legs to archived prices and hit counts. One unresolved close on 31 May 2016 removes [21 windows](../evidence/challenge/excluded.csv). All 480 pilot events and 1,920 pilot leg rows reproduce exactly. The remaining 2,649 dates supply 31,788 events. The 127,152 corresponding prices agree with the earlier gaps to 1.21 × 10⁻¹⁵ per 100 spot.

Average the twelve losses within each date before comparing models. This preserves the dependence among distances, sides and schedules. The [paired study](../evidence/challenge/paired.csv) uses 5,000 moving-block draws with seed 808, lengths 21, 42 and 84 eligible dates, and a separately sampled short final block. The middle length spans roughly two contract horizons. Exclusions and omitted years compress time. Intervals condition on forecasts and simulations. No adjustment for searching across models or windows is applied.

| SU EWMA less Student EWMA | Dates | Brier difference | 95% interval, 42 dates per block |
|---|---:|---:|---:|
| All | 2,649 | −0.000719 | [−0.001373, −0.000111] |
| Omit 2020 | 2,412 | −0.000229 | [−0.000682, +0.000256] |
| 2021–2023 | 723 | −0.000631 | [−0.001481, +0.000211] |

SU EWMA averaged 0.112503 against 0.113222 for Student EWMA and 0.119521 for empirical frequency. It led [ten of twelve cells](../evidence/challenge/physical_scores.csv). The 237 dates in 2020 accounted for 71.04% of the sum of paired Brier differences. Omitting 2019, 2020 or 2022 individually brings zero inside the 42-date interval. The post-2020 log-loss interval still favours SU EWMA. This is a retrospective stability check.

### Rare hits and shape constraints

Fixed Student-t had the lowest Brier loss for both lower 10% cells despite underpredicting daily hits. Its mean daily probability was 1.06% against 3.10% realised. SU EWMA predicted 3.08% and had lower daily log loss, 0.1472 versus 0.1792. Brier loss penalises confident mistakes differently from log loss.

The [month-end](../evidence/challenge/tails.csv) and [first eligible date per month](../evidence/challenge/matched.csv) experiments change the seed base from 71 to 81 million, then increase paths from 4,096 to 16,384, then raise the Student floor from 2.01 to 3.0. Each run uses the original origin offset and training rule. The first sample has 253 origins at 21 sessions. The second has 131 actual contract horizons with just four lower 10% hits. On the latter, increasing paths reduced zero Student estimates from four to zero with the second seed. Raising the floor increased mean probability from 1.05% to 2.43% but worsened log loss from 0.1808 to 0.1948. A closer average frequency does not establish better timing.

Of [281 refits](../evidence/challenge/boundaries.csv), Student and SU flagged 35 and six fixed fits, then 24 and 19 scaled fits. Flags overlap and refer to any optimiser bound. Across [public platform comparisons](../evidence/challenge/platform.csv), the largest absolute Brier movements were 0.001354 for fixed Student and 0.001151 for blocks. SU EWMA moved at most 0.00000355. Standard-library random generators and fitted parameters can differ across environments. The historical paired study uses a single Mac run throughout.

## What changes between measures?

| Daily 5% barrier | Realised | SU EWMA under P | BS under Q | Heston under Q | Heston less BS, 42-date interval |
|---|---:|---:|---:|---:|---:|
| Lower | 14.46% | 12.85% | 17.69% | 22.42% | +4.73 pp [4.06, 5.30] |
| Upper | 16.50% | 20.41% | 17.98% | 12.46% | −5.52 pp [−6.24, −4.76] |

The [measure intervals](../evidence/challenge/measure_intervals.csv) retain the original uniform Q grid. The lower 5% Heston minus BS difference changes from +7.12 percentage points at VIX up to 15 to −5.08 above 40, with only 35 overlapping dates in the latter [regime](../evidence/challenge/regimes.csv). At 3% down even the full-sample difference is negative. Differences depend on contract and regime. They mix assumptions about dynamics, measure and timing. They cannot identify a risk premium.

### Paired calendar experiment

On 1,450 dates the daily counts differ. Each date contributes six daily events, giving 8,700 mismatches. Even equal counts leave timing differences. Use the union of uniform observation times and actual post-entry close dates through expiry. Integer ticks avoid rounding dates together. Reject a missing expiry session and record it separately. Preserve ACT/365 calendar gaps including weekends. This models successive close dates without intraday or early-close timestamps.

For each 5% barrier, observe both rules on the same path. Run 32,768 paths with four subdivisions per union interval, then eight under Heston with an independent stream. The BS control uses the deterministic variance limit. The seed is 93,000,000 plus 100 times the panel index plus subdivisions, adding 20 for BS. Report actual minus uniform hit probabilities and paired SE. Combine independent date simulation variances for the mean. This SE excludes historical sampling and calibration uncertainty. Compare the simulated uniform grid with the archived baseline separately using replay_error. The latter includes grid and sampling effects.

In the [40-date pilot](../evidence/challenge/calendar.csv), eight-substep Heston lower shifts averaged −0.273 percentage points on 27 equal-count dates and −0.277 on 13 different-count dates. The respective Monte Carlo SEs were 0.017 and 0.023 percentage points. The historical extension selects the first eligible date per quarter per count class, 44 of each before expiry screening. The [historical reconciliation](calendar.md) covers 87 dates. No pilot correction is extrapolated.

### Conditional payoff and support

The [decomposition](../evidence/challenge/payoff.csv) uses the symmetric split in the [probability protocol](probabilities.md). For the daily lower 5% knock-in put, activation and conditional payoff contribute +0.2673 and +0.1252 per 100 spot. For the knock-out put the contributions are −0.0308 and −0.3147. For the knock-out call they nearly cancel at −0.0645 and +0.0701. Maximum reconstruction residual is 2.78 × 10⁻¹⁵. This checks the arithmetic only.

The minimum of positive Heston payoffs and both effective leg counts must reach 30. This guard limits division by tiny probabilities without guaranteeing precision. Tightening to 50 and 100 retains 105,777 and 102,050 rows versus 108,050 initially. At 10% only 6,122 of 21,192 knock-ins qualify initially, falling to 3,810 at 100. Compare the [same supported rows](../evidence/challenge/support.csv) when adding components. Keep all-row price differences visible.

## Numerical limits and decisions

The [40-contract budget](../evidence/challenge/budget.csv) is in price points per 100 spot. A missing PDE value means the contract was outside the PDE subset. In the 31 December 2019 upper knock-out call, the matched model gap was +0.49490, the seed mean sampling half-width 0.00138, maximum grid shift 0.00501, MC less PDE +0.00267 and PDE movement 0.00359. Spread weighting changed the estimate by −0.05777 and imposing Feller by +0.20873. The monitoring column compares 21 versus seven observations. Rate and yield columns separately bump carry by 25 bp. These effects share inputs and cannot be summed as independent uncertainties.

Use the original [numerical screens](model_validation.md) for model comparisons. Only 24 of 40 cleared them. The [Greek follow-up](residual.md) left upper knock-out call Gamma unresolved on 5 February 2018 and 8 June 2020. Retain both exceptions until independent mesh and time refinement and fresh switching-path evidence agree at fixed bumps. Do not infer hedge sizes from those rows. Retain the original calibration cap and report expanded bounds separately.

## Reproduction

With the Release build and pinned requirements, run the following from the repository root. The register and notebook read published aggregates without private data. The other commands require the frozen panel, the three [probability archives](probabilities.md), the original repricing.zip and the corresponding monthly checkpoint folders. Keep all raw archives in scratch.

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

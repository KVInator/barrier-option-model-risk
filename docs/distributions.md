# Returns and first passage

[Distribution fitting and forecasts](#distribution-fitting-and-forecasts) · [Historical first passage and recovery](#historical-first-passage-and-recovery) · [Physical and risk-neutral probabilities](#physical-and-risk-neutral-probabilities)

[Evidence catalogue](evidence.md) · [References](references.md) · [Reproduction](reproduction.md)

A distribution of terminal returns does not specify the order in which a price path visited its levels. For a lower barrier $H$, the event $S_T\le H$ implies $\min_{t\in\mathcal O}S_t\le H$ when the observation set includes expiry. The difference counts paths that recover. The experiments below measure the difference and then test whether a fitted law helps forecast it.

## Distribution fitting and forecasts

### How much did a fourth parameter buy?

The historical panel spans 2000–2025. Daily log returns have sample skewness −0.308 and excess kurtosis 10.43. Fitting a single law to all 6,443 returns gives Johnson SU the smallest BIC (−40,393 versus −40,352 for Student and −38,514 for Gaussian). The daily KS distances are 0.0132, 0.0186 and 0.0933 respectively. Even Johnson SU reaches the minimum simulated iid p-value of 0.005. Market returns cluster in volatility, so this reference experiment cannot establish a valid time-series null.

![Full-sample fitted versus observed quantiles](../evidence/distributions/qq.svg)

The incremental forecasting result depends on scaling. On 4,512 matched daily observations, the 504-observation Johnson SU minus Student log score gap was 0.00165 without scaling (95% interval −0.00213 to 0.00488). With scaling it was 0.00480 (0.00167 to 0.00787). The scaled advantage persisted across three window lengths. Weekly and monthly intervals both include zero. Among the 386 scaled 504-window forecasts after VIX exceeded 30, Student scored 2.2404 versus 2.2374 for Johnson SU. Regime comparisons are descriptive.

| Scaled 504-window forecasts | Mean log score ↑ | Lower 1% breaches | Mean quantile loss in bp ↓ |
|---|---:|---:|---:|
| Gaussian | 3.19256 | 105 | 4.254 |
| Student | 3.24476 | 80 | 4.059 |
| Johnson SU | 3.24956 | 49 | 4.105 |

A calibrated lower 1% forecast would average about 45 breaches. Johnson SU came closest on frequency. Student's slightly lower loss accounts for distances to the predicted quantile as well. A count alone cannot rank forecast accuracy. These are exploratory comparisons across several specifications. The 504 window illustrates the middle choice and was not a preregistered primary endpoint.

### Experiment contract

Run from the repository root after installing requirements. The distribution experiment needs only the public panel. An existing full audit can supply scratch/full/panel.csv instead.

```sh
python -B -m research.data.download
python -B -m research.data.audit
python -B -m research.distributions.study scratch/public/panel.csv
python -B -m research.distributions.study scratch/public/panel.csv --finite-variance
```

Outputs go to scratch/study and scratch/finite-study. The second command variant repeats the rolling comparison with Student degrees of freedom bounded below at 2.01. Each run writes run.json last. Inspect fits.csv for optimisation status and predictions.csv for dates, realised returns, scales, predictive probabilities and quantiles. Only aggregates are published. The supplied full Mac panel was used here. Regenerated public discount factors can differ at floating-point precision, changing the file hash. The return and VIX columns matched exactly.

| Sample | Training observations | Refit every | Forecast observations |
|---|---:|---:|---:|
| Raw and scaled daily | 252, 504, 1,260 | 21 eligible dates | 4,512 per specification |
| Friday-ending weekly | 260 | 4 eligible weeks | 1,047 |
| Monthly | 120 | 1 eligible month | 156 |

* Use chronological log returns in decimals. Missing closes invalidate adjacent returns. An incomplete return within a calendar period removes the entire period. The final partial week is excluded. Aggregates are non-overlapping. The full samples include 1,307 weekly and 276 monthly observations.
* Divide each scaled return by the sample standard deviation of the preceding 21 consecutive valid returns. This leaves 5,772 observations. Daily evaluation uses common eligible dates after 1,260 scaled observations. Results therefore condition on data availability. Each fit uses the last eligible observations before the first forecast in its block. Shape parameters stay fixed in the block. Scale updates using only past returns. VIX is the previous close at the start of the period.
* A fitted density f for a scaled return gives log score log f(r/s) − log s and return quantile s times the fitted quantile. Set s = 1 for raw returns. Compare scores within frequency. Pinball loss is (p − I[r < q]) × (r − q), multiplied by 10,000 for basis points. Tail tables show lower and upper breaches, empirical CDF minus nominal probability and the corresponding probability integral transform quantile error.
* Use paired differences and 2,000 circular moving-block resamples with seed 20261217. Blocks contain 21 daily, four weekly or three monthly observations. Intervals are pointwise percentile ranges conditional on the realised forecast sequence. They do not refit the entire experiment or adjust for multiple comparisons. Monthly 1% estimates are particularly noisy.

### Estimation and validation

The Gaussian uses analytic MLE. Student and Johnson SU use two L-BFGS-B starts and the best converged likelihood. Work on centred unit-standard-deviation training samples, then restore original location and scale. Standardised location is bounded at ±10 and log scale at −6 to 5. Student shape1 is degrees of freedom in [0.5, 200]. Its scale is not a standard deviation. Some rolling fits have infinite theoretical variance. The sensitivity run removes those cases by constraining the fit. Its 504-window scaled Johnson advantage remains 0.00480.

For Johnson SU, shape1 and shape2 are γ and δ. The fitted transform γ + δ asinh((x − loc)/scale) has a standard Gaussian reference distribution. Bounds are ±12 for γ and [0.15, 20] for δ. Check the likelihood against SciPy and retain solutions within 0.00001 of any bound as flagged estimates. If a family fails, omit that forecast block for all three families and record the failure. Across 5,124 baseline rolling fits, 13 reached a bound and none failed. The constrained run reached 89 bounds. Parameter dispersion is across overlapping fits.

AIC and BIC count 2, 3 and 4 parameters respectively. Compare them only on the same sample. Each full-sample KS check draws 199 iid samples from the fitted law and refits each sample, with seeds [37, series index, draw index] and a plus-one correction. The distribution analysis concerns physical historical returns. It supplies neither a risk-neutral path process nor a barrier price.

[Full fits](../evidence/distributions/descriptive.csv) · [Scores](../evidence/distributions/scores.csv) · [Intervals](../evidence/distributions/paired.csv) · [Tail diagnostics](../evidence/distributions/tails.csv) · [VIX regimes](../evidence/distributions/regimes.csv) · [Stability](../evidence/distributions/stability.csv) · [Finite variance sensitivity](../evidence/distributions/finite/paired.csv)

## Historical first passage and recovery

### A 63-session lower barrier

Place a barrier 10% below each eligible starting close. Of 5,114 overlapping paths, 967 reached it and 631 of those finished above it. In other words, 12.34% of all paths hit and recovered. Among hits, 65.25% recovered. Recovery means crossing back to the safe side by maturity, even if the index remained below its entry level.

| Observation rule | Hits | Frequency | Median first observed hit among hits |
|---|---:|---:|---:|
| Maturity only | 336 | 6.57% | 63 |
| Calendar month-end plus maturity | 437 | 8.55% | 58 |
| Calendar week-end plus maturity | 648 | 12.67% | 39 |
| Each close | 816 | 15.96% | 33 |
| Each daily low | 967 | 18.91% | 30 |

Each close missed 151 hits captured by daily lows. The first and third quartiles of the low-based hit session were 17 and 45. Timing comparisons across rules condition on different hit sets. The 4,147 windows without a recorded low-based hit are right-censored at 63 sessions.

### What terminal fitting can explain

For a lower barrier B, let H denote any observed hit and E a terminal close at or below B. Including maturity guarantees E is a subset of H. For fitted terminal probability p, the discrepancy splits exactly into two terms.

**P(H) − p = P(H and no E) + [P(E) − p].**

The first term measures path information lost. The second measures terminal fit error. For the example, fitted terminal probabilities were 4.11% Gaussian, 3.32% Student and 5.78% Johnson SU. The latter falls short by 0.79 percentage points on the terminal event alone. Its remaining gap to the hit frequency comes from recovery. Upper barriers reverse the inequalities.

Fit each law anew to the overlapping horizon log returns of the primary sample using the [likelihoods](distributions.md#distribution-fitting-and-forecasts). Evaluate its CDF at log(1 − distance) or survival function at log(1 + distance). These are retrospective marginal fits. No independent-increment scaling, forecast claim or risk-neutral valuation is implied. Dependence also limits conventional likelihood-based inference. A marginal distribution alone leaves intermediate paths unspecified.

### Sampling and sensitivity

* Use 2000–2025 SPX sessions, both directions, 5%, 10%, 15%, 20% and 30% distances and 21, 63, 126 and 252 trading sessions. Fix the level at entry. Start monitoring the next session to avoid counting pre-entry extremes. Round observed index marks to hundredths and compare by integer cross-multiplication without rounding the barrier. Equality counts.
* For each horizon, require a valid reconciled close and daily range at every session from entry through maturity. This yields 5,796, 5,114, 4,490 and 3,552 windows respectively. Samples change with horizon. Monthly and Friday-ending weekly observations use the last available session in each calendar period plus maturity. Neither schedule is necessarily a subset of the other. Recorded daily lows or highs cannot establish an exact intraday timestamp, overnight behaviour or execution price.
* Generate 2,000 circular block bootstrap replicates on the full grid of potential entry dates. Each replicate concatenates random contiguous blocks, trims to the original length and divides each event count by the resampled eligible count. Resample matched indicators together, including the hit-minus-terminal indicator. Use NumPy default_rng seeded by [303, horizon, block length]. Report pointwise percentile bounds with block lengths h and 2h. The example recovery interval changes from 8.02–16.88 to 7.80–17.61 percentage points. These approximate intervals depend on block choice and historical regime persistence. Rare zero counts can yield degenerate bounds.
* Greedily select the earliest available complete path then restart at or after maturity. Shared endpoints are allowed. The 86 disjoint windows in the example yielded 21 hits and 16 recoveries. This single alignment is noisy. Only 18 disjoint annual paths survive. A second sensitivity uses all original Yahoo-derived close marks with the same high/low series. Both eligibility and starting levels can change. Across 6,476 such 63-session windows, hit and recovery frequencies were 20.23% and 12.83%.
* Group by contemporaneous entry-close VIX. In the example, low-based hits occurred in 15.05% of 3,196 windows at VIX ≤20, 23.89% of 1,444 from above 20 through 30 and 29.75% of 474 above 30. Overlapping windows share events. These descriptive comparisons do not identify causal effects.

### Reproduction

With a previously audited panel, run from the repository root.

```sh
python -B -m unittest discover -s research/validation/tests
python -B -m research.distributions.passage scratch/full/panel.csv
```

A fresh public checkout may instead use scratch/public/panel.csv after the download and public audit commands in the [README](../README.md). No options archive or forecast rerun is needed. The [run record](../evidence/first_passage/run.json) hashes the entire input including unused columns. A different file hash warrants comparison of the actual market fields.

Outputs in scratch/passage mirror the [published aggregates](../evidence/first_passage). Distances are percentages. Frequencies are fractions. In crossings.csv, range means daily high or low, recovery is unconditional and miss columns measure unconditional gaps to range. In first.csv, by_N is cumulative incidence across all eligible paths, with blanks beyond maturity. Intervals cover monitored and missed events, not fitted parameters. See [regimes](../evidence/first_passage/regimes.csv), [paired intervals](../evidence/first_passage/intervals.csv) and [fit parameters](../evidence/first_passage/fits.csv).

## Physical and risk-neutral probabilities

### Forecast design

The [retrospective study](distributions.md#historical-first-passage-and-recovery) counts first touches and recovery using all eligible windows. Here forecast from month-end closes starting after 630 sessions of the frozen 2000–2025 panel. Retain complete future close windows and include maturity in every rule. A lower touch includes equality at the fixed entry level less the specified distance. Upper touches reverse the inequality. Exclude entry-day extremes. Highs and lows are separate observed benchmarks for the daily rule. Close paths cannot reproduce intraday touches. The [scores](../evidence/first_passage/public/scores.csv) cover both sides, distances of 5, 10, 15, 20 and 30 percent and terminal, calendar month-end, week-end and daily closes. At 21, 63, 126 and 252 sessions respectively there are 253, 229, 202 and 163 eligible dates.

Use the last 504 usable log returns as of the most recent 21-session refit, including the origin if it is a refit day. The drift is the training mean. Fixed paths use its population standard deviation. Scaled fits use returns divided by the prior EWMA volatility. Initialise forecasts with the origin's EWMA second moment of returns, ignoring missing observations. Update simulated variance with 94% previous variance and 6% squared new innovation in return units. This is a historical scenario assumption. Future volatility is uncertain.

The C++ kernel draws Gaussian, Student and Johnson SU innovations at unit population variance. Student degrees of freedom have a 2.01 floor. Centre and scale sinh((Z−γ)/δ) using its theoretical moments. Near the Student floor rare large draws can dominate variance. The [fit log](../evidence/first_passage/public/fits.csv) flags when either shape fit reaches an optimisation boundary. Retain those observations. The two other baselines sample complete five-session return blocks with replacement and count the latest 504 available overlapping historical horizon returns as paths, respectively. Empirical paths use the forecast window's observation offsets. The latter sample can reach much further into the past.

Student and Johnson SU log innovations have no finite positive exponential moment. Use bounded crossing events only. An exponential martingale correction would be undefined. Only Black–Scholes and Heston supply risk-neutral prices.

Use 4,096 paths per simulated forecast, root seed 71000000 plus ten times the zero-based panel row. Families have separate streams. Fixed and scaled variants share draws. Standard library gamma generators can differ across platforms. A simulated probability near one half has binomial SE about 0.0078. A zero count does not establish impossibility. Use raw probabilities for Brier loss and half-count smoothing (hits + 0.5)/(sample size + 1) for negative log score. Skill is one minus Brier loss divided by empirical loss where positive. The signed forecast error equals terminal frequency minus predicted terminal probability plus observed recovery frequency minus predicted recovery probability. Recovery means a hit followed by a safe terminal close.

### Inference and limitations

For daily 5% barriers, [paired intervals](../evidence/first_passage/public/intervals.csv) resample contiguous eligible month-end origins in 2,000 moving-block bootstrap draws. Block lengths are one plus the ceiling of horizon/21 and twice that length. Report Bartlett HAC standard errors at the ceiling lag and a greedy nonoverlapping subset starting at the first valid window. Missing origins compress time. Nonoverlap does not imply independence. These exploratory intervals condition on fitted forecasts and simulated paths. They do not correct for multiple tests. Reliability bins include counts. Logistic intercept and slope use probabilities clipped at 0.00001 and 0.99999 and omit thin or unstable fits. VIX bands end at 15, 25 and 40.

For 21-session lower 5% hits, SU EWMA forecast 16.58% against 15.81% observed. Its Brier difference versus Student EWMA was −0.00094 with a two-origin block interval [−0.00257, 0.00056]. Against empirical frequency the difference was −0.01715 [−0.03114, −0.00344]. The empirical baseline scored better at 252 sessions. Distribution flexibility alone does not establish superior forecasting.

### Matching physical and pricing measures

The [pilot](../evidence/first_passage/pilot/measures.csv) uses 40 dates in January and February 2019. Full mode requires all 2,670 frozen priced dates, records subsequent missing closes and uses the last session on or before expiry. Apply relative barriers to each entry spot. Historical daily monitoring uses every session. Weekly monitoring rounds equally spaced offsets up to a session. The pricing grid uses the original equally spaced calendar convention. The [alignment table](../evidence/first_passage/forecast_alignment.csv) separates count mismatches. Even equal counts can have different timing.

Estimate BS hit probabilities by integrating surviving density at increasing quadrature orders until movement is below 1e-7. Reuse QE-M hit counts, paths and prices from the audited point-fit checkpoints. The reported Heston SE is a binomial plug-in, conditional on calibration and grid. Compare Q and P descriptively. A spread alone cannot identify a risk premium. Only physical forecasts are scored. Full mode adds block intervals over 21 and 42 eligible origins when at least two blocks are available.

For each leg let p be hit probability for in and survival probability for out. Recover conditional undiscounted payoff m from price divided by discount D and p, per 100 spot. The Heston minus BS difference splits exactly into D times probability change times average m and D times m change times average p. Require at least 30 Heston positive payoffs and at least 30 effective leg paths in both models. Keep overall and common-support means separate. This accounting identity does not independently verify prices.

The pilot daily 5% lower barrier averaged 22.86% SU EWMA, 17.96% BS and 23.47% Heston. No realised close hit was observed in these overlapping windows. The corresponding down-in put gap of 0.4069 splits into 0.3139 from activation and 0.0930 from conditional payoff. These are pilot results only.

### Reproduce from the repository root

Use the pinned environment, Release build and original panel. The public run uses no private quotes. The other modes read existing monthly repricing checkpoints. Run these separately from notebook playback.

```bash
export OPENBLAS_NUM_THREADS=1
python -B -m research.monitoring.probabilities scratch/full/panel.csv public
python -B -m research.monitoring.probabilities scratch/full/panel.csv pilot
python -B -m research.monitoring.probabilities scratch/full/panel.csv full
```

Each creates a probability-<mode> folder and ZIP under scratch. Keep row-level archives local. The earlier Greek closure uses python -B -m research.risk.close_greeks scratch and requires residual.zip and both expanded surface archives.

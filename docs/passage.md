# First passage and recovery in SPX | v0.3

## A 63-session lower barrier

Place a barrier 10% below each eligible starting close. Of 5,114 overlapping paths, 967 reached it and 631 of those finished above it. In other words, 12.34% of all paths hit and recovered. Among hits, 65.25% recovered. Recovery means crossing back to the safe side by maturity, even if the index remained below its entry level.

| Observation rule | Hits | Frequency | Median first observed hit among hits |
|---|---:|---:|---:|
| Maturity only | 336 | 6.57% | 63 |
| Calendar month-end plus maturity | 437 | 8.55% | 58 |
| Calendar week-end plus maturity | 648 | 12.67% | 39 |
| Each close | 816 | 15.96% | 33 |
| Each daily low | 967 | 18.91% | 30 |

Each close missed 151 hits captured by daily lows. The first and third quartiles of the low-based hit session were 17 and 45. Timing comparisons across rules condition on different hit sets. The 4,147 windows without a recorded low-based hit are right-censored at 63 sessions.

## What terminal fitting can explain

For a lower barrier B, let H denote any observed hit and E a terminal close at or below B. Including maturity guarantees E is a subset of H. For fitted terminal probability p, the discrepancy splits exactly into two terms.

**P(H) − p = P(H and no E) + [P(E) − p].**

The first term measures path information lost. The second measures terminal fit error. For the example, fitted terminal probabilities were 4.11% Gaussian, 3.32% Student and 5.78% Johnson SU. The latter falls short by 0.79 percentage points on the terminal event alone. Its remaining gap to the hit frequency comes from recovery. Upper barriers reverse the inequalities.

Fit each law anew to the overlapping horizon log returns of the primary sample using the [v0.2 likelihoods](distributions.md). Evaluate its CDF at log(1 − distance) or survival function at log(1 + distance). These are retrospective marginal fits. No independent-increment scaling, forecast claim or risk-neutral valuation is implied. Dependence also limits conventional likelihood-based inference. A marginal distribution alone leaves intermediate paths unspecified.

## Sampling and sensitivity

* Use 2000–2025 SPX sessions, both directions, 5%, 10%, 15%, 20% and 30% distances and 21, 63, 126 and 252 trading sessions. Fix the level at entry. Start monitoring the next session to avoid counting pre-entry extremes. Round observed index marks to hundredths and compare by integer cross-multiplication without rounding the barrier. Equality counts.
* For each horizon, require a valid reconciled close and daily range at every session from entry through maturity. This yields 5,796, 5,114, 4,490 and 3,552 windows respectively. Samples change with horizon. Monthly and Friday-ending weekly observations use the last available session in each calendar period plus maturity. Neither schedule is necessarily a subset of the other. Recorded daily lows or highs cannot establish an exact intraday timestamp, overnight behaviour or execution price.
* Generate 2,000 circular block bootstrap replicates on the full grid of potential entry dates. Each replicate concatenates random contiguous blocks, trims to the original length and divides each event count by the resampled eligible count. Resample matched indicators together, including the hit-minus-terminal indicator. Use NumPy default_rng seeded by [303, horizon, block length]. Report pointwise percentile bounds with block lengths h and 2h. The example recovery interval changes from 8.02–16.88 to 7.80–17.61 percentage points. These approximate intervals depend on block choice and historical regime persistence. Rare zero counts can yield degenerate bounds.
* Greedily select the earliest available complete path then restart at or after maturity. Shared endpoints are allowed. The 86 disjoint windows in the example yielded 21 hits and 16 recoveries. This single alignment is noisy. Only 18 disjoint annual paths survive. A second sensitivity uses all original Yahoo-derived close marks with the same high/low series. Both eligibility and starting levels can change. Across 6,476 such 63-session windows, hit and recovery frequencies were 20.23% and 12.83%.
* Group by contemporaneous entry-close VIX. In the example, low-based hits occurred in 15.05% of 3,196 windows at VIX ≤20, 23.89% of 1,444 from above 20 through 30 and 29.75% of 474 above 30. Overlapping windows share events. These descriptive comparisons do not identify causal effects.

## Reproduction

With a previously audited panel, run from the repository root.

```sh
python -B -m unittest discover -s .tests
python -B -m research.distributions.passage scratch/full/panel.csv
```

A fresh public checkout may instead use scratch/public/panel.csv after the download and public audit commands in the [README](../README.md). No options archive or v0.2 forecast rerun is needed. The [run record](../evidence/passage/run.json) hashes the entire input including unused columns. A different file hash warrants comparison of the actual market fields.

Outputs in scratch/passage mirror the [published aggregates](../evidence/passage). Distances are percentages. Frequencies are fractions. In crossings.csv, range means daily high or low, recovery is unconditional and miss columns measure unconditional gaps to range. In first.csv, by_N is cumulative incidence across all eligible paths, with blanks beyond maturity. Intervals cover monitored and missed events, not fitted parameters. See [regimes](../evidence/passage/regimes.csv), [paired intervals](../evidence/passage/intervals.csv) and [fit parameters](../evidence/passage/fits.csv).

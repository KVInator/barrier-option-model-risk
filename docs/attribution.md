# How much disagreement survives vanilla matching?

The [historical grid](../evidence/attribution/contracts.csv) holds spot, carry, maturity, strike and monitoring times fixed within each comparison. It uses actual SPX vanilla inputs with hypothetical zero-rebate barriers. All price differences are per 100 spot. There are no observed barrier transaction prices. A smaller disagreement cannot identify the better model.

## Population and definitions

The [pricing protocol](repricing.md) defines Heston H, market-IV Black–Scholes M and Heston vanilla-matched Black–Scholes B. Each of 2,670 dates has both rights, directions, activation types and schedules at three distances. Use H minus M for signed gaps and its magnitude for total disagreement. Matched and vanilla magnitudes use H minus B and B minus M. Only signed values add. The matched difference still includes terminal distribution, path and numerical effects. In/out cancellation makes signed pooling especially misleading.

The [full sample](../evidence/attribution/samples.csv) has median absolute disagreement 0.07240, 95th percentile 0.57144 and mean of the largest 5% of observations 0.74345. ES95 takes the largest ceiling of 5% of rows, with equal weights. It measures a tail of model differences, not realised losses. Positive counts the fraction with H above M. Flip counts strict sign changes after matching (11.97% overall). Outside counts total intervals excluding zero among reportable rows. The z statistic scales by simulation error only. Sparse observations remain in primary prices.

## Date-level inference

Average the 48 legs on each date before inference. For comparisons, difference within date first. The [interval table](../evidence/attribution/intervals.csv) uses 5,000 moving-block replicates per length, NumPy default_rng seed 954, sampling overlapping contiguous sequences of priced dates with replacement. A final shorter block fills the remainder. Left-out exchange sessions are skipped. All columns share draws. Report marginal percentile intervals at 2.5% and 97.5%. Temporal stability is an assumption. Long regimes, changes in contract availability and the sample endpoints can affect coverage. These intervals quantify historical variation conditional on the computed prices. They do not independently propagate simulation, numerical grid or calibration errors.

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

## Environments and geometry

[Fixed VIX bands](../evidence/attribution/regime.csv) include the lower endpoint. [Quintiles](../evidence/attribution/quintile.csv) use full-sample empirical cutoffs with right endpoints included. Both are descriptive. Mean absolute gaps rise from 0.13635 below 15 to 0.20878 at 30–40, then fall to 0.16041 at 40+ (35 dates). The 99th percentile at 40+ is 0.97467. A simple monotone stress rule misses these changes.

The [event calendar](../config/events.csv) records sources and anchors fixed before the window calculation. Compare ten exchange sessions before each date against the date and ten subsequent sessions. Report available observations without replacing missing ones. These selected windows are exploratory. For example the [February 2018 window](../evidence/attribution/events.csv) rises from 0.12441 to 0.23819 while March 2020 falls from 0.18299 to 0.14023. No counterfactual is available.

Divide absolute log barrier-to-spot distance by decimal VIX times the square root of actual days over 365. This proxy differs from contract IV in tenor and strike coverage. For the [29-date IV check](../evidence/attribution/proxy.csv), the mean 5% downside distance is 0.918 VIX units versus 1.104 contract-IV units using the same repricing maturity. The normalized export lacks a full daily ATM series. Do not interpret proxy buckets as precise ATM distances.

## Parameter and fit diagnostics

The primary join uses point fits at the original −0.98 correlation floor only. Other floors on 19 December 2022 are challenges. The recovered 15 August 2023 fit contributes prices but lacks original score fields. Require complete regression inputs, leaving 2,669 dates. Quote counts are retained vanilla observations across expiries. The history export lacks distinct strike counts.

[Feature buckets](../evidence/attribution/features.csv) use available quartiles with duplicate breaks removed. Half-life is log(2)/κ in years, slope is θ minus initial variance and effective volatility is the square root of expected average variance under the Heston mean reversion equation. The Feller ratio is 2κθ/ξ². Start movement is the largest absolute parent change across available point fast and slow challenges, observed on only 34 selected dates. [Associations](../evidence/attribution/associations.csv) include Pearson, Spearman and Pearson after linear removal of the volatility-time scale from both variables. Held-out MAE has correlations 0.612 and 0.473 with total disagreement. Index-point errors also reflect the index level and market environment.

[Regressions](../evidence/attribution/regressions.csv) fit OLS with intercept, sample-standardized predictors and unscaled outcomes. Use Bartlett Newey–West errors at lags 5, 21 and 63 without a finite-sample correction. Two-sided normal tests use Benjamini–Hochberg and Benjamini–Yekutieli adjustments within each nine-slope specification. Other specifications are robustness checks, not additional independent confirmations. Primary total-gap coefficients include +0.01995 for vol of vol and −0.01605 for correlation. VIX and initial variance have variance inflation factors above six. Joint estimation, collinearity and regime dependence limit causal interpretation. Interior fits exclude active boundaries. Average objective movement is 0.06294 on 106 boundary dates versus 0.01800 elsewhere.

## Selection and replication

All [45 exclusions](../evidence/attribution/selection.csv) failed the maturity window. The [Mac replication](../evidence/attribution/payoff.csv) leaves 101 of 1,152 targeted legs sparse, including 41 with zero positives. Eight streams share the grid but use distinct seeds. [Original versus pooled prices](../evidence/attribution/repeat.csv) describe selected dates only. See the [selection design](repricing_review.md).

The min30, min50 and min100 filters require a reported interval and at least the indicated positive count. Balanced retains only corresponding daily and weekly pairs when both report. The row-weighted min30 mean rises to 0.19041. The bootstrap restriction contrast instead gives dates equal weight and subtracts the filtered mean from the full one. Comparing [48 cell means](../evidence/attribution/ranks.csv) gives Spearman rank correlations of 0.960 at min30 and 0.909 at min100 versus full. The largest full mean is 0.52309 on daily 10% down-and-in puts. Inspect cell counts before comparing filtered ranks. Some min30 cells retain just 36 dates.

## Reproduction

From the repository root with the pinned requirements, keep history.zip, repricing.zip, repricing-pilot.zip, payoff.zip and payoff-pilot.zip together under scratch. The first three must match the frozen Mac exports. Replication checks compare original legs, seeds, stream estimates, standard errors, intervals and pooled summaries. Input fingerprints are recorded in run.json.

```sh
python -B -m research.risk.attribution scratch
python -B -m research.visualisation.attribution_plots
python -B -m unittest discover -s .tests
```

Compare scratch/attribution against evidence/attribution with floating-point tolerance. The notebook reads published aggregates and needs no private archives. The figures use the same plotting module.

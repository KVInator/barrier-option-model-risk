# SPX return distributions | v0.2

## How much did a fourth parameter buy?

The historical panel spans 2000–2025. Daily log returns have sample skewness −0.308 and excess kurtosis 10.43. Fitting a single law to all 6,443 returns gives Johnson SU the smallest BIC (−40,393 versus −40,352 for Student and −38,514 for Gaussian). The daily KS distances are 0.0132, 0.0186 and 0.0933 respectively. Even Johnson SU reaches the minimum simulated iid p-value of 0.005. Market returns cluster in volatility, so this reference experiment cannot establish a valid time-series null.

![Full-sample fitted versus observed quantiles](../evidence/returns/qq.svg)

The incremental forecasting result depends on scaling. On 4,512 matched daily observations, the 504-observation Johnson SU minus Student log score gap was 0.00165 without scaling (95% interval −0.00213 to 0.00488). With scaling it was 0.00480 (0.00167 to 0.00787). The scaled advantage persisted across three window lengths. Weekly and monthly intervals both include zero. Among the 386 scaled 504-window forecasts after VIX exceeded 30, Student scored 2.2404 versus 2.2374 for Johnson SU. Regime comparisons are descriptive.

| Scaled 504-window forecasts | Mean log score ↑ | Lower 1% breaches | Mean quantile loss in bp ↓ |
|---|---:|---:|---:|
| Gaussian | 3.19256 | 105 | 4.254 |
| Student | 3.24476 | 80 | 4.059 |
| Johnson SU | 3.24956 | 49 | 4.105 |

A calibrated lower 1% forecast would average about 45 breaches. Johnson SU came closest on frequency. Student's slightly lower loss accounts for distances to the predicted quantile as well. A count alone cannot rank forecast accuracy. These are exploratory comparisons across several specifications. The 504 window illustrates the middle choice and was not a preregistered primary endpoint.

## Experiment contract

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

## Estimation and validation

The Gaussian uses analytic MLE. Student and Johnson SU use two L-BFGS-B starts and the best converged likelihood. Work on centred unit-standard-deviation training samples, then restore original location and scale. Standardised location is bounded at ±10 and log scale at −6 to 5. Student shape1 is degrees of freedom in [0.5, 200]. Its scale is not a standard deviation. Some rolling fits have infinite theoretical variance. The sensitivity run removes those cases by constraining the fit. Its 504-window scaled Johnson advantage remains 0.00480.

For Johnson SU, shape1 and shape2 are γ and δ. The fitted transform γ + δ asinh((x − loc)/scale) has a standard Gaussian reference distribution. Bounds are ±12 for γ and [0.15, 20] for δ. Check the likelihood against SciPy and retain solutions within 0.00001 of any bound as flagged estimates. If a family fails, omit that forecast block for all three families and record the failure. Across 5,124 baseline rolling fits, 13 reached a bound and none failed. The constrained run reached 89 bounds. Parameter dispersion is across overlapping fits.

AIC and BIC count 2, 3 and 4 parameters respectively. Compare them only on the same sample. Each full-sample KS check draws 199 iid samples from the fitted law and refits each sample, with seeds [37, series index, draw index] and a plus-one correction. The distribution analysis concerns physical historical returns. It supplies neither a risk-neutral path process nor a barrier price.

[Full fits](../evidence/returns/descriptive.csv) · [Scores](../evidence/returns/scores.csv) · [Intervals](../evidence/returns/paired.csv) · [Tail diagnostics](../evidence/returns/tails.csv) · [VIX regimes](../evidence/returns/regimes.csv) · [Stability](../evidence/returns/stability.csv) · [Finite variance sensitivity](../evidence/returns/finite/paired.csv)

# What can a return distribution tell us about barrier risk?

## Forecast design

The [retrospective study](passage.md) counts first touches and recovery using all eligible windows. Here forecast from month-end closes starting after 630 sessions of the frozen 2000–2025 panel. Retain complete future close windows and include maturity in every rule. A lower touch includes equality at the fixed entry level less the specified distance. Upper touches reverse the inequality. Exclude entry-day extremes. Highs and lows are separate observed benchmarks for the daily rule. Close paths cannot reproduce intraday touches. The [scores](../evidence/probability-public/scores.csv) cover both sides, distances of 5, 10, 15, 20 and 30 percent and terminal, calendar month-end, week-end and daily closes. At 21, 63, 126 and 252 sessions respectively there are 253, 229, 202 and 163 eligible dates.

Use the last 504 usable log returns as of the most recent 21-session refit, including the origin if it is a refit day. The drift is the training mean. Fixed paths use its population standard deviation. Scaled fits use returns divided by the prior EWMA volatility. Initialise forecasts with the origin's EWMA second moment of returns, ignoring missing observations. Update simulated variance with 94% previous variance and 6% squared new innovation in return units. This is a historical scenario assumption. Future volatility is uncertain.

The C++ kernel draws Gaussian, Student and Johnson SU innovations at unit population variance. Student degrees of freedom have a 2.01 floor. Centre and scale sinh((Z−γ)/δ) using its theoretical moments. Near the Student floor rare large draws can dominate variance. The [fit log](../evidence/probability-public/fits.csv) flags when either shape fit reaches an optimisation boundary. Retain those observations. The two other baselines sample complete five-session return blocks with replacement and count the latest 504 available overlapping historical horizon returns as paths, respectively. Empirical paths use the forecast window's observation offsets. The latter sample can reach much further into the past.

Student and Johnson SU log innovations have no finite positive exponential moment. Use bounded crossing events only. An exponential martingale correction would be undefined. Only Black–Scholes and Heston supply risk-neutral prices.

Use 4,096 paths per simulated forecast, root seed 71000000 plus ten times the zero-based panel row. Families have separate streams. Fixed and scaled variants share draws. Standard library gamma generators can differ across platforms. A simulated probability near one half has binomial SE about 0.0078. A zero count does not establish impossibility. Use raw probabilities for Brier loss and half-count smoothing (hits + 0.5)/(sample size + 1) for negative log score. Skill is one minus Brier loss divided by empirical loss where positive. The signed forecast error equals terminal frequency minus predicted terminal probability plus observed recovery frequency minus predicted recovery probability. Recovery means a hit followed by a safe terminal close.

## Inference and limitations

For daily 5% barriers, [paired intervals](../evidence/probability-public/intervals.csv) resample contiguous eligible month-end origins in 2,000 moving-block bootstrap draws. Block lengths are one plus the ceiling of horizon/21 and twice that length. Report Bartlett HAC standard errors at the ceiling lag and a greedy nonoverlapping subset starting at the first valid window. Missing origins compress time. Nonoverlap does not imply independence. These exploratory intervals condition on fitted forecasts and simulated paths. They do not correct for multiple tests. Reliability bins include counts. Logistic intercept and slope use probabilities clipped at 0.00001 and 0.99999 and omit thin or unstable fits. VIX bands end at 15, 25 and 40.

For 21-session lower 5% hits, SU EWMA forecast 16.58% against 15.81% observed. Its Brier difference versus Student EWMA was −0.00094 with a two-origin block interval [−0.00257, 0.00056]. Against empirical frequency the difference was −0.01715 [−0.03114, −0.00344]. The empirical baseline scored better at 252 sessions. Distribution flexibility alone does not establish superior forecasting.

## Matching physical and pricing measures

The [pilot](../evidence/probability-pilot/measures.csv) uses 40 dates in January and February 2019. Full mode requires all 2,670 frozen priced dates, records subsequent missing closes and uses the last session on or before expiry. Apply relative barriers to each entry spot. Historical daily monitoring uses every session. Weekly monitoring rounds equally spaced offsets up to a session. The pricing grid uses the original equally spaced calendar convention. The [alignment table](../evidence/probability-pilot/alignment.csv) separates count mismatches. Even equal counts can have different timing.

Estimate BS hit probabilities by integrating surviving density at increasing quadrature orders until movement is below 1e-7. Reuse QE-M hit counts, paths and prices from the audited point-fit checkpoints. The reported Heston SE is a binomial plug-in, conditional on calibration and grid. Compare Q and P descriptively. A spread alone cannot identify a risk premium. Only physical forecasts are scored. Full mode adds block intervals over 21 and 42 eligible origins when at least two blocks are available.

For each leg let p be hit probability for in and survival probability for out. Recover conditional undiscounted payoff m from price divided by discount D and p, per 100 spot. The Heston minus BS difference splits exactly into D times probability change times average m and D times m change times average p. Require at least 30 Heston positive payoffs and at least 30 effective leg paths in both models. Keep overall and common-support means separate. This accounting identity does not independently verify prices.

The pilot daily 5% lower barrier averaged 22.86% SU EWMA, 17.96% BS and 23.47% Heston. No realised close hit was observed in these overlapping windows. The corresponding down-in put gap of 0.4069 splits into 0.3139 from activation and 0.0930 from conditional payoff. These are pilot results only.

## Reproduce from the repository root

Use the pinned environment, Release build and original panel. The public run uses no private quotes. The other modes read existing monthly repricing checkpoints. Run these separately from notebook playback.

```bash
export OPENBLAS_NUM_THREADS=1
python -B -m research.monitoring.probabilities scratch/full/panel.csv public
python -B -m research.monitoring.probabilities scratch/full/panel.csv pilot
python -B -m research.monitoring.probabilities scratch/full/panel.csv full
```

Each creates a probability-<mode> folder and ZIP under scratch. Keep row-level archives local. The earlier Greek closure uses python -B -m research.risk.close_greeks scratch and requires residual.zip and both expanded surface archives.

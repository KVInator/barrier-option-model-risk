# Barrier Option Pricing and Model Risk

A European call pays according to where the index finishes. A down-and-out call can expire worthless even after a strong recovery, because a single observation below the barrier cancels the contract. This distinction matters when a pricing model has been calibrated to European options. The calibration tells us how well the model prices terminal payoffs. A barrier also depends on the route the index takes to expiry.

This study uses historical SPX option chains from 2013 to 2023 to examine how much of the difference between Black–Scholes and Heston barrier prices survives when the two models agree on the corresponding European option. The study attaches hypothetical barriers to observed vanilla contracts and compares the models on the same strikes, maturities and monitoring schedules.

## Main findings

Across **2,670 trading sessions and 128,160 contract comparisons**, matching the vanilla price reduced the mean absolute difference between Heston and Black–Scholes from **0.16642 to 0.15900 per 100 units of initial spot**. About 95.5% of the original average gap remained. For a barrier book, agreement on the underlying vanilla is therefore a weak test of whether two models will produce similar valuations.

The distinction is particularly clear for a down-and-in call. A fall through the barrier activates the option, but the index must then recover above the strike for the call to pay. For a daily barrier 5% below spot, the difference in conditional payoffs contributed 0.04036 per 100 spot to the average signed price gap, compared with just 0.00168 from the difference in activation probabilities. In this case, the models disagreed principally about the recovery after a breach.

The historical evidence supports a conclusion about model risk. Ranking the models by pricing accuracy would require observed barrier quotes, which the dataset lacks. Individual valuations also warrant more caution than the sample averages suggest. Of 40 selected price differences subjected to additional numerical checks, 24 cleared the applicable checks and 16 remained inconclusive.

[Executed research notebook](notebooks/barrier_option_model_risk.ipynb) · [Run locally](#reproduce) · [Research conclusions](docs/validation.md#research-conclusions)

## Barrier contracts and monitoring

Rebasing the SPX close on 12 March 2020 to 100 gives a simple example. Consider a call struck at 100 with a lower barrier at 95. By 31 March the index had recovered to 104.19. The vanilla call pays 4.19. Which barrier leg receives it depends on when the contract observes the index.

![Rebased SPX closes in March 2020. Daily monitoring detects a fall below 95 on 20 March. Every fifth close plus expiry misses the breach and switches the 4.19 payoff from the knock-in to the knock-out.](docs/figures/monitoring.png)

The daily contract first records a breach on 20 March. The less frequent contract observes the closes on 19, 26 and 31 March, all above 95. These are realised payoffs on [one historical path](evidence/first_passage/rebased.csv). Pricing at inception requires averaging over possible future paths.

### First passage and in-out parity

Let $S_t$ denote the index level, $K$ the strike and $T$ the expiry. For a set of observation times $\mathcal O$ that includes expiry, the first recorded touches of a lower barrier $L$ and an upper barrier $U$ are

$$
\tau_L=\inf\{t\in\mathcal O:S_t\le L\},\qquad
\tau_U=\inf\{t\in\mathcal O:S_t\ge U\}.
$$

An empty set gives $\tau=\infty$. Equality counts as a touch. Taking $\tau$ from the appropriate side defines the event $A=\{\tau\le T\}$. A down-and-in or up-and-in option pays on $A$, while its knock-out counterpart pays on the complement. For a call let $g(s)=(s-K)^+$ and for a put let $g(s)=(K-s)^+$. With deterministic discount factor $D(0,T)$ and no rebate, the two prices under the risk-neutral measure $\mathbb Q$ satisfy

$$
V_{\mathrm{in}}=D(0,T)\,\mathbb E^{\mathbb Q}[g(S_T)\mathbf 1_A],
\qquad
V_{\mathrm{out}}=D(0,T)\,\mathbb E^{\mathbb Q}[g(S_T)\mathbf 1_{A^c}].
$$

Exactly one leg receives the vanilla payoff on each path. Adding the two estimators on shared paths must therefore recover the simulated vanilla price, even for a small sample. This gives a useful implementation check. A common error in both legs' monitoring schedule could still pass parity, which is why the study also checks crossing times and prices independently.

## Historical returns and crossing probabilities

The [return study](docs/distributions.md) uses 6,443 daily log returns over 2000–2025. Sample skewness of −0.308 and excess kurtosis of 10.43 motivate comparing Gaussian and Student-t innovations with the Johnson $S_U$ family. The latter represents a return or standardised innovation $R$ through a normal variable $Z$,

$$
R=\mu+\lambda\sinh\!\left(\frac{Z-\gamma}{\delta}\right),
\qquad Z\sim N(0,1),\quad \lambda,\delta>0.
$$

The location $\mu$ and scale $\lambda$ set the level and dispersion, while $\gamma$ and $\delta$ allow asymmetry and tail shape to vary. A flexible distribution fitted to the entire sample can absorb periods of unusually high volatility. Rolling forecasts with an exponentially weighted volatility estimate help distinguish that effect from the choice of innovation law.

![Fitted and empirical quantiles for Gaussian, Student-t and Johnson SU models, before and after volatility scaling.](evidence/distributions/qq.svg)

The dotted diagonal marks exact agreement between fitted and observed quantiles. In the left panel, the Gaussian fit assigns too little probability to large daily moves in both directions. Scaling each return by an estimate of recent volatility brings the Gaussian tails closer to the observations, although the largest losses still extend beyond the fitted range. The rolling exercise tests whether the additional flexibility improves forecasts on subsequent days.

With a 504-observation window, Johnson $S_U$ improved the average daily log predictive density over Student-t by 0.00165 without volatility scaling. The 95% interval ran from −0.00213 to 0.00488. With scaling, the improvement rose to 0.00480 and the interval ran from 0.00167 to 0.00787. The weekly and monthly comparisons were less conclusive.

For barriers, the forecast target changes. Simulating successive returns gives a physical probability $p_i$ of touching the barrier before expiry. For realised hit indicator $y_i$, the Brier score averages $(p_i-y_i)^2$ over forecast origins. Smaller values indicate better probability forecasts. The scaled Johnson model improved on scaled Student-t, although [excluding 2020](evidence/validation/challenge/paired.csv) brought the interval for the difference across zero.

The [historical paths](evidence/validation/challenge/measures.csv) show why this separate test matters. Across 2,649 aligned dates, 14.46% of paths touched the daily 5% lower barrier at a close, while only 7.63% ended at or below it. Nearly half the paths that touched had recovered by expiry. Observations overlap in time, and daily closes reveal only part of the intraday movement.

## Risk-neutral valuation

The physical measure $\mathbb P$ describes the forecasting problem. Valuation uses $\mathbb Q$, under which the expected growth rate of the index reflects financing and dividends. The historical frequency of a touch therefore provides context for a pricing probability, but the difference between the two cannot by itself identify a risk premium.

For a continuously compounded rate $r$ and dividend yield $q$ over the contract term, both models use

$$
\frac{dS_t}{S_t}=(r-q)\,dt+\sqrt{v_t}\,dW_t^S.
$$

Black–Scholes fixes $v_t=\sigma^2$. In Heston, the instantaneous variance starts at $v_0$ and evolves as

$$
dv_t=\kappa(\theta-v_t)\,dt+\xi\sqrt{v_t}\,dW_t^v,
\qquad d\langle W^S,W^v\rangle_t=\rho\,dt.
$$

Variance reverts towards $\theta$ at speed $\kappa$. The volatility of variance $\xi$ governs the size of its shocks. A negative $\rho$ makes falling index levels tend to coincide with rising variance. This dependence can change both the likelihood of reaching a lower barrier and the distribution of the subsequent recovery.

### Calibration to SPX vanilla options

The [calibration procedure](docs/calibration.md) reserves every fifth sorted strike within each expiry for evaluation. The remaining quotes support both forward estimation and model fitting. Put-call parity gives a forward estimate $F=K+(C-P)/D(0,T)$ for each eligible call-put pair. Taking the median across designated strikes reduces the influence of individual quote errors. The discount curve uses lagged Treasury yield proxies. Settlement timing and the use of these proxies introduce uncertainty in the inferred carry.

The fit uses out-of-the-money quotes at up to five maturities near 30, 60, 90, 180 and 270 days. For model price $V_i(\mathbf p)$, quoted midpoint $m_i$ and bid-ask width $w_i$, the two objectives share the form

$$
\min_{\mathbf p}\sum_{i\in\mathrm{train}}
\left(\frac{V_i(\mathbf p)-m_i}{s_i}\right)^2,
\qquad \mathbf p=(v_0,\kappa,\theta,\xi,\rho).
$$

Setting $s_i=1$ penalises errors in index points. Setting $s_i=\max(w_i,0.50)$ gives tighter quotes more influence while limiting the weight of exceptionally narrow spreads. The [C++ Fourier routine](cpp/models/fourier.cpp) evaluates the characteristic function once per integration node and maturity and reuses it across strikes. The [Python optimiser](research/calibration/calibrate.py) applies bounded nonlinear least squares from multiple starting points.

On 2,613 of 2,709 dates with paired fits, the point objective produced lower held-out RMSE. Even so, the median daily fraction of held-out prices inside the quoted spread was only 37.5% for the original point fits. Withholding strikes tests interpolation within a session. Forecasting the next day's surface would require a different experiment.

Parameter stability presents a further difficulty. If the residual Jacobian has decomposition $J=U\Sigma V^\top$, the right singular vector associated with its smallest singular value identifies a direction in which the fitted residuals change little locally. The [identification study](docs/calibration.md#identification-and-reproducibility) examines whether differences between repeated fits lie along that direction. Two fits with similar vanilla errors can imply different variance dynamics, making a direct comparison of barrier prices necessary.

## Historical barrier repricing

The [data audit](docs/data.md) covers 14,750,241 raw option-chain records. Of 2,768 market sessions, 2,715 qualified for repricing after calibration review. A further 45 lacked an eligible maturity. The [selection ledger](evidence/model_risk/review/ledger.csv) accounts for every date.

On each retained date, the study selects a strike near spot and an expiry near 30 days. It prices calls and puts with upper and lower barriers, knock-in and knock-out features, distances of 3%, 5% and 10%, and daily and weekly monitoring. The resulting **48 configurations per date** give 128,160 contract-date comparisons.

The base Heston simulation uses 16,384 paths and at least 168 time steps per contract, aligned with the observation schedule. The historical pricing grids approximate daily and weekly monitoring with equally spaced observations. A separate [calendar study](docs/validation.md) checks the effect of using actual session dates.

The first Black–Scholes valuation uses volatility implied by the observed vanilla midpoint. The second uses volatility implied by the calibrated Heston vanilla price. Both comparisons hold strike, expiry, forward, discount and observation schedule fixed.

Write $H$ for the Heston barrier price, $B_m$ for Black–Scholes using the market midpoint and $B_h$ for Black–Scholes using the volatility that solves $V_{\mathrm{BS}}^{\mathrm{van}}(\sigma_h)=V_{\mathrm{Heston}}^{\mathrm{van}}$. For each contract the signed difference satisfies

$$
H-B_m=(H-B_h)+(B_h-B_m).
$$

The first term compares two models that price one vanilla identically. The second measures how far the Black–Scholes barrier price moves when the volatility input changes. The terms can offset each other. To measure the typical size of the disagreement, the study takes the absolute value of each gap before averaging across contracts and dates.

![Quarterly mean absolute Heston versus Black–Scholes price gaps from 2013 to 2023. Both volatility choices show similar variation over time, with the largest separation in 2020.](docs/figures/disagreement.png)

| Mean absolute price difference per 100 spot | Estimate | 95% interval |
|---|---:|---:|
| Heston versus market-implied Black–Scholes | 0.16642 | 0.15947 to 0.17402 |
| Heston versus vanilla-matched Black–Scholes | 0.15900 | 0.15303 to 0.16557 |
| Paired reduction from matching | 0.00743 | 0.00538 to 0.00991 |

The [moving-block intervals](evidence/model_risk/attribution/intervals.csv) keep contracts from the same date together and resample 21 consecutive sessions at a time. The reduction remains positive with 5- and 63-session blocks. Dividing the matched mean by the original mean shows that **95.5% of the average absolute gap remained**. This ratio compares two sample means. It cannot isolate the contribution of stochastic volatility from calibration and numerical effects.

The [largest average disagreement](evidence/model_risk/attribution/regime.csv) occurred at VIX levels of 30–40. The average fell again at 40 or above, where only 35 dates were available. Removing legs with fewer than 30 positive simulated payoffs raises the [overall mean](evidence/model_risk/attribution/samples.csv) to 0.19041 by changing the mix of contracts.

## Barrier activation and conditional payoff

The direction of the probability difference varies with barrier distance and side. On 2,649 aligned dates, the daily 5% lower barrier had a modelled hit probability **4.73 percentage points higher** under Heston than under Black–Scholes. At the 5% upper barrier, Heston's probability was **5.52 percentage points lower**.

![Risk-neutral hit probabilities for daily barriers. Heston exceeds Black–Scholes for lower barriers at 5% and 10%, and falls below it for the 3% lower barrier and all three upper barriers.](docs/figures/activation.png)

For a given leg, let $p$ be its probability of being active at expiry and $m$ the expected vanilla payoff conditional on that event. Here “active” includes paths with zero intrinsic value. A knock-out uses the survival probability. Since $V=Dpm$, the exact difference between models 1 and 2 is

$$
V_1-V_2=D\left[(p_1-p_2)\frac{m_1+m_2}{2}
+(m_1-m_2)\frac{p_1+p_2}{2}\right].
$$

Averaging the two conditional payoffs and the two probabilities gives a symmetric attribution. The first term values the change in activation frequency. The second captures differences in what the option pays once active. For a down-and-in call, the index must first fall to the barrier and then recover above the strike for the holder to receive a positive payoff.

The [payoff decomposition](evidence/validation/challenge/payoff.csv) explains why hit frequency alone can mislead. For the daily 5% lower knock-in call, changes in activation contributed 0.00168 per 100 spot to the signed price gap. Changes in conditional payoff contributed 0.04036 across the same 2,647 supported dates.

## Numerical methods and validation

### Monitoring and simulation error

For independent discounted path payoffs $X_j$, the Monte Carlo price and estimated standard error are

$$
\widehat V=\frac{1}{N}\sum_{j=1}^{N}X_j,\qquad
\widehat{\mathrm{SE}}(\widehat V)=
\sqrt{\frac{\sum_{j=1}^{N}(X_j-\widehat V)^2}{N(N-1)}}.
$$

For paired simulations the same calculation applies to the pathwise differences, preserving their covariance. Increasing $N$ reduces sampling error. It cannot correct a monitoring convention or a biased approximation to the variance process.

Under Black–Scholes, exact lognormal transitions give the index at discrete observations. For continuous monitoring, two endpoints above a lower barrier can conceal an intervening touch. Conditional on $S_t$ and $S_{t+h}$ both exceeding $L$, the Brownian bridge crossing probability is

$$
\exp\!\left[-\frac{2\log(S_t/L)\log(S_{t+h}/L)}{\sigma^2 h}\right].
$$

The bridge supplies information about the interval between observations. Applying this correction to a contract monitored only at the close would change its payoff. The [pricing benchmarks](docs/pricing.md) therefore compare continuous prices with analytical references and discrete prices with quadrature on the contractual observation grid.

Heston adds a second time scale. The variance process can require several integration steps between consecutive barrier observations. The comparison of full-truncation Euler with the martingale-corrected quadratic-exponential scheme keeps the observation times fixed as the integration grid changes. This is especially important when $2\kappa\theta<\xi^2$, where the variance process can reach zero. Across the vanilla benchmark grids and schemes, only 263 of 360 reported intervals covered the reference price. Sampling intervals alone understated the uncertainty on some grids.

### Independent valuation and Greeks

Between observations, a Heston option value $V(t,S,v)$ satisfies

$$
V_t+(r-q)SV_S+\kappa(\theta-v)V_v+
\tfrac12 vS^2V_{SS}+\rho\xi vS V_{Sv}
+\tfrac12\xi^2vV_{vv}-rV=0.
$$

For a discretely monitored knock-out, backward induction sets the value to zero in the breached region at each contractual observation. Between observations the index may move back across the barrier. The finite-difference solver provides an independent check on selected Monte Carlo prices, subject to its own spatial and time-grid errors.

The [sensitivity study](docs/sensitivities.md) revalues the same contract with common random numbers. Writing $V_\pm=V(S\pm h)$ and holding the barrier fixed in index units gives

$$
\widehat\Delta=\frac{V_+-V_-}{2h},\qquad
\widehat\Gamma=\frac{V_+-2V(S)+V_-}{h^2}.
$$

The following Black–Scholes example isolates the effect of the barrier. A 30-day put has strike 100, a continuously monitored lower barrier at 95, 20% volatility, a 5% annual rate and zero dividends. Each point assumes the barrier has yet to be touched. The dotted vertical lines mark the barrier and strike.

![Value, Delta, Gamma and Vega of a vanilla put and its down-and-in and down-and-out components as spot moves from just above 95 to 112.](docs/figures/put_sensitivities.png)

At a spot of 95.20, the vanilla put has Delta −0.776, while the down-and-out put has **positive Delta of 0.089**. Moving away from the barrier improves the chance of survival enough to outweigh the loss of intrinsic value. The knock-out value peaks near the strike, where its Delta changes sign. Its negative Vega in the same region reflects the greater risk of cancellation as volatility rises. A hedge based on the vanilla Delta alone would point in the wrong direction near the barrier.

A small spot bump can switch a path from survival to knockout. The second difference magnifies these switches as $h$ shrinks, so the study varies bump size, path count and integration grid. Of 40 selected sensitivity checks, 32 were consistent. Two upper knock-out call Gamma estimates remained unresolved, on 5 February 2018 and 8 June 2020. The remaining six showed sampling, time-step or mesh sensitivity.

### Scope of the evidence

| Check | Result and interpretation |
|---|---|
| [Black–Scholes benchmarks](docs/pricing.md) | Maximum absolute difference from QuantLib was 3.20 × 10⁻¹⁴ across 200 continuous prices. For discrete barriers, 77 of 80 nominal 95% Monte Carlo intervals covered the quadrature reference. |
| [Vanilla calibration](docs/calibration.md) | Point weighting produced lower held-out RMSE on 2,613 of 2,709 paired dates. Median daily spread containment was only 37.5% for the original point fits. |
| [Numerical challenge](docs/validation.md#numerical-validation) | 24 of 40 selected model gaps cleared sampling, grid and applicable finite-difference checks. The other 16 remain inconclusive. |
| [Greeks and stress tests](docs/sensitivities.md) | Two upper knock-out call Gamma estimates remain unresolved. Their instability limits hedge interpretation. |

## Implementation

The [C++20 engines](cpp) implement analytical prices, Fourier integration, Monte Carlo simulation, finite differences and paired sensitivities. The [Python research layer](research) prepares market inputs, calibrates parameters, runs statistical comparisons and produces the figures. The [architecture guide](docs/architecture.md) includes a three-strike example using the native batch interface.

Settlement conventions, Treasury discount proxies and equally spaced monitoring also limit interpretation. The [validation register](evidence/validation/challenge/register.csv) records the restrictions attached to each finding.

## Reproduce

On Linux or macOS, start with Python 3.12. The published notebook runs from committed evidence without private quotes or compiled pricing engines.

```bash
git clone https://github.com/KVInator/barrier-option-model-risk.git
cd barrier-option-model-risk
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -B -m research.release offline
python -B -m research.release published
```

If the environment restricts local kernel sockets, run `python -B -m research.release published --embedded` instead. The offline check should report **2,768 sessions, 2,670 priced dates and 128,160 rows**.

### Run the C++ engine

With a C++20 compiler installed, build the engines and change volatility to 25%.

```bash
python -m pip install 'cmake>=3.20'
cmake -S . -B scratch/build -DCMAKE_BUILD_TYPE=Release
cmake --build scratch/build --parallel
python -B -m research.release interactive --volatility 0.25
```

Open the [notebook](notebooks/barrier_option_model_risk.ipynb) in the same environment. In the first code cell set `mode = "interactive"` and run all cells. Start with the two down-and-out calls. Both start at 100 with strike 100. Moving the barrier from 90 to 95 costs the holder about 2.36 points in each model in the recorded run. Change the barrier, then inspect the hit rates, hedge exposures and sampling uncertainty in Chapter 17.

The command above changes Black–Scholes volatility from 20% to 25%. The continuous vanilla control rises from 9.22701 to 11.12376. Heston parameters and the published historical findings stay fixed. See [notebook controls and historical reproduction](docs/reproduction.md#notebook-controls) for custom schedules, exports and licensed runs.

### Historical calibration

With an audited panel and the licensed archive of 132 monthly OptionsDX files, the historical calibration can be replayed from the project root. Set both paths to the local inputs.

```bash
panel="$PWD/scratch/public/panel.csv"
archive="/path/to/optionsdx"
python -B -m research.release history --panel "$panel" --options "$archive"
```

This command checks historical calibration against the retained fits. Rebuilding the full barrier grid requires additional pricing runs. Live data providers can revise historical observations, so compare input fingerprints before interpreting discrepancies.

The [reproduction guide](docs/reproduction.md) covers public data, licensed OptionsDX archives and verification. The [evidence catalogue](docs/evidence.md) maps each table to its experiment. See [references](docs/references.md) for the underlying literature.

## Licence

The [MIT licence](LICENSE) applies to the original source code only, including original code in the notebook. It grants no rights to third-party market data, research datasets, figures or written research. Access to the historical option chains requires a separate licence from the provider.

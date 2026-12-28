# Barrier Option Pricing and Model Risk

**How much can two models disagree on a barrier option when they agree on the corresponding vanilla?**

Across 2,670 SPX trading sessions from 2013 through 2023, matching the vanilla price reduced the mean absolute gap between Heston and Black–Scholes from **0.16642 to 0.15900 per 100 spot**. About 95.5% of the original average gap remained.

The study attaches hypothetical barriers to contracts selected from historical SPX option chains. It separates the effect of matching the vanilla from differences in barrier activation and conditional payoffs, then tests how much confidence the numerical methods warrant. C++ handles valuation and simulation. Python fits the models, analyses the historical sample and runs the experiments.

[Executed research notebook](notebooks/barrier_option_model_risk.ipynb) · [Run locally](#reproduce) · [Research conclusions](docs/validation.md#research-conclusions)

## Who receives the payoff?

On 12 March 2020, set the SPX close to 100 and consider a call struck at 100 with a lower barrier at 95. By 31 March the index had recovered to 104.19. The vanilla call pays 4.19. Which barrier leg receives it depends on when the contract observes the index.

![Rebased SPX closes in March 2020. Daily monitoring detects a fall below 95 on 20 March. Every fifth close plus expiry misses the breach and switches the 4.19 payoff from the knock-in to the knock-out.](docs/figures/monitoring.png)

The daily contract first records a breach on 20 March. The less frequent contract observes the closes on 19, 26 and 31 March, all above 95. These are realised payoffs on [one historical path](evidence/first_passage/rebased.csv). Pricing at inception requires averaging over possible future paths.

## What vanilla matching controls

Under the risk-neutral measure, Black–Scholes uses constant volatility. Heston allows variance to move with the index through correlated shocks. With short rate $r$ and dividend yield $q$, the two stock processes share the same form.

$$
\frac{dS_t}{S_t}=(r-q)\,dt+\sqrt{v_t}\,dW_t^S
$$

Black–Scholes sets $v_t=\sigma^2$. Under Heston,

$$
dv_t=\kappa(\theta-v_t)\,dt+\xi\sqrt{v_t}\,dW_t^v,
\qquad d\langle W^S,W^v\rangle_t=\rho\,dt.
$$

Let $X$ be the discounted vanilla payoff and $A$ the event that an observation triggers the barrier. For complementary zero-rebate contracts,

$$
V_{\mathrm{in}}=\mathbb E^{\mathbb Q}[X\mathbf 1_A],
\qquad V_{\mathrm{out}}=V_{\mathrm{vanilla}}-V_{\mathrm{in}}.
$$

Matching the vanilla fixes the expected discounted payoff. The models can still assign different probabilities to a touch and different expected payoffs to paths that touch. Even a perfect match at one strike and maturity leaves both quantities free to vary.

## The historical experiment

The [data audit](docs/data.md) covers 14,750,241 raw option-chain records. Of 2,768 market sessions, 2,715 qualified for repricing after calibration review. A further 45 lacked an eligible maturity. The [selection ledger](evidence/model_risk/review/ledger.csv) accounts for every date.

On each retained date, the study selects a strike near spot and an expiry near 30 days. It prices calls and puts with upper and lower barriers, knock-in and knock-out features, distances of 3%, 5% and 10%, and daily and weekly monitoring. The resulting **48 configurations per date** give 128,160 contract-date comparisons.

The first Black–Scholes valuation uses volatility implied by the observed vanilla midpoint. The second uses volatility implied by the calibrated Heston vanilla price. Both comparisons hold strike, expiry, forward, discount and observation schedule fixed.

![Quarterly mean absolute Heston versus Black–Scholes price gaps from 2013 to 2023. Both volatility choices show similar variation over time, with the largest separation in 2020.](docs/figures/disagreement.png)

| Mean absolute price difference per 100 spot | Estimate | 95% interval |
|---|---:|---:|
| Heston versus market-implied Black–Scholes | 0.16642 | 0.15947 to 0.17402 |
| Heston versus vanilla-matched Black–Scholes | 0.15900 | 0.15303 to 0.16557 |
| Paired reduction from matching | 0.00743 | 0.00538 to 0.00991 |

The [moving-block intervals](evidence/model_risk/attribution/intervals.csv) keep contracts from the same date together and resample 21 consecutive sessions at a time. The reduction remains positive with 5- and 63-session blocks. The 95.5% figure compares two sample means. It cannot isolate the contribution of stochastic volatility from calibration and numerical effects.

The [largest average disagreement](evidence/model_risk/attribution/regime.csv) occurred at VIX levels of 30–40. The average fell again at 40 or above, where only 35 dates were available. Removing legs with fewer than 30 positive simulated payoffs raises the [overall mean](evidence/model_risk/attribution/samples.csv) to 0.19041 by changing the mix of contracts.

## Does Heston make a touch more likely?

The answer depends on direction and distance. On 2,649 aligned dates, the daily 5% lower barrier was hit **4.73 percentage points more often** under Heston. At the 5% upper barrier, Heston's probability was **5.52 points lower**.

![Risk-neutral hit probabilities for daily barriers. Heston exceeds Black–Scholes for lower barriers at 5% and 10%, and falls below it for the 3% lower barrier and all three upper barriers.](docs/figures/activation.png)

The [payoff decomposition](evidence/validation/challenge/payoff.csv) explains why hit frequency alone can mislead. For the daily 5% lower knock-in call, changes in activation contributed 0.00168 per 100 spot to the signed price gap. Changes in conditional payoff contributed 0.04036 across the same 2,647 supported dates.

A separate [forecasting experiment](docs/distributions.md) asks how often barriers are crossed in realised markets. Johnson SU with EWMA scaling improved average Brier loss relative to Student-t with the same scaling. Removing 2020 brought the [95% interval](evidence/validation/challenge/paired.csv) across zero. These physical forecasts answer a different question from the risk-neutral probabilities used in valuation.

## How reliable are the estimates?

| Check | Result and interpretation |
|---|---|
| [Black–Scholes benchmarks](docs/pricing.md) | Maximum absolute difference from QuantLib was 3.20 × 10⁻¹⁴ across 200 continuous prices. For discrete barriers, 77 of 80 nominal 95% Monte Carlo intervals covered the quadrature reference. |
| [Vanilla calibration](docs/calibration.md) | Point weighting produced lower held-out RMSE on 2,613 of 2,709 paired dates. Median daily spread containment was only 37.5% for the original point fits. |
| [Numerical challenge](docs/validation.md#numerical-validation) | 24 of 40 selected model gaps cleared sampling, grid and applicable finite-difference checks. The other 16 remain inconclusive. |
| [Greeks and stress tests](docs/sensitivities.md) | Two upper knock-out call Gamma estimates remain unresolved. Their instability limits hedge interpretation. |

The [C++20 engines](cpp) implement analytical prices, Fourier integration, Monte Carlo simulation, finite differences and paired sensitivities. The [Python research layer](research) prepares market inputs, calibrates parameters, runs statistical comparisons and produces the figures. The [architecture guide](docs/architecture.md) includes a three-strike example using the native batch interface.

Historical SPX vanilla quotes anchor the experiment. No traded barrier quotes were available to rank the models by market accuracy. Settlement conventions, Treasury discount proxies and equally spaced monitoring also limit interpretation. The [validation register](evidence/validation/challenge/register.csv) records the restrictions attached to each finding.

## Reproduce

On Linux or macOS, start with Python 3.12 and a C++20 compiler. The published notebook runs from committed evidence without private quotes or compiled pricing engines.

```bash
git clone https://github.com/KVInator/barrier-option-model-risk.git
cd barrier-option-model-risk
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -B -m research.release offline
python -B -m research.release published
```

The offline check should report **2,768 sessions, 2,670 priced dates and 128,160 rows**.

### Run the C++ engine

To run a new valuation, build the engines and change volatility to 25%.

```bash
python -m pip install 'cmake>=3.20'
cmake -S . -B scratch/build -DCMAKE_BUILD_TYPE=Release
cmake --build scratch/build --parallel
python -B -m research.release interactive --volatility 0.25
```

The example's continuous vanilla call rises from 9.22701 at 20% volatility to 11.12376 at 25%. The historical tables remain fixed. To edit the notebook directly, open [the notebook](notebooks/barrier_option_model_risk.ipynb) in a Jupyter-compatible editor using the same environment.

The [reproduction guide](docs/reproduction.md) covers public data, licensed OptionsDX archives and verification. The [evidence catalogue](docs/evidence.md) maps each table to its experiment. See [references](docs/references.md) for the underlying literature.

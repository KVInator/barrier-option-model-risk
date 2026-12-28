# Pricing under continuous and discrete monitoring

[Black–Scholes benchmarks](#blackscholes-benchmarks) · [Bridge and grid convergence](#bridge-and-grid-convergence) · [Heston simulation](#heston-simulation)

[Evidence catalogue](evidence.md) · [References](references.md) · [Reproduction](reproduction.md)

Let $A$ denote a touch on the specified observation set. For a terminal payoff $g(S_T)$ and zero rebate the two prices are $D(0,T)E^Q[g(S_T)1_A]$ and $D(0,T)E^Q[g(S_T)1_{A^c}]$. Their sum is the vanilla price even when a numerical scheme gets the touch event wrong. The independent controls below test both the sum and its allocation.

## Black–Scholes benchmarks

### The price difference has two components

Consider a 30-day European call with spot and strike 100, lower knockout 95 and zero rebate. On 16 March 2020 the SPX panel gives a VIX proxy of 82.69% and an annual continuous Treasury proxy of 0.3297%.

| Monitoring | Reference | Simulation | Simulation minus reference |
|---|---:|---:|---:|
| Continuous | 4.259674 | Outside this study | |
| 5 dates | 7.530095 | 7.515547 | −0.014548 |
| 21 dates | 6.012057 | 5.992690 | −0.019367 |

Changing continuous monitoring to 21 dates increases value by 1.752382 because the knock-out can survive unobserved excursions. Subtracting the continuous value directly from the simulation would mix this contract difference with sampling noise. Both observation grids include maturity. Five and 21 dates are not nested.

### Inputs and scope

Use the [public panel](reproduction.md#frozen-and-refreshed-inputs) or scratch/full/panel.csv. The study uses 21 December 2018, 31 December 2019, 16 March 2020, 13 June 2022 and 29 December 2023 as illustrative snapshots across different volatility conditions. These are selected examples. No traded barrier quotes enter the study.

For each date set volatility to VIX divided by 100 and the continuous rate to −12 log(df1m) from the lagged Treasury curve. A flat VIX proxy cannot reproduce a volatility smile. Assume zero dividend yield to isolate monitoring under controlled carry. Use 30/365 years, spot and strike 100 and levels 95 and 105. The C++ engine accepts other positive spots, strikes, times, volatilities and barrier levels, including nonzero dividend yields and negative rates. A lower and an upper scenario are priced separately on shared paths. There is no double barrier. Equality triggers the event, including at inception. Historical barrier state before inception is outside scope.

### Continuous solution

Let X be log spot relative to initial spot, with terminal mean m = (r − q − σ²/2)T and variance v² = σ²T. Write b = log(B/S). For an initially live barrier the absorbing terminal density on the safe side is

$$
f(x)=\phi_v(x-m)-e^{2bm/v^2}\phi_v(x-m-2b),
$$

where the Gaussian kernel has standard deviation v. Integrate the discounted payoff against each term on the intersection of its exercise region and the safe half-line. For a Gaussian of mean a, the stock moment on this interval equals exp(a + v²/2) times the Gaussian mass with mean a + v². The strike term uses the original mass. The implementation uses complementary tails and long double intermediates. The knock-in is vanilla minus knock-out. Continuous parity is therefore a construction identity. Deep tails, extreme carry or very small volatilities can cause overflow or cancellation. No relative accuracy guarantee applies to near-zero values.

### Discrete estimator and reference

At each evenly spaced observation, accumulate the exact normal log increment with mean m/steps and standard deviation v/√steps. Track touches without retaining the full path. A 64-bit Mersenne Twister and Box–Muller transform generate the normals. The seed is 41000 + 100 times the zero-based date index + steps. Each grid draws 524,288 independent paths. Contracts within each run share paths. Discount at expiry and update means and sample variances online. Pathwise in-out parity checks payoff allocation, while the independent references check values.

The Python benchmark propagates surviving Gaussian mass by Gauss–Legendre integration on each side of the strike within the safe region. The distant log boundary is |m| + 12v + v² in magnitude. Knock-ins use QuantLib vanilla less this discrete knock-out. Doubling the order from 128 to 256 per segment changed values by at most 1.04 × 10⁻¹². Refinement is a stability diagnostic. It does not bound truncation error. Tests include a separate adaptive integration of the conditional vanilla value for a two-date down-and-out call.

### Evidence and limitations

* [Continuous sweep](../evidence/pricing/sweep.csv) compares two vanilla and eight barrier values per case using QuantLib 1.44.1. It crosses five strikes including both barriers with four rate, yield, volatility and expiry combinations. The two paths requested in this sweep only enable the common executable interface. Their sampled values are discarded.
* [Pricing table](../evidence/pricing/prices.csv) reports prices per 100 spot, positive payoff counts, sample standard errors, hit frequencies and signed gaps. The numerical checks fail beyond 1e-9 absolute analytical difference or 1e-8 quadrature refinement, allowing floating-point differences across libraries. The CLI repeats vanilla for each barrier side. The table keeps one copy.
* Intervals use estimate ± 1.96 standard errors. Suppress z-scores and intervals with fewer than 30 positive payoffs or zero standard error. This heuristic does not ensure normality. Three 21-date intervals missed the reference, including up-in puts on 31 December 2019 and 29 December 2023, and the up-in call on 13 June 2022. The 80 outcomes are dependent. The [repeated-seed study](pricing.md#bridge-and-grid-convergence) adds repeated seeds and a continuous Brownian bridge estimator.

### Reproduction

Build and test as shown in the [reproduction guide](reproduction.md#clean-checkout). With Python dependencies installed, run the following from the repository root.

```sh
python -B -m research.pricing.benchmark scratch/full/panel.csv
```

Use --paths 8192 for a smoke test. Outputs in scratch/pricing include run.json written last. The published run used GCC 14.2, Release mode and Python 3.12. Platform math libraries may change last digits. The benchmark requires only VIX and df1m at the listed dates. Its recorded hash covers the full panel.

## Bridge and grid convergence

For the 16 March 2020 down-and-out call, replacing continuous monitoring by 21 observation dates adds 1.752382 per 100 spot. The paired simulation estimates 1.756437 at 65,536 paths per seed. Its 95% interval runs from 1.746734 to 1.766140. At 16,384 paths the interval misses above the target. All three budgets are retained.

### Design

Use the five [pricing snapshots](pricing.md#blackscholes-benchmarks), 30-day expiry, spot and strike 100, separate barriers at 95 and 105, zero dividends and zero rebate. For each date and each of 5 and 21 steps, simulate 32 seeds per path count. For zero-based date index i in chronological order, budget index j in ascending order and repeat k from 0 to 31, the seed is 5000000 + 100000i + 1000 steps + 100j + k. Different budgets use distinct streams. All eight barrier legs and both methods share paths within a run.

The grid estimator checks endpoints and is benchmarked against 256-node-per-segment quadrature. The bridge estimator uses conditional crossing probabilities between endpoints and is benchmarked against QuantLib continuous values. See [notebook section 4](../notebooks/barrier_option_model_risk.ipynb) for the derivation and calculations. The grid reference has residual numerical error. The analytical reference assumes continuous diffusion with constant coefficients. Neither estimator addresses jumps, stochastic volatility or a changing barrier.

### Reading the evidence

* [Summary](../evidence/pricing/convergence/summary.csv) pools 40 contracts times 32 seeds for each method, budget and grid. RMSE is the square root of the mean squared deviation from the matching reference. RMS SE is the square root of the mean squared path-based standard error. Both use price units per 100 spot. Complementary legs share vanilla error, so signed pooled means can coincide even if individual errors differ.
* [Contract results](../evidence/pricing/convergence/contracts.csv) break those aggregates down by date, right, direction and leg. Intervals use the estimate plus or minus 1.96 standard errors when at least 30 discounted contributions are positive and SE is positive. A tiny bridge weight can count as positive. This filter cannot rule out skew or unreliable rare-event inference. All estimates enter RMSE, including those with suppressed intervals.
* [Paired differences](../evidence/pricing/convergence/paired.csv) subtract bridge from grid within seed. Report the average and a two-sided Student interval with 31 degrees of freedom using the across-seed sample deviation divided by the square root of 32. The target subtracts the continuous reference from the discrete one. These are pointwise intervals without a multiple-testing adjustment.
* [Run record](../evidence/pricing/convergence/run.json) identifies the audited panel, budgets, seed count and maximum absolute pathwise bridge parity residual. Roundoff arises because first-hit and survival weights are accumulated separately. The study rejects residuals above 1e-10 and monitoring order violations beyond the same tolerance.

The 5-step and 21-step bridge log RMSE slopes are −0.520 and −0.477. The grid slopes are −0.526 and −0.468. These are descriptive fits across three budgets. They do not establish an asymptotic rate. The grids describe different discrete contracts. Direct RMSE ratios across methods cannot isolate an efficiency gain.

### Reproduction

Build the [C++ executable](../README.md#run-the-c-engine) and use the audited daily panel. The convergence command needs only the five snapshots. A public panel also works, though its file hash may differ. The private option archive is unnecessary for this command.

```sh
python -B -m research.pricing.convergence scratch/full/panel.csv
```

The command writes the four tables and run record under scratch/convergence, including a local seeds.csv with per-seed estimates, standard errors, counts and references. The run record appears last. The published results used Python 3.12, GCC 14.2 in Release mode and the pinned dependencies. Math libraries can change last digits.

## Heston simulation

Can the simulated dynamics reproduce vanilla prices before we use them to study barrier crossings? The [C++ stepper](../cpp/models/heston.cpp) advances log returns and variance. The [Python benchmark](../research/pricing/heston.py) independently prices European calls and puts using QuantLib's analytic Heston engine.

### Inputs and design

Use the five [historical snapshots](pricing.md#blackscholes-benchmarks) in chronological order, spot 100, strikes 95, 100 and 105, zero dividend yield and 30/365 years. The lagged Treasury proxy supplies the rate. Squared decimal VIX supplies initial variance as an approximation. VIX represents a forward horizon. The two parameter sets are controlled numerical tests, with no fit to market option prices.

| Profile | Mean reversion | Long-run variance | Volatility of variance | Correlation | Feller condition |
|---|---:|---:|---:|---:|---|
| Regular | 2 | 0.04 | 0.30 | −0.70 | Satisfied |
| Stress | 1 | 0.04 | 0.90 | −0.70 | Violated |

Both mean reversion and volatility of variance change. Differences between profiles cannot isolate a single parameter. For each profile, snapshot and scheme use 1, 8 and 64 equal steps with 131,072 paths. Seeds equal 600000 + 10000 times the zero-based date index + 1000 times the profile index + twice the step count + scheme index. Regular and Euler come first. All six payoffs within a run share paths. Different grids use separate seeds.

### Estimators and checks

Full truncation Euler retains negative variance updates and truncates coefficients at zero. The negative fraction counts raw post-step states. QE-M uses Andersen's quadratic-exponential approximation with a martingale correction and threshold 1.5. Zero fraction counts exact zero states, including those drawn from the exponential mixture. The [notebook](../notebooks/barrier_option_model_risk.ipynb) derives the stock correction in section 5. The implementation checks exponential moments and integrates deterministic variance directly when volatility of variance is zero. See [Andersen (2008)](https://doi.org/10.21314/JCF.2008.189) and [QuantLib's Heston process](https://codebrowser.dev/quantlib/quantlib/ql/processes/hestonprocess.cpp.html).

The reference uses 192 Gauss–Laguerre nodes. Reducing to 128 changes prices by at most 4.03 × 10⁻⁸. The run stops above 10⁻⁶. This stability check cannot bound shared integration error. Each row records MC minus reference, estimated sampling SE and a nominal 95% interval using 1.96 SE when SE is positive and at least 30 paths contribute. Spot error compares the mean discounted stock to its prepaid forward. Variance error uses the raw terminal state minus the exact CIR mean. Count those diagnostics once per seed.

At 64 steps, mean absolute errors are 0.01060 for Euler and 0.00900 for QE-M. Mean sampling SE is about 0.0155 for both. One seed per configuration cannot establish superiority or identify weak convergence rates. The intervals exclude discretisation and parameter uncertainty. The one-step Euler stock transition uses only initial variance and misses the stochastic smile. The full [price table](../evidence/pricing/heston/vanilla.csv) retains all misses.

### Reproduction

Build both targets using the [README](../README.md#run-the-c-engine). The CLI takes scheme, spot, rate, dividend yield, years, initial variance, mean reversion, long-run variance, volatility of variance, correlation, steps, paths, seed and one or more strikes. Rates are continuous annual decimals.

```sh
scratch/build/heston qem 100 0.03 0.01 1 0.04 2 0.04 0.3 -0.7 64 131072 42 95 100 105
python -B -m research.pricing.heston scratch/full/panel.csv
```

The first command illustrates the interface. The second produces scratch/heston/vanilla.csv and run.json from the audited panel. The public panel also works. The recorded run used GCC 14.2 Release, Python 3.12 and QuantLib 1.44.1. Platform math libraries can change individual paths near branch thresholds. Calibration and Heston barrier monitoring remain open.

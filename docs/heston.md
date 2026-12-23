# Heston vanilla validation | v0.6

Can the simulated dynamics reproduce vanilla prices before we use them to study barrier crossings? The [C++ stepper](../cpp/models/heston.cpp) advances log returns and variance. The [Python benchmark](../research/pricing/heston.py) independently prices European calls and puts using QuantLib's analytic Heston engine.

## Inputs and design

Use the five [historical snapshots](pricing.md) in chronological order, spot 100, strikes 95, 100 and 105, zero dividend yield and 30/365 years. The lagged Treasury proxy supplies the rate. Squared decimal VIX supplies initial variance as an approximation. VIX represents a forward horizon. The two parameter sets are controlled numerical tests, with no fit to market option prices.

| Profile | Mean reversion | Long-run variance | Volatility of variance | Correlation | Feller condition |
|---|---:|---:|---:|---:|---|
| Regular | 2 | 0.04 | 0.30 | −0.70 | Satisfied |
| Stress | 1 | 0.04 | 0.90 | −0.70 | Violated |

Both mean reversion and volatility of variance change. Differences between profiles cannot isolate a single parameter. For each profile, snapshot and scheme use 1, 8 and 64 equal steps with 131,072 paths. Seeds equal 600000 + 10000 times the zero-based date index + 1000 times the profile index + twice the step count + scheme index. Regular and Euler come first. All six payoffs within a run share paths. Different grids use separate seeds.

## Estimators and checks

Full truncation Euler retains negative variance updates and truncates coefficients at zero. The negative fraction counts raw post-step states. QE-M uses Andersen's quadratic-exponential approximation with a martingale correction and threshold 1.5. Zero fraction counts exact zero states, including those drawn from the exponential mixture. The [notebook](../notebooks/barrier_option_model_risk.ipynb) derives the stock correction in section 5. The implementation checks exponential moments and integrates deterministic variance directly when volatility of variance is zero. See [Andersen (2008)](https://doi.org/10.21314/JCF.2008.189) and [QuantLib's Heston process](https://codebrowser.dev/quantlib/quantlib/ql/processes/hestonprocess.cpp.html).

The reference uses 192 Gauss–Laguerre nodes. Reducing to 128 changes prices by at most 4.03 × 10⁻⁸. The run stops above 10⁻⁶. This stability check cannot bound shared integration error. Each row records MC minus reference, estimated sampling SE and a nominal 95% interval using 1.96 SE when SE is positive and at least 30 paths contribute. Spot error compares the mean discounted stock to its prepaid forward. Variance error uses the raw terminal state minus the exact CIR mean. Count those diagnostics once per seed.

At 64 steps, mean absolute errors are 0.01060 for Euler and 0.00900 for QE-M. Mean sampling SE is about 0.0155 for both. One seed per configuration cannot establish superiority or identify weak convergence rates. The intervals exclude discretisation and parameter uncertainty. The one-step Euler stock transition uses only initial variance and misses the stochastic smile. The full [price table](../evidence/heston/vanilla.csv) retains all misses.

## Reproduction

Build both targets using the [README](../README.md#run-the-c-engine). The CLI takes scheme, spot, rate, dividend yield, years, initial variance, mean reversion, long-run variance, volatility of variance, correlation, steps, paths, seed and one or more strikes. Rates are continuous annual decimals.

```sh
scratch/build/heston qem 100 0.03 0.01 1 0.04 2 0.04 0.3 -0.7 64 131072 42 95 100 105
python -B -m research.pricing.heston scratch/full/panel.csv
```

The first command illustrates the interface. The second produces scratch/heston/vanilla.csv and run.json from the audited panel. The public panel also works. The recorded run used GCC 14.2 Release, Python 3.12 and QuantLib 1.44.1. Platform math libraries can change individual paths near branch thresholds. Calibration and Heston barrier monitoring remain open.

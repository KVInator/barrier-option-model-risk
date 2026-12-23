# Pricing and independent validation | v0.4

## The price difference has two components

Consider a 30-day European call with spot and strike 100, lower knockout 95 and zero rebate. On 16 March 2020 the SPX panel gives a VIX proxy of 82.69% and an annual continuous Treasury proxy of 0.3297%.

| Monitoring | Reference | Simulation | Simulation minus reference |
|---|---:|---:|---:|
| Continuous | 4.259674 | Outside this study | |
| 5 dates | 7.530095 | 7.515547 | −0.014548 |
| 21 dates | 6.012057 | 5.992690 | −0.019367 |

Changing continuous monitoring to 21 dates increases value by 1.752382 because the knock-out can survive unobserved excursions. Subtracting the continuous value directly from the simulation would mix this contract difference with sampling noise. Both observation grids include maturity. Five and 21 dates are not nested.

## Inputs and scope

Use the [public panel](../README.md#reproduce) or scratch/full/panel.csv. The study uses 21 December 2018, 31 December 2019, 16 March 2020, 13 June 2022 and 29 December 2023 as illustrative snapshots across different volatility conditions. These are selected examples. No traded barrier quotes enter the study.

For each date set volatility to VIX divided by 100 and the continuous rate to −12 log(df1m) from the lagged Treasury curve. A flat VIX proxy cannot reproduce a volatility smile. Assume zero dividend yield to isolate monitoring under controlled carry. Use 30/365 years, spot and strike 100 and levels 95 and 105. The C++ engine accepts other positive spots, strikes, times, volatilities and barrier levels, including nonzero dividend yields and negative rates. A lower and an upper scenario are priced separately on shared paths. There is no double barrier. Equality triggers the event, including at inception. Historical barrier state before inception is outside scope.

## Continuous solution

Let X be log spot relative to initial spot, with terminal mean m = (r − q − σ²/2)T and variance v² = σ²T. Write b = log(B/S). For an initially live barrier the absorbing terminal density on the safe side is

$$
f(x)=\phi_v(x-m)-e^{2bm/v^2}\phi_v(x-m-2b),
$$

where the Gaussian kernel has standard deviation v. Integrate the discounted payoff against each term on the intersection of its exercise region and the safe half-line. For a Gaussian of mean a, the stock moment on this interval equals exp(a + v²/2) times the Gaussian mass with mean a + v². The strike term uses the original mass. The implementation uses complementary tails and long double intermediates. The knock-in is vanilla minus knock-out. Continuous parity is therefore a construction identity. Deep tails, extreme carry or very small volatilities can cause overflow or cancellation. No relative accuracy guarantee applies to near-zero values.

## Discrete estimator and reference

At each evenly spaced observation, accumulate the exact normal log increment with mean m/steps and standard deviation v/√steps. Track touches without retaining the full path. A 64-bit Mersenne Twister and Box–Muller transform generate the normals. The seed is 41000 + 100 times the zero-based date index + steps. Each grid draws 524,288 independent paths. Contracts within each run share paths. Discount at expiry and update means and sample variances online. Pathwise in-out parity checks payoff allocation, while the independent references check values.

The Python benchmark propagates surviving Gaussian mass by Gauss–Legendre integration on each side of the strike within the safe region. The distant log boundary is |m| + 12v + v² in magnitude. Knock-ins use QuantLib vanilla less this discrete knock-out. Doubling the order from 128 to 256 per segment changed values by at most 1.04 × 10⁻¹². Refinement is a stability diagnostic. It does not bound truncation error. Tests include a separate adaptive integration of the conditional vanilla value for a two-date down-and-out call.

## Evidence and limitations

* [Continuous sweep](../evidence/pricing/sweep.csv) compares two vanilla and eight barrier values per case using QuantLib 1.44.1. It crosses five strikes including both barriers with four rate, yield, volatility and expiry combinations. The two paths requested in this sweep only enable the common executable interface. Their sampled values are discarded.
* [Pricing table](../evidence/pricing/prices.csv) reports prices per 100 spot, positive payoff counts, sample standard errors, hit frequencies and signed gaps. The numerical checks fail beyond 1e-9 absolute analytical difference or 1e-8 quadrature refinement, allowing floating-point differences across libraries. The CLI repeats vanilla for each barrier side. The table keeps one copy.
* Intervals use estimate ± 1.96 standard errors. Suppress z-scores and intervals with fewer than 30 positive payoffs or zero standard error. This heuristic does not ensure normality. Three 21-date intervals missed the reference, including up-in puts on 31 December 2019 and 29 December 2023, and the up-in call on 13 June 2022. The 80 outcomes are dependent. The [v0.5 study](convergence.md) adds repeated seeds and a continuous Brownian bridge estimator.

## Reproduction

Build and test as shown in the [README](../README.md#run-the-c-engine). With Python dependencies installed, run the following from the repository root.

```sh
python -B -m research.pricing.benchmark scratch/full/panel.csv
```

Use --paths 8192 for a smoke test. Outputs in scratch/pricing include run.json written last. The published run used GCC 14.2, Release mode and Python 3.12. Platform math libraries may change last digits. The benchmark requires only VIX and df1m at the listed dates. Its recorded hash covers the full panel.

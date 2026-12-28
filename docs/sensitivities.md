# Greeks and stress testing

[Exposure design](#exposure-design) · [Sensitivity validation](#sensitivity-validation) · [Residual exceptions](#residual-exceptions)

[Evidence catalogue](evidence.md) · [References](references.md) · [Reproduction](reproduction.md)

A barrier crossing can move the whole payoff between the two legs. The finite difference therefore mixes a change in the terminal payoff with a change in activation. Inspect support, step size and paired uncertainty before interpreting the sign. The [exception register](../evidence/greeks/closure/register.csv) records two unresolved upper-barrier cases.

## Exposure design

### Which results have been measured?

The [annual contrasts](../evidence/greeks/annual.csv) use all 2,670 priced sessions from the frozen historical archive. Within each year, subtract mean absolute gaps in the order indicated by the column. Matching and daily minus weekly are positive in all eleven years. The 5% minus 10% difference is negative in 2020, 2021 and 2022. These are retrospective patterns. A sign switch under a controlled shock can illustrate a mechanism but cannot establish what caused the historical reversal.

The [design](../evidence/greeks/design.csv) fixes 123 dates before simulation. Within each year sort priced dates by VIX, select the midpoint rank of each tenth and the maximum, add eligible event anchors and deduplicate. Use daily observations for all dates and weekly observations on every sixth sorted date starting at zero plus events (26 dates). Six daily dates receive the larger experiment, the eligible anchors plus any selected global extremes. This stratified stress sample overweights extremes. It cannot estimate unconditional historical frequencies.

The initial pilot covers the two January 2019 dates in this design, 3 and 15 January. The first includes weekly, larger-budget, finer-grid and recalibration controls. The [123-date results and independent controls](sensitivities.md#sensitivity-validation) use the private monthly strike records.

### Contract and estimators

Normalize spot to 100, preserve strike divided by initial spot, and use the original days/365, rate, continuous yield, observation counts, strike IV and point-fit parameters. The cash strike and barriers remain fixed when spot moves, except for the moving-barrier comparison. Observe immediately and at equal times including expiry. Touch counts. A shock to 95 immediately activates a down-and-in at 95 and extinguishes its out leg. This assumes a live instrument before the shock.

The C++ engine evaluates linear combinations of discounted path payoffs before computing sample means and standard errors. Each node in a model starts with the same seed. Aligned QE-M consumes a normal and a uniform for the variance transition regardless of branch, followed by the independent return normal. This preserves the original pricing engine's random sequence outside the new mode. BS uses exact lognormal transitions at observation times. Different seeds separate models, schedules and runs. Price differences across models combine SEs in quadrature. The normal 95% half-width is withheld when fewer than 30 paths have any positive node payoff in the stencil or estimated error is zero. This support criterion does not count barrier switches. Rare switches and heavy tails can still cause undercoverage.

| Output | Perturbation and units |
|---|---|
| delta, gamma | Symmetric first and second differences per normalized spot point, half-width 0.5 |
| moving | Delta with barrier scaled by shocked spot divided by 100 |
| barrier | Move the absolute level up and down by 0.5 on either side |
| vega, volga | First and second derivatives per decimal volatility, half-width 0.005. BS shifts flat IV, Heston shifts initial standard deviation only |
| vanna | Four corners in spot and volatility with the same widths |
| rate | Interest-rate Rho per decimal rate at fixed yield, half-width 50 bp |
| theta_day | Negative maturity derivative per calendar day using ±0.5 day, fixed observation count rescaled over remaining time |
| initial, theta, kappa, xi | Heston partial derivatives per parameter unit, symmetric 2% relative step. Theta here denotes long-run variance |
| rho | Spot-variance correlation derivative, step 0.01 or half the distance to the nearest bound |

Deep runs use half, standard and double widths for the first seven rows. These are finite-bump measurements. A discontinuous payoff can produce a noisy small-bump Gamma and biased large-bump Gamma. No automatic extrapolation or sign decision is applied.

### Stress and exposure

Stress values are shocked minus base prices. Spot moves by ±1, 3 and 5 points, volatility by ±1, 2 and 5 volatility points, rates by ±25, 50 and 100 bp, yield by ±25 and 50 bp and the barrier by ±1 and 2 points. Heston variance parameters, mean reversion and vol of vol move individually by ±10% and 25%. Correlation moves by ±0.05 and 0.10. Skip nonpositive volatility or correlations outside the open unit interval in absolute value. The skipped table records the affected model and schedule.

Joint shocks move spot by ±5 and volatility by ∓3 points. The skew stress takes spot to 95, raises initial volatility by five points, increases vol of vol by 25% and moves correlation halfway toward −1. The reversion scenario doubles kappa. These are illustrative scenarios. USD changes multiply normalized price changes by 100,000 for a $10 million spot-normalized exposure. Neither executable quotes nor hedging P&L are available.

For each common shock, reconstruct the signed model gap by adding the paired model change to the base gap before taking magnitudes. The reversal table compares mean magnitudes across eight legs at 5% and 10%. Flip is descriptive and carries no significance test.

### Checks and adverse results

Full base runs use 8,192 paths. Repeat and fine use 65,536 independent paths each with the original and doubled Heston integration grids at unchanged monitoring times. BS repeats use the same observation grid. The pilot uses 2,048 and 8,192. Grid flags mark unavailable intervals or a movement larger than the combined sampling half-width. The [pilot](../evidence/greeks/grid.csv) flags 59 of 792 Heston rows and 70 of 672 BS rows. Passing this check does not bound residual bias.

For 5% barriers compare identical BS stencils with discrete density quadrature (128 and 192 nodes per segment), using QuantLib vanilla values. For Heston, sum in and out sensitivities and compare with Fourier vanilla stencils at orders 768 and 1024. The sum of marginal SEs bounds the sampling SE of the sum. The Heston check cannot detect errors that merely redistribute value between legs. Inspect refinement and error separately. The control table includes correlated rows and duplicate vanilla checks by direction.

A 3 January 2019 down-and-out put Delta of −0.011357 differed from the quadrature value +0.016494 by −3.77 estimated SEs. The [post-selection repeat](../evidence/greeks/delta.csv) pools 16 new streams of 16,384 paths using seeds 58000000–58000015. Delta was +0.016570 with pooled SE 0.001429. Keep the original miss. The follow-up is conditional on selecting the discrepancy.

For surface risk invert eligible OTM mids. Retain the common subset with finite IV above 1%, preserve the held-out split and carry, shift IV by −1, 0 and +1 point, reconstruct mids and independently refit the point objective with three starts. Compare the two-sided derivative against initial-volatility Vega around the zero-shift refit on common paths. This is a parallel quote scenario without a guarantee of static arbitrage freedom. For the 5% down-and-in put the difference was 2.08246 ± 0.38294 per unit volatility (95% simulation interval). This excludes estimation uncertainty in fitted parameters.

### Reproduction

Use the Release build and pinned environment from the README. Keep the existing monthly checkpoints under scratch/repricing/months and scratch/repricing-pilot/months. New runs use independent directories and resume completed jobs after checking source and binary fingerprints.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.risk.risk_design scratch/full/panel.csv scratch
python -B -m research.risk.historical_risk --pilot
python -B -m research.risk.surface_risk scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.risk.delta_review
python -B -m research.risk.risk_exhibits
python -B -m research.risk.historical_risk --workers 2
python -B -m research.risk.surface_risk scratch/full/panel.csv --options "$archive"
```

The design rebuild writes scratch/design55. The runner consumes the committed design. Pilot exhibits go to scratch/exhibits55. The two full commands generate scratch/greeks.zip and scratch/surface.zip. Keep the raw option files and private checkpoints local.

## Sensitivity validation

The [archive record](../evidence/greeks/review/run.json) identifies 390,864 estimates across 161 jobs on 123 stratified dates. The [original protocol](sensitivities.md#exposure-design) defines the sample, units and risk factors. Full historical controls and follow-up pilot experiments have different populations.

### Historical findings

* [Daily Delta](../evidence/greeks/review/delta.csv) differed most for up-and-out calls, averaging 0.14912 in absolute terms over 369 contract dates and distances. The difference measures model disagreement. Neither model supplies a market hedge benchmark.
* [Rankings](../evidence/greeks/review/ranking.csv) reversed on 35 of 123 daily dates under a five-point volatility increase. The corresponding decrease had 122 eligible dates. Frequencies are conditional on selection and admissibility.
* [Quadrature](../evidence/greeks/review/coverage.csv) fell outside 264 of 4,032 nominal Black–Scholes intervals. [28 errors](../evidence/greeks/review/exceptions.csv) exceeded three estimated standard errors, including nine rate and seven time sensitivities. The 25 bp down-in call on 24 August 2015 returned 0.81844 versus 0.29417. Quadrature moved by less than 2e-12 on refinement. This rules out a large observed refinement effect but leaves the Monte Carlo discrepancy open. Legs, bumps and contracts share paths. Counting misses as independent Bernoulli trials would exaggerate precision.
* [Repeat and fine grids](../evidence/greeks/review/stability.csv) flag 217 of 4,032 BS and 309 of 4,752 Heston estimates. At the middle bump the Heston sign changed on 37 Gamma, 24 Vanna and 69 Volga comparisons out of 144 each. Larger bumps often reduced dispersion while changing the finite difference being estimated. A stable near-zero sign has limited economic meaning. Heston changes both seed and time step. BS changes only seed.
* [Surface Vega](../evidence/greeks/review/surface.csv) differed from frozen initial-volatility Vega outside the paired sampling interval in 97 of 141 reportable comparisons. Three lacked intervals. Opposite signs occurred on two down-and-out puts. On 16 March 2020 the difference of −0.0702 was inside ±0.0922. On 8 June 2020 the difference of −1.1558 exceeded ±0.3084. This tests the difference only. Three of 18 [fits](../evidence/greeks/review/fits.csv) touched bounds on other dates. Sampling intervals exclude calibration uncertainty.

### Replay design

Use the six deep dates and unchanged point fits. Reproduce each selected BS estimate from its original seed before pooling four independent blocks of 65,536 paths. Extend absolute ratios above five to sixteen blocks, retaining the nested four-block result. Report the standard deviation of block means divided by the square root of block count alongside the quadrature sum of block SEs divided by block count. Four blocks provide limited information about dispersion. Selection after looking at errors precludes an unconditional coverage interpretation.

For each path write the stencil as a sum of weighted discounted vanilla payoffs times leg indicators. The smooth component uses the mean indicator across stencil nodes. The remainder measures the contribution from changing activation. This symmetric accounting is exact for the finite stencil and is not a unique economic attribution. Count changed barrier states, nonzero switching contributions, strike crossings and nonzero path estimates separately. Largest share uses absolute contributions. Skew and excess use raw population moments and return zero for degenerate variance. Inspect these diagnostics when ordinary positive support masks rare switches.

For Heston, compare the four 5% knockouts at spot 99.5, 100 and 100.5 with fixed cash terms. Douglas ADI uses 12 then 24 cells to the barrier, twice as many variance levels and three then six steps per observation. Cubic interpolation in log spot changes only the initial state. Compare fine-grid Monte Carlo to the second mesh and repeat with a fresh 131,072 paths. Neither the mesh change nor the sampling interval bounds domain truncation or residual discretization bias.

* **Unresolved** means missing precision, mesh change above the new sampling half-width or absolute discrepancy exceeding that width plus mesh change. BS uses the pooled interval against discrete quadrature.
* **Sampling-sensitive** retains original BS exceptions now within interval and Heston agreements with an earlier flag or fewer than 30 paid switches. This is a screening label. It does not establish the cause.
* **Consistent** identifies remaining Heston agreements under the tested settings. Extrapolation to other bumps or dates needs fresh controls.

The [January pilot](../evidence/greeks/review/pilot_replication.csv) reconciled five selected BS errors. The [PDE comparison](../evidence/greeks/review/pilot_mesh.csv) retained one sampling-sensitive down-and-out put Gamma. Its 131,072-path value −0.00987 with SE 0.00648 agrees with −0.00517 and leaves the sign uncertain. The [pilot surface](../evidence/greeks/review/surface.csv) had no opposite signs. Each width uses the same quotes with invertible IV above 2%, shared paths and a fresh zero-bump calibration. Widths of 0.5, 1 and 2 volatility points test sensitivity to nonlinear refits. The historical one-point run used a 1% eligibility floor. Compare exclusions before interpreting changes.

### Reproduce

Keep the original archives and monthly checkpoints. Build the Release binaries first. The first command writes summaries to scratch/greek-review. The next two write scratch/replay55.zip and scratch/review-surface.zip. Append --pilot to each of the last two for the January experiment. The full six-date replay requires the private strike records and chains. The [six-date results and follow-up design](sensitivities.md#residual-exceptions) retain the original exceptions.

```bash
python -B -m research.risk.greek_review scratch
python -B -m research.risk.greek_replay
python -B -m research.risk.surface_risk scratch/full/panel.csv --options "$HOME/GitHub/local-vol-spx/scratch/data/raw" --review
```

## Residual exceptions

### What was observed

The [original investigation](sensitivities.md#sensitivity-validation) selected 28 BS misses. The [Mac replication](../evidence/greeks/residual/replication.csv) leaves two outside nominal sampling intervals at 262,144 paths. These are complementary down-put barrier sensitivities on 8 June 2020, with equal and opposite errors of 2.16 estimated standard errors. All seven extended checks agreed at 1,048,576 paths. Those seven excluded the put pair.

The [Heston replay](../evidence/greeks/residual/mesh.csv) found 36 consistent, six sampling-sensitive and six unresolved comparisons. All six unresolved legs have upper barriers. Four Delta checks showed excessive mesh movement. March 2020 up-out put Delta and June 2020 up-out call Gamma exceeded the combined allowance. Selection on past discrepancies prevents interpreting subsequent agreement as unconditional coverage.

[Surface comparisons](../evidence/greeks/review/surface.csv) put 338 of 425 reportable differences outside their paired intervals. The sole opposite sign came from a half-point bump on 16 March 2020 and the difference interval included zero. The [fit records](../evidence/greeks/residual/fits.csv) include nine boundary hits across two dates, counting repeated central fits. Bumps share paths and quotes.

### Targeted experiment

Keep the original monthly checkpoints and build in Release mode. Run at the repository root.

```bash
python -B -m research.risk.residual
python -B -m research.risk.surface_risk scratch/full/panel.csv --options "$HOME/GitHub/local-vol-spx/scratch/data/raw" --expanded
```

The outputs are scratch/residual.zip and scratch/expanded-review-surface.zip. Append --pilot to either command for 3 January 2019. Pilot budgets are smaller and the calibration baseline is interior. The pilot exercises the workflow only. Full follow-up results require the private checkpoints.

* Replay the one-point barrier stencil with 16 fresh blocks of 65,536 paths. Retain 4, 8 and 16 block prefixes and both legs. Compare pooled SE and empirical dispersion to the original quadrature reference. Prefixes overlap. Report the last budget even if an earlier interval covers.
* For each of the five selected Heston dates retain all eight 5% knockout Delta and Gamma comparisons. The PDE anchor uses 36 spot cells to the barrier, 72 variance intervals and 12 time steps per observation. Change one input per comparison to 24 cells, 48 intervals, six steps, 1.25 times log domain width or 1.5 times variance cap. Report maximum absolute movement as a diagnostic. Changing the cap also changes local variance resolution.
* Trial 0 uses 65,536 paths and twice the original steps. Trials 1–3 use 262,144 paths at twice, once and four times the original steps respectively. All use independent streams and unchanged observation dates. Compare trials 0, 2 and 3 separately with trial 1 using combined nominal sampling half-widths. Time flags can reflect noise. The main contrast uses trial 3 against the anchor at a half-point bump. Quarter-point and one-point bumps measure stencil sensitivity.
* Screen first for missing intervals or fewer than 30 paid switches in trial 3. Then flag excessive PDE movement, fine time movement, residual discrepancy above movement plus sampling half-width, path-budget disagreement and finally PDE bump span above that same allowance. Inspect all columns alongside the first applicable decision. These thresholds are diagnostic and do not bound numerical bias.
* For 24 August 2015 and 5 February 2018 refit with upper mean reversion limits of 15 and 30. Hold quotes, starts, shocks and random numbers fixed. The bound_shift table reports expanded minus original surface Vega and its paired SE. Compare fit boundaries and held-out errors before attributing changes to constraints. Optimisation may move even with an interior solution. Expanding the limit is a sensitivity test, not automatic adoption of a new calibration.

### QuantLib iteration limit

If adaptive Heston repricing reaches its iteration limit, repeat the entire fit's quote panel at fixed parameters with QuantLib OptimalCV and exp-sinh tolerances of 1e-9 and 1e-11. Reject nonfinite changes or movement above 0.0001 index points. The original 0.001 point C++ agreement and refinement limits still apply. Other runtime errors propagate. In the expanded archive, fits.csv and baseline.csv record reference_method and reference_refinement for each cap. Blank refinement means the primary adaptive method succeeded.

### Final Mac evidence

The [last BS pair](../evidence/greeks/closure/bs.csv) agreed at all three budgets. The [register](../evidence/greeks/closure/register.csv) keeps original and follow-up estimates and overlapping flags. Of 40 comparisons, 32 were classified consistent, two sampling-sensitive, two time-sensitive, two mesh-sensitive and two unresolved. Four exceeded the combined allowance, including both time flags. One consistent lower Delta carries a coarse-grid flag. Both mesh-sensitive upper Deltas moved most under variance resolution changes. Upper knockout call Gamma on 5 February 2018 and 8 June 2020 remains unresolved. Use caution with hedge magnitudes.

The [expanded fits](../evidence/greeks/closure/limits.csv) removed nine boundary hits. [Paired shifts](../evidence/greeks/closure/shifts.csv) exceeded sampling intervals on 74 of 141 reportable comparisons. Keep the original historical cap. The [January retry](../evidence/greeks/closure/retry.csv) passed the independent check. These findings concern selected stress cases.

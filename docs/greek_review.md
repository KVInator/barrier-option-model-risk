# When can a barrier sensitivity be trusted?

The [archive record](../evidence/greek_review/run.json) identifies 390,864 estimates across 161 jobs on 123 stratified dates. The [original protocol](greeks.md) defines the sample, units and risk factors. Full historical controls and follow-up pilot experiments have different populations.

## Historical findings

* [Daily Delta](../evidence/greek_review/delta.csv) differed most for up-and-out calls, averaging 0.14912 in absolute terms over 369 contract dates and distances. The difference measures model disagreement. Neither model supplies a market hedge benchmark.
* [Rankings](../evidence/greek_review/ranking.csv) reversed on 35 of 123 daily dates under a five-point volatility increase. The corresponding decrease had 122 eligible dates. Frequencies are conditional on selection and admissibility.
* [Quadrature](../evidence/greek_review/coverage.csv) fell outside 264 of 4,032 nominal Black–Scholes intervals. [28 errors](../evidence/greek_review/exceptions.csv) exceeded three estimated standard errors, including nine rate and seven time sensitivities. The 25 bp down-in call on 24 August 2015 returned 0.81844 versus 0.29417. Quadrature moved by less than 2e-12 on refinement. This rules out a large observed refinement effect but leaves the Monte Carlo discrepancy open. Legs, bumps and contracts share paths. Counting misses as independent Bernoulli trials would exaggerate precision.
* [Repeat and fine grids](../evidence/greek_review/stability.csv) flag 217 of 4,032 BS and 309 of 4,752 Heston estimates. At the middle bump the Heston sign changed on 37 Gamma, 24 Vanna and 69 Volga comparisons out of 144 each. Larger bumps often reduced dispersion while changing the finite difference being estimated. A stable near-zero sign has limited economic meaning. Heston changes both seed and time step. BS changes only seed.
* [Surface Vega](../evidence/greek_review/surface.csv) differed from frozen initial-volatility Vega outside the paired sampling interval in 97 of 141 reportable comparisons. Three lacked intervals. Opposite signs occurred on two down-and-out puts. On 16 March 2020 the difference of −0.0702 was inside ±0.0922. On 8 June 2020 the difference of −1.1558 exceeded ±0.3084. This tests the difference only. Three of 18 [fits](../evidence/greek_review/fits.csv) touched bounds on other dates. Sampling intervals exclude calibration uncertainty.

## Replay design

Use the six deep dates and unchanged point fits. Reproduce each selected BS estimate from its original seed before pooling four independent blocks of 65,536 paths. Extend absolute ratios above five to sixteen blocks, retaining the nested four-block result. Report the standard deviation of block means divided by the square root of block count alongside the quadrature sum of block SEs divided by block count. Four blocks provide limited information about dispersion. Selection after looking at errors precludes an unconditional coverage interpretation.

For each path write the stencil as a sum of weighted discounted vanilla payoffs times leg indicators. The smooth component uses the mean indicator across stencil nodes. The remainder measures the contribution from changing activation. This symmetric accounting is exact for the finite stencil and is not a unique economic attribution. Count changed barrier states, nonzero switching contributions, strike crossings and nonzero path estimates separately. Largest share uses absolute contributions. Skew and excess use raw population moments and return zero for degenerate variance. Inspect these diagnostics when ordinary positive support masks rare switches.

For Heston, compare the four 5% knockouts at spot 99.5, 100 and 100.5 with fixed cash terms. Douglas ADI uses 12 then 24 cells to the barrier, twice as many variance levels and three then six steps per observation. Cubic interpolation in log spot changes only the initial state. Compare fine-grid Monte Carlo to the second mesh and repeat with a fresh 131,072 paths. Neither the mesh change nor the sampling interval bounds domain truncation or residual discretization bias.

* **Unresolved** means missing precision, mesh change above the new sampling half-width or absolute discrepancy exceeding that width plus mesh change. BS uses the pooled interval against discrete quadrature.
* **Sampling-sensitive** retains original BS exceptions now within interval and Heston agreements with an earlier flag or fewer than 30 paid switches. This is a screening label. It does not establish the cause.
* **Consistent** identifies remaining Heston agreements under the tested settings. Extrapolation to other bumps or dates needs fresh controls.

The [January pilot](../evidence/greek_review/pilot_replication.csv) reconciled five selected BS errors. The [PDE comparison](../evidence/greek_review/pilot_mesh.csv) retained one sampling-sensitive down-and-out put Gamma. Its 131,072-path value −0.00987 with SE 0.00648 agrees with −0.00517 and leaves the sign uncertain. The [pilot surface](../evidence/greek_review/pilot_surface.csv) had no opposite signs. Each width uses the same quotes with invertible IV above 2%, shared paths and a fresh zero-bump calibration. Widths of 0.5, 1 and 2 volatility points test sensitivity to nonlinear refits. The historical one-point run used a 1% eligibility floor. Compare exclusions before interpreting changes.

## Reproduce

Keep the original archives and monthly checkpoints. Build the Release binaries first. The first command writes summaries to scratch/greek-review. The next two write scratch/replay55.zip and scratch/review-surface.zip. Append --pilot to each of the last two for the January experiment. The full six-date replay requires the private strike records and chains. The [six-date results and follow-up design](residual.md) retain the original exceptions.

```bash
python -B -m research.risk.greek_review scratch
python -B -m research.risk.greek_replay
python -B -m research.risk.surface_risk scratch/full/panel.csv --options "$HOME/GitHub/local-vol-spx/scratch/data/raw" --review
```

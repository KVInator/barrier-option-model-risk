# Residual Greek exceptions

## What was observed

The [original investigation](greek_review.md) selected 28 BS misses. The [Mac replication](../evidence/residual/replication.csv) leaves two outside nominal sampling intervals at 262,144 paths. These are complementary down-put barrier sensitivities on 8 June 2020, with equal and opposite errors of 2.16 estimated standard errors. All seven extended checks agreed at 1,048,576 paths. Those seven excluded the put pair.

The [Heston replay](../evidence/residual/mesh.csv) found 36 consistent, six sampling-sensitive and six unresolved comparisons. All six unresolved legs have upper barriers. Four Delta checks showed excessive mesh movement. March 2020 up-out put Delta and June 2020 up-out call Gamma exceeded the combined allowance. Selection on past discrepancies prevents interpreting subsequent agreement as unconditional coverage.

[Surface comparisons](../evidence/residual/checks.csv) put 338 of 425 reportable differences outside their paired intervals. The sole opposite sign came from a half-point bump on 16 March 2020 and the difference interval included zero. The [fit records](../evidence/residual/fits.csv) include nine boundary hits across two dates, counting repeated central fits. Bumps share paths and quotes.

## Targeted experiment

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

## QuantLib iteration limit

If adaptive Heston repricing reaches its iteration limit, repeat the entire fit's quote panel at fixed parameters with QuantLib OptimalCV and exp-sinh tolerances of 1e-9 and 1e-11. Reject nonfinite changes or movement above 0.0001 index points. The original 0.001 point C++ agreement and refinement limits still apply. Other runtime errors propagate. In the expanded archive, fits.csv and baseline.csv record reference_method and reference_refinement for each cap. Blank refinement means the primary adaptive method succeeded.

## Final Mac evidence

The [last BS pair](../evidence/closure/bs.csv) agreed at all three budgets. The [register](../evidence/closure/register.csv) keeps original and follow-up estimates and overlapping flags. Of 40 comparisons, 32 were classified consistent, two sampling-sensitive, two time-sensitive, two mesh-sensitive and two unresolved. Four exceeded the combined allowance, including both time flags. One consistent lower Delta carries a coarse-grid flag. Both mesh-sensitive upper Deltas moved most under variance resolution changes. Upper knockout call Gamma on 5 February 2018 and 8 June 2020 remains unresolved. Use caution with hedge magnitudes.

The [expanded fits](../evidence/closure/limits.csv) removed nine boundary hits. [Paired shifts](../evidence/closure/shifts.csv) exceeded sampling intervals on 74 of 141 reportable comparisons. Keep the original historical cap. The [January retry](../evidence/closure/retry.csv) passed the independent check. These findings concern selected stress cases.

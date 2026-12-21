# What changed between calibrations?

## Reconcile populations before comparing prices

The Mac release archive from 55b0459 contains 2,768 sessions. The ledger reconciles 53 input exclusions, 45 dates without eligible central maturity and 2,670 priced dates. Two objectives on 2,715 dates give 5,430 standard comparisons. Two additional point fits change the correlation bound on 19 December 2022. They count towards 5,432 attempts only.

Of the standard comparisons, 5,424 passed directly. The six alternative references match the original failed keys. All used exp-sinh at 1e-11, with maximum reference refinement 1.65e-10, independent gap 9.06e-9 or less, and zero measured barrier movement on the original screen. The previous 55 near-threshold flags remain in the historical review. This audit checks archived diagnostics and keys. Repeating all calibrations requires all 132 private files.

## A reproducible discrepancy

All 80 pilot fits match the corresponding Mac history on five parameters, quote counts, held-out MAE, RMSE and containment. Against the older Linux pilot, 24 passed and 56 exceeded the existing tolerances (relative 1e-5, absolute 1e-7, exact counts). Kappa exceeded tolerance 56 times, theta 26 and xi 14. Selected starts changed 53 times. Maximum absolute cost movement was below 7.49e-7. Maximum held-out MAE and RMSE movements were 0.0000162 and 0.0000371 points, rounded up. Counts and containment were unchanged. Both sets of independent checks verified all 56. Code fingerprints and platform differ. The comparison cannot isolate compiler, optimiser or source effects.

The release runner keeps every original flag. REPRODUCED WITH DRIFT requires the complete archived alternative on the compared fields, the same challenge keys, independent verification, held-out MAE and RMSE changes within 0.001 and reproduction of each seed-981 screen within 1e-9 point. This last bound checks repeatability of recorded outputs. It does not establish economic equivalence. Unrecognised drift stops the run for review.

## Local identification

For original parameters p, perturb each coordinate by h times its absolute value. Differentiate training residuals by central differences in these relative coordinates. Weight by inverse quoted width floored at 0.5 for the spread objective, or unity for points. Halving h from 1e-5 changes condition numbers by less than 1e-6 in relative terms. The median condition numbers were 63.63 for flagged and 63.11 for unflagged fits. The weakest right singular vector accounts for a median 99.46% of squared relative movement among flagged fits versus 82.75% elsewhere. This local, coordinate-dependent diagnostic does not establish global uniqueness.

Expected average variance over T years equals theta plus (v0 minus theta) times (1 minus exp(-kappa T)) divided by kappa T. Across all 80 fits the maximum absolute changes at 30, 90 and 365 days were below 1.35e-7, 1.98e-7 and 7.94e-7 variance units respectively.

## Paired barrier study

Spot and strike 100, zero dividends, the date's one-month rate held flat, 30/365 years, barriers at 95 and 105. Each fit pair shares fixed random draws per QE-M step even when variance branches differ. Compare Mac minus Linux discounted cash flows on each path, using 84 steps and 1, 7 or 21 equally spaced observations including maturity. Each schedule includes calls and puts, both directions and both legs. The 60-day stress doubles the steps and uses 1, 14 or 42 observations and barriers at 98 and 102.

| Design | Fits | Paths per seed | Largest absolute change per 100 |
|---|---:|---:|---:|
| Original seed 981 screen | 56 | 16,384 | 0.00288685 |
| Aligned seed 982 | 56 | 16,384 | 0.00031165 |
| Aligned seed 982 | 56 | 65,536 | 0.00018103 |
| Escalated seeds 982 and 1982 | 7 | 262,144 | 0.00008152 |
| 60-day stress, seed 982 | 7 | 65,536 | 0.00012407 |

Escalate if either original or aligned 65,536-path screen exceeds 0.001. Only the seven original cases qualified. Changing seed and draw alignment together prevents attributing the differences solely to alignment. Budgets within each stream are nested. Peaks are selected across legs and schedules. Their 1.96 SE half-widths use the sample variance of paired differences divided by path count, and require at least 30 positive payoffs in both models and nonzero SE. These are nominal individual diagnostics, without simultaneous coverage. Among escalated peak legs at most four paths changed hit status per run. Rare switches can dominate uncertainty even when payoffs are frequent. No equivalence, general hedge stability or historical repricing claim follows.

## Reproduce after building

Run from the repository root. The first command needs only committed inputs. The second needs the audited panel and two pilot months. The third checks the original local release ZIP. Outputs go under scratch/stability. Compare peaks.csv, geometry.csv and audit.json with [the frozen results](../evidence/stability). legs.csv contains 3,696 individual comparisons including nested budgets.

```sh
python -B -m research.stability
python -B -m research.identification scratch/public/panel.csv --options "$archive"
python -B -m research.release_audit scratch/v0981-results.zip
```

The pilot.csv reference retains Mac fit summaries, rates and the original screen magnitudes for flagged cases. Blank prior values identify unscreened fits. No raw chains are distributed.

### CSV precision in the release check

The archived pilot and history use the same round-trip CSV reader and must still agree exactly on the compared fields. The committed Mac pilot was re-serialized from a different decimal parser. On the same ZIP, switching readers changed 256 numeric entries by at most 7.10e-15 relative. Only the comparison to that derived snapshot allows 1e-14 relative plus 1e-16 absolute for finite continuous fields. Keys and quote counts remain exact. Both release paths use this check. The historical calibration tolerances are unchanged.

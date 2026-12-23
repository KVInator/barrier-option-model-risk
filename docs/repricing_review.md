# Historical repricing review

## Coverage and identities

The [ledger](../evidence/price_review/ledger.csv) covers all 2,768 exchange sessions in 2013–2023. Screening removed 24 dates without screened pairs, 21 without an eligible expiry and eight without three distinct maturities. The verified alternative point fit for 15 August 2023 remains identifiable. Of 2,715 calibration dates, 2,670 supplied every one of the 48 central legs. All 45 [exceptions](../evidence/price_review/excluded.csv) reported no eligible central contract, including 26 in December. This clustering limits interpretation of calendar effects. The original exception log does not distinguish maturity from strike failures.

The [archive record](../evidence/price_review/run.json) identifies both Mac exports. All 4,320 normalized pilot rows match exactly. Across 287,376 historical rows, the review checks key uniqueness, in/out membership, interval availability, normalized differences and the signed decomposition. Matched in/out gaps sum to the simulated vanilla residual. The original engine reported zero pathwise parity error. The exports cannot independently replay individual paths.

Across the [128,160 primary valuations](../evidence/price_review/core.csv), mean absolute gaps were 0.16642 against market IV and 0.15900 after matching one vanilla, per 100 spot. For daily 5% barriers the corresponding figures were 0.20184 and 0.19598. Absolute components need not add. These descriptive means include sparse outcomes and sampling noise. They cannot identify mispricing against traded barriers. [Annual](../evidence/price_review/years.csv) and [leg](../evidence/price_review/legs.csv) tables use daily 5% barriers only.

## Reference fit correction

The old [primary comparison](../evidence/price_review/primary_relative.csv) measures every change from the point fit. For a spread refit that includes changing the calibration objective. The [parent comparison](../evidence/price_review/alternatives.csv) pairs each perturbed fit with its unperturbed objective on identical contract keys. The direct spread versus points comparison stays intact. A missing parent fails the calculation. The audit accounts for 335 of 344 verified refits priced and [nine on five excluded dates](../evidence/price_review/missing_refits.csv). Four additional unverified fits remain outside this denominator.

| Daily mean absolute change per 100 | Primary | Own parent |
|---|---:|---:|
| Fast start | 0.022130 | 0.003984 |
| Slow start | 0.018002 | 0.000039 |

The [largest parent change](../evidence/price_review/largest.csv) occurred on 2 September 2020. The point fit had κ of 0.821 and ρ of −0.98. A fast start reached κ of 15 and ρ of −0.823. The daily 5% up-and-in call moved by 0.81926, or 0.53766 after vanilla matching. The [refit](../evidence/population/refits.csv) increased training cost by 491.64 while reducing held-out MAE by 0.843 index points. Keep the training choice fixed. Shared random seeds offer no paired standard error in this export.

## Numerical uncertainty

In the [20 daily knockout controls](../evidence/price_review/mesh.csv), the largest absolute Monte Carlo minus PDE discrepancy was 1.54444 simulation standard errors. Four mesh changes exceeded one simulation standard error. Mesh movement measures refinement sensitivity and cannot certify a bound. These five snapshots do not validate every historical contract.

The [sampling table](../evidence/price_review/sampling.csv) counts 16,873 primary rows with fewer than 30 positive payoffs. Of 6,553 with no positive payoffs, 6,000 were at 10% distance. None of the core rows was flagged structurally zero. Intervals containing zero are counted only among reported intervals. A suppressed interval conveys no evidence of agreement.

For each selected date and schedule, rerun the original grid and fixed point parameters with eight separate 16,384-path streams. Average each leg and combine stream standard errors by root sum of squares divided by eight. Withhold 95% half-widths below 30 pooled positives or with zero sample error. Uplift is the mean absolute stream gap minus the absolute pooled gap for the same comparator. Convexity makes this nonnegative up to rounding. It measures finite-budget sensitivity and cannot estimate bias against an exact Heston price on its own.

The [pilot](../evidence/price_review/pilot.csv) uses 2 January and 1 February 2019. Two zero legs stayed zero, four of nine sparse positive legs stayed sparse and all 85 regular legs exceeded the threshold. The historical follow-up selects four dates each from dates with a zero, dates with a sparse positive and remaining dates, first daily then weekly, without replacement. Each group takes the middle element of each of four chronological partitions. Both schedules run on all 24 dates, giving 1,152 legs. This targeted selection depends on the original payoffs and cannot estimate population frequencies.

## Reproduce from the original exports

Keep the original ZIPs and private monthly checkpoints in place. A new historical run replaces the archives and changes their hashes. The first command below reads the existing exports and writes scratch/price_review. The follow-up requires the exact Mac archive fingerprints, panel, monthly checkpoints and Release heston binary. The full command also inspects the relevant checksum-verified OptionsDX months. It records the nearest maturity, its minimum relative strike distance and how many expiries meet both windows. The original nearest-expiry rule stays fixed even if another expiry qualifies.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.validation.reconcile_prices scratch/repricing.zip scratch/repricing-pilot.zip
python -B -m research.validation.payoff_review scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.validation.payoff_review scratch/full/panel.csv --options "$archive" --workers 2
```

Inspect scratch/payoff-pilot.zip and scratch/payoff.zip for selection traces, stream estimates, contract summaries and run metadata. The [completed attribution study](attribution.md) reconciles all 45 exclusions and the 24-date run.

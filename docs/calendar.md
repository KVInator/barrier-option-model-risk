# Calendar reconciliation

Across 87 selected SPX dates, actual close dates narrowed the mean 5% downside Heston minus Black–Scholes hit probability gap from +4.802 to +4.729 percentage points. The upper gap narrowed from −5.309 to −5.243 points. These are paired monitoring effects on simulated pricing probabilities. They do not measure traded option mispricing.

## Which comparisons survive?

The [design](assessment.md#paired-calendar-experiment) takes the first eligible date per quarter in each observation-count class. One of 88 selected dates had no expiry session. The [pilot](../evidence/calendar/pilot.csv) and [historical run](../evidence/calendar/historical.csv) share two dates and reproduce all twelve common records. The combined evidence must not count these twice. Each row carries a 16,384-path historical baseline and a separate 32,768-path calendar simulation. The reader accepts the old paths column as baseline_paths and reads calendar_paths from the manifest.

| Barrier | Fine change in gap, pp | Four-quarter 95% interval, pp | Without 2020, pp |
|---|---:|---:|---:|
| Down | −0.0730 | [−0.1003, −0.0447] | −0.0635 |
| Up | +0.0660 | [+0.0395, +0.0925] | +0.0686 |

Each [change](../evidence/calendar/gaps.csv) compares actual with uniform dates on the same simulated paths within each model. Separate streams across models allow addition of paired simulation variances. For historical uncertainty, resample one or four consecutive quarters circularly until reaching 44 quarters. Divide the sampled sum by its sampled date count. Report percentile intervals from 20,000 draws with seed 808 reset for each comparison. Dates are equally weighted. This conditions on the stratification and fitted models. The historical results do not justify a constant correction to other contracts.

Eight Heston subdivisions per union interval produced no sign changes across 174 comparisons. Four subdivisions produced [two reversals](../evidence/calendar/reversals.csv), on 4 January 2023 down and 6 January 2023 up. Their actual gaps were −0.061 and +0.067 pp against respective simulation SEs of 0.368 and 0.368 pp. The signs are weakly determined. Changing subdivisions also changes seeds. The [refinement differences](../evidence/calendar/refinement.csv) in mean calendar shift were +0.0102 and −0.0095 pp respectively.

## Timing and stress

[Count groups](../evidence/calendar/counts.csv) contain 12 dates with one fewer observation, 44 equal, 27 with one more and four with two more. With equal counts the lower Heston shift averaged −0.221 pp. With one more it averaged −0.174 pp. Moving observations breaks nesting, so counts alone cannot order touch probabilities. Group comparisons also reflect different dates.

In the [fine downside Heston experiment](../evidence/calendar/effects.csv), 2.324% of paths switched hit status on average, versus a net decline of 0.222 pp. For paired indicator difference D, the fraction switching is the sample average of D squared. Recover it as mean(D) squared plus (n−1) times the squared paired SE. The audit checks that both directions yield feasible integer counts. The [largest shifts](../evidence/calendar/stress.csv) include −1.010 pp on 3 April 2020 for Heston down. Ranking by absolute shift is descriptive.

## Exceptions and replay

The [four valuation dates](../evidence/calendar/exceptions.csv) imply 5 December 2018 twice and Sundays 5 and 12 May 2019. Only the 5 April 2019 origin entered the quarterly selection. Preserve all original observations. Excluding four from the 2,649-date comparison [moves each mean gap](../evidence/calendar/sensitivity.csv) by less than 0.002 pp. The previous session is recorded for diagnosis only. The [vendor trace](../evidence/calendar/vendor.csv) found all 453 expiry rows consistent with New York timestamps and rounded DTE, with one selected strike per origin. [Cboe’s closure notice](https://cdn.cboe.com/resources/schedule_update/2018/Cboe-to-Observe-National-Day-of-Mourning-on-Wednesday-December-5-2018.pdf) moved Wednesday weekly PM index settlement calculations to Tuesday 4 December. The archive cannot resolve the specific series or either Sunday settlement. Field agreement alone cannot establish contractual settlement.

On 2 October 2017, the uniform BS downside simulation produced 139 hits in 32,768 paths against a 0.55708% reference. The original exact two-sided p-value was 0.000943, or about 0.164 after multiplying by 174 BS comparisons. The date was selected after inspection.

The published [replay](../evidence/calendar/replay.csv) uses the original checkpoint after checking carry and volatility against a reconstruction from the archived daily upper and lower 3% probabilities and the recorded 30-day maturity. The 5% observation plays no role in fitting. Order-144 quadrature reproduces all twelve archived references within 1.22 × 10⁻¹³, below the 10⁻⁹ reconstruction guard. This checks consistency with the original integration method. It cannot independently validate market inputs.

The original seed reproduces both hit counts. Four independent streams starting at 97000000 supply 262,144 paths followed by three runs of 1,048,576. Seed −1 denotes the pooled fresh draws only. Their 19,089 hits in 3,407,872 paths give 0.56014% with an exact 95% binomial interval of [0.55225%, 0.56812%]. This supports sampling variation as an explanation. The interval concerns the uniform probability only.

## Reproduce

Use the existing Release build, frozen panel and original probability, calendar and repricing ZIPs in scratch. The archive-only command reads the supplied outputs and runs only the targeted BS replay.

```bash
export OPENBLAS_NUM_THREADS=1
python -B -m research.monitoring.calendar_closure scratch/full/panel.csv
```

For the original-input check use the following command instead. It verifies the two monthly OptionsDX files against the manifest, reads the November 2018 and April 2019 repricing checkpoints, and compares the October 2017 checkpoint carry and IV with the reconstruction within 10⁻⁸ before replaying the original inputs.

```bash
python -B -m research.monitoring.calendar_closure scratch/full/panel.csv \
  --options "$HOME/GitHub/local-vol-spx/scratch/data/raw"
```

Both commands write scratch/calendar-closure.zip. The second includes vendor.csv with aggregate field checks only. Neither updates the original archives. The [published manifest](../evidence/calendar/run.json) distinguishes the archive-only computation from the original-input run.

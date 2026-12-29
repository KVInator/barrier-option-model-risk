# Evidence catalogue

The [validation register](../evidence/validation/challenge/register.csv) connects each research question to an acceptance criterion, outcome, use restriction and source digest. The [manifest](../research/config/evidence.json) covers every published file. Run `python -B -m research.release offline` to check the inventory and numerical identities. See [reproduction](reproduction.md) for the distinction between verification and re-estimation.

## Reading the populations

- The [date ledger](../evidence/model_risk/review/ledger.csv) starts with 2,768 sessions. Of 2,715 requested repricing dates, 45 lacked a qualifying maturity. The remaining 2,670 dates contribute 48 core contracts each, or 128,160 rows.
- The matched probability study has 2,649 dates. Historical hits are realised outcomes. Risk-neutral probabilities enter prices and have a different interpretation from physical forecasts.
- Barrier values in the historical comparison use 100 spot. Vanilla calibration errors use SPX points. Hit frequencies are fractions, so a change of 0.001 equals 0.1 percentage points. Missing conditional payoffs and observed zeros differ.
- Row counts below exclude headers. They include repeated dates, scenarios and dependent estimates. Open a table for its exact field names. The linked chapter defines the experiment and units.

## Shared tables

Select a single `study` before comparing a local run to a published table. Drop that column to recover the original schema. Within each selection the source row order and precision are preserved. Never pool the selections as independent samples.

| Table | Study and rows | Distinction |
|---|---|---|
| [validation/integration.csv](../evidence/validation/integration.csv) | grid 2, holdout 2 | 9,800 grid prices versus 64 withheld quotes per objective |
| [first_passage/calendar/comparison.csv](../evidence/first_passage/calendar/comparison.csv) | pilot 12, historical 12 | Pilot versus historical monitoring |
| [greeks/review/surface.csv](../evidence/greeks/review/surface.csv) | pilot 72, review 144, expanded 432 | Initial pilot, review and additional shocks |
| [model_risk/review/refit_effects.csv](../evidence/model_risk/review/refit_effects.csv) | primary 18, parent 18 | Change relative to primary or parent fit |
| [validation/orders.csv](../evidence/validation/orders.csv) | pilot 32, snapshots 40 | Four pilot dates versus five snapshots |
| [validation/shocks.csv](../evidence/validation/shocks.csv) | pilot 96, snapshots 120 | Four pilot dates versus five snapshots |
| [validation/controls.csv](../evidence/validation/controls.csv) | reference 10, mac 10 | Same ten vectors on two platforms |
| [first_passage/forecast_alignment.csv](../evidence/first_passage/forecast_alignment.csv) | pilot 18, historical 18 | Pilot versus historical schedule alignment |
| [first_passage/forecast_regimes.csv](../evidence/first_passage/forecast_regimes.csv) | pilot 36, historical 48 | Pilot versus historical regime groups |

For example, select the market holdout in the integration check from the repository root.

```python
import pandas as pd

checks = pd.read_csv("evidence/validation/integration.csv")
holdout = checks.loc[checks.study.eq("holdout")].drop(columns="study")
```

## Inventory by research question

The module links identify entry points or consumers. Some tables come from archived runs on other platforms. The [execution map](architecture.md) and chapter commands describe the supporting steps. Each file has a primary role below. A benchmark can also supply a downstream input.

### data

Session and expiry screens, close agreement, implied yield and calendar exclusions. A missing pair differs from a rejected quote.

[Method](data.md) · [data.audit](../research/data/audit.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [diagnostics.json](../evidence/data/diagnostics.json) | — | Provenance and run totals |
| [maturity.csv](../evidence/data/maturity.csv) | 6 | Study results |
| [negative.svg](../evidence/data/negative.svg) | — | Figure |
| [pilot-quality.json](../evidence/data/pilot-quality.json) | — | Provenance and run totals |
| [pilot.json](../evidence/data/pilot.json) | — | Provenance and run totals |
| [summary.json](../evidence/data/summary.json) | — | Provenance and run totals |
| [vix.csv](../evidence/data/vix.csv) | 3 | Study results |
| [year.csv](../evidence/data/year.csv) | 11 | Study results |

</details>

### distributions

Forecast scores by model, window and return definition. Compare paired losses on common dates.

[Method](distributions.md) · [distributions.study](../research/distributions/study.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [descriptive.csv](../evidence/distributions/descriptive.csv) | 12 | Study results |
| [forecasts.svg](../evidence/distributions/forecasts.svg) | — | Figure |
| [paired.csv](../evidence/distributions/paired.csv) | 24 | Study results |
| [qq.svg](../evidence/distributions/qq.svg) | — | Figure |
| [regimes.csv](../evidence/distributions/regimes.csv) | 72 | Study results |
| [run.json](../evidence/distributions/run.json) | — | Provenance and run totals |
| [scores.csv](../evidence/distributions/scores.csv) | 24 | Study results |
| [stability.csv](../evidence/distributions/stability.csv) | 24 | Verification |
| [tails.csv](../evidence/distributions/tails.csv) | 96 | Study results |

</details>

### distributions/finite

Student fits with a 2.01 degrees-of-freedom floor. These reuse the original returns.

[Method](distributions.md) · [distributions.study](../research/distributions/study.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [paired.csv](../evidence/distributions/finite/paired.csv) | 24 | Study results |
| [run.json](../evidence/distributions/finite/run.json) | — | Provenance and run totals |
| [stability.csv](../evidence/distributions/finite/stability.csv) | 24 | Verification |

</details>

### first_passage

Historical touches, terminal events and recovery by horizon and direction. Forecast tables use the separate probability experiment.

[Method](distributions.md) · [distributions.passage](../research/distributions/passage.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [crossings.csv](../evidence/first_passage/crossings.csv) | 40 | Study results |
| [first.csv](../evidence/first_passage/first.csv) | 200 | Study results |
| [fits.csv](../evidence/first_passage/fits.csv) | 12 | Study results |
| [forecast_alignment.csv](../evidence/first_passage/forecast_alignment.csv) | 36 | Study results |
| [forecast_regimes.csv](../evidence/first_passage/forecast_regimes.csv) | 84 | Study results |
| [intervals.csv](../evidence/first_passage/intervals.csv) | 720 | Study results |
| [passage.svg](../evidence/first_passage/passage.svg) | — | Figure |
| [rebased.csv](../evidence/first_passage/rebased.csv) | 14 | Study results |
| [regimes.csv](../evidence/first_passage/regimes.csv) | 120 | Study results |
| [run.json](../evidence/first_passage/run.json) | — | Provenance and run totals |
| [terminal.csv](../evidence/first_passage/terminal.csv) | 120 | Study results |

</details>

### first_passage/calendar

Hit frequencies for uniform and actual closes. Substeps refine evolution between observations. The pooled replay shares its component seeds.

[Method](distributions.md) · [monitoring.calendar_closure](../research/monitoring/calendar_closure.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [comparison.csv](../evidence/first_passage/calendar/comparison.csv) | 24 | Study results |
| [counts.csv](../evidence/first_passage/calendar/counts.csv) | 16 | Study results |
| [effects.csv](../evidence/first_passage/calendar/effects.csv) | 4 | Study results |
| [exceptions.csv](../evidence/first_passage/calendar/exceptions.csv) | 4 | Exceptions and limitations |
| [gaps.csv](../evidence/first_passage/calendar/gaps.csv) | 8 | Study results |
| [refinement.csv](../evidence/first_passage/calendar/refinement.csv) | 2 | Verification |
| [replay.csv](../evidence/first_passage/calendar/replay.csv) | 6 | Verification |
| [reversals.csv](../evidence/first_passage/calendar/reversals.csv) | 4 | Exceptions and limitations |
| [run.json](../evidence/first_passage/calendar/run.json) | — | Provenance and run totals |
| [sensitivity.csv](../evidence/first_passage/calendar/sensitivity.csv) | 2 | Study results |
| [stress.csv](../evidence/first_passage/calendar/stress.csv) | 20 | Study results |
| [vendor.csv](../evidence/first_passage/calendar/vendor.csv) | 4 | Study results |

</details>

### first_passage/public

Rolling physical forecasts by model and barrier. Compare scores using the same outcome and horizon.

[Method](distributions.md) · [monitoring.probabilities](../research/monitoring/probabilities.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [bin.csv](../evidence/first_passage/public/bin.csv) | 333 | Study results |
| [calibration.csv](../evidence/first_passage/public/calibration.csv) | 64 | Study results |
| [fits.csv](../evidence/first_passage/public/fits.csv) | 281 | Study results |
| [intervals.csv](../evidence/first_passage/public/intervals.csv) | 96 | Study results |
| [regime.csv](../evidence/first_passage/public/regime.csv) | 256 | Study results |
| [run.json](../evidence/first_passage/public/run.json) | — | Provenance and run totals |
| [scores.csv](../evidence/first_passage/public/scores.csv) | 1280 | Study results |

</details>

### first_passage/pilot

Forty dates with matched contracts. The ledger counts dates, while payoff cells distinguish rights and legs.

[Method](distributions.md) · [monitoring.probabilities](../research/monitoring/probabilities.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [ledger.csv](../evidence/first_passage/pilot/ledger.csv) | 40 | Population or input |
| [measures.csv](../evidence/first_passage/pilot/measures.csv) | 12 | Study results |
| [payoff.csv](../evidence/first_passage/pilot/payoff.csv) | 48 | Study results |
| [physical_scores.csv](../evidence/first_passage/pilot/physical_scores.csv) | 96 | Study results |
| [run.json](../evidence/first_passage/pilot/run.json) | — | Provenance and run totals |

</details>

### pricing

Black–Scholes prices and errors by contract. Separate analytical continuous values from discrete simulation.

[Method](pricing.md) · [pricing.benchmark](../research/pricing/benchmark.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [monitoring.svg](../evidence/pricing/monitoring.svg) | — | Figure |
| [prices.csv](../evidence/pricing/prices.csv) | 100 | Study results |
| [scenario.json](../evidence/pricing/scenario.json) | 1 | Illustrative contract, override and native simulation tables for the [notebook](../notebooks/barrier_option_model_risk.ipynb) |
| [run.json](../evidence/pricing/run.json) | — | Provenance and run totals |
| [sweep.csv](../evidence/pricing/sweep.csv) | 20 | Verification |

</details>

### pricing/convergence

Seed comparisons by monitoring grid and path budget. Read coverage against the reported interval count.

[Method](pricing.md) · [pricing.convergence](../research/pricing/convergence.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [contracts.csv](../evidence/pricing/convergence/contracts.csv) | 480 | Verification |
| [paired.csv](../evidence/pricing/convergence/paired.csv) | 240 | Verification |
| [run.json](../evidence/pricing/convergence/run.json) | — | Provenance and run totals |
| [summary.csv](../evidence/pricing/convergence/summary.csv) | 12 | Verification |

</details>

### pricing/heston

Vanilla checks by scheme, time grid and strike. Refinement and Monte Carlo uncertainty measure different errors.

[Method](pricing.md) · [pricing.heston](../research/pricing/heston.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [run.json](../evidence/pricing/heston/run.json) | — | Provenance and run totals |
| [vanilla.csv](../evidence/pricing/heston/vanilla.csv) | 360 | Verification |

</details>

### pricing/barriers

Five snapshots with matched vanilla controls. Contrasts share simulated paths.

[Method](pricing.md) · [pricing.model_risk](../research/pricing/model_risk.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [contrasts.csv](../evidence/pricing/barriers/contrasts.csv) | 320 | Study results |
| [gap.svg](../evidence/pricing/barriers/gap.svg) | — | Figure |
| [independent.csv](../evidence/pricing/barriers/independent.csv) | 40 | Verification |
| [prices.csv](../evidence/pricing/barriers/prices.csv) | 360 | Study results |
| [run.json](../evidence/pricing/barriers/run.json) | — | Provenance and run totals |
| [runs.csv](../evidence/pricing/barriers/runs.csv) | 45 | Study results |
| [terminal.csv](../evidence/pricing/barriers/terminal.csv) | 40 | Study results |

</details>

### calibration

Four dates, two losses and three starts. Only selected fits carry test scores in index points.

[Method](calibration.md) · [calibration.calibrate](../research/calibration/calibrate.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [fits.csv](../evidence/calibration/fits.csv) | 24 | Study results |
| [run.json](../evidence/calibration/run.json) | — | Provenance and run totals |

</details>

### calibration/history

Forty-session calibration pilot. Objectives are distinct fits on the same date.

[Method](calibration.md) · [calibration.history](../research/calibration/history.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [comparison.csv](../evidence/calibration/history/comparison.csv) | 2 | Study results |
| [objectives.csv](../evidence/calibration/history/objectives.csv) | 80 | Study results |
| [run.json](../evidence/calibration/history/run.json) | — | Provenance and run totals |
| [sessions.csv](../evidence/calibration/history/sessions.csv) | 40 | Study results |

</details>

### calibration/review

Historical fit quality by date, objective and regime. Review targets are deliberately selected.

[Method](calibration.md) · [calibration.historical_review](../research/calibration/historical_review.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [exclusions.csv](../evidence/calibration/review/exclusions.csv) | 54 | Exceptions and limitations |
| [order.csv](../evidence/calibration/review/order.csv) | 6 | Verification |
| [overall.csv](../evidence/calibration/review/overall.csv) | 2 | Study results |
| [paired.csv](../evidence/calibration/review/paired.csv) | 8 | Study results |
| [pilot_inversion.csv](../evidence/calibration/review/pilot_inversion.csv) | 2 | Study results |
| [pilot_refits.csv](../evidence/calibration/review/pilot_refits.csv) | 4 | Study results |
| [regime.csv](../evidence/calibration/review/regime.csv) | 8 | Study results |
| [run.json](../evidence/calibration/review/run.json) | — | Provenance and run totals |
| [severity.csv](../evidence/calibration/review/severity.csv) | 10 | Exceptions and limitations |
| [targets.csv](../evidence/calibration/review/targets.csv) | 261 | Exceptions and limitations |
| [year.csv](../evidence/calibration/review/year.csv) | 22 | Study results |

</details>

### population

Parameter vectors, refits and quote diagnostics. Select the baseline before counting dates. Extra scenarios repeat dates.

[Method](calibration.md) · [calibration.population](../research/calibration/population.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [inversion.csv](../evidence/population/inversion.csv) | 61 | Verification |
| [points.csv](../evidence/population/points.csv) | 2889 | Population or input |
| [quotes.csv](../evidence/population/quotes.csv) | 198 | Study results |
| [refits.csv](../evidence/population/refits.csv) | 348 | Study results |
| [run.json](../evidence/population/run.json) | — | Provenance and run totals |
| [spread.csv](../evidence/population/spread.csv) | 2885 | Population or input |

</details>

### model_risk/contracts

Pilot cells and the extended selection design. A requested date need not yield an eligible contract.

[Method](model_risk.md) · [pricing.contracts](../research/pricing/contracts.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [cells.csv](../evidence/model_risk/contracts/cells.csv) | 54 | Study results |
| [daily.csv](../evidence/model_risk/contracts/daily.csv) | 24 | Study results |
| [design.csv](../evidence/model_risk/contracts/design.csv) | 29 | Population or input |
| [run.json](../evidence/model_risk/contracts/run.json) | — | Provenance and run totals |
| [sessions.csv](../evidence/model_risk/contracts/sessions.csv) | 24 | Study results |

</details>

### model_risk/unified

Common 29-date replay. Changes compare overlapping cases with prior runs.

[Method](model_risk.md) · [pricing.contracts](../research/pricing/contracts.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [cells.csv](../evidence/model_risk/unified/cells.csv) | 54 | Study results |
| [changes.csv](../evidence/model_risk/unified/changes.csv) | 29 | Study results |
| [daily.csv](../evidence/model_risk/unified/daily.csv) | 29 | Study results |
| [objectives.csv](../evidence/model_risk/unified/objectives.csv) | 60 | Study results |
| [run.json](../evidence/model_risk/unified/run.json) | — | Provenance and run totals |
| [sessions.csv](../evidence/model_risk/unified/sessions.csv) | 29 | Study results |

</details>

### model_risk/pilot

Forty-date repricing pilot by contract and scenario. Retain PDE and repeat-seed controls.

[Method](model_risk.md) · [pricing.historical_barriers](../research/pricing/historical_barriers.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [alternatives.csv](../evidence/model_risk/pilot/alternatives.csv) | 6 | Study results |
| [cells.csv](../evidence/model_risk/pilot/cells.csv) | 432 | Study results |
| [core.csv](../evidence/model_risk/pilot/core.csv) | 6 | Study results |
| [daily.csv](../evidence/model_risk/pilot/daily.csv) | 40 | Study results |
| [overlap.csv](../evidence/model_risk/pilot/overlap.csv) | 1 | Study results |
| [pde.csv](../evidence/model_risk/pilot/pde.csv) | 4 | Verification |
| [repeat.csv](../evidence/model_risk/pilot/repeat.csv) | 16 | Verification |
| [run.json](../evidence/model_risk/pilot/run.json) | — | Provenance and run totals |

</details>

### model_risk/review

Historical date ledger, excluded maturities, alternative fits and sparse payoff diagnostics.

[Method](model_risk.md) · [validation.reconcile_prices](../research/validation/reconcile_prices.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [core.csv](../evidence/model_risk/review/core.csv) | 6 | Study results |
| [excluded.csv](../evidence/model_risk/review/excluded.csv) | 45 | Exceptions and limitations |
| [largest.csv](../evidence/model_risk/review/largest.csv) | 20 | Exceptions and limitations |
| [ledger.csv](../evidence/model_risk/review/ledger.csv) | 2768 | Population or input |
| [legs.csv](../evidence/model_risk/review/legs.csv) | 8 | Study results |
| [mesh.csv](../evidence/model_risk/review/mesh.csv) | 20 | Verification |
| [missing_refits.csv](../evidence/model_risk/review/missing_refits.csv) | 9 | Exceptions and limitations |
| [pilot.csv](../evidence/model_risk/review/pilot.csv) | 3 | Study results |
| [refit_effects.csv](../evidence/model_risk/review/refit_effects.csv) | 36 | Study results |
| [run.json](../evidence/model_risk/review/run.json) | — | Provenance and run totals |
| [sampling.csv](../evidence/model_risk/review/sampling.csv) | 6 | Verification |
| [years.csv](../evidence/model_risk/review/years.csv) | 11 | Study results |

</details>

### model_risk/attribution

Price differences per 100 spot by contract, date and regime. Repeated legs share dates. Regression coefficients describe associations.

[Method](model_risk.md) · [risk.attribution](../research/risk/attribution.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [associations.csv](../evidence/model_risk/attribution/associations.csv) | 60 | Study results |
| [boundaries.csv](../evidence/model_risk/attribution/boundaries.csv) | 8 | Study results |
| [contracts.csv](../evidence/model_risk/attribution/contracts.csv) | 48 | Study results |
| [distance.csv](../evidence/model_risk/attribution/distance.csv) | 6 | Study results |
| [environment.csv](../evidence/model_risk/attribution/environment.csv) | 5 | Study results |
| [events.csv](../evidence/model_risk/attribution/events.csv) | 14 | Study results |
| [features.csv](../evidence/model_risk/attribution/features.csv) | 71 | Study results |
| [intervals.csv](../evidence/model_risk/attribution/intervals.csv) | 36 | Study results |
| [payoff-pilot.csv](../evidence/model_risk/attribution/payoff-pilot.csv) | 3 | Study results |
| [payoff.csv](../evidence/model_risk/attribution/payoff.csv) | 3 | Study results |
| [proxy.csv](../evidence/model_risk/attribution/proxy.csv) | 6 | Study results |
| [quarters.csv](../evidence/model_risk/attribution/quarters.csv) | 44 | Study results |
| [quintile.csv](../evidence/model_risk/attribution/quintile.csv) | 5 | Study results |
| [ranks.csv](../evidence/model_risk/attribution/ranks.csv) | 240 | Study results |
| [regime.csv](../evidence/model_risk/attribution/regime.csv) | 5 | Study results |
| [regime_grid.csv](../evidence/model_risk/attribution/regime_grid.csv) | 30 | Study results |
| [regimes.svg](../evidence/model_risk/attribution/regimes.svg) | — | Figure |
| [regressions.csv](../evidence/model_risk/attribution/regressions.csv) | 162 | Study results |
| [repeat.csv](../evidence/model_risk/attribution/repeat.csv) | 6 | Verification |
| [run.json](../evidence/model_risk/attribution/run.json) | — | Provenance and run totals |
| [samples.csv](../evidence/model_risk/attribution/samples.csv) | 5 | Study results |
| [selection.csv](../evidence/model_risk/attribution/selection.csv) | 45 | Study results |
| [slices.csv](../evidence/model_risk/attribution/slices.csv) | 150 | Study results |
| [transitions.csv](../evidence/model_risk/attribution/transitions.csv) | 6 | Study results |

</details>

### greeks

The design selects 123 dates. Pilot tables and full historical summaries have different coverage. Read bump sizes before comparing estimates.

[Method](sensitivities.md) · [risk.historical_risk](../research/risk/historical_risk.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [annual.csv](../evidence/greeks/annual.csv) | 11 | Study results |
| [controls.csv](../evidence/greeks/controls.csv) | 6 | Verification |
| [delta.csv](../evidence/greeks/delta.csv) | 8 | Study results |
| [design.csv](../evidence/greeks/design.csv) | 123 | Population or input |
| [fits.csv](../evidence/greeks/fits.csv) | 3 | Study results |
| [grid.csv](../evidence/greeks/grid.csv) | 25 | Study results |
| [pilot.json](../evidence/greeks/pilot.json) | — | Provenance and run totals |
| [put.csv](../evidence/greeks/put.csv) | 783 | Study results |
| [reversals.csv](../evidence/greeks/reversals.csv) | 72 | Exceptions and limitations |
| [summary.csv](../evidence/greeks/summary.csv) | 282 | Study results |
| [vega.csv](../evidence/greeks/vega.csv) | 96 | Study results |

</details>

### greeks/review

Selected exceptions, seed replication and surface recalibration. Rankings measure sensitivity to the design.

[Method](sensitivities.md) · [risk.greek_review](../research/risk/greek_review.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [coverage.csv](../evidence/greeks/review/coverage.csv) | 30 | Study results |
| [delta.csv](../evidence/greeks/review/delta.csv) | 16 | Study results |
| [exceptions.csv](../evidence/greeks/review/exceptions.csv) | 28 | Exceptions and limitations |
| [fits.csv](../evidence/greeks/review/fits.csv) | 18 | Study results |
| [pilot_mesh.csv](../evidence/greeks/review/pilot_mesh.csv) | 8 | Verification |
| [pilot_replication.csv](../evidence/greeks/review/pilot_replication.csv) | 5 | Verification |
| [ranking.csv](../evidence/greeks/review/ranking.csv) | 48 | Study results |
| [run.json](../evidence/greeks/review/run.json) | — | Provenance and run totals |
| [stability.csv](../evidence/greeks/review/stability.csv) | 81 | Verification |
| [surface.csv](../evidence/greeks/review/surface.csv) | 648 | Study results |

</details>

### greeks/residual

Additional path budgets and mesh checks for flagged cases. Repeated runs are dependent.

[Method](sensitivities.md) · [risk.residual](../research/risk/residual.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [fits.csv](../evidence/greeks/residual/fits.csv) | 54 | Study results |
| [mesh.csv](../evidence/greeks/residual/mesh.csv) | 48 | Verification |
| [replication.csv](../evidence/greeks/residual/replication.csv) | 35 | Verification |

</details>

### greeks/closure

Final decisions by contract and unresolved limits. Consult the register before interpreting Gamma.

[Method](sensitivities.md) · [risk.close_greeks](../research/risk/close_greeks.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [bs.csv](../evidence/greeks/closure/bs.csv) | 6 | Study results |
| [limits.csv](../evidence/greeks/closure/limits.csv) | 18 | Exceptions and limitations |
| [register.csv](../evidence/greeks/closure/register.csv) | 40 | Exceptions and limitations |
| [retry.csv](../evidence/greeks/closure/retry.csv) | 1 | Exceptions and limitations |
| [shifts.csv](../evidence/greeks/closure/shifts.csv) | 6 | Study results |

</details>

### validation

Strike holdouts, perturbations and independent integration checks. Snapshot vectors are rounded.

[Method](validation.md) · [calibration.validation](../research/calibration/validation.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [buckets.csv](../evidence/validation/buckets.csv) | 48 | Study results |
| [controls.csv](../evidence/validation/controls.csv) | 20 | Verification |
| [feller.csv](../evidence/validation/feller.csv) | 8 | Study results |
| [integration.csv](../evidence/validation/integration.csv) | 4 | Verification |
| [orders.csv](../evidence/validation/orders.csv) | 72 | Verification |
| [pilot-recheck.csv](../evidence/validation/pilot-recheck.csv) | 8 | Verification |
| [run.json](../evidence/validation/run.json) | — | Provenance and run totals |
| [shocks.csv](../evidence/validation/shocks.csv) | 216 | Study results |
| [snapshots.csv](../evidence/validation/snapshots.csv) | 10 | Population or input |

</details>

### validation/mac

Five-date macOS constrained fits and held-out bucket diagnostics.

[Method](validation.md) · [calibration.validation](../research/calibration/validation.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [buckets.csv](../evidence/validation/mac/buckets.csv) | 60 | Study results |
| [feller.csv](../evidence/validation/mac/feller.csv) | 10 | Study results |
| [run.json](../evidence/validation/mac/run.json) | — | Provenance and run totals |

</details>

### validation/reconciliation

Platform differences, original exclusions and targeted contract replays. Keep the original denominators.

[Method](validation.md) · [validation.reconciliation](../research/validation/reconciliation.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [archive.json](../evidence/validation/reconciliation/archive.json) | — | Provenance and run totals |
| [extended.csv](../evidence/validation/reconciliation/extended.csv) | 29 | Verification |
| [objectives.csv](../evidence/validation/reconciliation/objectives.csv) | 8 | Verification |
| [pilot.csv](../evidence/validation/reconciliation/pilot.csv) | 48 | Verification |
| [platform.csv](../evidence/validation/reconciliation/platform.csv) | 85 | Verification |
| [replay.csv](../evidence/validation/reconciliation/replay.csv) | 3 | Verification |
| [replay.json](../evidence/validation/reconciliation/replay.json) | — | Provenance and run totals |
| [stress.csv](../evidence/validation/reconciliation/stress.csv) | 2 | Verification |

</details>

### validation/robustness

Sampling, mesh, parameter and time-step comparisons. The budget records decisions by contract.

[Method](validation.md) · [validation.robustness](../research/validation/robustness.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [budget.csv](../evidence/validation/robustness/budget.csv) | 40 | Study results |
| [coupled.csv](../evidence/validation/robustness/coupled.csv) | 112 | Verification |
| [gaps.svg](../evidence/validation/robustness/gaps.svg) | — | Figure |
| [greeks.csv](../evidence/validation/robustness/greeks.csv) | 720 | Study results |
| [mac.csv](../evidence/validation/robustness/mac.csv) | 37 | Study results |
| [mesh.csv](../evidence/validation/robustness/mesh.csv) | 24 | Verification |
| [monitoring.csv](../evidence/validation/robustness/monitoring.csv) | 240 | Study results |
| [refinement.csv](../evidence/validation/robustness/refinement.csv) | 304 | Verification |
| [repeat.csv](../evidence/validation/robustness/repeat.csv) | 32 | Verification |
| [run.json](../evidence/validation/robustness/run.json) | — | Provenance and run totals |
| [sampling.csv](../evidence/validation/robustness/sampling.csv) | 160 | Verification |
| [shocks.csv](../evidence/validation/robustness/shocks.csv) | 440 | Study results |
| [slopes.csv](../evidence/validation/robustness/slopes.csv) | 200 | Study results |
| [terminal.csv](../evidence/validation/robustness/terminal.csv) | 40 | Study results |

</details>

### validation/challenge

Historical matched probabilities, payoff support and independent checks. Each register entry gives its restriction and source hash.

[Method](validation.md) · [validation.validation_register](../research/validation/validation_register.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [boundaries.csv](../evidence/validation/challenge/boundaries.csv) | 281 | Study results |
| [budget.csv](../evidence/validation/challenge/budget.csv) | 40 | Study results |
| [calendar.csv](../evidence/validation/challenge/calendar.csv) | 12 | Study results |
| [calendar.json](../evidence/validation/challenge/calendar.json) | — | Provenance and run totals |
| [excluded.csv](../evidence/validation/challenge/excluded.csv) | 21 | Exceptions and limitations |
| [matched.csv](../evidence/validation/challenge/matched.csv) | 64 | Study results |
| [measure_intervals.csv](../evidence/validation/challenge/measure_intervals.csv) | 72 | Study results |
| [measures.csv](../evidence/validation/challenge/measures.csv) | 12 | Study results |
| [paired.csv](../evidence/validation/challenge/paired.csv) | 1008 | Study results |
| [payoff.csv](../evidence/validation/challenge/payoff.csv) | 48 | Study results |
| [physical_scores.csv](../evidence/validation/challenge/physical_scores.csv) | 96 | Study results |
| [platform.csv](../evidence/validation/challenge/platform.csv) | 8 | Study results |
| [register.csv](../evidence/validation/challenge/register.csv) | 22 | Exceptions and limitations |
| [run.json](../evidence/validation/challenge/run.json) | — | Provenance and run totals |
| [support.csv](../evidence/validation/challenge/support.csv) | 144 | Study results |
| [tails.csv](../evidence/validation/challenge/tails.csv) | 64 | Study results |

</details>

### reproducibility

Pilot parameter drift and paired price changes. Audit counts distinguish recovered fits from unchanged fits.

[Method](reproduction.md) · [calibration.stability](../research/calibration/stability.py)

<details>
<summary>Files and roles</summary>

| File | Rows | Primary role |
|---|---:|---|
| [audit.json](../evidence/reproducibility/audit.json) | — | Provenance and run totals |
| [geometry.csv](../evidence/reproducibility/geometry.csv) | 80 | Verification |
| [peaks.csv](../evidence/reproducibility/peaks.csv) | 154 | Verification |
| [pilot.csv](../evidence/reproducibility/pilot.csv) | 80 | Verification |

</details>

# Architecture and numerical interfaces

[Execution paths](#execution-paths) · [Native barrier valuation](#native-barrier-valuation) · [Numerical safeguards and benchmarks](#numerical-safeguards-and-benchmarks)

[Evidence catalogue](evidence.md) · [References](references.md) · [Reproduction](reproduction.md)

The notebook reads frozen tables by default. An interactive valuation goes through Python into the native engine. Historical calibration takes a different path, using Python to optimise parameters while C++ evaluates the Fourier integral across strikes.

```mermaid
flowchart TD
    A[Public series and private option chains] --> B[Python data screens and experiment design]
    B --> C[Python optimiser]
    C <--> D[C++ Fourier valuation]
    C --> E[Calibrated parameters]
    B --> F[Empirical returns and forecasts]
    E --> G[C++ simulation and finite differences]
    F --> H[C++ physical path events]
    B --> I[Quadrature and QuantLib controls]
    G --> J[Python reconciliation and inference]
    H --> J
    I --> J
    J --> K[Frozen evidence]
    K --> L[Research notebook]
    L -->|Interactive inputs| G
```

## Execution paths

[Notebook](../notebooks/barrier_option_model_risk.ipynb) · [Execution guide](reproduction.md#execution-and-verification) · [Evidence fingerprints](../research/config/evidence.json)

Run from the repository root. The Python entry points are `research.preflight`, `research.release` and `research.workbook`. The package defines the shared relative build directory.

### Following a result

| Question | Inputs and calculation | Published checks |
|---|---|---|
| Which observations qualify? | Public OHLC, index closes and prior rates form the panel. Private chains add parity and carry diagnostics. | [Full audit](../evidence/data) and small [data/pilot.json](../evidence/data/pilot.json) and [data/pilot-quality.json](../evidence/data/pilot-quality.json) checks |
| Which paths touch? | Lagged fits use the panel. First passage, terminal exceedance and conditional payoff use different events. | [Returns](../evidence/distributions), [first_passage](../evidence/first_passage), public and matched probability studies |
| How much comes from the estimator? | Closed form, independent quadrature and QuantLib constrain Monte Carlo comparisons at matching monitoring conventions. | Pricing, convergence and Heston controls |
| Which contracts enter history? | Contracts and reconciliation establish the unified baseline. History, review and quote refits determine the population. | [Eligible population](../evidence/population), [model_risk/review/ledger.csv](../evidence/model_risk/review/ledger.csv) and [reproducibility](../evidence/reproducibility) |
| How large are price and risk differences? | Repricing feeds attribution and the fixed Greek design. Separate draws, mesh controls and surface recalibration test sensitivity. | [Attribution](../evidence/model_risk/attribution), [Greek exceptions](../evidence/greeks/closure/register.csv) and [validation/robustness](../evidence/validation/robustness) |
| Which findings survive challenge? | Calendar alignment and independent replays challenge the probability comparison. The register checks published summaries. | [Calendar](../evidence/first_passage/calendar) and [validation/challenge/register.csv](../evidence/validation/challenge/register.csv) |

### Boundaries

- The data package owns the fixed snapshot dates and historical XNYS range. The audit still checks its own exact session window. Fixed study dates no longer depend on loading the plotting or pricing engine.
- The QuantLib reference, probability inversion and native Fourier implementation remain independent. The two reference engines return results in input order. The batched calibration engine still requires sorted maturities.
- Archive reconciliation reads historical exports. Quote review rebuilds private strikes. Payoff review draws new paths. Keep their input permissions and numerical tolerances separate.
- Risk design supplies contracts, seeds and budgets to simulation and reporting. Repeated draws, time refinements and mesh checks probe separate error sources. Attribution uses its own historical sample and dependence corrections.
- Repricing fingerprints nested source files. Historical calibration and Greek jobs fingerprint their specific implementation inputs. Preserve previous scratch workspaces before recalculation. For stale monthly checkpoints, inspect the reported identity change and use a new workspace or the relevant command's `--fresh` option. Release replays use isolated directories under `scratch/release`. Keep published evidence unchanged.

### Module inventory

The module map includes internal imports and subprocess targets. The evidence column identifies the principal experiment each module generates or checks.

| Module | Internal dependencies | Study |
|---|---|---|
| [`__init__`](../research/__init__.py) | None | Repository |
| [`calibration.calibrate`](../research/calibration/calibrate.py) | package root, calibration.reference, data.carry, data.chains, data.market, data.quality, data.sessions | [calibration](../evidence/calibration) |
| [`calibration.challenge`](../research/calibration/challenge.py) | calibration.calibrate, calibration.reference | [calibration/review](../evidence/calibration/review) |
| [`calibration.fit_review`](../research/calibration/fit_review.py) | calibration.calibrate, calibration.challenge, data.chains, data.sessions, pricing.model_risk, pricing.reference | [reproducibility](../evidence/reproducibility) |
| [`calibration.historical_review`](../research/calibration/historical_review.py) | calibration.calibrate, data.market | [calibration/review](../evidence/calibration/review) |
| [`calibration.history`](../research/calibration/history.py) | package root, calibration.calibrate, data.chains, data.market, data.sessions | [calibration/history](../evidence/calibration/history) |
| [`calibration.identification`](../research/calibration/identification.py) | calibration.calibrate, calibration.stability, data.chains, data.market, data.sessions | [reproducibility](../evidence/reproducibility) |
| [`calibration.population`](../research/calibration/population.py) | calibration.calibrate, calibration.historical_review, data.market | [population](../evidence/population) |
| [`calibration.quadrature`](../research/calibration/quadrature.py) | calibration.calibrate, calibration.reference, calibration.validation, data.chains, data.sessions | [validation](../evidence/validation) |
| [`calibration.review_quotes`](../research/calibration/review_quotes.py) | calibration.calibrate, calibration.challenge, calibration.historical_review, calibration.reference, data.chains, data.market, data.sessions | [calibration/review](../evidence/calibration/review) |
| [`calibration.stability`](../research/calibration/stability.py) | package root, calibration.fit_review | [reproducibility](../evidence/reproducibility) |
| [`calibration.validation`](../research/calibration/validation.py) | calibration.calibrate, calibration.reference, data.chains, data.market, data.sessions | [validation](../evidence/validation) |
| [`data.audit`](../research/data/audit.py) | data.carry, data.chains, data.download, data.market | [data](../evidence/data) |
| [`data.carry`](../research/data/carry.py) | data.market | [data](../evidence/data) |
| [`data.chains`](../research/data/chains.py) | data.market | [data](../evidence/data) |
| [`data.diagnose`](../research/data/diagnose.py) | data.market, data.quality, visualisation.carry_plot | [data](../evidence/data) |
| [`data.download`](../research/data/download.py) | data.market | [data](../evidence/data) |
| [`data.market`](../research/data/market.py) | None | [data](../evidence/data) |
| [`data.quality`](../research/data/quality.py) | None | [data](../evidence/data) |
| [`data.sessions`](../research/data/sessions.py) | None | [model_risk/contracts](../evidence/model_risk/contracts) |
| [`distributions.evaluate`](../research/distributions/evaluate.py) | distributions.families | [distributions](../evidence/distributions) |
| [`distributions.families`](../research/distributions/families.py) | None | [distributions](../evidence/distributions) |
| [`distributions.first_passage`](../research/distributions/first_passage.py) | None | [first_passage](../evidence/first_passage) |
| [`distributions.forecast`](../research/distributions/forecast.py) | distributions.families | [distributions](../evidence/distributions) |
| [`distributions.passage`](../research/distributions/passage.py) | data.market, distributions.families, distributions.first_passage, visualisation.passage_plot | [first_passage](../evidence/first_passage) |
| [`distributions.returns`](../research/distributions/returns.py) | None | [distributions](../evidence/distributions) |
| [`distributions.study`](../research/distributions/study.py) | data.market, distributions.evaluate, distributions.forecast, distributions.returns, visualisation.forecasts | [distributions](../evidence/distributions) |
| [`monitoring.calendar_check`](../research/monitoring/calendar_check.py) | package root, data.market, monitoring.hit_matching | [validation/challenge](../evidence/validation/challenge) |
| [`monitoring.calendar_closure`](../research/monitoring/calendar_closure.py) | data.market, monitoring.calendar_check, monitoring.calendar_effects, monitoring.calendar_replay, monitoring.expiry_review | [first_passage/calendar](../evidence/first_passage/calendar) |
| [`monitoring.calendar_effects`](../research/monitoring/calendar_effects.py) | None | [first_passage/calendar](../evidence/first_passage/calendar) |
| [`monitoring.calendar_replay`](../research/monitoring/calendar_replay.py) | monitoring.calendar_check, pricing.reference | [first_passage/calendar](../evidence/first_passage/calendar) |
| [`monitoring.expiry_review`](../research/monitoring/expiry_review.py) | data.chains, data.market, monitoring.calendar_replay | [first_passage/calendar](../evidence/first_passage/calendar) |
| [`monitoring.hit_matching`](../research/monitoring/hit_matching.py) | data.market, monitoring.physical, pricing.reference, native | [first_passage/pilot](../evidence/first_passage/pilot) |
| [`monitoring.passage_scores`](../research/monitoring/passage_scores.py) | monitoring.physical, risk.dependence | [first_passage/public](../evidence/first_passage/public) |
| [`monitoring.physical`](../research/monitoring/physical.py) | package root, distributions.families, distributions.first_passage | [first_passage/public](../evidence/first_passage/public) |
| [`monitoring.probabilities`](../research/monitoring/probabilities.py) | data.market, monitoring.hit_matching, monitoring.passage_scores, monitoring.physical | [first_passage/pilot](../evidence/first_passage/pilot) |
| [`monitoring.probability_review`](../research/monitoring/probability_review.py) | data.market, monitoring.passage_scores, monitoring.physical, risk.dependence | [validation/challenge](../evidence/validation/challenge) |
| [`monitoring.tail_check`](../research/monitoring/tail_check.py) | data.market, monitoring.passage_scores, monitoring.physical | [validation/challenge](../evidence/validation/challenge) |
| [`preflight`](../research/preflight.py) | package root, native | Repository |
| [`pricing.barrier_report`](../research/pricing/barrier_report.py) | None | [model_risk/pilot](../evidence/model_risk/pilot) |
| [`pricing.baseline`](../research/pricing/baseline.py) | data.market | [model_risk/unified](../evidence/model_risk/unified) |
| [`pricing.benchmark`](../research/pricing/benchmark.py) | package root, data.market, data.sessions, pricing.reference, visualisation.pricing_plot | [pricing](../evidence/pricing) |
| [`pricing.comparison`](../research/pricing/comparison.py) | calibration.calibrate, calibration.reference, pricing.reference, native | [pricing/barriers](../evidence/pricing/barriers) |
| [`pricing.contracts`](../research/pricing/contracts.py) | calibration.calibrate, calibration.reference, data.chains, data.market, data.sessions, pricing.baseline, pricing.reference, native | [model_risk/contracts](../evidence/model_risk/contracts) |
| [`pricing.convergence`](../research/pricing/convergence.py) | package root, data.market, data.sessions, pricing.benchmark, pricing.reference | [pricing/convergence](../evidence/pricing/convergence) |
| [`pricing.heston`](../research/pricing/heston.py) | package root, data.market, data.sessions, pricing.benchmark | [pricing/heston](../evidence/pricing/heston) |
| [`pricing.historical_barriers`](../research/pricing/historical_barriers.py) | package root, calibration.calibrate, data.chains, data.market, data.sessions, pricing.barrier_report, pricing.contracts, pricing.reprice, native | [model_risk/pilot](../evidence/model_risk/pilot) |
| [`pricing.model_risk`](../research/pricing/model_risk.py) | calibration.calibrate, data.market, data.sessions, pricing.benchmark, pricing.comparison, native | [pricing/barriers](../evidence/pricing/barriers) |
| [`pricing.reference`](../research/pricing/reference.py) | None | [pricing](../evidence/pricing) |
| [`pricing.reprice`](../research/pricing/reprice.py) | package root, calibration.calibrate, calibration.reference, pricing.contracts, native | [model_risk/pilot](../evidence/model_risk/pilot) |
| [`release`](../research/release.py) | package root, calibration.fit_review, calibration.history, data.chains, data.market, monitoring.probabilities, pricing.benchmark, workbook | Repository |
| [`risk.attribution`](../research/risk/attribution.py) | risk.attribution_sample, risk.dependence | [model_risk/attribution](../evidence/model_risk/attribution) |
| [`risk.attribution_sample`](../research/risk/attribution_sample.py) | data.market, pricing.barrier_report, validation.payoff_review, validation.reconcile_prices | [model_risk/attribution](../evidence/model_risk/attribution) |
| [`risk.close_greeks`](../research/risk/close_greeks.py) | risk.residual | [greeks/closure](../evidence/greeks/closure) |
| [`risk.delta_review`](../research/risk/delta_review.py) | risk.risk_design, risk.stencils | [greeks](../evidence/greeks) |
| [`risk.dependence`](../research/risk/dependence.py) | None | [model_risk/attribution](../evidence/model_risk/attribution) |
| [`risk.greek_replay`](../research/risk/greek_replay.py) | package root, risk.risk_design, risk.stencils, native | [greeks/review](../evidence/greeks/review) |
| [`risk.greek_review`](../research/risk/greek_review.py) | data.market, risk.risk_tables | [greeks/review](../evidence/greeks/review) |
| [`risk.historical_risk`](../research/risk/historical_risk.py) | package root, data.market, risk.risk_design, risk.risk_tables, risk.stencils, native | [greeks](../evidence/greeks) |
| [`risk.residual`](../research/risk/residual.py) | risk.greek_replay, risk.risk_design, risk.stencils | [greeks/residual](../evidence/greeks/residual) |
| [`risk.risk_design`](../research/risk/risk_design.py) | data.market, risk.stencils | [greeks](../evidence/greeks) |
| [`risk.risk_exhibits`](../research/risk/risk_exhibits.py) | risk.risk_design | [greeks](../evidence/greeks) |
| [`risk.risk_tables`](../research/risk/risk_tables.py) | calibration.calibrate, pricing.reference, risk.risk_design, risk.stencils | [greeks](../evidence/greeks) |
| [`risk.stencils`](../research/risk/stencils.py) | package root, native | [greeks](../evidence/greeks) |
| [`risk.surface_risk`](../research/risk/surface_risk.py) | calibration.calibrate, calibration.reference, data.market, data.sessions, risk.greek_review, risk.risk_design, risk.stencils | [greeks](../evidence/greeks) |
| [`validation.budget`](../research/validation/budget.py) | data.market, validation.replicas | [validation/robustness](../evidence/validation/robustness) |
| [`validation.carry_sensitivity`](../research/validation/carry_sensitivity.py) | calibration.calibrate, pricing.model_risk, pricing.reference, validation.replicas | [validation/robustness](../evidence/validation/robustness) |
| [`validation.coupled`](../research/validation/coupled.py) | package root, calibration.calibrate, data.sessions, validation.replicas | [validation/robustness](../evidence/validation/robustness) |
| [`validation.gap_plot`](../research/validation/gap_plot.py) | validation.replicas | [validation/robustness](../evidence/validation/robustness) |
| [`validation.knockout_check`](../research/validation/knockout_check.py) | package root, calibration.calibrate, pricing.historical_barriers | [model_risk/pilot](../evidence/model_risk/pilot) |
| [`validation.mesh`](../research/validation/mesh.py) | package root, calibration.calibrate, data.sessions, pricing.reference, validation.replicas | [validation/robustness](../evidence/validation/robustness) |
| [`validation.payoff_review`](../research/validation/payoff_review.py) | calibration.calibrate, data.chains, data.market, data.sessions, pricing.contracts, validation.reconcile_prices, native | [model_risk/review](../evidence/model_risk/review) |
| [`validation.platform_replay`](../research/validation/platform_replay.py) | calibration.calibrate, pricing.comparison, validation.replicas | [validation/robustness](../evidence/validation/robustness) |
| [`validation.reconcile_prices`](../research/validation/reconcile_prices.py) | data.market, pricing.barrier_report | [model_risk/review](../evidence/model_risk/review) |
| [`validation.reconciliation`](../research/validation/reconciliation.py) | calibration.calibrate, calibration.quadrature, data.market, pricing.contracts | [validation/reconciliation](../evidence/validation/reconciliation) |
| [`validation.replicas`](../research/validation/replicas.py) | calibration.calibrate, data.sessions, native | [validation/robustness](../evidence/validation/robustness) |
| [`validation.robustness`](../research/validation/robustness.py) | pricing.contracts, validation.budget, validation.carry_sensitivity, validation.coupled, validation.gap_plot, validation.mesh, validation.platform_replay, validation.replicas, validation.shocks | [validation/robustness](../evidence/validation/robustness) |
| [`validation.shocks`](../research/validation/shocks.py) | package root, calibration.calibrate, validation.replicas | [validation/robustness](../evidence/validation/robustness) |
| [`validation.validation_register`](../research/validation/validation_register.py) | data.market | [validation/challenge](../evidence/validation/challenge) |
| [`visualisation.attribution_plots`](../research/visualisation/attribution_plots.py) | None | [model_risk/attribution](../evidence/model_risk/attribution) |
| [`visualisation.barrier_plot`](../research/visualisation/barrier_plot.py) | None | [pricing/barriers](../evidence/pricing/barriers) |
| [`visualisation.carry_plot`](../research/visualisation/carry_plot.py) | None | [data](../evidence/data) |
| [`visualisation.forecasts`](../research/visualisation/forecasts.py) | distributions.families, visualisation.export | [distributions](../evidence/distributions) |
| [`visualisation.notebook_figures`](../research/visualisation/notebook_figures.py) | data.market, pricing.reference | [first_passage](../evidence/first_passage) |
| [`visualisation.overview`](../research/visualisation/overview.py) | visualisation.notebook_figures | [README figures](figures) |
| [`visualisation.passage_plot`](../research/visualisation/passage_plot.py) | visualisation.export | [first_passage](../evidence/first_passage) |
| [`visualisation.pricing_plot`](../research/visualisation/pricing_plot.py) | visualisation.export | [pricing](../evidence/pricing) |
| [`workbook`](../research/workbook.py) | package root, calibration.calibrate, calibration.validation, data.audit, data.diagnose, data.download, data.market, distributions.passage, distributions.study, pricing.benchmark, pricing.convergence, pricing.heston, pricing.model_risk, validation.robustness | Repository |
| [`visualisation.export`](../research/visualisation/export.py) | None | [pricing](../evidence/pricing) |
| [`calibration.reference`](../research/calibration/reference.py) | None | [validation](../evidence/validation) |
| [`native`](../research/native.py) | package root | [Paired valuation and controls](architecture.md#native-barrier-valuation) |

### Native inputs

CMake owns the build graph. The pricing library links the model, analytical, simulation and monitored kernels. The Fourier and physical shared libraries use NumPy bindings. The [barrier library](architecture.md#native-barrier-valuation) accepts arrays through ctypes. Standalone executables retain their tabular interfaces.

| Source | Local headers | Python consumers of the target |
|---|---|---|
| [cpp/cli/heston_main.cpp](../cpp/cli/heston_main.cpp) | core/arguments.hpp, pricing/monitored.hpp | pricing.heston, validation.knockout_check |
| [cpp/cli/main.cpp](../cpp/cli/main.cpp) | core/arguments.hpp, core/pricing.hpp | pricing.benchmark, pricing.convergence, workbook |
| [cpp/core/arguments.hpp](../cpp/core/arguments.hpp) | None | Library or header |
| [cpp/core/observations.hpp](../cpp/core/observations.hpp) | core/pricing.hpp | Library or header |
| [cpp/core/pricing.hpp](../cpp/core/pricing.hpp) | None | Library or header |
| [cpp/core/sampling.hpp](../cpp/core/sampling.hpp) | core/pricing.hpp | Library or header |
| [cpp/models/fourier.cpp](../cpp/models/fourier.cpp) | None | calibration.calibrate, calibration.history |
| [cpp/models/heston.cpp](../cpp/models/heston.cpp) | models/heston.hpp, core/payoff.hpp | Library or header |
| [cpp/models/heston.hpp](../cpp/models/heston.hpp) | core/sampling.hpp | Library or header |
| [cpp/pricing/analytics.cpp](../cpp/pricing/analytics.cpp) | core/pricing.hpp | Library or header |
| [cpp/pricing/finite_difference.cpp](../cpp/pricing/finite_difference.cpp) | core/arguments.hpp, models/heston.hpp | pricing.historical_barriers, pricing.reprice, risk.greek_replay, validation.knockout_check, validation.mesh |
| [cpp/pricing/monitored.cpp](../cpp/pricing/monitored.cpp) | pricing/monitored.hpp, core/observations.hpp, core/payoff.hpp | Library or header |
| [cpp/pricing/monitored.hpp](../cpp/pricing/monitored.hpp) | models/heston.hpp | Library or header |
| [cpp/pricing/simulation.cpp](../cpp/pricing/simulation.cpp) | core/observations.hpp, core/pricing.hpp, core/sampling.hpp, core/payoff.hpp | Library or header |
| [cpp/risk/path_risk.cpp](../cpp/risk/path_risk.cpp) | core/arguments.hpp, models/heston.hpp, core/observations.hpp, core/payoff.hpp | risk.historical_risk, risk.stencils |
| [cpp/risk/sensitivities.cpp](../cpp/risk/sensitivities.cpp) | core/arguments.hpp, models/heston.hpp, core/observations.hpp | validation.shocks |
| [cpp/core/payoff.hpp](../cpp/core/payoff.hpp) | core/pricing.hpp | Library or header |
| [cpp/core/replication.cpp](../cpp/core/replication.cpp) | core/sampling.hpp | native |
| [cpp/pricing/attribution.cpp](../cpp/pricing/attribution.cpp) | None | native |
| [cpp/pricing/batch.cpp](../cpp/pricing/batch.cpp) | pricing/monitored.hpp | native |
| [cpp/risk/stencils.cpp](../cpp/risk/stencils.cpp) | core/sampling.hpp | native |
| [cpp/validation/calendar_hits.cpp](../cpp/validation/calendar_hits.cpp) | core/arguments.hpp, models/heston.hpp | monitoring.calendar_check |
| [cpp/validation/coupled.cpp](../cpp/validation/coupled.cpp) | core/arguments.hpp, models/heston.hpp, core/observations.hpp | validation.coupled |
| [cpp/validation/paired.cpp](../cpp/validation/paired.cpp) | core/arguments.hpp, models/heston.hpp, core/observations.hpp | calibration.stability |
| [cpp/validation/physical.cpp](../cpp/validation/physical.cpp) | core/observations.hpp, core/sampling.hpp | monitoring.physical |

### Notebook dependencies

One-based cell positions include Markdown. Earlier cells supply names referenced in code. Paths refer to published mode. The setup cell also checks the workbook manifests and validation register. The last cell runs the optional experiment in interactive mode.

| Cell | Earlier cells | Imports and direct inputs |
|---|---|---|
| 3 | None | Experiment settings |
| 4 | 3 | validation.validation_register, visualisation.notebook_figures, workbook, [data/diagnostics.json](../evidence/data/diagnostics.json), [data/summary.json](../evidence/data/summary.json), [pricing/run.json](../evidence/pricing/run.json) |
| 6 | 4 | [first_passage/rebased.csv](../evidence/first_passage/rebased.csv) |
| 9 | 4, 6 | Earlier cell values |
| 13 | 4 | [first_passage/crossings.csv](../evidence/first_passage/crossings.csv), [distributions/descriptive.csv](../evidence/distributions/descriptive.csv) |
| 15 | 4, 13 | Earlier cell values |
| 19 | 4 | [distributions/paired.csv](../evidence/distributions/paired.csv) |
| 21 | 4 | [validation/challenge/paired.csv](../evidence/validation/challenge/paired.csv), [validation/challenge/physical_scores.csv](../evidence/validation/challenge/physical_scores.csv) |
| 23 | 4, 21 | Earlier cell values |
| 25 | 4 | [validation/challenge/measures.csv](../evidence/validation/challenge/measures.csv) |
| 30 | 4 | pricing.reference, [pricing/prices.csv](../evidence/pricing/prices.csv) |
| 32 | 4, 30 | [pricing/convergence/summary.csv](../evidence/pricing/convergence/summary.csv), [validation/robustness/monitoring.csv](../evidence/validation/robustness/monitoring.csv) |
| 37 | 4 | [calibration/review/overall.csv](../evidence/calibration/review/overall.csv), [validation/snapshots.csv](../evidence/validation/snapshots.csv) |
| 39 | 4, 37 | Earlier cell values |
| 42 | 4 | [pricing/heston/vanilla.csv](../evidence/pricing/heston/vanilla.csv) |
| 46 | 4 | [model_risk/attribution/samples.csv](../evidence/model_risk/attribution/samples.csv) |
| 49 | 4 | [model_risk/attribution/intervals.csv](../evidence/model_risk/attribution/intervals.csv) |
| 52 | 4 | [validation/challenge/payoff.csv](../evidence/validation/challenge/payoff.csv) |
| 54 | 4, 52 | [model_risk/attribution/regime.csv](../evidence/model_risk/attribution/regime.csv), [validation/robustness/budget.csv](../evidence/validation/robustness/budget.csv) |
| 59 | 4, 30 | Earlier cell values |
| 61 | 4, 59 | Earlier cell values |
| 63 | 4 | [greeks/closure/register.csv](../evidence/greeks/closure/register.csv), [greeks/delta.csv](../evidence/greeks/delta.csv), [validation/robustness/greeks.csv](../evidence/validation/robustness/greeks.csv) |
| 66 | 4 | [greeks/closure/shifts.csv](../evidence/greeks/closure/shifts.csv) |
| 70 | 4 | [first_passage/calendar/gaps.csv](../evidence/first_passage/calendar/gaps.csv), [first_passage/calendar/replay.csv](../evidence/first_passage/calendar/replay.csv), [first_passage/calendar/sensitivity.csv](../evidence/first_passage/calendar/sensitivity.csv) |
| 77 | 3, 4, 30 | calibration.calibrate, pricing.model_risk, pricing.reference, workbook, [pricing/barriers/runs.csv](../evidence/pricing/barriers/runs.csv) |

## Native barrier valuation

Use a batch when contracts share the model, expiry, seed, time grid and monitoring convention. Changing strikes reuses the same simulated terminal spots and barrier events. Changing a barrier only changes which leg receives the payoff. In the historical study, distinct seeds identify distinct experiments. The single-strike adapter preserves those assignments.

### Run a paired valuation

Build from the repository root with the Python environment active.

```sh
cmake -S . -B scratch/build -DCMAKE_BUILD_TYPE=Release
cmake --build scratch/build --parallel
python -B -m research.preflight --built
```

The example prices three strikes under a single Heston calibration. The synthetic market uses spot 100 and 30 calendar days to expiry.

```python
from research.native import barrier_batch

prices = barrier_batch(
    model=[100, 0.03, 0.01, 30 / 365, 0.04, 2, 0.04, 0.3, -0.7],
    scheme="qem",
    steps=84,
    paths=16384,
    seed=800021,
    strikes=[95, 100, 105],
    distances=[3, 5, 10],
    schedules=[1, 7, 21],
)
calls = prices.query("obs == 21 and right == 'call' and side == 'down' and leg == 'out'")
print(calls[["strike", "level", "mc", "se", "difference", "difference_se"]])
```

The nine inputs are spot, annual continuous rate, annual continuous dividend yield, years, initial variance, mean reversion, long-run variance, volatility of variance and correlation. Use `qem` or `fte`. Distances are percentages of initial spot. Each distance defines two separate single barriers. The nested observation counts must increase, each dividing the next, with the final count dividing the time grid. Entry and expiry are included. This interface models equally spaced observations. The separate calendar experiment retains its actual session schedule.

### Interpreting a row

- `strike_index` preserves order and duplicates. For each schedule, level, right and leg, `difference` subtracts the price at strike index zero. The engine accumulates each path's discounted payoff difference before estimating its standard error. Adding marginal variances would discard the covariance from common draws.
- `hits` counts paths touching the barrier. `mean_first_touch` averages the first scheduled observation number over hit paths. Entry has index zero. A missing value indicates no hits or disabled timing. The price-only adapter uses extrema at scheduled closes.
- `conditional_pv` divides the leg value by the fraction of paths on which it was active. This includes active paths expiring out of the money. An empty conditioning set yields a missing value. Historical attribution separately removes discounting and normalises to 100 spot.
- `half95` is the normal interval half-width for the individual leg. It requires at least 30 positive payoffs and positive standard error. The price study keeps its published 1.96 multiplier. Repricing and risk use 1.95996398454. These intervals describe sampling uncertainty only.
- Pooled independent replications of equal size report both the standard error across stream means and the root sum of squared within-stream errors divided by stream count. Paired estimates use pathwise differences instead.

The C++ library streams moments and retains storage proportional to the contract grid. Python owns the buffers and receives one table per batch, capped at one million leg rows. The native calls share no random state. Rebuild after updating the code and restart any notebook kernel that loaded a previous shared library. Repricing and historical risk checkpoints fingerprint the new binary. Keep older checkpoints separate.

### Validation against 8790500

Linux x86-64, GCC 14.2, Release, Python 3.12.16, one OpenBLAS thread. Each timing is the median of seven alternating trials after warm-up, including conversion to a DataFrame. The baseline ran the original Heston executable once per strike and parsed CSV with round-trip precision. Single strikes use the new price-only adapter. The three-strike call also measures first-touch and paired statistics.

| Paths | Strikes | Original, ms | Native, ms |
|---:|---|---:|---:|
| 4,096 | 100 | 30.21 | 30.44 |
| 16,384 | 95, 100, 105 | 365.83 | 135.40 |
| 65,536 | 100 | 497.80 | 493.38 |

The three-strike case was 2.70 times faster. Single-strike timing was effectively unchanged. These measurements use the first [pricing/barriers/runs.csv](../evidence/pricing/barriers/runs.csv) for the rate and five variance parameters, with spot 100, zero yield, 30/365 years, 84 steps, QE-M and the example seed, distances and schedules. They do not measure full historical pipeline speed.

All 45 archived parameter and seed combinations were replayed at 4,096 paths each. All 3,240 rows matched the original executable exactly on the 17 common columns. Two fixed risk examples at 1,024 paths produced 3,336 rows. The largest absolute change in interval half-width was 9.1 × 10⁻¹³ from rounding. The other fields matched exactly. The private archive and full simulation budgets were outside this replay.

The [native tests](../cpp/validation/tests/monitored.cpp) price a vertical spread directly to check paired uncertainty. The [interface tests](../research/validation/tests/test_native.py) cover both schemes, duplicated strikes, deterministic touch timing, sparse support, invalid inputs, concurrent streams and attribution identities. QuantLib, independent quadrature, PDE and calendar controls remain separate. No calibration, implied volatility, curve or distribution fitting algorithm changed.

## Numerical safeguards and benchmarks

### A finite price behind an overflowing reflection term

For spot and strike 100, one year, rate 2%, zero yield and volatility 0.01%, the previous implementation could reject a valid up-and-out price. The reflection weight overflowed before multiplication by a vanishing Gaussian tail. In log units put $b=\log(H/S)$, $v=\sigma\sqrt T$ and $m=(r-q)T-v^2/2$. At the wall the cash image exponent simplifies to

$$2bm/v^2-(b+m)^2/(2v^2)=-(b-m)^2/(2v^2).$$

The [analytical kernel](../cpp/pricing/analytics.cpp) factors this exponential out before evaluating the scaled normal tail. The stock integral uses the tilted drift $m+v^2$. The ordinary branch remains for moderate weights. The [limit checks](../cpp/validation/tests/limits.cpp) use independent 60-digit integration of terminal payoff times conditional bridge survival. At upper level 102.02013349257491 the call is 0.98410205254. With rate −2% and lower level 98.0198668405762 the put is 1.00406282391. Both must agree within 1e−10 price units.

Other tests cover short expiry, extreme strikes, immediate activation, near-touch survival, zero sampled payoff, correlation endpoints, attainable zero variance, deterministic variance, invalid observation offsets and nonfinite samples. Validate PDE dimensions before adding a boundary node or dividing by step count. These controlled cases have no role in fitting market parameters.

### Timings against [the reference implementation](https://github.com/KVInator/barrier-option-model-risk/tree/9473f76441a90037c6865a6cd3ab12f212510c32)

Linux x86-64, GCC 14.2, CMake Release, Python 3.12, pinned dependencies and OPENBLAS_NUM_THREADS=1. Medians from separate sequential runs on the same host. The timing includes subprocess startup for executables. A single machine and a few repeats cannot establish portable speedups.

| Workload | Repeats | Baseline ms | Revised ms |
|---|---:|---:|---:|
| Physical event counts on precomputed paths | 9 | 102.450 | 12.816 |
| BS grid and bridge, 65,536 paths × 21 steps | 5 | 68.789 | 70.313 |
| Heston QE-M, 32,768 paths × 84 steps | 5 | 230.763 | 222.061 |
| 100 surface evaluations of 300 quotes | 5 | 35.350 | 29.173 |
| 1,000 single-strike Fourier calls | 5 | 64.400 | 63.078 |
| Four-date calibration pilot including quote input | 3 | 6,898.473 | 5,414.870 |

The BS run was slightly slower. The surface test includes native computation and Python call overhead together. Batching cuts calls per five-expiry trial from five to one. The pilot also saves file reads, so its change cannot be attributed solely to the interface. Peak process RSS for the physical workload, including imports and path generation, fell from 344,960 to 231,224 KiB. Generation is excluded from elapsed event time. The result measures one observation design, not full-study runtime.

#### Repeat the workloads

Use fresh scratch directories in separate checkouts. Follow [the build instructions](../README.md#reproduce). Time each command separately with a monotonic wall clock. The last two commands need the audited January and February 2019 files. New library and source fingerprints invalidate prior history checkpoints. Preserve older archives separately.

```bash
export OPENBLAS_NUM_THREADS=1
scratch/build/price 100 100 95 105 .03 .01 .2 1 21 65536 42
scratch/build/heston qem 100 .03 .01 1 .04 2 .04 .3 -.7 84 32768 42 --barriers 100 3 5 10
python -B -m research.pricing.benchmark scratch/full/panel.csv
python -B -m research.monitoring.probabilities scratch/full/panel.csv public
python -B -m research.calibration.calibrate scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.calibration.history scratch/full/panel.csv --options "$archive" --pilot --workers 2
```

For the event microbenchmark, build History from the frozen panel and take the 2 January 2019 origin. Generate 4,096 paths per simulated family for 252 sessions with the default seed. Time materialising History.events with 5, 10, 15, 20 and 30 percent levels, daily offsets 0 through 251 and every fifth offset from 1 through 251. For the surface control, bind predict once using 192 nodes, maturities 30, 60, 90, 180 and 270 days, each with 60 equally spaced log strikes from −0.08 to 0.08, forward 3,000 and discount 0.99. Use parameters (0.04, 2, 0.04, 0.3, −0.7). The single strike uses log strike zero and 0.1 years.

#### Verification

The public forecast run matched all 33,880 event rows and all summary files byte for byte between builds. The four-date pilot reproduced the complete fits CSV, including 24 attempts with zero failures. The separate 40-session history pilot reproduced all CSV outputs with 80 attempts and zero failures. The two BS runs produced identical benchmark files, 77 of 80 covered intervals and zero maximum pathwise parity error. Relative to the older published CSV, maximum continuous price movement was 1.39e−17. Retain the published evidence. The original 132 monthly chain files were unavailable for a full refit. The historical register still has 7 checked, 14 limited and 1 open decision.

Use a separate build for native diagnostics. GCC and Clang targets enable Wall, Wextra and Wpedantic in ordinary builds too.

```bash
cmake -S . -B scratch/sanitize -DCMAKE_BUILD_TYPE=Debug -DBARRIER_SANITIZERS=ON
cmake --build scratch/sanitize --parallel
ctest --test-dir scratch/sanitize --output-on-failure
```

On the review host GCC used an additional -no-pie executable linker flag. AddressSanitizer and UndefinedBehaviorSanitizer passed the native suite and a separate smoke check of both new library calls. LeakSanitizer could not inspect processes under the host tracer and was disabled on that host only.

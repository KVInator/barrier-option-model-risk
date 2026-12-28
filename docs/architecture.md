# Repository architecture

[Notebook](../notebooks/barrier_option_model_risk.ipynb) · [Execution guide](release.md) · [Evidence fingerprints](../config/evidence.json)

The package root defines the relative native build directory shared by the runners. The main interfaces are `research.preflight`, `research.release` and `research.workbook`. Run commands from the repository root. To migrate a former command, look up the old stem below and prefix the new module with `research.`. For example, use `python -B -m research.data.audit`. The former refinement command becomes `python -B -m research.calibration.quadrature --controls`. The default quadrature command runs the stress grid. Add `--options` for the December holdout instead.

## Following a result

| Question | Inputs and calculation | Published checks |
|---|---|---|
| Which observations qualify? | Public OHLC, index closes and prior rates form the panel. Private chains add parity and carry diagnostics. | [Full audit](../evidence/full) and small [pilot](../evidence/pilot.json) and [quality](../evidence/pilot-quality.json) checks |
| Which paths touch? | Lagged fits use the panel. First passage, terminal exceedance and conditional payoff use different events. | [Returns](../evidence/returns), [passage](../evidence/passage), public and matched probability studies |
| How much comes from the estimator? | Closed form, independent quadrature and QuantLib constrain Monte Carlo comparisons at matching monitoring conventions. | Pricing, convergence and Heston controls |
| Which contracts enter history? | Contracts and reconciliation establish the unified baseline. History, review and quote refits determine the population. | [Eligible population](../evidence/population), [date ledger](../evidence/price_review/ledger.csv) and [stability](../evidence/stability) |
| How large are price and risk differences? | Repricing feeds attribution and the fixed Greek design. Separate draws, mesh controls and surface recalibration test sensitivity. | [Attribution](../evidence/attribution), [Greek exceptions](../evidence/closure/register.csv) and [robustness](../evidence/robustness) |
| Which findings survive challenge? | Calendar alignment and independent replays challenge the probability comparison. The register checks published summaries. | [Calendar](../evidence/calendar) and [register](../evidence/challenge/register.csv) |

## Boundaries

- The data package owns the fixed snapshot dates and historical XNYS range. The audit still checks its own exact session window. Fixed study dates no longer depend on loading the plotting or pricing engine.
- The QuantLib reference, probability inversion and native Fourier implementation remain independent. The two reference engines return results in input order. The batched calibration engine still requires sorted maturities.
- Archive reconciliation reads historical exports. Quote review rebuilds private strikes. Payoff review draws new paths. Keep their input permissions and numerical tolerances separate.
- Risk design supplies contracts, seeds and budgets to simulation and reporting. Repeated draws, time refinements and mesh checks probe separate error sources. Attribution uses its own historical sample and dependence corrections.
- Repricing fingerprints nested source files. Historical calibration and Greek jobs fingerprint their specific implementation inputs. Preserve previous scratch workspaces before recalculation. For stale monthly checkpoints, inspect the reported identity change and use a new workspace or the relevant command's `--fresh` option. Release replays use isolated directories under `scratch/release`. Keep published evidence unchanged.

## Verification against dfdd788

On Linux, both layouts passed the native and Python suites. The new regression also covers interleaved maturities with duplicate index labels. All 243 published files kept their original fingerprints.

- The original panel reproduced 33,880 public probability rows on 253 dates. Maximum absolute Brier movement was 1.11 × 10⁻¹⁶. Monte Carlo benchmark prices were unchanged and pathwise parity error was zero.
- January and February 2019 produced 80 direct calibration matches over 40 sessions. This sample does not establish fresh calibration across the remaining 130 months.
- Five Greek jobs reproduced 11,208 estimates. Compared with an older local cache, the largest change in a reference value was 2.12 × 10⁻¹⁰ or less. Rebuilding the eight reports from the same estimates with the original code in the same environment produced identical CSV bytes.
- The notebook ran in published and interactive modes with embedded execution. The latter used 25% volatility. The full private notebook run and macOS verification remain separate checks.

## Module inventory

The first 88 rows trace the original Python files at `dfdd788`. The following rows describe shared calculations and the native interface. Retain includes mechanical relocations. Refactor changes responsibilities or shared inputs. Consolidate combines a repeated calculation or command. Of the original files, 57 retain their responsibilities, 25 are refactored and six share consolidated logic. No independent study was retired. Eight package initialisers group the implementations. The evidence column identifies the principal study supported by each module, including consumers and checks. Some published results came from archived runs. The import column includes subprocess targets and omits third-party packages.

| Former stem | Decision | Current module | Direct project dependencies | Evidence |
|---|---|---|---|---|
| `__init__` | Retain | [`__init__`](../research/__init__.py) | None | Repository |
| `calibrate` | Refactor | [`calibration.calibrate`](../research/calibration/calibrate.py) | package root, calibration.reference, data.carry, data.chains, data.market, data.quality, data.sessions | [calibration](../evidence/calibration) |
| `challenge` | Refactor | [`calibration.challenge`](../research/calibration/challenge.py) | calibration.calibrate, calibration.reference | [historical_review](../evidence/historical_review) |
| `fit_review` | Refactor | [`calibration.fit_review`](../research/calibration/fit_review.py) | calibration.calibrate, calibration.challenge, data.chains, data.sessions, pricing.model_risk, pricing.reference | [stability](../evidence/stability) |
| `historical_review` | Retain | [`calibration.historical_review`](../research/calibration/historical_review.py) | calibration.calibrate, data.market | [historical_review](../evidence/historical_review) |
| `history` | Refactor | [`calibration.history`](../research/calibration/history.py) | package root, calibration.calibrate, data.chains, data.market, data.sessions | [history](../evidence/history) |
| `identification` | Refactor | [`calibration.identification`](../research/calibration/identification.py) | calibration.calibrate, calibration.stability, data.chains, data.market, data.sessions | [stability](../evidence/stability) |
| `population` | Retain | [`calibration.population`](../research/calibration/population.py) | calibration.calibrate, calibration.historical_review, data.market | [population](../evidence/population) |
| `recheck` | Consolidate | [`calibration.quadrature`](../research/calibration/quadrature.py) | calibration.calibrate, calibration.reference, calibration.validation, data.chains, data.sessions | [validation](../evidence/validation) |
| `refinement` | Consolidate | [`calibration.quadrature`](../research/calibration/quadrature.py) | calibration.calibrate, calibration.reference, calibration.validation, data.chains, data.sessions | [validation](../evidence/validation) |
| `review_quotes` | Refactor | [`calibration.review_quotes`](../research/calibration/review_quotes.py) | calibration.calibrate, calibration.challenge, calibration.historical_review, calibration.reference, data.chains, data.market, data.sessions | [historical_review](../evidence/historical_review) |
| `stability` | Retain | [`calibration.stability`](../research/calibration/stability.py) | package root, calibration.fit_review | [stability](../evidence/stability) |
| `validation` | Refactor | [`calibration.validation`](../research/calibration/validation.py) | calibration.calibrate, calibration.reference, data.chains, data.market, data.sessions | [validation](../evidence/validation) |
| `audit` | Retain | [`data.audit`](../research/data/audit.py) | data.carry, data.chains, data.download, data.market | [full](../evidence/full) |
| `carry` | Retain | [`data.carry`](../research/data/carry.py) | data.market | [full](../evidence/full) |
| `chains` | Retain | [`data.chains`](../research/data/chains.py) | data.market | [full](../evidence/full) |
| `diagnose` | Retain | [`data.diagnose`](../research/data/diagnose.py) | data.market, data.quality, visualisation.carry_plot | [full](../evidence/full) |
| `download` | Retain | [`data.download`](../research/data/download.py) | data.market | [full](../evidence/full) |
| `market` | Retain | [`data.market`](../research/data/market.py) | None | [full](../evidence/full) |
| `quality` | Retain | [`data.quality`](../research/data/quality.py) | None | [full](../evidence/full) |
| `regimes` | Consolidate | [`data.sessions`](../research/data/sessions.py) | None | [contracts](../evidence/contracts) |
| `evaluate` | Retain | [`distributions.evaluate`](../research/distributions/evaluate.py) | distributions.families | [returns](../evidence/returns) |
| `distributions` | Retain | [`distributions.families`](../research/distributions/families.py) | None | [returns](../evidence/returns) |
| `barriers` | Retain | [`distributions.first_passage`](../research/distributions/first_passage.py) | None | [passage](../evidence/passage) |
| `forecast` | Retain | [`distributions.forecast`](../research/distributions/forecast.py) | distributions.families | [returns](../evidence/returns) |
| `passage` | Retain | [`distributions.passage`](../research/distributions/passage.py) | data.market, distributions.families, distributions.first_passage, visualisation.passage_plot | [passage](../evidence/passage) |
| `returns` | Retain | [`distributions.returns`](../research/distributions/returns.py) | None | [returns](../evidence/returns) |
| `study` | Retain | [`distributions.study`](../research/distributions/study.py) | data.market, distributions.evaluate, distributions.forecast, distributions.returns, visualisation.forecasts | [returns](../evidence/returns) |
| `calendar_check` | Retain | [`monitoring.calendar_check`](../research/monitoring/calendar_check.py) | package root, data.market, monitoring.hit_matching | [challenge](../evidence/challenge) |
| `calendar_closure` | Retain | [`monitoring.calendar_closure`](../research/monitoring/calendar_closure.py) | data.market, monitoring.calendar_check, monitoring.calendar_effects, monitoring.calendar_replay, monitoring.expiry_review | [calendar](../evidence/calendar) |
| `calendar_effects` | Retain | [`monitoring.calendar_effects`](../research/monitoring/calendar_effects.py) | None | [calendar](../evidence/calendar) |
| `calendar_replay` | Retain | [`monitoring.calendar_replay`](../research/monitoring/calendar_replay.py) | monitoring.calendar_check, pricing.reference | [calendar](../evidence/calendar) |
| `expiry_review` | Retain | [`monitoring.expiry_review`](../research/monitoring/expiry_review.py) | data.chains, data.market, monitoring.calendar_replay | [calendar](../evidence/calendar) |
| `hit_matching` | Retain | [`monitoring.hit_matching`](../research/monitoring/hit_matching.py) | data.market, monitoring.physical, pricing.reference, native | [probability-pilot](../evidence/probability-pilot) |
| `passage_scores` | Retain | [`monitoring.passage_scores`](../research/monitoring/passage_scores.py) | monitoring.physical, risk.dependence | [probability-public](../evidence/probability-public) |
| `physical` | Retain | [`monitoring.physical`](../research/monitoring/physical.py) | package root, distributions.families, distributions.first_passage | [probability-public](../evidence/probability-public) |
| `probabilities` | Retain | [`monitoring.probabilities`](../research/monitoring/probabilities.py) | data.market, monitoring.hit_matching, monitoring.passage_scores, monitoring.physical | [probability-pilot](../evidence/probability-pilot) |
| `probability_review` | Retain | [`monitoring.probability_review`](../research/monitoring/probability_review.py) | data.market, monitoring.passage_scores, monitoring.physical, risk.dependence | [challenge](../evidence/challenge) |
| `tail_check` | Retain | [`monitoring.tail_check`](../research/monitoring/tail_check.py) | data.market, monitoring.passage_scores, monitoring.physical | [challenge](../evidence/challenge) |
| `preflight` | Retain | [`preflight`](../research/preflight.py) | package root, native | Repository |
| `barrier_report` | Retain | [`pricing.barrier_report`](../research/pricing/barrier_report.py) | None | [repricing](../evidence/repricing) |
| `baseline` | Retain | [`pricing.baseline`](../research/pricing/baseline.py) | data.market | [unified](../evidence/unified) |
| `benchmark` | Refactor | [`pricing.benchmark`](../research/pricing/benchmark.py) | package root, data.market, data.sessions, pricing.reference, visualisation.pricing_plot | [pricing](../evidence/pricing) |
| `comparison` | Retain | [`pricing.comparison`](../research/pricing/comparison.py) | calibration.calibrate, calibration.reference, pricing.reference, native | [barriers](../evidence/barriers) |
| `contracts` | Refactor | [`pricing.contracts`](../research/pricing/contracts.py) | calibration.calibrate, calibration.reference, data.chains, data.market, data.sessions, pricing.baseline, pricing.reference, native | [contracts](../evidence/contracts) |
| `convergence` | Retain | [`pricing.convergence`](../research/pricing/convergence.py) | package root, data.market, data.sessions, pricing.benchmark, pricing.reference | [convergence](../evidence/convergence) |
| `heston` | Retain | [`pricing.heston`](../research/pricing/heston.py) | package root, data.market, data.sessions, pricing.benchmark | [heston](../evidence/heston) |
| `historical_barriers` | Refactor | [`pricing.historical_barriers`](../research/pricing/historical_barriers.py) | package root, calibration.calibrate, data.chains, data.market, data.sessions, pricing.barrier_report, pricing.contracts, pricing.reprice, native | [repricing](../evidence/repricing) |
| `model_risk` | Retain | [`pricing.model_risk`](../research/pricing/model_risk.py) | calibration.calibrate, data.market, data.sessions, pricing.benchmark, pricing.comparison, native | [barriers](../evidence/barriers) |
| `reference` | Retain | [`pricing.reference`](../research/pricing/reference.py) | None | [pricing](../evidence/pricing) |
| `reprice` | Refactor | [`pricing.reprice`](../research/pricing/reprice.py) | package root, calibration.calibrate, calibration.reference, pricing.contracts, native | [repricing](../evidence/repricing) |
| `release` | Refactor | [`release`](../research/release.py) | package root, calibration.fit_review, calibration.history, data.chains, data.market, monitoring.probabilities, pricing.benchmark, workbook | Repository |
| `attribution` | Retain | [`risk.attribution`](../research/risk/attribution.py) | risk.attribution_sample, risk.dependence | [attribution](../evidence/attribution) |
| `historical_sample` | Retain | [`risk.attribution_sample`](../research/risk/attribution_sample.py) | data.market, pricing.barrier_report, validation.payoff_review, validation.reconcile_prices | [attribution](../evidence/attribution) |
| `close_greeks` | Retain | [`risk.close_greeks`](../research/risk/close_greeks.py) | risk.residual | [closure](../evidence/closure) |
| `delta_review` | Retain | [`risk.delta_review`](../research/risk/delta_review.py) | risk.risk_design, risk.stencils | [greeks](../evidence/greeks) |
| `dependence` | Retain | [`risk.dependence`](../research/risk/dependence.py) | None | [attribution](../evidence/attribution) |
| `greek_replay` | Retain | [`risk.greek_replay`](../research/risk/greek_replay.py) | package root, risk.risk_design, risk.stencils, native | [greek_review](../evidence/greek_review) |
| `greek_review` | Retain | [`risk.greek_review`](../research/risk/greek_review.py) | data.market, risk.risk_tables | [greek_review](../evidence/greek_review) |
| `historical_risk` | Refactor | [`risk.historical_risk`](../research/risk/historical_risk.py) | package root, data.market, risk.risk_design, risk.risk_tables, risk.stencils, native | [greeks](../evidence/greeks) |
| `residual` | Retain | [`risk.residual`](../research/risk/residual.py) | risk.greek_replay, risk.risk_design, risk.stencils | [residual](../evidence/residual) |
| `risk_design` | Refactor | [`risk.risk_design`](../research/risk/risk_design.py) | data.market, risk.stencils | [greeks](../evidence/greeks) |
| `risk_exhibits` | Retain | [`risk.risk_exhibits`](../research/risk/risk_exhibits.py) | risk.risk_design | [greeks](../evidence/greeks) |
| `risk_tables` | Refactor | [`risk.risk_tables`](../research/risk/risk_tables.py) | calibration.calibrate, pricing.reference, risk.risk_design, risk.stencils | [greeks](../evidence/greeks) |
| `stencils` | Retain | [`risk.stencils`](../research/risk/stencils.py) | package root, native | [greeks](../evidence/greeks) |
| `surface_risk` | Refactor | [`risk.surface_risk`](../research/risk/surface_risk.py) | calibration.calibrate, calibration.reference, data.market, data.sessions, risk.greek_review, risk.risk_design, risk.stencils | [greeks](../evidence/greeks) |
| `budget` | Retain | [`validation.budget`](../research/validation/budget.py) | data.market, validation.replicas | [robustness](../evidence/robustness) |
| `inputs` | Refactor | [`validation.carry_sensitivity`](../research/validation/carry_sensitivity.py) | calibration.calibrate, pricing.model_risk, pricing.reference, validation.replicas | [robustness](../evidence/robustness) |
| `coupled` | Refactor | [`validation.coupled`](../research/validation/coupled.py) | package root, calibration.calibrate, data.sessions, validation.replicas | [robustness](../evidence/robustness) |
| `decision` | Retain | [`validation.gap_plot`](../research/validation/gap_plot.py) | validation.replicas | [robustness](../evidence/robustness) |
| `knockout_check` | Retain | [`validation.knockout_check`](../research/validation/knockout_check.py) | package root, calibration.calibrate, pricing.historical_barriers | [repricing](../evidence/repricing) |
| `mesh` | Refactor | [`validation.mesh`](../research/validation/mesh.py) | package root, calibration.calibrate, data.sessions, pricing.reference, validation.replicas | [robustness](../evidence/robustness) |
| `payoff_review` | Refactor | [`validation.payoff_review`](../research/validation/payoff_review.py) | calibration.calibrate, data.chains, data.market, data.sessions, pricing.contracts, validation.reconcile_prices, native | [price_review](../evidence/price_review) |
| `replay` | Refactor | [`validation.platform_replay`](../research/validation/platform_replay.py) | calibration.calibrate, pricing.comparison, validation.replicas | [robustness](../evidence/robustness) |
| `reconcile_prices` | Retain | [`validation.reconcile_prices`](../research/validation/reconcile_prices.py) | data.market, pricing.barrier_report | [price_review](../evidence/price_review) |
| `reconciliation` | Retain | [`validation.reconciliation`](../research/validation/reconciliation.py) | calibration.calibrate, calibration.quadrature, data.market, pricing.contracts | [reconciliation](../evidence/reconciliation) |
| `replicas` | Refactor | [`validation.replicas`](../research/validation/replicas.py) | calibration.calibrate, data.sessions, native | [robustness](../evidence/robustness) |
| `robustness` | Refactor | [`validation.robustness`](../research/validation/robustness.py) | pricing.contracts, validation.budget, validation.carry_sensitivity, validation.coupled, validation.gap_plot, validation.mesh, validation.platform_replay, validation.replicas, validation.shocks | [robustness](../evidence/robustness) |
| `shocks` | Refactor | [`validation.shocks`](../research/validation/shocks.py) | package root, calibration.calibrate, validation.replicas | [robustness](../evidence/robustness) |
| `validation_register` | Retain | [`validation.validation_register`](../research/validation/validation_register.py) | data.market | [challenge](../evidence/challenge) |
| `attribution_plots` | Retain | [`visualisation.attribution_plots`](../research/visualisation/attribution_plots.py) | None | [attribution](../evidence/attribution) |
| `barrier_plot` | Retain | [`visualisation.barrier_plot`](../research/visualisation/barrier_plot.py) | None | [barriers](../evidence/barriers) |
| `figure` | Retain | [`visualisation.carry_plot`](../research/visualisation/carry_plot.py) | None | [full](../evidence/full) |
| `plots` | Consolidate | [`visualisation.forecasts`](../research/visualisation/forecasts.py) | distributions.families, visualisation.export | [returns](../evidence/returns) |
| `notebook_figures` | Retain | [`visualisation.notebook_figures`](../research/visualisation/notebook_figures.py) | data.market, pricing.reference | [passage](../evidence/passage) |
| `passage_plot` | Consolidate | [`visualisation.passage_plot`](../research/visualisation/passage_plot.py) | visualisation.export | [passage](../evidence/passage) |
| `pricing_plot` | Consolidate | [`visualisation.pricing_plot`](../research/visualisation/pricing_plot.py) | visualisation.export | [pricing](../evidence/pricing) |
| `workbook` | Refactor | [`workbook`](../research/workbook.py) | package root, calibration.calibrate, calibration.validation, data.audit, data.diagnose, data.download, data.market, distributions.passage, distributions.study, pricing.benchmark, pricing.convergence, pricing.heston, pricing.model_risk, validation.robustness | Repository |
| `Shared SVG output` | Consolidate | [`visualisation.export`](../research/visualisation/export.py) | None | [pricing](../evidence/pricing) |
| `QuantLib controls` | Refactor | [`calibration.reference`](../research/calibration/reference.py) | None | [validation](../evidence/validation) |
| `native` | Shared | [`native`](../research/native.py) | package root | [Paired valuation and controls](native.md) |

## Native inputs

CMake owns the build graph. The pricing library links the model, analytical, simulation and monitored kernels. The Fourier and physical shared libraries use NumPy bindings. The [barrier library](native.md) accepts arrays through ctypes. Standalone executables retain their tabular interfaces.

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

## Notebook dependencies

One-based cell positions include Markdown. Earlier cells supply names referenced in code. Paths refer to published mode. The setup cell also checks the workbook manifests and validation register. The last cell runs the optional experiment in interactive mode.

| Cell | Earlier cells | Imports and direct inputs |
|---|---|---|
| 3 | None | Experiment settings |
| 4 | 3 | validation.validation_register, visualisation.notebook_figures, workbook, [full/diagnostics.json](../evidence/full/diagnostics.json), [full/summary.json](../evidence/full/summary.json), [pricing/run.json](../evidence/pricing/run.json) |
| 6 | 4 | [passage/rebased.csv](../evidence/passage/rebased.csv) |
| 9 | 4, 6 | Earlier cell values |
| 13 | 4 | [passage/crossings.csv](../evidence/passage/crossings.csv), [returns/descriptive.csv](../evidence/returns/descriptive.csv) |
| 15 | 4, 13 | Earlier cell values |
| 19 | 4 | [returns/paired.csv](../evidence/returns/paired.csv) |
| 21 | 4 | [challenge/paired.csv](../evidence/challenge/paired.csv), [challenge/physical_scores.csv](../evidence/challenge/physical_scores.csv) |
| 23 | 4, 21 | Earlier cell values |
| 25 | 4 | [challenge/measures.csv](../evidence/challenge/measures.csv) |
| 30 | 4 | pricing.reference, [pricing/prices.csv](../evidence/pricing/prices.csv) |
| 32 | 4, 30 | [convergence/summary.csv](../evidence/convergence/summary.csv), [robustness/monitoring.csv](../evidence/robustness/monitoring.csv) |
| 37 | 4 | [historical_review/overall.csv](../evidence/historical_review/overall.csv), [validation/snapshots.csv](../evidence/validation/snapshots.csv) |
| 39 | 4, 37 | Earlier cell values |
| 42 | 4 | [heston/vanilla.csv](../evidence/heston/vanilla.csv) |
| 46 | 4 | [attribution/samples.csv](../evidence/attribution/samples.csv) |
| 49 | 4 | [attribution/intervals.csv](../evidence/attribution/intervals.csv) |
| 52 | 4 | [challenge/payoff.csv](../evidence/challenge/payoff.csv) |
| 54 | 4, 52 | [attribution/regime.csv](../evidence/attribution/regime.csv), [robustness/budget.csv](../evidence/robustness/budget.csv) |
| 59 | 4, 30 | Earlier cell values |
| 61 | 4, 59 | Earlier cell values |
| 63 | 4 | [closure/register.csv](../evidence/closure/register.csv), [greeks/delta.csv](../evidence/greeks/delta.csv), [robustness/greeks.csv](../evidence/robustness/greeks.csv) |
| 66 | 4 | [closure/shifts.csv](../evidence/closure/shifts.csv) |
| 70 | 4 | [calendar/gaps.csv](../evidence/calendar/gaps.csv), [calendar/replay.csv](../evidence/calendar/replay.csv), [calendar/sensitivity.csv](../evidence/calendar/sensitivity.csv) |
| 77 | 3, 4, 30 | calibration.calibrate, pricing.model_risk, pricing.reference, workbook, [barriers/runs.csv](../evidence/barriers/runs.csv) |

# Reproducing the study

[Execution and verification](#execution-and-verification)

[Evidence catalogue](evidence.md) · [References](references.md) · [Reproduction](reproduction.md)

Start with the offline check. Published mode uses tracked results. Interactive mode also requires a compiled engine. A fresh historical estimate requires the original inputs and their licences.

A checkout with existing monthly caches can fail the source identity check after paths change. Preserve those caches. Use a clean checkout for a fresh run or review the affected command’s `--fresh` option. Changing the hash in a saved checkpoint invalidates the provenance check.

## Execution and verification

The release checks separate three questions. Do the published tables agree internally? Can the algorithms reproduce them on the original inputs? Do the resulting comparisons justify a pricing or hedging claim? Each requires different evidence.

### Clean checkout

Run from an empty parent directory on Linux or macOS with Python 3.12, CMake and a C++ compiler. For offline inspection the Python dependencies and tracked files suffice.

```bash
git clone https://github.com/KVInator/barrier-option-model-risk.git
cd barrier-option-model-risk
python3.12 -m venv .venv
source .venv/bin/activate
export OPENBLAS_NUM_THREADS=1
python -m pip install -r requirements.txt
python -m pip check
python -m pip install 'cmake>=3.20'
python -B -m research.preflight
python -B -m research.release offline
python -B -m research.release published
cmake -S . -B scratch/build -DCMAKE_BUILD_TYPE=Release
cmake --build scratch/build --parallel 4
python -B -m research.preflight --built && ctest --test-dir scratch/build --output-on-failure
python -B -m unittest discover -s research/validation/tests
python -B -m research.release interactive
python -B -m research.release interactive --volatility 0.25
```

After updating an existing checkout, rerun `python -m pip install -r requirements.txt` in the active environment. Preflight checks each direct dependency for the pinned version and a successful import. Both notebook modes repeat this check before execution. The default notebook check starts ipykernel with the Python interpreter running the release command. Where local sockets are disabled, append `--embedded` to either notebook command to evaluate the cleared cells in a fresh IPython process. This exercises cell logic without testing kernel transport or browser layout. The runner applies changes in memory to the first code cell. At volatility 0.20 and 0.25 the continuous vanilla call changes from 9.22701 to 11.12376. The calibrated snapshot and historical tables stay fixed. The verifier cannot invoke the notebook's full mode.

### Notebook controls

In the [first code cell](../notebooks/barrier_option_model_risk.ipynb), choose a mode and restart the kernel before running all cells. The final line must identify the expected mode by its recorded or new result label. Check the configuration fingerprint near the top before comparing runs.

- **Published** loads the illustrated down-and-out call from the verified snapshot. Change `history` to inspect other samples. Scenario edits take effect in interactive or full mode.
- **Interactive** runs the C++ engine. The base case drives the paths, spot and volatility grids, monitoring comparisons and stresses. The alternative changes only the comparison rows. Set `alternative = {}` to omit those rows. Both contracts share the simulation budget.
- **Full** also runs the stages listed in `reproduction` in the final chapter. Set `archive` to the licensed directory and `panel` to the audited CSV. Keep `budget="pilot"` for January and February 2019 or select `"full"` for 2013–2023. Choose 1–8 workers for calibration and repricing. The probability program has its own fixed 4,096-path design. Changing the illustrative path count leaves these historical budgets intact.

Use annual decimal rates and volatility, calendar days and absolute spot units. Heston initial and long-run values are **variances**. A Feller violation triggers a warning about variance reaching zero. Inspect refinement and scheme dependence in that case. Both the starting and stressed correlations must lie in [−1, 1]. Spot and volatility bumps must leave all evaluated levels positive.

The daily approximation uses the nearest whole number of sessions at 252 per year, with a minimum of one. The default grid has two steps per session. Explicit steps must be a multiple of the session count. Weekly includes every fifth session and expiry. Dense checks every step. For a custom example choose 30 days, 42 steps and `schedule = dict(monitoring="custom", custom=(4, 12, 42))`. Increasing refinement preserves these three times. Entry is always checked. Dense observation approximates continuous monitoring and remains sensitive to step count.

Use 2–65,536 paths and 1–4,096 base steps. Refinement factors start at one and increase strictly. The largest refined grid may contain at most 100,000 steps. Paths times base steps times the sum of factors cannot exceed 100 million. These bounds apply before repeating the calculations across the risk grids. The default 4,096 paths can give noisy Gamma estimates. Compare bump sizes and repeat with another seed before interpreting a sign change.

Historical date bounds select point-objective fits. VIX band and schedule select an aggregate regime table. Direction, right, leg, schedule and distance select a separate contract table. These aggregates cannot identify a joint date-by-regime-by-contract sample.

**Historical stages.** Keep the order `("calibration", "pricing", "probabilities")`. Omit stages to narrow the replay, retaining pricing whenever probabilities are requested. The notebook checks panel and archive fingerprints before launching historical jobs. Calibration compares fresh fits to the reference. Pricing uses the frozen fit population, checks the core count and payoff identities, and produces the monthly paths used by probabilities. The final chapter displays local summaries separately. Each replay retains logs and checkpoints in its own directory under `scratch/notebook-runs`. The workspace links to local source, evidence and build directories. Keep it local.

**Exports.** Set `export = True` to write a new directory containing scenario CSVs, the selected historical tables, any replay summaries and numbered figures. The final `run.json` records the effective configuration, Python version, evidence inventory hash, native library hash where applicable and a digest of each exported file. Never put private archive paths in a notebook you intend to commit.

### Frozen and refreshed inputs

For a new data vintage, run `python -B -m research.data.download` and `python -B -m research.data.audit` in a fresh clone. Inspect scratch/public/summary.json for provider hashes. Preserve the original panel. A changed vintage requires its own analysis. The release controls require the panel fingerprint in [the original population](../evidence/population/run.json). Either the public or full audit panel works if its bytes agree.

```bash
panel=scratch/public/panel.csv
python -B -m research.release public --panel "$panel"
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.release pilot --panel "$panel" --options "$archive"
python -B -m research.release history --panel "$panel" --options "$archive"
```

The last two commands require licensed chains. Pilot uses January and February 2019. History uses all 132 months. Missing files stop before calibration. Archive inspection checks each monthly digest and dimensions. Numeric replays retain separate workspaces in scratch/release by mode. Repeat the same command to reuse validated monthly checkpoints. Preserve a copy before changing code or binaries. Avoid concurrent runs of the same mode. Keep terminal logs for comparison.

### Acceptance and challenge

* The [file inventory](../research/config/evidence.json) covers the tracked evidence directory. Missing, new and altered files fail. The inventory must be reviewed against a trusted Git revision. A matching hash establishes identity only.
* Offline checks reconcile the 2,768-session ledger with 2,715 eligible calibration dates and 2,670 priced dates. They reconstruct the means of 48 equally populated cells over 128,160 rows. They check the hit probability differences, calendar changes and activation plus conditional payoff on common support. Excluded and sparse observations remain material to interpretation.
* For zero rebates each simulated payoff belongs to exactly one leg. Summing in and out must recover vanilla within 1e-10. Discrete knock-in values cannot exceed continuously monitored values under the same dynamics. Compare like monitoring rules. Require analytical error below 1e-10, discrete refinement below 1e-8 and zero reported pathwise error. Flag MC movement over six combined standard errors plus 1e-10. This is a regression screen with potentially shared streams, not a confidence interval.
* Public forecast outcomes must agree within 1e-12. Brier movement above each model's [previous platform maximum](../evidence/validation/challenge/platform.csv) plus 1e-10 requires investigation. This empirical envelope does not establish predictive superiority.
* Pilot checks 80 keyed fits, sample counts, status, five parameters and held-out metrics. History checks 5,432 attempts including two auxiliary floor stresses. Compare all 5,430 standard keys against the frozen parameter populations. Six historical exceptions require independent verification. Floating fit comparisons use 1e-7 absolute plus 1e-5 relative as review thresholds for optimizer drift. Investigate alternate optima by repricing. This control does not replay later recovery fits or the entire historical exotic grid.

### Independent reading of the findings

The [matched scores](../evidence/validation/challenge/paired.csv) give a Johnson SU EWMA minus Student EWMA Brier difference of −0.000719 with a 21-session block interval [−0.001319, −0.000152]. Omitting 2020 gives −0.000229 [−0.000679, 0.000258]. The advantage depends on sample composition. Heavy-tailed log innovations can model bounded events without supplying a finite exponential moment for stock pricing.

The [daily downside comparison](../evidence/validation/challenge/measures.csv) at 5% gives a 4.729 percentage point gap between Heston and Black–Scholes. Those are risk-neutral probabilities. A realised frequency of 14.46% cannot rank the two pricing models. The 87-date calendar check is a subset. Only 24 of 40 selected model gaps cleared the [numerical screen](../evidence/validation/challenge/budget.csv). No traded exotic quotes establish a market pricing error. Two upper knockout call Gamma cases remain open. See the [restrictions](validation.md#evidence-and-use-restrictions) before using sensitivities.

### Verification record

The 19-chapter notebook ran in a clean source tree on Linux x86-64 with Python 3.12.16, GCC 14.2 and one OpenBLAS thread. Published mode ran before compilation. Kernel socket creation was blocked, so these measurements cover embedded execution. They exclude installation and compilation.

| Notebook run | Wall time | Peak process RSS |
|---|---:|---:|
| Published | 12.22 s | 253,756 KiB |
| Interactive, default | 23.40 s | 251,396 KiB |
| Interactive, 25% volatility | 27.61 s | 251,104 KiB |

These are single observations. Earlier Mac runs took about nine minutes for historical calibration, 23 minutes for repricing and two minutes for matched probabilities. The combined licensed notebook workflow still needs a timed run with the original archive.

These historical resource measurements used a clean local mirror on Linux x86-64 with Python 3.12.16, GCC 14.2 and one OpenBLAS thread. Direct GitHub TLS verification was unavailable on that host.

| Check | Observed result |
|---|---|
| Public verification on frozen panel | 115.87 s, peak RSS 298,264 KiB |
| BS benchmark | 5.27 s, maximum analytical error 3.20e−14, 77/80 intervals covering, identical MC prices |
| Physical forecasts | 110.10 s, 33,880 rows, maximum Brier movement 1.11e−16 over 1,280 cells |
| Two-month private calibration | 22.06 s with two workers, 40 sessions, 80 successful fits |

Times are individual wall-clock observations. Linux child resource accounting reports the largest process peak, not concurrent aggregate memory. Forecast CSV bytes differed. The largest absolute skill change was 1.20e−10 rounded upward. The historical pilot added reference method and refinement diagnostics to the older schema. Shared numerical fields agreed.

### Cross-platform results and limits

The full Mac calibration archive reconciled to 5,424 direct comparisons and six verified recoveries. The subsequent pilot check reused two verified monthly checkpoints. Its 24 direct matches and 56 previously observed discrepancies produced `REPRODUCED WITH DRIFT`. See [fit stability](calibration.md#identification-and-reproducibility) for the acceptance rules, identification analysis and rare-event limitations.

On the same frozen fit pairs, Linux and macOS matched all 3,696 paired pricing rows by key and all payoff and switch counts exactly. The largest difference between platforms in an estimated price change was below 2.44e-15 per 100 spot. This checks the simulation implementation on these cases. The full private calibration was only run on macOS.

### Input recovery and diagnostics

For an offline restore, use `python -B -m research.data.download --frozen /path/to/original/scratch/raw`. All five files must match the original hashes. Preserve any conflicting cache separately. The Mac restore produced identical public and full panel fingerprints. Live requests encountered HTTP 403 from FRED and changed provider files. A new download may produce a different vintage. Never substitute zero for unavailable observations.

Read `scratch/release/MODE/status.json` first. Under that workspace, `scratch/history` or `scratch/history-pilot` contains keyed changes in `comparison-release.csv`, independent diagnostics in `recovery.json` when applicable and counts in `verdict.json`. New unexplained drift stops the run. Ignore stale diagnostics after an interrupted run.

### Regression coverage

Run the clean checkout commands above with testing enabled. The routine suite uses
tracked evidence and synthetic fixtures. It requires no market archive or network
access. Run the build first so native integration checks cannot be skipped.
Use verbose discovery to see each scenario and CTest to inspect the native cases.

```bash
python -B -m unittest discover -s research/validation/tests -v
ctest --test-dir scratch/build -N
```

For an engine-only installation use a separate build directory.

```bash
cmake -S . -B scratch/engine -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF
cmake --build scratch/engine --parallel 4
```

#### Coverage map

Names omit the common `test_` prefix and `.py` suffix. Each move keeps the
original test classes together with the checks for the same research question.

| Module | Methods | Scope and consolidation |
|---|---:|---|
| data | 9 | Market and calendar checks share the archive intake and session rules. |
| carry | 11 | Quality screens accompany forward and carry estimation. |
| distribution | 8 | Return fits and forecast scoring |
| passage | 9 | Scalar passage reference stays independent alongside rolling windows. |
| calendar_hits | 11 | Calendar closure and observation schedule checks cover the same event definition. |
| probabilities | 12 | Forecasts, hit matching and payoff attribution |
| probability_review | 7 | Validation register and replay checks preserve the exceptions behind the probability review. |
| calibrate | 11 | Fourier certification includes reference retries and the validation diagnostics. |
| history | 8 | Historical fits and their calibration challenges share a review boundary. |
| stability | 7 | Parameter drift and paired valuation |
| pricing | 9 | Analytical, Heston, mesh and convergence references retain separate implementations. |
| native | 7 | Compiled interface, shared paths and statistics |
| barriers | 5 | Cross-model comparisons |
| contracts | 14 | Baseline and reconciliation checks follow contract eligibility and selection. |
| repricing | 7 | Price review accompanies the historical repricing checks. |
| attribution | 20 | Four invalid block inputs and two population totals use named subtests. |
| path_risk | 19 | Job counts and seed separation use one job list. Annual totals and bootstrap checks share one annual table. |
| greek_review | 13 | Residual checks extend the sensitivity review with separate evidence directories. |
| risk | 6 | Risk estimates and robustness checks |
| scenario | 2 | Discrete quadrature, schedule, immediate activation and batch consistency |
| experiment | 3 | Configuration propagation, invalid inputs and numerical identities |
| notebook | 4 | Historical selections, export, missing archives and snapshot replay |
| workbook | 8 | Dependency and kernel checks share the notebook execution boundary. |
| notebook_figures | 5 | Figure inputs and displayed results |
| release | 9 | Evidence integrity, missing inputs and calibration recovery |

The four C++ programs cover numerical limits, monitored contracts, Heston
invariants and pricing invariants. Five rejection cases require exit code 1
and the expected diagnostic for mesh overflow, invalid correlation, negative
volatility, misaligned observations and an invalid risk grid. A crash or an
unrelated error must fail the check.

### Rebuild the README figures

From the repository root run `python -B -m research.release offline` followed by
`python -B -m research.visualisation.overview`. This redraws four PNGs in
[figures](figures) using the frozen path, quarterly gap and daily probability tables plus a fixed 30-day Black–Scholes put priced with QuantLib.
The path uses the notebook's payoff allocation. Font rendering can vary by platform.

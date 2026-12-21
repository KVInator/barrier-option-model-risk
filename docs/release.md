# Can another researcher reproduce the study?

The release checks separate three questions. Do the published tables agree internally? Can the algorithms reproduce them on the original inputs? Do the resulting comparisons justify a pricing or hedging claim? Each requires different evidence.

## Clean checkout

Run from an empty parent directory on Linux or macOS with Python 3.12, CMake and a C++ compiler. For offline inspection the Python dependencies and tracked files suffice.

```bash
git clone https://github.com/KVInator/barrier-option-model-risk.git
cd barrier-option-model-risk
python3.12 -m venv .venv
source .venv/bin/activate
export OPENBLAS_NUM_THREADS=1
python -m pip install -r requirements.txt -r config/notebook.txt
python -m pip check
python -m pip install 'cmake>=3.20'
python -B -m research.preflight
python -B -m research.release offline
python -B -m research.release published
cmake -S . -B scratch/build -DCMAKE_BUILD_TYPE=Release
cmake --build scratch/build --parallel 4
python -B -m research.preflight --built && ctest --test-dir scratch/build --output-on-failure
python -B -m unittest discover -s .tests
python -B -m research.release interactive
python -B -m research.release interactive --volatility 0.25
```

The default notebook check uses nbclient and a Python kernel. Where local sockets are disabled, append `--embedded` to either notebook command to evaluate the cleared cells in a fresh IPython process. This exercises cell logic without testing kernel transport or browser layout. The runner applies changes in memory to the first code cell. At volatility 0.20 and 0.25 the continuous vanilla call changes from 9.22701 to 11.12376. The calibrated snapshot and historical tables stay fixed. The verifier cannot invoke the notebook's full mode.

## Frozen and refreshed inputs

For a new data vintage, run `python -B -m research.download` and `python -B -m research.audit` in a fresh clone. Inspect scratch/public/summary.json for provider hashes. Preserve the original panel. A changed vintage requires its own analysis. The release controls require the panel fingerprint in [the original population](../evidence/population/run.json). Either the public or full audit panel works if its bytes agree.

```bash
panel=scratch/public/panel.csv
python -B -m research.release public --panel "$panel"
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.release pilot --panel "$panel" --options "$archive"
python -B -m research.release history --panel "$panel" --options "$archive"
```

The last two commands require licensed chains. Pilot uses January and February 2019. History uses all 132 months. Missing files stop before calibration. Archive inspection checks each monthly digest and dimensions. Numeric replays retain separate workspaces in scratch/release by mode. Repeat the same command to reuse validated monthly checkpoints. Preserve a copy before changing code or binaries. Avoid concurrent runs of the same mode. Keep terminal logs for comparison.

## Acceptance and challenge

* The [file inventory](../config/evidence.json) covers 239 evidence files. Missing, new and altered files fail. The inventory must be reviewed against a trusted Git revision. A matching hash establishes identity only.
* Offline checks reconcile the 2,768-session ledger with 2,715 eligible calibration dates and 2,670 priced dates. They reconstruct the means of 48 equally populated cells over 128,160 rows. They check the hit probability differences, calendar changes and activation plus conditional payoff on common support. Excluded and sparse observations remain material to interpretation.
* For zero rebates each simulated payoff belongs to exactly one leg. Summing in and out must recover vanilla within 1e-10. Discrete knock-in values cannot exceed continuously monitored values under the same dynamics. Compare like monitoring rules. Require analytical error below 1e-10, discrete refinement below 1e-8 and zero reported pathwise error. Flag MC movement over six combined standard errors plus 1e-10. This is a regression screen with potentially shared streams, not a confidence interval.
* Public forecast outcomes must agree within 1e-12. Brier movement above each model's [previous platform maximum](../evidence/challenge/platform.csv) plus 1e-10 requires investigation. This empirical envelope does not establish predictive superiority.
* Pilot checks 80 keyed fits, sample counts, status, five parameters and held-out metrics. History checks 5,432 attempts including two auxiliary floor stresses. Compare all 5,430 standard keys against the frozen parameter populations. Six historical exceptions require independent verification. Floating fit comparisons use 1e-7 absolute plus 1e-5 relative as review thresholds for optimizer drift. Investigate alternate optima by repricing. This control does not replay later recovery fits or the entire historical exotic grid.

## Independent reading of the findings

The [matched scores](../evidence/challenge/paired.csv) give a Johnson SU EWMA minus Student EWMA Brier difference of −0.000719 with a 21-session block interval [−0.001319, −0.000152]. Omitting 2020 gives −0.000229 [−0.000679, 0.000258]. The advantage depends on sample composition. Heavy-tailed log innovations can model bounded events without supplying a finite exponential moment for stock pricing.

The [daily downside comparison](../evidence/challenge/measures.csv) at 5% gives a 4.729 percentage point gap between Heston and Black–Scholes. Those are risk-neutral probabilities. A realised frequency of 14.46% cannot rank the two pricing models. The 87-date calendar check is a subset. Only 24 of 40 selected model gaps cleared the [numerical screen](../evidence/challenge/budget.csv). No traded exotic quotes establish a market pricing error. Two upper knockout call Gamma cases remain open. See the [restrictions](assessment.md) before using sensitivities.

## Verification record

Linux x86-64, Python 3.12.16, GCC 14.2 and one OpenBLAS thread. Direct GitHub TLS verification failed here. A local mirror of the exact a71434e tree supplied the clean clones, then the verification changes were applied. A fresh virtual environment installed the research requirements, ipykernel and nbconvert including nbclient and nbformat. Pip reported no dependency conflicts. The compact optional list pins the execution packages. Transitive dependencies remain platform dependent.

| Check | Observed result |
|---|---|
| Release build and tests | 9 native and 200 Python tests passed |
| Published notebook without build or raw files | Embedded execution 4.80 s, peak RSS 235,856 KiB |
| Interactive notebook with 25% volatility | Embedded execution 8.19 s, peak RSS 236,688 KiB |
| Public verification on frozen panel | 115.87 s, peak RSS 298,264 KiB |
| BS benchmark | 5.27 s, maximum analytical error 3.20e−14, 77/80 intervals covering, identical MC prices |
| Physical forecasts | 110.10 s, 33,880 rows, maximum Brier movement 1.11e−16 over 1,280 cells |
| Two-month private calibration | 22.06 s with two workers, 40 sessions, 80 successful fits |

Times are individual wall-clock observations. Linux child resource accounting reports the largest process peak, not concurrent aggregate memory. Forecast CSV bytes differed. The largest absolute skill change was 1.20e−10 rounded upward. The historical pilot added reference method and refinement diagnostics to the older schema. Shared numerical fields agreed.

The live Treasury request returned HTTP 403. The four other downloads had different fingerprints from the original inputs. No replacement values were used. Jupyter sockets were blocked, so embedded execution was used. The remaining 130 private months were unavailable. Earlier macOS results at a71434e passed 9 native and 194 Python tests. The new macOS controls and full archive comparison remain pending.

## Reconciliation in v0.9.8.1

On macOS install Command Line Tools with `xcode-select --install` if the compiler is missing. On Debian or Ubuntu install build-essential. Conda users can install `conda install -c conda-forge "cmake>=3.20"` instead of the pip CMake step. Chain build, preflight and tests with && to stop on missing targets.

For an exact offline restore into a clean checkout, use `python -B -m research.download --frozen /path/to/original/scratch/raw`. All five files must match the original hashes. Move any conflicting cache aside first. Live downloads validate schemas, record each outcome in scratch/raw/sources.json and try the four individual FRED Treasury series if the combined request fails. Individual requests can also be blocked. A joined file is a separate vintage. Never replace a missing series with zero. The frozen panel remains usable without provider access.

Read status.json in scratch/release/MODE first. In scratch/history or scratch/history-pilot beneath that workspace, comparison-release.csv contains keyed changes and verdict.json counts decisions. Keep the original objectives.csv. A failed comparison returns nonzero and retains these outputs. Ignore stale diagnostics after an interrupted run.

The old Mac run recorded 2,714 accepted point fits and six reference failures. The later 2,715 and zero counts alone cannot establish recovery. For each candidate, independently integrate both parameter vectors via the probability representation, require the existing Fourier checks, stable reference diagnostics, parameter agreement and held-out MAE and RMSE movements at most 0.001 index point. An adaptive reference success does not establish that the retry caused recovery. Inspect recovery.json for the actual method. Pilot drift receives the same investigation and remains flagged. Full-history drift outside those six keys remains in the CSV for review.

The barrier diagnostic reports the largest price movement across a controlled 30-day ATM case at 100 spot, 5% barriers, zero yield and the session's one-month rate. It uses QE-M, 84 steps, 16,384 paths and seed 981 for both vectors. This sensitivity screen does not replace a complete historical repricing or determine acceptance.

Linux checks passed 203 Python tests, nine native tests and 80 pilot fits. Individual Treasury retrieval was only partially available. Full Mac recovery remains pending.

## Reconciliation in v0.9.8.2

The Mac archive supersedes the pending comparison above. See [fit stability](stability.md) for the six recoveries, the separately recorded pilot drift and independent paired runs. The frozen restore now exits before scheduling any provider requests. The submitted Mac terminal log showed all five original digests and identical public and full panel hashes after restoration. The earlier live attempt had three changed files and HTTP 403 for the two FRED inputs. Rebuilding from a local snapshot and obtaining the same vintage from live providers remain separate capabilities.

# Historical Heston calibration

From the repository root after the Release build, use the full audited panel for both commands. The pilot requires two verified monthly files. The full run requires all 132.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.calibration.history scratch/full/panel.csv --options "$archive" --pilot
python -B -m research.calibration.history scratch/full/panel.csv --options "$archive" --workers 2
```

Each process reads one month at a time. The default is two workers. Use one to reduce memory use. Avoid concurrent runs in the same folder. Restart the same command after interruption. Completed month files are replaced atomically and checked against their contents, session dates, panel, archive manifest, source modules, numerical library and dependency versions. Raw monthly hashes are checked again on reuse. An unfinished month runs again. Use `--fresh` to recompute the selected scope after a rebuild or code change.

## Population and decisions

Record each of the 2,768 XNYS sessions from 2013 through 2023, including dates without screened pairs. The earlier 2,718 dates had at least one quality-accepted expiry before the calibration split. Here every fifth strike within expiry is withheld before parity estimation. As in the 29-date comparison, quality checks use a single session, so the cross-date jump flag is inactive. Require at least three eligible maturities from the [existing selection](calibration.md). No time-series smoothing or previous-day starting values enter the fit.

Use point loss as primary and spread weighting as a separate sensitivity. Keep three starts and the original bounds. The additional December 2022 floors remain diagnostics. Record the number of converged starts, total optimizer function evaluations, selected parameters, active bounds, scaled Jacobian condition number, training and held-out errors in index points and fractions inside quotes. A failed primary remains failed even if the spread fit passes. An excluded session never reached calibration.

The C++ transform already batches strikes by maturity. At order 192 a worker caches phases for up to eight grids of at most 512 strikes each. Any change in integration nodes or log strikes requires a matching grid or recomputation. Higher orders bypass the cache. Independent QuantLib repricing and order changes must each be at most 0.001 index points with parameters held fixed. Review both columns, including near misses. These checks do not bound estimation uncertainty.

## Evidence

The [pilot](../evidence/history/run.json) covers 40 sessions. Median held-out bid-ask containment was 22.22% for points and 24.99% for spread weighting. All 80 fits had 2κθ/ξ² below one. Retain them for variance discretisation checks. Numerical acceptance alone says little about quote fit. Restarting with January cached and February recomputed with one worker reproduced the two-worker objectives file byte for byte.

Inspect scratch/history-pilot.zip or scratch/history.zip. Each contains run.json, sessions.csv, objectives.csv and comparison.csv. The last table reports fresh minus archived parameters and diagnostics for overlapping date, objective and floor combinations. Missing comparisons retain a status. Only 22 January 2019 overlaps the pilot and the Mac study. The largest absolute held-out MAE change there was about 0.00000733 points. Differences across platforms and fits need review before using the full results. Keep monthly checkpoints and licensed quotes local.

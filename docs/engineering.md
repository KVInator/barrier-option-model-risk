# Numerical engineering review | v0.9.7

Can shared native code reduce repeated calculations without changing the research population, observation rules or independent controls? The comparison starts at [9473f76](https://github.com/KVInator/barrier-option-model-risk/tree/9473f76441a90037c6865a6cd3ab12f212510c32). Build both revisions separately. Keep the same panel, quote files, grids and random streams. Do not reuse native libraries across revisions.

## Audit and decisions

The initial inventory comprised 408 tracked files. Static checks covered 83 research modules, 35 Python test modules, 18 C++ sources and headers, three C++ tests, CMake and three input configurations. The review used syntax trees, duplicate function bodies, import and style checks, compiler diagnostics and the existing test suites. All 239 evidence files were screened for duplicate bytes and format integrity, including CSV row widths, JSON parsing and SVG structure. Neither exact file duplicates nor identical Python function bodies of four or more lines were found. These checks cannot detect every semantic duplication or validate every historical number.

| Area | Decision |
|---|---|
| Pricing, coupled refinements and sensitivity stencils | Share the entry-inclusive extrema and touch comparisons in [ObservedRange](../cpp/core/observations.hpp). Keep cash levels and log returns in their native coordinates. Precompute nested schedule periods. |
| Physical forecasts | Scan each scheduled path once for both directions and every distance in [physical.cpp](../cpp/validation/physical.cpp). Keep the horizon separate from the allocated row stride. Historical high/low comparisons, empirical paths and integer-cent observations stay in Python. |
| Calibration | [CalibrationSurface](../research/calibration/calibrate.py) owns a copy of the sorted strike grid. One native call per trial handles all maturities. Each group uses the existing single-expiry transform and must have consistent carry. Reuse consecutive reads of the same monthly file. |
| Calibration and price reviews | Keep the [fit review](../research/calibration/historical_review.py), [independent inversion](../research/calibration/challenge.py), [archived price checks](../research/validation/reconcile_prices.py) and [fresh payoff draws](../research/validation/payoff_review.py) separate. They test different failure modes and consume different archives. |
| Greeks, probability and calendar replays | Preserve selected adverse results and their independent repeats. Combining pooled Greek stencils with positive-payoff replication would mix different support criteria. Partition the [validation register](../research/validation/validation_register.py) into domain checks behind a single lineage check. |
| Parallel work | Monthly workers already isolate data and calibration state. Keep random streams and reductions ordered. No new threading or fast-math flags were introduced. |
| Remaining complexity | The contract runner and attribution study still combine multiple stages. Keep the archived selection and aggregation protocols fixed pending complete historical replay. No historical exception was removed. |

## A finite price behind an overflowing reflection term

For spot and strike 100, one year, rate 2%, zero yield and volatility 0.01%, the previous implementation could reject a valid up-and-out price. The reflection weight overflowed before multiplication by a vanishing Gaussian tail. In log units put $b=\log(H/S)$, $v=\sigma\sqrt T$ and $m=(r-q)T-v^2/2$. At the wall the cash image exponent simplifies to

$$2bm/v^2-(b+m)^2/(2v^2)=-(b-m)^2/(2v^2).$$

The [analytical kernel](../cpp/pricing/analytics.cpp) factors this exponential out before evaluating the scaled normal tail. The stock integral uses the tilted drift $m+v^2$. The ordinary branch remains for moderate weights. The [limit checks](../.tests/limits.cpp) use independent 60-digit integration of terminal payoff times conditional bridge survival. At upper level 102.02013349257491 the call is 0.98410205254. With rate −2% and lower level 98.0198668405762 the put is 1.00406282391. Both must agree within 1e−10 price units.

Other tests cover short expiry, extreme strikes, immediate activation, near-touch survival, zero sampled payoff, correlation endpoints, attainable zero variance, deterministic variance, invalid observation offsets and nonfinite samples. Validate PDE dimensions before adding a boundary node or dividing by step count. These controlled cases have no role in fitting market parameters.

## Timings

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

### Repeat the workloads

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

### Verification

The public forecast run matched all 33,880 event rows and all summary files byte for byte between builds. The four-date pilot reproduced the complete fits CSV, including 24 attempts with zero failures. The separate 40-session history pilot reproduced all CSV outputs with 80 attempts and zero failures. The two BS runs produced identical benchmark files, 77 of 80 covered intervals and zero maximum pathwise parity error. Relative to the older published CSV, maximum continuous price movement was 1.39e−17. Retain the published evidence. The original 132 monthly chain files were unavailable for a full refit. The historical register still has 7 checked, 14 limited and 1 open decision.

Use a separate build for native diagnostics. GCC and Clang targets enable Wall, Wextra and Wpedantic in ordinary builds too.

```bash
cmake -S . -B scratch/sanitize -DCMAKE_BUILD_TYPE=Debug -DBARRIER_SANITIZERS=ON
cmake --build scratch/sanitize --parallel
ctest --test-dir scratch/sanitize --output-on-failure
```

On the review host GCC used an additional -no-pie executable linker flag. AddressSanitizer and UndefinedBehaviorSanitizer passed the native suite and a separate smoke check of both new library calls. LeakSanitizer could not inspect processes under the host tracer and was disabled on that host only.

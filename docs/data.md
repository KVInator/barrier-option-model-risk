# Market data and conventions

[Sources and observation rules](#sources-and-observation-rules) · [Implied carry validation](#implied-carry-validation)

[Evidence catalogue](evidence.md) · [References](references.md) · [Reproduction](reproduction.md)

## Sources and observation rules

The [public feeds](../research/config/sources.json) provide daily index levels, OHLC, VIX and Treasury observations. The separate quote archive supplies option prices. The common panel covers 2000–2025. Calibration uses 2013–2023.

The carry audit examines implied carry before pricing. Of 75,093 SPX date-expiry groups that passed within-expiry parity, 1,628 need review. Among expiries 7–14 days away, 17.82% produced negative annualised yields, compared with zero of 15,383 beyond 180 days.

![Negative implied yield frequencies by maturity and VIX](../evidence/data/negative.svg)

| Classification | Groups | Intended use |
|---|---:|---|
| Accepted | 63,892 | Unflagged candidates on 2,718 dates |
| Warning | 9,573 | Retain for sensitivity analysis |
| Review | 1,628 | Inspect before use |
| Rejected | 12,063 | Outside support or failed original screen |

The [full audit](../evidence/data/summary.json) covers 132 months, 14,750,241 raw records and 1,843,328 withheld strike pairs. The [quality report](../evidence/data/diagnostics.json) records the full macOS run. All 1,843,328 withheld pairs had positive parity band widths. This measures coverage of the spread calculation. Error magnitudes require the per-expiry data. [Two-month pilot](../evidence/data/pilot-quality.json)

[Annual results](../evidence/data/year.csv) · [Maturities](../evidence/data/maturity.csv) · [VIX buckets](../evidence/data/vix.csv) · [Diagnostic rules and limitations](data.md#implied-carry-validation)

[Recorded pilot and input hashes](../evidence/data/pilot.json) · [Source URLs](../research/config/sources.json) · [Monthly fingerprints](../research/config/optionsdx.csv)


First [prepare the public inputs](reproduction.md#frozen-and-refreshed-inputs). Obtain [OptionsDX SPX End of Day](https://www.optionsdx.com/product/spx-option-chain/) monthly files separately. Point to the existing unmodified archive for the [local volatility study](https://github.com/KVInator/local-vol-spx/blob/main/docs/data.md) or another directory with the same files.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B -m research.data.audit --options "$archive" --pilot
python -B -m research.data.diagnose scratch/pilot
python -B -m research.data.audit --options "$archive"
python -B -m research.data.diagnose scratch/full
```

The full diagnostic run preserves the inputs and writes scratch/quality-full/classified.csv, diagnostic tables, diagnostics.json and negative.svg. Use quality for downstream selection. The original status column describes within-expiry checks only.

The pilot requires only spx_eod_201901.txt and spx_eod_201902.txt. Full mode requires every month from January 2013 through December 2023 (14,750,241 rows in the reference manifest). A missing file, changed hash or unexpected dimensions stops the run. Only the file names, checksums and row counts from the prior audit are included. Keep raw inputs private.

### Reading the outputs

Each run writes under scratch/public, scratch/pilot or scratch/full. Use summary.json as the completion marker. The downloader reuses scratch/raw files. Archive that directory before refreshing. Live providers may revise history or roll the FRED SP500 window, so compare fingerprints before comparing counts.

* panel.csv aligns Yahoo Finance OHLC via Kaggle with Cboe SPX and VIX closes and FRED observations by date. Close gaps are Yahoo minus Cboe after rounding both to two decimals. The optional FRED SP500 column supports further review. The original fields remain unchanged. Daily highs and lows do not reconstruct crossing times.
* DGS1MO, DGS3MO, DGS6MO and DGS1 are annual Treasury yields in percent. The derived curve uses the convention below. Missing dates are never filled using future observations.
* chains.csv adds each session's vendor spot, vendor minus Cboe close, raw rows, qualifying pairs and off-clock rows. A blank option record means no session data. Zero pairs means observations failed the screen.
* A pair requires a 16:00 New York timestamp, unique date-expiry-strike key, finite positive bids and asks on both sides, uncrossed markets, at least seven calendar days to expiry and strike within 10% of spot. Locked positive markets pass. The diagnostic stage separately flags scheduled early closes even when vendor timestamps read 16:00. Eligibility does not establish liquidity or put-call parity.

The files leave SPX versus SPXW identity and AM versus PM settlement unresolved. Review timing, carry and quote quality before calibration. The current Black–Scholes scenarios use explicit contract assumptions. The calibration pilot uses the stated settlement approximations. The cross-model experiment standardises carry and observation dates.

### Estimation conventions

1. **Prices.** The study_close column requires two matching closes to cents inside the rounded daily range. The decision column records the agreeing sources or reason for exclusion. Feeds may share upstream data. Agreement is a screening rule. No return crosses a missing close. Keep the complete calendar when computing rolling statistics. The largest raw disagreement was 31.09 points on 22 December 2000.
2. **Discounts.** Each 2013–2023 session uses the most recent strictly prior complete FRED observation within seven calendar days. The rate_date field records that date. Treat annual Treasury percentage yields as nominal semiannual zero-rate proxies, giving D(t) = (1 + y/200)^(-2t) at 1, 3, 6 and 12 months. Interpolate log discounts from D(0) = 1 on ACT/365 fixed. No extrapolation. This approximation omits par bootstrapping, OIS basis and vintage revisions.
3. **Forwards.** Within each date and expiry, reserve every third strike in ascending order starting at strike number three. Estimate F as the median of K + (Cmid − Pmid)/D on remaining strikes. Predict D(F − K) on held-out strikes. Measure absolute midpoint errors in index points and coverage within [Cbid − Pask, Cask − Pbid]. A minimum of eight pairs and 50% held-out coverage are research choices. Wide spreads can make this screen permissive. The holdout is used for screening and cannot independently establish pricing accuracy.
4. **Carry.** In carry.csv each date-expiry joins the daily market panel. For status accepted, implied_q = −ln(DF/S)/t uses the contemporaneous OptionsDX spot and calendar days to expiry. Units are continuous annual decimals. Check quality before using forwards. Retain all rejected rows for diagnostics. Expiries with no screened quotes have no row. The pilot range was −5.08% to 8.47%. Short maturities magnify small spot and timing differences. No clipping or automatic substitution is applied.

The pilot verifies two monthly hashes. The full command requires 130 additional local files. It writes scratch/full/summary.json only after successful processing. A public-only run produces the daily panel without option estimates.

### Calendar alignment

The audit writes vendor-only dates and counts to off_calendar.csv. Raw rows include those records. Session, eligible pair and carry statistics use only matched dates. Missing reference sessions remain blank in chains.csv. No dates are shifted. The earlier [archive review](https://github.com/KVInator/local-vol-spx/blob/main/docs/data.md) found 10 extra dates and 24 missing sessions. These are historical checks, not hard-coded exclusions.

## Implied carry validation

The historical screen covers 87,156 date-expiry groups. Its thresholds are exploratory choices made after inspecting the sample. The classifications have no out-of-sample performance interpretation.

### Why parity alone missed an anomaly

On 5 February 2018 the forward for 14 March was 2,735.44. The two neighbouring expiries implied 2,653.44 and 2,651.50. All five withheld strikes were inside their parity bands, yet the middle discounted log forward was 308 basis points above its interpolated value. Its implied annual yield was −30.34%. All three enter review because adjacent interpolation windows share observations. This identifies an inconsistent neighbourhood. Determining the cause would require time-stamped series information.

### Selection rules

Apply these in order. Each date-expiry has one quality label and may trigger multiple flags. The original estimates remain available.

1. Reject original failures, including unsupported tenors. The full run has 11,884 beyond one year, 111 weak parity and 68 thin groups.
2. Review any scheduled XNYS early close, absolute annual yield above 10%, curve flag or temporal jump. The calendar matches the daily cash-market panel. There were 21 observed early closes with 565 groups. This is a conservative proxy for timing risk. Actual SPX and SPXW clocks remain unverified. [Cboe's interval documentation](https://datashop.cboe.com/option-quote-intervals) illustrates why a nominal delivery time alone cannot establish the quote time.
3. Warn on negative yields, sign changes after replacing vendor spot with Cboe close at fixed forward and discount, fewer than five held-out strikes or absent bracketing expiries. This includes curve endpoints. Report sensitivity to retaining warnings, particularly when comparing maturities. Selecting on yield sign changes the sample.
4. Accept remaining observations. Acceptance does not establish correct settlement, dividends or liquidity.

For each original parity pass define basis in bp as 10,000 ln(DF/S). Subtract the linear interpolation between the nearest earlier and later accepted-by-parity expiries on the same date. Flag absolute residuals above 25 bp, or above 10 bp with a robust score above six. The score uses absolute distance from the same-day median residual divided by 1.4826 times its median absolute deviation. Skip the score when dispersion is zero. A jump is a basis change above 25 bp in magnitude versus the previous available parity pass for the same expiry one to four calendar days earlier. Missing comparisons give no jump signal. Dividend events and market shocks can produce genuine changes.

### Reading the evidence

* The original sample contains 3,061 negative yields. Replacing spot changed 955 signs and increased the negative count to 3,086. Keep the contemporaneous vendor spot and use q_cboe as a sensitivity.
* Tables weight each original parity pass equally. Yields and frequencies are decimals. MAE in bp is the mean held-out absolute error divided by spot times 10,000. The fifth percentile of band coverage shows the weaker tail. VIX bins are right-closed. Comparing them does not isolate volatility effects.
* Fresh raw runs compute median_half_spreads per expiry from withheld absolute errors divided by half the parity band width. Zero widths are omitted from this ratio only. spread_count counts scored positive widths. Reprocessing all 132 months reproduced the earlier classifications and supplied 1,843,328 scaled errors. Older exports without widths still return null for spread_count.
* Input hashes identify the original data snapshot. A fresh download can change the rolling FRED history. Reference calendar checks and summary reconciliation fail on mismatches. Never overwrite disputed raw marks.

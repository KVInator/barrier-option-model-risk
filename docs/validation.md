# Implied carry validation

The historical screen covers 87,156 date-expiry groups. Its thresholds are exploratory choices made after inspecting the sample. The classifications have no out-of-sample performance interpretation.

## Why parity alone missed an anomaly

On 5 February 2018 the forward for 14 March was 2,735.44. The two neighbouring expiries implied 2,653.44 and 2,651.50. All five withheld strikes were inside their parity bands, yet the middle discounted log forward was 308 basis points above its interpolated value. Its implied annual yield was −30.34%. All three enter review because adjacent interpolation windows share observations. This identifies an inconsistent neighbourhood. Determining the cause would require time-stamped series information.

## Selection rules

Apply these in order. Each date-expiry has one quality label and may trigger multiple flags. The original estimates remain available.

1. Reject original failures, including unsupported tenors. The full run has 11,884 beyond one year, 111 weak parity and 68 thin groups.
2. Review any scheduled XNYS early close, absolute annual yield above 10%, curve flag or temporal jump. The calendar matches the daily cash-market panel. There were 21 observed early closes with 565 groups. This is a conservative proxy for timing risk. Actual SPX and SPXW clocks remain unverified. [Cboe's interval documentation](https://datashop.cboe.com/option-quote-intervals) illustrates why a nominal delivery time alone cannot establish the quote time.
3. Warn on negative yields, sign changes after replacing vendor spot with Cboe close at fixed forward and discount, fewer than five held-out strikes or absent bracketing expiries. This includes curve endpoints. Report sensitivity to retaining warnings, particularly when comparing maturities. Selecting on yield sign changes the sample.
4. Accept remaining observations. Acceptance does not establish correct settlement, dividends or liquidity.

For each original parity pass define basis in bp as 10,000 ln(DF/S). Subtract the linear interpolation between the nearest earlier and later accepted-by-parity expiries on the same date. Flag absolute residuals above 25 bp, or above 10 bp with a robust score above six. The score uses absolute distance from the same-day median residual divided by 1.4826 times its median absolute deviation. Skip the score when dispersion is zero. A jump is a basis change above 25 bp in magnitude versus the previous available parity pass for the same expiry one to four calendar days earlier. Missing comparisons give no jump signal. Dividend events and market shocks can produce genuine changes.

## Reading the evidence

* The original sample contains 3,061 negative yields. Replacing spot changed 955 signs and increased the negative count to 3,086. Keep the contemporaneous vendor spot and use q_cboe as a sensitivity.
* Tables weight each original parity pass equally. Yields and frequencies are decimals. MAE in bp is the mean held-out absolute error divided by spot times 10,000. The fifth percentile of band coverage shows the weaker tail. VIX bins are right-closed. Comparing them does not isolate volatility effects.
* Fresh raw runs compute median_half_spreads per expiry from withheld absolute errors divided by half the parity band width. Zero widths are omitted from this ratio only. spread_count counts scored positive widths. Reprocessing all 132 months reproduced the earlier classifications and supplied 1,843,328 scaled errors. Older exports without widths still return null for spread_count.
* Input hashes identify the original data snapshot. A fresh download can change the rolling FRED history. Reference calendar checks and summary reconciliation fail on mismatches. Never overwrite disputed raw marks.

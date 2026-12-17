# Barrier Option Pricing and Model Risk under Black–Scholes and Heston

How much of a barrier price difference comes from volatility dynamics, observation dates or numerical error? **v0.1** establishes the market inputs. It screens 92,511 call-put pairs from 237,409 strike-expiry rows across 40 SPX sessions in January and February 2019. Both monthly files match the historical archive by SHA-256.

| Check | Observed | Treatment |
|---|---:|---|
| SPX daily bars, 2000–2025 | 6,539 | Require matching Cboe dates, positive prices and coherent ranges |
| Close differences at two decimals | 60 | Keep both marks. Largest absolute gap is 31.09 index points |
| Treasury gaps, 2013–2023 | 20 of 2,768 sessions | Leave missing tenors blank |
| OptionsDX pilot | 2 of 132 months | Full archive verification remains pending |

[Recorded pilot and input hashes](evidence/pilot.json) · [Source URLs](sources.json) · [Monthly fingerprints](optionsdx.csv)

## Reproduce

Run at the repository root with Python 3.11 or 3.12 and curl. The unit tests require no market files.

```sh
python3 -m venv scratch/venv
source scratch/venv/bin/activate
python -m pip install -r requirements.txt
python -B -m unittest discover -s .tests
python -B download.py
python -B audit.py
```

Obtain [OptionsDX SPX End of Day](https://www.optionsdx.com/product/spx-option-chain/) monthly files separately. Point to the existing unmodified archive for the [local volatility study](https://github.com/KVInator/local-vol-spx/blob/main/docs/data.md) or another directory with the same files.

```sh
archive="$HOME/GitHub/local-vol-spx/scratch/data/raw"
python -B audit.py --options "$archive" --pilot
python -B audit.py --options "$archive"
```

The pilot requires only spx_eod_201901.txt and spx_eod_201902.txt. Full mode requires every month from January 2013 through December 2023 (14,750,241 rows in the reference manifest). A missing file, changed hash or unexpected dimensions stops the run. Only the file names, checksums and row counts from the prior audit are included. Keep raw inputs private.

## Reading the outputs

Each run writes under scratch/public, scratch/pilot or scratch/full. Use summary.json as the completion marker. The downloader reuses scratch/raw files. Archive that directory before refreshing. Live providers may revise history or roll the FRED SP500 window, so compare fingerprints before comparing counts.

* panel.csv aligns Yahoo Finance OHLC via Kaggle with Cboe SPX and VIX closes and FRED observations by date. Close gaps are Yahoo minus Cboe after rounding both to two decimals. The optional FRED SP500 column supports further review. No consensus price is assumed. Daily highs and lows do not reconstruct crossing times.
* DGS1MO, DGS3MO, DGS6MO and DGS1 are annual Treasury yields in percent. They require conversion before discounting. Missing dates are never filled using future observations.
* chains.csv adds each session's vendor spot, vendor minus Cboe close, raw rows, qualifying pairs and off-clock rows. A blank option record means no session data. Zero pairs means observations failed the screen.
* A pair requires a 16:00 New York timestamp, unique date-expiry-strike key, finite positive bids and asks on both sides, uncrossed markets, at least seven calendar days to expiry and strike within 10% of spot. Locked positive markets pass. Off-clock observations including early closes stay out. Eligibility does not establish liquidity or put-call parity.

The files leave SPX versus SPXW identity and AM versus PM settlement unresolved. Review timing, carry and quote quality before calibration. The planned Johnson SU analysis uses historical returns. The C++20 pricing engine, Heston calibration and model comparison are subsequent milestones. No exotic prices are reported here.

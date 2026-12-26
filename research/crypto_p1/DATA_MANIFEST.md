# DATA MANIFEST — P1 offline crypto harness

Written 2026-12-26 18:53:53Z by `p1/manifest.py` from the download logs (`data/raw/<market>/verify.json`) and the build logs (`data/npy/<market>/build.json`).
Source: Binance public archive `data.binance.vision`, read through `https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/`. Every zip was checked against its own freshly downloaded `.CHECKSUM` (sha256).
**Period on disk: months 2020-09 .. 2025-08 only (the SEARCH period). No file of 2025-09 or later was downloaded, opened or computed on. FINAL HOLDOUT 2025-09..2026-11 NOT READ.**

A missing minute is listed here and is NaN in the stored grid; it is never filled. "Expected" = minutes from 2020-09-01 00:00 UTC to 2025-08-31 23:59 UTC = 2,629,440.

## Checksums

| market | files | checksum OK | checksum BAD / failed | total bytes | copied from the local 2024 cache (then verified) |
|---|---|---|---|---|---|
| spot | 180 | 180 | 0 | 357,635,188 | 0 |
| um | 180 | 180 | 0 | 319,892,044 | 0 |
| funding | 180 | 180 | 0 | 159,808 | 0 |

spot = `data/spot/monthly/klines/<SYM>/1m/`, um = `data/futures/um/monthly/klines/<SYM>/1m/` (USD-M perpetual), funding = `data/futures/um/monthly/fundingRate/<SYM>/`. `metrics` was skipped as instructed.

## SPOT 1m klines (used by the P1 studies)

| symbol | files | bytes | checksum ok / bad | first bar (UTC) | last bar (UTC) | bars | expected (full period) | missing between first and last | minutes before the first bar | holes |
|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 60 | 130,814,255 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,017 | 2,629,440 | 1,423 | 0 | 10 |
| ETHUSDT | 60 | 123,015,985 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,016 | 2,629,440 | 1,424 | 0 | 10 |
| SOLUSDT | 60 | 103,804,948 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,015 | 2,629,440 | 1,425 | 0 | 11 |

Hole list (start UTC, length in minutes):

- **BTCUSDT** (10 holes, 1,423 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:10 × 230; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:01 × 284; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80
- **ETHUSDT** (10 holes, 1,424 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:01 × 284; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80
- **SOLUSDT** (11 holes, 1,425 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:01 × 284; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-02-14 16:39 × 1; 2023-03-24 12:40 × 80

All three pairs have a hole starting in the same hour 10 times (the exchange itself was not trading); SOLUSDT has one extra single missing minute (2023-02-14 16:39). The plan (section 3) named seven holes from hourly bars of 2021–2023; the 1m files show three more in 2020-11 / 2020-12 (before the plan's sample began).

## USD-M PERPETUAL 1m klines (used by the PERP pass of every study, reports `*_perp`)

| symbol | files | bytes | checksum ok / bad | first bar (UTC) | last bar (UTC) | bars | expected (full period) | missing between first and last | minutes before the first bar | holes |
|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 60 | 113,243,069 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,629,440 | 2,629,440 | 0 | 0 | 0 |
| ETHUSDT | 60 | 113,554,429 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,629,440 | 2,629,440 | 0 | 0 | 0 |
| SOLUSDT | 60 | 93,094,546 | 60 / 0 | 2020-09-14 07:00 | 2025-08-31 23:59 | 2,603,100 | 2,629,440 | 7,200 | 19,140 | 2 |

Hole list (start UTC, length in minutes):

- **BTCUSDT** (0 holes, 0 minutes): none
- **ETHUSDT** (0 holes, 0 minutes): none
- **SOLUSDT** (2 holes, 7,200 minutes): 2022-02-26 00:00 × 4320; 2022-04-01 00:00 × 2880

SOLUSDT perpetual: the first bar is 2020-09-14 07:00 (the contract's first archive minute; the minutes before it are "not listed yet", not holes). Its two holes are whole UTC days absent from the monthly archive files. WHY they are absent (exchange outage or an archive defect) is NOT KNOWN.

## USD-M funding rate (charged at these timestamps in the PERP pass)

| symbol | files | bytes | checksum ok / bad | rows | first (UTC) | last (UTC) | interval hours: rows | spacing seconds: count | rate min | rate max |
|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 60 | 52,955 | 60 / 0 | 5,478 | 2020-09-01 00:00 | 2025-08-31 16:00 | 8.0: 5478 | 28800: 5477 | -0.001192 | 0.002490 |
| ETHUSDT | 60 | 53,261 | 60 / 0 | 5,478 | 2020-09-01 00:00 | 2025-08-31 16:00 | 8.0: 5478 | 28800: 5477 | -0.003563 | 0.003750 |
| SOLUSDT | 60 | 53,592 | 60 / 0 | 5,515 | 2020-09-13 16:00 | 2025-08-31 16:00 | 2.0: 99, 4.0: 2, 8.0: 5414 | 7200: 98, 14400: 3, 28800: 5413 | -0.020000 | 0.003325 |

Funding `calc_time` carries a few milliseconds of jitter in the files; it is floored to the second. Expected rows at 8 h spacing over the period: 5,478 (1,826 days × 3).

## SPOT aggTrades, a small declared sample (volume study, `reports/volume.md`)

Downloaded 2026-12-26T17:42:23Z by `p1/volume_study.py vp-download` from `data/spot/daily/aggTrades/<SYM>/`. The days were declared in `p1/config.json` (`volume_study.sample_days`) and in `RUNLOG.md` BEFORE any of them was read: the 15th of January and of July, 2021 to 2025, for each of the three pairs. **30 files, 30 checksum OK, 0 bad, 436,353,882 bytes** (declared cap 5,000,000,000). Used ONLY to measure the error of the 1m-bar volume profile; no study trades on them. Every day lies inside the SEARCH period.

| pair | days | bytes |
|---|---|---|
| BTCUSDT | 2021-01-15, 2021-07-15, 2022-01-15, 2022-07-15, 2023-01-15, 2023-07-15, 2024-01-15, 2024-07-15, 2025-01-15, 2025-07-15 | 270,189,898 |
| ETHUSDT | 2021-01-15, 2021-07-15, 2022-01-15, 2022-07-15, 2023-01-15, 2023-07-15, 2024-01-15, 2024-07-15, 2025-01-15, 2025-07-15 | 124,540,207 |
| SOLUSDT | 2021-01-15, 2021-07-15, 2022-01-15, 2022-07-15, 2023-01-15, 2023-07-15, 2024-01-15, 2024-07-15, 2025-01-15, 2025-07-15 | 41,623,777 |

## P1c — SPOT 1m klines of the twelve replication assets (`P1C_PROTOCOL.md`, reports `p1c_*`)

Downloaded 2026-12-26T18:50:52Z by `python -m p1.download spot --symbols … --verify-name p1c` from `data/spot/monthly/klines/<SYM>/1m/`, the same months as above (2020-09 .. 2025-08, the downloader cannot ask for a later one). The assets were fixed in the protocol (written 2026-12-26T18:46:58Z) BEFORE any of these files was downloaded. **720 files, 720 checksum OK, 0 bad, 1,181,726,037 bytes.** Grids built 2026-12-26T18:50:56Z. Dropped: none.

| symbol | files | bytes | checksum ok / bad | first bar (UTC) | last bar (UTC) | bars | expected (full period) | missing between first and last | minutes before the first bar | holes |
|---|---|---|---|---|---|---|---|---|---|---|
| BNBUSDT | 60 | 104,107,799 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,016 | 2,629,440 | 1,424 | 0 | 10 |
| XRPUSDT | 60 | 102,384,867 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,017 | 2,629,440 | 1,423 | 0 | 10 |
| ADAUSDT | 60 | 102,126,106 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,016 | 2,629,440 | 1,424 | 0 | 10 |
| DOGEUSDT | 60 | 103,402,990 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,016 | 2,629,440 | 1,424 | 0 | 10 |
| LTCUSDT | 60 | 103,457,669 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,017 | 2,629,440 | 1,423 | 0 | 10 |
| LINKUSDT | 60 | 100,148,562 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,016 | 2,629,440 | 1,424 | 0 | 10 |
| DOTUSDT | 60 | 99,282,222 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,016 | 2,629,440 | 1,424 | 0 | 10 |
| TRXUSDT | 60 | 103,036,266 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,016 | 2,629,440 | 1,424 | 0 | 10 |
| BCHUSDT | 60 | 91,176,693 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,016 | 2,629,440 | 1,424 | 0 | 10 |
| ETCUSDT | 60 | 88,394,155 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,016 | 2,629,440 | 1,424 | 0 | 10 |
| XLMUSDT | 60 | 86,330,202 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,017 | 2,629,440 | 1,423 | 0 | 10 |
| ATOMUSDT | 60 | 97,878,506 | 60 / 0 | 2020-09-01 00:00 | 2025-08-31 23:59 | 2,628,016 | 2,629,440 | 1,424 | 0 | 10 |

Hole list (start UTC, length in minutes):

- **BNBUSDT** (10 holes, 1,424 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:01 × 284; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80
- **XRPUSDT** (10 holes, 1,423 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:02 × 283; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80
- **ADAUSDT** (10 holes, 1,424 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:01 × 284; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80
- **DOGEUSDT** (10 holes, 1,424 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:01 × 284; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80
- **LTCUSDT** (10 holes, 1,423 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:02 × 283; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80
- **LINKUSDT** (10 holes, 1,424 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:01 × 284; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80
- **DOTUSDT** (10 holes, 1,424 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:01 × 284; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80
- **TRXUSDT** (10 holes, 1,424 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:01 × 284; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80
- **BCHUSDT** (10 holes, 1,424 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:01 × 284; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80
- **ETCUSDT** (10 holes, 1,424 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:01 × 284; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80
- **XLMUSDT** (10 holes, 1,423 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:02 × 283; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80
- **ATOMUSDT** (10 holes, 1,424 minutes): 2020-11-30 06:00 × 60; 2020-12-21 14:09 × 231; 2020-12-25 02:00 × 60; 2021-02-11 03:41 × 79; 2021-03-06 02:00 × 90; 2021-04-20 02:00 × 150; 2021-04-25 04:01 × 284; 2021-08-13 02:00 × 270; 2021-09-29 07:00 × 120; 2023-03-24 12:40 × 80

Per-file sha256, size and status: `data/raw/spot/verify_p1c.json`; build facts: `data/npy/spot/build_p1c.json`. No PERP, funding or trade-level file was downloaded for these assets.

## Format notes (asserted at load)

- kline columns: open_time, open, high, low, close, volume, close_time, quote_volume, n_trades, taker_buy_base, taker_buy_quote, ignore.
- open_time is milliseconds, and MICROSECONDS in the spot files from 2025-01 on: detected by magnitude and normalised to seconds; a header row (present in the futures files) is detected and skipped.
- asserted for every symbol: timestamps strictly increasing, on the 60 s grid, high ≥ max(open, close), low ≤ min(open, close), low > 0.
- stored as float64 `.npy` per column on a dense minute grid (`data/npy/<market>/<SYM>/{o,h,l,c,v,qv,nt,tbb,tbq}.npy` + `meta.json`).
- per-file sha256, size and status: `data/raw/<market>/verify.json`.

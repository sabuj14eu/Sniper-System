# Anchored VWAP (plan 5.3) and Volume Profile (plan 5.4) — P1 offline report

Generated 2026-12-26T17:43:50Z · version `p1-volume-v1` · venue Binance · source data.binance.vision 1m klines (SPOT and USD-M PERP, apart) and SPOT daily aggTrades (sample days). **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. MEASUREMENTS: both studies are levels, not setups. No entry, no R, no verdict on an edge. Every number is read from `reports/volume.json`.

## 1. Suitable for crypto?

**Yes, on exchange volume only.** Binance klines carry traded base and quote volume, so the anchored VWAP is the exchange's own sum (not an estimate from tick counts) and a profile is traded volume. CFD tick volume is not volume: refused, as in the plan.

## 2. Required data source

1m klines with base and quote volume (in the store). For the profile's exact reference: trade-level data (daily aggTrades), read here on the declared sample days only.

## 3. Anchored VWAP: what the Terminal's method costs against the exact one

**exact** = quote volume / base volume summed from the anchor, per minute. **Terminal method** = typical price (h + l + c) / 3 of each M15 bar x its volume. Error at every M15 close, in bps of price and in band sigmas. Band coverage = the share of 1m closes inside the ±1 / ±2 sigma bands from minute 60 of the period (sigma is volume-weighted over minutes; the spread of trades inside a minute is not in klines, so the band is slightly narrow). Periods with a missing minute are left out.

### SPOT

| asset | anchor | segment | periods | left out (missing minute) | \|error\| bps median / p95 / max | \|error\| in sigmas median / p95 | closes inside ±1 sigma | inside ±2 sigma |
|---|---|---|---|---|---|---|---|---|
| BTC | UTC day | TRAIN | 1085 | 10 | 0.81 / 5.03 / 54.6 | 0.014 / 0.104 | 56.6 % | 93.5 % |
| BTC | UTC day | VALIDATE | 731 | 10 | 0.63 / 3.41 / 52.9 | 0.015 / 0.106 | 54.0 % | 93.6 % |
| BTC | UTC week | TRAIN | 148 | 8 | 0.61 / 2.98 / 37.0 | 0.003 / 0.024 | 52.1 % | 93.0 % |
| BTC | UTC week | VALIDATE | 104 | 8 | 0.48 / 2.24 / 52.9 | 0.003 / 0.024 | 53.9 % | 94.5 % |
| BTC | UTC month | TRAIN | 28 | 8 | 0.46 / 2.04 / 39.9 | 0.001 / 0.009 | 49.8 % | 90.2 % |
| BTC | UTC month | VALIDATE | 24 | 8 | 0.34 / 1.54 / 11.0 | 0.001 / 0.011 | 49.6 % | 91.8 % |
| ETH | UTC day | TRAIN | 1085 | 10 | 1.10 / 6.04 / 95.2 | 0.014 / 0.111 | 56.1 % | 94.0 % |
| ETH | UTC day | VALIDATE | 731 | 10 | 0.90 / 4.75 / 100.9 | 0.015 / 0.103 | 54.7 % | 94.4 % |
| ETH | UTC week | TRAIN | 148 | 8 | 0.65 / 3.82 / 61.8 | 0.003 / 0.025 | 51.5 % | 93.0 % |
| ETH | UTC week | VALIDATE | 104 | 8 | 0.62 / 3.45 / 100.9 | 0.003 / 0.025 | 53.9 % | 93.9 % |
| ETH | UTC month | TRAIN | 28 | 8 | 0.57 / 2.41 / 29.9 | 0.001 / 0.012 | 49.3 % | 91.3 % |
| ETH | UTC month | VALIDATE | 24 | 8 | 0.54 / 3.77 / 29.6 | 0.001 / 0.012 | 54.4 % | 94.4 % |
| SOL | UTC day | TRAIN | 1084 | 11 | 1.97 / 10.80 / 241.3 | 0.015 / 0.124 | 55.5 % | 94.2 % |
| SOL | UTC day | VALIDATE | 731 | 11 | 1.29 / 6.01 / 55.7 | 0.013 / 0.103 | 53.1 % | 93.6 % |
| SOL | UTC week | TRAIN | 147 | 9 | 1.20 / 7.06 / 195.1 | 0.003 / 0.026 | 51.1 % | 93.4 % |
| SOL | UTC week | VALIDATE | 104 | 9 | 0.86 / 3.78 / 55.7 | 0.003 / 0.023 | 49.0 % | 91.9 % |
| SOL | UTC month | TRAIN | 27 | 9 | 0.90 / 4.43 / 79.8 | 0.001 / 0.010 | 50.2 % | 91.0 % |
| SOL | UTC month | VALIDATE | 24 | 9 | 0.61 / 2.94 / 32.6 | 0.001 / 0.010 | 49.1 % | 89.6 % |

### PERP

| asset | anchor | segment | periods | left out (missing minute) | \|error\| bps median / p95 / max | \|error\| in sigmas median / p95 | closes inside ±1 sigma | inside ±2 sigma |
|---|---|---|---|---|---|---|---|---|
| BTC | UTC day | TRAIN | 1095 | 0 | 0.84 / 4.80 / 355.8 | 0.015 / 0.101 | 59.2 % | 95.6 % |
| BTC | UTC day | VALIDATE | 731 | 0 | 0.67 / 3.39 / 42.9 | 0.016 / 0.103 | 56.1 % | 95.4 % |
| BTC | UTC week | TRAIN | 156 | 0 | 0.62 / 3.03 / 355.8 | 0.003 / 0.029 | 52.9 % | 93.6 % |
| BTC | UTC week | VALIDATE | 104 | 0 | 0.56 / 2.61 / 42.9 | 0.004 / 0.025 | 53.6 % | 94.7 % |
| BTC | UTC month | TRAIN | 36 | 0 | 0.45 / 3.03 / 57.9 | 0.001 / 0.012 | 47.8 % | 90.3 % |
| BTC | UTC month | VALIDATE | 24 | 0 | 0.45 / 1.60 / 10.5 | 0.001 / 0.011 | 48.4 % | 91.0 % |
| ETH | UTC day | TRAIN | 1095 | 0 | 1.05 / 5.95 / 73.8 | 0.014 / 0.103 | 57.4 % | 94.9 % |
| ETH | UTC day | VALIDATE | 731 | 0 | 0.90 / 4.76 / 112.8 | 0.014 / 0.099 | 56.2 % | 95.6 % |
| ETH | UTC week | TRAIN | 156 | 0 | 0.69 / 3.60 / 69.8 | 0.003 / 0.026 | 51.6 % | 92.8 % |
| ETH | UTC week | VALIDATE | 104 | 0 | 0.68 / 3.59 / 112.8 | 0.004 / 0.027 | 53.6 % | 93.7 % |
| ETH | UTC month | TRAIN | 36 | 0 | 0.55 / 3.11 / 58.5 | 0.001 / 0.012 | 48.1 % | 90.7 % |
| ETH | UTC month | VALIDATE | 24 | 0 | 0.59 / 2.94 / 20.2 | 0.001 / 0.010 | 53.7 % | 93.6 % |
| SOL | UTC day | TRAIN | 1076 | 19 | 1.56 / 9.16 / 381.7 | 0.013 / 0.096 | 54.7 % | 93.7 % |
| SOL | UTC day | VALIDATE | 731 | 19 | 1.19 / 5.71 / 55.9 | 0.012 / 0.091 | 53.5 % | 94.1 % |
| SOL | UTC week | TRAIN | 151 | 5 | 0.92 / 5.25 / 171.0 | 0.002 / 0.021 | 50.0 % | 92.3 % |
| SOL | UTC week | VALIDATE | 104 | 5 | 0.88 / 3.53 / 55.9 | 0.003 / 0.021 | 48.8 % | 91.4 % |
| SOL | UTC month | TRAIN | 33 | 3 | 0.66 / 4.08 / 71.6 | 0.001 / 0.007 | 50.5 % | 90.3 % |
| SOL | UTC month | VALIDATE | 24 | 3 | 0.68 / 2.86 / 39.9 | 0.001 / 0.011 | 48.6 % | 88.3 % |

**NOT DONE:** structure anchors (a confirmed swing), event anchors (halvings; the platform's economic calendar is a database P1 does not read, and no dated list with a source is in the repository), outage anchors, clicked anchors. An anchor older than the stored candles stays NOT AVAILABLE.

## 4. Volume Profile: the 1m-bar spread method against trade-level data

UTC-day profile, 40 rows over the day's range, traded QUOTE volume (USDT), SPOT. **exact** = every aggregated trade in the row of its own price. **approximation** = each bar's quote volume spread evenly over that bar's range. Sample days declared before any was read: 2021-01-15, 2021-07-15, 2022-01-15, 2022-07-15, 2023-01-15, 2023-07-15, 2024-01-15, 2024-07-15, 2025-01-15, 2025-07-15 (x 3 pairs; 0.44 GB of aggTrades, every zip verified against the archive's sha256; cap declared 5 GB).

### 4.1 Summary over the sample days

| built from | days | volume in the right row: median / worst | POC same row | POC off by > 1 row | value-area high off (rows) median / max | value-area low off median / max | exact volume inside the approximated value area: median | HVN list identical | LVN list identical |
|---|---|---|---|---|---|---|---|---|---|
| 1m bars | 30 | 96.6 % / 94.3 % | 23 of 30 | 2 | 0 / 14 | 0 / 9 | 71.2 % | 8 of 30 | 13 of 30 |
| M15 bars | 30 | 92.9 % / 90.5 % | 17 of 30 | 6 | 0 / 17 | 0 / 9 | 71.5 % | 4 of 30 | 9 of 30 |
| H1 bars | 30 | 89.5 % / 85.4 % | 7 of 30 | 12 | 1 / 16 | 1 / 9 | 72.7 % | 0 of 30 | 9 of 30 |

### 4.2 Every sample day (built from 1m bars)

| asset | day | trades | row height (bps) | klines' and trades' quote volume agree | day range agrees | volume in the right row | POC rows off | VAH rows off | VAL rows off |
|---|---|---|---|---|---|---|---|---|---|
| BTC | 2021-01-15 | 2289631 | 36.0 | yes | yes | 97.3 % | 0 | 0 | 1 |
| BTC | 2021-07-15 | 884963 | 16.0 | yes | yes | 97.1 % | 0 | 0 | 0 |
| BTC | 2022-01-15 | 621040 | 7.2 | yes | yes | 95.7 % | 0 | 0 | 1 |
| BTC | 2022-07-15 | 3866922 | 9.8 | yes | yes | 97.7 % | 1 | 0 | 0 |
| BTC | 2023-01-15 | 4379170 | 6.0 | yes | yes | 98.2 % | 0 | 0 | 0 |
| BTC | 2023-07-15 | 399858 | 1.6 | yes | yes | 95.6 % | 1 | 0 | 0 |
| BTC | 2024-01-15 | 1364603 | 9.9 | yes | yes | 96.4 % | 0 | 1 | 0 |
| BTC | 2024-07-15 | 2111883 | 17.0 | yes | yes | 97.7 % | 0 | 0 | 0 |
| BTC | 2025-01-15 | 1600135 | 10.6 | yes | yes | 96.7 % | 3 | 0 | 1 |
| BTC | 2025-07-15 | 1405071 | 8.9 | yes | yes | 97.4 % | 0 | 0 | 0 |
| ETH | 2021-01-15 | 1277227 | 40.3 | yes | yes | 97.5 % | 0 | 0 | 0 |
| ETH | 2021-07-15 | 695817 | 20.6 | yes | yes | 96.7 % | 1 | 0 | 0 |
| ETH | 2022-01-15 | 355041 | 8.3 | yes | yes | 94.9 % | 0 | 1 | 0 |
| ETH | 2022-07-15 | 779547 | 21.6 | yes | yes | 96.6 % | 0 | 0 | 0 |
| ETH | 2023-01-15 | 438919 | 8.2 | yes | yes | 96.8 % | 0 | 0 | 0 |
| ETH | 2023-07-15 | 191828 | 2.6 | yes | yes | 95.7 % | 1 | 2 | 1 |
| ETH | 2024-01-15 | 597417 | 8.2 | yes | yes | 96.3 % | 0 | 0 | 0 |
| ETH | 2024-07-15 | 1136136 | 19.4 | yes | yes | 97.1 % | 0 | 0 | 0 |
| ETH | 2025-01-15 | 1139946 | 21.6 | yes | yes | 97.9 % | 0 | 0 | 1 |
| ETH | 2025-07-15 | 1791687 | 17.4 | yes | yes | 96.8 % | 0 | 0 | 0 |
| SOL | 2021-01-15 | 67840 | 38.0 | yes | yes | 94.3 % | 0 | 0 | 0 |
| SOL | 2021-07-15 | 194460 | 29.5 | yes | yes | 94.7 % | 1 | 7 | 2 |
| SOL | 2022-01-15 | 142616 | 9.5 | yes | yes | 96.6 % | 0 | 0 | 0 |
| SOL | 2022-07-15 | 141535 | 17.3 | yes | yes | 95.2 % | 0 | 1 | 1 |
| SOL | 2023-01-15 | 340382 | 32.1 | yes | yes | 94.9 % | 0 | 0 | 0 |
| SOL | 2023-07-15 | 205226 | 24.0 | yes | yes | 95.5 % | 0 | 0 | 0 |
| SOL | 2024-01-15 | 218278 | 10.5 | yes | yes | 96.5 % | 0 | 0 | 0 |
| SOL | 2024-07-15 | 655238 | 21.1 | yes | yes | 96.7 % | 0 | 0 | 0 |
| SOL | 2025-01-15 | 466238 | 25.8 | yes | yes | 97.4 % | 32 | 14 | 9 |
| SOL | 2025-07-15 | 338136 | 10.9 | yes | yes | 94.6 % | 0 | 0 | 0 |

## 5. Known limits

- One venue; SPOT and PERP are separate (the profile comparison was made on SPOT only).
- The sample is 30 pair-days, chosen by the calendar before reading (the 15th of January and July); it is not a random sample and says nothing certain about the most violent days.
- A profile row here is 1/40 of the day's range; a finer grid would show a larger approximation error.
- **The POC is the single largest row.** When two rows are nearly equal, a few per cent of misplaced volume moves it across the profile (the worst day in 4.2), and the value area, grown from the POC, moves with it. Volume in the right row stays high on such a day: the profile is nearly right and its headline level is not.
- The VWAP band uses per-minute average prices; the true trade-level band is a little wider.
- 2025-09 onward was not read.

## 6. Verdict

**MEASUREMENT — no verdict on an edge.** Both are levels with no entry; whether a level is worth drawing is a display decision, and the numbers above say how exact it would be.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**

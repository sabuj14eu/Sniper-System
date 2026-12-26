# Gaps as a hole classifier (plan 5.8) — P1 offline report

Generated 2026-12-26T17:27:35Z · version `p1-gaps-v1` · Binance SPOT and USD-M PERP 1m klines, data.binance.vision · search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. A MEASUREMENT: no entry, no plan. Every number is read from `reports/gaps.json`.

## 1. Suitable for crypto?

**As a "gap fill" study: NOT APPLICABLE** — section 4 counts the population: between neighbouring minutes there is no gap to fill. **As a hole classifier: yes.** It says, for every missing minute, whether every pair lacks it (the exchange) or one pair does.

## 2. Required data source

1m klines of BTC, ETH and SOL, SPOT and PERP apart, each monthly zip verified against the archive's sha256. No volume is used.

## 3. Method

- **EXCHANGE HALT:** a run of minutes missing on all three pairs of the market.
- **PAIR HOLE:** missing on one pair while another has a bar; the cause is NOT KNOWN from klines (pair halted, no trade in that minute, or the archive lacks the bar).
- **NOT LISTED YET:** minutes before the pair's first bar.
- **OUR MISSING DATA** cannot occur in this store (it is the archive itself); on the platform it is the exchange's bars minus the platform's table, which P1 does not read.
- **Step across a hole:** open after against close before, in % and in median 1m ranges of the 1440 minutes before.

## 4a. SPOT: holes by class

| pair | first bar | not listed yet (min) | missing minutes | EXCHANGE HALT holes / min | PAIR HOLE holes / min | mixed holes / min |
|---|---|---|---|---|---|---|
| BTC | 2020-09-01 00:00 | 0 | 1423 | 10 / 1423 | 0 / 0 | 0 / 0 |
| ETH | 2020-09-01 00:00 | 0 | 1424 | 9 / 1193 | 0 / 0 | 1 / 231 |
| SOL | 2020-09-01 00:00 | 0 | 1425 | 9 / 1193 | 1 / 1 | 1 / 231 |

### SPOT: every exchange halt (missing on all three pairs) and the price step across it

| start (UTC) | minutes | BTC step % (median ranges) | ETH step % (median ranges) | SOL step % (median ranges) |
|---|---|---|---|---|
| 2020-11-30 06:00 | 60 | -0.00 (0.0) | +0.01 (0.0) | +0.08 (5.0) |
| 2020-12-21 14:10 | 230 | +0.21 (1.5) | — (the pair's own hole is longer) | — (the pair's own hole is longer) |
| 2020-12-25 02:00 | 60 | -0.00 (0.0) | -0.03 (0.2) | +0.22 (1.4) |
| 2021-02-11 03:41 | 79 | +0.00 (0.0) | -0.01 (0.0) | +0.07 (0.3) |
| 2021-03-06 02:00 | 90 | -0.00 (0.0) | -0.01 (0.0) | +0.00 (0.0) |
| 2021-04-20 02:00 | 150 | +0.00 (0.0) | +0.04 (0.2) | -0.12 (0.2) |
| 2021-04-25 04:01 | 284 | +0.00 (0.0) | -0.00 (0.0) | +0.06 (0.1) |
| 2021-08-13 02:00 | 270 | +0.00 (0.0) | +0.00 (0.0) | +0.00 (0.0) |
| 2021-09-29 07:00 | 120 | -0.02 (0.2) | -0.04 (0.3) | -0.03 (0.1) |
| 2023-03-24 12:40 | 80 | -0.00 (0.0) | -0.00 (0.0) | +0.00 (0.0) |

### SPOT: pair holes (not shared by all three)

| pair | start (UTC) | minutes | of them missing on all pairs | step % | step in median ranges |
|---|---|---|---|---|---|
| ETH | 2020-12-21 14:09 | 231 | 230 | +0.25 | 1.9 |
| SOL | 2020-12-21 14:09 | 231 | 230 | +0.02 | 0.2 |
| SOL | 2023-02-14 16:39 | 1 | 0 | +0.00 | 0.0 |

### SPOT: is there a gap population between neighbouring minutes?

| pair | minute pairs compared | open off the previous close by > 1 median range | > 3 | > 10 | largest | share > 1 |
|---|---|---|---|---|---|---|
| BTC | 2626567 | 166 | 25 | 6 | 67.0 | 0.0063 % |
| ETH | 2626566 | 175 | 17 | 0 | 8.0 | 0.0067 % |
| SOL | 2617924 | 40824 | 8902 | 3715 | 146.0 | 1.5594 % |

By calendar year (count above 1 median range / above 3; the previous day's median 1m range in % of price). A thin market has a tiny median range, so the same small step counts as many ranges:

| pair | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|
| BTC | 27 / 1 (0.076 %) | 62 / 4 (0.116 %) | 17 / 1 (0.079 %) | 38 / 16 (0.036 %) | 15 / 0 (0.055 %) | 7 / 3 (0.042 %) |
| ETH | 9 / 0 (0.105 %) | 48 / 4 (0.144 %) | 16 / 2 (0.100 %) | 84 / 10 (0.039 %) | 12 / 1 (0.071 %) | 6 / 0 (0.089 %) |
| SOL | 37222 / 8892 (0.156 %) | 1989 / 9 (0.221 %) | 1194 / 1 (0.146 %) | 410 / 0 (0.120 %) | 8 / 0 (0.120 %) | 1 / 0 (0.110 %) |

## 4b. PERP: holes by class

| pair | first bar | not listed yet (min) | missing minutes | EXCHANGE HALT holes / min | PAIR HOLE holes / min | mixed holes / min |
|---|---|---|---|---|---|---|
| BTC | 2020-09-01 00:00 | 0 | 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| ETH | 2020-09-01 00:00 | 0 | 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| SOL | 2020-09-14 07:00 | 19140 | 7200 | 0 / 0 | 2 / 7200 | 0 / 0 |

### PERP: every exchange halt (missing on all three pairs) and the price step across it

| start (UTC) | minutes | BTC step % (median ranges) | ETH step % (median ranges) | SOL step % (median ranges) |
|---|---|---|---|---|
| none | | | | |

### PERP: pair holes (not shared by all three)

| pair | start (UTC) | minutes | of them missing on all pairs | step % | step in median ranges |
|---|---|---|---|---|---|
| SOL | 2022-02-26 00:00 | 4320 | 0 | +7.48 | 31.5 |
| SOL | 2022-04-01 00:00 | 2880 | 0 | +7.83 | 37.0 |

### PERP: is there a gap population between neighbouring minutes?

| pair | minute pairs compared | open off the previous close by > 1 median range | > 3 | > 10 | largest | share > 1 |
|---|---|---|---|---|---|---|
| BTC | 2628000 | 62 | 10 | 1 | 14.6 | 0.0024 % |
| ETH | 2628000 | 55 | 8 | 2 | 31.4 | 0.0021 % |
| SOL | 2599200 | 1010 | 4 | 0 | 4.4 | 0.0389 % |

By calendar year (count above 1 median range / above 3; the previous day's median 1m range in % of price). A thin market has a tiny median range, so the same small step counts as many ranges:

| pair | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|
| BTC | 8 / 0 (0.077 %) | 17 / 1 (0.117 %) | 19 / 5 (0.077 %) | 12 / 2 (0.043 %) | 2 / 1 (0.065 %) | 4 / 1 (0.048 %) |
| ETH | 4 / 0 (0.109 %) | 12 / 2 (0.148 %) | 12 / 3 (0.106 %) | 15 / 1 (0.049 %) | 6 / 1 (0.080 %) | 6 / 1 (0.097 %) |
| SOL | 908 / 0 (0.175 %) | 68 / 1 (0.220 %) | 9 / 0 (0.156 %) | 14 / 3 (0.119 %) | 5 / 0 (0.129 %) | 6 / 0 (0.119 %) |

## 5. SPOT halts on the PERP

| SPOT halt start (UTC) | minutes | PERP minutes missing BTC | ETH | SOL |
|---|---|---|---|---|
| 2020-11-30 06:00 | 60 | 0 | 0 | 0 |
| 2020-12-21 14:10 | 230 | 0 | 0 | 0 |
| 2020-12-25 02:00 | 60 | 0 | 0 | 0 |
| 2021-02-11 03:41 | 79 | 0 | 0 | 0 |
| 2021-03-06 02:00 | 90 | 0 | 0 | 0 |
| 2021-04-20 02:00 | 150 | 0 | 0 | 0 |
| 2021-04-25 04:01 | 284 | 0 | 0 | 0 |
| 2021-08-13 02:00 | 270 | 0 | 0 | 0 |
| 2021-09-29 07:00 | 120 | 0 | 0 | 0 |
| 2023-03-24 12:40 | 80 | 0 | 0 | 0 |

## 6. Known limits

- One venue. A halt here is Binance's, not "the market's".
- Three pairs decide "every pair": a halt of exactly these three and no other would read EXCHANGE HALT.
- A minute in which nobody traded and a minute the archive lacks look the same in klines; that is why a pair hole's cause is NOT KNOWN.
- The "CME gap" belongs to CME futures, a source nobody here reads: NOT AVAILABLE.
- 2025-09 onward was not read.

## 7. Verdict

**Gap-fill setup: NOT APPLICABLE** (no population to test; see the last table of each market). **Hole classifier: a measurement, no verdict on an edge.**

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**

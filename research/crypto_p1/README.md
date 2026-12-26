# Crypto studies P1 — offline research harness (HANDOFF)

Written 2026-12-26 00:10 UTC for the next window. Read `docs/CRYPTO_STUDIES_PLAN.md` first (the plan, his five
decisions, and his approval "Start P1 only").

**What this folder is.** Offline research on Binance public history. Nothing here is imported by the platform, no
Dockerfile copies it into an image, it reads no database and writes none, it reaches no exchange account and no
executor. It was run in a throw-away container, never on the box.

**His conditions for P1 (25 Dec 2026, his words):** "No production changes. No database migrations on the live
application. No automatic trading. No executor changes. Do not activate any strategy. P1 approval does not approve P2,
P3 or P4. Return the research results for review before requesting further approval."

## State

| part | state |
|---|---|
| Data: SPOT 1m, USD-M perpetual 1m, funding; BTC / ETH / SOL; 2020-09 .. 2025-08 | downloaded and checksum-verified in that container (540 zips, 0 bad); **NOT in this repository** (1.7 GB): rebuild with the commands below |
| Harness (`p1/`), 106 tests (`tests/`) | written; tests passed there |
| Study 1 ZigZag, 2 Fibonacci plan, 3 Swing setups | first run made; reports in `reports/` |
| Reading of the harness by the window that ordered it | **PARTLY: the cost and fill rules were read; the detectors, the statistics and the report writer were NOT read line by line.** Treat every number as unreviewed until that is done |
| Studies 4 to 12 (Brother Sniper PULLBACK / SMART_SCALP, strategies, Wolfe, Elliott, Forecast, Chart Read, Gaps, Volume Profile approximation error against trade-level data, Anchored VWAP) | **NOT started** |
| Second pass on the perpetual with the actual funding timestamps | **NOT started** (data only) |
| Fibonacci reach rates for 0.618 / 1.272 / 2.0 / 2.618 | NOT done (only the plan TP1 1.0 / TP2 1.618 is scored) |
| FINAL HOLDOUT 2025-09 .. 2026-11 | **NOT READ. Not downloaded. `holdout_ledger.jsonl` does not exist.** `p1/holdout.py` is written and was never run. It is read ONCE per study version, after the code review, and never again |

## First result (PROVISIONAL — validation segment 2023-09 .. 2025-08 only, variant chosen on 2020-09 .. 2023-08)

Three studies × three assets × M1 / M5 / M15 / H1 / H4 = 45 combinations.
**0 ROBUST · 9 NOT WORTH THE COST · 36 NOT ROBUST (5 of them under 100 trades).**
Costs assumed: 0.10 % fee a side (his real fee tier is NOT KNOWN), 0.05 % slippage a round trip, spread 1 bp BTC / ETH
and 2 bp SOL (an assumption: the archive holds no order book). At these costs the cost in R is larger than any gross
result found, most of all on M1 and M5. The tables are in `reports/zigzag.md`, `fib.md`, `swing.md`.

Things in the reports a reader must not miss:
- On M1 a "real minus random" NET difference is positive while net R is strongly negative. The cause found is the
  cost term (real setups sit at higher-ATR moments and pay fewer R of cost), not direction. Gross difference is about 0.
- A STOP entry filled exactly at its trigger shows a small positive gross R on M1 even on a synthetic random walk
  (`reports/fill_engine_null_check.md`). So "NOT WORTH THE COST" on M1 does not mean "an edge before costs".
- H4 intervals are too narrow by an unknown amount (few weekly clusters).
- The deviations from the plan are listed in each report under "Known limits" and in `RUNLOG.md`.

## Rebuild and run (a machine with Python 3 and numpy; about 2 GB of disk; network to Binance's public archive)

```bash
python3 -m venv .venv-p1 && .venv-p1/bin/pip install numpy pytest
```

```bash
cd research/crypto_p1 && for m in spot um funding; do ../../.venv-p1/bin/python -I -m p1.download $m || break; done
```

```bash
cd research/crypto_p1 && ../../.venv-p1/bin/python -I -m p1.build_data spot && ../../.venv-p1/bin/python -I -m p1.build_data um && ../../.venv-p1/bin/python -I -m p1.build_funding && ../../.venv-p1/bin/python -I -m p1.manifest
```

```bash
cd research/crypto_p1 && P1_TESTS=1 ../../.venv-p1/bin/python -m pytest -q tests
```

```bash
cd research/crypto_p1 && ../../.venv-p1/bin/python -I -m p1.run_study zigzag
```

These four commands were NOT re-run from this folder after the copy (in the container the same modules were run from
`/home/user/crypto_p1`, see `RUNLOG.md`): read each module's own header before the first run. `tests/test_port_equivalence.py` compares the detectors with the SignalMesh
Terminal's own source and SKIPS when that source is not on the machine (`P1_TERMINAL_SRC`).

## What comes next, in order

1. Read `p1/detectors.py`, `p1/study.py`, `p1/stats.py`, `p1/report.py` line by line; re-run the three studies and
   compare with `reports/*.json` (the runs were deterministic there).
2. Studies 4 to 12, each with its declared, capped variant family and its own report.
3. The perpetual pass with funding at its actual timestamps.
4. One holdout read per study version, through `p1/holdout.py` only.
5. Return the results to Shyam for review. Only his word starts P2.

## His roadmap after P1 (25 Dec 2026) — NOT approved, NOT started

P2 live ZigZag after every closed 15m candle (pivots stored, never repainted) → P3 HH / HL / LH / LL / BOS / CHoCH on
confirmed pivots → P4 pullbacks, entry zone, SL / TP, alerts, no automatic trading. P2 needs a new table and the
scanner loop: a release of its own with a migration note, on his word.

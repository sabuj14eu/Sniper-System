"""CRYPTO HUNTER — a separate, NON-EXECUTABLE research service (v5.185).

Scans liquid Binance SPOT pairs quoted in USDT on four timeframes
(4h · 1h · 15m · 5m), validates BUY and SELL pending-order PLANS
(LIMIT and STOP), computes entry / stop / targets from stored CLOSED
candles and market structure, estimates costs from the live book and
configured fee assumptions, alerts Telegram through an idempotent
outbox with a global cap per UTC day, and records every candidate,
signal, lifecycle event, alert and provider fault.

Laws this package carries (docs/CRYPTO_HUNTER_PLAN.md):
- It observes. It never places, modifies, cancels or transmits an order
  to Binance or anyone. No module here imports the chart bridge, the
  webhook ingest, the reporters, an executor or an MT5 path, and no row
  it writes carries an order field. A test walks the package to assert
  it (tests/test_crypto_hunter_5185_isolation.py).
- It is its own namespace: package `cryptohunter`, tables `ch_*`, env
  prefix `BB_CRYPTOHUNTER_`, URL prefix `/crypto-hunter`, signal prefix
  `CH`. It imports NOTHING from `stockhunter` and shares with it only the
  platform's database session, templates base and Telegram sender.
- Stale data never becomes a positive. A candle still forming is never a
  closed candle; a closed 5m candle older than its timeframe plus grace
  is STALE and cannot qualify; a run whose witnesses (BTCUSDT, ETHUSDT)
  are stale or whose clock disagrees with the exchange emits nothing.
- Every threshold is UNTESTED until the harness writes a run id beside
  it. Nothing here claims profitability.
"""
from __future__ import annotations

RULE = "crypto_hunter-v1"
SYSTEM = "cryptohunter"
SIGNAL_PREFIX = "CH"
MARKET = "BINANCE_SPOT"
WITNESSES = ("BTCUSDT", "ETHUSDT")
TIMEFRAMES = ("4h", "1h", "15m", "5m")

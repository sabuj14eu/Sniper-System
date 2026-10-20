"""STOCK HUNTER — a separate, NON-EXECUTABLE research service (v5.162).

Scans liquid US-listed common stocks for exceptional momentum and
abnormal volume, validates BUY and SELL setups, computes Entry / SL / TP
from stored closed bars, alerts Telegram through an idempotent outbox,
and records every signal, alert, invalidation and provider error.

Laws this package carries (docs/STOCK_HUNTER_PLAN.md):
- It observes. It never places, routes, dispatches or instructs. No
  module here imports the chart bridge, the webhook ingest or the
  reporters, and no payload it writes carries an order field. A test
  walks the package to assert it (tests/test_stock_hunter_5162.py).
- Stale data never becomes a positive. A symbol whose last closed bar is
  older than the provider delay plus one slot plus grace is STALE and
  cannot qualify; a cycle whose witnesses (SPY, QQQ) are stale emits
  nothing.
- Every threshold is UNTESTED until the harness writes a run id beside
  it. Nothing here claims profitability.
"""
from __future__ import annotations

RULE = "stock_hunter-v1"
SYSTEM = "stockhunter"
SIGNAL_PREFIX = "SH"
WITNESSES = ("SPY", "QQQ")

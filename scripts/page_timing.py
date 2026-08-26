"""Per-section timing of the /chart page (v4.74).

WHY. "This web page getting slow everyday sir" — a complaint that smells
like a query scaling with a table that grows daily (lane observations,
desk messages, mirrored signals all do). The rule of this repo is
findings first: measure WHICH section is slow against the PRODUCTION
data before optimizing anything. This times each component the chart
route computes, in the same order, and prints milliseconds + the row
counts of the growing tables so the trend is visible run over run.

Read-only. Run it inside the app container:
    python -m scripts.page_timing GOLD
    python -m scripts.page_timing GOLD SILVER ETH
"""
from __future__ import annotations

import sys
import time

from app.database import SessionLocal


def _timed(label, fn, out):
    t0 = time.perf_counter()
    try:
        fn()
        note = ""
    except Exception as exc:  # noqa: BLE001 — a broken section still gets timed
        note = f"  FAULT {type(exc).__name__}: {str(exc)[:80]}"
    ms = (time.perf_counter() - t0) * 1000
    out.append((label, ms, note))


def main(symbols: list[str]) -> int:
    db = SessionLocal()
    try:
        from app.models.trading import Candle, DeskMessage, LaneObservation, Signal

        print("growing tables (the daily-slower suspects):")
        for model, name in ((LaneObservation, "lane_observations"),
                            (DeskMessage, "desk_messages"),
                            (Signal, "signals"), (Candle, "candles")):
            print(f"  {name:20s} {db.query(model).count():>10,} rows")

        for raw in symbols:
            sym = raw.upper().strip()
            out: list[tuple] = []
            from app.routers.chart import _bot_state, _levels, _mgmt_journal
            from app.services.adaptive_profile import news_regime, symbol_card
            from app.services.brief import level_ladder
            from app.services.desk import desk_view
            from app.services.market_map import market_map
            from app.services.mgmt import panel

            _timed("desk_view (lanes)", lambda: desk_view(db, sym), out)
            mgmt = {}
            def _p():
                nonlocal mgmt; mgmt = panel(db, sym)
            _timed("mgmt panel", _p, out)
            bot = {}
            def _b():
                nonlocal bot; bot = _bot_state(db, sym, mgmt)
            _timed("bot state (2nd desk_view)", _b, out)
            card = {}
            def _c():
                nonlocal card; card = symbol_card(db, sym, bot)
            _timed("adaptive symbol_card", _c, out)
            _timed("market_map", lambda: market_map(db, sym, bot, card), out)
            _timed("news_regime", lambda: news_regime(db, sym), out)
            _timed("levels (signal mirror)", lambda: _levels(db, sym), out)
            _timed("level ladder", lambda: level_ladder(db, sym), out)
            _timed("mgmt journal", lambda: _mgmt_journal(db, sym), out)

            total = sum(ms for _, ms, _ in out)
            print(f"\n=== /chart?symbol={sym} — sections, slowest first "
                  f"(total {total:.0f} ms) ===")
            for label, ms, note in sorted(out, key=lambda r: -r[1]):
                share = (ms / total * 100) if total else 0
                print(f"  {ms:8.1f} ms  {share:4.0f}%  {label}{note}")
        print("\nRead it like this: the top line is the money. If it is the "
              "same section every run and its ms grows with the table "
              "counts above, that is the query to bound — nothing gets "
              "optimized on a guess.")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:] or ["GOLD"]))

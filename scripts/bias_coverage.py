"""Brain-bias coverage audit (v4.71).

WHY THIS EXISTS. On 2026-08-25 the radar read `SILVER · brain silent 4d`
and `US100 · brain silent 6d` beside LIVE candles for both. The display
was correct (v4.70 says the two streams out loud), so the remaining
question is not a platform question at all: **which symbols has the v18
bias push stopped covering, and for how long?** That question was being
answered by reading a web page and counting badges. This answers it with
the two clocks side by side, per symbol, in a form that can be pasted
straight to the bot session as evidence.

Reads only. Nothing here repairs, backfills, or refreshes a bias — a
stale bias stays stale (Freshness Law); this only says so out loud.

Usage (inside the app container):
    python -m scripts.bias_coverage              # every symbol with a bias row
    python -m scripts.bias_coverage SILVER US100
"""
from __future__ import annotations

import sys

from app.database import SessionLocal
from app.models.trading import MarketBias
from app.services.scanner import bias_freshness
from app.services.scanner import build_snapshot


def _age_h(row_at, symbol: str) -> float | None:
    """Market-clock age in hours (weekend-quiet aware), or None."""
    if row_at is None:
        return None
    from app.services.scanner import _aware, market_reference_time

    return round((market_reference_time(symbol) - _aware(row_at)).total_seconds() / 3600, 1)


def main(symbols: list[str]) -> int:
    db = SessionLocal()
    try:
        rows = db.query(MarketBias).order_by(MarketBias.symbol).all()
        if symbols:
            want = {s.upper().strip() for s in symbols}
            rows = [r for r in rows if r.symbol in want]
            for s in sorted(want - {r.symbol for r in rows}):
                print(f"{s}: NO BIAS ROW AT ALL — the brain has never "
                      f"posted a bias for this symbol")
        silent: list[tuple[str, float | None]] = []
        print(f"\n=== BRAIN BIAS COVERAGE — {len(rows)} symbol(s) with a bias row ===")
        print("Two independent clocks per line. They are allowed to disagree.\n")
        for r in rows:
            valid, stale_h = bias_freshness(r, r.symbol)
            bias_age = _age_h(r.updated_at, r.symbol)
            council_age = _age_h(r.council_as_of, r.symbol)
            spread_age = _age_h(r.spread_at, r.symbol)
            try:
                snap = build_snapshot(db, r.symbol, "15m")
            except Exception as exc:  # a broken symbol must not hide the rest
                snap = {"_err": repr(exc)}
            candle_fresh = bool(snap.get("candle_fresh"))
            candle_age = snap.get("candle_age_min")
            verdict = "LIVE" if valid else "BRAIN SILENT"
            if not valid:
                silent.append((r.symbol, stale_h))
            print(f"{r.symbol:10s} {verdict:12s}"
                  f" bias={r.trend:8s} src={r.source or '—':16s}"
                  f" bias_age={bias_age if bias_age is not None else '—'}h"
                  f"  council_age={council_age if council_age is not None else '—'}h"
                  f"  spread_age={spread_age if spread_age is not None else '—'}h")
            print(f"{'':10s} {'':12s} our candles:"
                  f" {'LIVE' if candle_fresh else 'NO DATA'}"
                  f" age={candle_age if candle_age is not None else '—'}min"
                  f" structure={snap.get('structure') or '—'}"
                  + (f"  [snapshot error {snap['_err']}]" if snap.get("_err") else ""))
        if not silent:
            print("\n✅ every bias row above is inside the freshness window — "
                  "no coverage gap to report")
            return 0
        print(f"\n🚨 {len(silent)} symbol(s) the brain has gone silent on. "
              f"Their candles are unaffected — this is a PUSH COVERAGE gap "
              f"on the bot box, not a platform fault:")
        for sym, stale_h in silent:
            days = round((stale_h or 0) / 24, 1)
            print(f"  {sym}: last bias {stale_h}h ago ({days}d on the market clock)")
        print("\nPaste this to the brain session:")
        print("  The platform's bias ingest is up and accepting; these symbols")
        print("  simply stopped arriving — " + ", ".join(
            f"{s} ({round((h or 0) / 24, 1)}d)" for s, h in silent) + ".")
        print("  Please check whether the v18 bias push still includes them.")
        print("  Do NOT backfill an old opinion with a new timestamp: post the")
        print("  bias the council holds NOW, or leave it silent. A refreshed")
        print("  clock on an old view is the one outcome worse than silence.")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

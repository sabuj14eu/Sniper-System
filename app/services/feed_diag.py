"""🔌 FEED DIAGNOSIS — why is the newest closed bar old? (v5.16)

WHY THIS EXISTS. The desk could say a feed was STALE but never why.
Shyam read "latest closed 15m bar 20:30 UTC" at 21:46 with the market
chip saying OPEN, and the only available answer was "DATA STALE, judged
on old bars" — a symptom wearing the costume of a diagnosis. STALE is
one word covering at least four different facts, and they call for
opposite actions: a broker's nightly break is nothing, a dead reporter
is an incident.

WHAT THIS MEASURES. One question, answered from stored candles only:
is this symbol behind ALONE, or is the whole feed behind with it? That
is decidable — the cohort of other tracked symbols is right there in the
same table — and it separates "the platform stopped receiving" from
"this instrument stopped printing".

WHAT IT REFUSES TO DO. It never concludes a symbol is delisted, retired
or "not expected" from silence. Silence is the symptom under
investigation; a rule that reads silence as "nothing was due" would let
a real outage suppress its own alarm. SYMBOL_ONLY is where the evidence
runs out, and it says so: a stopped feed and a broker session break are
indistinguishable from candles alone, so the state names both and
declares neither.

NOT A GATE. Nothing here approves, rejects or colours a signal, and no
planner reads this module — it explains a screen, it does not decide.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.trading import Candle
from app.services.market_time import TF_MINUTES, aware, market_status
from app.services.read_cache import ttl_cache

RULE = "feed-diag-v1"

# A bar may be late by one whole bar plus slack before "behind" means
# anything — a 15m feed is not broken at 15m01s.
BEHIND_BARS = 2
# Fewer comparable peers than this and the cohort cannot answer the
# question. CANNOT SEPARATE is a first-class outcome here, not a
# failure to try.
MIN_PEERS = 3
# A symbol with nothing for a week is not a live peer; including it
# would let long-dead rows vote that "everyone is behind".
PEER_LOOKBACK_DAYS = 7


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@ttl_cache(60)
def _coverage(db: Session, tf: str) -> dict:
    """{symbol: newest stored ts} for one timeframe — ONE grouped query,
    cached ONCE for every symbol rather than once PER symbol.

    v5.12 was the lesson: a read model called "cheap" measured 2,180 ms
    on the box. The cohort here is identical for every asset on the
    desk, so caching it per symbol would have run the same aggregation
    nineteen times a minute to produce nineteen identical answers.
    """
    # v5.255 — the same answer, one index probe per symbol. The grouped read
    # (`max(ts) ... WHERE tf = :tf GROUP BY symbol`) walks every row of the
    # timeframe to return about thirty stamps: 3.4 s on the box (profile of
    # 6 Dec 2026), and this cache is cold once a minute in each of four
    # workers. `(symbol, tf, ts)` is the candle table's unique key, so the
    # newest stamp of one symbol and timeframe is its last index entry.
    from app.services.desk import tracked_symbols

    out = {}
    for s in tracked_symbols(db):
        ts = db.query(func.max(Candle.ts)).filter(Candle.symbol == s, Candle.tf == tf).scalar()
        if ts is not None:
            out[s] = aware(ts)
    return out


def feed_diagnosis(db: Session, symbol: str, tf: str = "15m",
                   now: datetime | None = None) -> dict:
    """Never raises. Every branch returns the same keys, so the template
    reads fields instead of branching on shape."""
    now = aware(now) if now else _utcnow()
    bar_min = TF_MINUTES.get(tf, 15)
    base = {
        "rule": RULE, "symbol": symbol, "tf": tf, "as_of": now,
        "state": "CANNOT_SEPARATE", "newest_ts": None, "age_min": None,
        "behind_after_min": bar_min * BEHIND_BARS,
        "peers_total": 0, "peers_behind": 0, "peers_current": 0,
        "stopped_together": 0, "cohort_example": [],
        "detail": "", "note": "",
    }
    try:
        newest = _coverage(db, tf)
    except Exception as exc:                    # noqa: BLE001 — state, not crash
        return {**base, "state": "FAULT",
                "detail": f"could not read candle coverage: "
                          f"{type(exc).__name__}: {str(exc)[:120]}"}

    mine = newest.get(symbol)
    if mine is None:
        return {**base, "state": "NEVER_POSTED",
                "detail": f"no {tf} candles stored for {symbol} at all",
                "note": "never posted is not the same fact as stopped — "
                        "this symbol has no history to be behind."}

    # Ages on the WALL clock deliberately. The cohort question is "did
    # other feeds keep printing while this one did not", and that is a
    # wall-clock question; the market clock would freeze every symbol
    # together and erase the very contrast being measured.
    age = int((now - mine).total_seconds() // 60) - bar_min
    age = max(age, 0)
    base.update({"newest_ts": mine, "age_min": age})
    limit = bar_min * BEHIND_BARS
    if age <= limit:
        return {**base, "state": "LIVE",
                "detail": f"newest closed {tf} bar is {age}m past its close "
                          f"(behind only after {limit}m)"}

    cutoff = now - timedelta(days=PEER_LOOKBACK_DAYS)
    peers = {s: ts for s, ts in newest.items() if s != symbol and ts >= cutoff}
    behind = {s: ts for s, ts in peers.items()
              if int((now - ts).total_seconds() // 60) - bar_min > limit}
    together = sorted(s for s, ts in behind.items()
                      if abs((ts - mine).total_seconds()) <= bar_min * 60)
    base.update({"peers_total": len(peers), "peers_behind": len(behind),
                 "peers_current": len(peers) - len(behind),
                 "stopped_together": len(together),
                 "cohort_example": together[:6]})

    ms = market_status(symbol, now)
    if not ms["open"]:
        return {**base, "state": "MARKET_CLOSED",
                "detail": f"{symbol}'s market is closed — {ms['why']}",
                "note": "a closed market cannot print a newer bar; this "
                        "age is expected and is not a feed fault."}

    if len(peers) < MIN_PEERS:
        return {**base, "state": "CANNOT_SEPARATE",
                "detail": f"only {len(peers)} comparable {tf} peer(s) with "
                          f"data in {PEER_LOOKBACK_DAYS}d — too few to tell "
                          f"a platform-wide stop from this symbol's own",
                "note": "the cohort is the evidence; without one this "
                        "stays undiagnosed rather than guessed."}

    if len(behind) * 2 >= len(peers):
        return {**base, "state": "FEED_WIDE",
                "detail": f"{len(behind)} of {len(peers)} tracked {tf} feeds "
                          f"are behind too"
                          + (f", {len(together)} of them stopped within one "
                             f"bar of {symbol}" if together else ""),
                "note": "this is not this symbol's fault — the platform "
                        "stopped receiving. Check the reporter before "
                        "reading anything into the price."}

    return {**base, "state": "SYMBOL_ONLY",
            "detail": f"{len(peers) - len(behind)} of {len(peers)} tracked "
                      f"{tf} feeds are current — {symbol} alone is behind",
            "note": "stored candles cannot separate a stopped feed for "
                    "this symbol from a broker session break on it. Both "
                    "look exactly like this; neither is claimed here."}

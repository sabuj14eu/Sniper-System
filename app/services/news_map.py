"""Deterministic news→asset mapping — P0.1 (v2.4).

When the calendar feed does not say which markets an event touches, the
platform derives it from FIXED rules — currency first, then title
keywords — and records WHY as a mapping note. Rules are data, not model
guesses: the same event always maps to the same symbols, and the reason
is visible wherever the event is shown.

Freshness Law corollary: an event whose currency/keywords match nothing
maps to NO symbols with reason "no rule matched" — it never silently
attaches to every market, and never disappears.
"""
from __future__ import annotations

# Currency → canonical platform symbols. USD events touch every USD-quoted
# market we track (all 8 core markets are USD-quoted) — that is the honest
# deterministic rule, not an exaggeration: a Fed decision moves gold,
# indices, USD pairs and crypto.
CURRENCY_SYMBOLS: dict[str, list[str]] = {
    "USD": ["GOLD", "SILVER", "US100", "US30", "EURUSD", "USDJPY", "BTC", "ETH"],
    "EUR": ["EURUSD"],
    "JPY": ["USDJPY"],
    "GBP": ["GBPUSD"],
    "AUD": ["AUDUSD"],
    "CAD": ["USDCAD"],
    "CHF": ["USDCHF"],
    "NZD": ["NZDUSD"],
    "CNY": ["GOLD", "US100", "US30"],   # China data moves risk + metals
}

# Title keywords add symbols on top of the currency rule (checked on the
# lowercase title). Order matters only for the note; the sets union.
TITLE_KEYWORDS: list[tuple[str, list[str]]] = [
    ("gold", ["GOLD"]),
    ("oil", ["OIL"]), ("crude", ["OIL"]), ("opec", ["OIL"]),
    ("bitcoin", ["BTC", "ETH"]), ("crypto", ["BTC", "ETH"]),
    ("natural gas", []),  # tracked keyword, no platform market — stays empty
]


def map_event(currency: str | None, title: str | None) -> tuple[list[str], str]:
    """(symbols, reason) for one calendar event. Pure function of its
    inputs — same event, same answer, forever auditable."""
    cur = (currency or "").upper().strip()
    low = (title or "").lower()
    symbols: list[str] = []
    reasons: list[str] = []
    if cur in CURRENCY_SYMBOLS:
        symbols.extend(CURRENCY_SYMBOLS[cur])
        reasons.append(f"currency {cur} → {'all USD-quoted markets' if cur == 'USD' else ', '.join(CURRENCY_SYMBOLS[cur])}")
    for kw, syms in TITLE_KEYWORDS:
        if kw in low and syms:
            add = [s for s in syms if s not in symbols]
            if add:
                symbols.extend(add)
                reasons.append(f"title '{kw}' → {', '.join(add)}")
    if not symbols:
        return [], f"no rule matched (currency={cur or '?'}) — verify manually"
    return symbols, "; ".join(reasons)


def backfill_mappings(db) -> int:
    """One-time repair for events stored before v2.4: they carry no
    mapping_note and (from the live feed) usually an EMPTY affected_symbols
    list, which made every per-symbol news panel say 'Nothing scheduled' —
    missing news masquerading as no news (Freshness Law violation).
    Idempotent: only touches rows with mapping_note IS NULL. Runs at
    startup; the same deterministic rules as live ingest."""
    from app.models.trading import EconomicEvent

    from app.routers.webhooks import canonical_symbol

    fixed = 0
    for e in db.query(EconomicEvent).filter(EconomicEvent.mapping_note.is_(None)).all():
        if e.affected_symbols:
            e.mapping_note = "from feed (backfilled marker)"
        else:
            symbols, reason = map_event(e.currency, e.title)
            e.affected_symbols = symbols
            e.mapping_note = f"backfilled: {reason}"
        fixed += 1
    # Normalization sweep (idempotent, all rows): feed-provided symbols may
    # be raw broker names (XAUUSD, BTCUSD) — every filter and the planner
    # news gate match canonical names, so a raw name would hide a HIGH
    # event from the very symbol it affects.
    for e in db.query(EconomicEvent).all():
        raw = e.affected_symbols or []
        canon = list(dict.fromkeys(canonical_symbol(str(s)) for s in raw))
        if canon != raw:
            e.affected_symbols = canon
            e.mapping_note = ((e.mapping_note or "") + " · symbols canonicalized")[:255]
            fixed += 1
    # Near-duplicate sweep: same title within 30 minutes = one event that
    # the feed rescheduled by minutes between fetches — keep the newest
    # time, delete the twin (idempotent).
    from datetime import timedelta

    by_title: dict[str, list] = {}
    for e in db.query(EconomicEvent).order_by(EconomicEvent.event_time.asc()).all():
        by_title.setdefault(e.title, []).append(e)
    for rows in by_title.values():
        prev = None
        for e in rows:
            if prev is not None and (e.event_time - prev.event_time) <= timedelta(minutes=30):
                db.delete(prev)   # keep the later (refined) time
                fixed += 1
            prev = e
    if fixed:
        db.commit()
    return fixed

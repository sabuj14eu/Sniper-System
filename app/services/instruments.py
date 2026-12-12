"""Instruments — THE NAMES THIS PLATFORM HOLDS A SERIES FOR (instruments-v1, 5.266).

WHY THIS EXISTS. On 8 Dec 2026 the Terminal window listed NAS100, DOGE,
LINK and US30Y as instruments and found no 1m or 15m bar for any of them;
it also showed US10Y's 103-day-old 15m series beside `market_status.open
= true`. Read on the box (block W12, 18:08 UTC): the candle table has no
row at all under DOGE, LINK, US30Y or NAS100 — NAS100 is an ingest ALIAS
of US100 (`webhooks.SYMBOL_ALIASES`), and US10Y is retired
(`engineering.RETIRED_SYMBOLS`). Every one of those facts existed; no
read route carried them, so a reader could only infer "no feed" from a
silent series, and inferring from silence is the fault this platform has
paid for more than once.

THE RULE. The list is the candle table's own rows, grouped — never a
configured wish-list: a name is here because a bar is stored under it.
- A name ABSENT from the list has NO series on this platform. That is a
  different fact from "quiet market" and from "retired".
- An ALIAS is never a series of its own: the ingest stores it under the
  name the map gives (NAS100 -> US100).
- RETIRED is the record's own words, beside the old series it explains.
- A yield-named symbol (series-identity-v1) says what the name means and
  that the SOURCE of each series decides which instrument its bars are.

The count is one pass over the table, so it is a snapshot (TTL below),
computed in a background thread and never warmed by the sweeper. The
answer says when it was counted; `newest` is true as of that moment, and
`/market/candles` remains the place to read a series' live freshness.
Read-only: nothing here writes a bar, a signal, or anything an executor
reads.
"""
from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.services import snapshots as S

RULE = "instruments-v1"
TTL_S = 300
MAX_NAMES = 200


def _iso(ts) -> str | None:
    from app.services.market_time import aware

    return aware(ts).isoformat() if ts is not None else None


def compute(db: Session) -> dict:
    """Stored facts only: symbol -> timeframe -> source, with counts and ends.
    Nothing that depends on the clock is kept here (the route adds it)."""
    from app.models.trading import Candle
    from app.services.market_time import TF_MINUTES

    grouped = (db.query(Candle.symbol, Candle.tf, Candle.source, func.count(Candle.id),
                        func.min(Candle.ts), func.max(Candle.ts))
               .group_by(Candle.symbol, Candle.tf, Candle.source).all())
    table: dict[str, dict[str, list]] = {}
    for symbol, tf, source, n, lo, hi in grouped:
        table.setdefault(symbol, {}).setdefault(tf, []).append((source or "unknown", int(n), lo, hi))
    out = []
    for symbol in sorted(table):
        series = []
        for tf in sorted(table[symbol], key=lambda t: (TF_MINUTES.get(t, 10 ** 6), t)):
            parts = sorted(table[symbol][tf], key=lambda p: p[0])
            series.append({
                "tf": tf,
                "bars": sum(p[1] for p in parts),
                "oldest": _iso(min(p[2] for p in parts)),
                "newest": _iso(max(p[3] for p in parts)),
                "sources": [{"source": p[0], "bars": p[1], "newest": _iso(p[3])} for p in parts],
            })
        out.append({"symbol": symbol, "timeframes": [s["tf"] for s in series], "series": series})
    return {"rule": RULE, "instruments": out}


SNAP = S.register(S.Snapshot("instruments", compute, ttl_s=TTL_S, warm_in_sweep=False))


def _stored_for() -> dict[str, list[str]]:
    from app.routers.webhooks import SYMBOL_ALIASES

    out: dict[str, list[str]] = {}
    for alias, name in SYMBOL_ALIASES.items():
        out.setdefault(name, []).append(alias)
    return {k: sorted(v) for k, v in out.items()}


def _retired(symbol: str) -> dict | None:
    from app.services.engineering import is_retired

    rec = is_retired(symbol)
    return {"since": rec[0], "reason": rec[1]} if rec else None


def _lookup(names: list[str], held: dict[str, dict] | None) -> list[dict]:
    from app.routers.webhooks import canonical_symbol

    out = []
    for raw in names:
        asked = raw.upper()
        stored_as = canonical_symbol(asked)
        it = held.get(stored_as) if held is not None else None
        out.append({"asked": asked, "stored_as": stored_as,
                    # None = the table was not read (cold); never False for that
                    "held": (it is not None) if held is not None else None,
                    "is_alias": stored_as != asked,
                    "timeframes": list(it["timeframes"]) if it else [],
                    "retired": _retired(stored_as)})
    return out


def answer(db: Session, names: list[str] | None, instrument_kind) -> dict:
    """The route's body. `instrument_kind` is the mirror's own helper, passed in
    so this file and the other market routes say one thing about a symbol."""
    from datetime import datetime, timezone

    from app.routers.webhooks import SYMBOL_ALIASES
    from app.services.market_time import market_status
    from app.services.series_identity import RULE as IDENTITY_RULE, YIELD_SOURCES, YIELD_SYMBOLS

    snap = SNAP.cached(db)
    stored_for = _stored_for()
    base = {
        "rule": RULE,
        "ttl_s": TTL_S,
        "aliases": {
            "map": dict(SYMBOL_ALIASES),
            "rule": ("applied on ingest: the name is upper-cased, an 'EXCHANGE:' prefix is dropped, then the map "
                     "is read; if the name is not in it, a dated-contract suffix (_U6, _Z6 ...) is stripped and "
                     "the map is read again. A name on the left is never a series of its own."),
        },
        "means": ("`instruments` is the candle table's own rows, grouped. A name ABSENT from it has NO series on "
                  "this platform — not a quiet market and not a retired one. `newest` is true as of "
                  "`computed_at`; read /api/v1/market/candles for a series' live freshness."),
    }
    if snap is None:
        st = SNAP.status()
        return {**base, "state": st["state"] if st["state"] != "FRESH" else "COMPUTING",
                "error": st.get("error", ""), "computed_at": None, "age_s": None, "snap_state": None,
                "count": None, "instruments": None,
                "note": ("the table has not been counted since this process started — the count runs in the "
                         "background; ask again in a few seconds. null is 'not read', never 'none held'."),
                "lookup": _lookup(names, None) if names else None}

    items = []
    for it in snap["instruments"]:
        sym = it["symbol"]
        row = {**it, "stored_for": stored_for.get(sym, []), "retired": _retired(sym),
               "instrument": instrument_kind(sym), "market_status": market_status(sym)}
        if sym in YIELD_SYMBOLS:
            row["name_means"] = YIELD_SYMBOLS[sym]
            row["identity_note"] = (f"bars stored under {sym} whose source is not one of {list(YIELD_SOURCES)} are a "
                                    f"DIFFERENT instrument (the broker's note price, which moves inversely) — "
                                    f"read each series' sources ({IDENTITY_RULE})")
        items.append(row)
    held = {i["symbol"]: i for i in items}
    return {**base, "state": "OK", "error": "",
            "computed_at": datetime.fromtimestamp(snap["snap_as_of"], tz=timezone.utc).isoformat(),
            "age_s": snap["snap_age_s"], "snap_state": snap["snap_state"],
            "count": len(items), "instruments": items,
            "lookup": _lookup(names, held) if names else None}

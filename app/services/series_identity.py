"""Series identity — ONE NAME, ONE INSTRUMENT (series-identity-v1, v5.157).

WHY THIS EXISTS. `US10Y` means the 10-year Treasury YIELD, in percent —
decided once and recorded (docs/OPEN_ITEMS.md C10, 2026-09-02). The
candle table under that name holds TWO instruments:

- the broker's `UST10Y_U6` CFD, the T-NOTE **PRICE** (~108), on 15m / 1h /
  4h / 1d, pushed by the MT5 reporter from v4.26 until the contract rolled
  with no successor on 2026-08-27 20:58 UTC (engineering.RETIRED_SYMBOLS);
- the Treasury's daily par **YIELD** (~4-5 %), 1d only, source
  `us-treasury-par-yield-v1`, posted by the bot box since 5.100 (2026-09-24).

A note price and its yield move INVERSELY. Every reader that took the
name at its word — reaction-v1's yield leg, macro-reactions-v2's US10Y
asset and confirmation leg, trend-ctx-v1's 1d EMA200 — read note-price
bars with the yield's sign, and the 1d EMA200 blended 108s and 5s into
83.233 and printed `trend DOWN`. That is not degraded data, it is
corrupted data (CLAUDE.md, the clock law), and an inverted bias is not a
degraded one (geo_news, the C10 citation).

THE RULE. Each bar is classified by TWO WITNESSES, never one:
- LEVEL: a US 10-year yield has never printed above 16 % (1981: 15.8 %);
  a 10-year note price has never printed below 80. `YIELD_MAX = 20` and
  `NOTE_PRICE_MIN = 50` leave a factor-of-two gap on each side, and a
  close between them is UNKNOWN, never a guess.
- PROVENANCE: `Candle.source`. The par-yield poster stamps a known
  constant; a bar carrying it whose level says note price is a CONFLICT,
  not a yield.
Nothing is renamed, deleted or converted: history under a name was
measured against the old meaning (C10), so the note-price bars stay
where they are and are EXCLUDED, by name, from every read that means the
yield. Inverting a direction (price UP ⇔ yield DOWN) would be exact and
is NOT done here — a conversion is a decision Shyam makes once and
records; until then UNKNOWN beats converted.

The sweep (`scripts.series_identity`) asks the same question of every
symbol: does one (symbol, timeframe) series carry a seam — an adjacent-
bar jump no market makes — and do a symbol's timeframes agree on the
level of their newest bar? Deterministic, printed, never acted on.
"""
from __future__ import annotations

from datetime import datetime
from typing import Iterable

from sqlalchemy.orm import Session

from app.models.trading import Candle
from app.services.market_time import aware

RULE = "series-identity-v1"

YIELD = "YIELD"
NOTE_PRICE = "NOTE_PRICE"
CONFLICT = "CONFLICT"
UNKNOWN = "UNKNOWN"
PRICE = "PRICE"          # an ordinary priced instrument — the name carries one meaning

# Names that MEAN a yield in percent (C10). Anything else stored under them is not them.
YIELD_SYMBOLS = {"US10Y": "10-year Treasury yield, percent (C10, 2026-09-02)",
                 "US02Y": "2-year Treasury yield, percent (poster since 5.100)"}
YIELD_SOURCES = ("us-treasury-par-yield-v1",)
# 5.281 — where the T-note PRICE lives since it got its own name: the ingest writes the broker's
# `UST10Y_*` contract under this symbol, never under the yield's. A price, read as a price.
NOTE_PRICE_SYMBOLS = {"US10Y": "UST10Y"}
NOTE_PRICE_MEANING = ("the 10-year Treasury NOTE's PRICE (broker contract), not the yield: it moves "
                      "OPPOSITE to the yield (price up = yield down); shown as stored, never converted")
YIELD_MAX = 20.0         # no US 10-year yield has printed above 16 %
NOTE_PRICE_MIN = 50.0    # no 10-year note price has printed below 80

# The sweep's seam rule: no tracked market moves this much between two
# ADJACENT closed bars of the same series; an instrument change does. The
# same jump across a hole in the backfill (bars more than one timeframe
# apart) is a GAP — history on both sides, nothing to check (v5.158).
SEAM_JUMP_PCT = 40.0
# The sweep's cross-timeframe rule: a symbol's timeframes close within this
# of each other when they are one instrument (the newest bar of each).
TF_LEVEL_TOLERANCE_PCT = 25.0


def bar_kind(symbol: str, close: float | None, source: str | None = "") -> str:
    """What one bar under `symbol` is. PRICE for ordinary symbols; for a
    yield-named symbol YIELD / NOTE_PRICE / CONFLICT / UNKNOWN."""
    sym = (symbol or "").upper()
    if sym not in YIELD_SYMBOLS:
        return PRICE
    try:
        c = float(close)
    except (TypeError, ValueError):
        return UNKNOWN
    by_level = YIELD if c < YIELD_MAX else NOTE_PRICE if c >= NOTE_PRICE_MIN else UNKNOWN
    if (source or "") in YIELD_SOURCES and by_level != YIELD:
        return CONFLICT            # the poster's stamp on a bar that is not a yield
    return by_level


def is_yield_symbol(symbol: str) -> bool:
    return (symbol or "").upper() in YIELD_SYMBOLS


def split(symbol: str, rows: Iterable[Candle]) -> dict:
    """Partition bars by kind. For an ordinary symbol everything is `kept`."""
    kept, excluded, kinds = [], [], {}
    for r in rows:
        k = bar_kind(symbol, getattr(r, "close", None), getattr(r, "source", ""))
        kinds[k] = kinds.get(k, 0) + 1
        (kept if k in (YIELD, PRICE) else excluded).append(r)
    return {"kept": kept, "excluded": excluded, "kinds": kinds,
            "excluded_n": len(excluded), "rule": RULE}


def yield_bars(symbol: str, rows: Iterable[Candle]) -> list[Candle]:
    """Only the bars that ARE the named instrument (all of them for an ordinary symbol)."""
    return split(symbol, rows)["kept"]


def wrong_instrument(symbol: str, rows: Iterable[Candle]) -> bool:
    """True when ANY bar in `rows` is not the named instrument — a window
    that mixes kinds is refused whole, never trimmed to the convenient part."""
    return split(symbol, rows)["excluded_n"] > 0


def note_for(symbol: str, kinds: dict) -> str:
    """The sentence a reader sees beside an exclusion."""
    sym = (symbol or "").upper()
    parts = [f"{n} {k.lower().replace('_', '-')} bar(s)" for k, n in sorted(kinds.items()) if k not in (YIELD, PRICE)]
    return (f"{sym} means {YIELD_SYMBOLS.get(sym, 'the named instrument')}; "
            f"{', '.join(parts) or 'no foreign bars'} stored under the name are NOT it "
            f"(the broker's T-note PRICE, retired 2026-08-27, moves inversely) — excluded, never converted ({RULE})")


def identity(db: Session, symbol: str, tf: str) -> dict:
    """One (symbol, tf) series: counts per kind, newest bar per kind, verdict."""
    rows = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf)
            .order_by(Candle.ts.asc()).all())
    kinds: dict[str, int] = {}
    newest: dict[str, datetime] = {}
    sources: dict[str, int] = {}
    for r in rows:
        k = bar_kind(symbol, r.close, r.source)
        kinds[k] = kinds.get(k, 0) + 1
        newest[k] = aware(r.ts)
        sources[r.source or ""] = sources.get(r.source or "", 0) + 1
    real = {k: n for k, n in kinds.items() if k != UNKNOWN}
    if not rows:
        verdict = "EMPTY"
    elif CONFLICT in kinds:
        verdict = "CONFLICT"
    elif len(real) > 1:
        verdict = "MIXED"
    else:
        verdict = "ONE INSTRUMENT"
    return {"rule": RULE, "symbol": symbol, "tf": tf, "n": len(rows), "kinds": kinds,
            "newest": {k: v.isoformat() for k, v in newest.items()}, "sources": sources, "verdict": verdict}


_TF_MIN = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}


def _seam(rows: list[Candle], tf: str) -> dict:
    """Largest close-to-close jump between consecutive STORED bars, as a
    percent of the earlier close, with the distance between those two bars
    in timeframe units. v5.158: the first box run flagged BTC 2013, ETH 2017
    and OIL 2020-04-20 — real history on either side of a one-to-three-day
    hole in the backfill. A jump across a hole is a GAP, a jump between two
    ADJACENT bars is a SEAM; only the seam can be an instrument change."""
    worst, at, prev, gap_bars = 0.0, None, None, None
    unit = _TF_MIN.get(tf, 0)
    for r in rows:
        if prev is not None and prev.close:
            j = abs(float(r.close) / float(prev.close) - 1.0) * 100.0
            if j > worst:
                worst, at = j, (aware(prev.ts), float(prev.close), aware(r.ts), float(r.close))
                gap_bars = (round((at[2] - at[0]).total_seconds() / 60.0 / unit, 1) if unit else None)
        prev = r
    adjacent = gap_bars is not None and gap_bars <= 1.0
    return {"max_jump_pct": round(worst, 2),
            "at": (f"{at[0].isoformat()} {at[1]:g} → {at[2].isoformat()} {at[3]:g}" if at else None),
            "gap_bars": gap_bars, "kind": (None if at is None else ("SEAM" if adjacent else "GAP"))}


def sweep(db: Session, symbols: list[str] | None = None, tfs: tuple[str, ...] = ("15m", "1h", "4h", "1d")) -> list[dict]:
    """Every (symbol, tf): n, close span, sources, kind counts, the worst
    seam, and the symbol-level agreement of newest closes across
    timeframes. A finding is a line to read, never an action."""
    if symbols is None:
        symbols = sorted({s for (s,) in db.query(Candle.symbol).distinct().all()})
    out = []
    for sym in symbols:
        per_tf = []
        newest_close: dict[str, float] = {}
        for tf in tfs:
            rows = (db.query(Candle).filter(Candle.symbol == sym, Candle.tf == tf)
                    .order_by(Candle.ts.asc()).all())
            if not rows:
                continue
            ident = identity(db, sym, tf)
            closes = [float(r.close) for r in rows]
            seam = _seam(rows, tf)
            newest_close[tf] = closes[-1]
            flags = []
            if ident["verdict"] in ("MIXED", "CONFLICT"):
                flags.append(ident["verdict"])
            if seam["max_jump_pct"] >= SEAM_JUMP_PCT:
                flags.append(seam["kind"] or "SEAM")      # SEAM between adjacent bars; GAP across a hole
            per_tf.append({"tf": tf, "n": len(rows), "min_close": min(closes), "max_close": max(closes),
                           "newest_close": closes[-1], "newest_ts": aware(rows[-1].ts).isoformat(),
                           "kinds": ident["kinds"], "sources": ident["sources"], "verdict": ident["verdict"],
                           "seam": seam, "flags": flags})
        if not per_tf:
            continue
        lo, hi = min(newest_close.values()), max(newest_close.values())
        tf_spread_pct = round((hi / lo - 1.0) * 100.0, 2) if lo > 0 else None
        sym_flags = sorted({f for t in per_tf for f in t["flags"]})
        if tf_spread_pct is not None and tf_spread_pct > TF_LEVEL_TOLERANCE_PCT:
            sym_flags.append("TF_DISAGREE")
        # a GAP alone is a hole in the backfill with history on both sides — noted, not a CHECK
        check = [f for f in sym_flags if f != "GAP"]
        out.append({"symbol": sym, "yield_name": is_yield_symbol(sym), "tfs": per_tf,
                    "newest_close_by_tf": newest_close, "tf_level_spread_pct": tf_spread_pct,
                    "flags": sym_flags,
                    "verdict": "CHECK" if check else ("ONE INSTRUMENT · GAP" if sym_flags else "ONE INSTRUMENT")})
    return out


def newest_bar_age(db: Session, symbol: str, tfs: tuple[str, ...], now: datetime) -> dict:
    """Newest bar per timeframe for one symbol, kind named — for the feed
    health line, which must not call a daily yield bar a live intraday leg."""
    out = {}
    for tf in tfs:
        r = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf)
             .order_by(Candle.ts.desc()).first())
        if r is None:
            out[tf] = None
            continue
        out[tf] = {"ts": aware(r.ts), "age_min": int((now - aware(r.ts)).total_seconds() // 60),
                   "kind": bar_kind(symbol, r.close, r.source), "close": float(r.close)}
    return out


__all__ = ["RULE", "YIELD", "NOTE_PRICE", "CONFLICT", "UNKNOWN", "PRICE", "YIELD_SYMBOLS", "YIELD_SOURCES",
           "YIELD_MAX", "NOTE_PRICE_MIN", "bar_kind", "is_yield_symbol", "split", "yield_bars",
           "wrong_instrument", "note_for", "identity", "sweep", "newest_bar_age"]

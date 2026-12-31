"""TRADING TERMINAL — the chart's live end (v5.317). DISPLAY ONLY.

Why it exists. Measured on 31 Dec 2026 with a stand-in service and a price that changed four times a second: the
service sent a state message about once a second, the page read the quotes every second and the bars every TWO, and
the three rhythms never met. The forming candle moved once in 2.0 s (4.0 s when one reading fell between two
messages) and then went to the price in one step. Shyam's words: "our chart is not smoothly run. sleep, jump".

What this is. Between two state messages the service posts a small message to the door `tick`: the two newest bars
of the chart a person has open, the broker's quote read beside them and, when the page asks, the broker's depth of
market. The page reads it a few times a second (`live.json`) and moves the forming candle and the bid / ask lines
together. The bars are the BROKER'S OWN bars (`copy_rates_from_pos`): nothing is built from quotes and nothing is
smoothed between two readings.

What it is NOT. Nothing here is read by a check, a limit or an order: those read `tt_state`, as before. A tick does
not hand out a command, does not touch `last_sync_at` (so it cannot keep the link LIVE) and is dropped when it is not
for the chart that is open. An older service never posts one, and the page then gets the same two bars from the
state message's own copy, about once a second.
"""
from __future__ import annotations

import math
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.tt import TTAccount, TTBars, TTBridge, TTLive, TTState
from app.services.tt import core

TICK_S = 0.25            # the pace the platform asks of the service while a chart is open
CHART_WANTED_S = 30      # a chart nobody asked about for this long is no longer sent
LIVE_FRESH_S = 3.0       # an older tick row is not the chart's newest end any more: the state's own copy is read
TAIL_ROWS = 3
BOOK_ROWS = 64


def chart_wanted(acc: TTAccount, now: datetime) -> dict | None:
    """The chart a page asked about within the last 30 s, or None. The one reading the two doors share."""
    ch = acc.chart or {}
    if not ch.get("symbol") or ch.get("tf") not in core.TIMEFRAMES or not ch.get("at"):
        return None
    try:
        if (now - core.aware(datetime.fromisoformat(ch["at"]))).total_seconds() > CHART_WANTED_S:
            return None
    except (TypeError, ValueError):
        return None
    return {"symbol": str(ch["symbol"]), "tf": ch["tf"], "book": bool(ch.get("book"))}


def note_chart(acc: TTAccount, symbol: str, tf: str, book: bool | None, now: datetime) -> bool:
    """A page is looking at this chart. Written at most every 10 s, or at once when the chart changed. `book` None
    leaves the depth request as it is (the bars reading does not know whether the depth panel is open)."""
    ch = acc.chart or {}
    want_book = bool(ch.get("book")) if book is None else bool(book)
    try:
        stale = (now - core.aware(datetime.fromisoformat(ch.get("at")))).total_seconds() > 10
    except (TypeError, ValueError):
        stale = True
    if ch.get("symbol") != symbol or ch.get("tf") != tf or stale or bool(ch.get("book")) != want_book:
        acc.chart = {"symbol": symbol, "tf": tf, "at": core.iso(now), "book": want_book}
        return True
    return False


def _num(v) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    v = float(v)
    return v if math.isfinite(v) else None


def _bar(r) -> list | None:
    """One bar as the service sends it, or None. A row that is not a bar is dropped, never mended."""
    if not isinstance(r, (list, tuple)) or len(r) < 5:
        return None
    t, o, h, low, c = (_num(x) for x in r[:5])
    if None in (t, o, h, low, c) or t <= 0 or t != int(t) or h < low or not (low <= o <= h) or not (low <= c <= h):
        return None
    v = _num(r[5]) if len(r) > 5 else None
    return [int(t), o, h, low, c, int(v) if v is not None and v >= 0 else None]


def _tick(q) -> dict | None:
    if not isinstance(q, dict):
        return None
    bid, ask = _num(q.get("bid")), _num(q.get("ask"))
    if bid is None or ask is None or bid <= 0 or ask <= 0:
        return None
    t, msc = _num(q.get("time")), _num(q.get("time_msc"))
    return {"bid": bid, "ask": ask, "last": _num(q.get("last")), "time": int(t) if t else None, "time_msc": int(msc) if msc else None}


def _book(rows) -> list | None:
    """[[side, price, volume], ...] with side SELL or BUY (the broker's own two kinds), in the broker's order."""
    if not isinstance(rows, list):
        return None
    out = []
    for r in rows[:BOOK_ROWS]:
        if not isinstance(r, (list, tuple)) or len(r) < 3 or r[0] not in ("SELL", "BUY"):
            continue
        price, vol = _num(r[1]), _num(r[2])
        if price is None or vol is None or price <= 0 or vol < 0:
            continue
        out.append([r[0], price, vol])
    return out


def tick(db: Session, b: TTBridge, body: dict, now: datetime) -> tuple[int, dict]:
    """The door `tick`. Stores the chart's newest end; hands out NOTHING. `tick_s` null in the answer tells the
    service to stop until a state answer offers the pace again."""
    no = {"ok": False, "tick_s": None}
    try:
        aid = int(body.get("account_id") or 0)
    except (TypeError, ValueError):
        return 200, no
    acc = db.get(TTAccount, aid)
    if acc is None or acc.bridge_id != b.id or acc.archived or acc.desired != "connected" or body.get("cred_revision") != acc.cred_revision:
        return 200, no
    want = chart_wanted(acc, now)
    sym, tf = str(body.get("symbol") or "")[:32], str(body.get("tf") or "")[:4]
    if want is None or (sym, tf) != (want["symbol"], want["tf"]):
        return 200, no                          # not the chart that is open now: the next state answer names it
    bars = [r for r in (_bar(x) for x in (body.get("bars") if isinstance(body.get("bars"), list) else [])[-TAIL_ROWS:]) if r is not None]
    bars = [r for i, r in enumerate(bars) if i == 0 or r[0] > bars[i - 1][0]]
    quote = _tick(body.get("tick"))
    if not bars or quote is None:
        return 200, {"ok": False, "tick_s": TICK_S, "error": "no bar or no quote in the message"}
    row = db.get(TTLive, acc.id)
    if row is None:
        row = TTLive(account_id=acc.id)
        db.add(row)
    try:
        n = int(body.get("n") or 0)
    except (TypeError, ValueError):
        n = 0
    row.symbol, row.tf, row.bars, row.tick, row.n, row.at = sym, tf, bars, quote, n, now
    if want["book"]:
        book = _book(body.get("book"))
        if book is not None:
            row.book, row.book_state, row.book_at = book, "ok", now
        elif body.get("book_state") == "none":
            row.book, row.book_state, row.book_at = None, "none", now
    elif row.book_state:
        row.book, row.book_state, row.book_at = None, "", None
    db.commit()
    return 200, {"ok": True, "tick_s": TICK_S}


def read(db: Session, acc: TTAccount, symbol: str, tf: str, now: datetime) -> dict:
    """What the page reads a few times a second. `src` says where the two bars came from: `tick` (the service's own
    small message), `state` (the newest two rows of the state message's bars, about once a second), or null."""
    out = {"symbol": symbol, "tf": tf, "src": None, "bars": [], "tick": None, "age_s": None, "n": None,
           "book": None, "book_state": "", "book_age_s": None, "time_is": "broker server time"}
    row = db.get(TTLive, acc.id)
    if row is not None and (row.symbol, row.tf) == (symbol, tf):
        age = core.age_s(row.at, now)
        if row.book_state:
            out["book"], out["book_state"], out["book_age_s"] = row.book, row.book_state, core.age_s(row.book_at, now)
        if age is not None and age <= LIVE_FRESH_S and row.bars:
            out.update(src="tick", bars=row.bars, tick=row.tick, age_s=age, n=row.n)
            return out
    held = db.query(TTBars).filter_by(account_id=acc.id, symbol=symbol, tf=tf).first()
    if held is not None and held.bars:
        st = db.get(TTState, acc.id)
        q = ((st.quotes or {}) if st else {}).get(symbol)
        out.update(src="state", bars=[r for r in (_bar(x) for x in held.bars[-2:]) if r is not None],
                   tick=_tick(q) if q else None, age_s=core.age_s(held.updated_at, now), n=st.seq if st else None)
    return out

"""🎴 SESSION CARDS (v5.102, Shyam's work order 2026-09-24, rule `session-cards-v1`).

"Set 2 or 3 cards, best asset, only NY then Asia then London, so I do
not need to read history. I just set the order and work in the kebab.
Only entry, SL, TP1, TP2 and the asset name."

WHAT A CARD IS. One pending order the structural panel already shows,
chosen by rules that already exist, at a time that already exists:
  - WHEN: once per session, TRANSITION_MIN (30) minutes after the session
    opens on the exchange clock — the first range has formed, the
    behaviour layer stops saying TRANSITION. Never at the open itself.
  - WHICH ROW: the behaviour's own entry model decides (market_behaviour
    .MODEL_ROW): BREAKOUT / MOMENTUM / COMPRESSION → the STOP row,
    TRENDING / RANGE / SWEEP / REVERSAL → the LIMIT row, anything else →
    no card for that asset. A card is never manufactured.
  - WHICH SIDE: only a side whose verdict is ALLOWED (v5.93: with the
    structure and the behaviour, every gate passing, MT5 holding nothing
    against it) and whose row's gate is VALID with no warning.
  - RANK: assets whose behaviour cell is DEVELOPING or better (n ≥ 20)
    with NEGATIVE expectancy are refused (refuse more, never less);
    then the nearest entry first (ATR distance); at most MAX_CARDS.
  - LOTS: the witnessed Lots (real) row when sized; else "NOT SIZED".
WHAT IT IS NOT. A signal. Nothing is placed. The card names the same
levels the panel shows; the panel's laws (frozen engines, Freshness,
Evidence) are inherited, not restated. The page render never sends —
the sweeper sends, once per session per day, keyed in system_settings.
NO CARD is a first-class message: silence is never a reading.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models.platform import SystemSetting
from app.models.user import utcnow
from app.services.market_time import aware, session_bounds

log = logging.getLogger("brotherbot.session_cards")

RULE = "session-cards-v1"
MAX_CARDS = 3
SESSIONS_ORDER = ["NEW YORK", "ASIA", "LONDON"]      # Shyam's order of interest
DUE_WINDOW_MIN = 6                                    # the sweeper runs every minute; one window catches it
KEY = "session_cards:{session}:{day}"


def due(now: datetime | None = None) -> str | None:
    """Which session's cards are due NOW: open + TRANSITION_MIN, for a
    DUE_WINDOW_MIN-wide window, on the exchange clock. None otherwise."""
    from app.services.market_behaviour import TRANSITION_MIN

    now = aware(now or utcnow())
    if now.weekday() >= 5:
        return None
    for name in SESSIONS_ORDER:
        o, _c = session_bounds(name, now)
        start = o + timedelta(minutes=TRANSITION_MIN)
        if start <= now < start + timedelta(minutes=DUE_WINDOW_MIN):
            return name
    return None


def pick(panels: list[dict], max_cards: int = MAX_CARDS) -> dict:
    """Pure selection over the structural panels. Returns cards and every
    refusal with its reason, so NO CARD can say why."""
    from app.services.market_behaviour import MODEL_ROW, TRANSITION

    cards, refusals = [], []
    for p in panels:
        sym = p.get("symbol")
        if not p.get("ok"):
            refusals.append(f"{sym}: {p.get('why') or 'no structural read'}")
            continue
        bhv = p.get("behaviour") or {}
        state = bhv.get("state")
        row_kind = MODEL_ROW.get(state)
        if state == TRANSITION or row_kind is None:
            refusals.append(f"{sym}: behaviour {state} — no entry model")
            continue
        ev = bhv.get("evidence") or {}
        if (ev.get("n") or 0) >= 20 and (ev.get("expectancy") is not None) and ev["expectancy"] < 0:
            refusals.append(f"{sym}: {state} cell n={ev['n']} expectancy {ev['expectancy']}R — refused")
            continue
        sides = p.get("sides") or {}
        for side in ("BUY", "SELL"):
            v = sides.get(side) or {}
            if v.get("word") != "ALLOWED":
                refusals.append(f"{sym} {side}: {v.get('word') or 'no verdict'} — {v.get('text') or ''}".rstrip(" —"))
                continue
            row = (p["stops"].get(f"{side} STOP") if row_kind == "STOP" else p.get(side.lower())) or {}
            if row.get("gate") != "VALID" or row.get("warn"):
                refusals.append(f"{sym} {side} {row.get('order_type')}: gate {row.get('gate')}{(' · ' + row['warn']) if row.get('warn') else ''}")
                continue
            entry_txt = row.get("entry_txt") or row.get("trigger_txt")
            cards.append({"rule": RULE, "symbol": sym, "side": side, "order_type": row.get("order_type"),
                          "chain": chain(p, side, row_kind),
                          "entry": entry_txt, "sl": row.get("sl_txt"), "tp1": row.get("tp1_txt"), "tp2": row.get("tp2_txt"),
                          "lots": row.get("lots_real"), "atr_away": row.get("atr_away"),
                          "model": bhv.get("model"), "behaviour": state,
                          "evidence": f"n={ev.get('n', 0)} {ev.get('status', 'INSUFFICIENT')}"})
    cards.sort(key=lambda c: (c["atr_away"] if c["atr_away"] is not None else 99.0))
    return {"rule": RULE, "cards": cards[:max_cards], "dropped": cards[max_cards:], "refusals": refusals}


def chain(p: dict, side: str, row_kind: str) -> dict:
    """THE DECISION CHAIN, per card, from what actually gated it — and,
    separately, the context that was READ AND NOT COUNTED. Shyam's
    question (2026-09-24): "is the card produced after considering news,
    DXY, yields, OIL, macro — or are they only displayed?" The honest
    answer is on every card: the gate reads candles, structure, the
    behaviour model, the council bias with its age, the calendar's news
    RISK, candle freshness, MT5 exposure and the behaviour's own evidence
    cell. DXY, US02Y/US10Y, OIL, headline direction and geopolitics are
    context by the Freshness Law and Evidence Authority: nothing counts
    until a (relationship, asset) pair is VALIDATED on this platform's own
    outcomes, and that table is empty. UNKNOWN never flips a verdict."""
    bhv = p.get("behaviour") or {}
    ev = bhv.get("evidence") or {}
    v = (p.get("sides") or {}).get(side) or {}
    mt5 = ((p.get(side.lower()) or {}).get("mt5") or {}).get("state") or "NONE"
    bias_age = p.get("bias_age_h")
    counted = [f"candles {p.get('market_data', '?')} · 15m close {p.get('close_txt', '?')} · ATR {p.get('atr_txt', '?')}",
               f"structure {p.get('structure') or '?'} (12-bar) → side {side} with structure",
               f"behaviour {bhv.get('state')} → model {bhv.get('model')} → {row_kind} row",
               f"council bias {p.get('bias') or 'none'}" + (f" ({bias_age}h old, valid ≤ 24h)" if bias_age is not None else ""),
               f"calendar news risk {p.get('news') or 'UNKNOWN'} (HIGH blocks; an open event window blocks)",
               f"MT5 exposure {mt5} (any position, opposite or unknown blocks)",
               f"verdict {v.get('word')} — {v.get('text')}",
               f"evidence {bhv.get('state')} cell n={ev.get('n', 0)} {ev.get('status', 'INSUFFICIENT')}" +
               (f" {ev.get('expectancy')}R" if ev.get("expectancy") is not None else "") + " (n≥20 negative refuses)"]
    c = p.get("combined") or {}
    context = [f"DXY {c.get('dxy', 'not read')}", f"US10Y {c.get('us10y', 'not read')} (own 1d yield bars: no rule yet)",
               f"US02Y not read", f"OIL {c.get('oil', 'not read')}", f"news direction {c.get('news', 'not read')}",
               f"war/geopolitics {c.get('war', 'not read')}", f"macro event {c.get('macro', 'not read')} (effect {c.get('macro_effect', 'UNKNOWN')})",
               "validated relationships: NONE on record — every effect UNKNOWN, nothing counted"]
    return {"counted": counted, "context_not_counted": context}


def message(session: str, picked: dict, now: datetime) -> tuple[str, str]:
    title = f"🎴 SIGNALMESH — {session} CARDS"
    if not picked["cards"]:
        body = [f"{session} · {now:%H:%M} UTC · NO CARD", "no ALLOWED setup with an entry model at this session's first range:"]
        body += [f"  {r}" for r in picked["refusals"][:8]]
        body += ["", "Nothing to place. A missing card is a reading, not a silence."]
        return title, "\n".join(body)
    body = [f"{session} · {now:%H:%M} UTC · {len(picked['cards'])} card(s) · nearest first"]
    for i, c in enumerate(picked["cards"], 1):
        lots = f"{c['lots']} lots" if c["lots"] is not None else "NOT SIZED — no contract size on record"
        body += ["", f"{i}. {c['symbol']} · {c['order_type']}",
                 f"   Entry {c['entry']} · SL {c['sl']}", f"   TP1 {c['tp1']} · TP2 {c['tp2']}",
                 f"   {lots} · {c['atr_away']} ATR away · {c['model']} · evidence {c['evidence']}",
                 "   chain: " + " → ".join(x.split(" (")[0] for x in c["chain"]["counted"][:7]),
                 "   context, NOT counted: " + " · ".join(c["chain"]["context_not_counted"][:7])]
    body += ["", "Pending orders only. Cancel at session end or when the gate changes.",
             "NOT AN AUTOMATIC ORDER. Levels are the structural panel's; nothing here is validated edge."]
    return title, "\n".join(body)


def latest(db: Session, now: datetime | None = None) -> list[dict]:
    """Today's stored cards, newest session first — what /live renders.
    A page render reads; it never computes or sends."""
    now = aware(now or utcnow())
    day = now.strftime("%Y-%m-%d")
    out = []
    for name in SESSIONS_ORDER:
        row = db.query(SystemSetting).filter_by(key=KEY.format(session=name, day=day)).first()
        if row is not None:
            try:
                out.append(json.loads(row.value))
            except Exception:  # noqa: BLE001
                continue
    return sorted(out, key=lambda x: x.get("at", ""), reverse=True)


def sweep_cards(db: Session, now: datetime | None = None, builder=None) -> dict:
    """The sweeper stage: once per session per day, build the panels,
    pick, store, send. Idempotent on the system_settings key."""
    now = aware(now or utcnow())
    session = due(now)
    if session is None:
        return {"due": None}
    key = KEY.format(session=session, day=now.strftime("%Y-%m-%d"))
    if db.query(SystemSetting).filter_by(key=key).first() is not None:
        return {"due": session, "sent": False, "why": "already sent"}
    if builder is None:
        def builder(db_, now_):
            from app.services.live_opps import build_board
            from app.services.structural_panel import panels

            from app.services.combined_context import combined_context, compact

            b = build_board(db_, now_)
            snaps = b.get("_snapshots") or {}
            pnl = panels(db_, snaps, now_, symbols=list(snaps), exposure=b.get("_exposure"))
            for p in pnl:                      # the context each card names as NOT counted
                try:
                    p["combined"] = compact(combined_context(db_, p["symbol"], now_, ds=snaps.get(p["symbol"]),
                                                             exposure=b.get("_exposure")))
                except Exception:  # noqa: BLE001
                    p["combined"] = None
            return pnl
    pnl = builder(db, now)
    picked = pick(pnl)
    title, body = message(session, picked, now)
    record = {"rule": RULE, "session": session, "at": now.isoformat(), "cards": picked["cards"],
              "refusals": picked["refusals"][:12], "title": title}
    db.add(SystemSetting(key=key, value=json.dumps(record, default=str)))
    from app.models.user import User

    n = 0
    for u in db.query(User).filter_by(is_banned=False, is_suspended=False,
                                     approval_status="APPROVED").all():   # v5.223: approved accounts only
        from app.services.notify import notify_user

        notify_user(db, u.id, "session_cards", title, body, telegram_event="session_cards", commit=False)
        n += 1
    db.commit()
    log.info("session cards %s: %d card(s), %d user(s)", session, len(picked["cards"]), n)
    return {"due": session, "sent": True, "cards": len(picked["cards"]), "users": n}


# ── v5.153 — a card has a LIFE after it is written ───────────────────────
# Shyam, 2026-10-14 19:20Z: the NEW YORK card still read "NVDA · BUY LIMIT ·
# Entry 227.110 · pending orders only" seven hours after 12:31 UTC with NVDA
# at 219. The card is a stored snapshot the page re-showed unchanged — a
# STALE PLAN shown as ready, the exact Freshness-Law breach. Now every card
# is REPLAYED against the closed candles stored since it was written and
# says what a pending order at these levels would have done: PENDING (with
# the live distance), FILLED → OPEN / TP1 HIT / TP2 HIT / SL HIT (with R),
# EXPIRED (never touched by session end), or
# NO DATA (no closed bar since — UNKNOWN, never "pending"). It is not a
# fill record: nothing here knows whether an order was placed.
LIFECYCLE_TFS = ("1m", "5m", "15m")                   # finest stored first


def _num(txt):
    try:
        return float(str(txt).replace(",", ""))
    except (TypeError, ValueError):
        return None


def _bars_since(db: Session, symbol: str, since: datetime, now: datetime):
    from app.models.trading import Candle
    from app.services.market_time import closed_only

    for tf in LIFECYCLE_TFS:
        rows = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf, Candle.ts >= since, Candle.ts <= now)
                .order_by(Candle.ts.asc()).limit(5000).all())
        rows = closed_only(rows, tf, now)
        if rows:
            return tf, rows
    return None, []


def card_life(db: Session, card: dict, at: datetime, session_end: datetime, now: datetime | None = None) -> dict:
    """Replay one card against closed candles since `at`. Pure read."""
    from app.services.market_time import TF_SECONDS

    now = aware(now or utcnow())
    at, session_end = aware(at), aware(session_end)
    sym, side, ot = card.get("symbol"), card.get("side"), card.get("order_type") or ""
    entry, sl, tp1, tp2 = (_num(card.get(k)) for k in ("entry", "sl", "tp1", "tp2"))
    base = {"state": "UNKNOWN", "why": "", "tf": None, "bars": 0, "price_now": None, "price_now_at": None,
            "filled_at": None, "closed_at": None, "r": None, "r_now": None, "distance_pct": None,
            "note": ("replay of closed candles since the card was written — what a pending order at these levels "
                     "would have done; NOT a fill record; a bar touching SL and TP together counts as SL first")}
    if None in (entry, sl, tp1, tp2) or side not in ("BUY", "SELL") or entry == sl:
        return {**base, "why": "levels are not numeric — nothing to replay"}
    tf, bars = _bars_since(db, sym, at, now)
    if not bars:
        return {**base, "state": "NO DATA",
                "why": f"no closed {sym} candle stored since {at:%H:%M} UTC — UNKNOWN, not pending"}
    dur = timedelta(seconds=TF_SECONDS.get(tf, 60))
    is_buy, is_limit = side == "BUY", "LIMIT" in ot
    risk = abs(entry - sl)
    last = bars[-1]
    out = {**base, "tf": tf, "bars": len(bars), "price_now": last.close, "price_now_at": (aware(last.ts) + dur).isoformat()}

    def touched(b, level, from_below):             # from_below: the level is reached by the HIGH
        return b.high >= level if from_below else b.low <= level

    fill_from_below = (is_buy and not is_limit) or (not is_buy and is_limit)   # BUY STOP / SELL LIMIT sit above price
    fill_i = next((i for i, b in enumerate(bars) if touched(b, entry, fill_from_below)), None)
    if fill_i is None:
        pct = round((entry - last.close) / last.close * 100, 2)
        out["distance_pct"] = pct
        if now >= session_end:
            return {**out, "state": "EXPIRED",
                    "why": f"never touched by session end ({session_end:%H:%M} UTC) — cancel at session end; last close {last.close:g}"}
        return {**out, "state": "PENDING",
                "why": f"not touched yet · {sym} closed {last.close:g} at {aware(last.ts) + dur:%H:%M} UTC · entry {pct:+.2f}% away"}
    fb = bars[fill_i]
    out["filled_at"] = (aware(fb.ts) + dur).isoformat()
    # a bar that OPENS beyond the level gapped through it: the fill is the open, not the level
    gapped = (fb.open > entry) if fill_from_below else (fb.open < entry)
    out["gap"] = f"the {tf} bar at {aware(fb.ts):%H:%M} opened at {fb.open:g}, beyond {entry:g} — a fill would be at the open, not the level" if gapped else None
    tp1_at = None
    for b in bars[fill_i:]:
        sl_hit = touched(b, sl, not is_buy)        # BUY: SL below (low); SELL: SL above (high)
        tp1_hit = touched(b, tp1, is_buy)
        tp2_hit = touched(b, tp2, is_buy)
        when = (aware(b.ts) + dur).isoformat()
        if sl_hit:                                 # same-bar SL+TP → SL first (adverse-first, conservative)
            return {**out, "state": ("TP1 HIT then SL HIT" if tp1_at else "SL HIT"), "closed_at": when, "r": -1.0,
                    "why": (f"filled {out['filled_at'][11:16]} UTC, stop {sl:g} touched {when[11:16]} UTC — −1R"
                            + (f" (TP1 {tp1:g} was touched {tp1_at[11:16]} UTC before it)" if tp1_at else ""))}
        if tp2_hit:
            r = round(abs(tp2 - entry) / risk, 2)
            return {**out, "state": "TP2 HIT", "closed_at": when, "r": r,
                    "why": f"filled {out['filled_at'][11:16]} UTC, TP2 {tp2:g} touched {when[11:16]} UTC — +{r}R"}
        if tp1_hit and tp1_at is None:
            tp1_at = when
    r_now = round(((last.close - entry) if is_buy else (entry - last.close)) / risk, 2)
    out["r_now"] = r_now
    if out["gap"]:
        out["note"] = out["gap"] + "; " + out["note"]
    if tp1_at:
        return {**out, "state": "TP1 HIT · OPEN", "why": (f"filled {out['filled_at'][11:16]} UTC, TP1 {tp1:g} touched "
                                                          f"{tp1_at[11:16]} UTC, TP2 not yet; now {r_now:+.2f}R at {last.close:g}")}
    return {**out, "state": "FILLED · OPEN",
            "why": f"filled {out['filled_at'][11:16]} UTC, neither stop nor target touched; now {r_now:+.2f}R at {last.close:g}"}


def with_lifecycle(db: Session, records: list[dict], now: datetime | None = None) -> list[dict]:
    """Attach `life` to every card of every stored record. A record whose
    cards cannot be replayed keeps them with NO DATA; the page never
    shows a bare level again."""
    now = aware(now or utcnow())
    for rec in records:
        try:
            at = aware(datetime.fromisoformat(rec["at"]))
            _o, end = session_bounds(rec["session"], at)
        except Exception:  # noqa: BLE001
            at, end = now, now
        for c in rec.get("cards") or []:
            try:
                c["life"] = card_life(db, c, at, end, now)
            except Exception as exc:  # noqa: BLE001 — a replay fault is said, never hidden
                c["life"] = {"state": "UNKNOWN", "why": f"replay fault: {type(exc).__name__}: {str(exc)[:80]}"}
        states = [c["life"]["state"] for c in rec.get("cards") or []]
        rec["life_summary"] = " · ".join(f"{c['symbol']} {c['life']['state']}" for c in rec.get("cards") or []) or ""
        rec["all_closed"] = bool(states) and all(s not in ("PENDING", "FILLED · OPEN", "TP1 HIT · OPEN") for s in states)
    return records


# ── v5.154 — a card is the SESSION's quick look, not a standing order ───
# Shyam, 2026-10-14 19:45Z: "this card only valid session, not constant stay;
# it should add a new card — NY, London, Asia quick-look; SL hit or TP hit
# not important." So: the page shows ONE card block — the session that is
# open now (its card once written, else the time its card is due), and the
# earlier sessions of the day fold into one line. The replay state stays as
# a small word (a card the market already passed through is not "pending"),
# never the headline.
def current(db: Session, now: datetime | None = None) -> dict:
    from app.services.market_behaviour import TRANSITION_MIN
    from app.services.market_time import session_of

    now = aware(now or utcnow())
    recs = with_lifecycle(db, latest(db, now), now)
    by = {r["session"]: r for r in recs}
    active = session_of(now)
    if active not in SESSIONS_ORDER:
        active = None
    out = {"rule": RULE, "as_of": now.isoformat(), "active": active, "card": None, "due_at": None, "earlier": []}
    if active:
        o, c = session_bounds(active, now)
        out["session_open"] = o.isoformat()
        out["session_close"] = c.isoformat()
        rec = by.get(active)
        if rec is not None:
            out["card"] = rec
        else:
            due = o + timedelta(minutes=TRANSITION_MIN)
            out["due_at"] = due.isoformat()
            out["due_note"] = (f"{active} card is written at {due:%H:%M} UTC (30 min after the exchange-clock open)"
                               if now < due else f"{active} card is due since {due:%H:%M} UTC and has not been written — "
                                                 "the sweeper's card stage has not run; nothing to place")
    for r in recs:
        if r["session"] != active:
            out["earlier"].append({"session": r["session"], "at": r["at"], "n": len(r.get("cards") or []),
                                   "summary": r.get("life_summary") or ("NO CARD" if not r.get("cards") else ""),
                                   "refusals": (r.get("refusals") or [])[:3]})
    return out

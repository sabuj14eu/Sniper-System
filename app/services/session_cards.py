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
    for u in db.query(User).filter_by(is_banned=False, is_suspended=False).all():
        from app.services.notify import notify_user

        notify_user(db, u.id, "session_cards", title, body, telegram_event="session_cards", commit=False)
        n += 1
    db.commit()
    log.info("session cards %s: %d card(s), %d user(s)", session, len(picked["cards"]), n)
    return {"due": session, "sent": True, "cards": len(picked["cards"]), "users": n}

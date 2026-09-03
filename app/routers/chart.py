"""📈 LIVE BRIDGE — the HTTPS proxy in front of the bot box candle feed
(v4.21), and a transport-check page in front of the proxy.

THE ONLY MODULE ALLOWED TO IMPORT `app.services.bridge`. That is enforced
by `tests/test_chart_bridge.py`, not by convention: two writers of one
feed, or an analytics lane quietly reading forming candles, are exactly
the bugs the repaint firewall exists to prevent, and both start as an
innocent import somewhere else.

WHAT THIS IS NOT. It is not the chart itself. The chart, the NY column
and the position-management panel are specified in the bot box's
`TRADE_DESK_LIVE_MGMT_WORK_ORDER.md` (rev 2), which arrives as a
`kind:"doc"` artifact and is readable at `/brain-docs`. Those are built to
that file. This module is the transport underneath them, shipped first so
the bridge key can be issued in one ceremony instead of two.

Rule 1 is untouched: data flows bot box → platform → browser. There is no
request this proxy can make that places, modifies or cancels an order, and
no database write anywhere in the path.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.user import User, utcnow
from app.services.bridge import (
    ALLOWED_TF,
    DEFAULT_N,
    MAX_N,
    BridgeError,
    fetch_chart_candles,
)
from app.services.bridge_config import resolve, status
from app.services.chart_history import stored_candles
from app.services.market_time import aware
from app.services.precision import px_decimals
from app.templating import templates

# FRESHNESS LAW: the platform's plan lifecycle is 12 hours
# ("PLAN_EXPIRED: the approved plan exceeded its 12h lifecycle TTL — a
# stale plan is not READY"). The chart honours the same clock.
SIGNAL_TTL_H = 12

router = APIRouter(tags=["chart"])


@router.get("/chart/candles.json")
def chart_candles(symbol: str = Query(...), tf: str = Query("1"),
                  n: int = Query(DEFAULT_N, ge=1, le=MAX_N),
                  db: Session = Depends(get_db),
                  user: User = Depends(current_user)):
    """Proxy one live candle request to the bot box bridge.

    Signed-in users only — this is a dashboard data route, not a public
    API. A dead or stale bridge answers 200 with a named state so the
    page can show it; only OUR OWN bad input is a 400.
    """
    creds = resolve(db)
    try:
        data = fetch_chart_candles(symbol, tf, n,
                                   url=creds["url"], key=creds["key"])
    except BridgeError as exc:
        return JSONResponse({"state": "BAD_REQUEST", "error": str(exc),
                             "candles": []}, status_code=400)
    data["feed"] = "live"
    # v4.28 FALLBACK, never a blend. The live feed answered EMPTY six
    # minutes after the metals rollover and the chart went blank, while a
    # full history for the same symbol sat in our own tables. When the
    # live feed has no bars, draw the stored ones and SAY SO — a labelled
    # delayed chart beats an empty one, and splicing the two into a single
    # series is how one chart shows two prices for the same minute.
    if not data.get("candles"):
        stored = stored_candles(db, symbol.strip().upper(), str(tf), n)
        if stored["candles"]:
            stored["live_state"] = data["state"]
            stored["live_error"] = data.get("error", "")
            data = stored
    # Datetimes to ISO for the browser; everything else passes verbatim.
    for k in ("fetched_at", "last_ts"):
        if data.get(k) is not None and not isinstance(data[k], str):
            data[k] = data[k].isoformat()
    return JSONResponse(data)


def _levels(db: Session, symbol: str) -> dict:
    """The horizontal lines worth drawing for one symbol, from OUR stored
    signal mirror (v4.27).

    THE RULE THIS FUNCTION EXISTS TO OBEY, from the bot box's work order:
    **a TP is a LEVEL, not a forecast.** Nothing here is labelled target,
    projection or expectation, nothing is ranked by desirability, and no
    line implies price will reach it. Each line carries where it came
    from — which signal, which system, when, what status — because a line
    on a chart with no provenance is indistinguishable from an opinion.

    Read-only: it reports levels the brain already sent. It never
    computes, adjusts or invents one (Iron Rules 1 and 2).
    """
    from app.models.trading import Signal
    from app.services.market_time import aware

    sig = (db.query(Signal)
           .filter(Signal.symbol == symbol,
                   Signal.status.in_(("pending", "approved", "executed")))
           .order_by(Signal.created_at.desc()).first())
    if sig is None:
        return {"has": False, "lines": [], "why": "",
                "note": f"no live signal for {symbol} — chart shows price only"}
    # v4.31 FRESHNESS LAW — "STALE PLAN ≠ ready (12h signal expiry)",
    # "STALE SIGNAL ≠ current opportunity". Caught live: a signal from
    # 2026-08-17 19:45 was still drawing entry/SL/TP as though they were
    # today's plan, three days later. An approved status is not a
    # timestamp. Stale levels stay VISIBLE (they are still real history
    # and still useful context) but are labelled expired with their age,
    # and never presented as a current plan.
    age_h = (utcnow() - aware(sig.created_at)).total_seconds() / 3600
    stale = age_h > SIGNAL_TTL_H
    lines = []
    for key, label, kind in (("entry", "Entry", "entry"), ("sl", "SL", "sl"),
                             ("tp1", "TP1", "tp"), ("tp2", "TP2", "tp")):
        value = getattr(sig, key, None)
        if value is None:
            continue
        lines.append({"key": key, "label": label, "kind": kind,
                      "value": float(value)})
    return {
        "has": bool(lines), "lines": lines,
        "stale": stale, "age_h": round(age_h, 1), "ttl_h": SIGNAL_TTL_H,
        "signal_id": sig.signal_id, "system": sig.system,
        "direction": sig.direction, "status": sig.status,
        "grade": sig.grade or "", "rr": sig.rr,
        "at": aware(sig.created_at).isoformat(),
        # The brain's own words for WHY this setup exists. Rendered as
        # given, never paraphrased into something that sounds like advice.
        "why": (sig.reason or sig.market_structure or "")[:400],
        # Worded to say what it IS. An earlier draft read "nothing here
        # says price will reach it" — true, but it put the forecast
        # vocabulary on the page inside a negation, which is exactly what
        # the guard below bans and exactly the phrase a later edit could
        # strip the "nothing" from.
        "note": ("EXPIRED PLAN — this signal is "
                 f"{age_h:.0f}h old (lifecycle {SIGNAL_TTL_H}h). The levels "
                 "are shown as history, NOT as a current plan: a stale "
                 "signal is not a current opportunity."
                 if stale else
                 "levels as the brain sent them — a TP is a level, not a "
                 "forecast; the chart shows where price sits against them"),
    }


@router.get("/chart/levels.json")
def chart_levels(symbol: str = Query(...), db: Session = Depends(get_db),
                 user: User = Depends(current_user)):
    return JSONResponse(_levels(db, (symbol or "").strip().upper()))


# v4.64 — ONE VOCABULARY, fixed, so the user can learn the bot's
# language. Stages, confirmation statuses and actions come only from
# these constants; the wording never improvises.
STAGES = ("NO SETUP", "DEVELOPING", "READY", "ACTIVE", "INVALIDATED")
ACT_WAIT = "WAIT"
ACT_WAIT_ENTRY = "WAIT FOR ENTRY"
ACT_VALID = "{d} SETUP VALID (paper — you place every order)"
ACT_MANAGE = "MANAGE POSITION"
ACT_INVALID = "EXIT / INVALIDATED"
ACT_BLOCKED = "DECISION BLOCKED — DATA FRESHNESS"


def _confirmation(c: dict, last: float | None, sym: str) -> dict:
    """v4.64 — the condition that makes the level valid, machine-readable
    first, rendered second. NEVER invented: every field restates a
    deterministic fact the lane already carries — the candidate is a
    pullback LIMIT at a structural level, and its stated life rule is
    'if a 15m candle closes beyond SL before the fill, the plan is dead,
    not waiting'. That IS the confirmation; this struct just says it in
    one fixed vocabulary."""
    from app.services.precision import px

    d, entry, sl = c["decision"], c["entry"], c["sl"]
    beyond = "below" if d == "BUY" else "above"
    invalidated = (last is not None and
                   (last <= sl if d == "BUY" else last >= sl))
    if invalidated:
        return {"type": "PULLBACK_TO_LEVEL", "tf": "15m",
                "trigger_price": entry, "invalidation_price": sl,
                "required_event": "RETURN_TO_ENTRY",
                "secondary_condition": "NO_CLOSE_BEYOND_SL_BEFORE_FILL",
                "status": "FAILED", "stage": "INVALIDATED",
                "expected": f"no 15m close {beyond} {px(sl, sym)}",
                "actual": f"last 15m close {px(last, sym)} — {beyond} SL",
                "text": (f"CONFIRMATION FAILED — expected no 15m close "
                         f"{beyond} {px(sl, sym)}; the last close is "
                         f"{px(last, sym)}. The structure that justified "
                         f"this entry is broken: no trade, levels move "
                         f"to history.")}
    at_zone = (c.get("distance") or {}).get("state") == "AT ZONE"
    rel = ("INSIDE ZONE" if at_zone else
           ("PRICE ABOVE ENTRY" if last is not None and last > entry
            else "PRICE BELOW ENTRY" if last is not None else "UNMEASURED"))
    if at_zone:
        return {"type": "PULLBACK_TO_LEVEL", "tf": "15m",
                "trigger_price": entry, "invalidation_price": sl,
                "required_event": "RETURN_TO_ENTRY",
                "secondary_condition": "NO_CLOSE_BEYOND_SL_BEFORE_FILL",
                "status": "CONFIRMED", "stage": "READY", "relation": rel,
                "text": (f"price is AT the entry zone. {d} setup valid "
                         f"while no 15m candle closes {beyond} "
                         f"{px(sl, sym)} — a close {beyond} SL kills the "
                         f"setup, it does not wait.")}
    dist = (c.get("distance") or {})
    return {"type": "PULLBACK_TO_LEVEL", "tf": "15m",
            "trigger_price": entry, "invalidation_price": sl,
            "required_event": "RETURN_TO_ENTRY",
            "secondary_condition": "NO_CLOSE_BEYOND_SL_BEFORE_FILL",
            "status": "WAITING", "stage": "DEVELOPING", "relation": rel,
            "text": (f"{d} only if: price returns to {px(entry, sym)} "
                     f"(now {dist.get('atr_away', '?')} ATR away, "
                     f"{rel.lower()}) AND no 15m candle closes {beyond} "
                     f"{px(sl, sym)} before the fill — a close {beyond} "
                     f"SL kills the setup, it does not wait.")}


_WAIT_CONF = {
    "STRUCTURE_MIXED": {
        "type": "STRUCTURE_CONFIRMATION", "status": "NOT CONFIRMED",
        "text": ("wait for structure confirmation — 15m must print HH/HL "
                 "(for a BUY) or LH/LL (for a SELL); mixed structure "
                 "builds nothing.")},
    "STRUCTURE_UNKNOWN": {
        "type": "STRUCTURE_CONFIRMATION", "status": "NOT CONFIRMED",
        "text": ("wait for structure to be MEASURED — not enough confirmed "
                 "15m swing points yet; this is UNKNOWN, not mixed: nothing "
                 "was measured.")},
    "NEWS_HIGH": {
        "type": "NEWS_WINDOW", "status": "NOT CONFIRMED",
        "text": "wait for the high-impact news window to pass."},
    "DATA_STALE": {
        "type": "DATA_FRESHNESS", "status": "NOT CONFIRMED",
        "text": "wait for fresh closed candles — stale data builds nothing."},
    "NO_LEVELS": {
        "type": "DATA_FRESHNESS", "status": "NOT CONFIRMED",
        "text": "no stored structural levels yet — nothing to anchor an "
                "entry to."},
}


def _bot_state(db: Session, sym: str, mgmt: dict | None = None,
               view: dict | None = None) -> dict:
    """🤖 LIVE BOT STATE for the chart (v4.63). Not a new engine: this is
    the desk's own intraday candidate (auto-v1 — the /three-lane recorded
    one), recomputed from closed bars on every render, exactly as /desk
    shows it. Three separate fields, never blended, because BUY the bias,
    BUY the setup and BUY the action are three different claims:
      BIAS   — the validated market bias (context, not permission);
      SETUP  — NO SETUP / WAIT (with reasons) / CONFIRMED (PAPER);
      ACTION — WAIT / WAIT FOR ENTRY / DECISION BLOCKED — DATA FRESHNESS.
    PAPER is law here: the 🟦 production plan stays the ONLY executable
    levels; this panel is the research engine thinking out loud, and the
    timeline is its recorded per-bar verdicts (lane observations), not a
    story. Pine/brain signals are optional context beside it — their
    absence never makes the bot look dead. FAULT-not-raise."""
    from app.models.trading import LaneObservation

    try:
        from app.services.desk import desk_view

        # v5.25 — ONE desk_view per render: the router computes it once
        # and hands the same object to the fact pack, so the chart's bot
        # state and the pack's facts cannot come from two instants.
        v = view if view is not None else desk_view(db, sym)
    except Exception as exc:                     # noqa: BLE001
        return {"fault": f"could not compute the bot state: "
                         f"{type(exc).__name__}: {str(exc)[:140]}"}
    lane = next((l for l in v.get("lanes", [])
                 if "Intraday" in (l.get("label") or "")), None) or {}
    c = lane.get("c") or {}
    confirmed = c.get("decision") in ("BUY", "SELL") and c.get("entry")
    blocked = (v.get("drift") or {}).get("state") == "MOVED"
    last = v.get("last_close")

    # v4.64 — the stage machine + confirmation, all from existing facts:
    # ACTIVE beats everything (a real position exists), then the
    # candidate's own life rule, then the WAIT reasons. One vocabulary.
    pos = (mgmt or {}).get("positions") or []
    # v5.19 — the DIRECTION survives. This used to read pos[0] and emit
    # stage="ACTIVE" (a boolean wearing a string), which is how one real
    # SELL position made BOTH the BUY and the SELL card say POSITION
    # OPEN. Every open broker position is now normalized, side and all,
    # into `position_state`, and `stage`/`setup` are kept unchanged for
    # every existing consumer (append-only).
    from app.services.position_state import position_state

    ps = position_state(pos)
    if pos:
        p = pos[0]
        stage = "ACTIVE"
        setup = (f"{p['position'].get('side', '?')} ACTIVE"
                 if ps["state"] in ("BUY_OPEN", "SELL_OPEN")
                 else f"{ps['label']} · ACTIVE")
        conf = {"type": "POSITION", "status": "CONFIRMED",
                "text": "a real broker position exists — management "
                        "rules apply, entry conditions no longer do."}
        action = (p.get("action") or ACT_MANAGE) if not p.get("expired") \
            else ACT_MANAGE
        nxt = (p.get("next_level") or {}).get("label", "")
        # v4.68 — persistent position facts ride onto the card, so an
        # ACHIEVED level can never be advertised as the next target.
        events = ((p.get("levels") or {}).get("events") or {})
        shadow_action = (p.get("levels") or {}).get("shadow_action")
    elif confirmed:
        conf = _confirmation(c, last, sym)
        stage = conf.pop("stage")
        setup = f"{c['decision']} {stage}"
        if stage == "INVALIDATED":
            action, c = ACT_INVALID, {}          # levels go to history NOW
        elif blocked:
            action = ACT_BLOCKED
        elif stage == "READY":
            action = ACT_VALID.format(d=c["decision"])
        else:
            action = ACT_WAIT_ENTRY
        nxt, events, shadow_action = "", {}, None
    else:
        stage, setup = "NO SETUP", "NO SETUP"
        reason = next((str(r) for r in (c.get("reasons") or [])), "")
        conf = _WAIT_CONF.get(reason, {
            "type": "NONE", "status": "NOT CONFIRMED",
            "text": ("no actionable structure — " + reason.lower()
                     if reason else "no actionable structure.")})
        action = ACT_BLOCKED if blocked else ACT_WAIT
        nxt, events, shadow_action = "", {}, None
    timeline = [{"t": aware(o.bar_ts).strftime("%H:%M"),
                 "d": o.decision or "WAIT"}
                for o in (db.query(LaneObservation)
                          .filter_by(symbol=sym, engine="auto-v1")
                          .order_by(LaneObservation.bar_ts.desc())
                          .limit(8).all())]
    # v5.19 — FOUR INDEPENDENT FIELDS, never blended (Shyam's audit).
    # "SELL ACTIVE · NEXT: SL" beside "no active signal" and "EXPIRED
    # PLAN" was correct only if the reader already knew ACTIVE meant the
    # POSITION, not an entry. Now each question has its own field:
    #   entry_state        NO_SETUP / WAIT / READY / CLOSED (a position)
    #   position_state     NONE / BUY_OPEN / SELL_OPEN / HEDGED / MULTI /
    #                      SIDE_UNKNOWN — from the broker rows ONLY
    #   management_action  the management engine's verdict, or NONE
    #   signal_state       ACTIVE / EXPIRED / NONE — the brain plan's
    #                      lifecycle, which can never override the above
    fresh = {k: str(v).upper() for k, v in (v.get("freshness") or {}).items()}
    signal_state = {"LIVE": "ACTIVE", "STALE": "EXPIRED"}.get(
        fresh.get("plan", "UNKNOWN"), "NONE")
    if ps["entry_closed"]:
        entry_state = "CLOSED"
        management_action = str(action or "NONE")
    else:
        entry_state = {"READY": "READY", "NO SETUP": "NO_SETUP"}.get(
            stage, "WAIT")
        management_action = "NONE"
    return {"bias": v.get("bias") or "UNKNOWN",
            "structure": c.get("structure") or "UNKNOWN",
            "news": v.get("news") or "UNKNOWN",
            "freshness": v.get("freshness") or {},
            "drift": v.get("drift") or {},
            "candidate": c if (confirmed and stage != "INVALIDATED") else {},
            "validity": lane.get("validity") or {},
            "setup": setup, "action": action, "blocked": blocked,
            "stage": stage, "confirmation": conf, "next": nxt,
            "events": events, "shadow_action": shadow_action,
            "last_close": last,
            "position_state": ps, "entry_state": entry_state,
            "management_action": management_action,
            "signal_state": signal_state,
            "as_of": utcnow(), "timeline": timeline}


def _facts(db: Session, sym: str, **kw) -> dict:
    """The fact pack, FAULT-not-raise in production; in strict mode
    (tests, BB_STRICT_INVARIANTS=1) an invariant failure propagates so
    a contradiction fails the build instead of rendering."""
    from app.services.invariants import strict
    from app.services.market_facts import fact_pack

    try:
        return fact_pack(db, sym, **kw)
    except Exception as exc:                     # noqa: BLE001
        if strict():
            raise
        return {"fault": f"{type(exc).__name__}: {str(exc)[:160]}",
                "invariants": {"state": "FAULT", "failed": [str(exc)[:160]]}}


def _position_lines(mgmt: dict | None, symbol: str) -> list[dict]:
    """The REAL position's lines for the chart canvas (v5.20).

    Shyam, on the BTC chart after v5.19: "but look chart picture." The
    text said broker position > management > entry signal > expired
    plan; the picture drew the expired SELL plan's four lines with
    price labels on the axis and NOTHING for the live BUY position — no
    entry, no broker stop, and no shadow candidate even though it sat
    inside the visible range. A picture that shows only the expired
    plan says the opposite of the caption beside it.

    Every line here is a fact about an open broker position, with its
    source named: entry and TP from the position row, the stop from the
    hard invalidation (V7_FACT), the shadow candidate from the
    management engine (SHADOW — never sent). Nothing is invented; a
    position with no stop draws no stop.
    """
    out: list[dict] = []
    for p in (mgmt or {}).get("positions") or []:
        pos = p.get("position") or {}
        lv = p.get("levels") or {}
        inv = p.get("invalidation") or {}
        side = str(pos.get("side") or "?").upper()
        tk = str(pos.get("ticket") or "?")
        tag = f"#{tk} {side}"
        if lv.get("entry") is not None:
            out.append({"value": float(lv["entry"]), "kind": "pos_entry",
                        "label": f"POSITION ENTRY {tag}", "ticket": tk})
        if inv.get("hard") is not None:
            out.append({"value": float(inv["hard"]), "kind": "pos_stop",
                        "label": f"BROKER STOP {tag} · "
                                 f"{inv.get('hard_source', 'V7_FACT')}",
                        "ticket": tk})
        if lv.get("tp1") is not None:
            out.append({"value": float(lv["tp1"]), "kind": "pos_tp",
                        "label": f"POSITION TP {tag}", "ticket": tk})
        sh = lv.get("shadow_action") or {}
        if sh.get("candidate_sl") is not None:
            out.append({"value": float(sh["candidate_sl"]), "kind": "pos_shadow",
                        "label": f"SHADOW SL {tag} · never sent",
                        "ticket": tk})
    return out


def _mgmt_journal(db: Session, sym: str) -> list[dict]:
    """Last emitted management messages for this symbol — the timeline
    that answers 'did the desk actually manage the trade intelligently'
    rather than merely 'did SL or TP eventually hit'. Read-only over the
    append-only journal; a broken read renders empty-with-reason via the
    template's named absence."""
    from app.models.trading import DeskMessage

    try:
        rows = (db.query(DeskMessage).filter(DeskMessage.symbol == sym)
                .order_by(DeskMessage.id.desc()).limit(10).all())
        return [{"t": aware(m.created_at).strftime("%d %b %H:%M"),
                 "ticket": m.ticket, "state": m.state, "action": m.action,
                 "why": (m.why or [""])[0],
                 # v5.25 — the reproducible inputs behind a percentage
                 "inputs": (m.levels or {}).get("stop_through"),
                 "changed": m.changed or {}} for m in rows]
    except Exception:                            # noqa: BLE001
        return []


@router.get("/chart")
def chart_page(request: Request, symbol: str = "GOLD", tf: str = "15",
               db: Session = Depends(get_db),
               user: User = Depends(current_user)):
    """📈 The chart: candles with a selectable timeframe, and the levels
    that matter drawn across them (v4.27).

    The problem it solves, in the bot box's words: a man watching a number
    move with no map around it. Seeing where price sits relative to entry,
    stop and the TP levels is most of that map.

    Deliberately NOT here yet: the position-management panel
    (ACTION + WHY + INVALIDATION + NEXT LEVEL). It follows, and it follows
    the rule — an action never renders without its why and its
    invalidation — so it is not something to half-ship. This page renders
    no action at all, which is the only safe way to not-have-it.
    """
    from app.services.desk import tracked_symbols
    from app.services.mgmt import panel

    creds = resolve(db)
    sym = (symbol or "GOLD").strip().upper()
    tf = tf if tf in ALLOWED_TF else "15"
    # v4.62 — the structural level ladder ON the chart. Shyam's Aug-25
    # hand chart had today's levels while /chart showed only an expired
    # signal's: with no live signal the page drew price on a blank map.
    # Same engine as the desk/brief (one level engine, one truth), drawn
    # as thin dotted context lines — never a plan, never a forecast.
    ladder = []
    try:
        from app.services.brief import level_ladder

        ladder = [{"value": float(l["value"]),
                   "label": str(l.get("name", "lvl"))[:18]}
                  for l in level_ladder(db, sym)
                  if l.get("value") is not None]
    except Exception:                            # noqa: BLE001
        ladder = []                              # named on the page below
    # v4.29 — the management panel + NY column, built to the bot box
    # envelope spec. Computed FIRST (v4.64) so the bot state can enter
    # the ACTIVE stage when a real position exists.
    mgmt = panel(db, sym)
    # v5.25 — the desk view is computed ONCE here and shared by the bot
    # state and the Market Fact Pack below (item 2: one fact set).
    try:
        from app.services.desk import desk_view

        view = desk_view(db, sym)
    except Exception:                            # noqa: BLE001
        view = None
    bot = _bot_state(db, sym, mgmt, view=view)
    # v4.65 — the Adaptive Decision card (approved spec): cells explain,
    # nothing gates; SHADOW until the ceremony says otherwise.
    from app.services.adaptive_profile import news_regime, symbol_card

    # v4.73 — 🧠 MARKET MAP: the context-synthesis layer (17-section
    # order). Derived context only; the TRADE DECISION inside it is
    # single-sourced from `bot` above, never recomputed. FAULT-not-raise.
    adaptive_card = symbol_card(db, sym, bot)
    try:
        from app.services.market_map import market_map

        mmap = market_map(db, sym, bot, adaptive_card)
    except Exception as exc:                     # noqa: BLE001
        mmap = {"fault": f"{type(exc).__name__}: {str(exc)[:140]}"}
    # v4.77 — the URGENT VIEW: one BUY card, one SELL card, big font,
    # always fresh from the same facts as everything below.
    # v4.84 — 🎬 the bot's LIVE scenario state (Week-2), posted by the
    # bot box on every state change; rendered in its own words.
    try:
        from app.services.readiness import scenario_state

        scenario = scenario_state(db, sym)
    except Exception as exc:                     # noqa: BLE001
        scenario = {"present": False,
                    "note": f"FAULT {type(exc).__name__}: {str(exc)[:100]}"}
    try:
        from app.services.market_map import side_cards

        cards = side_cards(db, sym, bot, mmap)
    except Exception as exc:                     # noqa: BLE001
        cards = {"fault": f"{type(exc).__name__}: {str(exc)[:140]}"}
    # v5.25 — 📦 THE MARKET FACT PACK: every shared fact on this page,
    # assembled once from the producers above and checked for
    # contradictions (services/invariants). The context reader is
    # imported HERE, in the display layer, and handed down (its guard).
    from app.services.trend_context import mtf_context

    try:
        trend = mtf_context(db, sym)
    except Exception as exc:                     # noqa: BLE001
        trend = {"fault": f"{type(exc).__name__}: {str(exc)[:120]}", "tfs": []}
    facts = _facts(db, sym, view=view, mgmt=mgmt, trend=trend,
                   adaptive=adaptive_card, bot=bot, cards=cards)
    # v5.25 — item 10: the expired plan's own position and its outcome.
    from app.services.plan_history import plan_outcome

    return templates.TemplateResponse(request, "dash/chart.html", {
        "facts": facts, "trend": trend,
        "plan_history": plan_outcome(db, sym),
        "user": user, "active": "chart", "now": utcnow(),
        "symbol": sym, "tf": tf, "timeframes": ALLOWED_TF,
        # v4.35: the symbol picker was a bare text box here while /desk
        # had a list. A datalist gives the list AND keeps free entry —
        # the bridge can serve symbols we have not stored yet, so a hard
        # <select> would lock those out.
        "symbols": tracked_symbols(db),
        "configured": bool(creds["url"]), "levels": _levels(db, sym),
        "ladder": ladder,
        # v5.20 — the real position's lines, drawn ABOVE the expired
        # plan: the picture must obey the same ordering as the caption.
        "position_lines": _position_lines(mgmt, sym),
        # v4.63/64 — the LIVE bot state (desk intraday candidate) with
        # its stage machine and confirmation, beside the historical
        # signal — what the bot thinks NOW, never a signal museum.
        "bot": bot,
        "adaptive": adaptive_card,
        "mmap": mmap,
        "cards": cards,
        "scenario": scenario,
        "news_regime": news_regime(db, sym),
        # v4.66 — the management journal (§17): what the desk SAID about
        # each position, bar by bar, from the append-only desk_messages
        # rows it has journaled since v4.29. Suggestions only, replayable.
        "mgmt_journal": _mgmt_journal(db, sym),
        "decimals": px_decimals(sym),
        "mgmt": mgmt,
    })


@router.get("/live-bridge")
def live_bridge(request: Request, symbol: str = "BTC", tf: str = "1",
                n: int = 20, db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    """🔌 Transport check: is the live feed reachable, and what is it
    actually sending? Deliberately plain — the last few raw bars, the
    repaint flags, the age of the newest bar. When the work order's chart
    is built, this page stays as the thing you open when the chart looks
    wrong, to see whether the fault is the feed or the drawing."""
    from app.services.desk import tracked_symbols

    creds = resolve(db)
    try:
        feed = fetch_chart_candles(symbol, tf, min(int(n or 20), 200),
                                   url=creds["url"], key=creds["key"])
        bad = ""
    except BridgeError as exc:
        feed, bad = None, str(exc)
    return templates.TemplateResponse(request, "dash/live_bridge.html", {
        "user": user, "active": "live_bridge", "now": utcnow(),
        "feed": feed, "bad_request": bad, "configured": bool(creds["url"]),
        "creds": status(db),
        "symbol": (symbol or "").upper(), "tf": tf, "n": n,
        "timeframes": ALLOWED_TF, "symbols": tracked_symbols(db),
    })

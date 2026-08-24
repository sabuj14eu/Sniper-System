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


def _bot_state(db: Session, sym: str) -> dict:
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

        v = desk_view(db, sym)
    except Exception as exc:                     # noqa: BLE001
        return {"fault": f"could not compute the bot state: "
                         f"{type(exc).__name__}: {str(exc)[:140]}"}
    lane = next((l for l in v.get("lanes", [])
                 if "Intraday" in (l.get("label") or "")), None) or {}
    c = lane.get("c") or {}
    confirmed = c.get("decision") in ("BUY", "SELL") and c.get("entry")
    if confirmed:
        setup = f"{c['decision']} CONFIRMED (PAPER)"
    elif c.get("reasons"):
        setup = "WAIT — " + " · ".join(str(r) for r in c["reasons"])[:80]
    else:
        setup = "NO SETUP"
    blocked = (v.get("drift") or {}).get("state") == "MOVED"
    action = ("DECISION BLOCKED — DATA FRESHNESS" if blocked else
              "WAIT FOR ENTRY (limit — you place it, never this page)"
              if confirmed else "WAIT")
    timeline = [{"t": aware(o.bar_ts).strftime("%H:%M"),
                 "d": o.decision or "WAIT"}
                for o in (db.query(LaneObservation)
                          .filter_by(symbol=sym, engine="auto-v1")
                          .order_by(LaneObservation.bar_ts.desc())
                          .limit(8).all())]
    return {"bias": v.get("bias") or "UNKNOWN",
            "structure": c.get("structure") or "UNKNOWN",
            "news": v.get("news") or "UNKNOWN",
            "freshness": v.get("freshness") or {},
            "drift": v.get("drift") or {},
            "candidate": c if confirmed else {},
            "validity": lane.get("validity") or {},
            "setup": setup, "action": action, "blocked": blocked,
            "as_of": utcnow(), "timeline": timeline}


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
    return templates.TemplateResponse(request, "dash/chart.html", {
        "user": user, "active": "chart", "now": utcnow(),
        "symbol": sym, "tf": tf, "timeframes": ALLOWED_TF,
        # v4.35: the symbol picker was a bare text box here while /desk
        # had a list. A datalist gives the list AND keeps free entry —
        # the bridge can serve symbols we have not stored yet, so a hard
        # <select> would lock those out.
        "symbols": tracked_symbols(db),
        "configured": bool(creds["url"]), "levels": _levels(db, sym),
        "ladder": ladder,
        # v4.63 — the LIVE bot state (desk intraday candidate) beside
        # the historical signal, so the chart reads as what the bot
        # thinks NOW, never as a signal museum.
        "bot": _bot_state(db, sym),
        "decimals": px_decimals(sym),
        # v4.29 — the management panel + NY column, built to the bot box
        # envelope spec. Actions come only from mgmt._envelope, which
        # refuses to build one without why + invalidation.
        "mgmt": panel(db, sym),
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

"""Unified DecisionSnapshot — ONE validated truth → ONE decision context
(v2.7, explicit user architecture decision).

This module COMPOSES the existing truth layer; it never recomputes a
number that already has a home (scanner snapshot, session view, freshness
service, stats service, planner). One build = one consistent instant:
Snapshot A (research), Snapshot B (bot) and every explanation derive from
the same facts, so they can never disagree about last_close again.

Sections:
  meta       symbol, ts, session, exchange clock states
  freshness  unified LIVE/STALE/UNKNOWN/INVALID per stream
  market     price/ATR/VWAP/structure/volume/levels/session stats
  news       risk level + per-symbol upcoming events
  macro      gated macro biases (STALE/UNKNOWN stay explicit)
  history    session edge from closed trades (evidence, NEVER a gate)
  decision   the production plan verbatim from planner.build_plan —
             the ONLY authority for READY/WAIT/NO TRADE and levels
  exposure   MT5 positions/orders for the symbol (heartbeat truth)

Constitutional rules enforced here:
- history informs, it cannot override Freshness Law or the plan;
- research_view() is the ONLY projection the AI lane may receive — it
  strips decision/exposure/meta-of-decision entirely (blind protocol);
- nothing here executes; the planner remains the only producer of a
  validated executable setup.
"""
from __future__ import annotations

import hashlib
import json
from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import EconomicEvent, Trade
from app.models.user import utcnow
from app.services.market_time import aware, current_session


def build_decision_snapshot(db: Session, symbol: str, user_id: int | None = None) -> dict:
    from app.routers.planner import build_plan
    from app.routers.session_center import build_session_view
    from app.routers.workspace import news_risk
    from app.services.exchange_clock import exchange_states
    from app.services.freshness import bias_status, candle_status, news_status, plan_status
    from app.services.scanner import MACRO_SYMBOLS, bias_freshness
    from app.models.trading import MarketBias

    from app.services import scanner

    now = utcnow()
    # v3.2 (audit PLAT-P0-2): ONE market read, shared by every consumer.
    # The docstring's guarantee was previously broken here by two separate
    # build_snapshot calls at different instants — the AI lane and the
    # production plan could disagree about last_close/freshness.
    snap = scanner.build_snapshot(db, symbol, "15m")
    view = build_session_view(db, symbol, snap=snap)
    plan = build_plan(db, symbol, now, snap=snap, user_id=user_id)
    risk, _ = news_risk(db)

    events = (db.query(EconomicEvent)
              .filter(EconomicEvent.event_time >= now,
                      EconomicEvent.event_time <= now + timedelta(hours=12)).all())
    sym_events = [{"title": e.title, "impact": e.impact,
                   "in_min": int((aware(e.event_time) - now).total_seconds() // 60)}
                  for e in events if symbol in (e.affected_symbols or [])]

    macro = {}
    for b in db.query(MarketBias).filter(MarketBias.symbol.in_(MACRO_SYMBOLS)).all():
        fresh_b, stale_h = bias_freshness(b, b.symbol)
        macro[b.symbol] = ({"trend": fresh_b.trend, "state": "LIVE"} if fresh_b
                           else {"trend": None,
                                 "state": "STALE" if stale_h else "UNKNOWN"})

    sig = plan.get("signal")
    sig_age_h = None
    if sig is not None and sig.created_at is not None:
        sig_age_h = (now - aware(sig.created_at)).total_seconds() / 3600

    history = {"state": "UNKNOWN", "note": "no user scope — evidence unavailable"}
    if user_id is not None:
        from app.routers.intel import _norm_session
        from app.services.stats import fmt_edge, trade_stats

        closed = (db.query(Trade)
                  .filter(Trade.user_id == user_id, Trade.status == "closed",
                          Trade.symbol == symbol).all())
        sess = current_session(now)
        tstats = trade_stats([t for t in closed if _norm_session(t) == sess])
        history = {"state": "OK", "session": sess, "stats": tstats,
                   "edge_line": fmt_edge(tstats),
                   "note": "evidence only — history can never override Freshness Law"}

    exposure = {"state": "UNKNOWN", "note": "no user scope"}
    if user_id is not None:
        live = (db.query(Trade)
                .filter(Trade.user_id == user_id, Trade.symbol == symbol,
                        Trade.status.in_(("open", "pending"))).all())
        exposure = {"state": "OK",
                    "open": sum(1 for t in live if t.status == "open"),
                    "pending": sum(1 for t in live if t.status == "pending"),
                    "net_lots": round(sum((t.lots or 0) * (1 if t.direction == "BUY" else -1)
                                          for t in live if t.status == "open"), 2)}

    stats_ = view.get("session_stats") or {}
    levels = view.get("levels") or {}
    ds = {
        "meta": {"symbol": symbol, "ts": now.isoformat(),
                 "session": current_session(now),
                 "exchanges": [{k: s.get(k) for k in ("name", "state", "holiday_note")
                                if s.get(k) is not None}
                               for s in exchange_states(db, now)]},
        "freshness": {"candles": candle_status(snap).as_dict(),
                      "bias": bias_status(snap).as_dict(),
                      "news": news_status(db).as_dict(),
                      "plan": plan_status(sig_age_h).as_dict()},
        "market": {"last_close": snap.get("last_close"), "atr": levels.get("atr"),
                   # v5.25 — ATR vintage (append-only): the closed 15m bar
                   # the ATR/structure above were measured through.
                   # ISO text, not a datetime: this dict is journaled into a
                   # JSON column (DecisionRecord.context) verbatim.
                   "last_bar_ts": (snap["last_bar_ts"].isoformat()
                                   if snap.get("last_bar_ts") else None),
                   "vwap_dist_atr": snap.get("vwap_dist_atr"),
                   "structure": snap.get("structure"),
                   "volume_ratio": snap.get("volume_ratio"),
                   "compression": snap.get("compression"),
                   "validated_bias": snap.get("trend"),
                   "tradeability": view.get("tradeability"),
                   "session_change_pct": stats_.get("change_pct"),
                   "levels": levels,
                   "session_high": stats_.get("high"), "session_low": stats_.get("low")},
        "news": {"risk": risk, "events_next_12h": sym_events},
        "macro": macro,
        "history": history,
        "decision": {k: plan.get(k) for k in
                     ("status", "color", "order_type", "entry", "sl", "tp1", "tp2",
                      "rr1", "rr2", "grade", "score", "reason", "why", "lifecycle",
                      "distance_atr", "conflicts")},
        "exposure": exposure,
    }
    # v3.2 (audit PLAT-P1-1): the fingerprint covers every INPUT that can
    # change a decision — market, news, freshness, macro and the session.
    # Excluded on purpose: decision/exposure/history (outputs and user
    # scope, not market state) and meta.ts (would break same-instant dedup).
    # v5.2xx — append-only: WHICH fact is behind the plan's one word (services/plan_state). Display only; never gates.
    try:
        from app.services.plan_state import explain as _plan_state

        ds["decision"].update(_plan_state(db, plan, now))
    except Exception:
        ds["decision"].update(plan_state_code="UNKNOWN", plan_state_reason="reason not available", plan_state_since=None,
                              plan_state_since_basis=None, next_plan_at=None, next_plan_note="NOT KNOWN")
    # v5.255 — append-only: WHOSE alert the plan's row was (brain-door-v1), so a reader of the snapshot or the
    # desk can name the sender beside the plan (TradingView Pine v18 / session caller / EA18 on MT5). null =
    # the plan rests on no signal. Display only; outside the fingerprint like the rest of `decision`.
    ds["decision"]["signal_rule"] = plan.get("signal_rule")
    ds["decision"]["plan_sender"] = plan.get("plan_sender")
    ds["fingerprint"] = hashlib.sha256(
        json.dumps({"market": ds["market"], "news": ds["news"],
                    "freshness": ds["freshness"], "macro": ds["macro"],
                    "session": ds["meta"]["session"]},
                   sort_keys=True, default=str).encode()).hexdigest()[:16]
    # v3.3: FULL plan handle for in-process composers (Session Command) so
    # pages never re-read the market for what this build already computed.
    # Private: added AFTER the fingerprint, excluded from research_view,
    # never serialized (it holds the ORM Signal and the raw snap).
    ds["_plan"] = plan
    return ds


# The AI research lane may receive ONLY this projection — it strips the
# production decision, exposure and history so the blind protocol holds.
RESEARCH_SECTIONS = ("meta", "freshness", "market", "news")


def research_view(ds: dict) -> dict:
    """Blind projection of one snapshot: verified market context only, in
    the exact shape ai_analyst.build_context has always produced (keeps
    the recorded-experiment format stable across versions)."""
    market = ds["market"]
    levels = market.get("levels") or {}
    allowed = [{"name": n, "value": v} for n, v in [
        ("last_close", levels.get("last")),
        ("recent_high", levels.get("recent_high")),
        ("recent_low", levels.get("recent_low")),
        ("session_high", market.get("session_high")),
        ("session_low", market.get("session_low")),
        ("recent_high_plus_atr", round(levels["recent_high"] + levels["atr"], 6)
         if levels.get("recent_high") is not None and levels.get("atr") else None),
        ("recent_low_minus_atr", round(levels["recent_low"] - levels["atr"], 6)
         if levels.get("recent_low") is not None and levels.get("atr") else None),
    ] if v is not None]
    ctx = {
        "symbol": ds["meta"]["symbol"], "ts": ds["meta"]["ts"],
        "session": ds["meta"]["session"],
        "last_close": market.get("last_close"), "atr": levels.get("atr"),
        "vwap_dist_atr": market.get("vwap_dist_atr"),
        "structure": market.get("structure"),
        "session_change_pct": market.get("session_change_pct"),
        "validated_bias": market.get("validated_bias"),
        "tradeability": market.get("tradeability"),
        "allowed_levels": allowed,
        "news_risk": ds["news"]["risk"],
        "events_next_12h": ds["news"]["events_next_12h"],
        "freshness": {k: ds["freshness"][k] for k in ("candles", "bias", "news")},
    }
    # v4.52 (order item 8): the round's immutable snapshot id, stamped on
    # the blind context too, so a stored round can PROVE its three lanes
    # referenced one snapshot (see evidence_integrity.round_snapshot_proof).
    # A hash of market state reveals no decision — the blind protocol holds.
    ctx["snapshot_fingerprint"] = ds.get("fingerprint")
    ctx["context_fingerprint"] = hashlib.sha256(
        json.dumps(ctx, sort_keys=True, default=str).encode()).hexdigest()[:16]
    return ctx

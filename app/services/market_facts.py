"""📦 MARKET FACT PACK — one immutable set of facts per symbol per render
(v5.25, item 2 and item 21)

WHY THIS EXISTS. Before v5.25 the Trade Desk computed A, the chart
computed B, the Radar computed C, the Adaptive card computed D, and a
narrative layer explained whichever it was handed. Every one of them
was individually honest and the page could still contradict itself,
because nothing on the platform ever put the facts side by side.

This module ASSEMBLES — it never recomputes. Every fact below is read
from the producer that already owns it (desk_view / decision snapshot,
mgmt.panel + ny-v2, structure.classify via the lanes, the MTF context
reader via the router, bias_freshness, event_window, news_lens, adaptive_profile,
position_state), stamped with its source and its closed-bar timestamp,
and then handed to `invariants.enforce`, which refuses (in dev/test) or
flags (in production) any combination that cannot all be true.

    facts → deterministic state → explanation → UI

Pages render FROM the pack for every fact that more than one surface
shows: latest closed bar, session window, pre-NY range, breakout phase,
structure per timeframe, ATR + vintage, bias + freshness, event phase,
evidence verdicts, position state, signal lifecycle. Wording may differ
between pages; the underlying fact is the same object.

NOT A GATE. Nothing here decides; the producers decide. NO LLM: an AI
may explain a pack, never author one. The trend-context reader is handed
in by the router (its standing guard forbids any engine importing it).
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models.user import utcnow
from app.services.market_time import current_session, aware

log = logging.getLogger("brotherbot.market_facts")

RULE = "market-fact-pack-v1"
SIGNAL_TTL_H = 12          # the one lifecycle every page enforces


def _ts(x):
    """A datetime from a datetime or the ISO text a JSON column stored."""
    if x is None or isinstance(x, datetime):
        return aware(x) if x else None
    try:
        return aware(datetime.fromisoformat(str(x)))
    except ValueError:
        return None


def _section(name, fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except Exception as exc:                     # noqa: BLE001 — a named fault
        log.exception("fact pack section %s failed", name)
        return {"fault": f"{type(exc).__name__}: {str(exc)[:140]}"}


# ── bias, once ─────────────────────────────────────────────────────────
def bias_authority(source: str | None) -> str:
    """v5.150 — WHO said this bias and WHAT its number is. The brain's
    push_bias cron has two paths: `market_engine` recomputes an EMA20/50/200
    stack from the v7 bridge's closed candles (strength = |EMA20−EMA50| in
    ATRs × 50, ×0.6 when the slope disagrees; not a probability), and the
    journal path repeats the LAST Pine alert's trend word with the council
    researcher's confidence in THAT signal. Neither is a council opinion on
    the market, and the platform called both "v18 council push" until the
    14 Oct read of /macro."""
    src = str(source or "").strip().lower()
    if src == "market_engine":
        return ("market_engine: EMA20/50/200 stack on the v7 bridge's closed candles (brain push_bias cron); "
                "the number is stack strength 0–100, not a probability")
    if not src:
        return "brain journal: the last Pine alert's trend word; the number is the council researcher's confidence in that signal"
    return f"brain push_bias, source '{source}' (as the sender named it)"


def bias_meaning(source: str | None) -> str:
    """The short word beside the number."""
    src = str(source or "").strip().lower()
    return "strength /100" if src == "market_engine" else "researcher conf." if not src else "as sent"


def bias_fact(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """THE bias freshness fact (item 8). Same gate as build_snapshot
    (scanner.bias_freshness: BIAS_MAX_AGE_H on the market clock), with the
    displayed timestamp and the timestamp the age was measured from being
    the SAME column. Every page that prints a bias reads this."""
    from app.models.trading import MarketBias
    from app.services.scanner import BIAS_MAX_AGE_H, bias_freshness
    from app.services.market_time import market_reference_time

    now = now or utcnow()
    row = db.query(MarketBias).filter_by(symbol=symbol).first()
    base = {"rule": "bias-fact-v1", "symbol": symbol, "limit_h": BIAS_MAX_AGE_H,
            "trend": None, "raw_trend": None, "state": "NEVER_POSTED",
            "age_h": None, "as_of": None, "source": bias_authority(None),
            "gate_input": "UNKNOWN", "clock": "market clock (weekend-frozen)",
            "label": "bias NEVER POSTED"}
    if row is None or row.updated_at is None:
        return base
    try:
        from app.routers.webhooks import NEVER_POSTED

        if aware(row.updated_at) <= NEVER_POSTED + timedelta(days=1):
            return {**base, "as_of": aware(row.updated_at),
                    "label": "bias NEVER POSTED (row exists for its spread only)"}
    except Exception:                            # noqa: BLE001
        pass
    valid, stale_h = bias_freshness(row, symbol)
    ref = market_reference_time(symbol, now)
    age_h = round((ref - aware(row.updated_at)).total_seconds() / 3600, 1)
    if valid is None:
        return {**base, "raw_trend": row.trend, "state": "STALE",
                "age_h": age_h, "as_of": aware(row.updated_at),
                "gate_input": "INVALID",
                "label": f"bias STALE · bias age: {age_h / 24:.1f}d "
                         f"(limit {BIAS_MAX_AGE_H}h) — INVALID, not neutral"}
    return {**base, "trend": row.trend, "raw_trend": row.trend, "state": "LIVE",
            "age_h": age_h, "as_of": aware(row.updated_at), "gate_input": "VALID",
            "source": bias_authority(row.source),
            "label": f"bias {str(row.trend).upper()} · bias age: {age_h:.1f}h"}


# ── zone, from bias AND structure ──────────────────────────────────────
def zone_view(bias: dict, structure_state: str | None) -> dict:
    """Item 13, Option A: a DIRECTIONAL zone needs directional structural
    evidence. Bias alone is a regime; bias + agreeing structure is a
    zone. Everything else is WAIT with its reason. The recorded `zone`
    field of the radar row (bias-only, used by the conflict flag and the
    scanner filter) is untouched — this is the DISPLAY truth."""
    from app.services.structure import canonical

    st = canonical(structure_state)
    b = (bias or {})
    if b.get("state") == "STALE":
        return {"label": "STALE", "directional": False, "tone": "yellow",
                "why": f"bias STALE ({b.get('label')}) — no zone from an invalid bias"}
    if b.get("state") != "LIVE" or not b.get("trend"):
        return {"label": "WAIT", "directional": False, "tone": "slate",
                "why": "no valid bias — no zone"}
    t = str(b["trend"]).lower()
    if t == "neutral":
        return {"label": "WAIT", "directional": False, "tone": "slate",
                "why": "bias NEUTRAL — no direction to zone"}
    want = "HH/HL" if t == "bullish" else "LH/LL"
    if st == want:
        return {"label": "BUY ZONE" if t == "bullish" else "SELL ZONE",
                "directional": True, "tone": "green" if t == "bullish" else "red",
                "why": f"bias {t.upper()} and 15m structure {st} agree"}
    if st == "MIXED":
        return {"label": "WAIT · NO DIRECTIONAL ZONE", "directional": False,
                "tone": "slate",
                "why": f"bias {t.upper()} but 15m structure MIXED — a regime, "
                       f"not a setup"}
    if st == "UNKNOWN":
        return {"label": "WAIT · STRUCTURE UNKNOWN", "directional": False,
                "tone": "slate",
                "why": f"bias {t.upper()} but 15m structure not measured — "
                       f"nothing directional was established"}
    return {"label": "WAIT · CONFLICT", "directional": False, "tone": "yellow",
            "why": f"bias {t.upper()} against 15m structure {st}"}


# ── signal lifecycle, once ─────────────────────────────────────────────
def signal_fact(db: Session, symbol: str, now: datetime | None = None) -> dict:
    from app.models.trading import Signal
    from app.services.verdict import rr_provenance

    now = now or utcnow()
    sig = (db.query(Signal)
           .filter(Signal.symbol == symbol,
                   Signal.status.in_(("pending", "approved", "executed")))
           .order_by(Signal.created_at.desc()).first())
    if sig is None:
        return {"rule": "signal-fact-v1", "state": "NONE", "signal_id": None,
                "note": "no brain plan mirrored for this symbol"}
    born = aware(sig.fired_at or sig.created_at)
    age_h = (now - born).total_seconds() / 3600
    # v5.124 — a fire time AHEAD of the platform clock is a clock fault on the
    # sender (the NQ-EA stamps broker server time), never a fresh plan: the
    # page read "signal ACTIVE · -1.5h". Age then comes from RECEIPT, the
    # state names the fault, and the sender's stamp is shown as what it is.
    clock_ahead_h = None
    if age_h < -(5 / 60):
        clock_ahead_h = round(-age_h, 1)
        born = aware(sig.created_at)
        age_h = (now - born).total_seconds() / 3600
    return {"rule": "signal-fact-v1",
            "state": ("CLOCK AHEAD" if clock_ahead_h is not None else
                      "EXPIRED" if age_h > SIGNAL_TTL_H else "ACTIVE"),
            "clock_ahead_h": clock_ahead_h,
            "signal_id": sig.signal_id, "system": sig.system,
            "direction": sig.direction, "status": sig.status,
            "entry": sig.entry, "sl": sig.sl, "tp1": sig.tp1, "tp2": sig.tp2,
            "born": born, "age_h": round(age_h, 1), "ttl_h": SIGNAL_TTL_H,
            "rr": rr_provenance(sig.entry, sig.sl, sig.tp1, sig.rr,
                                source=f"{sig.system} payload: entry/sl/tp1 "
                                       f"as sent; rr as reported by the engine"),
            "note": (f"the sender's fired_at is {clock_ahead_h}h AHEAD of the platform clock — a "
                     "stamp from the future is a clock fault (two witnesses disagree), so the age "
                     "shown is from receipt and the plan is not read as current"
                     if clock_ahead_h is not None else
                     "historical only — an expired plan never populates a "
                     "current entry, SL, TP or setup" if age_h > SIGNAL_TTL_H
                     else "inside its lifecycle")}


# ── the pack ───────────────────────────────────────────────────────────
def fact_pack(db: Session, symbol: str, *, now: datetime | None = None,
              view: dict | None = None, mgmt: dict | None = None,
              trend: dict | None = None, adaptive: dict | None = None,
              bot: dict | None = None, cards: dict | None = None,
              user_id: int | None = None, enforce: bool = True) -> dict:
    """Assemble. `view` is desk_view's output, `mgmt` is mgmt.panel's,
    `trend` is the MTF context (router-supplied), `adaptive` the
    Adaptive card, `bot`/`cards` the chart's. Anything missing is read
    from its own producer — never re-derived here."""
    from app.services.structure import canonical
    from app.services.structure_ema import reconcile_all

    now = now or utcnow()
    if view is None:
        from app.services.desk import desk_view

        view = desk_view(db, symbol, user_id=user_id)
    if mgmt is None:
        from app.services.mgmt import panel

        mgmt = panel(db, symbol, now=now)
    ds = view.get("snapshot") or {}
    m = ds.get("market") or {}
    ny = mgmt.get("ny") or {}
    lanes = view.get("lanes") or []
    by_tf: dict[str, dict] = {}
    for l in lanes:
        c = l.get("c") or {}
        tf = c.get("tf")
        if tf and tf not in by_tf:
            by_tf[tf] = c
    intraday = view.get("intraday") or {}

    # latest closed bar — the ONE reference every closed-bar fact shares
    lcb_ts = _ts(m.get("last_bar_ts"))
    lcb = {"tf": "15m", "open_ts": lcb_ts,
           "close_ts": (lcb_ts + timedelta(minutes=15)) if lcb_ts else None,
           "close": m.get("last_close"),
           "source": "the platform's own stored CLOSED 15m candles",
           "freshness": (view.get("freshness") or {}).get("candles")}
    drift = view.get("drift") or {}
    live = {"value": drift.get("current_price"), "ts": drift.get("latest_bar_ts"),
            "tf": drift.get("latest_bar_tf"),
            "label": "LIVE PRICE — display only; it never enters structure, "
                     "breakout state, evidence, session state or ATR"}

    # ATR facts with vintage, per timeframe
    atr = {"15m": {"value": m.get("atr"), "vintage_ts": lcb_ts,
                   "vintage_close_ts": lcb["close_ts"],
                   "source": "decision snapshot (auto-v1 lane)"}}
    for tf, c in by_tf.items():
        if c.get("atr") is not None and tf != "15m":
            atr[tf] = {"value": c.get("atr"), "vintage_ts": _ts(c.get("atr_vintage_ts")),
                       "vintage_close_ts": _ts(c.get("atr_vintage_close_ts")),
                       "source": f"{c.get('engine')} lane ({c.get('bars')} bars)"}
    # structure facts, one vocabulary
    cand_state = (view.get("freshness") or {}).get("candles")
    structure = {"15m": {"state": canonical(m.get("structure")), "bar_ts": lcb_ts,
                         "source": "decision snapshot (≈120 closed 15m bars)",
                         "rule": "structure-v1",
                         # v5.25.3 — the snapshot WITHHOLDS structure when the
                         # candles are stale (Freshness Law); that is a
                         # different fact from "not enough swings", and the
                         # scalp lane's read on the same stale bars is kept
                         # beside it as lane_read so the two never look like
                         # two classifiers.
                         "withheld": ("candles STALE" if cand_state and cand_state != "LIVE"
                                      and m.get("structure") is None else None),
                         # v5.157 — the bars' freshness travels WITH the read, so a
                         # consumer can refuse a stale structure instead of
                         # inferring freshness from silence (alignment-v1 did)
                         "freshness": cand_state}}
    for tf, c in by_tf.items():
        st = canonical(c.get("structure"))
        entry = {"state": st, "bar_ts": _ts((c.get("bar_clock") or {}).get("open_ts")),
                 "source": f"{c.get('engine')} lane ({c.get('bars')} bars)",
                 "rule": "structure-v1",
                 "freshness": c.get("freshness"), "age_min": c.get("age_min")}
        if tf == "15m":
            structure["15m"]["lane_read"] = entry     # same classifier, more bars
        else:
            structure[tf] = entry
    # EMA200 facts + reconciliation (router-supplied context reader)
    ema = {}
    if trend and not trend.get("fault"):
        for t in trend.get("tfs", []):
            ema[t.get("tf")] = t
    recon = reconcile_all(structure, ema) if ema else {}

    bias = _section("bias", bias_fact, db, symbol, now)
    from app.services.event_window import event_window
    from app.services.news_lens import news_lens

    evw = ny.get("news_overlay") or _section("event_window", event_window, db, symbol, now)
    lens = _section("news_lens", news_lens, db, symbol, now)
    news = {"event_window": evw, "lens": lens,
            "symbol_news": view.get("news"),
            "gate_note": "symbol_news is the planner's NEWS gate input; the "
                         "event window and the lens census are context"}

    if adaptive is None:
        from app.services.adaptive_profile import symbol_card

        adaptive = _section("adaptive", symbol_card, db, symbol, bot)
    ov = (adaptive or {}).get("overall") or {}
    cell = (adaptive or {}).get("verdict") or {}
    evidence = {"verdicts": {}, "populations": {}}
    if ov.get("verdict"):
        evidence["verdicts"]["overall"] = ov["verdict"]
        evidence["populations"]["overall"] = ov.get("population")
    if cell.get("verdict"):
        evidence["verdicts"]["cell"] = cell["verdict"]
        evidence["populations"]["cell"] = cell.get("population")
    elif cell:
        from app.services.verdict import evidence_verdict

        evidence["verdicts"]["cell"] = evidence_verdict(cell.get("expectancy_r"),
                                                        cell.get("n") or 0)

    from app.services.position_state import position_state

    pos = position_state(mgmt.get("positions"))
    sig = _section("signal", signal_fact, db, symbol, now)
    plan = dict(view.get("plan") or {})
    try:
        plan_sig = (ds.get("_plan") or {}).get("signal")
        plan["signal_id"] = getattr(plan_sig, "signal_id", None)
    except Exception:                            # noqa: BLE001
        plan["signal_id"] = None

    if bot is None:
        cand = intraday if intraday.get("decision") in ("BUY", "SELL") else {}
        bot_f = {"entry_state": "WAIT" if cand else "NO_SETUP",
                 "candidate": cand, "source": "desk intraday lane (auto-v1)"}
    else:
        bot_f = {"entry_state": bot.get("entry_state"),
                 "candidate": bot.get("candidate") or {},
                 "management_action": bot.get("management_action"),
                 "signal_state": bot.get("signal_state"), "source": "chart bot state"}

    # the level ladder, from the lanes already computed (no re-query)
    ladder = []
    for tf, c in by_tf.items():
        for name, key in (("high", "recent_high"), ("low", "recent_low")):
            if c.get(key) is not None and c.get("atr"):
                ref = c.get("last_close")
                d = None if ref is None else abs(float(c[key]) - float(ref))
                ladder.append({"name": f"{tf} {name}", "value": c[key], "tf": tf,
                               "lookback": c.get("lookback"),
                               "distance_in_atr": (round(d / c["atr"], 2)
                                                   if d is not None else None),
                               "atr_value": c.get("atr"),
                               "atr_vintage_ts": _ts(c.get("atr_vintage_ts")),
                               "atr_vintage": c.get("atr_vintage"),
                               "ref_price": ref})

    zone = zone_view(bias, structure["15m"]["state"])

    fp = {
        "rule": RULE, "symbol": symbol, "as_of": now,
        "latest_closed_bar": lcb, "live_price": live,
        "session_window": ny.get("session_window"),
        # v5.124 — two clocks, two words: the exchange-clock session (NY IN at
        # 17:01 UTC on a Saturday is true by the clock) and the market REGIME
        # (WEEKEND), shown side by side so one page never says both as if they
        # were one fact
        "session_regime": current_session(now),
        "pre_session_range": ny.get("pre_range") or {
            "high": ny.get("range_high"), "low": ny.get("range_low")},
        "breakout": {"rule": ny.get("rule"), "phase": ny.get("phase"),
                     "state": ny.get("state"), "side": ny.get("side"),
                     "level": ny.get("level"), "facts": ny.get("facts"),
                     "explanation": ny.get("detail"),
                     "timeline": ny.get("timeline") or [],
                     "final_phase": ny.get("final_phase"),
                     "invariant_failures": ny.get("invariant_failures") or [],
                     "as_of": ny.get("as_of")},
        "atr": atr, "structure": structure, "ema200": ema, "reconciliation": recon,
        "bias": bias, "news": news, "evidence": evidence,
        "position": pos, "signal": sig, "production_plan": plan,
        "bot": bot_f, "cards": cards or {}, "ladder": ladder, "zone": zone,
        "freshness": view.get("freshness") or {},
    }
    fp["fingerprint"] = fingerprint(fp)
    if enforce:
        from app.services.invariants import enforce as _enforce

        _enforce(fp)
    return fp


def _plain(v):
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items() if not k.startswith("_")}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    return v


def shared_truth(fp: dict) -> dict:
    """The subset every surface must agree on (item 21) — the facts, not
    the wording. `as_of`, explanations and per-page context are excluded
    on purpose: two renders a minute apart must fingerprint the same."""
    br = fp.get("breakout") or {}
    f = br.get("facts") or {}
    ev = fp.get("evidence") or {}
    return _plain({
        "latest_closed_bar": {k: (fp.get("latest_closed_bar") or {}).get(k)
                              for k in ("open_ts", "close")},
        "session_window": {k: (fp.get("session_window") or {}).get(k)
                           for k in ("open_ts", "close_ts", "pre_start_ts")},
        "range": {k: (fp.get("pre_session_range") or {}).get(k) for k in ("high", "low")},
        "breakout": {"phase": br.get("phase"), "state": br.get("state"),
                     "side": br.get("side"), "edge": f.get("broken_edge"),
                     "distance_atr": f.get("distance_atr"), "atr": f.get("atr"),
                     "atr_vintage_ts": f.get("atr_vintage_ts"),
                     "bar_open_ts": f.get("bar_open_ts"), "close": f.get("close")},
        "structure": {tf: (s or {}).get("state") for tf, s in (fp.get("structure") or {}).items()},
        "atr": {tf: ((a or {}).get("value"), (a or {}).get("vintage_ts"))
                for tf, a in (fp.get("atr") or {}).items()},
        "bias": {k: (fp.get("bias") or {}).get(k) for k in ("trend", "state", "as_of", "gate_input")},
        "event_phase": ((fp.get("news") or {}).get("event_window") or {}).get("phase"),
        "evidence": {k: (v or {}).get("verdict") for k, v in (ev.get("verdicts") or {}).items()
                     if k == "overall"},
        "position": (fp.get("position") or {}).get("state"),
        "signal": {k: (fp.get("signal") or {}).get(k) for k in ("state", "signal_id")},
    })


def fingerprint(fp: dict) -> str:
    return hashlib.sha256(json.dumps(shared_truth(fp), sort_keys=True,
                                     default=str).encode()).hexdigest()[:12]

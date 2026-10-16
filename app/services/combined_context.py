"""🧭 COMBINED MARKET CONTEXT (v5.86, Shyam's work order 2026-09-22, rule
`combined-context-v1`).

ONE deterministic evidence synthesis per asset, so a reader looks once:
what is the market doing, what is macro doing, what is news doing, what
is war/geopolitics doing, how is price responding, do they align or
conflict, and is there actually a valid setup. Not a vote, not a score,
not an AI, not a trade signal — MARKET CONTEXT is a separate thing from
a TRADE, and a trade is actionable only through the production gates.

FOUR THINGS THAT ARE NEVER MIXED (every input carries its layer):
  FACT              what actually happened / was measured
  CONTEXT           what the event conventionally affects — a stated
                    convention, NEVER counted toward the state
  VALIDATED EFFECT  what this system's own out-of-sample evidence has
                    demonstrated (news_facts.VALIDATED_DIRECTIONS; empty
                    today, so every event effect is UNKNOWN)
  CURRENT RESPONSE  what price is doing now (structure, EMA, market state)

THE RULE (pure, in `combine`):
  counted   = directional FACTS that are fresh: structure, measured
              bias, EMA200 trend, the READY production plan, and any
              VALIDATED effect (news or macro). Conventions never count.
  < 2 counted                                → UNKNOWN
  plan READY and any counted fact opposes it → CONFLICT
  bullish and bearish among counted          → MIXED
  all counted agree                          → ALIGNED (BULLISH/BEARISH)
  qualifier: "WITH UNKNOWN NEWS EFFECT" / "WITH UNKNOWN MACRO EFFECT" when
  an active but unvalidated context exists — so "war" never becomes BUY
  GOLD and a hot CPI never becomes SELL GOLD; they are shown, named, and
  their effect is UNKNOWN until validated (Evidence Law: n<20 to believe,
  ~100 to judge).

MARKET CONTEXT ≠ TRADE SIGNAL. A BEARISH context never says SELL NOW; the
chain stays COMBINED CONTEXT → PRODUCTION PLAN → SCALP WATCH → MT5
exposure → Telegram attention → the human places the order.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.services.market_time import aware

RULE = "combined-context-v1"
BULLISH, BEARISH, MIXED, UNKNOWN, NEUTRAL = "BULLISH", "BEARISH", "MIXED", "UNKNOWN", "NEUTRAL"
ALIGNED, CONFLICT = "ALIGNED", "CONFLICT"
DIRECTIONAL = (BULLISH, BEARISH)
AUTHORITY = ("deterministic evidence synthesis — explains, never decides; market context is not a "
             "trade signal; the production plan is the only executable one; no vote, no score, no AI")
# what the macro markets conventionally mean for each asset — CONTEXT only, never counted
CONVENTION = {
    "GOLD":   {"DXY": "USD up is conventionally a headwind for gold", "US10Y": "yields up conventionally weigh on gold",
               "OIL": "oil up conventionally lifts inflation hedges"},
    "SILVER": {"DXY": "USD up is conventionally a headwind for silver", "US10Y": "yields up conventionally weigh on silver",
               "OIL": "oil up conventionally lifts inflation hedges"},
}


def inp(name: str, layer: str, direction: str = UNKNOWN, state: str = UNKNOWN, detail: str = "",
        counts: bool = False, why_not: str = "") -> dict:
    """One input, one layer. `counts` is true only for a fresh directional FACT or a VALIDATED effect."""
    direction = direction if direction in (BULLISH, BEARISH, NEUTRAL, MIXED) else UNKNOWN
    counts = bool(counts and direction in DIRECTIONAL and layer in ("FACT", "VALIDATED", "RESPONSE"))
    return {"name": name, "layer": layer, "direction": direction, "state": state, "detail": detail,
            "counts": counts, "why_not": "" if counts else (why_not or f"{layer.lower()} — not counted")}


def why_no_trade(*, fresh: bool, news_risk: str | None, event_open: bool, mt5_state: str,
                 behaviour: str | None, structure: str | None, valid_setup: str | None) -> dict:
    """v5.88 — five different situations that used to read as one WAIT.
    Deterministic, first match, every input named."""
    if not fresh:
        return {"code": "STALE DATA", "text": "NO TRADE — STALE DATA (candles not LIVE)"}
    if news_risk == "HIGH" or event_open:
        return {"code": "EVENT RISK", "text": "NO TRADE — EVENT RISK / MACRO PENDING"
                + (" (calendar HIGH window)" if news_risk == "HIGH" else " (event window open)")}
    if mt5_state in ("POSITION OPEN", "PENDING", "PENDING EXISTS", "OPPOSITE"):
        # v5.89 — exposure blocks BEFORE a valid setup is announced: "if I already have an open or
        # pending order, do not tell me to place another one"
        return {"code": "MT5 EXPOSURE", "text": f"NO NEW TRADE — MT5 EXPOSURE CONFLICT ({mt5_state})"
                + (f" — a valid setup exists ({valid_setup}) but is BLOCKED until the exposure is verified" if valid_setup else "")}
    if valid_setup:
        return {"code": "VALID SETUP", "text": f"VALID SETUP — {valid_setup}"}
    if behaviour in ("RANGE", "COMPRESSION"):
        return {"code": "RANGE / NO EDGE", "text": f"NO TRADE — {behaviour} / NO EDGE (range rejection model DARK: evidence insufficient)"}
    if behaviour in ("EXPANSION", "EVENT-DRIVEN", "BREAKOUT", "MOMENTUM / DIRECT MOVE", "LIQUIDITY SWEEP", "REVERSAL"):
        return {"code": "ENTRY NOT VALID", "text": f"NO TRADE — {behaviour} BUT ENTRY NOT YET VALID (wait for the model's condition)"}
    if structure not in ("HH/HL", "LH/LL"):
        return {"code": "STRUCTURE MIXED", "text": f"NO TRADE — STRUCTURE {structure or 'UNKNOWN'} (behaviour {behaviour or 'UNKNOWN'} adds no direction)"}
    return {"code": "NO VALID SETUP", "text": "NO TRADE — NO VALID SETUP FROM ANY SOURCE"}


def combine(symbol: str, inputs: list[dict], plan: dict, news: dict, war: dict, macro: dict,
            mt5: dict, session: str, behaviour: dict | None = None) -> dict:
    """The pure rule. Every input stays in the output with its layer.
    `behaviour` (v5.88): {"state", "direction"} from behaviour-v1 — a
    CURRENT RESPONSE fact when directional, and the word in the label."""
    counted = [i for i in inputs if i["counts"]]
    bull = [i["name"] for i in counted if i["direction"] == BULLISH]
    bear = [i["name"] for i in counted if i["direction"] == BEARISH]
    plan_dir = plan.get("direction") if plan.get("status") == "READY" else None
    unknown_effects = []
    if news.get("active") and not news.get("validated"):
        unknown_effects.append("NEWS")
    if war.get("state") == "ACTIVE" and not news.get("validated"):
        unknown_effects.append("WAR")
    if macro.get("active") and not macro.get("validated"):
        unknown_effects.append("MACRO")
    qual = (" WITH UNKNOWN " + " AND ".join(dict.fromkeys(unknown_effects)) + " EFFECT") if unknown_effects else ""

    if len(counted) < 2:
        state, direction = UNKNOWN, UNKNOWN
        why = (f"only {len(counted)} directional fact(s) can count ({', '.join(i['name'] for i in counted) or 'none'}) "
               f"— two are needed; UNKNOWN is neither agreement nor disagreement")
    elif plan_dir and ((plan_dir == BULLISH and bear) or (plan_dir == BEARISH and bull)):
        state, direction = CONFLICT, UNKNOWN
        against = bear if plan_dir == BULLISH else bull
        why = (f"the production plan is {plan_dir} but {', '.join(against)} read(s) "
               f"{BEARISH if plan_dir == BULLISH else BULLISH} — a conflict is named, never resolved")
    elif bull and bear:
        state, direction = MIXED, UNKNOWN
        why = f"bullish: {', '.join(bull)} · bearish: {', '.join(bear)} — named, not resolved"
    else:
        state, direction = ALIGNED, (BULLISH if bull else BEARISH)
        why = f"{len(counted)} counted facts agree {direction}: {', '.join(bull or bear)}"
    bh = (behaviour or {}).get("state") or None
    if bh is None:
        label = (f"{direction} / {state}" if state == ALIGNED else state) + qual
    elif state == ALIGNED:
        label = f"{direction} / {bh}" + qual
        if bh == "BREAKOUT" and not plan_dir:
            label = f"{direction} BREAKOUT — WAIT FOR VALID ENTRY CONDITION" + qual
    elif state == CONFLICT:
        label = f"CONFLICT / {bh}" + qual
    elif bh in ("RANGE", "COMPRESSION"):
        label = f"MIXED {bh} — NO EDGE" + qual
    elif state == MIXED:
        label = f"MIXED / {bh}" + qual
    else:
        label = f"UNKNOWN / {bh}" + qual
    conventions = [i["name"] for i in inputs if i["layer"] == "CONTEXT" and i["direction"] in DIRECTIONAL]
    not_counted = [f"{i['name']} ({i['why_not']})" for i in inputs if not i["counts"]]

    # the plain conclusion — one or two sentences, every clause from an input
    parts = []
    st = next((i for i in inputs if i["name"].startswith("structure")), None)
    if st:
        parts.append(f"Structure {st['state']}" + (f" ({st['direction'].lower()})" if st["direction"] in DIRECTIONAL else ""))
    for name in ("measured bias", "EMA200"):
        i = next((x for x in inputs if x["name"].startswith(name)), None)
        if i and i["direction"] in DIRECTIONAL:
            parts.append(f"{name} {i['direction'].lower()}")
    dxy = next((i for i in inputs if i["name"] == "DXY"), None)
    if dxy and dxy["direction"] in DIRECTIONAL:
        parts.append(f"DXY {dxy['direction'].lower()} (its convention for {symbol} is context, not counted)")
    if war.get("state") == "ACTIVE":
        parts.append("geopolitical risk is ACTIVE")
    parts.append(f"validated news direction is {news.get('validated_direction', UNKNOWN)}")
    parts.append(f"macro effect is {'validated' if macro.get('validated') else 'UNKNOWN'}")
    if bh:
        parts.insert(1 if st else 0, f"behaviour {bh}" + (f" ({(behaviour or {}).get('direction', '').lower()})" if (behaviour or {}).get("direction") else ""))
    plan_txt = (f"Production {plan['direction']} plan exists ({plan.get('order_type') or plan['status']})"
                if plan_dir else f"no READY production plan ({plan.get('status') or 'NONE'})")
    conclusion = (f"{symbol} — COMBINED CONTEXT: {label}. " + ", ".join(parts) + f". {plan_txt}; "
                  f"MT5 {mt5.get('state', UNKNOWN)}. Context is not treated as independent confirmation of any trade.")
    return {"rule": RULE, "symbol": symbol, "state": state, "direction": direction, "label": label,
            "qualifier": qual.strip(), "why": why, "counted": [i["name"] for i in counted],
            "bullish": bull, "bearish": bear, "not_counted": not_counted, "conventions_not_counted": conventions,
            "unknown_effects": unknown_effects, "inputs": inputs, "plan": plan, "news": news, "war": war,
            "macro": macro, "mt5": mt5, "session": session, "conclusion": conclusion, "authority": AUTHORITY,
            "behaviour": behaviour}


# ------------------------------------------------------------ composer (reads existing read models only)

def _macro_market(db: Session, sym: str, now: datetime) -> dict:
    """DXY / US10Y / VIX measured trend from the council's MarketBias rows,
    under the same Freshness gate every consumer uses. OIL is not tracked."""
    from app.models.trading import MarketBias
    from app.services.scanner import bias_freshness

    b = db.query(MarketBias).filter_by(symbol=sym).first()
    if b is None:
        return {"direction": UNKNOWN, "state": "NOT TRACKED", "detail": f"{sym} is not tracked on this platform"}
    fresh, stale_h = bias_freshness(b, sym)
    if fresh is None:
        return {"direction": UNKNOWN, "state": "STALE" if stale_h else UNKNOWN,
                "detail": f"{sym} bias {'STALE ' + str(round(stale_h, 1)) + 'h' if stale_h else 'unavailable'} — not used"}
    t = (fresh.trend or "").lower()
    d = BULLISH if t == "bullish" else BEARISH if t == "bearish" else MIXED if t in ("mixed", "neutral") else UNKNOWN
    age_h = (now - aware(b.updated_at)).total_seconds() / 3600 if b.updated_at else None
    return {"direction": d, "state": "LIVE", "detail": f"{sym} {t or '?'} · council push{f' {age_h:.1f}h ago' if age_h is not None else ''}"}


OIL_RULE = "oil-structure-v1"


def _oil_market(db: Session, now: datetime) -> dict:
    """v5.100 — OIL direction from the platform's OWN closed 4h bars (explicit
    user decision 2026-09-24): the desk's existing swing structure read
    (4h · 40-bar window, swing-v1), HH/HL → BULLISH, LH/LL → BEARISH, else
    MIXED, under the same candle freshness gate as every lane. No council
    row exists for OIL, so before this the leg read NOT TRACKED while WTI
    candles had been stored since 15 Sep. Context only — never counted
    until the effect is validated on this platform's own evidence."""
    from app.services.desk import SWING_LOOKBACK, SWING_TF, SWING_VERSION, tf_candidate

    c = tf_candidate(db, "OIL", SWING_TF, SWING_LOOKBACK, SWING_VERSION)
    if not c.get("bars"):
        return {"direction": UNKNOWN, "state": "NOT TRACKED",
                "detail": f"OIL: {c.get('note') or f'no {SWING_TF} candles stored'}"}
    age = c.get("age_min")
    if c.get("freshness") != "LIVE":
        return {"direction": UNKNOWN, "state": "STALE",
                "detail": f"OIL {SWING_TF} structure STALE{f' {age}m' if age is not None else ''} — not used"}
    if not c.get("structure"):
        return {"direction": UNKNOWN, "state": "LIVE",
                "detail": f"OIL {SWING_TF}·{SWING_LOOKBACK} structure UNKNOWN — no swings measured in the window ({OIL_RULE})"}
    st = str(c["structure"]).upper()
    d = BULLISH if st == "HH/HL" else BEARISH if st == "LH/LL" else MIXED
    return {"direction": d, "state": "LIVE",
            "detail": f"OIL {SWING_TF}·{SWING_LOOKBACK} structure {st} · close {c.get('last_close')}"
                      f"{f' · candle {age}m old' if age is not None else ''} · own closed bars ({OIL_RULE})"}


def combined_context(db: Session, symbol: str, now: datetime | None = None, ds: dict | None = None,
                     fp: dict | None = None, exposure: dict | None = None, lane: str = "intraday",
                     plan_ready: bool | None = None) -> dict:
    """Never raises. Composes alignment-v1, news-now-v1, the macro bias rows,
    market-state-v1, the calendar card and the MT5 heartbeat read into one
    combined context. Nothing is recomputed that already has a home."""
    from app.services.market_time import current_session

    now = aware(now) if now else datetime.now(timezone.utc)
    symbol = (symbol or "").upper()
    inputs: list[dict] = []
    plan = {"status": "NONE", "direction": None, "order_type": None}
    news = {"active": False, "validated": False, "validated_direction": UNKNOWN, "polarity": UNKNOWN,
            "state": UNKNOWN, "corroborated": UNKNOWN, "freshness_min": None, "n": 0}
    war = {"state": UNKNOWN, "detail": "news feed not read"}
    macro = {"active": False, "validated": False, "title": "", "detail": "no calendar event", "figure": ""}
    mt5 = {"state": UNKNOWN, "detail": "MT5 not read"}
    session = current_session(now)
    try:
        # 1. structure / bias / EMA200 / plan / validated news — alignment-v1's own rows, layer by layer
        from app.services.alignment import evidence_alignment

        al = evidence_alignment(db, symbol, now, lane=lane, fp=fp)
        for s in al.get("sources", []):
            name, kind = s["name"], s["kind"]
            if kind == "plan":
                fresh_valid = s["counted"]
                plan = {"status": "READY" if fresh_valid else ("EXPIRED" if "EXPIRED" in (s.get("state") or "") else "NONE"),
                        "direction": s["direction"] if s["direction"] in DIRECTIONAL else None,
                        "order_type": None, "detail": s.get("detail", "")}
                inputs.append(inp("production plan", "FACT", s["direction"], s["state"], s["detail"],
                                  counts=fresh_valid, why_not=s.get("why_not", "")))
            elif kind == "bias":
                inputs.append(inp("measured bias", "FACT", s["direction"], s["state"], s["detail"],
                                  counts=s["counted"], why_not=s.get("why_not", "")))
            elif kind == "structure":
                inputs.append(inp(name, "RESPONSE", s["direction"], s["state"], s["detail"],
                                  counts=s["counted"], why_not=s.get("why_not", "")))
            elif kind == "ema":
                inputs.append(inp(name, "RESPONSE", s["direction"], s["state"], s["detail"],
                                  counts=s["counted"], why_not=s.get("why_not", "")))
            elif kind == "news":
                news["validated"] = bool(s["counted"])
                news["validated_direction"] = s["direction"] if s["counted"] else UNKNOWN
                inputs.append(inp("validated news effect", "VALIDATED", s["direction"], s["state"], s["detail"],
                                  counts=s["counted"], why_not=s.get("why_not", "")))
            elif kind == "macro":
                inputs.append(inp("v7 macro pressure", "FACT", s["direction"], s["state"], s["detail"],
                                  counts=s["counted"], why_not=s.get("why_not", "")))
        if ds is not None:
            d = ds.get("decision") or {}
            if d.get("status") == "READY" and d.get("order_type"):
                plan["order_type"] = d["order_type"]
    except Exception as exc:  # noqa: BLE001
        inputs.append(inp("alignment", "FACT", UNKNOWN, "FAULT", str(exc)[:120]))
    try:
        # 2. current news + war — FACT of what publishers report; polarity is the event's, never the asset's
        from app.services.news_now import current_news_state

        nn = current_news_state(db, symbol, now)
        news.update(state=nn.get("state", UNKNOWN), corroborated=nn.get("corroborated", UNKNOWN),
                    freshness_min=nn.get("freshness_min"), active=bool(nn.get("current_events") or nn.get("recent_events")),
                    n=nn.get("validated_n", 0), affected=nn.get("affected", []), transmission=nn.get("transmission", []))
        geo = nn.get("geo", UNKNOWN)
        war = {"state": "ACTIVE" if geo == "ACTIVE" else ("NONE" if geo == "QUIET" else UNKNOWN),
               "detail": f"geo {geo} · news state {nn.get('state')} · corroborated {nn.get('corroborated')} · "
                         f"freshness {nn.get('freshness_min') if nn.get('freshness_min') is not None else '—'} min"}
        pol = UNKNOWN
        evs = nn.get("events") or []
        if evs:
            pol = "RISK-OFF" if any((e.get("event_type") or "") in ("CONFLICT", "GEO", "TERROR", "SANCTIONS") for e in evs) else "EVENT"
        news["polarity"] = pol if news["active"] else ("NONE" if nn.get("feed_state") not in (UNKNOWN, "DEAD", "EMPTY") else UNKNOWN)
        inputs.append(inp("news polarity (publishers)", "CONTEXT", UNKNOWN,
                          news["polarity"], f"{nn.get('state')} · {len(evs)} current event(s) · corroborated {nn.get('corroborated')}",
                          why_not="context — what the event conventionally affects, never a direction"))
        inputs.append(inp("war / geopolitics", "FACT", UNKNOWN, war["state"], war["detail"],
                          why_not="a fact without a validated direction for this asset"))
    except Exception as exc:  # noqa: BLE001
        inputs.append(inp("news", "FACT", UNKNOWN, "FAULT", str(exc)[:120]))
    try:
        # 3. macro calendar — FACT (what was released / is scheduled); effect UNKNOWN unless validated
        from app.services.bias_card import next_event

        ev = next_event(db, symbol, now)
        if ev.get("present"):
            macro.update(active=bool(ev.get("released")), title=ev.get("title", ""),
                         figure=(f"actual {ev.get('actual')} vs previous {ev.get('previous')} ({ev.get('change')})"
                                 if ev.get("released") else f"pending in {ev.get('countdown')}"),
                         detail=f"{ev.get('title')} · {ev.get('impact')} · "
                                + ("released — " if ev.get("released") else "scheduled — ") +
                                (f"actual {ev.get('actual')} vs previous {ev.get('previous')}" if ev.get("released")
                                 else f"in {ev.get('countdown')}"))
        inputs.append(inp("macro event (calendar)", "FACT", UNKNOWN, "RELEASED" if macro["active"] else
                          ("PENDING" if ev.get("present") else "NONE"), macro["detail"],
                          why_not="the figure is a fact; its effect on this asset is not validated (n=0)"))
    except Exception as exc:  # noqa: BLE001
        inputs.append(inp("macro event (calendar)", "FACT", UNKNOWN, "FAULT", str(exc)[:120]))
    for msym in ("DXY", "US10Y", "OIL"):
        try:
            m = _macro_market(db, msym, now) if msym != "OIL" else _oil_market(db, now)
            conv = CONVENTION.get(symbol, {}).get(msym, "")
            inputs.append(inp(msym, "CONTEXT", m["direction"], m["state"],
                              m["detail"] + (f" · convention: {conv}" if conv else ""),
                              why_not="measured on its own market; its effect on this asset is a convention, not validated"))
        except Exception as exc:  # noqa: BLE001
            inputs.append(inp(msym, "CONTEXT", UNKNOWN, "FAULT", str(exc)[:120]))
    try:
        from app.services.market_state import market_state

        ms = market_state(db, symbol, now)
        inputs.append(inp("market state", "RESPONSE", UNKNOWN, ms.get("state", UNKNOWN), (ms.get("reason") or "")[:140],
                          why_not="a volatility regime, not a direction"))
    except Exception as exc:  # noqa: BLE001
        inputs.append(inp("market state", "RESPONSE", UNKNOWN, "FAULT", str(exc)[:120]))
    try:
        from app.services.live_opps import mt5_exposure

        exp = exposure if exposure is not None else mt5_exposure(db, [symbol], now)
        all_rows = exp.get(symbol) or []
        # v5.159 — rows absent from the broker's live set are records, not exposure
        rows = [r for r in all_rows if not r.get("absent")]
        n_absent = len(all_rows) - len(rows)
        hb = exp.get("_heartbeat_min")
        if rows:
            opens = [r for r in rows if r["status"] == "open"]
            st = "POSITION OPEN" if opens else "PENDING"
            mt5 = {"state": st, "detail": " · ".join(f"{r['status'].upper()} {r['direction']} @ {r['entry']}" for r in rows)}
        elif hb is not None and hb <= 10:
            mt5 = {"state": "NONE", "detail": f"no exposure in {symbol} (heartbeat {hb} min)"
                   + (f" · {n_absent} stale platform record(s) ignored — not in the broker's live set" if n_absent else "")}
        else:
            mt5 = {"state": UNKNOWN, "detail": f"no fresh heartbeat ({hb if hb is not None else 'never'} min) — absence is not a fact"}
        inputs.append(inp("MT5 exposure", "FACT", UNKNOWN, mt5["state"], mt5["detail"], why_not="exposure, not a direction"))
    except Exception as exc:  # noqa: BLE001
        inputs.append(inp("MT5 exposure", "FACT", UNKNOWN, "FAULT", str(exc)[:120]))
    bh = None
    try:
        # v5.88 — the second, independent layer: market behaviour from the same closed 15m bars
        from app.services.market_behaviour import behaviour as _behaviour, evidence as _evidence

        st15 = None
        if ds is not None:
            st15 = ds["market"].get("structure")
        elif fp is not None:
            st15 = ((fp.get("structure") or {}).get("15m") or {}).get("state")
        b = _behaviour(db, symbol, now, structure=st15)
        ev = _evidence(db, symbol, b["state"])
        bh = {"state": b["state"], "direction": b.get("direction"), "why": b.get("why"), "model": b.get("model"),
              "model_rule": b.get("model_rule"), "model_row": b.get("model_row"), "volatility": b.get("volatility"),
              "session_regime": b.get("session_regime"), "event_window": b.get("event_window"),
              "evidence": ev, "checks": b.get("checks"), "measures": b.get("measures")}
        counts = b.get("direction") in DIRECTIONAL and b["state"] != UNKNOWN
        inputs.append(inp("market behaviour", "RESPONSE", b.get("direction") or UNKNOWN, b["state"],
                          (b.get("why") or "")[:160], counts=counts,
                          why_not="" if counts else f"behaviour {b['state']} has no direction"))
    except Exception as exc:  # noqa: BLE001
        inputs.append(inp("market behaviour", "RESPONSE", UNKNOWN, "FAULT", str(exc)[:120]))
    out = combine(symbol, inputs, plan, news, war, macro, mt5, session, behaviour=bh)
    fresh = True
    if ds is not None:
        fresh = ds["freshness"]["candles"]["state"] == "LIVE"
    # v5.88 fix (caught by the suite): "VALID SETUP" is the PLANNER's word (READY after its own
    # gates), never the alignment row's "approved and fresh" — one word must not carry two facts.
    ready = plan_ready if plan_ready is not None else (
        ((ds.get("decision") or {}).get("status") == "READY") if ds is not None else None)
    if ready:
        valid = f"production {plan.get('direction') or ''} plan (planner READY)".replace("  ", " ")
    elif ready is None and plan.get("status") == "READY":
        valid = f"approved {plan.get('direction') or ''} signal — planner gates not read on this card".replace("  ", " ")
    else:
        valid = None
    out["why_no_trade"] = why_no_trade(
        fresh=fresh, news_risk=(ds["news"].get("risk") if ds else None),
        event_open=bool((bh or {}).get("event_window", {}).get("open")) if bh else False,
        mt5_state=mt5.get("state", UNKNOWN), behaviour=(bh or {}).get("state"),
        structure=(ds["market"].get("structure") if ds else None), valid_setup=valid)
    out["as_of"] = now
    out["lane"] = lane
    return out


def compact(c: dict) -> dict:
    """The short form for a table cell or a Telegram block."""
    by = {i["name"]: i for i in c.get("inputs", [])}

    def g(name, key="direction"):
        i = by.get(name)
        return (i or {}).get(key, UNKNOWN)

    st = next((i for i in c.get("inputs", []) if i["name"].startswith("structure")), {})
    ema = next((i for i in c.get("inputs", []) if i["name"].startswith("EMA200")), {})
    return {"label": c.get("label"), "state": c.get("state"), "direction": c.get("direction"),
            "structure": st.get("state", UNKNOWN), "bias": g("measured bias"), "ema": ema.get("state", UNKNOWN),
            "macro": ("RELEASED" if c.get("macro", {}).get("active") else g("macro event (calendar)", "state")),
            "macro_effect": UNKNOWN if not c.get("macro", {}).get("validated") else "VALIDATED",
            "news": c.get("news", {}).get("validated_direction", UNKNOWN),
            "news_polarity": c.get("news", {}).get("polarity", UNKNOWN),
            "war": c.get("war", {}).get("state", UNKNOWN),
            "dxy": g("DXY"), "us10y": g("US10Y"), "oil": g("OIL"),
            "session": c.get("session"), "plan": (c.get("plan") or {}).get("direction") or "NONE",
            "mt5": (c.get("mt5") or {}).get("state", UNKNOWN), "market_state": g("market state", "state"),
            "behaviour": ((c.get("behaviour") or {}).get("state") or UNKNOWN),
            "behaviour_dir": ((c.get("behaviour") or {}).get("direction") or "—"),
            "model": ((c.get("behaviour") or {}).get("model") or "none"),
            "evidence": (((c.get("behaviour") or {}).get("evidence") or {}).get("status") or "INSUFFICIENT"),
            "evidence_n": (((c.get("behaviour") or {}).get("evidence") or {}).get("n") or 0),
            "why_no_trade": ((c.get("why_no_trade") or {}).get("text") or "")}

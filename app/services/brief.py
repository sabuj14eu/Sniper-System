"""🧠 DAILY MARKET BRIEF — context and scenarios, never permission
(v4.1, user + advisor specification).

    MARKET / NEWS DATA  →  DAILY MARKET BRIEF  →  human-readable context
                                                  + scenarios

and SEPARATELY, untouched:

    TRADE DESK → evidence → brain/v7 → executor → MT5

The brief has NO write path into that second pipeline. It cannot place,
modify or cancel an order, cannot create a pending order, cannot override
v7, the council or the risk manager, and cannot manufacture a Trade Desk
level. It is a research/information layer, permanently.

DIVISION OF LABOUR (the rule that keeps the LLM out of the decision path):
  - The DETERMINISTIC engine decides the scenario. price > resistance →
    bullish condition; support < price < resistance → range; price <
    support → bearish condition. Levels and targets are stored structural
    values, never invented.
  - AI, when configured, only NARRATES facts that were already validated.
    Its prose is verified number-by-number against the supplied facts and
    REJECTED wholesale if it contains a value that is not in them.
  - No AI ⇒ the brief still works: "AI narrative unavailable —
    deterministic brief shown." AI availability is never a dependency of
    anything that trades.

Freshness Law: a stale snapshot produces DATA STALE — BRIEF LIMITED, and
missing news is stated as unavailable, never replaced by a narrative.
"""
from __future__ import annotations

import re
from datetime import timedelta

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.trading import EconomicEvent, MarketBrief
from app.models.user import utcnow
from app.services.market_time import aware, current_session  # noqa: F401
from app.services.precision import px_round

PROMPT_VERSION = "brief-v1"
AI_TIMEOUT_S = 45
NEWS_WINDOW_H = 24          # events cited: this far back and this far ahead

PROMPT_RULES = """You are a market briefing writer. You receive VERIFIED
FACTS as JSON — levels, structure, bias, session, and recorded economic
events. Write a short brief for a trader.

ABSOLUTE RULES:
- Use ONLY the numbers present in the facts. Never introduce a price,
  level, target, percentage, probability or statistic of your own.
- Never predict. Explain the CHANNEL by which a recorded event may matter
  ("weaker consumer data is supportive for gold through the
  rate-expectations channel, though price confirmation is still required")
  and never assert an outcome ("gold will rise").
- The scenario has ALREADY been decided by a deterministic engine and is
  given to you. Explain it; never change it, never argue with it.
- If the facts contain no news, say the news feed is unavailable. Do not
  invent context.
- No advice, no order instructions, no risk or size suggestions.
Write 3-5 short paragraphs of plain prose. No markdown, no headings, no
bullet points, no numbers that are not in the facts."""


# ----------------------------------------------------------- level ladder

def _levels(db: Session, symbol: str, ds: dict) -> list[dict]:
    """Every structural level this platform already computed for the
    symbol, deduped and sorted. NOTHING here is invented: each entry names
    the timeframe and the computation it came from."""
    from app.services.desk import HORIZONS, tf_candidate

    out: list[dict] = []
    m = ds.get("market") or {}
    lv = m.get("levels") or {}
    for name, value, src in (("recent high", lv.get("recent_high"), "15m 40-bar"),
                             ("recent low", lv.get("recent_low"), "15m 40-bar"),
                             ("session high", m.get("session_high"), "today"),
                             ("session low", m.get("session_low"), "today")):
        if value is not None:
            out.append({"name": name, "value": float(value), "source": src})
    for h in HORIZONS:
        try:
            c = tf_candidate(db, symbol, h["tf"], h["lookback"], h["engine"])
        except Exception:
            continue
        for name, key in (("high", "recent_high"), ("low", "recent_low")):
            if c.get(key) is not None:
                out.append({"name": f"{h['tf']} {name}", "value": float(c[key]),
                            "source": f"{h['tf']} {h['lookback']}-bar"})
    seen, uniq = set(), []
    for lvl in sorted(out, key=lambda x: x["value"]):
        key = round(lvl["value"], 6)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(lvl)
    return uniq


def scenarios_for(price: float | None, ladder: list[dict], atr: float | None,
                  symbol: str) -> dict:
    """THE DETERMINISTIC SCENARIO ENGINE. No AI, no opinion, no invented
    thresholds: the nearest stored level above price is the bullish
    trigger, the nearest below is the bearish trigger, targets are the NEXT
    stored levels beyond them, and the current scenario follows from where
    price actually is."""
    if price is None or not ladder:
        return {"current": "UNKNOWN", "note": "no price or levels — no scenario",
                "bull": None, "bear": None, "neutral": None}
    above = [l for l in ladder if l["value"] > price]
    below = [l for l in ladder if l["value"] < price]
    resistance = above[0] if above else None
    support = below[-1] if below else None

    def _targets(seq, trigger):
        vals = [l["value"] for l in seq if l["value"] != trigger][:2]
        return [px_round(v, symbol) for v in vals]

    bull = bear = None
    if resistance:
        tgts = _targets(above[1:], resistance["value"])
        if not tgts and atr:                       # no further stored level
            tgts = [px_round(resistance["value"] + atr, symbol)]
        bull = {"trigger": px_round(resistance["value"], symbol),
                "trigger_name": resistance["name"], "targets": tgts,
                "condition": f"a close ABOVE {px_round(resistance['value'], symbol)}",
                "invalidation": f"a close back below {px_round(resistance['value'], symbol)}"}
    if support:
        lower = list(reversed(below[:-1]))
        tgts = _targets(lower, support["value"])
        if not tgts and atr:
            tgts = [px_round(support["value"] - atr, symbol)]
        bear = {"trigger": px_round(support["value"], symbol),
                "trigger_name": support["name"], "targets": tgts,
                "condition": f"a close BELOW {px_round(support['value'], symbol)}",
                "invalidation": f"a close back above {px_round(support['value'], symbol)}"}

    if resistance is None:
        current = "ABOVE ALL STORED LEVELS"
    elif support is None:
        current = "BELOW ALL STORED LEVELS"
    else:
        current = "RANGE / WAIT FOR CONFIRMATION"
    neutral = None
    if resistance and support:
        neutral = {"low": px_round(support["value"], symbol),
                   "high": px_round(resistance["value"], symbol),
                   "condition": f"price between {px_round(support['value'], symbol)} "
                                f"and {px_round(resistance['value'], symbol)}",
                   "invalidation": "either boundary closing outside the range"}
    return {"current": current, "bull": bull, "bear": bear, "neutral": neutral,
            "note": "scenarios are decided by stored levels only — neither a "
                    "prediction nor an order"}


def _news_rows(db: Session, symbol: str) -> list[dict]:
    """Recorded calendar events for this symbol, with their source and
    times. Facts only — interpretation is a separate, labelled step."""
    now = utcnow()
    rows = (db.query(EconomicEvent)
            .filter(EconomicEvent.event_time >= now - timedelta(hours=NEWS_WINDOW_H),
                    EconomicEvent.event_time <= now + timedelta(hours=NEWS_WINDOW_H))
            .order_by(EconomicEvent.event_time).all())
    out = []
    for e in rows:
        if symbol not in (e.affected_symbols or []):
            continue
        ts = aware(e.event_time)
        out.append({"title": e.title, "impact": e.impact,
                    "currency": getattr(e, "currency", ""),
                    "event_time": ts.isoformat(),
                    "when": ("released" if ts <= now else "upcoming"),
                    "in_min": int((ts - now).total_seconds() // 60),
                    "expected": getattr(e, "expected", None),
                    "previous": getattr(e, "previous", None),
                    "actual": getattr(e, "actual", None),
                    "mapping": getattr(e, "mapping_note", "")})
    return out


# ------------------------------------------------------------- narration

def allowed_numbers(facts: dict) -> set:
    """Every number the narrator is permitted to use, harvested from the
    validated facts themselves."""
    found: set = set()

    def walk(o):
        if isinstance(o, (int, float)) and not isinstance(o, bool):
            found.add(round(float(o), 6))
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, (list, tuple)):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            for tok in re.findall(r"-?\d+(?:[.,]\d+)?", o):
                try:
                    found.add(round(float(tok.replace(",", "")), 6))
                except ValueError:
                    pass
    walk(facts)
    return found


def verify_narrative(text: str, facts: dict) -> dict:
    """Reject prose that contains a number the facts do not support. This
    is what stops the narrator from quietly becoming an analyst."""
    allowed = allowed_numbers(facts)
    bad = []
    for tok in re.findall(r"-?\d+(?:[.,]\d+)?", text or ""):
        try:
            val = round(float(tok.replace(",", "")), 6)
        except ValueError:
            continue
        if val in allowed:
            continue
        # tolerate rounding of a permitted level (4400.0 written as 4400)
        if any(abs(val - a) <= max(abs(a) * 1e-4, 0.01) for a in allowed):
            continue
        bad.append(tok)
    return {"verdict": "GROUNDED" if not bad else "REJECTED",
            "invented_numbers": sorted(set(bad))[:10]}


def _call_model(payload: str) -> str:
    import httpx

    s = get_settings()
    resp = httpx.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": s.ai_api_key, "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
        json={"model": s.ai_model, "max_tokens": 700,
              "messages": [{"role": "user", "content": payload}]},
        timeout=AI_TIMEOUT_S)
    resp.raise_for_status()
    return "".join(b.get("text", "") for b in resp.json().get("content", []))


def narrate(facts: dict, call_fn=None) -> dict:
    """AI turns validated facts into prose — or says it could not, which is
    a complete and acceptable outcome."""
    import json

    s = get_settings()
    if call_fn is None:
        if not s.ai_api_key:
            return {"source": "DETERMINISTIC", "text": "",
                    "grounding": {"verdict": "NOT_CONFIGURED"},
                    "model": "", "prompt_version": PROMPT_VERSION}
        call_fn = _call_model
    try:
        text = call_fn(PROMPT_RULES + "\n\nFACTS:\n"
                       + json.dumps(facts, default=str)).strip()
    except Exception as exc:
        return {"source": "DETERMINISTIC", "text": "",
                "grounding": {"verdict": "ERROR", "error": str(exc)[:200]},
                "model": s.ai_model, "prompt_version": PROMPT_VERSION}
    check = verify_narrative(text, facts)
    if check["verdict"] != "GROUNDED":
        return {"source": "DETERMINISTIC", "text": "", "grounding": check,
                "model": s.ai_model, "prompt_version": PROMPT_VERSION}
    return {"source": "AI", "text": text[:4000], "grounding": check,
            "model": s.ai_model, "prompt_version": PROMPT_VERSION}


# ------------------------------------------------------------ build/store

def build_brief(db: Session, symbol: str, kind: str = "DAILY",
                call_fn=None) -> dict:
    """Assemble one brief. Deterministic first; narration last and optional."""
    from app.services.decision_snapshot import build_decision_snapshot

    ds = build_decision_snapshot(db, symbol)
    m = ds["market"]
    price = m.get("last_close")
    atr = (m.get("levels") or {}).get("atr")
    data_state = ds["freshness"]["candles"]["state"]
    ladder = _levels(db, symbol, ds)
    scen = scenarios_for(price, ladder, atr, symbol)
    news = _news_rows(db, symbol)
    facts = {
        "symbol": symbol, "price": price, "atr": atr,
        "structure": m.get("structure"), "bias": m.get("validated_bias"),
        "session": ds["meta"]["session"], "news_risk": ds["news"]["risk"],
        "data_state": data_state,
        "levels": [{"name": l["name"], "value": px_round(l["value"], symbol)}
                   for l in ladder],
        "scenario_decided_by_engine": scen["current"],
        "bull": scen["bull"], "bear": scen["bear"], "neutral": scen["neutral"],
        "news_events": news,
        "news_available": bool(news),
        "macro": ds.get("macro") or {},
    }
    if data_state != "LIVE":
        facts["warning"] = "DATA STALE — BRIEF LIMITED"
    nar = narrate(facts, call_fn=call_fn)
    return {"symbol": symbol, "kind": kind, "price": price, "facts": facts,
            "scenarios": scen, "news": news, "data_state": data_state,
            "fingerprint": ds.get("fingerprint"), "narration": nar,
            "session": ds["meta"]["session"]}


def _diff(prev: MarketBrief | None, scen: dict, price) -> list[str]:
    """What changed since the previous brief — the update is a CHANGE LOG,
    not a fresh story each time."""
    if prev is None:
        return []
    out = []
    if prev.current_scenario != scen["current"]:
        out.append(f"scenario: {prev.current_scenario} → {scen['current']}")
    old = (prev.scenarios or {}).get("bull") or {}
    new = scen.get("bull") or {}
    if old.get("trigger") != new.get("trigger"):
        out.append(f"bullish trigger: {old.get('trigger')} → {new.get('trigger')}")
    old_b = (prev.scenarios or {}).get("bear") or {}
    new_b = scen.get("bear") or {}
    if old_b.get("trigger") != new_b.get("trigger"):
        out.append(f"bearish trigger: {old_b.get('trigger')} → {new_b.get('trigger')}")
    if prev.price and price and abs(price - prev.price) > 0:
        out.append(f"price {prev.price} → {price}")
    return out


def store_brief(db: Session, symbol: str, kind: str = "DAILY",
                call_fn=None) -> MarketBrief:
    """Build and persist, linked to the previous brief of the same day so
    London/NY updates read as changes rather than unrelated reports."""
    b = build_brief(db, symbol, kind, call_fn=call_fn)
    day0 = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    prev = (db.query(MarketBrief)
            .filter(MarketBrief.symbol == symbol,
                    MarketBrief.generated_at >= day0)
            .order_by(MarketBrief.generated_at.desc()).first())
    row = MarketBrief(
        symbol=symbol, kind=kind, session=b["session"],
        snapshot_fingerprint=b["fingerprint"] or "", data_state=b["data_state"],
        ai_model=b["narration"]["model"],
        prompt_version=b["narration"]["prompt_version"],
        narrative_source=b["narration"]["source"], price=b["price"],
        facts=b["facts"], scenarios=b["scenarios"], news=b["news"],
        current_scenario=b["scenarios"]["current"],
        narrative=b["narration"]["text"], grounding=b["narration"]["grounding"],
        previous_id=prev.id if prev else None,
        changed=_diff(prev, b["scenarios"], b["price"]))
    db.add(row)
    db.commit()
    return row


def latest(db: Session, symbol: str) -> MarketBrief | None:
    return (db.query(MarketBrief).filter(MarketBrief.symbol == symbol)
            .order_by(MarketBrief.generated_at.desc()).first())


def maybe_refresh(db: Session) -> int:
    """One brief per asset per session block (DAILY at ASIA, then a LONDON
    and a NEW YORK update) — the same structure refreshed, never three
    unrelated reports. Failures stay inside this layer."""
    from app.routers.scanner_page import CORE_UNIVERSE

    now = utcnow()
    sess = current_session(now)
    kind = {"ASIA": "DAILY", "LONDON": "LONDON", "NEW YORK": "NEWYORK"}.get(sess)
    if kind is None:
        return 0
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    made = 0
    for symbol in CORE_UNIVERSE:
        exists = (db.query(MarketBrief.id)
                  .filter(MarketBrief.symbol == symbol,
                          MarketBrief.kind == kind,
                          MarketBrief.generated_at >= day0).first())
        if exists:
            continue
        try:
            store_brief(db, symbol, kind)
            made += 1
        except Exception:
            db.rollback()
    return made

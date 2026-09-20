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
  - No AI ⇒ the brief still works. `deterministic_narrative` writes the
    SAME brief in fixed sentences filled from the tables (v4.2 user
    decision: a dead or unfunded key must change the wording only, never
    whether the structure and the prices are shown). AI availability is
    never a dependency of anything, and least of all of anything trading.

Freshness Law: a stale snapshot produces DATA STALE — BRIEF LIMITED, and
missing news is stated as unavailable, never replaced by a narrative.

Every generation also writes an immutable `market_snapshots` row — see
`services/market_memory.py`. That table, not this prose, is what may one
day teach the system.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta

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
- TWO FEEDS, AND THEIR ABSENCES ARE DIFFERENT FACTS. `news_events` is
  the economic calendar; `geo_events` is the geopolitical feed. An empty
  list means that feed had nothing in the window. A feed is UNAVAILABLE
  only when its state says so (`geo_feed_state`), and saying "the news
  feed is unavailable" when it simply had nothing to report is a claim
  about our plumbing that the facts do not support. Say which feed, and
  say which of the two it is. Do not invent context for either.
- A GEOPOLITICAL EVENT CARRIES NO DIRECTION. It is a keyword match over
  a headline. You may explain the channel by which it could matter; you
  may never conclude a side from it, and `direction` on every one of
  them is UNKNOWN by design, not by omission.
- NEWS HAS THREE DIMENSIONS and they are given to you by name in
  `news_dimensions`, each with the question it answers. Whenever you
  state a news level you MUST say which dimension it belongs to. Never
  write "news risk is HIGH" on its own. They routinely differ — the
  calendar can be quiet while a high-impact release already landed on
  this symbol — and that is not a contradiction to reconcile, explain
  away, or average into one word.
- No advice, no order instructions, no risk or size suggestions.
Write 3-5 short paragraphs of plain prose. No markdown, no headings, no
bullet points, no numbers that are not in the facts."""


# ----------------------------------------------------------- level ladder

def _survey(db: Session, symbol: str, ds: dict) -> dict:
    """Every structural level this platform already computed for the
    symbol, plus the per-timeframe ATR and structure behind them. NOTHING
    here is invented: each entry names the timeframe, the lookback and the
    computation it came from."""
    from app.services.desk import HORIZONS, tf_candidate

    out: list[dict] = []
    atr_by_tf: dict = {}
    atr_vintage: dict = {}          # v5.25 — tf → the closed bar's open ts
    structures: dict = {}
    m = ds.get("market") or {}
    lv = m.get("levels") or {}
    atr_by_tf["15m"] = lv.get("atr")
    try:                                   # ISO text from the snapshot dict
        atr_vintage["15m"] = (datetime.fromisoformat(m["last_bar_ts"])
                              if m.get("last_bar_ts") else None)
    except (TypeError, ValueError):
        atr_vintage["15m"] = None
    structures["15m"] = m.get("structure") or "UNKNOWN"
    for name, value, tf, lb in (("recent high", lv.get("recent_high"), "15m", 40),
                                ("recent low", lv.get("recent_low"), "15m", 40),
                                ("session high", m.get("session_high"), "15m", 0),
                                ("session low", m.get("session_low"), "15m", 0)):
        if value is not None:
            out.append({"name": name, "value": float(value), "tf": tf,
                        "lookback": lb,
                        "source": f"{tf} {lb}-bar" if lb else
                                  "UTC day so far (00:00 → latest closed 15m bar)"})
    for h in HORIZONS:
        try:
            c = tf_candidate(db, symbol, h["tf"], h["lookback"], h["engine"])
        except Exception:
            continue
        if c.get("atr") is not None:
            atr_by_tf[h["tf"]] = c["atr"]
            atr_vintage[h["tf"]] = c.get("atr_vintage_ts")
        if c.get("structure"):
            structures[h["tf"]] = c["structure"]
        for name, key in (("high", "recent_high"), ("low", "recent_low")):
            if c.get(key) is not None:
                out.append({"name": f"{h['tf']} {name}", "value": float(c[key]),
                            "tf": h["tf"], "lookback": h["lookback"],
                            "source": f"{h['tf']} {h['lookback']}-bar"})
    seen, uniq = set(), []
    for lvl in sorted(out, key=lambda x: x["value"]):
        key = round(lvl["value"], 6)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(lvl)
    return {"ladder": uniq, "atr_by_tf": atr_by_tf, "structures": structures,
            "atr_vintage": atr_vintage}


def _levels(db: Session, symbol: str, ds: dict) -> list[dict]:
    return _survey(db, symbol, ds)["ladder"]


def level_ladder(db: Session, symbol: str) -> list[dict]:
    """Public door to THE level engine (v4.29). The work order's "one level
    engine, one truth": the management panel's DESK_DERIVED structural
    levels come from here — the same ladder the brief and the desk show —
    never from a second computation that could quietly disagree with it.
    Every entry carries its timeframe, lookback and source."""
    from app.services.decision_snapshot import build_decision_snapshot

    return _survey(db, symbol, build_decision_snapshot(db, symbol))["ladder"]


def level_type(lvl: dict, price: float | None) -> str:
    """resistance / support / session_high / session_low / structure_level
    — derived from the level's own name and where price actually is."""
    name = lvl.get("name", "")
    if name == "session high":
        return "session_high"
    if name == "session low":
        return "session_low"
    if price is None:
        return "structure_level"
    return "resistance" if lvl["value"] > price else (
        "support" if lvl["value"] < price else "structure_level")


def _measure(ladder: list[dict], price: float | None, atr_by_tf: dict,
             symbol: str, atr_vintage: dict | None = None) -> list[dict]:
    """Publish each level with its distance — in price and in ATR of its
    OWN timeframe, so 'far' means the same thing on GOLD and EURUSD.

    v5.25 — every row carries the ATR VALUE and the ATR VINTAGE (the
    closed bar the ATR was measured through), so "3.55 ATR" is auditable
    against a named observation, never an old level over a newer ATR."""
    out = []
    atr_vintage = atr_vintage or {}
    for lvl in ladder:
        a_tf = lvl.get("tf") if atr_by_tf.get(lvl.get("tf")) else "15m"
        a = atr_by_tf.get(lvl.get("tf")) or atr_by_tf.get("15m")
        vin = atr_vintage.get(a_tf)
        dist = None if price is None else round(lvl["value"] - price, 6)
        out.append({
            "atr_value": a,
            "atr_vintage_ts": vin.isoformat() if hasattr(vin, "isoformat") else vin,
            "atr_vintage": (f"{vin:%H:%M} UTC bar" if hasattr(vin, "strftime") else
                            "UNKNOWN"),
            "level_price": px_round(lvl["value"], symbol),
            "level_type": level_type(lvl, price),
            "name": lvl["name"],
            "source_timeframe": lvl.get("tf", ""),
            "source_lookback": lvl.get("lookback", 0),
            "source": lvl.get("source", ""),
            "distance_from_price": dist,
            "distance_in_atr": (round(abs(dist) / a, 2)
                                if dist is not None and a else None),
            "atr_timeframe": lvl.get("tf") if atr_by_tf.get(lvl.get("tf")) else "15m",
        })
    return out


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


def _geo_rows(db: Session, symbol: str) -> dict:
    """The geopolitical arm, for a Brief that could not see it (v5.62).

    `_news_rows` reads `EconomicEvent` and nothing else, so the Brief has
    been structurally blind to the geopolitical feed since that feed was
    built. It printed **"NEWS DATA UNAVAILABLE"** for BTC on a day the
    news page held ten events for BTC — and "unavailable" says a feed is
    broken, which is a different fact from "the calendar had nothing in
    this window". That is the failure the geopolitical arm was created to
    end, reappearing one page over.

    ONE PIPELINE. This calls `news_facts`, the same read model the desk
    and /news use. It does not classify anything itself: a second parser
    here would be a second answer, and the two would drift.

    THE EVENTS CARRY NO DIRECTION. They arrive with `impact_class`,
    freshness and evidence, and their direction is UNKNOWN exactly as it
    is everywhere else. The prose may explain a channel; it may not
    conclude a side.
    """
    out = {"events": [], "feed": "UNKNOWN", "covered": None, "note": ""}
    try:
        from app.services.news_facts import for_symbol

        f = for_symbol(db, symbol, limit=4)
        out["feed"] = f["feed"]["state"]
        out["covered"] = f["covered"]
        out["note"] = f["coverage_note"]
        out["events"] = [{
            "headline": e["headline"], "event_type": e["event_type"],
            "impact": e["impact_class"], "sources": e["sources"],
            "published_at": e["published_at"].isoformat(),
            "freshness": e["freshness"]["state"],
            "age_min": e["freshness"]["age_min"],
            "geography": e["geography"],
            "event_confidence": e["event_confidence"],
            "direction": e["for_symbol"]["direction"],
            "authority": ("a keyword classification over a headline — an "
                          "INFERENCE, weaker than a released figure, and it "
                          "carries no direction"),
        } for e in f["facts"]]
    except Exception as exc:                     # noqa: BLE001 — state, not crash
        out["note"] = f"geopolitical feed unreadable: {type(exc).__name__}"
    return out


def _news_dimensions(db: Session, symbol: str) -> list[dict]:
    """The three named news dimensions, or a fault note. Facts only —
    the same read model the desk chip renders, so the Brief and the chip
    can never again answer different questions in the same word."""
    from app.services.news_lens import news_lens

    lens = news_lens(db, symbol)
    if lens.get("fault"):
        return [{"dim": "UNAVAILABLE", "value": "UNKNOWN",
                 "question": "could the news dimensions be measured?",
                 "detail": lens["fault"]}]
    return [{"dim": d["dim"], "value": d["value"], "scope": d["scope"],
             "question": d["question"], "detail": d["detail"]}
            for d in lens.get("dims", [])]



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
    # v4.98 — digits GLUED TO LETTERS are identifiers, not claims:
    # US10Y, EMA200, TP1, 15m, 4h. The old pattern pulled the 10 out of
    # "US10Y" and rejected the whole brief for "using numbers not in the
    # facts: 10" — so every narrative that named the 10-year yield was
    # thrown away and the page silently fell back to the template. A
    # guard that fires on the instrument's NAME does not protect the
    # numbers; it just stops the sentence being written.
    for tok in re.findall(r"(?<![A-Za-z0-9])-?\d+(?:[.,]\d+)?(?![A-Za-z0-9])",
                          text or ""):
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


def deterministic_narrative(facts: dict) -> str:
    """THE TEMPLATE BRIEF (v4.2, user decision: "main is price show right
    place in structure wise").

    Fixed sentences; only the structure and the values move. Every number
    it prints is read straight out of the validated facts, so it passes
    the same grounding check the AI must pass (a test proves it). This is
    what the page shows when the AI key is dead, unfunded or slow — the
    wording is plainer, the information is identical."""
    f = facts
    sym = f.get("symbol", "")
    price = f.get("price")
    lv = f.get("levels") or []
    p: list[str] = []

    if price is None:
        p.append(f"{sym}: no stored closing price, so no level distances and "
                 f"no scenario can be published. Nothing is estimated to fill "
                 f"the gap.")
    else:
        p.append(f"{sym} last closed at {price} in the {f.get('session', '')} "
                 f"session. Candle data is {f.get('data_state', 'UNKNOWN')}"
                 + (". Old data is never presented as current."
                    if f.get("data_state") != "LIVE" else "."))

    st = ", ".join(f"{s['tf']} {s['structure']}" for s in (f.get("structures") or []))
    atrs = ", ".join(f"{k} {v}" for k, v in (f.get("atr_map") or []))
    p.append(f"Structure by timeframe: {st or 'UNKNOWN'}. Validated bias "
             f"{f.get('bias') or 'UNKNOWN'}."
             + (f" ATR: {atrs}." if atrs else " ATR unavailable."))

    # v5.16 — news by dimension, each with its question. The old single
    # sentence put a calendar-wide proximity label and a per-symbol
    # impact class next to each other in one breath, which is how the
    # desk came to read LOW while the brief read HIGH.
    dims = f.get("news_dimensions") or []
    if dims:
        p.append("News, by dimension — these answer different questions and "
                 "do not have to agree: "
                 + "; ".join(f"{d['dim']} {d['value']} — scope "
                             f"{d.get('scope', 'unstated')}, answering: "
                             f"{d.get('question', '')}"
                             for d in dims)
                 + ".")

    above = [x for x in lv if x["distance_from_price"] is not None
             and x["distance_from_price"] > 0]
    below = [x for x in lv if x["distance_from_price"] is not None
             and x["distance_from_price"] < 0]
    if price is not None and above and below:
        r, s = above[0], below[-1]
        p.append(f"Price sits inside the recorded range between support "
                 f"{s['level_price']} ({s['source']}) and resistance "
                 f"{r['level_price']} ({r['source']}) — "
                 f"{r['distance_in_atr']} ATR below resistance and "
                 f"{s['distance_in_atr']} ATR above support.")
    elif price is not None and above:
        r = above[0]
        p.append(f"Price is below every other recorded level; the nearest one "
                 f"above is {r['level_price']} ({r['source']}), "
                 f"{r['distance_in_atr']} ATR away.")
    elif price is not None and below:
        s = below[-1]
        p.append(f"Price is above every recorded level; the nearest one below "
                 f"is {s['level_price']} ({s['source']}), "
                 f"{s['distance_in_atr']} ATR away.")
    else:
        p.append("No stored structural levels for this asset, so no position "
                 "inside the structure can be stated.")

    for tag, key in (("Bullish", "bull"), ("Bearish", "bear")):
        sc = f.get(key)
        if not sc:
            side = "above" if key == "bull" else "below"
            p.append(f"{tag} scenario: no stored level {side} price, so no "
                     f"{tag.lower()} trigger is defined.")
            continue
        tg = (" · ".join(str(t) for t in sc["targets"])
              if sc.get("targets") else "no further recorded level")
        p.append(f"{tag} scenario: {sc['condition']} ({sc['trigger_name']}) "
                 f"would open {tg}. It is invalidated by {sc['invalidation']}.")

    ev = f.get("news_events") or []
    if not ev:
        p.append(f"News: nothing recorded for {sym} in the "
                 f"{f.get('news_window_h')}-hour window around now. That is "
                 f"UNKNOWN, not low risk — no context is invented to fill it.")
    else:
        lines = []
        for e in ev[:3]:
            bits = [f"{e['title']} ({e['impact']}, {e['when']} "
                    f"{e['event_time'][11:16]} UTC)"]
            for label, k in (("actual", "actual"), ("expected", "expected"),
                             ("previous", "previous")):
                if e.get(k) is not None:
                    bits.append(f"{label} {e[k]}")
            lines.append(", ".join(bits))
        p.append(f"News: {f.get('news_count')} recorded event(s) in the "
                 f"{f.get('news_window_h')}-hour window — " + "; ".join(lines) + ".")

    p.append("Every level above is a stored structural value from this "
             "platform's own engines, with its timeframe named. This is "
             "context, not a forecast, not an order and not permission to "
             "trade.")
    return "\n\n".join(p)


def _call_model(payload: str, symbol: str = "") -> str:
    """v4.5: through the metered ledger. If the weekly budget is spent the
    call is refused before it happens and this lane falls back to the
    template brief — the prices and structure are shown either way."""
    from app.services.ai_ledger import call_messages

    return call_messages(payload, lane="BRIEF", symbol=symbol,
                         max_tokens=700, prompt_version=PROMPT_VERSION)


def narrate(facts: dict, call_fn=None) -> dict:
    """AI turns validated facts into prose — or says it could not, which is
    a complete and acceptable outcome."""
    import json

    s = get_settings()
    if call_fn is None:
        if not s.ai_api_key:
            return {"source": "TEMPLATE", "text": "",
                    "grounding": {"verdict": "NOT_CONFIGURED"},
                    "model": "", "prompt_version": PROMPT_VERSION}
        def call_fn(p):
            return _call_model(p, symbol=facts.get("symbol", ""))
    try:
        text = call_fn(PROMPT_RULES + "\n\nFACTS:\n"
                       + json.dumps(facts, default=str)).strip()
    except Exception as exc:
        # A spent budget is not an error state to hide: it is named, so the
        # page can say WHY the plainer wording is showing today.
        from app.services.ai_ledger import BudgetExceeded

        verdict = "BUDGET_STOPPED" if isinstance(exc, BudgetExceeded) else "ERROR"
        return {"source": "TEMPLATE", "text": "",
                "grounding": {"verdict": verdict, "error": str(exc)[:200]},
                "model": s.ai_model, "prompt_version": PROMPT_VERSION}
    check = verify_narrative(text, facts)
    if check["verdict"] != "GROUNDED":
        return {"source": "TEMPLATE", "text": "", "grounding": check,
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
    price = px_round(m["last_close"], symbol) if m.get("last_close") is not None else None
    atr = (m.get("levels") or {}).get("atr")
    data_state = ds["freshness"]["candles"]["state"]
    survey = _survey(db, symbol, ds)
    ladder = survey["ladder"]
    atr_by_tf = {k: v for k, v in survey["atr_by_tf"].items() if v is not None}
    scen = scenarios_for(price, ladder, atr, symbol)
    news = _news_rows(db, symbol)
    geo = _geo_rows(db, symbol)
    facts = {
        "symbol": symbol, "price": price, "atr": atr,
        "atr_by_tf": atr_by_tf,
        # display copy, rounded to the instrument's precision (the raw
        # values stay in atr_by_tf — nothing is lost, only presented)
        "atr_map": [(tf, px_round(v, symbol)) for tf, v in sorted(atr_by_tf.items())],
        "timeframes": sorted({l.get("tf") for l in ladder if l.get("tf")}),
        "structure": m.get("structure"), "bias": m.get("validated_bias"),
        "structures": [{"tf": tf, "structure": s}
                       for tf, s in sorted(survey["structures"].items())],
        "session": ds["meta"]["session"], "news_risk": ds["news"]["risk"],
        # v4.7: `news_risk` is a CALENDAR-WIDE label (the next HIGH-impact
        # event anywhere), while the events cited below are the ones
        # deterministically mapped to THIS symbol. Saying so stops the
        # page from reading as a contradiction when a EUR event sets
        # ELEVATED beside a list of low-impact GOLD rows.
        "news_risk_scope": "calendar-wide (next HIGH-impact event on any asset)",
        # v5.62 — the SECOND feed, which this fact pack never had. A war
        # is not a data release, so a Brief reading only the calendar
        # reported "no news" on the days that mattered most.
        "geo_events": geo["events"],
        "geo_feed_state": geo["feed"],
        "geo_covered": geo["covered"],
        "geo_note": geo["note"],
        "geo_scope": ("geopolitical headlines from a fixed publisher list, "
                      "classified by keyword — an INFERENCE, weaker than a "
                      "released figure, and carrying NO direction"),
        "symbol_news_max_impact": (
            "high" if any(e["impact"] == "high" for e in news)
            else "medium" if any(e["impact"] == "medium" for e in news)
            else "low" if news else "none recorded"),
        # v5.16 — the three dimensions by NAME, each carrying the
        # question it answers. `news_risk` and `symbol_news_max_impact`
        # above are unchanged (append-only), but they are two different
        # measurements whose words collide: one is a proximity reading
        # in HIGH/ELEVATED/LOW, the other an impact CLASS in
        # high/medium/low that counts already-RELEASED events. Read
        # side by side without their questions they look like the page
        # contradicting itself. The narrator gets the questions too, so
        # it can no longer write "news risk is HIGH" without saying
        # high on WHICH dimension.
        "news_dimensions": _news_dimensions(db, symbol),
        "data_state": data_state,
        "levels": _measure(ladder, price, atr_by_tf, symbol,
                           survey.get("atr_vintage")),
        "scenario_decided_by_engine": scen["current"],
        "bull": scen["bull"], "bear": scen["bear"], "neutral": scen["neutral"],
        "news_events": news,
        "news_available": bool(news),
        "news_count": len(news),
        "news_window_h": NEWS_WINDOW_H,
        "macro": ds.get("macro") or {},
    }
    if data_state != "LIVE":
        facts["warning"] = "DATA STALE — BRIEF LIMITED"
    template = deterministic_narrative(facts)
    nar = narrate(facts, call_fn=call_fn)
    return {"symbol": symbol, "kind": kind, "price": price, "facts": facts,
            "scenarios": scen, "news": news, "data_state": data_state,
            "fingerprint": ds.get("fingerprint"), "narration": nar,
            "template": template, "price_ts": _price_ts(db, symbol),
            "session": ds["meta"]["session"]}


def _price_ts(db: Session, symbol: str):
    """When the quoted close actually happened — a price without its own
    timestamp is a Freshness Law violation."""
    from app.models.trading import Candle
    from app.services.market_time import closed_only

    rows = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == "15m")
            .order_by(Candle.ts.desc()).limit(4).all())
    rows.reverse()
    rows = closed_only(rows, "15m")
    return aware(rows[-1].ts) if rows else None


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
        template_narrative=b["template"],
        previous_id=prev.id if prev else None,
        changed=_diff(prev, b["scenarios"], b["price"]))
    db.add(row)
    db.commit()
    # v4.2: the machine-readable memory. Written from the SAME facts, in the
    # same transaction-of-record, and never edited afterwards.
    from app.services.market_memory import record_snapshot

    record_snapshot(db, b, row)
    return row


def latest(db: Session, symbol: str) -> MarketBrief | None:
    return (db.query(MarketBrief).filter(MarketBrief.symbol == symbol)
            .order_by(MarketBrief.generated_at.desc()).first())


# v4.4: the last automatic failure, so a brief that never appears explains
# itself on the page instead of looking like an idle feature.
_LAST_FAILURE: dict = {}


def last_failure() -> dict:
    return dict(_LAST_FAILURE)


def maybe_refresh(db: Session) -> int:
    """One brief per asset per session block (DAILY at ASIA, then a LONDON
    and a NEW YORK update) — the same structure refreshed, never three
    unrelated reports. Failures stay inside this layer."""
    from app.routers.scanner_page import CORE_UNIVERSE

    from app.services.market_time import trades_weekend

    now = utcnow()
    sess = current_session(now)
    # v4.3: the weekend is not a dead day for crypto — 24/7 symbols get
    # their DAILY brief; closed markets get nothing (a brief on a market
    # that cannot fill an order would only invite weekend mistakes).
    kind = {"ASIA": "DAILY", "LONDON": "LONDON", "NEW YORK": "NEWYORK",
            "WEEKEND": "DAILY"}.get(sess)
    if kind is None:
        return 0
    universe = ([s for s in CORE_UNIVERSE if trades_weekend(s)]
                if sess == "WEEKEND" else CORE_UNIVERSE)
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    made = 0
    for symbol in universe:
        exists = (db.query(MarketBrief.id)
                  .filter(MarketBrief.symbol == symbol,
                          MarketBrief.kind == kind,
                          MarketBrief.generated_at >= day0).first())
        if exists:
            continue
        try:
            store_brief(db, symbol, kind)
            made += 1
            _LAST_FAILURE.clear()
        except Exception as exc:
            db.rollback()
            _LAST_FAILURE.update({
                "symbol": symbol, "kind": kind,
                "error": f"{type(exc).__name__}: {exc}"[:300],
                "at": now.isoformat()})
            logging.getLogger("brotherbot.brief").exception(
                "brief generation failed for %s (%s)", symbol, kind)
    return made

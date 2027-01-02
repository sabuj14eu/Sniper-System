"""🧪 ASSET READING (v5.325, rule `asset-reading-v1`) — the quick view's four more boxes, ONE reading per asset,
and the test record that says whether that reading is worth anything.

Shyam, 2 Jan 2027, about the ten EVIDENCE pages: "signalmash did not understand this record for trade", and then:
"all come to Quick view — six boxes to maybe 10 box and signalmash should understand trade with this so maybe you
can make another test engine". He left the way to this window ("you think what way better"). The way taken is the
second of the four in docs/HANDOFF_2027-01-02_WINDOW.md: ONE READING, display only, scored before anyone trusts it.

WHAT THE READING IS. A number from -2 to +2 per asset, made by two printed rules and nothing else:
  - the MACRO witness: the macro engine's own word for the asset (SUPPORTIVE +1, HEADWIND -1, BALANCED 0). For a
    dollar pair it is the DOLLAR's word turned to the pair's side, and it says "dollar leg only": the other
    currency's economy is not stored here. An engine word that is PRELIMINARY, or not computed, is no witness.
  - the PRICE witness: the daily structure of closed bars (UP +1, DOWN -1, NO CLEAR TREND 0). A stale, short or
    doubled series is no witness.
  The score is the sum. +2 or -2 needs BOTH witnesses on one side; one witness alone gives 1; the two against each
  other give 0 and the word CONFLICT. No witness at all is UNKNOWN, which is not 0.

WHAT NEVER MOVES THE SCORE. Positioning (COT), market pressure, the news feed and the calendar are printed beside
the reading as CONTEXT with their own time. Their own modules say why: positioning is not a direction, a headline
is never a direction, a pressure word is not a forecast. They can add a caution line. They cannot add a point.

THE TEST RECORD. Once per CLOSED daily bar the reading of every asset is written down (`asset_readings`) with the
bar's close, and scored later by two horizons fixed here, before any row existed: the NEXT closed daily bar and the
FIFTH. A move smaller than a quarter of the bar's own 14-bar ATR is FLAT and counts for nobody. The scoreboard puts
the hit rate beside what COINCIDENCE would have given on the same bars (how often that asset simply went that way),
because an asset that rose on most days makes every bullish reading look clever. Under 20 scored calls is UNPROVEN.

WHAT THIS IS NOT. Not a signal, not a filter, not a gate, not a strategy. The plan (`planner.build_plan`), the
Trading Terminal, the lanes and every executor do not read it, and a test fails when one does. No LLM. The weights
behind the macro witness are the engine's printed defaults, never claimed validated: the record below is the only
thing that may ever say they are worth something, and until it does the reading is a hypothesis.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.services.market_time import aware, closed_only

log = logging.getLogger("brotherbot.asset_reading")

RULE = "asset-reading-v1"
UNKNOWN = "UNKNOWN"
HORIZONS = (1, 5)             # closed daily bars after the reading's own bar; fixed before the first row
FLAT_ATR = 0.25               # a move under a quarter of the bar's ATR is FLAT: nobody's hit, nobody's miss
GRACE_MIN = 30                # a daily bar is read this long after it closed, so its last push has arrived
LATE_H = 3                    # a reading written later than this after the close saw part of the next bar: not counted
MIN_BARS = 15                 # the ATR's own floor (14 true ranges need 15 bars)
ENGINE_MAX_AGE_S = 3600       # the engine's snapshot is re-made every ten minutes; an hour old is STALE, not a witness
EVERY_S = 600                 # the sweeper runs each minute; this job looks at most every ten
BELIEVE_N, JUDGE_N = 20, 100  # Evidence Law: under 20 is luck, about 100 to judge
HIT, MISS, FLAT, NO_CALL = "HIT", "MISS", "FLAT", "NO CALL"

# name on the page · stored daily series · the macro engine's asset · sign of the dollar leg · one-sided?
ASSETS = (
    {"asset": "USD", "label": "US dollar (DXY)", "symbol": "DXY", "engine": "USD", "leg": 1, "one_sided": False},
    {"asset": "EURUSD", "label": "Euro (EURUSD)", "symbol": "EURUSD", "engine": "USD", "leg": -1, "one_sided": True},
    {"asset": "GBPUSD", "label": "Pound (GBPUSD)", "symbol": "GBPUSD", "engine": "USD", "leg": -1, "one_sided": True},
    {"asset": "USDJPY", "label": "Yen (USDJPY)", "symbol": "USDJPY", "engine": "USD", "leg": 1, "one_sided": True},
    {"asset": "GOLD", "label": "Gold", "symbol": "GOLD", "engine": "GOLD", "leg": 1, "one_sided": False},
    {"asset": "SILVER", "label": "Silver", "symbol": "SILVER", "engine": "SILVER", "leg": 1, "one_sided": False},
    {"asset": "OIL", "label": "Oil", "symbol": "OIL", "engine": None, "leg": 0, "one_sided": False},
    {"asset": "US100", "label": "US100", "symbol": "US100", "engine": "US100", "leg": 1, "one_sided": False},
    {"asset": "US500", "label": "US500", "symbol": "US500", "engine": None, "leg": 0, "one_sided": False},
    {"asset": "BTC", "label": "Bitcoin", "symbol": "BTC", "engine": None, "leg": 0, "one_sided": False},
    {"asset": "ETH", "label": "Ethereum", "symbol": "ETH", "engine": None, "leg": 0, "one_sided": False},
)
COT_ASSETS = ("GOLD", "SILVER", "BTC", "ETH")

SCALE = ("+2 both witnesses bullish · +1 one witness bullish · 0 no lean, or the two against each other (CONFLICT) · "
         "-1 one witness bearish · -2 both witnesses bearish · UNKNOWN no witness measured (never 0)")
AUTHORITY = ("a reading made by two printed rules and written down to be tested — a hypothesis, not a signal. Display "
             "only: no plan, gate, lane, engine or order reads it, and nothing here can send one")

# Shyam's list of 2 Jan 2027, by name: what stands behind each area here, or that nothing does. Nothing is invented
# for an area with no source: it is listed so that its absence is seen.
COVERAGE = (
    ("Consumer health", "MEASURED", "box 1 — the scorecard's released figures"),
    ("Labor market", "MEASURED", "box 2 — the scorecard's released figures"),
    ("Inflation", "MEASURED", "box 3 — the scorecard's released figures"),
    ("Housing", "MEASURED", "box 4 — the scorecard's released figures"),
    ("Manufacturing and services", "MEASURED", "box 5 — the scorecard's released figures"),
    ("Federal Reserve and monetary policy", "PARTLY", "the macro engine's policy and financial-conditions components; "
                                                      "no rate-expectation (futures) source is wired"),
    ("Geopolitical risks and military conflicts", "PARTLY", "box 6 — the news feed's headlines; direction UNKNOWN on "
                                                            "every event; not deduplicated, not marked confirmed"),
    ("Oil and energy markets", "PARTLY", "oil's daily bars (price witness) and the pressure box; no supply or "
                                         "inventory source is wired"),
    ("Treasury yields and real interest rates", "PARTLY", "inside the macro engine's financial conditions; not a box"),
    ("Dollar liquidity and DXY", "PARTLY", "DXY's daily bars and the engine's dollar word; no liquidity series"),
    ("Global central banks", "NO SOURCE", "only US data is stored: every dollar pair reads 'dollar leg only'"),
    ("Gold and Silver ETF flows", "NO SOURCE", "no free official machine-readable source is wired"),
    ("Bitcoin and Ethereum ETF flows", "NO SOURCE", "no free official machine-readable source is wired"),
    ("Crypto liquidations and derivatives", "NO SOURCE", "the crypto terminal's page reads funding and open interest "
                                                         "in the browser; nothing is stored, so nothing can be scored"),
    ("Institutional positioning and COT", "MEASURED", "box 7 — CFTC weekly reports for gold, silver, BTC, ETH; data, "
                                                      "never a direction"),
    ("Equity market sentiment and volatility", "PARTLY", "box 8 — the pressure words (VIX and credit among them)"),
    ("Trade policies, tariffs and sanctions", "PARTLY", "only as headlines in the news feed; no structured source"),
)


# ── the two witnesses and their sum (pure) ────────────────────────────────────────────────────
def macro_witness(spec: dict, engine: dict | None) -> dict:
    """The macro engine's word for the asset, turned to the asset's side. None = no witness, with the reason."""
    base = {"value": None, "word": UNKNOWN, "why": "", "one_sided": bool(spec.get("one_sided")), "source": "",
            "completeness": None, "snap_age_s": None}
    name = spec.get("engine")
    if not name:
        return {**base, "word": "NOT MEASURED",
                "why": "the macro engine prints no weights for this asset, and none is invented"}
    if not engine or not engine.get("snap_ready", True) or not isinstance(engine.get("assets"), dict):
        return {**base, "why": "the macro engine has no computed reading right now"}
    age = engine.get("snap_age_s")
    if isinstance(age, (int, float)) and age > ENGINE_MAX_AGE_S:
        return {**base, "word": "STALE", "snap_age_s": age,
                "why": (f"the macro engine's reading is {age / 60:.0f} min old (limit {ENGINE_MAX_AGE_S // 60} min): "
                        "a stale word is not a witness")}
    a = engine["assets"].get(name) or {}
    word = a.get("word") or UNKNOWN
    base.update({"source": f"macro engine, {name}", "completeness": a.get("completeness"),
                 "snap_age_s": engine.get("snap_age_s")})
    if word == UNKNOWN or a.get("score") is None:
        return {**base, "why": a.get("why") or "the engine has no component for this asset"}
    if a.get("preliminary"):
        return {**base, "word": f"{word} · PRELIMINARY",
                "why": "the engine's reading stands on too few components: shown on its page, not a witness here"}
    sign = {"SUPPORTIVE": 1, "HEADWIND": -1, "BALANCED": 0}.get(word)
    if sign is None:
        return {**base, "why": f"the engine word {word!r} is not one this rule knows"}
    value = sign * int(spec.get("leg") or 1)
    why = f"{name} reads {word} ({a.get('score'):+.0f} of 100)"
    if spec.get("one_sided"):
        why += (" — the DOLLAR leg only, turned to this pair's side; the other currency's economy is not stored")
    # on a dollar pair the word is the DOLLAR's: it is printed with its owner, so an arrow up beside it is not read
    # as "the pair's own economy is a headwind"
    return {**base, "value": value, "word": f"USD {word}" if spec.get("one_sided") else word, "why": why}


def price_witness(read: dict | None) -> dict:
    """The daily structure of closed bars. None = no witness, with the reason the read model gives."""
    base = {"value": None, "word": UNKNOWN, "why": "", "bar_day": None, "bar_ts": None, "close": None,
            "bar_age_days": None}
    if not read:
        return {**base, "why": "no daily read"}
    base.update({"bar_day": read.get("bar_day"), "bar_ts": read.get("bar_ts"), "close": read.get("close"),
                 "bar_age_days": read.get("bar_age_days")})
    state = read.get("state")
    value = {"UP": 1, "DOWN": -1, "NO CLEAR TREND": 0}.get(state)
    if value is None:
        return {**base, "why": read.get("series_fault") or read.get("reason") or "no daily structure could be read"}
    return {**base, "value": value, "word": state,
            "why": {1: "higher highs and higher lows on closed daily bars",
                    -1: "lower highs and lower lows on closed daily bars",
                    0: "the last daily swings disagree — measured, and not a direction"}[value]}


def combine(m: int | None, t: int | None) -> dict:
    """The score and its word. Pure: two numbers in, one reading out."""
    if m is None and t is None:
        return {"score": None, "word": UNKNOWN, "tone": "unknown", "witnesses": 0,
                "text": "no witness is measured — UNKNOWN, which is not 0"}
    n = (m is not None) + (t is not None)
    if m is not None and t is not None and m * t < 0:
        side = "macro bullish, price bearish" if m > 0 else "macro bearish, price bullish"
        return {"score": 0, "word": "CONFLICT", "tone": "warn", "witnesses": 2,
                "text": f"the two witnesses are against each other ({side}) — no lean"}
    score = (m or 0) + (t or 0)
    if score == 0:
        return {"score": 0, "word": "NO LEAN", "tone": "flat", "witnesses": n,
                "text": "no witness leans" if n == 2 else "the one witness measured does not lean"}
    side = "BULLISH" if score > 0 else "BEARISH"
    who = "both witnesses" if abs(score) == 2 else ("macro only" if (m or 0) != 0 else "price only")
    return {"score": score, "word": f"{side} · {who}", "tone": "bull" if score > 0 else "bear", "witnesses": n,
            "text": (f"macro and price agree: {side.lower()}" if abs(score) == 2 else
                     f"one witness leans {side.lower()} ({who}); the other "
                     + ("does not lean" if n == 2 else "is not measured"))}


def score_text(score: int | None) -> str:
    return UNKNOWN if score is None else ("0" if score == 0 else f"{score:+d}")


# ── context: printed beside the reading, never a point of it ──────────────────────────────────
def _cot_context(db: Session, now: datetime) -> dict:
    """{instrument: {state, text, caution}} from the stored CFTC rows. A band is a position, never a direction."""
    from app.services.cot import board as cot_board

    out = {}
    for inst in cot_board(db, "", now)["instruments"]:
        q, fr = inst["quick"], inst["freshness"]
        bands = q.get("bands") or {}
        if not inst["rows"]:
            out[inst["instrument"]] = {"state": UNKNOWN, "text": "no report stored", "caution": "", "age_days": None}
            continue
        band = bands.get("context", UNKNOWN)
        text = f"{bands.get('position', UNKNOWN)} · {bands.get('trend', UNKNOWN)} · {band}"
        stretched = fr["state"] == "FRESH" and band in ("EXTREME HIGH", "EXTREME LOW")
        out[inst["instrument"]] = {
            "state": fr["state"], "text": text, "age_days": fr["age_days"],
            "caution": (f"positioning is at an extreme of its own record ({band}) — a fact about positions, "
                        "not a direction") if stretched else ""}
    return out


def _pressure_context(db: Session, symbols: list[str]) -> tuple[dict, list[dict]]:
    """({symbol: its pressure word}, the six modules) from the pressure page's own answer (its cache)."""
    from app.services import stress_monitor as sm

    body = sm.answer(db, symbols)
    per = {}
    for a in body.get("assets") or []:
        word = a.get("word") or UNKNOWN
        per[a["asked"]] = {"state": word, "text": a.get("display") or word, "as_of": a.get("as_of"),
                           "caution": (f"market pressure reads {word} for this market — a description of today "
                                       "against its own record, not a forecast") if word in ("ELEVATED", "CRITICAL")
                           else ""}
    slim = [{"module": m.get("module"), "label": m.get("label"), "word": m.get("word"), "display": m.get("display")}
            for m in body.get("modules") or []]
    return per, slim


def _calendar_context(db: Session, now: datetime) -> dict:
    from app.services.macro_engine import event_risk

    r = event_risk(db, now)
    events = r.get("events") or []
    return {"state": UNKNOWN if r.get("state") == UNKNOWN else ("RELEASE AHEAD" if events else "NONE KNOWN"),
            "text": r.get("state") or UNKNOWN, "hours": r.get("hours"),
            "caution": (f"{len(events)} high-impact USD release(s) inside {r.get('hours')} h "
                        f"({events[0]['title']} first) — a release can overturn this reading") if events else
                       ("the calendar has not posted inside a day — releases ahead are UNKNOWN, not absent"
                        if r.get("state") == UNKNOWN else "")}


def _news_context(news: dict | None) -> dict:
    feed = (news or {}).get("feed") or {}
    cur = ((news or {}).get("counts") or {}).get("current", 0)
    if news is None or feed.get("state") != "LIVE":
        return {"state": UNKNOWN, "text": "the news feed is not answering", "caution":
                "the news feed is not answering — silence is not calm"}
    return {"state": "ACTIVE" if cur else "QUIET", "text": f"{cur} current event(s)",
            "caution": (f"{cur} current news event(s); market direction UNKNOWN on every one") if cur else ""}


def _safe(what: str, build, fallback, db=None):
    """A context area that faults is UNKNOWN with its reason, and the reading still stands on its witnesses.

    5.327: the session is rolled back when `db` is given. On Postgres a statement that fails leaves the whole
    transaction refused; without the rollback ONE broken source took every later source of the same request
    down with it (known and written down in 5.325, fixed here)."""
    try:
        return build(), ""
    except Exception as exc:                        # noqa: BLE001 — said on the page, never drawn as calm
        log.exception("asset reading: %s unavailable", what)
        if db is not None:
            try:
                db.rollback()
            except Exception:                       # noqa: BLE001 — the reason below is still said
                log.exception("asset reading: rollback after %s failed", what)
        return fallback, f"{what} unavailable ({type(exc).__name__}: {str(exc)[:100]})"


# ── the reading of every asset ────────────────────────────────────────────────────────────────
def readings(db: Session, now: datetime, engine: dict | None = None, news: dict | None = None,
             with_record: bool = True) -> dict:
    """One row per asset: score, the two witnesses, the context, the cautions, and what the test record says."""
    from app.services.market_scenarios import daily_read

    now = aware(now)
    faults = []
    if engine is None:
        def _engine():
            from app.services.macro_engine_snapshot import engine_context

            return engine_context(db)
        engine, f = _safe("macro engine", _engine, None, db)
        faults += [f] if f else []
    cot, f = _safe("positioning", lambda: _cot_context(db, now), {}, db)
    faults += [f] if f else []
    (pressure, modules), f = _safe("market pressure", lambda: _pressure_context(db, [s["symbol"] for s in ASSETS]),
                                   ({}, []), db)
    faults += [f] if f else []
    cal, f = _safe("calendar", lambda: _calendar_context(db, now),
                   {"state": UNKNOWN, "text": UNKNOWN, "caution": "the calendar could not be read", "hours": None}, db)
    faults += [f] if f else []
    if news is None:
        def _news():
            from app.services.news_facts import board as news_board

            return news_board(db, "", now)
        news, f = _safe("news feed", _news, None, db)
        faults += [f] if f else []
    nw = _news_context(news)
    record = summary(db) if with_record else {}
    rows = []
    for spec in ASSETS:
        read, f = _safe(f"daily bars of {spec['symbol']}", lambda s=spec: daily_read(db, s["symbol"], now), None, db)
        faults += [f] if f else []
        m, t = macro_witness(spec, engine), price_witness(read)
        c = combine(m["value"], t["value"])
        pos = cot.get(spec["asset"]) if spec["asset"] in COT_ASSETS else None
        prs = pressure.get(spec["symbol"])
        context = [
            {"area": "Positioning (COT)", **(pos or {"state": "NOT TRACKED", "text": "no CFTC contract is tracked "
                                                     "for this asset", "caution": ""})},
            {"area": "Market pressure", **(prs or {"state": UNKNOWN, "text": "no pressure word could be read",
                                                   "caution": ""})},
            {"area": "News", **nw},
            {"area": "Calendar", **cal},
        ]
        measured = sum(1 for x in context if x["state"] not in (UNKNOWN, "NOT TRACKED", "STALE"))
        rows.append({
            "asset": spec["asset"], "label": spec["label"], "symbol": spec["symbol"],
            "score": c["score"], "score_text": score_text(c["score"]), "word": c["word"], "tone": c["tone"],
            "text": c["text"], "macro": m, "price": t, "context": context,
            # the asset's OWN cautions; news and calendar are the same for every asset and are said once (`shared`)
            "cautions": [x["caution"] for x in context[:2] if x.get("caution")],
            "evidence": f"{c['witnesses']} of 2 witnesses · {measured} of {len(context)} context areas measured",
            "record": record.get(spec["asset"]),
        })
    return {"rule": RULE, "as_of": now, "rows": rows, "scale": SCALE, "authority": AUTHORITY,
            "horizons": list(HORIZONS), "flat_atr": FLAT_ATR, "believe_n": BELIEVE_N, "judge_n": JUDGE_N,
            "coverage": [{"area": a, "state": s, "what": w} for a, s, w in COVERAGE],
            "no_source": sum(1 for _, s, _ in COVERAGE if s == "NO SOURCE"),
            "modules": modules, "cot": cot, "faults": faults, "fault": "",
            "shared": [{"area": "News", **nw}, {"area": "Calendar", **cal}],
            "selection": (f"{len(ASSETS)} assets × {len(HORIZONS)} horizons = {len(ASSETS) * len(HORIZONS)} cells are "
                          "looked at: the best of them will look good by chance alone. Four of the assets share the "
                          "dollar's macro witness, so their rows are not independent of each other."),
            "how_to_read": ("the NUMBER is how many witnesses lean which way, not how sure anyone is. How much the "
                            "reading is worth is the TESTED column, and only that: hits beside what coincidence "
                            f"would have given on the same bars. Under {BELIEVE_N} scored calls is UNPROVEN.")}


# ── the four more boxes of the quick view ─────────────────────────────────────────────────────
def boxes(db: Session, r: dict) -> list[dict]:
    """Positioning, market pressure, price structure, and what has been tested — in the six boxes' shape."""
    rows = r["rows"]
    out = []
    # 7 — positioning
    cot = r.get("cot") or {}
    fresh = [k for k, v in cot.items() if v["state"] == "FRESH"]
    out.append({
        "key": "positioning", "label": "Positioning (COT)", "href": "/external",
        "word": "DATA" if fresh else ("STALE" if any(v["state"] == "STALE" for v in cot.values()) else UNKNOWN),
        "tone": "flat" if fresh else "unknown",
        "text": ("How many contracts the speculative class holds, and where that sits in its own record. A position "
                 "is never a direction here." if cot else "No CFTC report could be read — UNKNOWN."),
        "coverage": f"{len(fresh)} of {len(COT_ASSETS)} contracts with a fresh weekly report",
        "lines": [f"{k}: {v['text']}" + ("" if v["state"] == "FRESH" else f" ({v['state']})") for k, v in cot.items()],
        "note": "gives no point to any reading"})
    # 8 — market pressure
    mods = r.get("modules") or []
    rank = {"NORMAL": 0, "ELEVATED": 1, "CRITICAL": 2}
    measured = [m for m in mods if m.get("word") in rank]
    worst = max(measured, key=lambda m: rank[m["word"]]) if measured else None
    out.append({
        "key": "pressure", "label": "Market pressure", "href": "/stress",
        "word": worst["word"] if worst else UNKNOWN,
        "tone": ("warn" if worst and worst["word"] != "NORMAL" else "flat") if worst else "unknown",
        "text": ("The worst word among the six market modules, each ranked against its own record. A description "
                 "of today, not a forecast." if worst else
                 "No module is measured — UNKNOWN, never Normal."),
        "coverage": f"{len(measured)} of {len(mods)} modules measured" if mods else "0 modules read",
        "lines": [f"{m.get('label') or m.get('module')}: {m.get('display') or m.get('word')}" for m in mods],
        "note": "gives no point to any reading"})
    # 9 — price structure
    ups = [x["asset"] for x in rows if x["price"]["value"] == 1]
    downs = [x["asset"] for x in rows if x["price"]["value"] == -1]
    none = [x["asset"] for x in rows if x["price"]["value"] == 0]
    blind = [x["asset"] for x in rows if x["price"]["value"] is None]
    seen = len(rows) - len(blind)
    out.append({
        "key": "structure", "label": "Price structure (daily)", "href": "/market-outlook",
        "word": "MEASURED" if seen else UNKNOWN, "tone": "flat" if seen else "unknown",
        "text": "Where closed daily bars have been heading: swing highs and lows, measured. \"Has been\", not \"will be\".",
        "coverage": f"{seen} of {len(rows)} assets with a clean, fresh daily series",
        "lines": [s for s in (f"UP so far: {', '.join(ups)}" if ups else "",
                              f"DOWN so far: {', '.join(downs)}" if downs else "",
                              f"no clear trend: {', '.join(none)}" if none else "",
                              f"UNKNOWN: {', '.join(blind)}" if blind else "") if s],
        "note": "the PRICE witness of each reading"})
    # 10 — what has been tested
    out.append(_tested_box(db, rows))
    return out


def _tested_box(db: Session, rows: list[dict]) -> dict:
    lines, best = [], 0
    calls = sum(((x.get("record") or {}).get("h1") or {}).get("n", 0) for x in rows)
    written = sum((x.get("record") or {}).get("rows", 0) for x in rows)
    lines.append(f"this reading: {written} row(s) written, {calls} scored call(s) at the next daily bar")
    best = max(best, max((((x.get("record") or {}).get("h1") or {}).get("n", 0) for x in rows), default=0))
    try:
        from app.services.macro_engine import track_record

        tr = track_record(db)
        lines.append("macro engine, 7 days: " + " · ".join(
            f"{a} n={v['n']}" + (f" ({v['misjudged']} not counted)" if v.get("misjudged") else "")
            for a, v in tr.items()))
        best = max(best, max((v["n"] for v in tr.values()), default=0))
    except Exception as exc:                        # noqa: BLE001
        lines.append(f"macro engine record unavailable ({type(exc).__name__})")
    try:
        from app.services.macro_scorecard import accuracy

        acc = accuracy(db)
        lines.append(f"the dollar call, 7 days: n={acc['n']}, {acc['hits']} hit(s)")
        best = max(best, acc["n"])
    except Exception as exc:                        # noqa: BLE001
        lines.append(f"dollar call record unavailable ({type(exc).__name__})")
    word = "UNPROVEN" if best < BELIEVE_N else ("PRELIMINARY" if best < JUDGE_N else "ENOUGH TO JUDGE")
    return {"key": "tested", "label": "What has been tested", "href": "#reading",
            "word": word, "tone": "unknown" if best < BELIEVE_N else "flat",
            "text": (f"No record here has {BELIEVE_N} scored calls yet: every direction word on this page is a "
                     "hypothesis." if best < BELIEVE_N else
                     f"The largest record has {best} scored calls — about {JUDGE_N} are needed to judge. Read each "
                     "row's own verdict below." if best < JUDGE_N else
                     f"The largest record has {best} scored calls: enough to judge THAT record, and a long record "
                     "is not a good one. Read each row's own verdict below."),
            "coverage": f"largest record: {best} scored call(s)",
            "lines": lines + ["Call Ledger and Turning Point keep their own records on their own pages"],
            "note": "the only column that says what a reading is worth"}


# ── the record: write once per closed daily bar, score by the next bar and the fifth ──────────
def _closed_daily(db: Session, symbol: str, now: datetime, limit: int = 40):
    """Closed daily bars, oldest first, each closed at least GRACE_MIN ago; the named instrument's bars only."""
    from app.models.trading import Candle
    from app.services.series_identity import split

    rows = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == "1d")
            .order_by(Candle.ts.desc()).limit(limit + 2).all())
    rows = closed_only(list(reversed(rows)), "1d", now - timedelta(minutes=GRACE_MIN))
    return split(symbol, rows)["kept"]


def outcome_of(score: int | None, move_pct: float, atr_pct: float) -> str:
    """Pure. FLAT first: a move inside the band belongs to nobody, call or no call."""
    if abs(move_pct) < FLAT_ATR * atr_pct:
        return FLAT
    if not score:
        return NO_CALL
    return HIT if (move_pct > 0) == (score > 0) else MISS


def _plain(v):
    if isinstance(v, datetime):
        return aware(v).isoformat()
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    return v if isinstance(v, (str, int, float, bool)) or v is None else str(v)


def record_due(db: Session, now: datetime | None = None, engine: dict | None = None, news: dict | None = None) -> dict:
    """Write the reading of every asset whose newest closed daily bar has no row yet. One row per bar, ever."""
    from app.models.trading import AssetReading
    from app.services.scanner import atr as _atr
    from app.version import VERSION

    now = aware(now) if now else datetime.now(timezone.utc)
    due, skipped = [], {}
    for spec in ASSETS:
        bars = _closed_daily(db, spec["symbol"], now)
        if len(bars) < MIN_BARS:
            skipped[spec["asset"]] = f"{len(bars)} closed daily bars stored, {MIN_BARS} needed"
            continue
        last = bars[-1]
        a = _atr(bars)
        if not a or not last.close or last.close <= 0:
            skipped[spec["asset"]] = "no ATR or no close on the newest closed daily bar"
            continue
        exists = (db.query(AssetReading.id).filter(AssetReading.rule == RULE, AssetReading.asset == spec["asset"],
                                                   AssetReading.bar_ts == last.ts).first())
        if exists:
            continue
        due.append((spec, last, a))
    if not due:
        return {"written": 0, "skipped": skipped}
    by = {x["asset"]: x for x in readings(db, now, engine=engine, news=news, with_record=False)["rows"]}
    written = 0
    for spec, last, a in due:
        x = by[spec["asset"]]
        closed_at = aware(last.ts) + timedelta(days=1)
        # the price witness must have read the SAME bar this row is scored from, or it is not this bar's reading
        seen = x["price"]["bar_ts"]
        if seen is not None and aware(seen) != aware(last.ts):
            skipped[spec["asset"]] = "the daily read and the record see different newest bars"
            continue
        db.add(AssetReading(
            rule=RULE, asset=spec["asset"], symbol=spec["symbol"], bar_ts=last.ts, made_at=now,
            late=(now - closed_at) > timedelta(hours=LATE_H),
            score=x["score"], word=x["word"][:64], macro=x["macro"]["value"], price=x["price"]["value"],
            inputs=_plain({"model_version": f"{RULE}@{VERSION}", "macro": x["macro"], "price": x["price"],
                           "context": x["context"], "bar_closed_at": closed_at,
                           "scoring_rule": (f"scored at the close of closed daily bar 1 and bar 5 after this one; "
                                            f"FLAT inside {FLAT_ATR} × this bar's ATR; HIT when the move is on the "
                                            "score's side; a score of 0 or UNKNOWN makes no call")}),
            ref_close=float(last.close), atr_pct=round(a / float(last.close) * 100, 4)))
        written += 1
    if written:
        db.commit()
    return {"written": written, "skipped": skipped}


def score_due(db: Session, now: datetime | None = None) -> int:
    """Fill each outcome ONCE, from closed daily bars that opened after the row's own bar."""
    from app.models.trading import AssetReading, Candle
    from app.services.series_identity import split

    now = aware(now) if now else datetime.now(timezone.utc)
    pend = (db.query(AssetReading).filter(AssetReading.rule == RULE, AssetReading.h5_outcome.is_(None))
            .order_by(AssetReading.bar_ts.asc()).limit(2000).all())
    filled = 0
    for row in pend:
        later = (db.query(Candle).filter(Candle.symbol == row.symbol, Candle.tf == "1d", Candle.ts > row.bar_ts)
                 .order_by(Candle.ts.asc()).limit(max(HORIZONS) + 3).all())
        later = split(row.symbol, closed_only(later, "1d", now - timedelta(minutes=GRACE_MIN)))["kept"]
        for h, prefix in zip(HORIZONS, ("h1", "h5")):
            if getattr(row, f"{prefix}_outcome") is not None or len(later) < h:
                continue
            bar = later[h - 1]
            move = (float(bar.close) - row.ref_close) / row.ref_close * 100
            setattr(row, f"{prefix}_bar_ts", bar.ts)
            setattr(row, f"{prefix}_close", float(bar.close))
            setattr(row, f"{prefix}_move_pct", round(move, 4))
            setattr(row, f"{prefix}_outcome", outcome_of(row.score, move, row.atr_pct))
            row.scored_at = now
            filled += 1
    if filled:
        db.commit()
    return filled


# ── the scoreboard (pure over plain rows) ─────────────────────────────────────────────────────
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    if n <= 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    w = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return round(max(0.0, c - w) * 100, 1), round(min(1.0, c + w) * 100, 1)


def judge(rows: list[dict], prefix: str) -> dict:
    """One asset, one horizon. `rows`: bar_ts, late, score, <prefix>_outcome, <prefix>_move_pct, <prefix>_bar_ts.

    COINCIDENCE: among this asset's own scored bars that moved (FLAT left out), the share that went up is `p_up`.
    A reading that knew nothing and was bullish as often as this one would have hit `p_up` of its bullish calls and
    `1 - p_up` of its bearish ones. That expected count stands beside the hits.
    """
    usable = sorted((r for r in rows if not r["late"] and r.get(f"{prefix}_outcome")), key=lambda r: r["bar_ts"])
    if prefix == "h5":                                # overlapping five-bar windows are one observation, not five
        kept, free_from = [], None
        for r in usable:
            if free_from is None or r["bar_ts"] >= free_from:
                kept.append(r)
                free_from = r[f"{prefix}_bar_ts"]
        usable = kept
    moved = [r for r in usable if r[f"{prefix}_outcome"] != FLAT]
    ups = sum(1 for r in moved if r[f"{prefix}_move_pct"] > 0)
    p_up = ups / len(moved) if moved else None
    calls = [r for r in moved if r[f"{prefix}_outcome"] in (HIT, MISS)]
    n = len(calls)
    hits = sum(1 for r in calls if r[f"{prefix}_outcome"] == HIT)
    expected = sum((p_up if r["score"] > 0 else 1 - p_up) for r in calls) if n else 0.0
    base_pct = round(expected / n * 100, 1) if n else None
    ci = wilson(hits, n)

    def cell(pick) -> dict:
        xs = [r for r in calls if pick(r)]
        return {"n": len(xs), "hits": sum(1 for r in xs if r[f"{prefix}_outcome"] == HIT)}

    if n == 0:
        verdict = "NO RECORD"
    elif n < BELIEVE_N:
        verdict = f"UNPROVEN — n={n}, under {BELIEVE_N} is luck"
    else:
        tail = "" if n >= JUDGE_N else f" (preliminary: about {JUDGE_N} to judge)"
        if ci[0] > base_pct:
            verdict = "ABOVE COINCIDENCE" + tail
        elif ci[1] < base_pct:
            verdict = "BELOW COINCIDENCE" + tail
        else:
            verdict = "CANNOT SEPARATE from coincidence" + tail
    return {"n": n, "hits": hits, "hit_pct": round(hits / n * 100, 1) if n else None, "wilson": ci,
            "coincidence_hits": round(expected, 1) if n else None, "coincidence_pct": base_pct,
            "bars_moved": len(moved), "bars_up": ups,
            "flat": sum(1 for r in usable if r[f"{prefix}_outcome"] == FLAT),
            "no_call": sum(1 for r in usable if r[f"{prefix}_outcome"] == NO_CALL),
            "verdict": verdict,
            # a split sample is a smaller sample: n is printed in every cell, and no cell gets a verdict of its own
            "cells": {"bullish": cell(lambda r: r["score"] > 0), "bearish": cell(lambda r: r["score"] < 0),
                      "both witnesses": cell(lambda r: abs(r["score"]) == 2),
                      "one witness": cell(lambda r: abs(r["score"]) == 1)}}


def summary(db: Session) -> dict:
    """{asset: {rows, late, pending, newest, h1: judge, h5: judge}} from every stored row of this rule."""
    from app.models.trading import AssetReading

    out: dict = {}
    per: dict[str, list[dict]] = {}
    for r in (db.query(AssetReading).filter(AssetReading.rule == RULE)
              .order_by(AssetReading.bar_ts.desc()).limit(6000).all()):
        per.setdefault(r.asset, []).append({
            "bar_ts": aware(r.bar_ts), "late": bool(r.late), "score": r.score, "made_at": r.made_at,
            "h1_outcome": r.h1_outcome, "h1_move_pct": r.h1_move_pct, "h1_bar_ts": aware(r.h1_bar_ts) if r.h1_bar_ts else None,
            "h5_outcome": r.h5_outcome, "h5_move_pct": r.h5_move_pct, "h5_bar_ts": aware(r.h5_bar_ts) if r.h5_bar_ts else None})
    for asset, rows in per.items():
        out[asset] = {"rows": len(rows), "late": sum(1 for r in rows if r["late"]),
                      "pending": sum(1 for r in rows if not r["h1_outcome"]),
                      "newest": rows[0]["bar_ts"], "newest_score": rows[0]["score"],
                      "h1": judge(rows, "h1"), "h5": judge(rows, "h5")}
    return out


# ── the sweeper's door ────────────────────────────────────────────────────────────────────────
_last_run = {"at": -1e12}


def maybe_run(db: Session, now: datetime | None = None, force: bool = False) -> dict | None:
    """At most every EVERY_S: score what is due, then write what is due. Its own try/rollback."""
    if not force and time.monotonic() - _last_run["at"] < EVERY_S:
        return None
    _last_run["at"] = time.monotonic()
    try:
        scored = score_due(db, now)
        rec = record_due(db, now)
        return {"scored": scored, "written": rec["written"], "skipped": rec["skipped"]}
    except Exception:
        db.rollback()
        log.exception("asset reading: the record pass failed")
        return {"scored": 0, "written": 0, "skipped": {}, "fault": True}

"""📰 News Scenario Planner — final architecture (v2.9).

Three assets only: GOLD (XAUUSD), SILVER (XAGUSD), US100. Conditional,
deterministic, freshness-gated, built on the unified DecisionSnapshot.

TWO INDEPENDENT DIMENSIONS, never conflated:
  ECONOMIC RESULT   🔥 HOT / ➖ IN-LINE / 💤 SOFT / UNKNOWN
                    (actual vs expected, deterministic parser; missing
                    data stays UNKNOWN — never a fake classification)
  MARKET REACTION   🟢 UPSIDE / 🔴 DOWNSIDE / 🟡 RANGE-NO ACCEPTANCE
                    (observed from candles; a HOT print does NOT imply a
                    direction — the system records what actually happened)

Confirmation: the first 2 CLOSED 15m bars after release, close-beyond
only — an intrabar wick can never confirm. bar_1/bar_2 results and the
confirmation status are recorded. Failed acceptance ⇒ INVALIDATED.

Flow (locked): NEWS EVENT → ECONOMIC RESULT → MARKET REACTION → FROZEN
SCENARIO → 2-closed-bar CONFIRMATION → PLANNER VALIDATION → READY/WAIT/
NO TRADE → human executes in MT5. This layer plans and records; it never
creates an order, never bypasses the Planner, and every number is a
stored structural level or fixed ATR arithmetic frozen pre-event.
"""
from __future__ import annotations

import re
from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import Candle, EconomicEvent, NewsScenario
from app.models.user import utcnow
from app.services.market_time import aware, closed_only
from app.services.precision import px_round

NEWS_ASSETS = ("GOLD", "SILVER", "US100")   # locked: do not expand without evidence
RECORD_WINDOW_H = 8
REACTION_BARS = 8          # magnitude window: 8×15m = 2h
CONFIRM_BARS = 2           # confirmation: first 2 CLOSED bars, close-beyond only
HOT_ATR = 1.5              # reaction magnitude threshold (context metric)
SOFT_ATR = 0.5
EXT_ATR = 1.5              # extension target = trigger ± 1.5 ATR
SURPRISE_REL = 0.15        # |actual-expected| ≥ 15% of |expected| = material
SURPRISE_ABS = 0.05        # fallback when expected == 0


# ------------------------------------------------ economic result dimension

def _parse_num(s) -> float | None:
    """'0.3%', '-2.1K', '3,204M' → float. None when unparseable."""
    if s is None:
        return None
    m = re.match(r"^\s*(-?\d[\d,]*\.?\d*)\s*([%KMBT]?)\s*$", str(s).strip())
    if not m:
        return None
    v = float(m.group(1).replace(",", ""))
    mult = {"": 1, "%": 1, "K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}[m.group(2)]
    return v * mult


def classify_surprise(expected, actual) -> str:
    """Deterministic economic-result class. Missing/unparseable = UNKNOWN
    (never a fake classification). Signed: HOT = materially above
    expectation, SOFT = materially below, IN-LINE = close. Rule disclosed
    in every record."""
    e, a = _parse_num(expected), _parse_num(actual)
    if e is None or a is None:
        return "UNKNOWN"
    material = max(abs(e) * SURPRISE_REL, SURPRISE_ABS)
    dev = a - e
    if dev >= material:
        return "HOT"
    if dev <= -material:
        return "SOFT"
    return "IN-LINE"


# ------------------------------------------------ frozen scenario building

def build_scenarios(ds: dict) -> dict | None:
    """Deterministic conditional REACTION paths (upside/downside/range)
    from ONE DecisionSnapshot. None when data is not LIVE (Freshness Law)
    or required levels are missing. Every number: stored structural level
    or trigger ± EXT_ATR·ATR — nothing else, and an AI may rephrase these
    sentences but can never add or change a number."""
    if ds["freshness"]["candles"]["state"] != "LIVE":
        return None
    m = ds["market"]
    levels = m.get("levels") or {}
    atr, last = levels.get("atr"), levels.get("last")
    r_high, r_low = levels.get("recent_high"), levels.get("recent_low")
    if not atr or last is None or r_high is None or r_low is None:
        return None
    sym = ds["meta"]["symbol"]
    s_high, s_low = m.get("session_high"), m.get("session_low")
    upper = px_round(max(x for x in (r_high, s_high) if x is not None), sym)
    lower = px_round(min(x for x in (r_low, s_low) if x is not None), sym)
    up_ext = px_round(upper + EXT_ATR * atr, sym)
    dn_ext = px_round(lower - EXT_ATR * atr, sym)
    reference = px_round(last, sym)
    return {
        "levels_used": {
            "upper_trigger": upper, "lower_trigger": lower,
            "up_extension": up_ext, "down_extension": dn_ext,
            "reference_level": reference, "atr": atr,
            "reaction_thresholds": {"hot_atr": HOT_ATR, "soft_atr": SOFT_ATR},
            "invalidation": "a confirming close back inside the range invalidates a break",
            "source": "recent/session structural levels ± fixed ATR multiples (frozen)",
            "snapshot_fingerprint": ds.get("fingerprint"),
        },
        "upside": {
            "condition": f"{CONFIRM_BARS} closed 15m bars beyond {upper}",
            "text": (f"IF the first {CONFIRM_BARS} closed 15m bars after release CLOSE "
                     f"above {upper}, acceptance opens {up_ext} ({EXT_ATR} ATR "
                     "extension). A wick above without a close confirms nothing."),
        },
        "downside": {
            "condition": f"{CONFIRM_BARS} closed 15m bars beyond {lower}",
            "text": (f"IF the first {CONFIRM_BARS} closed 15m bars after release CLOSE "
                     f"below {lower}, acceptance opens {dn_ext} ({EXT_ATR} ATR "
                     "extension). A wick below without a close confirms nothing."),
        },
        "range": {
            "condition": "no closing acceptance either side",
            "text": (f"Closes stay inside {lower}–{upper}: no acceptance — rotation "
                     f"around {reference} resumes and the release is noise here, "
                     "whatever the headline said."),
        },
        "discipline": ("Conditional paths, never entries. Pre-event: scenario only. "
                       f"Post-event: the first {CONFIRM_BARS} CLOSED bars decide — "
                       "never an intrabar wick. Only the Planner produces READY."),
    }


def phase_of(event_time, now=None) -> str:
    now = now or utcnow()
    ev = aware(event_time)
    if now < ev:
        return "PRE-EVENT — SCENARIO ONLY"
    if now < ev + timedelta(minutes=15 * (CONFIRM_BARS + 1)):
        return "POST-EVENT — WAITING FOR CLOSED-CANDLE REACTION"
    return "POST-EVENT"


# ------------------------------------------------ confirmation (closed bars)

def _bar_result(c, upper: float, lower: float) -> str:
    """One CLOSED bar's verdict — close-beyond only, wicks are noise."""
    if c.close > upper:
        return "closed above"
    if c.close < lower:
        return "closed below"
    return "inside"


def reaction_state(db: Session, rec: NewsScenario) -> dict:
    """Live confirmation readout from stored CLOSED bars after release.
    Deterministic; used for display pre-evaluation and stored verbatim at
    evaluation time (same function = same truth)."""
    ev = aware(rec.event_time)
    upper, lower = rec.context.get("upper_trigger"), rec.context.get("lower_trigger")
    post = (db.query(Candle)
            .filter(Candle.symbol == rec.symbol, Candle.tf == "15m",
                    Candle.ts >= ev)
            .order_by(Candle.ts.asc()).limit(CONFIRM_BARS).all())
    post = closed_only(post, "15m")
    bars = [_bar_result(c, upper, lower) for c in post]
    n = len(bars)
    state = {"bars_closed": n, "bar_results": bars,
             "confirmation": f"{n}/{CONFIRM_BARS}"}
    if n < CONFIRM_BARS:
        state.update(reaction="WAITING", scenario_status="NOT CONFIRMED")
        return state
    a, b = bars[0], bars[1]
    if a == b == "closed above":
        state.update(reaction="UPSIDE", scenario_status="CONFIRMED")
    elif a == b == "closed below":
        state.update(reaction="DOWNSIDE", scenario_status="CONFIRMED")
    elif "inside" == a == b:
        state.update(reaction="RANGE", scenario_status="RANGE / NO CONFIRMATION")
    else:
        # One bar broke, the other failed acceptance — the break lied.
        state.update(reaction="RANGE", scenario_status="INVALIDATED")
    return state


# ------------------------------------------------------- record + evaluate

def maybe_record(db: Session) -> int:
    """Freeze scenario sets for upcoming HIGH events — one record per
    (asset, event_time); simultaneous prints merge (no pseudo-replication).
    Stale data ⇒ no record, never a guess."""
    now = utcnow()
    events = (db.query(EconomicEvent)
              .filter(EconomicEvent.impact == "high",
                      EconomicEvent.event_time > now,
                      EconomicEvent.event_time <= now + timedelta(hours=RECORD_WINDOW_H))
              .all())
    grouped: dict[tuple, list] = {}
    for e in events:
        for sym in NEWS_ASSETS:
            if sym in (e.affected_symbols or []):
                grouped.setdefault((sym, e.event_time), []).append(e)
    todo = []
    for (sym, ev_time), evs in grouped.items():
        if (db.query(NewsScenario)
                .filter_by(symbol=sym, event_time=ev_time).first()) is None:
            todo.append((sym, ev_time, evs))
    if not todo:
        return 0
    from app.services.decision_snapshot import build_decision_snapshot

    made = 0
    for sym, ev_time, evs in todo:
        try:
            ds = build_decision_snapshot(db, sym)
            scn = build_scenarios(ds)
            if scn is None:
                continue
            lead = evs[0]
            scn["levels_used"]["event"] = {
                "ids": [e.id for e in evs],
                "expected": lead.expected, "previous": lead.previous,
                "surprise_rule": f"rel {SURPRISE_REL} / abs {SURPRISE_ABS}",
            }
            db.add(NewsScenario(
                symbol=sym, event_title=" + ".join(sorted({e.title for e in evs}))[:255],
                event_time=ev_time, event_impact="high",
                session=ds["meta"]["session"],
                context=scn["levels_used"], scenarios=scn))
            made += 1
        except Exception:
            db.rollback()
    if made:
        db.commit()
    return made


def evaluate(db: Session) -> int:
    """Score matured records ONCE by fixed rules frozen at creation:
    economic surprise (from the event's actual, UNKNOWN if absent),
    market reaction + confirmation (closed bars only), magnitude in ATR,
    follow-through to the frozen extension, and the Planner/trade context
    after the event — the full research record."""
    from app.models.trading import Signal, Trade

    now = utcnow()
    horizon = timedelta(minutes=15 * (REACTION_BARS + 1))
    due = (db.query(NewsScenario)
           .filter(NewsScenario.evaluated_at.is_(None),
                   NewsScenario.event_time <= now - horizon).all())
    done = 0
    for rec in due:
        ev = aware(rec.event_time)
        pre = (db.query(Candle)
               .filter(Candle.symbol == rec.symbol, Candle.tf == "15m",
                       Candle.ts < ev)
               .order_by(Candle.ts.desc()).limit(3).all())
        pre = closed_only(list(reversed(pre)), "15m")
        post = (db.query(Candle)
                .filter(Candle.symbol == rec.symbol, Candle.tf == "15m",
                        Candle.ts >= ev)
                .order_by(Candle.ts.asc()).limit(REACTION_BARS).all())
        post = closed_only(post, "15m")
        if not pre or len(post) < REACTION_BARS:
            continue   # candle gap -> stays PENDING, never guessed
        atr = rec.context.get("atr")
        upper, lower = rec.context.get("upper_trigger"), rec.context.get("lower_trigger")
        up_ext, dn_ext = rec.context.get("up_extension"), rec.context.get("down_extension")
        if not atr or upper is None or lower is None:
            continue
        state = reaction_state(db, rec)
        base = pre[-1].close
        max_up = max(c.high for c in post) - base
        max_dn = base - min(c.low for c in post)
        impulse_atr = round(max(max_up, max_dn) / atr, 2)
        magnitude = ("HOT" if impulse_atr >= HOT_ATR
                     else "SOFT" if impulse_atr < SOFT_ATR else "IN-LINE")
        follow = None
        if state["scenario_status"] == "CONFIRMED":
            follow = any(c.high >= up_ext for c in post) if state["reaction"] == "UPSIDE" \
                else any(c.low <= dn_ext for c in post)
        # Economic surprise from the LIVE event row (actual arrives via
        # the hourly re-post); absent data stays UNKNOWN.
        lead = (db.query(EconomicEvent)
                .filter(EconomicEvent.event_time == rec.event_time,
                        EconomicEvent.impact == "high").first())
        surprise = classify_surprise(lead.expected if lead else None,
                                     lead.actual if lead else None)
        # Planner/trade context after the event (research linkage).
        win_end = ev + timedelta(hours=2)
        post_signals = (db.query(Signal)
                        .filter(Signal.symbol == rec.symbol,
                                Signal.created_at >= ev, Signal.created_at < win_end)
                        .count())
        post_trades = (db.query(Trade)
                       .filter(Trade.symbol == rec.symbol,
                               Trade.open_time >= ev, Trade.open_time < win_end)
                       .count())
        rec.outcome_class = state["reaction"] if state["reaction"] != "WAITING" else "RANGE"
        rec.outcome = {
            "econ_surprise": surprise,
            "econ_actual": lead.actual if lead else None,
            "econ_expected": lead.expected if lead else None,
            "market_reaction": state["reaction"],
            "scenario_status": state["scenario_status"],
            "bar_1_result": state["bar_results"][0] if state["bar_results"] else None,
            "bar_2_result": state["bar_results"][1] if len(state["bar_results"]) > 1 else None,
            "confirmation": state["confirmation"],
            "impulse_atr": impulse_atr, "magnitude_class": magnitude,
            "direction": "up" if max_up >= max_dn else "down",
            "follow_through": follow,
            "post_event_signals": post_signals, "post_event_trades": post_trades,
            "rules": (f"confirm={CONFIRM_BARS} closed bars, close-beyond only; "
                      f"magnitude HOT>={HOT_ATR}ATR SOFT<{SOFT_ATR}ATR over "
                      f"{REACTION_BARS} bars; ext={EXT_ATR}ATR"),
        }
        rec.evaluated_at = now
        done += 1
    if done:
        db.commit()
    return done


# ----------------------------------------------------- display aggregates

def _dedupe(rows: list) -> list:
    seen, out = set(), []
    for r in rows:
        key = (r.symbol, aware(r.event_time))
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def aggregate(db: Session) -> dict:
    """Edge measurement with Evidence-Law protection: of CONFIRMED breaks
    (2 closed bars), how many followed through to the frozen extension?
    Plus the surprise×reaction cross-count — the research core."""
    from app.services.stats import sample_verdict, wilson_ci

    ev = _dedupe(db.query(NewsScenario)
                 .filter(NewsScenario.evaluated_at.isnot(None))
                 .order_by(NewsScenario.id.asc()).all())
    confirmed = [r for r in ev if r.outcome.get("scenario_status") == "CONFIRMED"]
    ft = [r for r in confirmed if r.outcome.get("follow_through")]
    n = len(confirmed)
    cross: dict[str, dict[str, int]] = {}
    for r in ev:
        s = r.outcome.get("econ_surprise", "UNKNOWN")
        m = r.outcome.get("market_reaction", "RANGE")
        cross.setdefault(s, {})[m] = cross.setdefault(s, {}).get(m, 0) + 1
    return {"evaluated": len(ev),
            "confirmed": n, "invalidated": sum(1 for r in ev if r.outcome.get("scenario_status") == "INVALIDATED"),
            "range": sum(1 for r in ev if "RANGE" in (r.outcome.get("scenario_status") or "")),
            "follow_through": len(ft),
            "ft_rate": round(len(ft) / n * 100, 1) if n else None,
            "ft_ci": wilson_ci(len(ft), n), "verdict": sample_verdict(n),
            "cross": cross,
            "question": "does a 2-closed-bar confirmed news break follow through to +1.5 ATR?"}


def active_records(db: Session, limit: int = 12) -> list[NewsScenario]:
    cutoff = utcnow() - timedelta(hours=36)
    rows = (db.query(NewsScenario)
            .filter(NewsScenario.event_time >= cutoff)
            .order_by(NewsScenario.event_time.desc(), NewsScenario.id.asc()).all())
    # Display only current-format records; pre-v2.9 records stay in the DB
    # as research data (their outcomes still aggregate) but don't render.
    rows = [r for r in rows if all(k in (r.scenarios or {})
                                   for k in ("upside", "downside", "range"))]
    return _dedupe(rows)[:limit]


def hidden_legacy_count(db: Session) -> int:
    """Records frozen under a previous scenario format: still stored and
    still scored, but not renderable by the current cards — the page says
    so instead of showing a misleading 'no events' message."""
    cutoff = utcnow() - timedelta(hours=36)
    rows = (db.query(NewsScenario)
            .filter(NewsScenario.event_time >= cutoff).all())
    legacy = [r for r in rows if not all(k in (r.scenarios or {})
                                         for k in ("upside", "downside", "range"))]
    return len(_dedupe(legacy))


def event_state(db: Session, plans: list[dict] | None = None) -> dict | None:
    """NEWS EVENT STATE card: the nearest relevant event (next 12h or the
    last 3h) with economic result, frozen-level state, live reaction,
    confirmation count and the trading status — all from stored truth."""
    now = utcnow()
    e = (db.query(EconomicEvent)
         .filter(EconomicEvent.impact == "high",
                 EconomicEvent.event_time >= now - timedelta(hours=3),
                 EconomicEvent.event_time <= now + timedelta(hours=12))
         .order_by(EconomicEvent.event_time.asc()).first())
    if e is None or not (set(NEWS_ASSETS) & set(e.affected_symbols or [])):
        return None
    ev = aware(e.event_time)
    recs = (db.query(NewsScenario)
            .filter(NewsScenario.event_time == e.event_time).all())
    pre = now < ev
    reaction, confirmation, scen_status = "WAITING", f"0/{CONFIRM_BARS}", "NOT CONFIRMED"
    if not pre and recs:
        st = reaction_state(db, recs[0])
        reaction, confirmation = st["reaction"], st["confirmation"]
        scen_status = st["scenario_status"]
    trading = "NO TRADE — news window"
    if plans:
        relevant = [p for p in plans if p["symbol"] in NEWS_ASSETS]
        if any(p.get("status") == "READY" for p in relevant):
            trading = "READY (see Planner)"
        elif not any("news" in (p.get("reason") or "") for p in relevant):
            trading = "PLANNER CHECKING"
    return {"title": e.title, "event_time": e.event_time,
            "in_min": int((ev - now).total_seconds() // 60),
            "expected": e.expected, "previous": e.previous, "actual": e.actual,
            "surprise": classify_surprise(e.expected, e.actual),
            "levels": "FROZEN" if recs else "LIVE (not yet frozen)",
            "reaction": reaction, "confirmation": confirmation,
            "scenario_status": scen_status, "trading": trading,
            "phase": phase_of(e.event_time, now)}

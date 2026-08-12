"""📰 News Scenario Planner — conditional, deterministic, freshness-gated
(v2.8). Three assets only: GOLD (XAUUSD), SILVER (XAGUSD), US100.

Built ON the unified DecisionSnapshot: every numeric level is a stored
structural level or a fixed arithmetic of it with the stored ATR — no
invented prices, no AI-generated levels (the phrasing below is a
deterministic writing layer; if an AI ever rephrases it, it may not add
numbers). Pre-event = scenario only. Post-event = wait for reaction
confirmation (first closed bars). Only the validated Planner produces
READY — nothing here is an entry.

THE EXPERIMENT: each scenario set is recorded immutably before the event
and scored afterwards by fixed rules, so "does the news-plan add edge?"
becomes a measured number (trigger-break follow-through rate, per class),
not a feeling. Evidence Law labels apply.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import Candle, EconomicEvent, NewsScenario
from app.models.user import utcnow
from app.services.market_time import aware, closed_only
from app.services.precision import px_round

NEWS_ASSETS = ("GOLD", "SILVER", "US100")   # XAUUSD / XAGUSD / US100
RECORD_WINDOW_H = 8       # record scenarios for HIGH events this far ahead
REACTION_BARS = 8         # evaluation window: first 8 closed 15m bars (2h)
REACTION_CONFIRM_BARS = 2 # post-event: wait for first 2 closed bars
HOT_ATR = 1.5             # |impulse| >= 1.5 ATR  -> HOT
SOFT_ATR = 0.5            # |impulse| <  0.5 ATR  -> SOFT
EXT_ATR = 1.5             # break extension target = trigger ± 1.5 ATR


def build_scenarios(ds: dict) -> dict | None:
    """Deterministic HOT / IN-LINE / SOFT conditionals from ONE
    DecisionSnapshot. Returns None when data is not LIVE (Freshness Law:
    stale data ⇒ no scenarios) or required levels are missing."""
    if ds["freshness"]["candles"]["state"] != "LIVE":
        return None
    m = ds["market"]
    levels = m.get("levels") or {}
    atr = levels.get("atr")
    last = levels.get("last")
    r_high, r_low = levels.get("recent_high"), levels.get("recent_low")
    if not atr or last is None or r_high is None or r_low is None:
        return None
    sym = ds["meta"]["symbol"]
    s_high, s_low = m.get("session_high"), m.get("session_low")
    upper = max(x for x in (r_high, s_high) if x is not None)
    lower = min(x for x in (r_low, s_low) if x is not None)
    up_ext = px_round(upper + EXT_ATR * atr, sym)
    dn_ext = px_round(lower - EXT_ATR * atr, sym)
    upper, lower = px_round(upper, sym), px_round(lower, sym)
    return {
        "levels_used": {"upper_trigger": upper, "lower_trigger": lower,
                        "up_extension": up_ext, "down_extension": dn_ext,
                        "atr": atr, "last_close": last,
                        "source": "recent/session structural levels ± fixed ATR multiples",
                        "snapshot_fingerprint": ds.get("fingerprint")},
        "hot": {
            "condition": f"reaction ≥ {HOT_ATR} ATR",
            "text": (f"IF a 15m bar CLOSES beyond {upper} (up) or {lower} (down), "
                     f"acceptance opens {up_ext} / {dn_ext} respectively "
                     f"({EXT_ATR} ATR extension). First close outside confirms; "
                     "the first two bars carry the highest fade risk."),
        },
        "inline": {
            "condition": f"reaction {SOFT_ATR}–{HOT_ATR} ATR",
            "text": (f"Expect a TEST of {upper} or {lower} without a closing "
                     f"acceptance; rotation back toward {px_round(last, sym)} "
                     "is the typical path once the first reaction exhausts."),
        },
        "soft": {
            "condition": f"reaction < {SOFT_ATR} ATR",
            "text": (f"The {lower}–{upper} range holds; pre-event rotation "
                     "resumes and the event is noise for this market."),
        },
        "discipline": ("Conditional paths, never entries. Pre-event: scenario "
                       f"only. Post-event: wait for the first {REACTION_CONFIRM_BARS} "
                       "closed 15m bars before trusting any break. Only the "
                       "Planner produces READY."),
    }


def phase_of(event_time, now=None) -> str:
    now = now or utcnow()
    ev = aware(event_time)
    if now < ev:
        return "PRE-EVENT — scenario only"
    if now < ev + timedelta(minutes=15 * REACTION_CONFIRM_BARS + 15):
        return "REACTION — wait for confirmation"
    return "POST-EVENT"


def maybe_record(db: Session) -> int:
    """Record scenario sets for upcoming HIGH-impact events on the three
    assets — once per (event, asset), frozen pre-event. Cheap guard first
    so the sweeper can call this every tick."""
    now = utcnow()
    events = (db.query(EconomicEvent)
              .filter(EconomicEvent.impact == "high",
                      EconomicEvent.event_time > now,
                      EconomicEvent.event_time <= now + timedelta(hours=RECORD_WINDOW_H))
              .all())
    # Simultaneous events (the classic: CPI m/m + y/y + core at 12:30)
    # merge into ONE record per asset — the market reacts once, so the
    # experiment must count one reaction, not four (no pseudo-replication).
    grouped: dict[tuple, list[str]] = {}
    for e in events:
        for sym in NEWS_ASSETS:
            if sym in (e.affected_symbols or []):
                grouped.setdefault((sym, e.event_time), []).append(e.title)
    todo = []
    for (sym, ev_time), titles in grouped.items():
        exists = (db.query(NewsScenario)
                  .filter_by(symbol=sym, event_time=ev_time).first())
        if exists is None:
            todo.append((sym, ev_time, " + ".join(sorted(set(titles)))))
    if not todo:
        return 0
    from app.services.decision_snapshot import build_decision_snapshot

    made = 0
    for sym, ev_time, title in todo:
        try:
            ds = build_decision_snapshot(db, sym)
            scn = build_scenarios(ds)
            if scn is None:
                continue   # stale/missing data -> no record, never a guess
            db.add(NewsScenario(
                symbol=sym, event_title=title[:255], event_time=ev_time,
                event_impact="high", session=ds["meta"]["session"],
                context=scn["levels_used"], scenarios=scn))
            made += 1
        except Exception:
            db.rollback()
    if made:
        db.commit()
    return made


def evaluate(db: Session) -> int:
    """Score matured records by FIXED rules (assumptions frozen at
    creation — ATR and triggers come from the stored context, never
    recomputed): impulse class, direction, trigger break, and whether a
    break FOLLOWED THROUGH to the stored extension. Written once."""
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
            continue   # candle gap -> stays PENDING, no claim
        atr = rec.context.get("atr")
        upper, lower = rec.context.get("upper_trigger"), rec.context.get("lower_trigger")
        up_ext, dn_ext = rec.context.get("up_extension"), rec.context.get("down_extension")
        if not atr or upper is None or lower is None:
            continue
        base = pre[-1].close
        max_up = max(c.high for c in post) - base
        max_dn = base - min(c.low for c in post)
        impulse_atr = round(max(max_up, max_dn) / atr, 2)
        cls = ("HOT" if impulse_atr >= HOT_ATR
               else "SOFT" if impulse_atr < SOFT_ATR else "IN-LINE")
        # First trigger break (close beyond, per the HOT script) in order.
        side = follow = None
        for c in post:
            if side is None:
                if c.close > upper:
                    side = "above"
                elif c.close < lower:
                    side = "below"
            if side == "above" and c.high >= up_ext:
                follow = True
                break
            if side == "below" and c.low <= dn_ext:
                follow = True
                break
        if side and follow is None:
            follow = False
        rec.outcome_class = cls
        rec.outcome = {"impulse_atr": impulse_atr,
                       "direction": "up" if max_up >= max_dn else "down",
                       "move_from_pre_close": round(max(max_up, max_dn), 6),
                       "trigger_break": side, "follow_through": follow,
                       "bars": REACTION_BARS,
                       "rules": f"HOT>={HOT_ATR}ATR SOFT<{SOFT_ATR}ATR ext={EXT_ATR}ATR"}
        rec.evaluated_at = now
        done += 1
    if done:
        db.commit()
    return done


def _dedupe(rows: list) -> list:
    """One market reaction = one sample: collapse records sharing
    (symbol, event_time) — protects records stored before the merged-
    recording fix from inflating n (pseudo-replication guard)."""
    seen, out = set(), []
    for r in rows:
        key = (r.symbol, aware(r.event_time))
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def aggregate(db: Session) -> dict:
    """The edge measurement: of evaluated events, how often did a
    confirmed trigger break follow through to the extension? Per class,
    with Evidence-Law sample labels — no winner from tiny samples."""
    from app.services.stats import sample_verdict, wilson_ci

    ev = _dedupe(db.query(NewsScenario)
                 .filter(NewsScenario.evaluated_at.isnot(None))
                 .order_by(NewsScenario.id.asc()).all())
    classes = {}
    for cls in ("HOT", "IN-LINE", "SOFT"):
        rows = [r for r in ev if r.outcome_class == cls]
        classes[cls] = {"n": len(rows)}
    breaks = [r for r in ev if r.outcome.get("trigger_break")]
    ft = [r for r in breaks if r.outcome.get("follow_through")]
    n = len(breaks)
    return {"evaluated": len(ev), "classes": classes,
            "breaks": n, "follow_through": len(ft),
            "ft_rate": round(len(ft) / n * 100, 1) if n else None,
            "ft_ci": wilson_ci(len(ft), n),
            "verdict": sample_verdict(n),
            "question": "does a confirmed news break follow through to +1.5 ATR?"}


def active_records(db: Session, limit: int = 12) -> list[NewsScenario]:
    """Upcoming + recently evaluated records for display, newest first —
    deduped per (symbol, event_time) so simultaneous prints render once."""
    cutoff = utcnow() - timedelta(hours=36)
    rows = (db.query(NewsScenario)
            .filter(NewsScenario.event_time >= cutoff)
            .order_by(NewsScenario.event_time.desc(), NewsScenario.id.asc()).all())
    return _dedupe(rows)[:limit]

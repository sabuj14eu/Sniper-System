"""🗺️ OUTLOOK BOARD — the read model for Row 2 (v4.39).

Renders the latest weekly and monthly outlook per symbol against live
price. Three laws, all inherited, all enforced here rather than hoped
for:

EXPIRED IS LOUD. `valid_until` is checked on every render and an
expired outlook keeps rendering — greyed, tagged, with its age — so the
screen says "this lapsed" instead of quietly showing Monday's view on
Friday. Absence is also named: "no weekly outlook recorded" is a state,
not a blank.

SCENARIOS ARE MEASURED, NEVER PREDICTED. Each scenario is a level, a
side and a reading; the only thing this module adds is whether the
condition is TRUE against the last CLOSED price right now. No
probability, no adjective, no ranking. When there are no closed candles
the flag is None and the board says why.

READ-ONLY. SELECTs and dicts. The ingest lives in the webhook router;
no engine imports this module and it imports no engine. Counted context
(the arithmetic that replaces "confidence") lives in the trend-context
module's `context_counts` and travels beside the board via the router —
deliberately NOT imported here, so the structural rule "only routers
consume trend context" stays one sentence with no exception list (and
its blunt string-match guard stays blunt).
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import Candle, Outlook
from app.models.user import utcnow
from app.services.market_time import TF_MINUTES, aware, closed_only

RULE = "outlook-v1"
HORIZONS = ("weekly", "monthly")
# Envelope defaults when the author names no lifetime, in hours.
DEFAULT_VALID_H = {"weekly": 168, "monthly": 720}
_PRICE_TFS = ("15m", "5m", "1h", "4h", "1d")  # finest fresh source wins


def last_closed_price(db: Session, symbol: str) -> tuple[float | None, str]:
    """Newest CLOSED close for the symbol, plus where it came from."""
    for tf in _PRICE_TFS:
        rows = (db.query(Candle)
                .filter(Candle.symbol == symbol, Candle.tf == tf)
                .order_by(Candle.ts.desc()).limit(3).all())
        rows = closed_only(list(reversed(rows)), tf)
        if rows:
            # v5.17 — one bar-age phrasing, both anchors (bar-clock-v1).
            # This said "21m old" while the session panel said "6m since
            # it CLOSED" about the same bar.
            from app.services.bar_clock import bar_age

            bc = bar_age(rows[-1].ts, tf, utcnow())
            return float(rows[-1].close), f"last closed {tf} {bc['phrase']}"
    return None, "no closed candles stored for this symbol"


def price_at(db: Session, symbol: str, when) -> dict:
    """What was this symbol's last CLOSED price at time `when`? (v5.17)

    The brief fix in v5.16 stamped a historical document with its age and
    put its price beside the live one. Shyam asked for the same
    discipline on every historical outlook, and he is right: an outlook
    card quotes "last close 2528.54" inside a thesis written days ago,
    beside a live price of 2382.97, with nothing saying the first number
    is old.

    There is no `price_at_writing` column and none is added: the outlook
    table is append-only and a new column could not be filled for rows
    already written without inventing the number. It does not need
    inventing — it is MEASURABLE from this platform's own stored
    candles, which is exactly how the scorecard already grades legs.
    When no stored bar covers that moment the answer is UNKNOWN, never a
    nearby bar quietly standing in for it.
    """
    out = {"price": None, "ts": None, "state": "UNKNOWN",
           "note": "no stored closed bar at or before that time"}
    if when is None:
        return out
    when = aware(when)
    for tf in _PRICE_TFS:
        dur = timedelta(minutes=TF_MINUTES.get(tf, 15))
        row = (db.query(Candle)
               .filter(Candle.symbol == symbol, Candle.tf == tf,
                       Candle.ts <= when - dur)
               .order_by(Candle.ts.desc()).first())
        if row:
            ts = aware(row.ts)
            return {"price": float(row.close), "ts": ts, "state": "MEASURED",
                    "note": f"last closed {tf} bar at or before that moment "
                            f"({ts.strftime('%d %b %H:%M')} UTC)"}
    return out


def _render(row: Outlook | None, horizon: str, price: float | None,
            price_note: str, now) -> dict:
    if row is None:
        # An ABSENT outlook has no evidence field to report, and must not
        # borrow one: the template used to fall back to the literal
        # "UNVALIDATED" when the key was missing, so a horizon with NO
        # OUTLOOK AT ALL displayed a verdict on a thesis that did not
        # exist. Two defaults inventing the same judgement, one in the
        # column and one in the template.
        return {"present": False, "horizon": horizon, "state": "ABSENT",
                "evidence": "NOT_RECORDED", "evidence_recorded": False,
                "note": f"no {horizon} outlook recorded — the desk never "
                        f"invents one"}
    valid_until = aware(row.valid_until)
    expired = now > valid_until
    scenarios = []
    for s in (row.scenarios or []):
        level = s.get("level")
        when = s.get("when")
        active = None
        if price is not None and isinstance(level, (int, float)):
            active = price > level if when == "above" else price < level
        scenarios.append({"when": when, "level": level,
                          "reading": s.get("reading", ""), "active": active})
    lapsed_h = int((now - valid_until).total_seconds() // 3600)
    # ── v5.17 — TWO STATES, BECAUSE THEY ARE TWO QUESTIONS ────────────
    # The chip read "weekly outlook ACTIVE" while price sat BELOW the
    # weekly range and the bear leg was already marked triggered. ACTIVE
    # answers "is this outlook still inside its validity window?" — a
    # CLOCK question. Whether a level has been crossed is a PRICE
    # question, and one word cannot carry both: a reader sees ACTIVE and
    # concludes the range is intact.
    #
    # `state` keeps its exact meaning and values (ACTIVE/EXPIRED/ABSENT)
    # — append-only, every existing consumer unchanged. `condition` is
    # the new, separate answer, and it stays UNKNOWN rather than
    # guessing INTACT when there is no price to judge with: an unpriced
    # leg proves nothing about the level.
    live = [x for x in scenarios if x["active"]]
    if price is None or all(x["active"] is None for x in scenarios):
        condition, cond_note = "UNKNOWN", (
            "no closed price to judge the levels against — the legs are "
            "recorded, not graded")
    elif live:
        condition = "TRIGGERED"
        cond_note = "; ".join(
            f"{x['when']} {x['level']} has been crossed" for x in live)
    else:
        condition, cond_note = "INTACT", "no leg has been crossed"
    return {
        "condition": condition, "condition_note": cond_note,
        "legs_triggered": len(live),
        "legs_total": len(scenarios),
        "present": True, "horizon": horizon, "thesis": row.thesis,
        "source": row.source, "evidence": row.evidence, "rule": row.rule,
        # WAS AN EVALUATION EVER RECORDED? False means nobody has judged
        # this outlook — which is not the same as having judged it and
        # found no validation, and the badge must not print the second
        # when it means the first.
        "evidence_recorded": (row.evidence or "").strip() not in
                             ("", "NOT_RECORDED"),
        "created_at": aware(row.created_at), "valid_until": valid_until,
        "age_h": int((now - aware(row.created_at)).total_seconds() // 3600),
        "expired": expired,
        # ABSENT, NEVER CARRIED FORWARD (v4.53). The board reads the
        # NEWEST row per horizon, so an expired render means no
        # successor exists — the standing state is a GAP, and the chip
        # and card must say so instead of letting the lapsed thesis
        # read as the house view.
        "state": "EXPIRED" if expired else "ACTIVE",
        "expires_in_h": (None if expired else
                         int((valid_until - now).total_seconds() // 3600)),
        "expired_note": (f"lapsed {lapsed_h}h ago — this described the "
                         f"market when it was written, not now") if expired else "",
        "gap_note": (f"no successor posted — the current {horizon} view "
                     f"is a GAP, not this lapsed opinion") if expired else "",
        "scenarios": scenarios, "price": price, "price_note": price_note,
        # v5.17 — filled in by the router, which has the db session. The
        # card renders WRITTEN AT / PRICE AT WRITING / PRICE NOW / AGE,
        # the same four facts the historical brief carries, so an old
        # number can never be mistaken for a current one.
        "price_at_writing": None,
    }


SCORE_RULE = "outlook-score-v1"
# A NOT-TRIGGERED verdict is a claim about EVERY day of the window, so
# it needs the window actually stored. Calendar coverage of a 5-day
# trading week is ~0.71; the floor sits just under it to survive a
# holiday without letting a half-stored window prove a negative.
COVERAGE_FLOOR = 0.6
_SCORE_LIMIT = 12  # newest expired outlooks graded per symbol


def _grade_leg(s: dict, candles: list, window_days: int) -> dict:
    """One scenario leg against the CLOSED 1d candles of its own
    window. Every leg leaves labelled KNOWN or UNKNOWN — never blank:
    a leg that cannot be graded says why, in words, on the page."""
    level, when = s.get("level"), s.get("when")
    leg = {"when": when, "level": level, "reading": s.get("reading", "")}
    if when not in ("above", "below") or not isinstance(level, (int, float)):
        return {**leg, "known": False, "verdict": "UNKNOWN",
                "reason": "malformed scenario leg — no side or no level"}
    if not candles:
        return {**leg, "known": False, "verdict": "UNKNOWN",
                "reason": "no closed 1d candles stored inside the "
                          "outlook window"}
    for c in candles:
        close = float(c.close)
        if (close > level) if when == "above" else (close < level):
            return {**leg, "known": True, "verdict": "TRIGGERED",
                    "at": aware(c.ts), "close": close,
                    "reason": f"1d close {close:g} crossed {when} "
                              f"{level:g}"}
    coverage = len(candles) / max(1, window_days)
    if coverage < COVERAGE_FLOOR:
        return {**leg, "known": False, "verdict": "UNKNOWN",
                "reason": f"only {len(candles)} of ~{window_days} days "
                          f"stored — absence of a crossing cannot be "
                          f"proven from a gapped series"}
    return {**leg, "known": True, "verdict": "NOT TRIGGERED",
            "reason": f"no 1d close crossed {when} {level:g} in "
                      f"{len(candles)} stored days"}


def scorecard(db: Session, symbol: str) -> dict:
    """📋 OUTLOOK SCORECARD (v4.53) — when an outlook expires, its
    scenario map is graded against the stored CLOSED 1d candles of its
    OWN window, so outlooks accumulate a measured record instead of a
    remembered one.

    Laws inherited, enforced here: CLOSED candles only (a forming daily
    never grades a thesis); each leg is KNOWN or UNKNOWN with its
    reason, never blank; grading is a SELECT — nothing is written,
    nothing re-derived, and a verdict on a scenario is a statement
    about a level crossing, never about whether the thesis was wise."""
    now = utcnow()
    rows = (db.query(Outlook)
            .filter(Outlook.symbol == symbol, Outlook.valid_until < now)
            .order_by(Outlook.valid_until.desc(), Outlook.id.desc())
            .limit(_SCORE_LIMIT).all())
    graded = []
    mismatched = 0
    for row in rows:
        if row.symbol != symbol:                 # v4.59 — same assertion
            mismatched += 1
            continue
        start, end = aware(row.created_at), aware(row.valid_until)
        window_days = max(1, int((end - start).total_seconds() // 86400))
        candles = (db.query(Candle)
                   .filter(Candle.symbol == symbol, Candle.tf == "1d",
                           Candle.ts >= start, Candle.ts <= end)
                   .order_by(Candle.ts.asc()).all())
        candles = closed_only(candles, "1d", now)
        legs = [_grade_leg(s, candles, window_days)
                for s in (row.scenarios or [])]
        graded.append({
            "horizon": row.horizon, "source": row.source,
            "thesis": row.thesis, "created_at": start, "valid_until": end,
            "window_days": window_days, "days_stored": len(candles),
            "legs": legs,
            "legs_known": sum(1 for x in legs if x["known"]),
            "legs_unknown": sum(1 for x in legs if not x["known"]),
            "legs_triggered": sum(1 for x in legs
                                  if x["verdict"] == "TRIGGERED"),
        })
    return {
        "rule": SCORE_RULE, "symbol": symbol, "n": len(graded),
        "graded": graded, "identity_mismatches": mismatched,
        "note": ("" if graded else
                 "no expired outlooks to grade yet — the record accrues "
                 "as envelopes lapse"),
    }


def _latest(db: Session, symbol: str, horizon: str) -> Outlook | None:
    """The ONE lookup the board uses — scoped by BOTH symbol and horizon,
    no fallback to 'latest available', no cache. Kept as its own function
    so the identity assertion below has a single throat to test."""
    return (db.query(Outlook)
            .filter(Outlook.symbol == symbol, Outlook.horizon == horizon)
            .order_by(Outlook.created_at.desc(), Outlook.id.desc())
            .first())


def board(db: Session, symbol: str) -> dict:
    """The Row-2 read model: latest weekly + monthly outlook, rendered
    against the same measured price so the two never disagree about
    'now'."""
    now = utcnow()
    price, price_note = last_closed_price(db, symbol)
    # ── TWO LANES, NEVER MERGED (v5.64) ────────────────────────────────
    # Everything `board` returns is the AUTHORED lane: a thesis somebody
    # wrote, with their name on it.
    #
    # THE SYSTEM LANE IS NOT BUILT HERE, and the reason is a law this
    # file must not break: `tests/test_trend_context.py` asserts that
    # NOTHING under app/services imports `trend_context` — "context can
    # never quietly become a gate; routers (display) are the only
    # consumers". The System lane is a read model over that context, so
    # it lives in the router with the rest of the display code
    # (`intel._system_monthly`). Putting it here would have made a
    # service depend on context for the first time, which is exactly the
    # door that law holds shut.
    out = {"rule": RULE, "symbol": symbol}
    for horizon in HORIZONS:
        row = _latest(db, symbol, horizon)
        # v4.59 — IDENTITY ASSERTION, fail closed. The query is
        # symbol-scoped, so a mismatch should be impossible — which is
        # exactly why it is asserted: the day an alias, a cache or a
        # refactor breaks that, the page must show the refusal, never
        # another asset's outlook. DXY is a context input, never a
        # fallback.
        if row is not None and row.symbol != symbol:
            out[horizon] = {
                "present": False, "horizon": horizon, "state": "MISMATCH",
                "note": (f"OUTLOOK IDENTITY MISMATCH — asked for {symbol}, "
                         f"storage returned {row.symbol} (outlook id "
                         f"{row.id}); refusing to display another asset's "
                         f"outlook")}
            continue
        rendered = _render(row, horizon, price, price_note, now)
        # v5.17 — the fourth fact on a historical card: what price was
        # when it was written. Measured from stored candles, never
        # invented, UNKNOWN when no bar covers that moment.
        if row is not None:
            rendered["price_at_writing"] = price_at(db, symbol, row.created_at)
        # v4.79 (bot-session queue #1) — AUTHORSHIP IS A FACT ON THE
        # CARD. Auto-weekly posts arrive with source "bot box
        # auto-weekly-v1"; a viewer must never mistake a generated
        # thesis for Shyam's own view, so the kind is derived here and
        # rendered as a loud badge, and when the newest row superseded
        # an earlier author, that author stays visible as history
        # (append-only: nothing is edited, the newest simply wins the
        # board).
        if row is not None:
            src = (row.source or "").strip()
            rendered["source_kind"] = ("AUTO" if "auto" in src.lower()
                                       else "HUMAN" if src else "UNKNOWN")
            prev = (db.query(Outlook)
                    .filter(Outlook.symbol == symbol,
                            Outlook.horizon == horizon,
                            Outlook.id != row.id)
                    .order_by(Outlook.created_at.desc(), Outlook.id.desc())
                    .first())
            if prev is not None:
                rendered["superseded"] = {
                    "source": prev.source or "unknown",
                    "created_at": aware(prev.created_at),
                }
        out[horizon] = rendered
    return out

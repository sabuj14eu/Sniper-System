"""🧭 POSITION MANAGEMENT + NY COLUMN — the panel's engine (v4.29).

Built to the bot box's envelope spec, relayed 2026-08-19. The rules that
are LAW here:

TWO ENGINES, NEVER SHARING A VERDICT FIELD. Entry verdicts
(WAIT/BUY/SELL/REJECT) are v7's, arrive on the mirror, and are never
computed here. Management verdicts (HOLD/PROTECT/MOVE_SL/TP1/TRAIL/
EXIT_WARNING/EXIT) are this module's. The two vocabularies are disjoint
and a test asserts it — a shared word is how an entry engine's opinion
gets mistaken for a management instruction.

AN ACTION NEVER RENDERS WITHOUT ITS WHY AND ITS INVALIDATION. Enforced at
the source: `_envelope` REFUSES to build a message that carries an action
but no why or no invalidation. The template cannot render what cannot be
built.

INVALIDATION HAS TWO SOURCES, NEVER CONFLATED (bot box decision):
- HARD: the stop loss. A V7_FACT — it arrives on the mirror/reporter and
  is never inferred. Price trades there, the position closes, the trade
  is over. A position with NO stop has NO hard invalidation, therefore NO
  action can be rendered for it — the panel says exactly that instead.
- STRUCTURAL: a level whose loss kills the thesis. The brain does not
  compute one; this desk derives it from THE level engine
  (`brief.level_ladder` — one engine, one truth) and labels it
  DESK_DERIVED. It never flows back into any v7 decision (Phase 1:
  nothing flows back), and it is never presented as the bot's.

ORPHAN IS FIRST-CLASS. A broker position with no signal behind it is a
manual trade, not an error row. The GOLD trade that motivated this whole
feature was one; a panel blind to manual positions is silent on the day
it is needed.

EVERY RULE SHIPS `evidence: UNVALIDATED` and every emitted message is
journaled (`desk_messages`) with its position id. That journal is the
only route to Phase 2 — advice that is not journaled can never be
audited, so it may as well be a mood.

VALID_UNTIL IS ENFORCED. A message older than its window renders EXPIRED,
never as current. Yesterday's NY breakout must not sit on today's screen.

NO DESK→MT5 PATH IN ANY PHASE. This module has no network client and no
way to reach an executor; suggested SL moves stay suggestions and a
human's hand moves the stop. Judgements are computed from stored CLOSED
candles only — the repainting live feed cannot reach this module (see
tests/test_chart_bridge.py's importer guard).
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import Candle, DeskMessage, EconomicEvent, Signal, Trade
from app.models.user import utcnow
from app.services.bar_clock import bar_age
from app.services.market_time import aware, closed_only, market_status
from app.services.scanner import atr
from app.services.precision import px

log = logging.getLogger("brotherbot.mgmt")

RULESET = "mgmt-v1"
# v5.25 — ny-v2: the state is a function of an immutable per-bar fact
# pack (services/session_state), never of the previous bar's word.
NY_RULESET = "ny-v2"
EVIDENCE = "UNVALIDATED"          # every rule, until Phase 2 says otherwise

# The management vocabulary. WAIT/BUY/SELL/REJECT are the ENTRY engine's
# words (v7's) and must never appear here — asserted by test.
MGMT_ACTIONS = ("HOLD", "PROTECT", "MOVE_SL", "TP1", "TRAIL",
                "EXIT_WARNING", "EXIT",
                # v4.87 runner vocabulary — fixed, like everything else:
                # TRAIL_STRUCTURE (continuing), PROTECT_TIGHT (weakening),
                # EXIT_RUNNER (structure reversal confirmed)
                "TRAIL_STRUCTURE", "PROTECT_TIGHT", "EXIT_RUNNER")
ENTRY_VERDICTS = ("WAIT", "BUY", "SELL", "REJECT")

# Position lifecycle states (spec) + NO_STOP for the no-invalidation case.
POSITION_STATES = ("ENTRY", "IN_PROFIT", "BREAKEVEN", "TP1", "TRAIL", "TP2",
                   "CLOSED", "WARNING", "BREAKOUT_FAILURE", "EXIT", "NO_STOP",
                   "TREND_CONTINUING", "TREND_WEAKENING", "TREND_REVERSAL",
                   # v5.21 — price has CLOSED beyond the broker stop. A stop
                   # that did not fire is not a stop: either the broker
                   # already closed this ticket and the platform was not
                   # told (the row is stale), or the stop is not where the
                   # row says. Both are ticket facts (Iron Rule 6), named
                   # here, never guessed.
                   "STOP_THROUGH")

# States where a direction is a MEASURED fact rather than an opinion:
# each one means price closed beyond a named edge, so the edge and the
# side it broke are part of what happened. WAIT/WATCH/NO_TRADE carry no
# side, and inventing one there would be a forecast wearing a state's
# clothes.
_SIDED_STATES = ("BREAKOUT_DEVELOPING", "BREAKOUT_CONFIRMED",
                 "FAILED_BREAKOUT", "RETEST", "CONTINUATION", "REVERSAL")

NY_STATES = ("WAIT", "WATCH", "BREAKOUT_DEVELOPING", "BREAKOUT_CONFIRMED",
             "FAILED_BREAKOUT", "RETEST", "CONTINUATION", "REVERSAL",
             "HIGH_NEWS_RISK", "NO_TRADE",
             # v4.33: a state for "I could not compute a state". An absent
             # panel is indistinguishable from a broken one — so the block
             # always renders, and when it cannot decide it SAYS WHY.
             "FAULT",
             # v5.25 (ny-v2) — two states ny-v1 could not express:
             #   BACK_IN_RANGE  a confirmed break whose retest FAILED — a
             #                  close back inside by more than 0.5 ATR.
             #                  ny-v1 had no branch for this bar, which is
             #                  exactly how RETEST survived at 3.06 ATR.
             #   EXPIRED        the session window is over. NO_TRADE meant
             #                  both "market closed" and "session over" —
             #                  one word, two facts.
             "BACK_IN_RANGE", "EXPIRED")

VALID_MIN = 30                    # two 15m closes; then EXPIRED, enforced
# v5.25 — ONE definition of the window (services/session_window). These
# names are kept for every existing reader; their values come from there.
from app.services.session_window import NY_CLOSE_H, NY_OPEN_H, PRE_RANGE_BARS  # noqa: E402


class RuleViolation(RuntimeError):
    """Raised when a message would break the law of the panel — an action
    with no why, no invalidation, or a word from the entry vocabulary."""


# --------------------------------------------------------------- price truth

def _closed_15m(db: Session, symbol: str, n: int = 60,
                now: datetime | None = None) -> list[Candle]:
    # v4.65 — "closed" is judged against the CALLER'S clock, so a state
    # function evaluated at a supplied `now` is a pure function of
    # (db, symbol, now). Judging against the wall clock while the caller
    # reasoned at another instant silently dropped bars — a latent bug
    # that only surfaced when a test's reference Tuesday WAS today.
    rows = (db.query(Candle)
            .filter(Candle.symbol == symbol, Candle.tf == "15m")
            .order_by(Candle.ts.desc()).limit(n + 2).all())
    return closed_only(list(reversed(rows)), "15m", now)[-n:]


def _tp1_traded_at(db: Session, trade: Trade, direction: str,
                   tp1: float | None, now: datetime | None = None,
                   price: float | None = None):
    """v4.67 — HAS TP1 EVER TRADED SINCE THIS POSITION OPENED? A LATCH,
    not a live comparison.

    "TP1 has traded" is a claim about HISTORY: once a closed bar has
    printed through the level, that fact is permanent for the life of
    the position. Testing the CURRENT price instead made the state
    oscillate TP1 -> IN_PROFIT -> TP1 every time price crossed back,
    re-announcing the same event as new. Caught on the live journal for
    USDJPY #1852904759 (25 Aug): ten messages describing ONE event, and
    a management-evidence population polluted with its own noise. This
    is the spec's "never trail from noise" applied to state itself.

    Closed bars only, from the position's own OPEN TIME — a level that
    traded before this position existed is not a fact about it. No future
    information: the bar that latched it is named on the message.

    The live judged price is checked too, for the first minutes of a
    position's life when no bar has closed since it opened yet. After
    that the bar evidence takes over and the latch is permanent.
    """
    if tp1 is None:
        return None
    hit = (price is not None
           and ((price >= tp1) if direction == "BUY" else (price <= tp1)))
    if trade.open_time is None:
        return aware(now or utcnow()) if hit else None
    # v4.76 PERF — the latch is "first closed bar through the level":
    # min(ts) under the same predicate, one indexed aggregate.
    from sqlalchemy import func

    cutoff = aware(now or utcnow()) - timedelta(minutes=15)
    ts = (db.query(func.min(Candle.ts))
          .filter(Candle.symbol == trade.symbol, Candle.tf == "15m",
                  Candle.ts >= aware(trade.open_time), Candle.ts <= cutoff,
                  (Candle.high >= tp1) if direction == "BUY"
                  else (Candle.low <= tp1))
          .scalar())
    if ts is not None:
        return aware(ts)
    return aware(now or utcnow()) if hit else None


POSITION_EVENTS = ("ENTRY_FILLED", "BREAKEVEN_ELIGIBLE",
                   "TP1_REACHED", "TP2_REACHED")


def position_events(db: Session, trade: Trade, direction: str, entry: float,
                    sl: float | None, tp1: float | None, tp2: float | None,
                    now: datetime | None = None,
                    price: float | None = None) -> dict:
    """v4.68 — PERSISTENT POSITION FACTS. An event that has happened
    cannot un-happen because price later retraced.

    DERIVED, NOT STORED: every event is recomputed from the CLOSED bars
    since this position opened, so it is reproducible by anyone replaying
    the same bars — stronger than a mutable events table, and immune to
    a missed sweep. No future information: only bars at or before `now`.

    Caught on ETH: TP1 traded at 05:45, was journaled as reached, and the
    card still advertised "NEXT: TP1" after price retraced — the position
    facts were being re-derived from the CURRENT price every render.
    """
    risk = abs(entry - sl) if sl is not None else None
    out = {"ENTRY_FILLED": aware(trade.open_time) if trade.open_time else None,
           "BREAKEVEN_ELIGIBLE": None, "TP1_REACHED": None,
           "TP2_REACHED": None, "max_r": None, "min_r": None}
    buy = direction == "BUY"
    if trade.open_time is not None:
        # v4.76 PERF (measured: 451ms mgmt panel on an aging ETH
        # position): every fact below is a monotone latch — a running
        # extreme or a first-bar-where timestamp — so ONE indexed SQL
        # aggregate replays the same closed bars the Python walk did.
        # Same predicate (bar open + 15m <= now), same arithmetic:
        # max_r = (max(high)−entry)/risk for a BUY, mirrored for a SELL;
        # an event time = min(ts) among bars passing its level test.
        from sqlalchemy import case, func

        cutoff = aware(now or utcnow()) - timedelta(minutes=15)
        touch = (lambda lvl: Candle.high >= lvl) if buy else                 (lambda lvl: Candle.low <= lvl)
        be_lvl = (entry + risk if buy else entry - risk) if risk else None
        cols = [func.max(Candle.high), func.min(Candle.low),
                func.min(case((touch(be_lvl), Candle.ts))) if be_lvl is not None
                else func.min(case((Candle.id < 0, Candle.ts))),
                func.min(case((touch(tp1), Candle.ts))) if tp1 is not None
                else func.min(case((Candle.id < 0, Candle.ts))),
                func.min(case((touch(tp2), Candle.ts))) if tp2 is not None
                else func.min(case((Candle.id < 0, Candle.ts)))]
        hi, lo, be_ts, tp1_ts, tp2_ts = (
            db.query(*cols)
            .filter(Candle.symbol == trade.symbol, Candle.tf == "15m",
                    Candle.ts >= aware(trade.open_time),
                    Candle.ts <= cutoff).one())
        if hi is not None:
            if risk:
                out["max_r"] = ((hi - entry) if buy else (entry - lo)) / risk
                out["min_r"] = ((lo - entry) if buy else (entry - hi)) / risk
                if be_ts is not None:
                    out["BREAKEVEN_ELIGIBLE"] = aware(be_ts)
            if tp1_ts is not None:
                out["TP1_REACHED"] = aware(tp1_ts)
            if tp2_ts is not None:
                out["TP2_REACHED"] = aware(tp2_ts)
    # The live judged price counts too, for the first minutes of a
    # position's life before any bar has closed since it opened.
    if price is not None:
        if risk:
            r_now = (price - entry) / risk if buy else (entry - price) / risk
            out["max_r"] = r_now if out["max_r"] is None else max(out["max_r"], r_now)
            out["min_r"] = r_now if out["min_r"] is None else min(out["min_r"], r_now)
            if out["BREAKEVEN_ELIGIBLE"] is None and r_now >= 1.0:
                out["BREAKEVEN_ELIGIBLE"] = aware(now or utcnow())
        for key, lvl in (("TP1_REACHED", tp1), ("TP2_REACHED", tp2)):
            if lvl is not None and out[key] is None and (
                    (price >= lvl) if buy else (price <= lvl)):
                out[key] = aware(now or utcnow())
    out["achieved"] = tuple(k.split("_")[0] for k in
                            ("TP1_REACHED", "TP2_REACHED") if out[k])
    return out


def shadow_sl_candidate(direction: str, entry: float, sl: float | None,
                        events: dict) -> dict | None:
    """v4.68 — the CONCRETE hypothetical the research phase needs
    (spec §4): PROTECT with no number is not replayable.

    Rule BREAKEVEN_AFTER_1R: once the position has been a full R in
    profit and the stop still sits on the losing side of entry, the
    candidate stop is ENTRY. SHADOW ONLY — this desk has no path to the
    broker in any phase, and the candidate is checked against the
    never-widen law before it is even printed: a candidate that would
    move the stop further from price is refused, not shown.
    """
    if sl is None or not events.get("BREAKEVEN_ELIGIBLE"):
        return None
    buy = direction == "BUY"
    if (sl >= entry) if buy else (sl <= entry):
        return None                       # already at/beyond breakeven
    candidate = entry
    # HARD SAFETY RULE (spec §2): BUY new_SL >= old_SL, SELL new_SL <= old_SL.
    if (candidate < sl) if buy else (candidate > sl):
        return None                       # would widen risk — refused
    return {"rule": "BREAKEVEN_AFTER_1R", "old_sl": sl,
            "candidate_sl": candidate, "direction": direction,
            "eligible_at": events["BREAKEVEN_ELIGIBLE"].isoformat(),
            "max_r_seen": round(events["max_r"], 2) if events.get("max_r") is not None else None,
            "status": "SHADOW ONLY — NOT SENT TO BROKER",
            "why": "the position has been a full R in profit and the stop "
                   "still sits on the losing side of entry"}



def shadow_trail_candidate(db: Session, trade: Trade, direction: str,
                           entry: float, sl: float | None, ev: dict,
                           now: datetime | None = None,
                           bars_n: int = 6) -> dict | None:
    """v4.86 — the RUNNER rule, SHADOW ONLY: Shyam's PCE day (SELL 5618,
    first TP 5550, the real move ran to 4445) is the case where a fixed
    first target throws away a trend day. Rule TRAIL_STRUCTURE_AFTER_TP1:
    once TP1 HAS TRADED and the position has seen >=2R, the candidate
    stop is the opposite extreme of the last 6 CLOSED 15m bars — a
    structural trail, recomputed from closed bars only.

    Same iron rails as every shadow rule: judged, journaled, NEVER sent
    to a broker; a candidate that would widen risk is refused before it
    is printed. Whether trailing beats the fixed ladder is exactly what
    the journal exists to measure — this rule proposes, evidence
    decides.
    """
    if sl is None or not ev.get("TP1_REACHED"):
        return None
    if (ev.get("max_r") or 0) < 2.0:
        return None
    buy = direction == "BUY"
    rows = _closed_15m(db, trade.symbol, n=bars_n, now=now)
    if len(rows) < 3:
        return None
    candidate = min(c.low for c in rows) if buy else max(c.high for c in rows)
    # HARD SAFETY (never-widen): BUY new_SL >= old_SL, SELL new_SL <= old_SL.
    if (candidate <= sl) if buy else (candidate >= sl):
        return None
    return {"rule": "TRAIL_STRUCTURE_AFTER_TP1", "old_sl": sl,
            "candidate_sl": candidate, "direction": direction,
            "basis": f"opposite extreme of the last {len(rows)} closed 15m bars",
            "max_r_seen": round(ev["max_r"], 2) if ev.get("max_r") is not None else None,
            "status": "SHADOW ONLY — NOT SENT TO BROKER",
            "why": "TP1 has traded and the position has seen 2R+ — a "
                   "runner; the structural trail is the measured "
                   "alternative to exiting at the first level"}



# v4.87 — RUNNER CLASSIFICATION (Shyam's management addition, verbatim
# contract): TREND MOVE must NOT mean "hold indefinitely", and distance
# alone is NEVER an exit signal. Closed 15m bars only; fixed
# explanations; every transition journaled by emit() with WHAT/WHY/
# RULE/OLD STATE/NEW STATE/TIME (the existing changed-record). SHADOW
# discipline unchanged: suggestions and journal rows, never orders.
RUNNER_EXPLAIN = {
    "TREND_CONTINUING": "Structure remains intact; runner protected "
                        "behind structure.",
    "TREND_WEAKENING": "Momentum/structure weakening; protection "
                       "tightened.",
    "TREND_REVERSAL": "Continuation invalidated; runner exit condition "
                      "confirmed.",
}


def _runner_state(db: Session, trade: Trade, direction: str,
                  ev: dict, now: datetime | None = None) -> dict | None:
    """Classify a PROVEN runner (TP1 traded + >=2R seen) from closed
    bars: the newest closed bar against the prior swing decides.
    - TREND_REVERSAL: the newest closed bar CLOSES beyond the prior
      6-bar opposite extreme (structure break against the trade);
    - TREND_WEAKENING: no new favorable extreme in the last 3 closed
      bars versus the prior window (the run has stalled);
    - TREND_CONTINUING: otherwise.
    Distance from entry appears NOWHERE here — by contract."""
    if not ev.get("TP1_REACHED") or (ev.get("max_r") or 0) < 2.0:
        return None
    rows = _closed_15m(db, trade.symbol, n=10, now=now)
    if len(rows) < 7:
        return None
    buy = direction == "BUY"
    newest, prior = rows[-1], rows[-7:-1]
    swing = min(c.low for c in prior) if buy else max(c.high for c in prior)
    if (newest.close < swing) if buy else (newest.close > swing):
        return {"state": "TREND_REVERSAL", "swing": swing,
                "bar_ts": aware(newest.ts)}
    recent3 = rows[-3:]
    older = rows[-10:-3]
    new_extreme = ((max(c.high for c in recent3) > max(c.high for c in older))
                   if buy else
                   (min(c.low for c in recent3) < min(c.low for c in older)))
    if not new_extreme:
        return {"state": "TREND_WEAKENING", "swing": swing,
                "bar_ts": aware(newest.ts)}
    return {"state": "TREND_CONTINUING", "swing": swing,
            "bar_ts": aware(newest.ts)}


def _price_now(db: Session, symbol: str) -> tuple[float | None, datetime | None, float | None]:
    """Close of the last CLOSED 15m bar, its time, and the 15m ATR.
    Judgements come from closed bars only; the live forming bar belongs to
    the chart's display, never to a rule."""
    rows = _closed_15m(db, symbol)
    if not rows:
        return None, None, None
    return rows[-1].close, aware(rows[-1].ts), atr(rows)


# ------------------------------------------------------------------- origin

def _origin(db: Session, trade: Trade) -> tuple[str, Signal | None]:
    """V7 | V18 | ORPHAN. Decided by the signal actually joined to the
    trade — never guessed from timing or price. No join = a manual trade,
    and that is a fact about the position, not a defect in it."""
    if trade.signal_id:
        sig = db.query(Signal).filter_by(id=trade.signal_id).first()
        if sig is not None:
            return ("V7" if sig.system == "v7" else "V18"), sig
    return "ORPHAN", None


# ---------------------------------------------------------------- structure

def _structural_invalidation(db: Session, symbol: str, direction: str,
                             entry: float, sl: float | None) -> dict | None:
    """The DESK_DERIVED structural level: the nearest ladder level on the
    losing side of entry (below for BUY, above for SELL), from THE level
    engine. Returns None rather than inventing one — an absent structural
    level is honest; a made-up one is a fake thesis."""
    from app.services.brief import level_ladder

    try:
        ladder = level_ladder(db, symbol)
    except Exception:
        log.exception("level ladder unavailable for %s", symbol)
        return None
    buy = direction == "BUY"
    candidates = [l for l in ladder
                  if (l["value"] < entry if buy else l["value"] > entry)
                  and (sl is None or (l["value"] > sl if buy else l["value"] < sl))]
    if not candidates:
        return None
    pick = max(candidates, key=lambda l: l["value"]) if buy else \
        min(candidates, key=lambda l: l["value"])
    return {"value": pick["value"], "name": pick["name"],
            "source": "DESK_DERIVED",
            "engine": pick.get("source", "level ladder"),
            "note": "derived by this desk's level engine for display — "
                    "not the bot's level, and it never feeds a v7 decision"}


def _next_level(db: Session, symbol: str, direction: str, price: float,
                levels: dict, achieved: tuple = ()) -> dict | None:
    """Nearest meaningful level ahead of price in the trade's direction:
    signal levels first (they are facts), then the ladder.

    v4.68 — AN ACHIEVED LEVEL IS NEVER "NEXT". After a retracement TP1
    sits ahead of price again, and the card advertised it as the next
    target although the position had already traded through it. `price`
    is an observation, not a level, and never competes either.
    """
    buy = direction == "BUY"
    named = [(k.upper(), v) for k, v in levels.items()
             if v is not None and k.upper() not in achieved
             and k.upper() != "PRICE"
             and (v > price if buy else v < price)]
    if named:
        lbl, val = min(named, key=lambda kv: abs(kv[1] - price))
        return {"label": lbl, "value": val, "source": "V7_FACT"}
    from app.services.brief import level_ladder

    try:
        ladder = level_ladder(db, symbol)
    except Exception:
        return None
    ahead = [l for l in ladder if (l["value"] > price if buy else l["value"] < price)]
    if not ahead:
        return None
    pick = min(ahead, key=lambda l: abs(l["value"] - price))
    return {"label": pick["name"], "value": pick["value"],
            "source": "DESK_DERIVED"}


# ----------------------------------------------------------------- envelope

def _envelope(*, state: str, action: str, why: list[str],
              invalidation: dict | None, next_level: dict | None,
              levels: dict, position: dict, changed: dict | None,
              rule: str, now: datetime) -> dict:
    """Assemble one message, REFUSING to build an illegal one. This is
    where 'action never renders without why and invalidation' lives — at
    the source, so no template edit can un-enforce it."""
    if action:
        if action not in MGMT_ACTIONS:
            raise RuleViolation(
                f"{action!r} is not a management action. Entry verdicts "
                f"{ENTRY_VERDICTS} belong to v7 and are never emitted here.")
        if not why:
            raise RuleViolation(f"action {action} with no why — refused")
        if not invalidation or invalidation.get("hard") is None:
            raise RuleViolation(
                f"action {action} with no hard invalidation — refused. "
                f"No stop loss means no action can be rendered.")
    if state not in POSITION_STATES and state not in NY_STATES:
        raise RuleViolation(f"unknown state {state!r}")
    return {"state": state, "action": action, "why": why,
            "invalidation": invalidation or {}, "next_level": next_level,
            "levels": levels, "position": position, "changed": changed,
            "created_at": now, "valid_until": now + timedelta(minutes=VALID_MIN),
            "source": "desk", "rule": rule, "evidence": EVIDENCE}


# ------------------------------------------------------------ the rules (v1)

def assess_position(db: Session, trade: Trade, now: datetime | None = None) -> dict:
    """One management judgement for one open position. Deterministic,
    closed bars only, every branch labelled with its rule id."""
    now = now or utcnow()
    origin, sig = _origin(db, trade)
    price, price_at, a = _price_now(db, trade.symbol)
    direction = (trade.direction or "").upper()
    buy = direction == "BUY"
    entry, sl = trade.entry_price, trade.sl
    tp1 = sig.tp1 if sig and sig.tp1 is not None else trade.tp
    tp2 = sig.tp2 if sig else None
    # v4.67 — the judged price rides with the message so the next
    # message can state what MOVED, instead of a hardcoded None.
    levels = {"entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
              "price": price}
    position = {"ticket": trade.ticket, "symbol": trade.symbol,
                "side": direction, "origin": origin,
                "signal_id": sig.signal_id if sig else None}

    def env(state, action, why, nxt=None, rule=RULESET):
        inv = None
        if sl is not None:
            inv = {"hard": sl, "hard_source": "V7_FACT",
                   "hard_note": "the stop loss — price trades there, the "
                                "position closes, the trade is over"}
            struct = _structural_invalidation(db, trade.symbol, direction,
                                              entry, sl)
            if struct:
                inv["structural"] = struct
        # v4.68 — position EVENTS and the SHADOW candidate ride inside the
        # existing `levels` JSON: append-only by contract (new keys pass
        # through), no schema change, and the journal replay sees exactly
        # what the page saw.
        lv = dict(levels)
        try:
            lv["events"] = {k: (v.isoformat() if hasattr(v, "isoformat") else v)
                            for k, v in ev.items()}
            if shadow:
                lv["shadow_action"] = shadow
        except NameError:                        # early-return paths
            pass
        return _envelope(state=state, action=action, why=why,
                         invalidation=inv, next_level=nxt, levels=lv,
                         position=position, changed=None, rule=rule, now=now)

    if price is None:
        return env("ENTRY", "", ["no stored closed candles for "
                                 f"{trade.symbol} — nothing to judge with"])
    if sl is None:
        # No hard invalidation exists, therefore no action CAN render.
        return env("NO_STOP", "",
                   ["this position has no stop loss on the broker",
                    "no hard invalidation exists, so no management action "
                    "can be rendered — that is the rule, not a gap"])

    risk = abs(entry - sl) or None
    r = None
    if risk:
        r = (price - entry) / risk if buy else (entry - price) / risk
    # v4.68 — PERSISTENT POSITION FACTS first, then the rules read them.
    # Lifecycle follows what HAS HAPPENED since the position opened, not
    # where price happens to sit this minute.
    ev = position_events(db, trade, direction, entry, sl, tp1, tp2, now, price)
    nxt = _next_level(db, trade.symbol, direction, price, levels,
                      achieved=ev["achieved"])
    # v4.86 — two shadow rules, staged: the structural TRAIL once a
    # runner is proven (TP1 + 2R), else BREAKEVEN_AFTER_1R. Both refuse
    # to widen; both are journal candidates, never orders.
    shadow = (shadow_trail_candidate(db, trade, direction, entry, sl, ev, now)
              or shadow_sl_candidate(direction, entry, sl, ev))
    dp = f"{price_at:%H:%M} UTC closed bar" if price_at else "closed bar"

    # -- rule mgmt-v1.STOP_THROUGH (v5.21): price is PAST the stop ------
    # Shyam's ETH and GOLD pages both showed an orphan position with the
    # closed price beyond its broker stop ("covered 395% of the distance
    # to the stop") under EXIT_WARNING's text "the hard invalidation is
    # close". It was not close; it had traded. At that point the row's
    # claim to be open is the thing in question, not the trade.
    if r is not None and r <= -1.0:
        # v5.25 — NUMERIC HYGIENE (item 11): the percentage is
        # reproducible from named inputs on the same row, computed from
        # the exact stored values (never from rounded display strings).
        beyond = (sl - price) if buy else (price - sl)
        levels["stop_through"] = {
            "ticket": trade.ticket, "fill_price": entry,
            "initial_stop": sl, "current_broker_stop": sl,
            "current_price": price, "price_bar_ts": (price_at.isoformat()
                                                    if price_at else None),
            "risk_distance": round(risk, 6),
            "distance_beyond_stop": round(beyond, 6),
            "pct_of_risk_beyond": round((abs(r) - 1) * 100, 1),
            "formula": "distance_beyond_stop ÷ risk_distance × 100"}
        return env("STOP_THROUGH", "EXIT",
                   [f"price {price} is {abs(r) - 1:.0%} of the risk BEYOND "
                    f"the broker stop {sl} ({dp})",
                    f"inputs: fill {entry} · stop {sl} · price {price} · "
                    f"risk {risk:.5g} · beyond {beyond:.5g} → "
                    f"{beyond / risk * 100:.1f}% (ticket {trade.ticket or 'none'})",
                    "a stop that did not fire is not a stop: either the "
                    "broker already closed this ticket and the platform was "
                    "not told (this row is stale), or the stop is not where "
                    "the row says — verify the ticket in MT5; nothing here "
                    "can",
                    "if it is genuinely still open past its stop, EXIT is "
                    "the rule's answer"], nxt)
    # -- rule mgmt-v1.EXIT_WARNING: most of the way to the stop ----------
    if r is not None and r <= -0.5:
        return env("WARNING", "EXIT_WARNING",
                   [f"price {price} has covered {abs(r):.0%} of the distance "
                    f"to the stop ({dp})",
                    "the hard invalidation is close; deciding before it "
                    "trades is the whole point of watching"], nxt)
    # -- rule mgmt-v1.RUNNER (v4.87): a PROVEN runner is classified, not
    # parked at "TP1" forever. Closed bars decide; distance never does.
    runner = _runner_state(db, trade, direction, ev, now)
    if runner is not None:
        rs = runner["state"]
        px_sw = runner["swing"]
        if rs == "TREND_REVERSAL":
            return env(rs, "EXIT_RUNNER",
                       [RUNNER_EXPLAIN[rs],
                        f"the {runner['bar_ts']:%H:%M} UTC closed bar closed "
                        f"beyond the prior structure at {px_sw}",
                        "distance alone is never an exit signal — structure "
                        "ending the trend is; it just did"], nxt)
        if rs == "TREND_WEAKENING":
            shadow = (shadow_trail_candidate(db, trade, direction, entry, sl,
                                             ev, now, bars_n=3) or shadow)
            return env(rs, "PROTECT_TIGHT",
                       [RUNNER_EXPLAIN[rs],
                        f"no new favorable extreme in the last 3 closed bars; "
                        f"prior structure at {px_sw}",
                        "the tighter 3-bar trail is the shadow candidate — "
                        "SHADOW ONLY, journaled, never sent"], nxt)
        return env(rs, "TRAIL_STRUCTURE",
                   [RUNNER_EXPLAIN[rs],
                    f"prior structure at {px_sw}; the 6-bar trail rides "
                    f"behind it as the shadow candidate",
                    "distance from entry is not an exit signal — only a "
                    "structure break ends a runner"], nxt)
    # -- rule mgmt-v1.TP1: first level traded ----------------------------
    tp1_at = ev["TP1_REACHED"]
    if tp1_at is not None:
        return env("TP1", "TP1",
                   [f"TP1 {tp1} traded at {tp1_at:%d %b %H:%M} UTC — LATCHED: "
                    f"a level that has traded cannot un-trade",
                    "a level was reached — what happens next is a decision, "
                    "not an automation"],
                   {"label": "TP2", "value": tp2, "source": "V7_FACT"}
                   if tp2 is not None else nxt)
    # -- rule mgmt-v1.PROTECT: one full R in profit, stop still at risk --
    if r is not None and r >= 1.0 and ((sl < entry) if buy else (sl > entry)):
        why = [f"price {price} is {r:.1f}R in profit ({dp})",
               f"the stop still sits {abs(entry - sl)} away on the "
               f"losing side of entry"]
        if shadow:
            why.append(f"SHADOW CANDIDATE ({shadow['rule']}): move SL "
                       f"{shadow['old_sl']} → {shadow['candidate_sl']} — "
                       f"{shadow['status']}")
        why.append("SUGGESTION ONLY: a human's hand moves the stop — this "
                   "desk has no path to the broker")
        return env("IN_PROFIT", "PROTECT", why, nxt)
    # -- rule mgmt-v1.BREAKEVEN: stop already moved to entry -------------
    if risk and abs(sl - entry) <= risk * 0.1:
        return env("BREAKEVEN", "HOLD",
                   [f"stop is at entry — the position is free ({dp})",
                    "thesis intact until the hard invalidation trades"], nxt)
    # -- rule mgmt-v1.HOLD: nothing triggered ----------------------------
    # MONOTONIC LIFECYCLE (spec §3): a position that HAS been in profit
    # does not walk back to ENTRY because price dipped. The stage reads
    # the best excursion since open (a persistent fact); the current R
    # is still stated in the why, so nothing is hidden.
    been_in_profit = (ev.get("max_r") or 0) > 0.25
    return env("IN_PROFIT" if been_in_profit else "ENTRY", "HOLD",
               [f"price {price}, {'%.1fR' % r if r is not None else 'R unknown'} "
                f"({dp})",
                f"best excursion since open: {ev['max_r']:.1f}R"
                if ev.get("max_r") is not None else "excursion unknown",
                "no management trigger has fired; the thesis stands until "
                "the invalidation trades"], nxt)


# ----------------------------------------------------------------- NY column



# v4.81 — WHAT THE STATE MEANS, in plain words. Shyam on RETEST: "can
# tell some more clear mean". A state name is jargon until the sentence
# under it teaches the mechanic; fixed text, one per state, so the
# vocabulary is learnable and never improvises.
NY_MEANING = {
    "WATCH": "The market has not chosen a side yet. The morning range is "
             "the battlefield: above it buyers win, below it sellers win, "
             "inside it nobody has won.",
    "BREAKOUT_DEVELOPING": "One candle closed outside the range. One candle "
             "can lie — a second close the same way is needed before the "
             "break is believed.",
    "BREAKOUT_CONFIRMED": "The range broke for real: consecutive closes "
             "outside. The market picked a direction, and the broken line "
             "switches roles — an old floor becomes the ceiling, an old "
             "ceiling becomes the floor.",
    "RETEST": "Price broke OUT of the range and is now coming BACK to touch "
             "the broken line. This touch is the exam: if the line rejects "
             "price (it bounces away in the breakout direction), the break "
             "was honest and the move can continue. If price closes back "
             "through the line, the break was a trap.",
    "CONTINUATION": "The retest held and price pushed on in the breakout "
             "direction — the classic sequence (break → retest → go) is "
             "complete.",
    "FAILED_BREAKOUT": "Price poked outside the range and was pushed "
             "straight back inside. Whoever chased the poke is trapped; "
             "their exits often fuel a move toward the other side of the "
             "range.",
    "REVERSAL": "The market broke one way, then closed through the OTHER "
             "side. The first move was wrong-footed; momentum has flipped.",
    "HIGH_NEWS_RISK": "A high-impact release is minutes away. Price around "
             "news jumps and whipsaws — let the event print, then read the "
             "structure it leaves behind.",
    "WAIT": "The New York session has not opened yet — the pre-NY range is "
             "still being built.",
    "NO_TRADE": "This market is closed or outside its judged window — "
             "there is nothing to read.",
    "BACK_IN_RANGE": "The range broke for real, price came back — and kept "
             "coming: it closed back inside the range by more than half an "
             "ATR. The retest failed; the breakout has been rejected and "
             "the edge that broke is no longer a reference. A new break "
             "needs two closes again.",
    "EXPIRED": "The New York session is over. The last state is kept as "
             "history — it describes what the session did, never what the "
             "market is doing now.",
}

def _ny_next(state: str, hi, lo, direction: int, symbol: str) -> list[dict]:
    """The state machine's OWN transition table, said out loud: each line
    is IF <closed 15m event> → <the state this machine would enter>.
    Deterministic, level-anchored, recomputed with the state every
    closed bar. It never says which branch WILL happen — it names every
    exit, because that is all closed bars can honestly promise."""
    if hi is None or lo is None:
        return []
    h, l = px(hi, symbol), px(lo, symbol)
    up = direction > 0
    edge, other = (h, l) if up else (l, h)
    word = "above" if up else "below"
    back = "below" if up else "above"
    table = {
        "WATCH": [
            {"if": f"a 15m closes above {h}", "then": "BREAKOUT_DEVELOPING up — a second close confirms"},
            {"if": f"a 15m closes below {l}", "then": "BREAKOUT_DEVELOPING down — a second close confirms"},
            {"if": "neither edge breaks", "then": f"range continues — expect rotation inside {l}–{h}"}],
        "BREAKOUT_DEVELOPING": [
            {"if": f"the next 15m closes {word} the range again", "then": f"BREAKOUT_CONFIRMED {'up' if up else 'down'}"},
            {"if": "it closes back inside the range", "then": f"FAILED_BREAKOUT — a trap; trapped traders often fuel rotation toward {other}"}],
        "BREAKOUT_CONFIRMED": [
            {"if": f"closes keep holding {word} {edge}", "then": "continuation — the break is working"},
            {"if": f"price returns to within 0.5 ATR of {edge}", "then": "RETEST — the decision point: hold = continuation, reclaim = the break is failing"},
            {"if": f"a 15m closes through the OTHER edge {other}", "then": "REVERSAL — momentum flipped"}],
        "RETEST": [
            {"if": f"the retest holds and a 15m closes {word} {edge} again", "then": "CONTINUATION — the classic sequence completed"},
            {"if": f"a 15m closes within 0.5 ATR of {edge} again", "then": "RETEST — re-evaluated on that bar, never remembered from this one"},
            {"if": f"a 15m closes more than 0.5 ATR back inside the range", "then": "BACK_IN_RANGE — the retest failed, the breakout is rejected"}],
        "BACK_IN_RANGE": [
            {"if": f"a 15m closes above {h}", "then": "BREAKOUT_DEVELOPING up — the ladder restarts, two closes confirm"},
            {"if": f"a 15m closes below {l}", "then": "BREAKOUT_DEVELOPING down — the ladder restarts, two closes confirm"},
            {"if": "closes stay inside the range", "then": f"BACK_IN_RANGE holds — rotation inside {l}–{h}"}],
        "EXPIRED": [
            {"if": f"{NY_OPEN_H:02d}:00 New York time arrives tomorrow", "then": "a new pre-NY range is measured; nothing from this session carries over"}],
        "CONTINUATION": [
            {"if": f"closes stay {word} {edge}", "then": "the move keeps its trust"},
            {"if": f"a 15m closes back within 0.5 ATR of {edge}", "then": "RETEST — the retest question reopens"},
            {"if": f"a 15m closes more than 0.5 ATR back inside the range", "then": "BACK_IN_RANGE — the move is rejected"}],
        "FAILED_BREAKOUT": [
            {"if": f"rotation reaches the other edge {other}", "then": "the trap played out — watch that edge's own break"},
            {"if": "a fresh closed break of either edge", "then": "the breakout ladder restarts"}],
        "REVERSAL": [
            {"if": f"closes hold beyond {other}", "then": "the reversal is the new move — treat that edge as the reference"},
            {"if": "price returns inside the range", "then": "back to WATCH — nobody won"}],
        "HIGH_NEWS_RISK": [
            {"if": "the event fires", "then": "event playbook: do not trade the first candle → wait for 15m structure → retest → then evaluate normally"}],
        # v4.97 — WAIT is the pre-NY state: the block vanished exactly
        # when Shyam was watching the clock for the open. The range is
        # still being built, so the branches are about the OPEN itself.
        "WAIT": [
            {"if": "13:00 UTC arrives", "then": f"the pre-NY range freezes (forming now around {l}–{h}) and the session state becomes WATCH"},
            {"if": "price is inside that range at the open", "then": "WATCH — neither side has won; the edges become the battlefield"},
            {"if": "price is already beyond an edge at the open", "then": "the first closed 15m bar decides: a close outside starts BREAKOUT_DEVELOPING"}],
        "NO_TRADE": [
            {"if": "the market reopens", "then": "the pre-NY range rebuilds from closed bars; nothing is judged until then"}],
    }
    return table.get(state, [])

def ny_state(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """Never raises, never returns nothing. Any failure becomes a FAULT
    state carrying its reason, because the page must be able to render
    something in every case (v4.33 — "render the reason, never the
    absence")."""
    now = now or utcnow()
    try:
        res = _ny_state(db, symbol, now)
        res.setdefault("meaning", NY_MEANING.get(res.get("state")))
        return res
    except Exception as exc:                     # noqa: BLE001 - state, not crash
        log.exception("NY state failed for %s", symbol)
        return {"symbol": symbol, "rule": NY_RULESET, "evidence": EVIDENCE,
                "created_at": now,
                "valid_until": now + timedelta(minutes=VALID_MIN),
                "as_of": now, "last_closed_bar_ts": None,
                "last_closed_bar_close_ts": None, "bar_clock": None,
                "last_closed_bar_age_min": None,
                "range_high": None, "range_low": None, "state": "FAULT",
                "side": None, "level": None, "phase": "FAULT",
                "facts": None, "timeline": [], "session_window": None,
                "detail": f"could not compute a NY state: "
                          f"{type(exc).__name__}: {str(exc)[:160]}"}


def _ny_state(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """The NY column: one deterministic state for the New York session,
    from closed 15m bars, judged by ny-v2 (services/session_state) over
    the canonical window (services/session_window).

    v5.25 — RECOMPUTED FROM AN IMMUTABLE FACT PACK ON EVERY CLOSED BAR.
    ny-v1 carried `state` forward through the walk and only some bars
    could change it; a close 3 ATR back inside the range after a retest
    changed nothing, so RETEST survived. Every bar now yields its own
    observation (range, edge, close, ATR + vintage, distance, phase,
    explanation) and the envelope below is rendered from the LAST one.
    The whole per-bar timeline rides along, so "recorded per closed 15m
    bar" is true rather than asserted."""
    from app.services.event_window import event_window
    from app.services.session_state import (atr_series, check_all,
                                            display_state, walk)
    from app.services.session_window import (ny_window, pre_range,
                                             session_bars)

    now = now or utcnow()
    win = ny_window(now)
    last = _closed_15m(db, symbol, n=1, now=now)
    last_ts = aware(last[-1].ts) if last else None
    base = {"symbol": symbol, "rule": NY_RULESET, "evidence": EVIDENCE,
            "created_at": now, "valid_until": now + timedelta(minutes=VALID_MIN),
            "as_of": now, "last_closed_bar_ts": last_ts,
            "last_closed_bar_close_ts": (last_ts + timedelta(minutes=15)
                                         if last_ts else None),
            "bar_clock": bar_age(last_ts, "15m", now) if last_ts else None,
            "last_closed_bar_age_min": (
                int((now - (last_ts + timedelta(minutes=15))).total_seconds()
                    // 60) if last_ts else None),
            "range_high": None, "range_low": None, "detail": "",
            "side": None, "level": None,
            # v5.25 — the canonical facts every page reads from here
            "phase": None, "facts": None, "timeline": [],
            "session_window": win, "pre_range": None,
            "news_overlay": None, "invariant_failures": []}
    ms = market_status(symbol, now)
    if not ms["open"]:
        return {**base, "state": "NO_TRADE", "phase": "NO_TRADE",
                "detail": ms["why"]}

    # the canonical event window (item 14) — the SAME ±30m every page reads
    evw = event_window(db, symbol, now)
    base["news_overlay"] = evw

    if win["phase"] == "PRE":
        mins = int((win["open_ts"] - now).total_seconds() // 60)
        pre_so_far = _closed_15m(db, symbol, n=PRE_RANGE_BARS, now=now)
        p_hi = max((c.high for c in pre_so_far), default=None)
        p_lo = min((c.low for c in pre_so_far), default=None)
        return {**base, "state": "WAIT", "phase": "PRE_SESSION",
                "detail": f"NY opens {win['open_ts']:%H:%M} UTC — in "
                          f"{mins // 60}h {mins % 60:02d}m",
                "range_high": p_hi, "range_low": p_lo,
                "next": _ny_next("WAIT", p_hi, p_lo, 1, symbol)}

    rows = _closed_15m(db, symbol, n=PRE_RANGE_BARS + 40 + 20, now=now)
    if not rows:
        return {**base, "state": "FAULT", "phase": "FAULT",
                "detail": f"no stored 15m candles for {symbol} in the NY "
                          f"window — the range cannot be measured, so no "
                          f"state is claimed"}
    pr = pre_range(rows, win)
    base["pre_range"] = pr
    if not pr["complete"]:
        state = "EXPIRED" if win["phase"] == "POST" else "WATCH"
        text = (f"only {pr['bars']} of {PRE_RANGE_BARS} pre-NY 15m bars stored "
                f"({pr['definition']}; newest stored {aware(rows[-1].ts):%H:%M} "
                f"UTC) — range not measurable")
        if state == "EXPIRED":
            text = (f"NY closed at {win['close_ts']:%H:%M} UTC — {text} — "
                    f"next session opens {win['open_ts']:%H:%M} UTC")
        return {**base, "state": state, "phase": "EXPIRED" if state == "EXPIRED" else "NO_BREAKOUT",
                "detail": text}
    hi, lo = pr["high"], pr["low"]
    base.update(range_high=hi, range_low=lo)

    # per-bar ATR: the ATR that EXISTED at each bar, never a newer one
    series = atr_series(rows)
    idx = {aware(c.ts): i for i, c in enumerate(rows)}
    sess = session_bars(rows, win)
    bars = []
    for c in sess:
        i = idx[aware(c.ts)]
        a, nbars = series[i]
        bars.append({"ts": aware(c.ts), "close": float(c.close), "atr": a,
                     "atr_vintage_ts": aware(c.ts), "atr_bars": nbars})
    observations = walk(hi, lo, bars)
    failures = check_all(observations)
    if failures:
        log.error("ny-v2 invariant failures for %s: %s", symbol, failures)
    timeline = [{"t": o["bar_open_ts"].strftime("%H:%M"),
                 "close_t": o["bar_close_ts"].strftime("%H:%M"),
                 "phase": o["phase"], "state": display_state(o)[0],
                 "side": o["side"], "close": o["close"],
                 "distance_atr": o["distance_atr"], "atr": o["atr"],
                 "explanation": o["explanation"]} for o in observations]

    if win["phase"] == "POST":
        final = observations[-1] if observations else None
        fstate = display_state(final)[0] if final else "WATCH"
        return {**base, "state": "EXPIRED", "phase": "EXPIRED",
                "final_phase": final["phase"] if final else "NO_BREAKOUT",
                "final_state": fstate, "facts": final, "timeline": timeline,
                "level": final["broken_edge"] if final else None,
                "detail": (f"NY closed at {win['close_ts']:%H:%M} UTC — final "
                           f"state was {fstate}"
                           + (f" · {final['explanation']}" if final else "")
                           + f" · next session opens {win['open_ts']:%H:%M} UTC"),
                "next": _ny_next("EXPIRED", hi, lo, 1, symbol),
                "invariant_failures": failures}

    if not observations:
        return {**base, "state": "WATCH", "phase": "NO_BREAKOUT",
                "detail": f"inside the pre-NY range {lo}–{hi} — no closed NY "
                          f"bar yet",
                "timeline": [], "next": _ny_next("WATCH", hi, lo, 1, symbol),
                "invariant_failures": failures}
    o = observations[-1]
    state, side = display_state(o)
    sign = 1 if o["breakout_direction"] == "UP" else -1 if o["breakout_direction"] == "DOWN" else 1
    out = {**base, "state": state, "phase": o["phase"], "detail": o["explanation"],
           "side": side, "level": o["broken_edge"],
           "facts": o, "timeline": timeline,
           "next": _ny_next(state, hi, lo, sign, symbol),
           "invariant_failures": failures}
    # HIGH_NEWS_RISK is an OVERLAY on the structural state, from the
    # canonical ±EVENT_MIN window: the breakout facts stay intact
    # underneath, so the page never loses the range while a release
    # prints (ny-v1 threw the whole walk away for the news word).
    if evw.get("in_event_window"):
        out.update(state="HIGH_NEWS_RISK",
                   detail=f"high-impact event within {evw['windows']['event_min']} "
                          f"minutes: {evw['event']['title']} — structural "
                          f"phase {o['phase']} underneath: {o['explanation']}",
                   next=_ny_next("HIGH_NEWS_RISK", hi, lo, 1, symbol))
    return out


# ------------------------------------------------------------------ journal

def emit(db: Session, now: datetime | None = None) -> int:
    """Judge every open position and JOURNAL what changed. A message is a
    new row only when state or action moved — re-saying the same thing
    every minute would bury the changes the journal exists to show."""
    now = now or utcnow()
    written = 0
    for trade in db.query(Trade).filter(Trade.status == "open").all():
        try:
            msg = assess_position(db, trade, now=now)
        except RuleViolation:
            log.exception("rule violation for ticket %s — not journaled",
                          trade.ticket)
            continue
        last = (db.query(DeskMessage)
                .filter_by(ticket=trade.ticket or str(trade.id))
                .order_by(DeskMessage.created_at.desc()).first())
        if last and last.state == msg["state"] and last.action == msg["action"]:
            continue
        changed = None
        if last:
            prev_px = (last.levels or {}).get("price")
            cur_px = (msg["levels"] or {}).get("price")
            changed = {"from": {"state": last.state, "action": last.action},
                       "reason": "state or action moved since the last message"}
            # An UNKNOWN delta is omitted, never rendered as "None" —
            # pre-v4.67 messages stored no price, and a null wearing a
            # field name reads like a measurement that came out empty.
            if isinstance(prev_px, (int, float)) and isinstance(cur_px, (int, float)):
                changed["price_delta"] = round(cur_px - prev_px, 5)
        db.add(DeskMessage(
            ticket=trade.ticket or str(trade.id), symbol=trade.symbol,
            origin=msg["position"]["origin"], state=msg["state"],
            action=msg["action"], why=msg["why"],
            invalidation=msg["invalidation"], next_level=msg["next_level"],
            levels=msg["levels"], position=msg["position"], changed=changed,
            source=msg["source"], rule=msg["rule"], evidence=msg["evidence"],
            created_at=now, valid_until=msg["valid_until"]))
        written += 1
    if written:
        db.commit()
    return written


def panel(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """Read model for the page: live judgement per open position on this
    symbol (computed fresh — the journal records, the panel shows), plus
    the NY column, plus EXPIRED enforcement for anything stale."""
    now = now or utcnow()
    positions = []
    for trade in (db.query(Trade)
                  .filter(Trade.status == "open", Trade.symbol == symbol)
                  .order_by(Trade.open_time.desc()).all()):
        try:
            msg = assess_position(db, trade, now=now)
        except RuleViolation as exc:
            log.exception("panel rule violation for %s", trade.ticket)
            msg = {"state": "ENTRY", "action": "", "why": [str(exc)],
                   "invalidation": {}, "next_level": None,
                   "levels": {}, "position": {"ticket": trade.ticket,
                                              "symbol": trade.symbol,
                                              "side": trade.direction,
                                              "origin": "ORPHAN"},
                   "changed": None, "created_at": now,
                   "valid_until": now, "source": "desk", "rule": RULESET,
                   "evidence": EVIDENCE}
        msg["expired"] = aware(msg["valid_until"]) < now
        positions.append(msg)
    ny = ny_state(db, symbol, now=now)
    ny["expired"] = aware(ny["valid_until"]) < now
    # v5.09/A2+A3 — the tier and the earnings absence ride INSIDE the ny
    # envelope so they reach every page that already renders it, rather
    # than every route having to remember to pass two more names. Both
    # are NOT_APPLICABLE for anything that is not a single stock.
    from app.services.market_time import earnings_state, liquidity_tier
    ny["tier"] = liquidity_tier(symbol, now)
    ny["earnings"] = earnings_state(db, symbol)
    try:
        journal_n = db.query(DeskMessage).filter_by(symbol=symbol).count()
    except Exception:                            # noqa: BLE001
        log.exception("desk_messages count failed (table missing?)")
        journal_n = 0
    return {"positions": positions, "ny": ny, "journal_n": journal_n}

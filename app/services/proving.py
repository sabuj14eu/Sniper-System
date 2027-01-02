"""🧭 PROVING GROUND (v5.326; rule `proving-v3` since 5.328) — where each strategy stands, judged by its own record, by itself.

WHY THIS EXISTS. Shyam, 2 Jan 2027: "I want SignalMesh to become a fully autonomous market intelligence, validation
and trading decision system … automatic validation, automatic strategy selection … automatically suspend a strategy
when its validation or risk conditions deteriorate. It must never silently resume a suspended strategy", and then:
"What you think better for signalmash do that please". This is step 1 of `docs/AUTONOMOUS_SYSTEM_PLAN.md`: the part
every later step stands on. It decides NOTHING about a trade. It decides what a RECORD is worth.

WHAT IT READS. A SOURCE hands over, per strategy and asset, the scored observations in the order they happened,
each with its result in R. Two sources exist, both the paper lanes (`lane_observations`) counted by PLANS exactly
as `lane_cells.compute_plans` counts them (one entry level = one plan, its first resolved fill speaks):
  paper-lane-r2  every lane engine as lane-resolve-v2 scored it — the stricter record, the one to judge by;
  paper-lane     the v1 engines as lane-resolve-v1 scored them — kept beside it, and known to flatter.
A new source is one function in `SOURCES`; nothing below it changes. A source that cannot be read costs itself only.

HIS THREE STAGES, word for word:
  under 20 scored observations  INSUFFICIENT EVIDENCE — trading prohibited
  20 to 99                      PROVISIONAL — performance is printed, nothing is assumed, the record goes on
  100 or more                   REVIEW — passes only on ALL of the criteria below, never on the count

THE REVIEW, every number fixed before the first row was read (changing one is a new rule name):
  1. costs are KNOWN. The lanes' R carries no cost (lane-resolve-v1). The cost of a plan is the spread of the bar
     it was born on — MT5 POINTS, as the reporter stores them on the candle — times the broker's point size
     (`macro_reactions.point_size`, which names its source), over the distance from entry to stop. One spread a
     round trip. The unit's median is taken off every plan. No candle spread, or no point size: NOT KNOWN, and
     NOT KNOWN refuses. A bar that says 0 points states NO cost (where the broker shows no spread the cost is
     a commission, which is not in the data; and a stored 0 is as often "not kept"): such a plan is left out of
     the median, and a unit with fewer than COST_MIN_N plans that state a spread has a cost that is NOT KNOWN.
     (History of this rule: `proving-v1`, 5.326, read the lane row's `spread` as a price — it is points; the box
     printed "SOL cost 2107R". `proving-v2`, 5.327, read the bar's points but counted a 0 as a cost of zero
     inside the median. Their rows stay stored and are shown nowhere; nothing of them was read by a decision.)
  2. the OLDEST 80 % of the plans: the whole 90 % interval of the net expectancy is above zero;
  3. the NEWEST 20 % of the plans, which rule 2 did not see: at least 20 of them, and their net mean above zero;
  4. the worst fall of the summed net R, from a peak, inside the newest DD_WINDOW plans is at most MAX_DD_R.
     (Over a whole long record the worst fall only grows with its length, so a lifetime limit would fail every
     strategy that lived long enough. A window measures the strategy as it is now.)
  5. the plans were born on at least DAYS_FLOOR different days (the lanes' own floor);
  6. the newest result is at most STALE_DAYS old (a record that stopped cannot be watched).
A unit that passes reads PASSED ON PAPER. That is NOT permission to trade: CLAUDE.md, EVIDENCE AUTHORITY — "paper
lanes are a hypothesis generator, never a gate authority … two independent populations agreeing is the standard".
`trading_eligible` therefore answers NO for every unit until a second population is connected, and says so.

SUSPENSION, automatic: a unit that PASSED and no longer meets the review, or whose last RECENT_N plans read
NEGATIVE by the platform's own interval verdict, becomes SUSPENDED. RECOVERY, never silent: at least RECOVER_N
plans resolved AFTER the suspension, their net mean above zero, and the whole review passed again. Each change of
state is a row of `proving_events` with the numbers it was decided on.

WHAT LOOKING AGAIN COSTS, said on the page: many units are judged, every hour. Rule 2 alone lets about one unit in
twenty pass by luck; rule 3 about halves that. The expected number of lucky passes is printed beside the real count.

WHAT IT IS NOT. Not a signal, not a gate, not an order. It imports nothing that plans, gates or sends, and a test
fails when something that does imports it.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.services.market_time import aware

log = logging.getLogger(__name__)

RULE = "proving-v3"
N_PROVISIONAL, N_REVIEW = 20, 100      # his stages
SEARCH_SHARE = 0.8                     # rule 2 reads the oldest 80 %; rule 3 the newest 20 %
TAIL_MIN = 20                          # the newest part must itself be more than luck
MAX_DD_R = 20.0                        # at 0.5 % of equity a trade (his limit) twenty R is ten percent of the account
DD_WINDOW = 200                        # the worst fall is looked for inside the newest 200 plans
DAYS_FLOOR = 20                        # lane_cells.DAYS_FLOOR: plans of one stretch of market are not independent
STALE_DAYS = 14
RECENT_N = 30                          # the window that can suspend a passed unit
RECOVER_N = 20                         # new plans needed after a suspension
COST_MIN_N = 20                        # fewer plans with a stated spread than this: the cost is NOT KNOWN
EVERY_S = 3600                         # the sweeper looks once an hour
LUCK_RATE = 0.05 * 0.5                 # rule 2 at a 90 % two-sided interval (5 % above), rule 3 about a coin

INSUFFICIENT, PROVISIONAL = "INSUFFICIENT EVIDENCE", "PROVISIONAL"
FAILED, PASSED, SUSPENDED = "REVIEW FAILED", "PASSED ON PAPER", "SUSPENDED"
STATES = (INSUFFICIENT, PROVISIONAL, FAILED, PASSED, SUSPENDED)
STAGE = {INSUFFICIENT: "stage 1 — under 20 scored observations: trading prohibited",
         PROVISIONAL: "stage 2 — 20 to 99: provisional, nothing is assumed, the record goes on",
         FAILED: "stage 3 — 100 or more, reviewed: not passed",
         PASSED: "stage 3 — 100 or more, reviewed: passed on paper (not permission to trade)",
         SUSPENDED: "suspended — it does not resume without meeting the recovery rule"}
AUTHORITY = ("a verdict about a RECORD, made by printed rules. It is not a signal and not permission to trade: "
             "no plan, gate, lane, engine or order reads it")
NOT_ELIGIBLE = ("paper lanes are never a gate authority (CLAUDE.md, EVIDENCE AUTHORITY): a second, independent "
                "population must agree, and none is connected to this rule yet")


# ── the sources: each hands over {(strategy, symbol): [(when, R, cost in R or None), …]} oldest first ──────────
def _lane_plans(db: Session, notes: dict | None, second_reading: bool) -> dict:
    """Lane plans with their result and their cost. ONE query shape for both readings of the lane tape.

    A plan = one ENTRY level inside engine x symbol x structure x side; the FIRST resolved fill speaks (the
    definition of `lane_cells.compute_plans`).
    The cost of a plan: the spread of the candle of the plan's first bar (MT5 points) x the point size / the
    stop distance. A bar that says 0 points does NOT state a cost (5.328: on the box XRP's median was 0 points
    while its newest bar said 21 — a stored 0 is "not kept" as often as "free"), so it is None, like a missing
    bar. The lane row's own `spread` column is NOT read: it holds points from a candle or a price from a
    heartbeat, and a row does not say which. `notes`, when given, is filled with {symbol: its point size and
    where that comes from}."""
    from sqlalchemy import and_, func

    from app.models.trading import Candle as C, LaneObservation as L
    from app.services.lane_cells import FILLED
    from app.services.lane_words import V2_LANE_ENGINES
    from app.services.macro_reactions import point_size

    if second_reading:
        word, res, who = L.outcome_v2, L.outcome_r_v2, ()
    else:
        word, res, who = L.outcome, L.outcome_r, (L.engine.notin_(V2_LANE_ENGINES),)
    filled = who + (L.decision.in_(("BUY", "SELL")), word.in_(FILLED), res.isnot(None))
    plan = (db.query(L.engine.label("engine"), L.symbol.label("symbol"), L.structure.label("structure"),
                     L.decision.label("decision"), L.entry.label("entry"), func.min(L.bar_ts).label("first_ts"))
            .filter(*filled).group_by(L.engine, L.symbol, L.structure, L.decision, L.entry).subquery())
    rows = (db.query(plan.c.engine, plan.c.symbol, plan.c.first_ts, res, L.entry, L.sl, C.spread)
            .join(L, and_(L.engine == plan.c.engine, L.symbol == plan.c.symbol, L.bar_ts == plan.c.first_ts))
            .outerjoin(C, and_(C.symbol == L.symbol, C.tf == L.tf, C.ts == L.bar_ts))
            .all())
    points: dict = {}
    out: dict = {}
    for engine, symbol, ts, r, entry, sl, spread_pts in rows:
        if symbol not in points:
            points[symbol] = point_size(db, symbol)
            if notes is not None:
                notes[symbol] = {"point": points[symbol][0], "source": points[symbol][1]}
        point = points[symbol][0]
        risk = abs(float(entry) - float(sl)) if entry is not None and sl is not None else 0.0
        stated = spread_pts is not None and float(spread_pts) > 0
        cost = (float(spread_pts) * point / risk) if stated and point and risk > 0 else None
        out.setdefault((engine, symbol), []).append((aware(ts), float(r), cost))
    for series in out.values():
        series.sort(key=lambda x: x[0])
    return out


def paper_lane_series(db: Session, notes: dict | None = None) -> dict:
    """FIRST READING: the v1 engines as lane-resolve-v1 scored them — the same rows as `lane_cells.compute_plans`.
    Known to flatter: that rule may credit a take-profit on the bar that fills the limit (FIVE_CHECKS of
    2 Dec 2026: 1,830 of 16,252 wins were on the fill bar, 993 of them shown false by the minute bars)."""
    return _lane_plans(db, notes, second_reading=False)


def paper_lane_series_r2(db: Session, notes: dict | None = None) -> dict:
    """SECOND READING (5.328): every lane engine, v1 and v2, as lane-resolve-v2 scored it — the target is not
    counted on the fill bar, and a row is scored only when its window has closed. This is the stricter record
    and the one to judge by. Empty when the v2 columns are not in this database (never a crash)."""
    from app.services.collector_v2 import v2_columns_present

    if not v2_columns_present(db):
        return {}
    return _lane_plans(db, notes, second_reading=True)


SOURCES = {
    "paper-lane-r2": {"series": paper_lane_series_r2, "unit": "plans",
                      "what": "SECOND READING, the stricter one: every lane engine (v1 and v2) as lane-resolve-v2 "
                              "scored it — the target is not counted on the bar that fills the limit. Cost: the "
                              "spread of the plan's own bar (MT5 points x the broker's point size). Commission is "
                              "not in the data"},
    "paper-lane": {"series": paper_lane_series, "unit": "plans",
                   "what": "FIRST READING: the v1 engines as lane-resolve-v1 scored them. It flatters: a target on "
                           "the fill bar counts as a win there. Same cost"},
}


# ── the arithmetic (pure) ────────────────────────────────────────────────────────────────────────────────────
def _mean_sd(xs: list[float]) -> tuple[float | None, float | None]:
    n = len(xs)
    if not n:
        return None, None
    m = sum(xs) / n
    sd = (sum((x - m) ** 2 for x in xs) / (n - 1)) ** 0.5 if n >= 2 else None
    return m, sd


def _interval(xs: list[float]) -> dict:
    """The platform's own interval verdict (evidence-verdict-v2, 90 %) on a list of results."""
    from app.services.verdict import evidence_verdict_v2

    m, sd = _mean_sd(xs)
    v = evidence_verdict_v2(m, sd, len(xs))
    return {"n": len(xs), "mean": round(m, 3) if m is not None else None, "lo": v["lo_r"], "hi": v["hi_r"],
            "word": v["verdict"]}


def max_drawdown(xs: list[float]) -> float:
    """The worst fall of the running sum from any earlier peak (0 counts as a peak). In R, positive."""
    peak = total = worst = 0.0
    for x in xs:
        total += x
        peak = max(peak, total)
        worst = max(worst, peak - total)
    return round(worst, 2)


def _median(xs: list[float]) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    mid = len(s) // 2
    return s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2


def measure(series: list[tuple], now: datetime, since_n: int | None = None) -> dict:
    """Everything the review needs from one unit's record. `series`: (when, R, cost in R or None), oldest first.
    `since_n`: the count at which the unit was suspended — the plans after it are measured on their own."""
    from app.services.stats import wilson_ci

    n = len(series)
    gross = [r for _, r, _ in series]
    known = [c for _, _, c in series if c is not None]
    cost = _median(known) if len(known) >= min(COST_MIN_N, max(n, 1)) else None
    net = [r - cost for r in gross] if cost is not None else []
    days = len({t.date() for t, _, _ in series})
    wins = sum(1 for r in gross if r > 0)
    losses = sum(1 for r in gross if r < 0)
    cut = int(n * SEARCH_SHARE)
    streak = worst_streak = 0
    for r in (net or gross):
        streak = streak + 1 if r < 0 else 0
        worst_streak = max(worst_streak, streak)
    pos = sum(x for x in net if x > 0)
    neg = -sum(x for x in net if x < 0)
    g_mean, _ = _mean_sd(gross)
    win_r = [r for r in gross if r > 0]
    loss_r = [r for r in gross if r < 0]
    return {
        "n": n, "days": days, "wins": wins, "losses": losses,
        "first": series[0][0].isoformat() if n else None, "last": series[-1][0].isoformat() if n else None,
        "age_days": round((now - series[-1][0]).total_seconds() / 86400, 1) if n else None,
        "win_pct": round(wins / n * 100, 1) if n else None, "win_ci": wilson_ci(wins, n),
        "gross_mean": round(g_mean, 3) if g_mean is not None else None,
        "avg_win": round(sum(win_r) / len(win_r), 3) if win_r else None,
        "avg_loss": round(sum(loss_r) / len(loss_r), 3) if loss_r else None,
        "cost_r": round(cost, 4) if cost is not None else None, "cost_known": len(known),
        "net": _interval(net) if net else {"n": 0, "mean": None, "lo": None, "hi": None, "word": "UNKNOWN"},
        "search": _interval(net[:cut]) if net else None,
        "tail": _interval(net[cut:]) if net else None,
        "recent": _interval(net[-RECENT_N:]) if len(net) >= RECENT_N else None,
        "since": _interval(net[since_n:]) if net and since_n is not None else None,
        "profit_factor": round(pos / neg, 2) if net and neg > 0 else None,
        "max_dd_r": max_drawdown(net[-DD_WINDOW:]) if net else None,
        "max_dd_all": max_drawdown(net) if net else None, "worst_streak": worst_streak,
    }


def review(m: dict) -> list[str]:
    """The reasons a unit does NOT pass the review. Empty = it passes. Order: what is not known first."""
    why = []
    if m["cost_r"] is None:
        return [f"the cost is NOT KNOWN: {m['cost_known']} of {m['n']} plans have a bar that states a spread "
                f"(under {COST_MIN_N}; a bar that says 0 points states none), or the point size of the symbol is "
                "not known — and NOT KNOWN refuses"]
    if m["cost_r"] <= 0:
        return ["the stored spread of this unit is 0 points: its cost is a commission, which is not in the data — "
                "NOT KNOWN refuses"]
    s, t = m["search"], m["tail"]
    if s["lo"] is None or s["lo"] <= 0:
        why.append(f"the oldest {int(SEARCH_SHARE * 100)} % ({s['n']} plans): net {_r(s['mean'])}, 90 % interval "
                   f"{_r(s['lo'])} to {_r(s['hi'])} — not wholly above zero")
    if t["n"] < TAIL_MIN:
        why.append(f"the newest part holds {t['n']} plans, under {TAIL_MIN}")
    elif t["mean"] is None or t["mean"] <= 0:
        why.append(f"the newest {t['n']} plans, which the first rule did not see: net {_r(t['mean'])} — not above zero")
    if m["max_dd_r"] is not None and m["max_dd_r"] > MAX_DD_R:
        why.append(f"worst fall {m['max_dd_r']:.1f}R inside the newest {DD_WINDOW} plans, over the limit of "
                   f"{MAX_DD_R:.0f}R")
    if m["days"] < DAYS_FLOOR:
        why.append(f"born on {m['days']} day(s), under the floor of {DAYS_FLOOR}")
    if m["age_days"] is not None and m["age_days"] > STALE_DAYS:
        why.append(f"the newest result is {m['age_days']:.0f} days old (limit {STALE_DAYS}): it cannot be watched")
    return why


def _r(x) -> str:
    return "UNKNOWN" if x is None else f"{x:+.3f}R"


def decide(m: dict, prev_state: str = "", suspended_n: int | None = None, hold: bool = False) -> tuple[str, list[str]]:
    """(state, reasons) for one unit from its measures and where it stood. Pure.

    A unit that is SUSPENDED stays so until the recovery rule is met; a hold by the administrator keeps it there
    whatever the numbers say. A unit under 100 plans that a hold was lifted from goes back to its own stage: it
    never had a pass to come back to."""
    n = m["n"]
    fails = review(m) if n >= N_REVIEW else []
    if hold:
        return SUSPENDED, ["held by the administrator"] + fails
    if prev_state == SUSPENDED and n >= N_REVIEW:
        since = m.get("since") or {"n": n - (suspended_n or 0), "mean": None}
        why = []
        if since["n"] < RECOVER_N:
            why.append(f"{since['n']} plan(s) resolved since the suspension, {RECOVER_N} needed")
        elif since["mean"] is None or since["mean"] <= 0:
            why.append(f"the {since['n']} plans since the suspension: net {_r(since['mean'])} — not above zero")
        why += fails
        return (PASSED, []) if not why else (SUSPENDED, why)
    if prev_state == PASSED and n < N_REVIEW:
        return SUSPENDED, [f"it had passed, and its record now holds {n} plans, under {N_REVIEW}"]
    if n < N_PROVISIONAL:
        return INSUFFICIENT, [f"{n} scored plan(s), under {N_PROVISIONAL}: luck, not evidence"]
    if n < N_REVIEW:
        return PROVISIONAL, [f"{n} scored plans, under {N_REVIEW}: net {_r(m['net']['mean'])} so far "
                             f"({m['net']['word']}); nothing is assumed"]
    if fails:
        return (SUSPENDED if prev_state == PASSED else FAILED), fails
    rec = m.get("recent")
    if prev_state == PASSED and rec and rec["word"] == "NEGATIVE":
        return SUSPENDED, [f"the last {rec['n']} plans: net {_r(rec['mean'])}, interval {_r(rec['lo'])} to "
                           f"{_r(rec['hi'])} — wholly below zero"]
    return PASSED, []


def trading_eligible(state: str, hold: bool = False) -> tuple[bool, list[str]]:
    """Whether a unit may be traded. NO for every unit under this rule, with the reasons — see the module text."""
    why = []
    if state != PASSED:
        why.append(f"its record reads {state}")
    if hold:
        why.append("held by the administrator")
    why.append(NOT_ELIGIBLE)
    return False, why


# ── the pass: measure every unit, move its state, write down every move ──────────────────────────────────────
def run(db: Session, now: datetime | None = None) -> dict:
    now = aware(now) if now else datetime.now(timezone.utc)
    moved = created = seen = 0
    faults = []
    for source, spec in SOURCES.items():
        try:
            notes: dict = {}
            series_by = spec["series"](db, notes)
            s_seen, s_created, s_moved = _pass_one(db, now, source, series_by, notes)
            db.commit()
            seen, created, moved = seen + s_seen, created + s_created, moved + s_moved
        except Exception as exc:                    # noqa: BLE001 — one record that cannot be read costs itself only
            db.rollback()
            log.exception("proving ground: source %s failed", source)
            faults.append(f"{source}: {type(exc).__name__}")
    return {"units": seen, "created": created, "moved": moved, "faults": faults}


def _pass_one(db: Session, now: datetime, source: str, series_by: dict, notes: dict) -> tuple[int, int, int]:
    from app.models.trading import ProvingEvent, ProvingUnit

    moved = created = seen = 0
    have = {(u.strategy, u.symbol): u for u in
            db.query(ProvingUnit).filter(ProvingUnit.rule == RULE, ProvingUnit.source == source).all()}
    for (strategy, symbol), series in sorted(series_by.items()):
        seen += 1
        unit = have.get((strategy, symbol))
        m = measure(series, now, unit.suspended_n if unit is not None else None)
        m["cost_source"] = (notes.get(symbol) or {}).get("source", "")
        prev = unit.state if unit is not None else ""
        state, reasons = decide(m, prev, unit.suspended_n if unit is not None else None,
                                bool(unit.hold) if unit is not None else False)
        if unit is None:
            unit = ProvingUnit(rule=RULE, source=source, strategy=strategy, symbol=symbol, state=state,
                               state_since=now, reviews=0)
            db.add(unit)
            db.flush()
            created += 1
        reviewed = m["n"] >= N_REVIEW and m["n"] != (unit.n or 0)
        if state != prev:
            db.add(ProvingEvent(unit_id=unit.id, at=now, actor="sweeper", from_state=prev, to_state=state,
                                reason=("first reading" if not prev else "; ".join(reasons) or
                                        "the review is passed" + (" again: recovered" if prev == SUSPENDED else ""))[:500],
                                numbers={"n": m["n"], "net": m["net"], "search": m["search"], "tail": m["tail"],
                                         "max_dd_r": m["max_dd_r"], "cost_r": m["cost_r"]}))
            unit.state, unit.state_since = state, now
            if state == SUSPENDED:
                unit.suspended_at, unit.suspended_n = now, m["n"]
            elif prev == SUSPENDED:
                unit.suspended_at, unit.suspended_n = None, None
            moved += 1 if prev else 0
        unit.n, unit.metrics, unit.reasons, unit.updated_at = m["n"], m, reasons, now
        unit.reviews = (unit.reviews or 0) + (1 if reviewed else 0)
    return seen, created, moved


_last_run = {"at": -1e12}


def maybe_run(db: Session, now: datetime | None = None, force: bool = False) -> dict | None:
    """The sweeper's door: at most every EVERY_S, its own try and rollback."""
    if not force and time.monotonic() - _last_run["at"] < EVERY_S:
        return None
    _last_run["at"] = time.monotonic()
    try:
        return run(db, now)
    except Exception:
        db.rollback()
        log.exception("proving ground: the pass failed")
        return {"units": 0, "created": 0, "moved": 0, "fault": True}


# ── the administrator's hold: a person may stop a unit and may lift his own stop; neither makes it pass ───────
def set_hold(db: Session, unit_id: int, on: bool, actor_id: int | None, actor_name: str, note: str = "",
             request=None) -> tuple[bool, str]:
    from app.models.trading import ProvingEvent, ProvingUnit
    from app.services.audit import audit

    unit = db.get(ProvingUnit, unit_id)
    if unit is None:
        return False, "no such unit"
    if bool(unit.hold) == bool(on):
        return False, "already " + ("held" if on else "not held")
    now = datetime.now(timezone.utc)
    prev = unit.state
    unit.hold, unit.hold_by, unit.hold_at, unit.hold_note = bool(on), actor_name[:64], now, (note or "")[:255]
    # held: SUSPENDED at once. Lifted: it STAYS suspended, and the count restarts here — it comes back only by the
    # recovery rule, like any other suspension (his word: never silently resume).
    unit.state, unit.state_since = SUSPENDED, now if prev != SUSPENDED else unit.state_since
    unit.suspended_at, unit.suspended_n = now, unit.n or 0
    what = "hold set" if on else "hold lifted; it stays suspended until the recovery rule is met"
    db.add(ProvingEvent(unit_id=unit.id, at=now, actor=actor_name[:64], from_state=prev, to_state=SUSPENDED,
                        reason=(what + (f" — {note}" if note else ""))[:500], numbers={"n": unit.n}))
    audit(db, "proving.hold.set" if on else "proving.hold.lift",
          f"{unit.source} {unit.strategy} {unit.symbol}: {what}" + (f" — {note[:120]}" if note else ""),
          user_id=actor_id, actor="admin", request=request, commit=False)
    db.commit()
    return True, what


# ── the read model of the page ───────────────────────────────────────────────────────────────────────────────
def board(db: Session, now: datetime | None = None) -> dict:
    from app.models.trading import ProvingEvent, ProvingUnit

    now = aware(now) if now else datetime.now(timezone.utc)
    units = db.query(ProvingUnit).filter(ProvingUnit.rule == RULE).all()
    order = {PASSED: 0, SUSPENDED: 1, FAILED: 2, PROVISIONAL: 3, INSUFFICIENT: 4}
    rows = []
    first = {k: i for i, k in enumerate(SOURCES)}
    for u in sorted(units, key=lambda u: (first.get(u.source, 9), order.get(u.state, 9), -(u.n or 0), u.strategy,
                                          u.symbol)):
        ok, why = trading_eligible(u.state, bool(u.hold))
        rows.append({"id": u.id, "source": u.source, "strategy": u.strategy, "symbol": u.symbol, "state": u.state,
                     "stage": STAGE.get(u.state, ""), "since": u.state_since, "n": u.n, "m": u.metrics or {},
                     "reasons": u.reasons or [], "reviews": u.reviews or 0, "hold": bool(u.hold),
                     "hold_by": u.hold_by, "hold_note": u.hold_note, "eligible": ok, "eligible_why": why,
                     "updated_at": u.updated_at})
    counts = {s: sum(1 for r in rows if r["state"] == s) for s in STATES}
    reviewed = sum(1 for r in rows if (r["n"] or 0) >= N_REVIEW)
    newest = max((aware(u.updated_at) for u in units if u.updated_at), default=None)
    by_id = {u.id: u for u in units}
    events = []
    for e in (db.query(ProvingEvent).filter(ProvingEvent.unit_id.in_(list(by_id) or [-1]))
              .order_by(ProvingEvent.at.desc(), ProvingEvent.id.desc()).limit(40).all()):
        u = by_id.get(e.unit_id)
        events.append({"at": e.at, "actor": e.actor, "from": e.from_state, "to": e.to_state, "reason": e.reason,
                       "unit": f"{u.strategy} · {u.symbol}" if u else f"unit {e.unit_id}"})
    return {
        "rule": RULE, "as_of": now, "rows": rows, "counts": counts, "units": len(rows), "reviewed": reviewed,
        "lucky": round(reviewed * LUCK_RATE, 1), "passed": counts[PASSED], "eligible": 0,
        "ran_at": newest, "ran_age_min": round((now - newest).total_seconds() / 60) if newest else None,
        "stale": newest is None or (now - newest) > timedelta(seconds=3 * EVERY_S),
        "events": events, "authority": AUTHORITY, "not_eligible": NOT_ELIGIBLE, "stage": STAGE,
        "sources": [{"key": k, "what": v["what"], "unit": v["unit"]} for k, v in SOURCES.items()],
        "rules": [
            "costs are KNOWN: the spread of each plan's own bar (MT5 points x the broker's point size), over its "
            f"stop, as the unit's median, is taken off every plan; a bar that says 0 points states no cost, and a "
            f"unit needs {COST_MIN_N} plans that state one (commission is not in the data)",
            f"the oldest {int(SEARCH_SHARE * 100)} % of the plans: the whole 90 % interval of the net expectancy is above zero",
            f"the newest {100 - int(SEARCH_SHARE * 100)} %, which the rule above did not see: at least {TAIL_MIN} plans, net mean above zero",
            f"the worst fall of the summed net R inside the newest {DD_WINDOW} plans is at most {MAX_DD_R:.0f}R "
            "(ten percent of an account at 0.5 % a trade)",
            f"the plans were born on at least {DAYS_FLOOR} different days",
            f"the newest result is at most {STALE_DAYS} days old",
        ],
        "suspension": (f"a passed unit is SUSPENDED when it no longer meets the review, or when its last {RECENT_N} "
                       f"plans read NEGATIVE. It comes back only with {RECOVER_N} plans resolved after the "
                       "suspension, their net mean above zero, and the whole review passed again."),
        "limits": {"n_provisional": N_PROVISIONAL, "n_review": N_REVIEW, "max_dd_r": MAX_DD_R,
                   "every_min": EVERY_S // 60},
    }

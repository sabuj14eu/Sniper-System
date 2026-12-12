"""📒 ANALYST LEDGER (v5.208) — outside analysts' calls, written down BEFORE their outcome, scored by candles.

Shyam, 2026-11-20, pointing at a trader on X whose pinned post reads "my gold trade played out to perfection":
"maybe he uses some pattern, I do not know … now he predicts gold head and shoulders down to 3370". A feed of
winners proves nothing: the calls that failed are not in it. This ledger is the cure the system already uses on
itself — a call is a row, stamped by the SERVER when it is written, never edited, and resolved by closed candles
that opened AFTER that stamp. Wins and losses both stay.

THE RULES, ALL FIXED HERE (rule id `analyst-ledger-v1`; change one and it is a new rule, never a re-read):
  - A call is: analyst, symbol, direction, target, expiry, and — if the analyst gave one — the level that proves
    the call wrong (invalidation). A call with no expiry could never be wrong, so the expiry is required.
  - The reference price is the close of the newest CLOSED 1h candle when the row is written. The recorder cannot
    type it.
  - A call whose target is already behind the reference price, or whose invalidation is on the wrong side, is
    REFUSED: it would be a record of the past.
  - Only candles whose bar OPENED at or after the recording moment count. A call entered late is scored from
    the moment it was entered, and says so — backdating buys nothing.
  - Target and invalidation are TOUCHES (the bar's high or low reaches the level). One bar reaching both is
    BOTH IN ONE BAR: counted, never guessed.
  - Outcome in R where an invalidation exists: target hit = +reward/risk, invalidated = −1, expired = the move
    toward the target at expiry over the risk. A hit rate alone says nothing — a near target and a far stop win
    often and lose money — so the scoreboard's verdict is on the mean R, where NO SKILL IS ZERO, and it shows
    how many hits a driftless coin would have made on the same levels (risk / (risk + reward) each).
  - Evidence Law: under 20 resolved calls is UNPROVEN, about 100 to judge. Refusing to conclude is an outcome.

Information only. Nothing here is a signal, a gate or an instruction; no engine, lane, v7 or brain reads it.
"""
from __future__ import annotations

from datetime import datetime, timedelta

RULE = "analyst-ledger-v1"
SCORE_TF = "1h"
BULLISH, BEARISH = "BULLISH", "BEARISH"
PENDING, TARGET_HIT, INVALIDATED, EXPIRED, BOTH, VOID = ("PENDING", "TARGET HIT", "INVALIDATED", "EXPIRED",
                                                         "BOTH IN ONE BAR", "VOID")
RESOLVED = (TARGET_HIT, INVALIDATED, EXPIRED, BOTH)
MAX_HORIZON_DAYS = 366
REF_MAX_AGE_DAYS = 7          # no closed 1h candle in a week = a dead feed: no reference price, no row
LATE_HOURS = 24               # written more than a day after it was posted: marked LATE ENTRY
PRELIM_N, JUDGE_N = 20, 100
Z90 = 1.645

AUTHORITY = ("a record of calls and what price then did — the system's own daily reading, and any outside "
             "analyst's you choose to add. Information only — no engine, lane, v7 or brain reads it, and a good "
             "score here is one population, not a rule")

# ── v5.210: THE SYSTEM RECORDS ITS OWN READING. Shyam, 2026-11-20, on the form above: "I do not want to enter
# what other people tell … this system should do alone." So the sweeper writes one call per asset whenever the
# Market Outlook's daily structure reads UP or DOWN, and the same candles score it. Rule `system-daily-call-v1`,
# frozen here before a single outcome exists (forward-only: there is no past to fit):
#   direction      the daily structure's own (HH/HL → BULLISH, LH/LL → BEARISH); MIXED or UNKNOWN → no call
#   target         one daily ATR from the reference price WITH the structure
#   invalidation   one daily ATR AGAINST it — the SAME distance, so a driftless coin wins exactly half and the
#                  hit rate itself answers "did the daily trend continue more often than it reversed?"
#   distance       1.0 × ATR(14) of closed daily bars — the Turning Point question's own distance, not a new number
#   one at a time  no new call for an asset while its last one is pending (overlapping calls are one piece of
#                  evidence counted twice), and at most one call per daily bar
#   expiry         30 days: one daily ATR is normally reached within days, so the expiry rarely decides
SYSTEM_RULE = "system-daily-call-v1"
SYSTEM_ANALYST = "SignalMesh daily"
SYSTEM_ATR_MULT = 1.0
SYSTEM_EXPIRY_DAYS = 30
SYSTEM_EVERY_S = 600          # the sweeper runs each minute; this job looks at most every ten


# ── writing a call ────────────────────────────────────────────────────────────────────────────
def validate(direction: str, target: float | None, invalidation: float | None, ref_price: float | None,
             now: datetime, expires_at: datetime | None) -> str:
    """'' when the call may be written, else the reason it is refused. Pure."""
    if direction not in (BULLISH, BEARISH):
        return "direction must be BULLISH or BEARISH"
    if target is None or target <= 0:
        return "a target price is required"
    if ref_price is None or ref_price <= 0:
        return "no reference price: the symbol has no recent closed 1h candle"
    if expires_at is None:
        return "an expiry date is required — a call with no end can never be wrong"
    if expires_at <= now:
        return "the expiry is already past"
    if expires_at > now + timedelta(days=MAX_HORIZON_DAYS):
        return f"the expiry is more than {MAX_HORIZON_DAYS} days away"
    down = direction == BEARISH
    if (down and target >= ref_price) or (not down and target <= ref_price):
        return (f"the target {target:g} is not {'below' if down else 'above'} the price now ({ref_price:g}): "
                f"that is a record of the past, not a call")
    if invalidation is not None:
        if invalidation <= 0:
            return "the invalidation level must be a price"
        if (down and invalidation <= ref_price) or (not down and invalidation >= ref_price):
            return (f"the invalidation {invalidation:g} is not {'above' if down else 'below'} the price now "
                    f"({ref_price:g}): the call would already be wrong")
    return ""


def risk_reward(direction: str, ref_price: float, target: float, invalidation: float | None) -> dict:
    """Reward, risk, their ratio, and the share of calls a driftless coin would win on these two levels."""
    reward = abs(target - ref_price)
    if invalidation is None:
        return {"reward": reward, "risk": None, "rr": None, "p_no_skill": None}
    risk = abs(ref_price - invalidation)
    return {"reward": reward, "risk": risk, "rr": reward / risk if risk else None,
            "p_no_skill": risk / (risk + reward) if (risk + reward) else None}


# ── resolving a call from candles ─────────────────────────────────────────────────────────────
def resolve(direction: str, ref_price: float, target: float, invalidation: float | None,
            recorded_at: datetime, expires_at: datetime, bars, now: datetime) -> dict:
    """`bars`: CLOSED candles of SCORE_TF for the symbol, oldest first, objects with ts/high/low/close (ts = bar
    open, timezone-aware). Bars that opened before the recording moment or at/after the expiry are ignored here,
    whatever the caller passed. Returns {outcome, at, price, r, bars_seen}. Pure."""
    down = direction == BEARISH
    rr = risk_reward(direction, ref_price, target, invalidation)
    last, seen = None, 0
    for b in bars:
        if b.ts < recorded_at or b.ts >= expires_at:
            continue
        seen += 1
        last = b
        hit_t = b.low <= target if down else b.high >= target
        hit_i = invalidation is not None and (b.high >= invalidation if down else b.low <= invalidation)
        if hit_t and hit_i:
            return {"outcome": BOTH, "at": b.ts, "price": None, "r": None, "bars_seen": seen}
        if hit_t:
            return {"outcome": TARGET_HIT, "at": b.ts, "price": target, "r": rr["rr"], "bars_seen": seen}
        if hit_i:
            return {"outcome": INVALIDATED, "at": b.ts, "price": invalidation, "r": -1.0, "bars_seen": seen}
    if now >= expires_at:
        price = last.close if last is not None else ref_price
        toward = (ref_price - price) if down else (price - ref_price)
        return {"outcome": EXPIRED, "at": expires_at, "price": price,
                "r": (toward / rr["risk"]) if rr["risk"] else None, "bars_seen": seen}
    return {"outcome": PENDING, "at": None, "price": last.close if last is not None else None, "r": None,
            "bars_seen": seen}


# ── the scoreboard ────────────────────────────────────────────────────────────────────────────
def evidence_label(n: int) -> str:
    return "UNPROVEN" if n < PRELIM_N else "EARLY" if n < JUDGE_N else "JUDGEABLE"


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """95% interval for a share; None with no observations."""
    if n <= 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (max(0.0, c - h), min(1.0, c + h))


def scoreboard(rows: list[dict]) -> dict:
    """One analyst's rows (dicts with outcome, r, p_no_skill, late) → counts, the hit rate with its interval,
    the mean R with its 90% interval against zero, the coin's expected hits, and a verdict in words. Pure."""
    live = [r for r in rows if r["outcome"] != VOID]
    res = [r for r in live if r["outcome"] in RESOLVED]
    n = len(res)
    hits = sum(1 for r in res if r["outcome"] == TARGET_HIT)
    out = {"calls": len(live), "void": len(rows) - len(live),
           "pending": sum(1 for r in live if r["outcome"] == PENDING), "resolved": n, "hits": hits,
           "invalidated": sum(1 for r in res if r["outcome"] == INVALIDATED),
           "expired": sum(1 for r in res if r["outcome"] == EXPIRED),
           "both": sum(1 for r in res if r["outcome"] == BOTH),
           "late": sum(1 for r in live if r.get("late")),
           "no_invalidation": sum(1 for r in live if r.get("p_no_skill") is None),
           "hit_rate": hits / n if n else None, "hit_ci": wilson(hits, n), "label": evidence_label(n)}
    # Hits against the coin: only calls that ended at one of their two levels can be compared with it.
    two = [r for r in res if r["outcome"] in (TARGET_HIT, INVALIDATED) and r.get("p_no_skill") is not None]
    out["coin_n"] = len(two)
    out["coin_hits"] = sum(1 for r in two if r["outcome"] == TARGET_HIT)
    out["coin_expected"] = sum(r["p_no_skill"] for r in two) if two else None
    rs = [r["r"] for r in res if r.get("r") is not None]
    m = len(rs)
    out["r_n"] = m
    if m:
        mean = sum(rs) / m
        sd = (sum((x - mean) ** 2 for x in rs) / (m - 1)) ** 0.5 if m > 1 else None
        se = sd / m ** 0.5 if sd is not None else None
        out.update({"r_mean": mean, "r_total": sum(rs),
                    "r_ci": (mean - Z90 * se, mean + Z90 * se) if se is not None else None})
    else:
        out.update({"r_mean": None, "r_total": None, "r_ci": None})
    out["verdict"] = _verdict(out)
    return out


def _verdict(s: dict) -> str:
    if s["resolved"] == 0:
        return "NO RESOLVED CALL YET — nothing is known in either direction"
    if s["r_n"] < PRELIM_N:
        return (f"UNPROVEN — {s['r_n']} call(s) resolved with an invalidation level; under {PRELIM_N} is luck "
                f"(Evidence Law)")
    lo, hi = s["r_ci"]
    label = evidence_label(s["r_n"])
    if lo > 0:
        return (f"ABOVE NO SKILL — mean {s['r_mean']:+.2f} R, 90% interval {lo:+.2f} … {hi:+.2f} excludes zero "
                f"({label}; one population — not a rule)")
    if hi < 0:
        return f"BELOW NO SKILL — mean {s['r_mean']:+.2f} R, 90% interval {lo:+.2f} … {hi:+.2f} is under zero ({label})"
    return (f"CANNOT SEPARATE FROM NO SKILL — mean {s['r_mean']:+.2f} R, 90% interval {lo:+.2f} … {hi:+.2f} "
            f"contains zero ({label})")


# ── the database layer ────────────────────────────────────────────────────────────────────────
def _closed_bars(db, symbol: str, start: datetime, end: datetime, now: datetime):
    """CLOSED SCORE_TF candles that opened in [start, end), oldest first."""
    from app.models.trading import Candle
    from app.services.market_time import closed_only

    q = db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == SCORE_TF, Candle.ts >= start,
                                Candle.ts < end).order_by(Candle.ts.asc()).all()
    return [_Bar(b) for b in closed_only(q, SCORE_TF, now)]


class _Bar:
    """A candle with a timezone-aware ts (SQLite hands back naive datetimes)."""
    __slots__ = ("ts", "high", "low", "close")

    def __init__(self, c):
        from app.services.market_time import aware

        self.ts, self.high, self.low, self.close = aware(c.ts), c.high, c.low, c.close


def reference(db, symbol: str, now: datetime) -> dict | None:
    """The newest CLOSED 1h candle: the price a call is measured from. None when the feed is dead."""
    bars = _closed_bars(db, symbol, now - timedelta(days=REF_MAX_AGE_DAYS), now, now)
    if not bars:
        return None
    b = bars[-1]
    return {"price": b.close, "bar_ts": b.ts, "age_h": (now - (b.ts + timedelta(hours=1))).total_seconds() / 3600}


def record(db, user_id: int, *, analyst: str, symbol: str, direction: str, target: float | None,
           invalidation: float | None, expires_at: datetime | None, said_at: datetime | None,
           source_url: str, quote: str, now: datetime, rule: str = RULE):
    """Write one call. Returns (row, '') or (None, reason). The reference price is read here, never taken
    from the caller."""
    from app.models.trading import AnalystCall

    analyst, symbol = (analyst or "").strip()[:64], (symbol or "").strip().upper()[:32]
    if not analyst:
        return None, "the analyst's name is required"
    if not symbol:
        return None, "a symbol is required"
    ref = reference(db, symbol, now)
    reason = validate(direction, target, invalidation, ref["price"] if ref else None, now, expires_at)
    if reason:
        return None, f"{symbol}: {reason}"
    if said_at is not None and said_at > now:
        return None, "the 'posted at' time is in the future"
    row = AnalystCall(user_id=user_id, analyst=analyst, symbol=symbol, direction=direction, target=float(target),
                      invalidation=float(invalidation) if invalidation is not None else None,
                      expires_at=expires_at, said_at=said_at, source_url=(source_url or "").strip()[:500],
                      quote=(quote or "").strip()[:2000], recorded_at=now, ref_price=ref["price"],
                      ref_bar_ts=ref["bar_ts"], rule=rule)
    db.add(row)
    db.commit()
    return row, ""


def _resolved(db, row, now: datetime) -> dict:
    """The row's outcome: the stored one if it was filled, else what the candles say now (nothing written)."""
    from app.services.market_time import aware

    if row.voided_at is not None:
        return {"outcome": VOID, "at": aware(row.voided_at), "price": None, "r": None, "stored": True}
    if row.outcome is not None:
        return {"outcome": row.outcome, "at": aware(row.outcome_at) if row.outcome_at else None,
                "price": row.outcome_price, "r": row.outcome_r, "stored": True}
    rec, exp = aware(row.recorded_at), aware(row.expires_at)
    out = resolve(row.direction, row.ref_price, row.target, row.invalidation, rec, exp,
                  _closed_bars(db, row.symbol, rec, exp, now), now)
    return {**out, "stored": False}


def resolve_pending(db, now: datetime | None = None) -> int:
    """The sweeper's job: fill each pending call's outcome ONCE. A filled row is never read again here, so a
    later repair of the candles cannot rewrite what was recorded."""
    from datetime import timezone

    from app.models.trading import AnalystCall

    now = now or datetime.now(timezone.utc)
    filled = 0
    for row in db.query(AnalystCall).filter(AnalystCall.outcome.is_(None), AnalystCall.voided_at.is_(None)).all():
        out = _resolved(db, row, now)
        if out["outcome"] in RESOLVED:
            row.outcome, row.outcome_at, row.outcome_price = out["outcome"], out["at"], out["price"]
            row.outcome_r, row.outcome_filled_at = out["r"], now
            filled += 1
    if filled:
        db.commit()
    return filled


def void(db, row, reason: str, now: datetime) -> str:
    """Withdraw a mistyped call. '' on success, else why not. Only a PENDING call can be voided: once the
    candles have spoken, removing the row would be choosing which calls count."""
    reason = (reason or "").strip()
    if row.rule == SYSTEM_RULE:
        return "this call was recorded by the system itself; it cannot be voided"
    if not reason:
        return "a reason is required to void a call"
    if row.voided_at is not None:
        return "this call is already void"
    if _resolved(db, row, now)["outcome"] != PENDING:
        return "this call has an outcome; a resolved call cannot be voided"
    row.voided_at, row.void_reason = now, reason[:500]
    db.commit()
    return ""


def view(db, user_id: int, now: datetime) -> dict:
    """Everything the page shows for one user's ledger. Reads only."""
    from app.models.trading import AnalystCall
    from app.services.market_time import aware

    rows = db.query(AnalystCall).filter((AnalystCall.user_id == user_id) | (AnalystCall.rule == SYSTEM_RULE)) \
             .order_by(AnalystCall.recorded_at.desc(), AnalystCall.id.desc()).all()
    out, by_analyst = [], {}
    for r in rows:
        res = _resolved(db, r, now)
        rr = risk_reward(r.direction, r.ref_price, r.target, r.invalidation)
        rec, said = aware(r.recorded_at), aware(r.said_at) if r.said_at else None
        late_h = (rec - said).total_seconds() / 3600 if said else None
        d = {"id": r.id, "analyst": r.analyst, "symbol": r.symbol, "direction": r.direction, "target": r.target,
             "invalidation": r.invalidation, "expires_at": aware(r.expires_at), "said_at": said,
             "recorded_at": rec, "ref_price": r.ref_price, "ref_bar_ts": aware(r.ref_bar_ts),
             "source_url": r.source_url, "quote": r.quote, "void_reason": r.void_reason,
             "system": r.rule == SYSTEM_RULE,
             "late": r.rule != SYSTEM_RULE and late_h is not None and late_h > LATE_HOURS, "late_h": late_h,
             "rr": rr["rr"], "p_no_skill": rr["p_no_skill"], **res}
        out.append(d)
        by_analyst.setdefault(r.analyst, []).append(d)
    boards = [{"analyst": a, "system": all(x["system"] for x in rs), **scoreboard(rs)}
              for a, rs in sorted(by_analyst.items(), key=lambda kv: (not all(x["system"] for x in kv[1]), kv[0].lower()))]
    return {"as_of": now, "rule": RULE, "authority": AUTHORITY, "score_tf": SCORE_TF, "rows": out, "boards": boards,
            "analysts": [b["analyst"] for b in boards if not b["system"]], "prelim_n": PRELIM_N, "judge_n": JUDGE_N,
            "system_rule": SYSTEM_RULE, "system_analyst": SYSTEM_ANALYST, "system_atr_mult": SYSTEM_ATR_MULT,
            "system_days": SYSTEM_EXPIRY_DAYS,
            "late_hours": LATE_HOURS, "max_horizon_days": MAX_HORIZON_DAYS}


# ── the system's own calls ────────────────────────────────────────────────────────────────────
_system_last_run = 0.0


def record_system_calls(db, now: datetime | None = None, symbols: list[str] | None = None, force: bool = False) -> int:
    """One call per asset from the daily structure (`system-daily-call-v1`). Returns how many were written.
    Nothing is typed by anyone: direction from `market_scenarios.daily_read`, distance from its daily ATR,
    reference price from `reference` like every other row. A withheld reading (series fault, stale, thin,
    mixed) writes nothing — UNKNOWN is not a direction, and no call is not a failed call."""
    import time
    from datetime import timezone

    from app.models.trading import AnalystCall
    from app.models.user import User
    from app.services import market_scenarios as ms
    from app.services.market_time import aware
    from app.services.precision import px_round

    global _system_last_run
    if not force and time.monotonic() - _system_last_run < SYSTEM_EVERY_S:
        return 0
    _system_last_run = time.monotonic()
    now = now or datetime.now(timezone.utc)
    owner = db.query(User).filter(User.role == "superadmin").order_by(User.id.asc()).first()
    if owner is None:
        return 0                                   # no owner for the rows: write nothing rather than guess one
    if symbols is None:
        from app.routers.scanner_page import CORE_UNIVERSE

        symbols = list(CORE_UNIVERSE)
    written = 0
    for sym in symbols:
        r = ms.daily_read(db, sym, now)
        if r["state"] not in (ms.UP, ms.DOWN) or not r["atr"] or r["bar_ts"] is None:
            continue
        mine = db.query(AnalystCall).filter(AnalystCall.rule == SYSTEM_RULE, AnalystCall.symbol == sym)
        if any(_resolved(db, x, now)["outcome"] == PENDING for x in mine.filter(AnalystCall.outcome.is_(None)).all()):
            continue                               # one at a time
        bar_close = r["bar_ts"] + timedelta(days=1)
        if any(aware(x.said_at) == bar_close for x in mine.filter(AnalystCall.said_at.isnot(None)).all()):
            continue                               # this daily bar already made its call
        ref = reference(db, sym, now)
        if ref is None:
            continue
        down = r["state"] == ms.DOWN
        dist = SYSTEM_ATR_MULT * r["atr"]
        target = px_round(ref["price"] - dist if down else ref["price"] + dist, sym)
        inval = px_round(ref["price"] + dist if down else ref["price"] - dist, sym)
        row, _why = record(db, owner.id, analyst=SYSTEM_ANALYST, symbol=sym, direction=BEARISH if down else BULLISH,
                           target=target, invalidation=inval, expires_at=now + timedelta(days=SYSTEM_EXPIRY_DAYS),
                           said_at=bar_close, source_url="/market-outlook?symbol=" + sym,
                           quote=(f"daily structure {r['structure']} on the {r['bar_day']:%d %b %Y} bar — "
                                  f"{'down' if down else 'up'} one daily ATR ({r['atr']:g}) before "
                                  f"{'up' if down else 'down'} one"), now=now, rule=SYSTEM_RULE)
        if row is not None:
            written += 1
    return written


def system_summary(db, symbol: str, now: datetime) -> dict:
    """For the Market Outlook page: the system's own scoreboard (all assets — one population, labelled as such),
    this asset's rows, and the call that is open on it now. Reads only."""
    from app.models.trading import AnalystCall
    from app.services.market_time import aware

    rows = db.query(AnalystCall).filter(AnalystCall.rule == SYSTEM_RULE).order_by(AnalystCall.recorded_at.asc()).all()
    packed = []
    for r in rows:
        res = _resolved(db, r, now)
        rr = risk_reward(r.direction, r.ref_price, r.target, r.invalidation)
        packed.append({"symbol": r.symbol, "direction": r.direction, "target": r.target, "invalidation": r.invalidation,
                       "ref_price": r.ref_price, "recorded_at": aware(r.recorded_at), "p_no_skill": rr["p_no_skill"],
                       "late": False, **res})
    here = [x for x in packed if x["symbol"] == symbol]
    return {"rule": SYSTEM_RULE, "analyst": SYSTEM_ANALYST, "board": scoreboard(packed), "here": scoreboard(here),
            "open": next((x for x in reversed(here) if x["outcome"] == PENDING), None),
            "atr_mult": SYSTEM_ATR_MULT, "days": SYSTEM_EXPIRY_DAYS}


def system_ledger(db, now: datetime) -> dict:
    """The system's own calls and their scoreboard, for a reader that has no user (the read API). Reads only."""
    from app.models.trading import AnalystCall
    from app.services.market_time import aware

    rows = db.query(AnalystCall).filter(AnalystCall.rule == SYSTEM_RULE) \
             .order_by(AnalystCall.recorded_at.desc(), AnalystCall.id.desc()).all()
    out = []
    for r in rows:
        res = _resolved(db, r, now)
        rr = risk_reward(r.direction, r.ref_price, r.target, r.invalidation)
        out.append({"id": r.id, "symbol": r.symbol, "direction": r.direction, "ref_price": r.ref_price,
                    "target": r.target, "invalidation": r.invalidation, "recorded_at": aware(r.recorded_at),
                    "expires_at": aware(r.expires_at), "daily_bar_close": aware(r.said_at) if r.said_at else None,
                    "why": r.quote, "p_no_skill": rr["p_no_skill"], "late": False,
                    "outcome": res["outcome"], "outcome_at": res["at"], "r": res["r"], "stored": res["stored"]})
    return {"rule": SYSTEM_RULE, "scoring_rule": RULE, "analyst": SYSTEM_ANALYST, "as_of": now,
            "definition": (f"one call per asset when the daily structure reads UP or DOWN: {SYSTEM_ATR_MULT} daily ATR "
                           f"with it (target) against {SYSTEM_ATR_MULT} daily ATR the other way (invalidation); a "
                           f"coin is right half the time; one at a time; one per daily bar; {SYSTEM_EXPIRY_DAYS} days"),
            "board": scoreboard(out), "rows": out, "authority": AUTHORITY}

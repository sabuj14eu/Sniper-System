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

AUTHORITY = ("a record of what outside analysts said and what price then did. Information only — no engine, "
             "lane, v7 or brain reads it, and a good score here is one population, not a rule")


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

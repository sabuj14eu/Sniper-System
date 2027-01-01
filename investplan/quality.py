"""The data-quality gate. It decides FIRST: a plan is built only on data that passed it.

Six checks, each printing its value and its limit. The grade is the WORST single check:
GOOD, THIN (the page is built and says THIN everywhere) or NOT USABLE (nothing below is built).
Stale or missing is never a pass (FRESHNESS LAW). Standard library only.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta
from statistics import median

from investplan.rules import RULES, Bar

_RANK = {"GOOD": 0, "THIN": 1, "NOT USABLE": 2}


def _c(key: str, label: str, grade: str, value, limit: str, note: str) -> dict:
    return {"key": key, "label": label, "grade": grade, "value": value, "limit": limit, "note": note}


def _last_bar(bars: list[Bar], market: str, now: datetime, sessions_behind: int | None, not_witnessed: bool) -> dict:
    label = "Last closed daily bar"
    last = bars[-1]
    age_h = round((now - last.closed_at).total_seconds() / 3600, 1)
    if market == "STOCK":
        lim = f"the last completed session, or {RULES['stock_max_sessions_behind']} behind (the bar is stored at the next session's build)"
        if sessions_behind is None:
            return _c("last_bar", label, "NOT USABLE", str(last.day), lim, "how many sessions behind: NOT KNOWN — not counted as fresh")
        if sessions_behind > RULES["stock_max_sessions_behind"]:
            return _c("last_bar", label, "NOT USABLE", str(last.day), lim, f"{sessions_behind} sessions behind the last completed session")
        note = "it is the last completed session" if sessions_behind <= 0 else "one session behind: the newest session's bar is stored at the next build"
        if not_witnessed:
            return _c("last_bar", label, "THIN", str(last.day), lim, note + "; daily bar after 6 Dec 2026: meaning NOT WITNESSED (the overnight session began that day)")
        return _c("last_bar", label, "GOOD", str(last.day), lim, note)
    max_h = RULES["crypto_max_age_h"] if market == "CRYPTO" else RULES["mt5_max_age_h"]
    lim = f"closed at most {max_h} h ago"
    if age_h < 0:
        return _c("last_bar", label, "NOT USABLE", str(last.day), lim, "the bar closes in the future: not a closed bar")
    if age_h > max_h:
        return _c("last_bar", label, "NOT USABLE", str(last.day), lim, f"closed {age_h} h ago — stale, not used")
    return _c("last_bar", label, "GOOD", str(last.day), lim, f"closed {age_h} h ago")


def _history(bars: list[Bar]) -> dict:
    days = (bars[-1].day - bars[0].day).days + 1
    lim = f"GOOD from {RULES['min_days_good']} days (3 years); NOT USABLE under {RULES['min_days_thin']} days"
    g = "GOOD" if days >= RULES["min_days_good"] else "THIN" if days >= RULES["min_days_thin"] else "NOT USABLE"
    return _c("history", "Stored daily history", g, days, lim, f"{len(bars)} closed daily bars from {bars[0].day} to {bars[-1].day}; nothing before that is known here")


def _gaps(bars: list[Bar], expected_days: list[date] | None) -> dict:
    label = "Missing days"
    recent_from = bars[-1].day - timedelta(days=RULES["gap_recent_days"])
    if expected_days is not None:
        have = {b.day for b in bars}
        want = [d for d in expected_days if bars[0].day <= d <= bars[-1].day]
        missing = [d for d in want if d not in have]
        base, how = max(1, len(want)), "against the market's own calendar"
    else:
        k = RULES["mt5_gap_weekdays"]
        missing = []
        for a, b in zip(bars, bars[1:]):
            between = [a.day + timedelta(days=i) for i in range(1, (b.day - a.day).days)]
            lost = [d for d in between if d.weekday() < 5]
            if len(lost) >= k:                       # one missing weekday is a holiday; two or more are missing days
                missing += lost
        base = max(1, len(bars) + len(missing))
        how = f"weekdays missing between two neighbouring bars, counted when {k} or more are missing in a row (no exchange calendar is held for a broker symbol; one missing weekday is read as a holiday)"
    pct = round(100.0 * len(missing) / base, 2)
    recent = [d for d in missing if d >= recent_from]
    lim = f"GOOD: none in the newest {RULES['gap_recent_days']} days and at most {RULES['gap_good_pct']} % overall; NOT USABLE above {RULES['gap_unusable_pct']} %"
    if pct > RULES["gap_unusable_pct"]:
        g = "NOT USABLE"
    elif recent or pct > RULES["gap_good_pct"]:
        g = "THIN"
    else:
        g = "GOOD"
    note = f"{len(missing)} missing ({pct} %), {len(recent)} of them in the newest {RULES['gap_recent_days']} days; {how}"
    if missing:
        note += f"; newest: {max(missing)}"
    return _c("gaps", label, g, len(missing), lim, note)


def _bad(bars: list[Bar]) -> dict:
    bad = [b.day for b in bars if not all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in (b.open, b.high, b.low, b.close))
           or b.high < b.low or not (b.low <= b.close <= b.high)]
    twice = [b.day for a, b in zip(bars, bars[1:]) if b.day <= a.day]
    notes = []
    if bad:
        notes.append(f"{len(bad)} bars are not sound (price not above 0, high below low, or close outside high..low); first: {bad[0]}")
    if twice:
        notes.append(f"two bars on one day, or days out of order, {len(twice)} times (two feeds mixed in one series?); first: {twice[0]}")
    return _c("bad_bars", "Unsound bars", "NOT USABLE" if (bad or twice) else "GOOD", len(bad) + len(twice), "none", "; ".join(notes) or "none")


def _liquidity(bars: list[Bar], market: str) -> dict:
    label = f"Liquidity (median money a day, newest {RULES['liq_bars']} bars)"
    if market == "MT5":
        return _c("liquidity", label, "NOT MEASURED", None, "not applied to a broker CFD",
                  "NOT MEASURED — a broker's tick volume is not money; this line is neither a pass nor a fail")
    floor = RULES["liq_floor"][market]
    lim = f"GOOD from {floor * RULES['liq_good_mult']:,.0f}; NOT USABLE under {floor:,.0f}"
    vals = [b.money for b in bars[-RULES["liq_bars"]:] if b.money is not None]
    if len(vals) < min(RULES["liq_bars"], len(bars)) or not vals:
        return _c("liquidity", label, "NOT USABLE", None, lim, "money is not stored for every one of these bars — not computable, not counted as liquid")
    m = median(vals)
    g = "GOOD" if m >= floor * RULES["liq_good_mult"] else "THIN" if m >= floor else "NOT USABLE"
    return _c("liquidity", label, g, round(m), lim, f"median {m:,.0f} a day from the same stored bars")


def _jump(bars: list[Bar], market: str) -> dict:
    label = "One-day step (an unadjusted split)"
    lim = f"no close-to-close change at or beyond {RULES['jump_down'] * 100:.0f} % or +{RULES['jump_up'] * 100:.0f} %"
    if market not in RULES["jump_markets"]:
        return _c("jump", label, "GOOD", None, "not applied to Binance spot (no splits; real one-day falls near 40 % have happened)", "not applied")
    hits = [(b.day, b.close / a.close - 1) for a, b in zip(bars, bars[1:]) if a.close > 0 and (b.close / a.close - 1 <= RULES["jump_down"] or b.close / a.close - 1 >= RULES["jump_up"])]
    if not hits:
        return _c("jump", label, "GOOD", 0, lim, "none")
    d, ch = hits[-1]
    return _c("jump", label, "NOT USABLE", len(hits), lim,
              f"{len(hits)} such step(s); newest {d} ({ch * 100:+.1f} % in one day) — possible unadjusted split; not used until a person has looked")


def grade(bars: list[Bar], market: str, now: datetime, expected_days: list[date] | None = None,
          sessions_behind: int | None = None, not_witnessed: bool = False) -> dict:
    """The grade of one stored daily series. Never raises on an empty or odd series."""
    if not bars:
        c = _c("last_bar", "Last closed daily bar", "NOT USABLE", None, "a stored closed daily bar", "no stored daily bars for this asset — nothing is estimated from nothing")
        return {"grade": "NOT USABLE", "checks": [c], "stop": True}
    checks = [_last_bar(bars, market, now, sessions_behind, not_witnessed), _history(bars), _gaps(bars, expected_days), _bad(bars),
              _liquidity(bars, market), _jump(bars, market)]
    worst = max((c["grade"] for c in checks if c["grade"] in _RANK), key=_RANK.get)
    return {"grade": worst, "checks": checks, "stop": worst == "NOT USABLE"}

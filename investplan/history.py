"""Where the price stands in its own stored history, and what that history did over a holding time.

A DESCRIPTION OF THE PAST, not a forecast and not a tested rule. Every number of the table comes from ONE
grid of INDEPENDENT windows (no two share a day), so the printed n is the real amount of evidence; the
"state like today's" row is a SUBSET of that grid, and a split sample is a smaller sample. The state's
buckets are fixed in `rules.RULES` before looking. Point-in-time: a day's state reads bars up to that day
only. Standard library only.
"""
from __future__ import annotations

import bisect
import math
import random
from datetime import timedelta
from statistics import median

from investplan.rules import RULES, Bar, label

BUCKET_WORDS = ["0 to 10 %", "10 to 25 %", "25 to 50 %", "more than 50 %"]


def _bucket(dd: float) -> int:
    for i, edge in enumerate(RULES["dd_buckets"]):
        if dd > edge:
            return i
    return len(RULES["dd_buckets"])


def states(bars: list[Bar]) -> list[tuple[int, bool] | None]:
    """Per bar: (drawdown bucket of the close below the highest stored close SO FAR, close >= 200-day average).
    None until 200 bars exist."""
    n_sma = RULES["sma_days"]
    out: list[tuple[int, bool] | None] = []
    peak = run = 0.0
    for i, b in enumerate(bars):
        peak = max(peak, b.close)
        run += b.close
        if i >= n_sma:
            run -= bars[i - n_sma].close
        if i < n_sma - 1 or peak <= 0:
            out.append(None)
            continue
        out.append((_bucket(b.close / peak - 1), b.close >= run / n_sma))
    return out


def state_words(state: tuple[int, bool] | None) -> str:
    if state is None:
        return f"NOT KNOWN — fewer than {RULES['sma_days']} stored daily bars"
    return f"the close is {BUCKET_WORDS[state[0]]} under the highest stored close, and {'at or above' if state[1] else 'below'} the {RULES['sma_days']}-day average"


def _vol(closes: list[float], periods_per_year: float) -> float | None:
    rets = [math.log(b / a) for a, b in zip(closes, closes[1:]) if a > 0 and b > 0]
    if len(rets) < 20:
        return None
    m = sum(rets) / len(rets)
    return round(math.sqrt(sum((r - m) ** 2 for r in rets) / (len(rets) - 1)) * math.sqrt(periods_per_year) * 100, 1)


def position(bars: list[Bar], periods_per_year: float) -> dict:
    """Where the last close stands in the stored history. Percent values; None where not computable."""
    if not bars:
        return {"last_close": None, "last_day": None, "below_high_pct": None, "high_day": None, "range_pos": None, "vs_sma200_pct": None,
                "sma200": None, "vol_30d": None, "vol_1y": None, "n_bars": 0}
    closes = [b.close for b in bars]
    last = closes[-1]
    hi_i = max(range(len(closes)), key=closes.__getitem__)
    n_sma = RULES["sma_days"]
    sma = sum(closes[-n_sma:]) / n_sma if len(closes) >= n_sma else None
    year = int(round(periods_per_year))
    return {"last_close": last, "last_day": bars[-1].day, "n_bars": len(bars),
            "below_high_pct": round((last / closes[hi_i] - 1) * 100, 2) if closes[hi_i] > 0 else None, "high_day": bars[hi_i].day,
            "range_pos": round(100.0 * sum(1 for c in closes if c <= last) / len(closes), 2),
            "sma200": sma, "vs_sma200_pct": round((last / sma - 1) * 100, 2) if sma else None,
            "vol_30d": _vol(closes[-31:], periods_per_year), "vol_1y": _vol(closes[-(year + 1):], periods_per_year)}


def grid(bars: list[Bar], hold_days: int) -> list[dict]:
    """Independent windows, newest first. A window ENDS at a closed bar and STARTS at the earliest bar dated no more than
    `hold_days` before it, so it is never longer than the holding time (on a series without weekends it is up to two days
    shorter); the next (older) window ends where this one starts. Only fully closed windows exist."""
    out: list[dict] = []
    if len(bars) < 2 or hold_days <= 0:
        return out
    days = [b.day for b in bars]
    e = len(bars) - 1
    while e > 0:
        first = days[e] - timedelta(days=hold_days)
        if first < days[0]:              # the stored history does not reach back a whole holding time from here: no more windows
            break
        s = bisect.bisect_left(days, first, 0, e)
        if s >= e:                       # no bar within the holding time before this one (a hole): no window ends here
            e -= 1
            continue
        c0 = bars[s].close
        if c0 > 0:
            out.append({"start_i": s, "end_i": e, "start_day": days[s], "end_day": days[e], "ret": bars[e].close / c0 - 1,
                        "fall": min(b.low for b in bars[s + 1:e + 1]) / c0 - 1,
                        "rise": max(b.high for b in bars[s + 1:e + 1]) / c0 - 1})
        e = s
    return out


def worst_fall_any(bars: list[Bar], hold_days: int) -> dict | None:
    """The deepest fall from a close to a later low within `hold_days`, looked for from EVERY start day. Not a count of
    evidence (the stretches overlap): one extreme, and an extreme needs no independence. The grid's own worst fall misses
    a fall that straddles two of its windows (review of 1 Jan 2027: medians of -40 % against -45 % at 30 days)."""
    if len(bars) < 2 or hold_days <= 0:
        return None
    days = [b.day for b in bars]
    lows = [b.low for b in bars]
    best = None
    for i in range(len(bars) - 1):
        c0 = bars[i].close
        hi = bisect.bisect_right(days, days[i] + timedelta(days=hold_days), i + 1)
        if hi <= i + 1 or c0 <= 0:
            continue
        lo = min(lows[i + 1:hi])
        fall = lo / c0 - 1
        if best is None or fall < best["fall"]:
            best = {"fall": fall, "start_day": days[i], "start_i": i, "low": lo, "hi": hi}
    if best is None:
        return None
    j = lows.index(best["low"], best["start_i"] + 1, best["hi"])
    return {"fall": best["fall"], "start_day": best["start_day"], "low_day": days[j]}


def reach_share(rises: list[float], pct: float) -> float | None:
    """The share of the independent windows in which the price rose at least `pct` above its starting close at some
    point. A count of the past, not a chance of the future."""
    return None if not rises else sum(1 for r in rises if r >= pct) / len(rises)


def target(windows: list[dict]) -> dict:
    """The TP a card takes from history: the largest rise that at least RULES['target_reach_share'] of the independent
    windows reached — a rise that happened, picked by count, not a value between two. There is none (pct None, with the
    reason in `why`) with fewer than `luck_n` windows, and none when that rise is not above the starting close: a number
    from a handful of windows, or a "target" at or under the price, would look like knowledge."""
    share = RULES["target_reach_share"]
    n = len(windows)
    rises = sorted(w["rise"] for w in windows)
    out = {"pct": None, "n": n, "label": label(n), "share": share, "reached": None, "why": "", "rises": rises}
    if label(n) == "LUCK":
        out["why"] = f"fewer than {RULES['luck_n']} independent windows in the stored history ({n})"
        return out
    pct = rises[n - math.ceil(share * n)]
    if pct <= 0:
        out["why"] = f"in at least half of the {n} independent windows the price did not rise above its starting close"
        return out
    out["pct"], out["reached"] = pct, sum(1 for r in rises if r >= pct)
    return out


def floor(windows: list[dict]) -> dict:
    """The wrong-below price a plan takes when the user types none: the fall that at least RULES['auto_keep_share'] of the
    independent windows did NOT go under (the smallest such fall; only about one window in ten fell deeper) — a fall that
    happened, picked by count. `kept` counts the windows whose lowest low was at or above it. None (with the reason in `why`) with
    fewer than `luck_n` windows, and none when that fall is not under the starting close. A description of the past: the
    price was under it inside about one window in ten, and nothing says it holds there."""
    keep = RULES["auto_keep_share"]
    n = len(windows)
    falls = sorted((w["fall"] for w in windows), reverse=True)            # the smallest fall first
    out = {"pct": None, "n": n, "label": label(n), "share": keep, "kept": None, "why": ""}
    if label(n) == "LUCK":
        out["why"] = f"fewer than {RULES['luck_n']} independent windows in the stored history ({n})"
        return out
    pct = falls[math.ceil(round(keep * n, 9)) - 1]
    if pct >= 0 or pct <= -1:
        out["why"] = (f"in at least nine of ten of the {n} independent windows the price did not fall under its starting close" if pct >= 0
                      else f"more than one in ten of the {n} independent windows fell to nothing")
        return out
    out["pct"], out["kept"] = pct, sum(1 for f in falls if f >= pct)
    return out


def _pct(sorted_vals: list[float], q: float) -> float | None:
    """Percentile by linear interpolation between order statistics (q in 0..1)."""
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def _row(windows: list[dict]) -> dict:
    n = len(windows)
    if not n:
        return {"n": 0, "label": label(0), "median": None, "p10": None, "p90": None, "share_up": None, "median_fall": None, "worst_fall": None}
    rets = sorted(w["ret"] for w in windows)
    falls = sorted(w["fall"] for w in windows)
    return {"n": n, "label": label(n), "median": _pct(rets, 0.5), "p10": _pct(rets, 0.1), "p90": _pct(rets, 0.9),
            "share_up": sum(1 for r in rets if r > 0) / n, "median_fall": _pct(falls, 0.5), "worst_fall": falls[0]}


def _diff(windows: list[dict], in_state: list[bool]) -> dict:
    """Interval of (median of the windows in the state − median of the OTHER windows), resampling the grid's
    windows with replacement. The other windows, not all windows: a subset compared with its own superset
    hides a real difference as soon as the subset is a large share of it."""
    n = len(windows)
    rets = [w["ret"] for w in windows]
    rnd = random.Random(RULES["bootstrap_seed"])
    diffs = []
    for _ in range(RULES["bootstrap_n"]):
        idx = rnd.choices(range(n), k=n)
        sub = [rets[i] for i in idx if in_state[i]]
        rest = [rets[i] for i in idx if not in_state[i]]
        if sub and rest:
            diffs.append(median(sub) - median(rest))
    diffs.sort()
    return {"lo": _pct(diffs, 0.025), "hi": _pct(diffs, 0.975)}


def table(bars: list[Bar], hold_days: int, today_state: tuple[int, bool] | None = None) -> dict:
    """The two rows for one holding time: all independent windows, and those that began in a state like today's."""
    st = states(bars)
    today = today_state if today_state is not None else (st[-1] if st else None)
    windows = grid(bars, hold_days)
    notes = ["a description of this asset's own stored past, not a forecast; the buckets were fixed before looking",
             f"every number comes from independent windows only (no two share a day); percentile method: linear interpolation"]
    out = {"hold_days": hold_days, "all": _row(windows), "state": None, "state_words": state_words(today), "notes": notes,
           "diff": {"lo": None, "hi": None, "verdict": "CANNOT SEPARATE", "n_other": None}, "worst_any": worst_fall_any(bars, hold_days), "target": target(windows), "floor": floor(windows), "first_day": bars[0].day if bars else None, "last_day": bars[-1].day if bars else None}
    if today is None:
        notes.append(f"the state row is not computed: fewer than {RULES['sma_days']} stored daily bars, so today's state is NOT KNOWN")
        return out
    in_state = [st[w["start_i"]] == today for w in windows]
    sub = [w for w, ok in zip(windows, in_state) if ok]
    out["state"] = _row(sub)
    n_other = len(windows) - len(sub)
    out["diff"]["n_other"] = n_other
    if out["state"]["label"] != "LUCK" and label(n_other) != "LUCK":
        d = _diff(windows, in_state)
        d["verdict"] = "DIFFERENT" if d["lo"] is not None and (d["lo"] > 0 or d["hi"] < 0) else "CANNOT SEPARATE"
        d["n_other"] = n_other
        out["diff"] = d
    return out

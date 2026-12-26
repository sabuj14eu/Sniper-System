"""Fill engine on 1m bars. Mirrors Crypto Hunter's rules (cryptohunter/signals.py `advance`, replay.py `judge`), read 2026-12-25:

  LIMIT  fills only when a bar trades THROUGH the limit (strictly beyond; the scanner asks for one tick, no historical tick
         table exists here so the test is a strict inequality); the fill is AT the limit, never better.
  STOP   fills when a bar TOUCHES the entry (high >= entry for a buy); if the bar OPENED beyond it, at the open (worse).
  MARKET (studies whose entry is "the close of the confirming bar"): filled at the OPEN of the first 1m bar after the bar on
         which the setup became known. The scanner has no such order; this is this harness's stricter reading of "at close".
  Entry is only possible on 1m bars that open at or after the close of the setup's bar.
  Before the fill: a study-timeframe CLOSE beyond the invalidation level ends the plan INVALIDATED (the scanner checks the
         entry first inside a candle, then the close; so does this).
  The bar that fills a LIMIT / STOP and also reaches the stop  -> AMBIGUOUS (no result). Targets are not judged in that bar.
  After the fill, bar by bar: stop and TP2 in one bar, or stop and a not-yet-reached TP1 in one bar -> AMBIGUOUS.
         stop -> result -|fill - SL| / R.   TP2 -> result +|TP2 - fill| / R.   TP1 is a MARKER only (the scanner takes
         nothing off at TP1 and does not move the stop).  R = |planned entry - SL|.
  At the end of the plan's horizon: not filled -> UNFILLED (no result); filled and open -> EXPIRED, marked to the close of
         the last 1m bar of the horizon (an administrative exit; counted in R, reported apart).
  A missing minute (NaN) before the plan is decided -> BREAK (no result). The horizon running past the stored SEARCH data
         -> CENSORED (no result; the holdout is never read to finish a plan).
"""
from __future__ import annotations

import numpy as np

UNFILLED, INVALIDATED, AMBIGUOUS, SL, TP2, EXPIRED, BREAK, CENSORED = ("UNFILLED", "INVALIDATED", "AMBIGUOUS", "SL", "TP2", "EXPIRED", "BREAK", "CENSORED")
RESOLVED = (SL, TP2, EXPIRED)            # entered, with a result in R
ST_CODE = {UNFILLED: 0, INVALIDATED: 1, AMBIGUOUS: 2, SL: 3, TP2: 4, EXPIRED: 5, BREAK: 6, CENSORED: 7}
CODE_ST = {v: k for k, v in ST_CODE.items()}


def _first(mask: np.ndarray) -> int:
    """Index of the first True, or len(mask) when none."""
    if mask.size == 0:
        return 0
    k = int(mask.argmax())
    return k if mask[k] else mask.size


def simulate(m1, direction: int, entry_type: str, entry: float, sl: float, tp1: float, tp2: float,
             known_idx: int, horizon_min: int, tf_min: int, invalidation: float | None = None, limit_idx: int | None = None) -> dict:
    """Judge one plan. `known_idx` = 1m index of the first minute after the setup's bar closed. `horizon_min` = horizon in
    minutes (bars of the study timeframe x tf_min). `limit_idx` (exclusive) caps the readable data (default: all stored)."""
    end = known_idx + horizon_min
    cap = m1.n if limit_idx is None else min(limit_idx, m1.n)
    out = {"status": None, "fill": None, "fill_idx": None, "exit_idx": None, "tp1": False, "gross_r": None, "exit": None}
    risk = abs(entry - sl)
    if not (risk > 0) or known_idx < 0:
        raise ValueError("plan without risk or before the data")
    if end > cap:
        out["status"] = CENSORED
        return out
    nm = int(m1.next_missing[known_idx]) if known_idx < m1.n else m1.n      # first missing minute at or after known_idx
    H = m1.h[known_idx:end]
    L = m1.l[known_idx:end]
    n = end - known_idx
    brk = nm - known_idx if nm < end else n            # local index of the first missing minute (n when none)
    long = direction > 0
    # ---------------------------------------------------------------- entry
    if entry_type == "MARKET":
        e = 0
        if brk == 0:
            out["status"] = BREAK
            return out
        fill = float(m1.o[known_idx])
        start = 0                                       # the whole first bar is after the fill
    else:
        if entry_type == "LIMIT":
            cross = (L < entry) if long else (H > entry)
        elif entry_type == "STOP":
            cross = (H >= entry) if long else (L <= entry)
        else:
            raise ValueError(entry_type)
        e = _first(cross)
        v = n
        if invalidation is not None:
            # study-timeframe closes: the 1m bar that ends a tf bar; local index k is the last minute of a tf bar when (known_idx + k + 1) % tf_min == grid
            first_close = (tf_min - 1 - (known_idx % tf_min)) % tf_min if tf_min > 1 else 0
            C = m1.c[known_idx + first_close:end:tf_min]
            through = (C < invalidation) if long else (C > invalidation)
            kv = _first(through)
            v = first_close + kv * tf_min if kv < through.size else n
        first_event = min(e, v)
        if brk < n and brk <= first_event:
            out["status"] = BREAK                       # a missing minute before the plan was filled or cancelled
            return out
        if v < e:
            out["status"], out["exit_idx"] = INVALIDATED, known_idx + v
            return out
        if e >= n:
            out["status"] = UNFILLED
            return out
        if entry_type == "LIMIT":
            fill = float(entry)
        else:
            op = float(m1.o[known_idx + e])
            fill = op if ((op > entry) if long else (op < entry)) else float(entry)
        hit_sl_e = (L[e] <= sl) if long else (H[e] >= sl)
        if hit_sl_e:
            # amb (diagnostic, REVIEW 2026-12-26): a LIMIT that is traded through and reaches the stop in the same minute can
            # only have been filled first (the limit lies between the price before and the stop) -> a CERTAIN loss. A STOP
            # entry and its stop in one minute is truly unordered.
            out.update(status=AMBIGUOUS, fill=fill, fill_idx=known_idx + e, exit_idx=known_idx + e, exit="ENTRY_BAR",
                       amb="CERTAIN_LOSS" if entry_type == "LIMIT" else "UNORDERED")
            return out
        start = e + 1
    out["fill"], out["fill_idx"] = fill, known_idx + e
    # ---------------------------------------------------------------- after the fill
    Hs, Ls = H[start:], L[start:]
    m = Hs.size
    if long:
        i_sl, i_t1, i_t2 = _first(Ls <= sl), _first(Hs >= tp1), _first(Hs >= tp2)
    else:
        i_sl, i_t1, i_t2 = _first(Hs >= sl), _first(Ls <= tp1), _first(Ls <= tp2)
    b = brk - start if brk < n else m                   # first missing minute after the fill (local to Hs)
    first_final = min(i_sl, i_t2)                       # the first bar that can end the trade (TP1 never ends it)
    if b < m and b < first_final:
        # a missing minute before the trade ended; TP1 may or may not have come first — no result either way
        out["status"] = BREAK
        out["tp1"] = bool(i_t1 < b)
        return out
    if i_sl >= m and i_t2 >= m:
        out["tp1"] = bool(i_t1 < m)
        out["status"], out["exit"], out["exit_idx"] = EXPIRED, "EXPIRED_MTM", end - 1
        last_close = float(m1.c[end - 1])
        out["gross_r"] = direction * (last_close - fill) / risk
        return out
    if i_sl <= i_t1:
        if i_sl == i_t1:                                # stop and a not-yet-reached TP1 in one bar (covers stop+TP2 too)
            # amb (diagnostic): TP1 ends nothing, so stop + TP1 without TP2 in that minute is a CERTAIN loss in R
            out.update(status=AMBIGUOUS, exit="STOP_AND_TARGET", exit_idx=known_idx + start + i_sl,
                       amb="UNORDERED" if i_t2 == i_sl else "CERTAIN_LOSS")
            return out
        out.update(status=SL, exit="SL", exit_idx=known_idx + start + i_sl, gross_r=-abs(fill - sl) / risk)
        return out
    out["tp1"] = True                                   # TP1 was reached in an earlier bar than the stop
    if i_t2 < i_sl:
        out.update(status=TP2, exit="TP2", exit_idx=known_idx + start + i_t2, gross_r=abs(tp2 - fill) / risk)
        return out
    if i_t2 == i_sl:
        out.update(status=AMBIGUOUS, exit="STOP_AND_TARGET", exit_idx=known_idx + start + i_sl, amb="UNORDERED")
        return out
    out.update(status=SL, exit="SL", exit_idx=known_idx + start + i_sl, gross_r=-abs(fill - sl) / risk)
    return out

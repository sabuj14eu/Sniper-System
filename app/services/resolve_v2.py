"""lane-resolve-v2 -- the outcome rules BESIDE the frozen ones. Pure: no database, no clock, no I/O.

WHY A SECOND RULESET. The frozen resolver (`collector.resolve_detailed`, `ai_analyst._resolve`,
ruleset `lane-resolve-v1`) may credit a take-profit on the very bar that fills the limit entry. BUY entry 100,
SL 99, TP 103; one bar O 103.5 H 104 L 100 C 100.2 -> TP1 +3.0R, although the high came before the fill. One
bar's open/high/low/close cannot say which came first (docs/FIVE_CHECKS_2026-12-02.md, section 3+4, finding 1).
Frozen engines never change in place and recorded evidence is never redefined, so v1 and every value it stored
stay exactly as they are; this file is a NEW versioned reading stored in its own columns.

THE V2 RULE.
  * The fill bar may FILL and may STOP OUT. It may NOT take profit: the target counts from the next bar on.
  * Same-bar SL-first stays, on every bar, exactly as in v1.
  * When the 1m candles inside the fill bar are supplied, they decide the fill bar honestly: the target reached
    on a 1m bar strictly AFTER the fill minute, with no stop before it, is a take-profit. When the 1m bars cannot
    separate (fill and target, or fill and stop, share one minute) the conservative rule applies and says so.
  * Everything else -- trigger first, R units, no costs, TIMEOUT marked at the last close, NO-FILL -- is v1.
So v2 differs from v1 ONLY on rows where v1 took profit on the fill bar; a property test pins that.

`fill_bar` says WHY, machine-readable, on every filled row:
  NO_TP_CONFLICT                 the fill bar did not reach the target, or it stopped out: nothing to decide
  TP_AFTER_FILL_1M               1m bars show the target after the fill -> TP1 on the fill bar stands
  NO_TP_AFTER_FILL_1M            1m bars show the target was NOT reached after the fill; the walk goes on
  CONSERVATIVE_NO_1M             no 1m bars to look inside with; the target counts from the next bar
  CONSERVATIVE_CANNOT_SEPARATE   1m bars hold fill and target/stop in one minute; the target counts from the next bar

`probe` and `inside_bar` were born in scripts/outcome_replay.py (v5.247, the read-only measurement) and live
here now so that the measurement and the ruleset are ONE piece of code; the script imports them from here.
Nothing in this module can emit a signal, reach an executor or write a row.
"""
from __future__ import annotations

RULESET_V2 = "lane-resolve-v2"

TARGET_AFTER, TARGET_NOT_AFTER = "TARGET AFTER FILL", "TARGET NOT AFTER"
CANNOT, NO_1M = "CANNOT SEPARATE", "NO 1m CANDLES"

NO_TP_CONFLICT = "NO_TP_CONFLICT"
TP_AFTER_FILL_1M = "TP_AFTER_FILL_1M"
NO_TP_AFTER_FILL_1M = "NO_TP_AFTER_FILL_1M"
CONSERVATIVE_NO_1M = "CONSERVATIVE_NO_1M"
CONSERVATIVE_CANNOT_SEPARATE = "CONSERVATIVE_CANNOT_SEPARATE"
FILL_BAR_WORDS = (NO_TP_CONFLICT, TP_AFTER_FILL_1M, NO_TP_AFTER_FILL_1M, CONSERVATIVE_NO_1M,
                  CONSERVATIVE_CANNOT_SEPARATE)
_BY_VERDICT = {TARGET_AFTER: TP_AFTER_FILL_1M, TARGET_NOT_AFTER: NO_TP_AFTER_FILL_1M,
               CANNOT: CONSERVATIVE_CANNOT_SEPARATE, NO_1M: CONSERVATIVE_NO_1M}


def probe(direction: str, entry, sl, tp1, bars: list) -> dict:
    """The frozen rules walked once more, keeping what they throw away: WHICH bar filled and
    WHICH bar ended it. Returns the frozen outcome and, beside it, the conservative reading.
    `tests/test_outcome_replay_5247.py` pins `frozen` to `collector.resolve_detailed` on random
    series, so this walk cannot drift from the engine it describes."""
    res = {"frozen": "WAIT", "frozen_r": None, "fill_i": None, "exit_i": None,
           "cons": "WAIT", "cons_r": None}
    if direction not in ("BUY", "SELL") or not entry or not sl or not tp1:
        return res
    risk = abs(entry - sl)
    if risk <= 0:
        res["frozen"] = res["cons"] = "INVALIDATED"
        return res
    reward = round(abs(tp1 - entry) / risk, 3)
    buy = direction == "BUY"
    for key, tp_on_fill_bar in (("frozen", True), ("cons", False)):
        fill = None
        for i, c in enumerate(bars):
            if fill is None:
                if not (c.low <= entry if buy else c.high >= entry):
                    continue
                fill = i
            stop = c.low <= sl if buy else c.high >= sl
            target = c.high >= tp1 if buy else c.low <= tp1
            if stop:
                res[key], res[key + "_r"] = "SL", -1.0
            elif target and (tp_on_fill_bar or i > fill):
                res[key], res[key + "_r"] = "TP1", reward
            else:
                continue
            if key == "frozen":
                res["exit_i"] = i
            break
        if key == "frozen":
            res["fill_i"] = fill
        if fill is None:
            res[key] = "NO-FILL"
        elif res[key] == "WAIT":
            last = bars[-1].close
            res[key] = "TIMEOUT"
            res[key + "_r"] = round(((last - entry) if buy else (entry - last)) / risk, 3)
    return res


def inside_bar(direction: str, entry, sl, tp1, minutes: list) -> str:
    """Put one fill-bar TP to the 1m bars inside that bar."""
    if not minutes:
        return NO_1M
    buy = direction == "BUY"
    filled = False
    for m in minutes:
        touch = m.low <= entry if buy else m.high >= entry
        stop = m.low <= sl if buy else m.high >= sl
        target = m.high >= tp1 if buy else m.low <= tp1
        if not filled:
            if not touch:
                continue
            filled = True
            if target or stop:
                return CANNOT            # the same minute fills and ends: order not knowable
            continue
        if stop:
            return CANNOT if target else TARGET_NOT_AFTER
        if target:
            return TARGET_AFTER
    return TARGET_NOT_AFTER if filled else CANNOT


def resolve_v2(direction: str, entry, sl, tp1, candles: list, minutes_of=None) -> dict:
    """One proposal under lane-resolve-v2.

    `candles` is the scoring window, oldest first, closed bars only (the caller's duty, as for v1).
    `minutes_of(bar)` returns the closed 1m bars INSIDE one bar, oldest first, or an empty list; it is asked
    at most once, and only when the fill bar reached the target without reaching the stop. None = no 1m data.

    Returns outcome / r in v1's vocabulary (WAIT, INVALIDATED, NO-FILL, SL, TP1, TIMEOUT), plus `fill_bar`
    (why, see the module text; None when nothing filled), `fill_i`, `time_to_fill_min`, `minutes_seen` and
    `v1` / `v1_r`: what the frozen rule reads on the SAME candles, so the difference is on the row itself."""
    p = probe(direction, entry, sl, tp1, candles)
    out = {"ruleset": RULESET_V2, "outcome": p["frozen"], "r": p["frozen_r"], "fill_bar": None,
           "fill_i": p["fill_i"], "time_to_fill_min": None, "minutes_seen": None,
           "v1": p["frozen"], "v1_r": p["frozen_r"]}
    if p["fill_i"] is None:
        return out                                   # WAIT / INVALIDATED / NO-FILL: the fill bar never existed
    fill = candles[p["fill_i"]]
    out["time_to_fill_min"] = int((fill.ts - candles[0].ts).total_seconds() // 60)
    out["fill_bar"] = NO_TP_CONFLICT
    if not (p["frozen"] == "TP1" and p["exit_i"] == p["fill_i"]):
        return out                                   # v2 == v1 by construction: the same walk
    minutes = list(minutes_of(fill) or []) if minutes_of is not None else []
    out["minutes_seen"] = len(minutes)
    out["fill_bar"] = _BY_VERDICT[inside_bar(direction, entry, sl, tp1, minutes)]
    if out["fill_bar"] != TP_AFTER_FILL_1M:
        out["outcome"], out["r"] = p["cons"], p["cons_r"]
    return out

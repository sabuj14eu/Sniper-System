"""🗽 NY BREAKOUT STATE MACHINE — ny-v2 (v5.25, the P0)

THE FAILING CASE (v5.24 GOLD, 2026-09-03 ~20:12 UTC). The desk read
`RETEST · UP · price back within 0.5 ATR of the broken edge 4495.33`
while the latest closed 15m close was 4474.53 and ATR(15m) 6.8014:
|4495.33 − 4474.53| / 6.8014 = 3.06 ATR. The displayed state could not be
true of the displayed inputs.

ROOT CAUSE. ny-v1 walked the session bar by bar and SET `state = "RETEST"`
when a close landed inside the range within 0.5 ATR of the broken edge —
and no later branch ever cleared it. A next close back inside the range
by 3 ATR matched no transition, so `state` kept the value the previous
bar had given it. The explanation was rebuilt from that stale word, not
from the bar in front of it. RETEST persisted because it had been true.

THE FIX. Every closed bar produces one OBSERVATION from an immutable
FACT PACK (range, broken edge, direction, this bar's close, this bar's
ATR and its vintage, the distance in ATR) and the phase is a FUNCTION of
those facts plus a small explicit memory of the session (which edge
broke, whether it was confirmed, whether a retest has happened). Nothing
is carried forward except that memory, and every phase's predicate is
re-evaluated on every bar. The explanation is generated from the SAME
fact pack the phase was decided from, so it cannot name a number the
decision did not use.

PUBLISHED TRANSITIONS (closed 15m bars only; edge E = the range edge
that broke; d = its direction; ATR = ATR(14) of the closed 15m bars up
to and including the bar being judged):

  PRE_SESSION         now is before the session open — the range is
                      still forming; nothing is judged.
  NO_BREAKOUT         no close outside the pre-NY range so far.
  BREAKOUT_d          latest close beyond E. `confirmed` becomes true on
                      the CONFIRM_CLOSES-th consecutive close beyond E
                      (2, unchanged from ny-v1). One close is a claim,
                      two are a breakout.
  BREAKOUT_FAILED     an UNCONFIRMED break (one close beyond E) followed
                      by a close back inside the range: the poke was
                      rejected. Memory resets; the ladder restarts on
                      the next close outside either edge.
  RETEST_d            after a CONFIRMED break, a close back on the range
                      side of E with |close − E| ≤ RETEST_ATR (0.5) ATR.
                      Re-evaluated EVERY bar: a close farther than 0.5
                      ATR is never RETEST, whatever the previous bar was.
  CONTINUATION_d      after a RETEST, a close beyond E again (one close —
                      the rule the ny-v1 legend already published).
  BACK_IN_RANGE       after a CONFIRMED break, a close back inside the
                      range by MORE than RETEST_ATR from E: the retest
                      failed, price has been accepted back inside.
                      Memory resets; a new break needs two closes again.
  BREAKOUT_(−d)       a close beyond the OTHER edge. From a confirmed
                      break this carries `reversal_of` = d (the ny-v1
                      REVERSAL legend); it confirms like any breakout.
  EXPIRED             now is at or after the session close. The final
                      observation is kept as `final_phase`, history only.

Every rule above is the only rule; there is no hidden reference price,
no cached state, no forming bar and no live tick anywhere in this file.
`walk()` is pure: same facts in, same observations out (tests G and H).
"""
from __future__ import annotations

from datetime import datetime, timedelta

RULE = "ny-v2"
RETEST_ATR = 0.5            # the retest tolerance, unchanged from ny-v1
CONFIRM_CLOSES = 2          # closes beyond the edge that confirm a break
BAR_MIN = 15

PHASES = ("PRE_SESSION", "NO_BREAKOUT",
          "BREAKOUT_UP", "BREAKOUT_DOWN",
          "RETEST_UP", "RETEST_DOWN",
          "CONTINUATION_UP", "CONTINUATION_DOWN",
          "BACK_IN_RANGE", "BREAKOUT_FAILED", "EXPIRED")

# Phases whose direction is a MEASURED fact (price closed beyond a named
# edge). The others carry no side; inventing one would be a forecast.
SIDED = {"BREAKOUT_UP": "UP", "BREAKOUT_DOWN": "DOWN",
         "RETEST_UP": "UP", "RETEST_DOWN": "DOWN",
         "CONTINUATION_UP": "UP", "CONTINUATION_DOWN": "DOWN"}

# The published table, as data, so the page prints the rule it runs.
TRANSITIONS = [
    ("NO_BREAKOUT", "a 15m closes above the range high", "BREAKOUT_UP (one close — a second confirms)"),
    ("NO_BREAKOUT", "a 15m closes below the range low", "BREAKOUT_DOWN (one close — a second confirms)"),
    ("BREAKOUT_d (unconfirmed)", "the next 15m closes beyond the edge again", "BREAKOUT_d CONFIRMED"),
    ("BREAKOUT_d (unconfirmed)", "the next 15m closes back inside the range", "BREAKOUT_FAILED"),
    ("BREAKOUT_d (confirmed)", "a 15m closes back on the range side of the edge within 0.5 ATR", "RETEST_d"),
    ("BREAKOUT_d (confirmed)", "a 15m closes back inside the range more than 0.5 ATR from the edge", "BACK_IN_RANGE"),
    ("BREAKOUT_d (confirmed)", "a 15m closes beyond the OTHER edge", "BREAKOUT_(−d) with reversal_of = d"),
    ("RETEST_d", "a 15m closes beyond the edge again", "CONTINUATION_d"),
    ("RETEST_d", "a 15m closes within 0.5 ATR of the edge again", "RETEST_d (re-evaluated, not remembered)"),
    ("RETEST_d", "a 15m closes more than 0.5 ATR back inside the range", "BACK_IN_RANGE"),
    ("CONTINUATION_d", "a 15m closes back within 0.5 ATR of the edge", "RETEST_d"),
    ("CONTINUATION_d", "a 15m closes more than 0.5 ATR back inside the range", "BACK_IN_RANGE"),
    ("BACK_IN_RANGE / BREAKOUT_FAILED", "a 15m closes beyond either edge", "BREAKOUT_d (the ladder restarts)"),
    ("any", "the session close arrives", "EXPIRED — the last observation is history"),
]


def _memory() -> dict:
    return {"dir": 0, "streak": 0, "confirmed": False, "retested": False,
            "last_event": None, "failed_dir": 0, "reversal_of": None}


def _fmt(x, nd=2):
    return None if x is None else round(float(x), nd)


def evaluate_bar(mem: dict, bar: dict, range_high: float, range_low: float) -> tuple[dict, dict]:
    """One closed bar → (new memory, observation). Pure.

    `bar` = {"ts": open ts, "close": float, "atr": float | None,
             "atr_vintage_ts": open ts of the last bar inside the ATR,
             "atr_bars": int}
    """
    m = dict(mem)
    close = float(bar["close"])
    atr = bar.get("atr")
    side = 1 if close > range_high else -1 if close < range_low else 0
    phase = None
    note = ""

    if side != 0:
        if m["dir"] == side and (m["confirmed"] or m["streak"] >= 1):
            # the same edge again: after a RETEST the streak restarts
            # from 0 but `confirmed`/`retested` are session memory
            m["streak"] += 1
        elif m["dir"] == -side and m["dir"] != 0 and m["confirmed"]:
            # confirmed one way, then a close beyond the OTHER edge
            m.update(reversal_of="UP" if m["dir"] > 0 else "DOWN",
                     dir=side, streak=1, confirmed=False, retested=False)
        else:
            m.update(dir=side, streak=1, confirmed=False, retested=False,
                     reversal_of=None)
        if m["streak"] >= CONFIRM_CLOSES:
            m["confirmed"] = True
        if m["confirmed"] and m["retested"]:
            phase = "CONTINUATION_UP" if side > 0 else "CONTINUATION_DOWN"
        else:
            phase = "BREAKOUT_UP" if side > 0 else "BREAKOUT_DOWN"
        m["last_event"] = None
        m["failed_dir"] = 0
    else:
        if m["confirmed"]:
            edge = range_high if m["dir"] > 0 else range_low
            dist = abs(close - edge)
            # decided on the SAME 2-dp figure the page renders, so the
            # rendered distance and the decision can never disagree at
            # the boundary (0.50 is a retest; 0.51 is not)
            dist_atr = round(dist / atr, 2) if atr else None
            if dist_atr is not None and dist_atr <= RETEST_ATR:
                phase = "RETEST_UP" if m["dir"] > 0 else "RETEST_DOWN"
                m["retested"] = True
                m["streak"] = 0
            else:
                phase = "BACK_IN_RANGE"
                note = ("ATR unavailable — a retest cannot be measured, so "
                        "the close counts as back in range" if dist_atr is None
                        else "")
                m.update(last_event="BACK_IN_RANGE", failed_dir=m["dir"],
                         dir=0, streak=0, confirmed=False, retested=False,
                         reversal_of=None)
        elif m["dir"] != 0 and m["streak"] >= 1:
            phase = "BREAKOUT_FAILED"
            m.update(last_event="BREAKOUT_FAILED", failed_dir=m["dir"],
                     dir=0, streak=0, confirmed=False, retested=False,
                     reversal_of=None)
        elif m["last_event"] in ("BREAKOUT_FAILED", "BACK_IN_RANGE"):
            phase = m["last_event"]
        else:
            phase = "NO_BREAKOUT"

    # -- the immutable fact pack of THIS bar --------------------------------
    # The edge that matters for this observation: the active break's edge,
    # or the edge whose break failed (so the explanation can name it).
    d = m["dir"] if m["dir"] else m["failed_dir"]
    edge = range_high if d > 0 else range_low if d < 0 else None
    direction = "UP" if d > 0 else "DOWN" if d < 0 else None
    dist = None if edge is None else abs(close - edge)
    dist_atr = (dist / atr) if (dist is not None and atr) else None
    ts = bar["ts"]
    obs = {
        "rule": RULE, "phase": phase, "side": SIDED.get(phase),
        "confirmed": bool(m["confirmed"]), "streak": m["streak"],
        "retested": bool(m["retested"]), "reversal_of": m["reversal_of"],
        "range_high": range_high, "range_low": range_low,
        "broken_edge": edge, "breakout_direction": direction,
        "bar_open_ts": ts, "bar_close_ts": ts + timedelta(minutes=BAR_MIN),
        "close": close,
        "atr_tf": "15m", "atr": atr,
        "atr_vintage_ts": bar.get("atr_vintage_ts"),
        "atr_vintage_close_ts": (bar["atr_vintage_ts"] + timedelta(minutes=BAR_MIN)
                                 if bar.get("atr_vintage_ts") else None),
        "atr_bars": bar.get("atr_bars"),
        "distance_to_edge": _fmt(dist, 5), "distance_atr": _fmt(dist_atr, 2),
        "retest_atr": RETEST_ATR, "note": note,
    }
    obs["explanation"] = explain(obs)
    return m, obs


def walk(range_high: float, range_low: float, bars: list[dict]) -> list[dict]:
    """Every closed session bar → one observation, in order. Pure."""
    mem = _memory()
    out = []
    for b in bars:
        mem, obs = evaluate_bar(mem, b, range_high, range_low)
        out.append(obs)
    return out


def explain(o: dict) -> str:
    """The explanation, from the observation's own facts and nothing else.
    Every number printed here is a field of `o`, so a reader can check the
    sentence against the fact pack line by line."""
    p = o["phase"]
    c = o["close"]
    hi, lo = o["range_high"], o["range_low"]
    e = o["broken_edge"]
    da = o["distance_atr"]
    d = o["breakout_direction"]
    word = "above" if d == "UP" else "below"
    back = "below" if d == "UP" else "above"
    da_s = f"{da:.2f} ATR" if da is not None else "an unmeasured distance (no ATR)"
    if p == "NO_BREAKOUT":
        return f"close {c} inside the pre-NY range {lo}–{hi} — no closed break yet"
    if p in ("BREAKOUT_UP", "BREAKOUT_DOWN"):
        if o["confirmed"]:
            return (f"{o['streak']} consecutive closes {word} the range — latest "
                    f"close {c} is {da_s} beyond the broken edge {e}")
        rev = (f" — after a confirmed break {o['reversal_of']}, momentum flipped"
               if o.get("reversal_of") else "")
        return f"one close {word} the range at {c} — a second close confirms{rev}"
    if p in ("RETEST_UP", "RETEST_DOWN"):
        return (f"close {c} is back {back} the broken edge {e} by {da_s} "
                f"(≤ {o['retest_atr']} ATR) — the retest is in progress")
    if p in ("CONTINUATION_UP", "CONTINUATION_DOWN"):
        return (f"the retest held: close {c} is {word} the broken edge {e} "
                f"again ({da_s} beyond)")
    if p == "BACK_IN_RANGE":
        extra = f" · {o['note']}" if o.get("note") else ""
        return (f"close {c} is back inside the range, {da_s} from the edge {e} "
                f"that broke {d} (> {o['retest_atr']} ATR) — that breakout has "
                f"failed its retest{extra}")
    if p == "BREAKOUT_FAILED":
        return (f"closed {word} {e} once, then back inside at {c} — the poke "
                f"was rejected")
    return f"close {c}"


# --------------------------------------------------------------- display map

# ny-v1's legend vocabulary is kept for every consumer that renders
# `state`/`side` (append-only): the canonical phase is added beside it.
def display_state(o: dict | None) -> tuple[str, str | None]:
    if not o:
        return "WATCH", None
    p = o["phase"]
    if p == "NO_BREAKOUT":
        return "WATCH", None
    if p in ("BREAKOUT_UP", "BREAKOUT_DOWN"):
        if o["confirmed"]:
            return "BREAKOUT_CONFIRMED", o["side"]
        return ("REVERSAL" if o.get("reversal_of") else "BREAKOUT_DEVELOPING"), o["side"]
    if p in ("RETEST_UP", "RETEST_DOWN"):
        return "RETEST", o["side"]
    if p in ("CONTINUATION_UP", "CONTINUATION_DOWN"):
        return "CONTINUATION", o["side"]
    if p == "BACK_IN_RANGE":
        return "BACK_IN_RANGE", None
    if p == "BREAKOUT_FAILED":
        return "FAILED_BREAKOUT", None
    return p, None


# ---------------------------------------------------------------- invariants

def check(o: dict) -> list[str]:
    """The invariants one observation must satisfy. Empty list = OK."""
    bad = []
    p = o.get("phase")
    da = o.get("distance_atr")
    if p in ("RETEST_UP", "RETEST_DOWN"):
        if da is None or da > RETEST_ATR:
            bad.append(f"{p} with distance_atr={da} (> {RETEST_ATR})")
    if p in ("RETEST_UP", "RETEST_DOWN", "CONTINUATION_UP", "CONTINUATION_DOWN",
             "BACK_IN_RANGE"):
        if o.get("broken_edge") is None:
            bad.append(f"{p} names no broken edge")
    if p in SIDED and o.get("side") != SIDED[p]:
        bad.append(f"{p} carries side {o.get('side')}")
    # the explanation must carry the same numbers the decision used
    ex = o.get("explanation") or ""
    carries_distance = (p in ("RETEST_UP", "RETEST_DOWN", "CONTINUATION_UP",
                              "CONTINUATION_DOWN", "BACK_IN_RANGE")
                        or (p in ("BREAKOUT_UP", "BREAKOUT_DOWN") and o.get("confirmed")))
    if carries_distance and da is not None and f"{da:.2f} ATR" not in ex:
        bad.append(f"explanation does not carry distance_atr {da:.2f}: {ex!r}")
    if str(o.get("close")) not in ex:
        bad.append(f"explanation does not carry the closed price {o.get('close')}")
    return bad


def check_all(observations: list[dict]) -> list[str]:
    bad = []
    for o in observations:
        for b in check(o):
            bad.append(f"{o.get('bar_open_ts'):%H:%M} {b}" if o.get("bar_open_ts") else b)
    return bad


def atr_series(rows, period: int = 14) -> list[tuple[float | None, int]]:
    """ATR(14) as of EACH bar, from the closed bars up to and including it
    — the one ATR definition (scanner.atr) applied per bar, so a bar
    judged at 14:15 uses the ATR that existed at 14:15, never a newer one
    wearing an older timestamp."""
    from app.services.scanner import atr

    out = []
    for i in range(len(rows)):
        prefix = rows[: i + 1]
        out.append((atr(prefix, period), len(prefix)))
    return out

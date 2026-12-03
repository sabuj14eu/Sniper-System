"""📐 STRUCTURE — one classifier, one vocabulary (v5.25, item 5)

WHY THIS EXISTS. The v5.24 GOLD screens said, at the same instant,
`STRUCTURE UNKNOWN`, `blocked by: STRUCTURE_MIXED`, `LIVE MIXED` and
`this is NOT 'mixed': nothing was measured`. One classifier produced
all of them (scanner.structure_state) — but its UNKNOWN was `None`, one
lane reason code covered both MIXED and UNKNOWN, and two templates
rendered `None` as "MIXED" with `or 'MIXED'`. Four spellings of two
facts.

THE VOCABULARY (the only four words any page may print for a structure):

  UNKNOWN   nothing was measured — fewer than MIN_BARS closed bars, or
            fewer than two confirmed swing highs / swing lows.
  HH/HL     the last two confirmed swing highs are rising AND the last
            two confirmed swing lows are rising.
  LH/LL     both falling.
  MIXED     measured, and neither — the swings disagree.

THE RULE (published; the classifier is `classify`, the lookback is the
bars handed to it):
  swing = 3: a bar is a confirmed swing high when its high is the highest
  of the 7-bar window centred on it (3 each side), a swing low likewise.
  A swing is CONFIRMED only when 3 bars have closed after it, so the
  newest 3 bars can never form a swing — no repainting. The classifier
  compares the last two confirmed swing highs and the last two confirmed
  swing lows. MIN_BARS = 2*swing + 5 = 11 closed bars.

`STRUCTURE_MIXED` remains the lane reason code for MEASURED MIXED only;
`STRUCTURE_UNKNOWN` (new) is the code for nothing-measured. The gate
itself — a lane builds only on HH/HL or LH/LL — is unchanged; only the
word that names the refusal was split, because a reader waiting for
"mixed to resolve" waits for the wrong thing when nothing was measured.
"""
from __future__ import annotations

RULE = "structure-v1"
SWING = 3
MIN_BARS = SWING * 2 + 5

UNKNOWN, HH_HL, LH_LL, MIXED = "UNKNOWN", "HH/HL", "LH/LL", "MIXED"
VOCABULARY = (UNKNOWN, HH_HL, LH_LL, MIXED)
DIRECTIONAL = (HH_HL, LH_LL)

# Reason codes the lanes emit when structure blocks a candidate.
REASON_MIXED = "STRUCTURE_MIXED"
REASON_UNKNOWN = "STRUCTURE_UNKNOWN"

# Every spelling ever seen on a page, folded onto the vocabulary.
_SPELLINGS = {
    None: UNKNOWN, "": UNKNOWN, "NONE": UNKNOWN, "UNKNOWN": UNKNOWN,
    "STRUCTURE_UNKNOWN": UNKNOWN, "STRUCTURE UNKNOWN": UNKNOWN,
    "MIXED": MIXED, "STRUCTURE_MIXED": MIXED, "STRUCTURE MIXED": MIXED,
    "HH/HL": HH_HL, "HHHL": HH_HL, "LH/LL": LH_LL, "LHLL": LH_LL,
}


def canonical(value) -> str:
    """Fold any spelling onto the vocabulary. Unknown spellings are
    UNKNOWN — never guessed into a direction."""
    key = value if value is None else str(value).strip().upper()
    return _SPELLINGS.get(key, UNKNOWN)


def is_directional(value) -> bool:
    return canonical(value) in DIRECTIONAL


def reason_for(value) -> str:
    """The lane reason code for a non-directional structure."""
    return REASON_MIXED if canonical(value) == MIXED else REASON_UNKNOWN


def classify(candles, swing: int = SWING) -> dict:
    """THE classifier. Returns the state with the swings it compared and
    the bar it was measured on, so every page can prove it consumed the
    same closed-bar fact set."""
    n = len(candles)
    base = {"rule": RULE, "state": UNKNOWN, "swing": swing, "bars": n,
            "min_bars": swing * 2 + 5, "swing_highs": [], "swing_lows": [],
            "bar_ts": (getattr(candles[-1], "ts", None) if n else None), "reason": ""}
    if n < swing * 2 + 5:
        return {**base, "reason": f"{n} closed bars — {swing * 2 + 5} needed"}
    highs, lows = [], []
    for i in range(swing, n - swing):
        window = candles[i - swing:i + swing + 1]
        if candles[i].high == max(c.high for c in window):
            highs.append(float(candles[i].high))
        if candles[i].low == min(c.low for c in window):
            lows.append(float(candles[i].low))
    if len(highs) < 2 or len(lows) < 2:
        return {**base, "swing_highs": highs[-2:], "swing_lows": lows[-2:],
                "reason": (f"{len(highs)} confirmed swing high(s), "
                           f"{len(lows)} swing low(s) — two of each needed")}
    hh, hl = highs[-1] > highs[-2], lows[-1] > lows[-2]
    lh, ll = highs[-1] < highs[-2], lows[-1] < lows[-2]
    state = HH_HL if (hh and hl) else LH_LL if (lh and ll) else MIXED
    return {**base, "state": state, "swing_highs": highs[-2:],
            "swing_lows": lows[-2:],
            "reason": ("" if state != MIXED else
                       "measured: the last two swing highs and lows disagree")}


# ── structure-v2 (v5.248, FIVE_CHECKS 2026-12-02 item 2) — BESIDE v1, NOT WIRED ─────────────────────────────
# WHAT v1 DOES WITH A TIE. `classify` marks a bar a swing high when its high EQUALS the highest of its 7-bar
# window, so two neighbouring bars with the same high are BOTH swing highs. It then compares the last two swing
# highs — the flat top against itself — and, since equal is neither higher nor lower, answers MIXED. The high
# the top actually rose from is never compared. The same happens when a separate later swing merely equals the
# earlier one. Measured, documented with arithmetic: tests/test_structure_v2.py.
#
# THE v2 TIE RULE, two parts and nothing else:
#   1. A PLATEAU IS ONE SWING. A swing whose price equals the previous swing of the same kind and lies within
#      `swing` bars of it (of the plateau's newest bar) is that same swing, counted once.
#   2. AN EQUAL HIGH IS NOT A LOWER HIGH (and an equal low is not a lower low). HH/HL when neither the high nor
#      the low fell and at least one rose; LH/LL when neither rose and at least one fell; both equal, or a real
#      disagreement, is MIXED. UNKNOWN is exactly v1's UNKNOWN floor plus "under two swings after rule 1".
# Where v1 gives HH/HL or LH/LL, v2 gives the same word (property-tested): v2 only ever turns some v1 MIXED
# reads into a direction.
#
# NOT WIRED, ON PURPOSE. The lanes (auto-v1, scalp-v1, session-v1, swing-v1) build a setup only on HH/HL or
# LH/LL, so reading v2 would make them build where they wait today — a change to a live gate and to every
# measured population behind it. By the constitution that is a NEW versioned engine and the owner's decision;
# nothing in app/ calls this function (a test searches for it). backtest.precompute keeps its own inline v1.
RULE_V2 = "structure-v2"


def classify_v2(candles, swing: int = SWING) -> dict:
    """The structure-v2 read of the same bars, with v1's word beside it. Same keys as `classify`, plus
    `v1_state` and `differs_from_v1`."""
    v1 = classify(candles, swing)
    n = len(candles)
    base = {**v1, "rule": RULE_V2, "state": UNKNOWN, "swing_highs": [], "swing_lows": [], "reason": "",
            "v1_state": v1["state"], "differs_from_v1": False}
    if n < swing * 2 + 5:
        return {**base, "reason": v1["reason"]}
    highs: list[float] = []
    lows: list[float] = []
    last_hi = last_lo = None                 # index of the newest bar of the newest high / low plateau
    for i in range(swing, n - swing):
        window = candles[i - swing:i + swing + 1]
        if candles[i].high == max(c.high for c in window):
            price = float(candles[i].high)
            if not (highs and price == highs[-1] and i - last_hi <= swing):
                highs.append(price)
            last_hi = i
        if candles[i].low == min(c.low for c in window):
            price = float(candles[i].low)
            if not (lows and price == lows[-1] and i - last_lo <= swing):
                lows.append(price)
            last_lo = i
    out = {**base, "swing_highs": highs[-2:], "swing_lows": lows[-2:]}
    if len(highs) < 2 or len(lows) < 2:
        return {**out, "reason": (f"{len(highs)} confirmed swing high(s), {len(lows)} swing low(s) once a flat "
                                  f"top or bottom is counted once — two of each needed"),
                "differs_from_v1": v1["state"] != UNKNOWN}
    dh, dl = highs[-1] - highs[-2], lows[-1] - lows[-2]
    if dh >= 0 and dl >= 0 and (dh > 0 or dl > 0):
        state = HH_HL
    elif dh <= 0 and dl <= 0 and (dh < 0 or dl < 0):
        state = LH_LL
    else:
        state = MIXED
    reason = ""
    if state == MIXED:
        reason = ("measured: the last two swing highs and the last two swing lows are both equal"
                  if dh == 0 and dl == 0 else "measured: the last two swing highs and lows disagree")
    return {**out, "state": state, "reason": reason, "differs_from_v1": state != v1["state"]}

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

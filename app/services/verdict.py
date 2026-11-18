"""✓ ✗ ? — the evidence verdict, derived from the number (v5.25, item 3)

WHY THIS EXISTS. v5.24 rendered `expectancy -0.094R · n=725 · MEASURED`
and, on the same page, a green tick beside a negative expectancy —
because the tick came from "a sample exists" (n ≥ 20) while the colour
came from a template comparison and the word MEASURED from a third
field. Three producers for one verdict; the reader saw green.

THE RULE. The numeric evidence is authoritative; the verdict is a
function of it, computed here and nowhere else:

    n < floor or expectancy unknown  → UNKNOWN   ?   (the Evidence Law)
    expectancy > 0                   → POSITIVE  ✓
    expectancy ≤ 0                   → NEGATIVE  ✗   (0 is not an edge)

Icon, tone and word travel together in the returned dict; no template may
compute any of the three from another field. Tested at +0.001, 0, −0.001.

Also here: R:R PROVENANCE (item 12). An R:R number without the entry, SL
and TP it was computed from is an opinion wearing a ratio; `rr_provenance`
recomputes it from the named prices and says whether the reported value
agrees.
"""
from __future__ import annotations

RULE = "evidence-verdict-v1"
FLOOR = 20                       # the Evidence-Law floor, same everywhere

POSITIVE, NEGATIVE, UNKNOWN = "POSITIVE", "NEGATIVE", "UNKNOWN"
ICON = {POSITIVE: "✓", NEGATIVE: "✗", UNKNOWN: "?"}
TONE = {POSITIVE: "good", NEGATIVE: "bad", UNKNOWN: "unknown"}


def evidence_verdict(expectancy_r, n, floor: int = FLOOR) -> dict:
    """The one verdict function. Every branch returns the same keys."""
    n = int(n or 0)
    base = {"rule": RULE, "n": n, "floor": floor,
            "expectancy_r": (round(float(expectancy_r), 3)
                             if expectancy_r is not None else None)}
    if expectancy_r is None or n < floor:
        v = UNKNOWN
        why = (f"n={n} is under the floor of {floor} — luck, not evidence"
               if n < floor else "no expectancy measured")
    elif float(expectancy_r) > 0:
        v = POSITIVE
        why = f"expectancy {float(expectancy_r):+.3f}R > 0 over n={n}"
    else:
        v = NEGATIVE
        why = (f"expectancy {float(expectancy_r):+.3f}R ≤ 0 over n={n}"
               + (" — exactly zero is no edge" if float(expectancy_r) == 0 else ""))
    return {**base, "verdict": v, "icon": ICON[v], "tone": TONE[v], "why": why,
            "ok": True if v == POSITIVE else False if v == NEGATIVE else None}


# ── evidence-verdict-v2 (v5.202) — BESIDE v1, never instead of it ──────
#
# WHY. The bot side read the desk on 2026-11-18 and found
# `LH/LL-SELL: n=99 · +0.02R · POSITIVE ✓`. v1 is doing what it says:
# n is over the floor and the mean is above zero. But +0.020R over 99
# trades whose results scatter by about 1R is a mean that cannot be told
# apart from zero — the tick was on noise. v1 answers "is the mean above
# zero, with a sample?"; nothing answered "can the mean be SEPARATED from
# zero?". Those are two questions, so they get two rules and two words.
#
# THE RULE (decided on Shyam's delegation, 2026-11-18; a new version,
# not an edit — v1 above is untouched and still computed everywhere):
#
#     n < floor, or the spread is unknown  → UNKNOWN          ?
#     lower bound of the interval > 0      → POSITIVE         ✓
#     upper bound of the interval < 0      → NEGATIVE         ✗
#     the interval contains zero           → CANNOT SEPARATE  ?
#
# The interval is mean ± Z90 · sd / √n: the two-sided 90% normal
# interval of the mean, sd the SAMPLE deviation (n − 1). The same
# arithmetic as the bot side's `evidence_layer.history.cell`, on purpose:
# two sides reading the same numbers must print the same word. It is an
# approximation (R-multiples are not normal) and is labelled as one; the
# floor of 20 is where it starts to be usable, and ~100 is still what the
# Evidence Law asks before anything is judged. CANNOT SEPARATE is a
# first-class outcome, exactly as it is on the distance cut.
RULE_V2 = "evidence-verdict-v2"
Z90 = 1.645                      # two-sided 90%, same constant as the bot side
CANNOT_SEPARATE = "CANNOT SEPARATE"
ICON_V2 = {POSITIVE: "✓", NEGATIVE: "✗", UNKNOWN: "?", CANNOT_SEPARATE: "?"}
TONE_V2 = {POSITIVE: "good", NEGATIVE: "bad", UNKNOWN: "unknown", CANNOT_SEPARATE: "unknown"}


def spread_of(values) -> dict:
    """n, mean and SAMPLE sd of a list of results. sd is None under two
    values — one result has no spread, and none is invented."""
    vals = [float(v) for v in (values or []) if v is not None]
    n = len(vals)
    if n == 0:
        return {"n": 0, "mean": None, "sd": None}
    mean = sum(vals) / n
    if n < 2:
        return {"n": n, "mean": mean, "sd": None}
    return {"n": n, "mean": mean,
            "sd": (sum((v - mean) ** 2 for v in vals) / (n - 1)) ** 0.5}


def evidence_verdict_v2(mean_r, sd_r, n, floor: int = FLOOR) -> dict:
    """The interval verdict. Every branch returns the same keys.

    `mean_r` and `sd_r` are the mean and SAMPLE deviation of the per-trade
    results (use `spread_of`). A caller that holds only a mean has no
    interval, and gets UNKNOWN with that reason — never v1's word under
    v2's name."""
    n = int(n or 0)
    base = {"rule": RULE_V2, "n": n, "floor": floor, "level_pct": 90,
            "expectancy_r": round(float(mean_r), 3) if mean_r is not None else None,
            "sd_r": round(float(sd_r), 3) if sd_r is not None else None,
            "lo_r": None, "hi_r": None}

    def done(v, why):
        return {**base, "verdict": v, "icon": ICON_V2[v], "tone": TONE_V2[v], "why": why,
                "ok": True if v == POSITIVE else False if v == NEGATIVE else None}

    if n < floor:
        return done(UNKNOWN, f"n={n} is under the floor of {floor} — luck, not evidence")
    if mean_r is None or sd_r is None:
        return done(UNKNOWN, "the spread of the results is not known here, so no interval can be drawn")
    half = Z90 * float(sd_r) / (n ** 0.5)
    lo, hi = round(float(mean_r) - half, 3), round(float(mean_r) + half, 3)
    base.update(lo_r=lo, hi_r=hi)
    span = f"90% interval {lo:+.3f}R to {hi:+.3f}R over n={n}"
    if lo > 0:
        return done(POSITIVE, f"{span} — the whole interval is above zero")
    if hi < 0:
        return done(NEGATIVE, f"{span} — the whole interval is below zero")
    return done(CANNOT_SEPARATE, f"{span} — it contains zero, so the mean {float(mean_r):+.3f}R "
                                 "cannot be told apart from no edge")


def rr_provenance(entry, sl, tp, reported=None, source: str = "",
                  tol: float = 0.05) -> dict:
    """R:R from the named prices. `reported` is the value some engine
    printed (a Pine payload field, a stored column); `agrees` says
    whether it matches the recomputation within `tol`."""
    base = {"rule": "rr-provenance-v1", "source": source or "unstated",
            "entry": entry, "sl": sl, "tp": tp, "reported": reported,
            "risk": None, "reward": None, "computed": None, "agrees": None,
            "note": ""}
    try:
        if entry is None or sl is None or tp is None:
            return {**base, "note": "entry, SL or TP missing — R:R cannot be "
                                    "derived, and none is invented"}
        risk = abs(float(entry) - float(sl))
        reward = abs(float(tp) - float(entry))
        if risk == 0:
            return {**base, "risk": 0.0, "reward": reward,
                    "note": "zero risk distance — R:R undefined"}
        computed = round(reward / risk, 2)
        agrees = None
        if reported is not None:
            agrees = abs(float(reported) - computed) <= tol * max(1.0, computed)
        return {**base, "risk": round(risk, 6), "reward": round(reward, 6),
                "computed": computed, "agrees": agrees,
                "note": (f"|{tp} − {entry}| ÷ |{entry} − {sl}| = {computed}"
                         + ("" if agrees is None else
                            (" · reported value agrees" if agrees else
                             f" · reported {reported} DISAGREES with the "
                             f"recomputation — provenance differs")))}
    except (TypeError, ValueError):
        return {**base, "note": "non-numeric price — R:R not derived"}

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

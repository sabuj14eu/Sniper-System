"""Structure-vs-EMA reconciliation over a whole pack (v5.25, item 6).

Pure glue: pairs each timeframe's structure fact with its EMA200 fact
and calls the one reconciliation rule. Lives beside the fact pack so the
pack can build the lines without importing the context reader (the
router hands the EMA facts in; this file only reads dicts).
"""
from __future__ import annotations

from app.services.structure import canonical

RULE = "structure-ema-recon-v1"


def reconcile_one(structure: dict | None, ema: dict | None) -> dict:
    st = canonical((structure or {}).get("state"))
    ema = ema or {}
    price, e200, slope = ema.get("price"), ema.get("ema200"), ema.get("slope")
    pos = (None if price is None or e200 is None else
           "above" if price > e200 else "below" if price < e200 else "at")
    base = {"rule": RULE, "tf": ema.get("tf") or (structure or {}).get("tf"),
            "structure": st, "structure_bar_ts": (structure or {}).get("bar_ts"),
            "structure_source": (structure or {}).get("source"),
            "ema200": e200, "price": price, "price_vs_ema": pos,
            "slope": slope, "ema_label_state": ema.get("label_state"),
            "ema_bar_ts": ema.get("bar_ts"), "result": "UNKNOWN", "why": "",
            "same_bar": ((structure or {}).get("bar_ts") is not None
                         and ema.get("bar_ts") is not None
                         and (structure or {}).get("bar_ts") == ema.get("bar_ts"))}
    if e200 is None:
        return {**base, "result": "EMA INSUFFICIENT",
                "why": ema.get("reason") or "no EMA200 exists on this timeframe"}
    if ema.get("label_state") == "WITHHELD" or ema.get("state") == "STALE":
        return {**base, "result": "EMA WITHHELD",
                "why": "the EMA200 bars are stale — no alignment verdict is forced"}
    if st == "UNKNOWN":
        return {**base, "result": "STRUCTURE INSUFFICIENT",
                "why": ((structure or {}).get("reason") or
                        "structure not measured on this timeframe — no alignment "
                        "verdict is forced")}
    if st == "MIXED":
        return {**base, "result": "NO DIRECTIONAL STRUCTURE",
                "why": "structure MIXED — measured, but it points nowhere; the "
                       "EMA read stands alone as context"}
    ema_dir = ("UP" if pos == "above" and slope == "rising" else
               "DOWN" if pos == "below" and slope == "falling" else "MIXED")
    st_dir = "UP" if st == "HH/HL" else "DOWN"
    if ema_dir == "MIXED":
        return {**base, "result": "EMA MIXED",
                "why": f"{st} but price {pos} a {slope} EMA200 — the EMA read is "
                       f"not directional"}
    if ema_dir == st_dir:
        return {**base, "result": "ALIGNED",
                "why": f"{st} · {pos} a {slope} EMA200 — both read {st_dir}"}
    return {**base, "result": "CONFLICTING",
            "why": f"{st} reads {st_dir} but price is {pos} a {slope} EMA200 ({ema_dir})"}


def reconcile_all(structure: dict, ema: dict) -> dict:
    out = {}
    for tf in ("15m", "1h", "4h", "1d"):
        if tf not in ema and tf not in structure:
            continue
        st = structure.get(tf) or {"state": "UNKNOWN", "tf": tf,
                                   "reason": "no lane measures structure on this timeframe"}
        out[tf] = reconcile_one(st, ema.get(tf) or {"tf": tf})
    return out

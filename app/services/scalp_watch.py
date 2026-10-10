"""🟨 GOLD + SILVER — SCALP WATCH (v5.84, Shyam's work order 2026-09-22,
rule `scalp-watch-v1`).

AN ATTENTION TOOL, NOT A BRAIN. Two assets only. For each, the currently
valid SHORT-HORIZON setup and its source, how far its entry sits from the
last closed price, and what MT5 already holds. Telegram when it enters the
attention zone (the live board's own transition rule — no second sender).

WHERE THE SETUP COMES FROM — never combined, never voted. One row per
asset, the first VALID source in a fixed precedence:
  1. 🟦 PINE      the production plan (planner.build_plan, READY)
  2. ⚡ SCALP     the desk's own scalp lane (desk.tf_candidate: 15m bars,
                  12-bar structure, engine scalp-v1) with the desk's gates
                  (candles LIVE, news ≠ HIGH, no validated-bias conflict)
  3. 🟩 BOT       the paper engine (auto-v1)
The AI lane is research and never appears here.

THE TARGET SCALE. Shyam wants GOLD scalps investigated at roughly the
$10–$15 move, not noise. That is NOT a hard-coded TP: every level is the
source's own. The band is a FILTER on the source's own first target:
|TP1 − entry| must fall inside SCALP_SCALE_USD for the asset, else the
candidate is refused with the arithmetic ("target $6.20 below the $10
practical scale — ATR 6.2 makes it unrealistic"). SILVER has no dollar
band: its own ATR/structure decide (a band copied from gold would be a
different instrument's number).

NO VALID SCALP is a first-class row. Nothing is manufactured to fill it.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models.user import utcnow
from app.services.precision import px

RULE = "scalp-watch-v1"
SCALP_SYMBOLS = ["GOLD", "SILVER"]
SCALP_SCALE_USD = {"GOLD": (10.0, 15.0)}    # explicit user decision, 2026-09-22; SILVER: own scale
PRECEDENCE = ("PINE", "SCALP", "BOT")
MT5_WORD = {"POSITION OPEN": "POSITION OPEN", "PENDING EXISTS": "PENDING ORDER EXISTS",
            "OPPOSITE": "MT5 EXPOSURE — VERIFY", "NONE": "NO MATCHING EXPOSURE",
            "UNKNOWN": "MT5 UNKNOWN — VERIFY"}


def scale_check(symbol: str, entry: float, tp1: float, atr: float | None) -> dict:
    """Is the source's OWN first target on the practical scale for this
    asset? Pure arithmetic, disclosed. No band → the asset's own scale."""
    reach = abs(float(tp1) - float(entry))
    band = SCALP_SCALE_USD.get(symbol)
    if band is None:
        return {"ok": True, "reach": round(reach, 4), "band": None,
                "why": f"target {px(reach, symbol)} on {symbol}'s own ATR/structure scale"
                       + (f" (ATR {px(atr, symbol)})" if atr else "")}
    lo, hi = band
    if reach < lo:
        return {"ok": False, "reach": round(reach, 2), "band": band,
                "why": f"target ${reach:.2f} below the ${lo:.0f} practical scale"
                       + (f" — ATR {atr:.2f} makes it unrealistic" if atr else "")}
    if reach > hi:
        return {"ok": False, "reach": round(reach, 2), "band": band,
                "why": f"target ${reach:.2f} above the ${hi:.0f} scalp scale — not a scalp, see Live Opportunities"}
    return {"ok": True, "reach": round(reach, 2), "band": band,
            "why": f"target ${reach:.2f} within the ${lo:.0f}–${hi:.0f} practical scale"}


def desk_scalp_setup(db: Session, ds: dict) -> tuple[dict | None, str | None]:
    """The desk's scalp lane as a live-board setup: tf_candidate on 15m
    with the 12-bar structure, then the desk's own gates. Returns the
    setup or the lane's own reason."""
    from app.services.desk import HORIZONS, tf_candidate
    from app.services.live_opps import _base, _finish

    h = next(x for x in HORIZONS if x["key"] == "scalp")
    c = tf_candidate(db, ds["meta"]["symbol"], h["tf"], h["lookback"], h["engine"])
    if c.get("decision") not in ("BUY", "SELL"):
        return None, "WAIT: " + ", ".join(c.get("reasons") or ["no candidate"])
    if ds["freshness"]["candles"]["state"] != "LIVE":
        return None, "STALE: candles are not LIVE"
    if ds["news"].get("risk") == "HIGH":
        return None, "NEWS: high-impact window"
    bias = ds["market"].get("validated_bias")
    if bias and ((c["decision"] == "BUY" and bias == "bearish")
                 or (c["decision"] == "SELL" and bias == "bullish")):
        return None, f"BIAS_CONFLICT: {c['decision']} vs validated bias {bias}"
    s = _base(ds, "SCALP", c["order_type"], c["entry"], c["sl"], c["tp1"], c.get("tp2"))
    s.update(engine=c.get("engine"), lane_tf=c.get("tf"), lookback=c.get("lookback"),
             lane_atr=c.get("atr"), lane_structure=c.get("structure"))
    return _finish(s, ds)


def select(symbol: str, candidates: dict, atr: float | None) -> dict:
    """Pure: the first candidate in PRECEDENCE that is present AND on
    scale wins; every refusal is kept with its reason. `candidates` maps
    source → (setup | None, reason | None)."""
    refusals = []
    for src in PRECEDENCE:
        s, why = candidates.get(src, (None, None))
        if s is None:
            if why:
                refusals.append(f"{src}: {why}")
            continue
        chk = scale_check(symbol, s["entry"], s["tp1"], atr)
        if not chk["ok"]:
            refusals.append(f"{src}: {chk['why']}")
            continue
        return {"valid": True, "via": src, "setup": s, "scale": chk, "refusals": refusals}
    return {"valid": False, "via": None, "setup": None, "scale": None,
            "refusals": refusals or ["no source produced a setup"]}


def rows(db: Session, snapshots: dict, setups: list, exposure: dict | None = None,
         now: datetime | None = None) -> list[dict]:
    """One row per scalp symbol. `setups` are the live board's setups
    (already MT5-annotated), `exposure` is live_opps.mt5_exposure(); the
    desk scalp lane is read here and, when it wins, appended to `setups`
    so the board's reconcile alerts it through the one transition rule."""
    exposure = exposure or {}
    from app.services.live_opps import _annotate_mt5
    from app.services.market_state import market_state

    now = now or utcnow()
    out = []
    for sym in SCALP_SYMBOLS:
        ds = snapshots.get(sym)
        row = {"rule": RULE, "symbol": sym, "band": SCALP_SCALE_USD.get(sym), "updated": now,
               "valid": False, "via": None, "reason": "", "mt5": None, "state": None,
               "market_state": None, "snapshot": None, "candle_ts": None, "age_min": None,
               "market_data": None}
        if ds is None:
            row["reason"] = "NO VALID SCALP — asset not in the snapshot set"
            out.append(row)
            continue
        fr = ds["freshness"]["candles"]
        row.update(snapshot=(ds.get("fingerprint") or "")[:8], candle_ts=ds["market"].get("last_bar_ts"),
                   age_min=fr.get("age_min"), market_data=fr.get("state"))
        try:
            ms = market_state(db, sym, now)
            row["market_state"] = ms.get("state")
        except Exception:  # noqa: BLE001 — context, never a stop
            row["market_state"] = "UNKNOWN"
        if fr.get("state") != "LIVE":
            row["reason"] = f"STALE — candles {fr.get('state')}, no live scalp"
            out.append(row)
            continue
        # v5.86 — the combined market context beside the row (context, never a gate)
        try:
            from app.services.combined_context import combined_context, compact

            row["combined"] = compact(combined_context(db, sym, now, ds=ds, exposure=exposure))
        except Exception:  # noqa: BLE001
            row["combined"] = None
        by_src = {s["source"]: s for s in setups if s["symbol"] == sym}
        cands = {"PINE": (by_src.get("PINE"), None if "PINE" in by_src else "no READY production plan"),
                 "BOT": (by_src.get("BOT"), None if "BOT" in by_src else "no paper candidate")}
        try:
            cands["SCALP"] = desk_scalp_setup(db, ds)
        except Exception as exc:  # noqa: BLE001
            cands["SCALP"] = (None, f"lane fault {type(exc).__name__}")
        atr = ds["market"].get("atr")
        pick = select(sym, cands, atr)
        row["refusals"] = pick["refusals"]
        if not pick["valid"]:
            wnt = (row.get("combined") or {}).get("why_no_trade") or ""
            row["reason"] = (wnt + " · " if wnt else "") + "NO VALID SCALP — " + " · ".join(pick["refusals"])
            out.append(row)
            continue
        s = pick["setup"]
        s["combined"] = row["combined"]
        s["market_state"] = row["market_state"]
        if s["source"] == "SCALP":
            # the desk lane is not on the live board yet: annotate MT5 like
            # every other setup and hand it to the board for reconcile
            _annotate_mt5(s, exposure.get(sym) or [], exposure.get("_heartbeat_min"))
            s["scalp_scale"] = pick["scale"]
            setups.append(s)
        else:
            s["scalp_scale"] = pick["scale"]
        row.update(valid=True, via=s["source"], setup=s, state=s["state"], icon=s["icon"],
                   reason=(f"{s['source']} · {s.get('lane_structure') or s['structure']} · {pick['scale']['why']}"),
                   mt5=s.get("mt5"), mt5_word=MT5_WORD.get((s.get("mt5") or {}).get("state"), "MT5 UNKNOWN — VERIFY"))
        out.append(row)
    return out

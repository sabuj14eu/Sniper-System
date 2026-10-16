"""🎓 SETUP GRADE — one vocabulary, explicit testable rules (setup-grade-v1,
Shyam's architecture order of 2026-10-14, §6).

A grade is a READING of the evidence on a proposed setup, computed by the
platform for display and for the shadow-mode record. It is Layer B of the
three-layer architecture (A: sources report · B: quality evaluation ·
C: v7 decides). It is NOT a decision, NOT a probability and NOT a Pine
grade: Pine's A+/A/B/C are the sensor's own score ladder and stay on the
row untouched; this grade is the platform's, under its own name.

VOCABULARY
  A+       every mandatory condition passes, every A condition passes, AND
           the evidence cell for this setup is at the Evidence Law size
           (n ≥ 100) with positive expectancy and a Wilson lower bound
           above 50 %, AND at least two independent sources agree. Agreement
           alone never makes an A+ (order §6: "do not assign A+ simply
           because multiple indicators agree").
  A        every mandatory condition passes and every A condition passes:
           session allowed, volatility known and not EXTREME, net R:R to
           TP2 ≥ A_RR_TP2, no source disagreement, evidence cell n ≥ 20
           with expectancy ≥ 0.
  B        every mandatory condition passes; one or more A conditions do
           not (observation / further testing, never auto-approved).
  REJECT   at least one mandatory condition FAILS on known evidence.
  UNKNOWN  a mandatory condition cannot be evaluated (stale candles,
           structure or news UNKNOWN, spread unknown) or two fresh sensors
           contradict each other on direction. UNKNOWN is never converted
           into REJECT or into a grade.

Evaluation order: UNKNOWN inputs are checked first (insufficient, stale or
contradictory evidence), then mandatory FAILS, then A, then A+. The
thresholds are versioned defaults, printed on every result, and are NEVER
fitted against the final holdout (Quant Lab Law) — a change is a new
version string, never an edit in place.

Read-only: nothing here reaches a bridge, an executor or a flag.
"""
from __future__ import annotations

from datetime import datetime, timezone

RULE = "setup-grade-v1"

# ── thresholds (versioned defaults; a change is a new RULE string) ───────
MAX_ENTRY_ATR = 3.0          # beyond this the setup is not today's (desk law)
MIN_SL_ATR, MAX_SL_ATR = 0.7, 2.5   # Pine's SL floor (0.7×ATR normal) and cap (2.5×ATR)
MIN_RR_TP1_NET = 1.0         # spread-adjusted R to TP1 at least 1:1
MAX_SPREAD_R = 0.20          # round-trip spread may cost at most 20 % of the risk
EVENT_BLOCK_H = 1.0          # a high-impact release inside this window is mandatory FAIL
A_RR_TP2 = 1.8               # the validated ladder's second target
A_CELL_N, A_PLUS_CELL_N = 20, 100   # Evidence Law: n<20 is luck, ~100 to judge
A_PLUS_SPREAD_R = 0.10
A_PLUS_ENTRY_ATR = 1.0
A_PLUS_EVENT_H = 24.0
ALLOWED_SESSIONS = ("LONDON", "NEW YORK", "ASIA")   # WEEKEND is not a session

UNKNOWN = "UNKNOWN"


def _f(v):
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def grade(ev: dict) -> dict:
    """Pure. `ev` is the normalised evidence of ONE proposed setup:
      direction            BUY | SELL
      fresh                bool | None        candles LIVE for this setup
      structure            'HH/HL' | 'LH/LL' | 'MIXED' | 'UNKNOWN' | None
      entry_atr_away       float | None       signed: >0 short of the entry, <0 beyond it (desk convention)
      sl_atr               float | None       stop distance in ATR
      spread_r             float | None       round-trip spread as a fraction of the risk (0.05 = 5 %)
      rr_tp1_net, rr_tp2_net   float | None   R to each target AFTER the spread
      session              'LONDON' | 'NEW YORK' | 'ASIA' | 'WEEKEND' | None
      volatility           'LOW' | 'NORMAL' | 'HIGH' | 'EXTREME' | 'UNKNOWN' | None
      news_risk            'LOW' | 'MEDIUM' | 'HIGH' | 'UNKNOWN' | None
      event_in_h           float | None       hours to the next high-impact release (None = none known / calendar unknown)
      calendar_known       bool               False → event risk UNKNOWN
      sources              {name: {'direction': BUY|SELL|None, 'fresh': bool, 'version': str}}
      evidence             {'n': int, 'expectancy': float|None, 'wilson_low': float|None, 'status': str}
      account              {'risk_ok': bool|None, 'duplicate': bool|None, 'opposite': bool|None}
    Returns the grade with every condition, its value, rule and verdict."""
    d = ev.get("direction")
    unknown: list[dict] = []
    fails: list[dict] = []
    checks: list[dict] = []

    def cond(name, ok, value, rule, mandatory=True, unknown_if=None):
        rec = {"name": name, "value": value, "rule": rule, "mandatory": mandatory,
               "verdict": ("UNKNOWN" if unknown_if else "PASS" if ok else "FAIL")}
        checks.append(rec)
        if unknown_if:
            unknown.append(rec)
        elif mandatory and not ok:
            fails.append(rec)
        return rec

    # ── mandatory ────────────────────────────────────────────────────────
    fresh = ev.get("fresh")
    cond("candles fresh", bool(fresh), fresh, "the setup's candles are LIVE (Freshness Law)",
         unknown_if=(fresh is None))
    st = ev.get("structure")
    with_struct = (st == "HH/HL") if d == "BUY" else (st == "LH/LL") if d == "SELL" else False
    cond("with structure", with_struct, st, "BUY needs HH/HL, SELL needs LH/LL on the lane timeframe",
         unknown_if=(st in (None, UNKNOWN)))
    ea = _f(ev.get("entry_atr_away"))
    cond("entry reachable", ea is not None and 0 <= ea <= MAX_ENTRY_ATR, ea,
         f"price is short of the entry by 0–{MAX_ENTRY_ATR} ATR (beyond it = stranded; farther = not today's)",
         unknown_if=(ea is None))
    sla = _f(ev.get("sl_atr"))
    cond("stop valid", sla is not None and MIN_SL_ATR <= sla <= MAX_SL_ATR, sla,
         f"stop distance {MIN_SL_ATR}–{MAX_SL_ATR} ATR", unknown_if=(sla is None))
    sp = _f(ev.get("spread_r"))
    cond("spread affordable", sp is not None and sp <= MAX_SPREAD_R, sp,
         f"round-trip spread ≤ {MAX_SPREAD_R:.0%} of the risk", unknown_if=(sp is None))
    rr1 = _f(ev.get("rr_tp1_net"))
    cond("net R:R to TP1", rr1 is not None and rr1 >= MIN_RR_TP1_NET, rr1,
         f"spread-adjusted R to TP1 ≥ {MIN_RR_TP1_NET}", unknown_if=(rr1 is None))
    nr = ev.get("news_risk")
    cond("news not HIGH", nr in ("LOW", "MEDIUM"), nr, "calendar news risk LOW or MEDIUM; HIGH blocks; UNKNOWN is not low",
         unknown_if=(nr in (None, UNKNOWN)))
    eih = _f(ev.get("event_in_h"))
    known = bool(ev.get("calendar_known", True))
    cond("no release inside 1 h", known and (eih is None or eih > EVENT_BLOCK_H), eih,
         f"no high-impact release inside {EVENT_BLOCK_H:g} h", unknown_if=(not known))
    acct = ev.get("account") or {}
    cond("no duplicate / opposite position", acct.get("duplicate") is False and acct.get("opposite") is False,
         {"duplicate": acct.get("duplicate"), "opposite": acct.get("opposite")},
         "no same-direction pending and no opposite position on the route's account",
         unknown_if=(acct.get("duplicate") is None or acct.get("opposite") is None))
    cond("account risk limits", acct.get("risk_ok") is True, acct.get("risk_ok"),
         "the route's risk engine reports limits intact", unknown_if=(acct.get("risk_ok") is None))
    # source contradiction: two FRESH sensors naming opposite directions is UNKNOWN, not a grade
    srcs = ev.get("sources") or {}
    said = {k: v.get("direction") for k, v in srcs.items() if v.get("fresh") and v.get("direction") in ("BUY", "SELL")}
    contradiction = len(set(said.values())) > 1
    agree = [k for k, v in said.items() if v == d]
    disagree = [k for k, v in said.items() if v != d]
    silent = [k for k, v in srcs.items() if k not in said]
    cond("sources not contradictory", not contradiction, said,
         "fresh sensors may not name opposite directions (contradictory evidence is UNKNOWN, not bad)",
         unknown_if=contradiction)

    # ── A conditions ─────────────────────────────────────────────────────
    sess = ev.get("session")
    cond("session allowed", sess in ALLOWED_SESSIONS, sess, "LONDON / NEW YORK / ASIA, never WEEKEND", mandatory=False)
    vol = ev.get("volatility")
    cond("volatility known, not EXTREME", vol in ("LOW", "NORMAL", "HIGH"), vol,
         "volatility read LOW / NORMAL / HIGH; EXTREME or UNKNOWN is not an A", mandatory=False)
    rr2 = _f(ev.get("rr_tp2_net"))
    cond("net R:R to TP2", rr2 is not None and rr2 >= A_RR_TP2, rr2, f"spread-adjusted R to TP2 ≥ {A_RR_TP2}", mandatory=False)
    cond("no source disagreement", not disagree, {"agree": agree, "disagree": disagree, "silent": silent},
         "every fresh sensor that spoke names this direction", mandatory=False)
    evc = ev.get("evidence") or {}
    n = int(evc.get("n") or 0)
    exp = _f(evc.get("expectancy"))
    cond("evidence cell ≥ 20 with expectancy ≥ 0", n >= A_CELL_N and exp is not None and exp >= 0,
         {"n": n, "expectancy": exp}, f"the setup's own evidence cell n ≥ {A_CELL_N}, expectancy ≥ 0 R", mandatory=False)

    # ── A+ conditions ────────────────────────────────────────────────────
    wl = _f(evc.get("wilson_low"))
    plus = [
        cond("evidence cell at Evidence Law size", n >= A_PLUS_CELL_N and exp is not None and exp > 0 and wl is not None and wl > 50,
             {"n": n, "expectancy": exp, "wilson_low": wl},
             f"n ≥ {A_PLUS_CELL_N}, expectancy > 0, Wilson low > 50 % — agreement alone never makes an A+", mandatory=False),
        cond("two independent sources agree", len(agree) >= 2, agree, "at least two fresh independent sources name this direction", mandatory=False),
        cond("spread ≤ 10 % of risk", sp is not None and sp <= A_PLUS_SPREAD_R, sp, f"round-trip spread ≤ {A_PLUS_SPREAD_R:.0%} of the risk", mandatory=False),
        cond("entry within 1 ATR", ea is not None and 0 <= ea <= A_PLUS_ENTRY_ATR, ea, f"price within {A_PLUS_ENTRY_ATR:g} ATR short of the entry", mandatory=False),
        cond("no release inside 24 h", known and (eih is None or eih > A_PLUS_EVENT_H), eih, f"no high-impact release inside {A_PLUS_EVENT_H:g} h", mandatory=False),
    ]
    a_conds = [c for c in checks if not c["mandatory"] and c not in plus]

    if unknown:
        word = UNKNOWN
        why = "cannot evaluate: " + "; ".join(f"{c['name']} ({c['value']})" for c in unknown[:4])
    elif fails:
        word = "REJECT"
        why = "mandatory failed: " + "; ".join(f"{c['name']} = {c['value']}" for c in fails[:4])
    elif any(c["verdict"] != "PASS" for c in a_conds):
        word = "B"
        why = "mandatory passed; not A because: " + "; ".join(c["name"] for c in a_conds if c["verdict"] != "PASS")
    elif any(c["verdict"] != "PASS" for c in plus):
        word = "A"
        why = "A; not A+ because: " + "; ".join(c["name"] for c in plus if c["verdict"] != "PASS")
    else:
        word = "A+"
        why = "every mandatory, A and A+ condition passes on known evidence"
    invalidation = [
        "price moves beyond the entry (limit stranded) or more than 3 ATR short of it",
        "structure on the lane timeframe flips against the direction",
        "news risk turns HIGH or a high-impact release enters the 1 h window",
        "a fresh sensor names the opposite direction (→ UNKNOWN)",
        "the route's account opens an opposite or duplicate position",
        "candles stop being LIVE (→ UNKNOWN)",
    ]
    return {"rule": RULE, "grade": word, "why": why, "direction": d,
            "mandatory": [c for c in checks if c["mandatory"]], "a_conditions": a_conds, "a_plus_conditions": plus,
            "unknown": [c["name"] for c in unknown], "failed": [c["name"] for c in fails],
            "sources": {"agree": agree, "disagree": disagree, "silent": silent, "contradictory": contradiction},
            "missing_evidence": [c["name"] for c in unknown] + [k for k in silent],
            "invalidation": invalidation,
            "thresholds": {"max_entry_atr": MAX_ENTRY_ATR, "sl_atr": [MIN_SL_ATR, MAX_SL_ATR], "min_rr_tp1_net": MIN_RR_TP1_NET,
                           "max_spread_r": MAX_SPREAD_R, "event_block_h": EVENT_BLOCK_H, "a_rr_tp2": A_RR_TP2,
                           "a_cell_n": A_CELL_N, "a_plus_cell_n": A_PLUS_CELL_N},
            "authority": ("a reading for display and the shadow record — not a decision, not a probability, not Pine's "
                          "grade; thresholds are versioned defaults never fitted to the final holdout")}


# ── adapter: one structural panel side → the evidence dict ───────────────
def spread_r_for(db, symbol: str, risk: float | None, now: datetime | None = None) -> tuple[float | None, str]:
    """Round-trip spread as a fraction of the risk, from the newest closed
    candles' MT5 point spreads through the broker's point size. None when
    nothing is stored (UNKNOWN, never zero)."""
    from statistics import mean

    from app.models.trading import Candle
    from app.services.macro_reactions import point_size

    if not risk:
        return None, "no risk distance"
    for tf in ("1m", "5m", "15m"):
        rows = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf, Candle.spread.isnot(None))
                .order_by(Candle.ts.desc()).limit(50).all())
        if rows:
            point, src = point_size(db, symbol)
            pts = mean(float(r.spread) for r in rows)
            if point is None:
                # v5.157 — UNKNOWN stays UNKNOWN: with a point size of 1 the
                # US10Y panel read "spread 35655.9 % of risk" and net R −356
                return None, f"{src} ({tf}: {pts:.1f} pts stored) — spread cost UNKNOWN, grade cannot count it"
            cost = 2 * pts * point
            return round(cost / risk, 4), f"2 × {pts:.1f} pts × {point} ({tf}, {src}) ÷ risk {risk:g}; commission not in the data"
    return None, "no stored candle carries a spread — UNKNOWN"


def from_panel(db, p: dict, side: str, now: datetime | None = None, sources: dict | None = None,
               account: dict | None = None) -> dict:
    """Evidence for one LIMIT side of a structural panel (what /live shows),
    graded. Sources and account are passed in by the caller so this never
    guesses them: absent = UNKNOWN."""
    from app.services.market_time import session_of

    now = now or datetime.now(timezone.utc)
    row = p.get(side.lower()) or {}
    bhv = p.get("behaviour") or {}
    ev = bhv.get("evidence") or {}
    risk = _f(row.get("risk"))
    sp, sp_note = spread_r_for(db, p.get("symbol"), risk, now)
    r1, r2 = _f(row.get("r_tp1")), _f(row.get("r_tp2"))
    mt5 = (row.get("mt5") or {}).get("state")
    acct = account or {"risk_ok": None,
                       "duplicate": (mt5 == "PENDING EXISTS") if mt5 in ("PENDING EXISTS", "NONE", "OPPOSITE", "POSITION OPEN") else None,
                       "opposite": (mt5 in ("OPPOSITE", "POSITION OPEN")) if mt5 in ("PENDING EXISTS", "NONE", "OPPOSITE", "POSITION OPEN") else None}
    ea = _f(row.get("atr_away"))
    if ea is not None and row.get("warn") in ("LIMIT ABOVE MKT", "LIMIT BELOW MKT", "RANGE BROKEN"):
        ea = -abs(ea)                                   # beyond the entry: stranded
    evidence = {"direction": side, "fresh": p.get("fresh"), "structure": p.get("structure") or UNKNOWN,
                "entry_atr_away": ea, "sl_atr": round(risk / float(p["atr"]), 2) if risk and p.get("atr") else None,
                "spread_r": sp, "rr_tp1_net": (round(r1 - (sp or 0), 2) if r1 is not None and sp is not None else None),
                "rr_tp2_net": (round(r2 - (sp or 0), 2) if r2 is not None and sp is not None else None),
                "session": session_of(now), "volatility": bhv.get("volatility") or UNKNOWN,
                "news_risk": p.get("news") or UNKNOWN, "event_in_h": None, "calendar_known": p.get("news") not in (None, UNKNOWN),
                "sources": sources or {}, "evidence": {"n": ev.get("n") or 0, "expectancy": ev.get("expectancy"),
                                                       "wilson_low": ev.get("wilson_low"), "status": ev.get("status")},
                "account": acct}
    out = grade(evidence)
    out["inputs"] = evidence
    out["spread_note"] = sp_note
    out["levels"] = {"entry": row.get("entry_txt"), "sl": row.get("sl_txt"), "tp1": row.get("tp1_txt"), "tp2": row.get("tp2_txt"),
                     "order_type": row.get("order_type")}
    return out


def sensor_sources(db, symbol: str, now: datetime | None = None, behaviour: dict | None = None,
                   fresh_h: float = 12.0) -> dict:
    """The sources that may AGREE or DISAGREE on a direction for `symbol`:
    the last Pine alert, the last MT5 EA fire, the last NQ-EA plan (each
    fresh within `fresh_h`), and the behaviour layer's own direction. Each
    keeps its identity and version; nothing is merged."""
    from datetime import timedelta

    from app.models.trading import Signal
    from app.services.routes import _is_pine

    now = now or datetime.now(timezone.utc)
    rows = (db.query(Signal).filter(Signal.symbol == symbol, Signal.created_at >= now - timedelta(hours=fresh_h * 4))
            .order_by(Signal.created_at.desc()).limit(200).all())
    out: dict[str, dict] = {}
    for s_ in rows:
        rp = s_.raw_payload or {}
        if str(rp.get("origin") or "").lower() == "session_caller":
            continue
        key = ("ea18" if (s_.system or "") == "mt5" else "nq_ea" if (s_.system or "") == "NQ-EA"
               else "pine" if _is_pine(rp, s_.system or "") else None)
        if key is None or key in out:
            continue
        age_h = (now - s_.created_at.replace(tzinfo=timezone.utc) if s_.created_at.tzinfo is None else now - s_.created_at).total_seconds() / 3600
        out[key] = {"direction": (s_.direction or "").upper() or None, "fresh": age_h <= fresh_h, "age_h": round(age_h, 1),
                    "version": str(rp.get("pine_ver") or rp.get("ea_version") or ""), "signal_id": s_.signal_id}
    bd = (behaviour or {}).get("direction")
    if bd in ("BULLISH", "BEARISH"):
        out["behaviour"] = {"direction": "BUY" if bd == "BULLISH" else "SELL", "fresh": True,
                            "version": (behaviour or {}).get("state") or "", "signal_id": None}
    return out

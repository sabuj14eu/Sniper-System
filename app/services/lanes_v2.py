"""JOB 4, FIRST BUILD -- the v2 lane engines, BESIDE the frozen v1 ones.

    auto-v2  scalp-v2  session-v2  swing-v2

Each is its v1 twin with EXACTLY TWO declared differences, and nothing else:
  1. structure is read by `structure.classify_v2` (a flat top/bottom plateau is ONE swing; an equal high is not a
     lower high) instead of `classify`;
  2. the session word written on the row is `market_time.session_of_v3` (WEEKEND = the closed trading week;
     Sunday evening is not weekend) instead of `session_of`.
Every gate, threshold, lookback, level, stop, target, horizon and R:R floor is the v1 one: the v1 functions are
CALLED, not copied (`tf_candidate`, `autonomous_candidate`, `_rules`, `distance_note`), and not one byte of them
changes (tests/test_lanes_v2.py pins their source hashes). v2 only ever turns a v1 STRUCTURE refusal into a setup
(classify_v2 agrees with classify wherever classify says HH/HL or LH/LL); every other refusal is v1's.

SCORING. A v2 row's own `outcome` stays PENDING_V2 for ever: the frozen v1 sweep (`collector.resolve_all`) only
touches outcome == 'PENDING', so it can never score a v2 row with the v1 rule. The ONLY reading of a v2-lane row
is lane-resolve-v2 in the outcome_v2 columns (collector_v2.resolve_all_v2, which reads these rows with the v1
twin's horizon). Every display of a v2 lane reads those columns (`lane_board`).

RECORDING is OFF unless BB_LANES_V2_RECORD=true. Off, `record_all_v2` returns 0 before touching the database.
It is one recorder step in the sweep, idempotent per (symbol, engine, closed bar), and it skips a symbol whose
newest closed bars are already recorded without building a snapshot.

Nothing here can emit a signal or reach an executor: it reads candles and writes `lane_observations` rows.
"""
from __future__ import annotations

import logging

from sqlalchemy import and_, case, func
from sqlalchemy.orm import Session

from app.models.trading import Candle, LaneObservation
from app.models.user import utcnow
from app.services.collector import HORIZON_H, _bar_rows, current_spread, volatility_ratio
from app.services.market_time import TF_SECONDS, aware, closed_only, current_session_v3
from app.services.resolve_v2 import RULESET_V2
from app.services.structure import DIRECTIONAL, REASON_MIXED, REASON_UNKNOWN, RULE_V2 as STRUCTURE_RULE_V2
from app.services.structure import UNKNOWN, classify_v2, reason_for

log = logging.getLogger("lanes_v2")

V2_OF = {"auto-v1": "auto-v2", "scalp-v1": "scalp-v2", "session-v1": "session-v2", "swing-v1": "swing-v2"}
V2_ENGINES = tuple(V2_OF.values())
HORIZON_V2 = {V2_OF[e]: h for e, h in HORIZON_H.items() if e in V2_OF}          # the twin's hours, unchanged
HORIZON_ALL = {**HORIZON_H, **HORIZON_V2}
PENDING_V2 = "PENDING_V2"          # the stored v1 `outcome` of a v2-lane trade: never 'PENDING', so v1 cannot score it
SESSION_RULE_V3 = "session-clock-v3"
DECLARED_DIFFERENCES = ("structure read by classify_v2 (flat top = one swing; equal high is not a lower high)",
                        "session word by session_of_v3 (WEEKEND = the closed trading week)")
SETUP_CLASSES = (("HH/HL", "BUY"), ("LH/LL", "SELL"))
LOW_SAMPLE_N = 20
JUDGE_N = 100
STRUCTURE_REASONS = (REASON_MIXED, REASON_UNKNOWN)


def _declared(structure_v1, s2: dict | None = None) -> dict:
    out = {"structure_rule": STRUCTURE_RULE_V2, "structure_v1": structure_v1, "session_rule": SESSION_RULE_V3,
           "declared_differences": list(DECLARED_DIFFERENCES)}
    if s2 is not None:
        out["structure_v2_reason"] = s2.get("reason") or ""
    return out


def _closed_rows(db: Session, symbol: str, tf: str, limit: int) -> list:
    rows = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf)
            .order_by(Candle.ts.desc()).limit(limit).all())
    rows.reverse()
    return closed_only(rows, tf)


def _word(state: str):
    return None if state == UNKNOWN else state          # v1's own convention: an unmeasured structure is None


# ---------------------------------------------------------------- the three timeframe lanes

def tf_candidate_v2(db: Session, symbol: str, tf: str, lookback: int, engine: str) -> dict:
    """`desk.tf_candidate` (called as it is) with the structure refusal re-read by classify_v2.

    Same gates in the same order; a flat top that v2 reads as HH/HL still waits on DATA_STALE, NO_ATR,
    INSTRUMENT_RETIRED or RR_TOO_LOW exactly as v1 would. Only when the structure was the SOLE refusal does v2
    build the setup, with v1's own `_rules`, `distance_note` and R:R floor."""
    from app.services.autonomous import MIN_RR
    from app.services.desk import _rules, distance_note, tf_candidate
    from app.services.precision import px_round

    v1 = tf_candidate(db, symbol, tf, lookback, engine)
    reasons = list(v1.get("reasons") or [])
    if v1.get("decision") in ("BUY", "SELL") or not set(reasons) & set(STRUCTURE_REASONS):
        return {**v1, **_declared(v1.get("structure"))}        # built by v1 (same word in v2), or refused for another reason
    rows = _closed_rows(db, symbol, tf, max(240, lookback * 6))   # the rows tf_candidate read (same query)
    s2 = classify_v2(rows)
    state, word = s2["state"], _word(s2["state"])
    other = [r for r in reasons if r not in STRUCTURE_REASONS]
    base = {**v1, "structure": word, **_declared(v1.get("structure"), s2)}
    if state not in DIRECTIONAL:
        return {**base, "reasons": other + [reason_for(state)]}
    if other:
        return {**base, "reasons": other}
    # ---- every other gate passed: the tail of tf_candidate, on its own numbers (DUPLICATED, see module notes)
    atr_val, r_high, r_low = v1["atr"], v1["recent_high"], v1["recent_low"]
    last = rows[-1].close
    base.pop("reasons", None)
    direction, order_type, entry, sl, tp1, tp2 = _rules(state, r_high, r_low, atr_val, symbol)
    risk = abs(entry - sl)
    rr1 = round(abs(tp1 - entry) / risk, 2) if risk else None
    if not rr1 or rr1 < MIN_RR:
        return {**base, "decision": "WAIT", "reasons": ["RR_TOO_LOW"], "rr1": rr1}
    entry_dist_atr = round(abs(last - entry) / atr_val, 2) if last is not None and atr_val else None
    return {**base, "decision": direction, "order_type": order_type, "entry_dist_atr": entry_dist_atr,
            "entry": px_round(entry, symbol), "sl": px_round(sl, symbol),
            "tp1": px_round(tp1, symbol), "tp2": px_round(tp2, symbol),
            "rr1": rr1, "rr2": round(abs(tp2 - entry) / risk, 2) if risk else None,
            "why": f"{state} pullback on {tf} (structure-v2): {order_type} at the "
                   f"{lookback}-bar structural level, SL 1.0 ATR beyond "
                   f"it, TP at the opposite structural level",
            "distance": distance_note(last, entry, atr_val, order_type)}


# ---------------------------------------------------------------- the shared-snapshot lane

def auto_candidate_v2(ds: dict, rows: list) -> dict:
    """`autonomous.autonomous_candidate` (called as it is) on the same snapshot with ONE input changed: the
    structure word, re-read by classify_v2 from `rows` (the closed 15m bars the snapshot read). Its other gates
    (DATA_STALE, NEWS_HIGH, NO_LEVELS, BIAS_CONFLICT, RR_TOO_LOW) are v1's, because v1's code runs them. The
    caller's snapshot is not mutated."""
    from app.services.autonomous import autonomous_candidate

    m = ds["market"]
    v1_word = m.get("structure")
    s2 = None
    ds2 = ds
    if ds["freshness"]["candles"]["state"] == "LIVE" and v1_word not in DIRECTIONAL:
        s2 = classify_v2(rows)
        ds2 = {**ds, "market": {**m, "structure": _word(s2["state"])}}
    c = autonomous_candidate(ds2)
    return {**c, "engine": V2_OF["auto-v1"], **_declared(v1_word, s2)}


# ---------------------------------------------------------------- recording

def observe_v2(db: Session, symbol: str, horizon: dict, shared: dict | None = None) -> int:
    """ONE v2 lane's verdict for the newest closed bar, as its own row. 1 if written, 0 if already recorded.
    `horizon` = {"tf", "lookback", "engine"} with a v2 engine name. Mirrors `collector.observe` (DUPLICATED) with
    the differences above and `outcome = PENDING_V2` / `ruleset = lane-resolve-v2`."""
    tf, engine = horizon["tf"], horizon["engine"]
    if engine not in V2_ENGINES:
        raise ValueError(f"not a v2 lane engine: {engine}")
    rows = _bar_rows(db, symbol, tf)
    if not rows:
        return 0
    bar_ts = aware(rows[-1].ts)
    if (db.query(LaneObservation.id).filter(LaneObservation.symbol == symbol, LaneObservation.engine == engine,
                                            LaneObservation.bar_ts == bar_ts).first()):
        return 0
    ctx = (shared or {}).get("ctx") or {}
    if engine == V2_OF["auto-v1"]:
        c = dict((shared or {}).get("intraday") or {})
        c.setdefault("tf", "15m")
        c.setdefault("lookback", 40)
    else:
        c = tf_candidate_v2(db, symbol, tf, horizon["lookback"], engine)
    spread = getattr(rows[-1], "spread", None)
    if spread is None:
        spread = ctx["spread"] if "spread" in ctx else current_spread(db, symbol)["spread"]
    now = utcnow()
    provenance = None
    if c.get("entry") is not None:
        _entry, _ref, _atr = c.get("entry"), c.get("last_close"), c.get("atr")
        provenance = {
            "snapshot_id": str(ctx.get("fingerprint") or c.get("snapshot_fingerprint")
                               or f"bar:{symbol}:{c.get('tf', tf)}:{bar_ts.isoformat()}"),
            "snapshot_ts": str(c.get("ts") or now.isoformat()), "symbol": symbol, "tf": c.get("tf", tf),
            "entry": _entry, "reference_price": _ref, "atr_tf": c.get("tf", tf), "atr_value": _atr,
            "atr_bar_ts": bar_ts.isoformat(),
            "distance_price": round(abs(_entry - _ref), 6) if _entry is not None and _ref is not None else None,
            "distance_atr": c.get("entry_dist_atr"),
            "formula": "|entry - reference_price| / ATR(tf) = distance_ATR"}
    db.add(LaneObservation(
        symbol=symbol, engine=engine, tf=c.get("tf", tf), lookback=int(c.get("lookback") or horizon["lookback"]),
        bar_ts=bar_ts, created_at=now, session=current_session_v3(now),
        decision=c.get("decision", "WAIT"), order_type=c.get("order_type") or "",
        entry=c.get("entry"), sl=c.get("sl"), tp1=c.get("tp1"), tp2=c.get("tp2"), rr1=c.get("rr1"),
        wait_reasons=c.get("reasons") or [], structure=str(c.get("structure") or ""), atr=c.get("atr"),
        last_close=c.get("last_close"), entry_dist_atr=c.get("entry_dist_atr"), vol_ratio=volatility_ratio(rows),
        bias=str(ctx.get("bias") or ""), news=str(ctx.get("news") or ""), regime=str(ctx.get("regime") or ""),
        spread=spread, score=c.get("score"), macro=ctx.get("macro") or {},
        snapshot_fingerprint=str(ctx.get("fingerprint") or ""),
        context={"why": c.get("why"), "freshness": c.get("freshness"), "age_min": c.get("age_min"),
                 "bars": c.get("bars"), "recent_high": c.get("recent_high"), "recent_low": c.get("recent_low"),
                 "vwap_dist_atr": c.get("vwap_dist_atr"), "distance_provenance": provenance,
                 "behaviour": ctx.get("behaviour"), "behaviour_dir": ctx.get("behaviour_dir"),
                 "session_rule": SESSION_RULE_V3, "structure_rule": STRUCTURE_RULE_V2,
                 "structure_v1": c.get("structure_v1"), "v1_twin": next(k for k, v in V2_OF.items() if v == engine)},
        ruleset=RULESET_V2,
        outcome=PENDING_V2 if c.get("entry") else "WAIT",
        evaluated_at=None if c.get("entry") else now))
    return 1


def _lanes_v2() -> list[dict]:
    from app.services.desk import HORIZONS

    return [{"tf": "15m", "lookback": 40, "engine": V2_OF["auto-v1"]}] + [
        {"tf": h["tf"], "lookback": h["lookback"], "engine": V2_OF[h["engine"]]} for h in HORIZONS]


def _everything_recorded(db: Session, symbol: str, lanes: list[dict], now) -> bool:
    """Two cheap indexed queries per lane: is the newest CLOSED bar of this lane's timeframe already recorded
    (or is there no bar at all)? True for every lane = nothing to do for this symbol this sweep."""
    from datetime import timedelta

    for h in lanes:
        newest = (db.query(func.max(Candle.ts)).filter(
            Candle.symbol == symbol, Candle.tf == h["tf"],
            Candle.ts <= now - timedelta(seconds=TF_SECONDS[h["tf"]])).scalar())
        if newest is None:
            continue
        if not (db.query(LaneObservation.id).filter(
                LaneObservation.symbol == symbol, LaneObservation.engine == h["engine"],
                LaneObservation.bar_ts == aware(newest)).first()):
            return False
    return True


def record_all_v2(db: Session) -> int:
    """Every tracked symbol x the four v2 lanes, once per closed bar. 0 and nothing else unless
    BB_LANES_V2_RECORD is true AND the v2 columns exist (an unscorable row is not recorded)."""
    from app.config import get_settings

    if not get_settings().lanes_v2_record:
        return 0
    from app.services.collector_v2 import v2_columns_present

    if not v2_columns_present(db):
        log.warning("lanes-v2: recording is ON but the lane-resolve-v2 columns are not migrated -- nothing recorded")
        return 0
    from app.services.decision_snapshot import build_decision_snapshot
    from app.services.desk import tracked_symbols

    lanes, written, now = _lanes_v2(), 0, utcnow()
    for symbol in tracked_symbols(db):
        try:
            if _everything_recorded(db, symbol, lanes, now):
                continue
        except Exception:                                        # noqa: BLE001 -- fall through to a full attempt
            db.rollback()
        shared = None
        try:
            ds = build_decision_snapshot(db, symbol)
            intraday = auto_candidate_v2(ds, _closed_rows(db, symbol, "15m", 121))
            levels = ds["market"].get("levels") or {}
            intraday.setdefault("atr", levels.get("atr"))
            intraday.setdefault("last_close", ds["market"].get("last_close"))
            intraday["freshness"] = ds["freshness"]["candles"]["state"]
            shared = {"intraday": intraday, "ctx": {
                "bias": ds["market"].get("validated_bias"), "news": ds["news"]["risk"],
                "regime": (ds["_plan"]["snap"].get("regime") if ds.get("_plan") else None),
                "spread": current_spread(db, symbol)["spread"], "macro": ds.get("macro") or {},
                "fingerprint": ds.get("fingerprint")}}
            try:
                from app.services.market_behaviour import behaviour as _behaviour

                _b = _behaviour(db, symbol, structure=ds["market"].get("structure"))
                shared["ctx"]["behaviour"], shared["ctx"]["behaviour_dir"] = _b["state"], _b.get("direction")
            except Exception:                                    # noqa: BLE001
                shared["ctx"]["behaviour"] = None
        except Exception:                                        # noqa: BLE001
            shared = None
        for h in lanes:
            if shared is None and h["engine"] == V2_OF["auto-v1"]:
                continue                                         # no snapshot -> no auto-v2 row; never a made-up WAIT
            try:
                written += observe_v2(db, symbol, h, shared)
            except Exception:                                    # noqa: BLE001
                db.rollback()
    if written:
        db.commit()
    return written


# ---------------------------------------------------------------- the display: v2 lanes as their own rows

def _label(n: int) -> str:
    if n < LOW_SAMPLE_N:
        return f"n={n} < {LOW_SAMPLE_N}: luck, not a finding"
    if n < JUDGE_N:
        return f"n={n}: past the floor of {LOW_SAMPLE_N}, still under ~{JUDGE_N} needed to judge"
    return f"n={n}: enough to judge, if the interval excludes zero"


def lane_board(db: Session, symbol: str | None = None) -> dict:
    """Each v2 engine x setup class as its OWN row, from the lane-resolve-v2 columns only. Never pooled with v1
    (v1 rows are not read here at all). `n` counts resolved BARS, an upper bound on confidence, as on the v1
    board; the Evidence Law labels and evidence-verdict-v2 (CANNOT SEPARATE is a first-class word) apply."""
    from app.services.collector_v2 import FILLED, v2_columns_present
    from app.services.verdict import evidence_verdict_v2

    out = {"rule": "lane-board-v2", "state": "OK", "symbol": symbol, "pooled_with_v1": False, "not_migrated": False,
           "title": f"v2 lane engines ({STRUCTURE_RULE_V2} / {SESSION_RULE_V3})", "recording_word": "off",
           "ruleset": RULESET_V2, "low_sample_n": LOW_SAMPLE_N, "judge_n": JUDGE_N, "rows": [],
           "note": ("v2 lanes (structure-v2, session-clock-v3) read by lane-resolve-v2 only, each engine and setup "
                    "class on its own: never pooled with v1. n counts resolved bars. PAPER: a hypothesis, "
                    "never a gate."),
           "recording": None}
    try:
        from app.config import get_settings

        out["recording"] = bool(get_settings().lanes_v2_record)
        out["recording_word"] = "on" if out["recording"] else "off"
    except Exception:                                            # noqa: BLE001
        pass
    if not v2_columns_present(db):
        return {**out, "state": "NOT_MIGRATED", "not_migrated": True,
                "note": "The lane-resolve-v2 columns are not in this database yet. Nothing was read."}
    L = LaneObservation
    filled = and_(L.outcome_v2.in_(FILLED), L.outcome_r_v2.isnot(None))
    q = (db.query(L.engine, L.structure, L.decision, func.count(L.id), func.sum(L.outcome_r_v2),
                  func.sum(L.outcome_r_v2 * L.outcome_r_v2),
                  func.sum(case((L.outcome_v2 == "TP1", 1), else_=0)), func.sum(case((L.outcome_v2 == "SL", 1), else_=0)))
         .filter(L.engine.in_(V2_ENGINES), filled))
    pend = (db.query(L.engine, func.count(L.id)).filter(
        L.engine.in_(V2_ENGINES), L.decision.in_(("BUY", "SELL")), L.evaluated_v2_at.is_(None)))
    if symbol:
        q, pend = q.filter(L.symbol == symbol), pend.filter(L.symbol == symbol)
    cells = {(e, s, d): (n, sr, ss, tp, sl) for e, s, d, n, sr, ss, tp, sl in q.group_by(L.engine, L.structure, L.decision).all()}
    waiting = {e: int(n or 0) for e, n in pend.group_by(L.engine).all()}
    for engine in V2_ENGINES:
        for structure, direction in SETUP_CLASSES:
            n, sr, ss, tp, sl = cells.get((engine, structure, direction), (0, 0.0, 0.0, 0, 0))
            n, sr, ss, tp, sl = int(n or 0), float(sr or 0.0), float(ss or 0.0), int(tp or 0), int(sl or 0)
            mean = sr / n if n else None
            sd = (max(ss - n * mean * mean, 0.0) / (n - 1)) ** 0.5 if n > 1 else None
            v = evidence_verdict_v2(mean, sd, n)
            out["rows"].append({
                "engine": engine, "v1_twin": next(k for k, x in V2_OF.items() if x == engine),
                "structure": structure, "direction": direction, "key": f"{structure}-{direction}",
                "n": n, "tp1": tp, "sl": sl, "win_rate": round(tp / (tp + sl) * 100, 1) if tp + sl else None,
                "expectancy_r": round(mean, 3) if mean is not None else None,
                "total_r": round(sr, 2), "verdict": v, "low_sample": n < LOW_SAMPLE_N, "label": _label(n),
                "waiting_for_v2_read": waiting.get(engine, 0)})
    return out


_BOARD_CACHE: dict = {}
BOARD_TTL_S = 300


def lane_board_cached(db: Session, symbol: str | None = None, ttl: int = BOARD_TTL_S) -> dict:
    """`lane_board` with a per-process cache: the desk renders it on every view and its numbers move once a sweep."""
    import time

    key = symbol or ""
    hit = _BOARD_CACHE.get(key)
    if hit and time.monotonic() - hit[0] < ttl:
        return hit[1]
    out = lane_board(db, symbol)
    _BOARD_CACHE[key] = (time.monotonic(), out)
    return out

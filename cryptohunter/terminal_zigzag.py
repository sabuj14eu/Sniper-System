"""CRYPTO HUNTER TERMINAL — the ZigZag study as it was RECORDED (v5.301). A read model and nothing else.

RESEARCH — NON-EXECUTABLE. This page never computes a pivot, a label or a plan: it reads the rows the service's `studies`
job stored (`ch_study_pivots`, insert-only; `ch_study_plans`; `ch_study_state`) and the job's own heartbeat. What was not
recorded is NOT RECORDED with its reason — never a pivot worked out for the occasion, which could differ from the stored one.

What it says with every answer: whether a pivot was SEEDED (computed from stored history at the engine's first run) or seen
live; how old the recorder's last run is, against a limit; up to which closed bar the pivots were read; what the offline test
(P1) said of this study on this pair; how many paper plans are finished, and that under 20 that number is luck.

The LINE is drawn through the stored pivots that are still on it. A stored pivot left the line exactly when the next stored
pivot of the same continuous run is of the same kind (a more extreme one replaced it); it stays stored and is returned with
`on_line: false`. That is read from the rows; no candle is opened for it.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from cryptohunter import study_zigzag as zz
from cryptohunter.clock import aware, candle_close
from cryptohunter.health import _latest, _state
from cryptohunter.models import ChCandle, ChStudyPivot, ChStudyPlan, ChStudyState
from cryptohunter.terminal import DEFAULT_BARS, MAX_BARS, TIMEFRAMES, clean_symbol

RULE = "crypto_hunter-terminal-zigzag-v1"
JOB = "studies"
OPEN_STATUSES = ("WAITING_FOR_ENTRY", "ENTRY_HIT", "TP1")
RECENT = 12
EVIDENCE_MIN, EVIDENCE_JUDGE = 20, 100
STRUCTURE_NOTE = ("HH / HL / LH / LL are the research study's own labels. BOS / CHoCH are a MEASUREMENT added on confirmed pivots, UNTESTED: a 15m "
                  "CLOSE beyond the newest confirmed swing; with the last break = BOS, against it = CHoCH. No rule reads them.")
LIFE_NOTE = ("PAPER. Entry, stop and target are judged on stored CLOSED 5m candles (the research used 1m bars: more plans end AMBIGUOUS here). "
             "A limit is filled only when a candle trades through it. Cost is an ESTIMATE; UNKNOWN when no book spread was stored at that time.")


def evidence_label(n: int) -> str:
    if n < EVIDENCE_MIN:
        return "UNPROVEN — n = %d, under %d is luck" % (n, EVIDENCE_MIN)
    if n < EVIDENCE_JUDGE:
        return "EARLY — n = %d, judged from about %d" % (n, EVIDENCE_JUDGE)
    return "SAMPLE REACHED — n = %d (paper, one population; the offline test said %s)" % (n, "NOT ROBUST")


def _iso(t) -> str | None:
    return aware(t).isoformat() if t is not None else None


def _ts(t) -> int | None:
    return int(aware(t).timestamp()) if t is not None else None


def _plan(p: ChStudyPlan) -> dict:
    return {"plan_id": p.plan_id, "direction": p.direction, "order_type": p.order_type, "status": p.status, "reason": p.status_reason, "exit_kind": p.exit_kind,
            "entry": p.entry, "sl": p.sl, "tp1": p.tp1, "tp2": p.tp2, "zone_low": p.zone_low, "zone_high": p.zone_high, "r_value": p.r_value,
            "pivot_time": _ts(p.pivot_time), "start_time": _ts(p.start_time), "known_at": _iso(p.created_at_bar), "known_time": _ts(p.created_at_bar),
            "expires_at": _iso(p.expires_at), "entry_hit_at": _iso(p.entry_hit_at), "tp1_at": _iso(p.tp1_at), "closed_at": _iso(p.closed_at),
            "fill_price": p.fill_price, "result_r": p.result_r, "cost_r": p.cost_r, "cost_kind": p.cost_kind, "net_r": p.net_r,
            "recorded_late_min": p.recorded_late_min, "variant": p.variant, "research_verdict": p.research_verdict, "executable": False,
            "test_data": (p.data_source or "") == "synthetic"}


def _counts(db: Session, symbol: str) -> dict:
    rows = db.query(ChStudyPlan.status, ChStudyPlan.exit_kind, ChStudyPlan.result_r, ChStudyPlan.net_r).filter_by(study=zz.STUDY, version=zz.ENGINE, symbol=symbol).all()
    by: dict = {}
    for r in rows:
        by[r[0]] = by.get(r[0], 0) + 1
    res = [r for r in rows if r[2] is not None]                       # a result exists: TP2, SL, or EXPIRED marked to the last close
    net = [r[3] for r in res if r[3] is not None]
    n = len(res)
    return {"plans": len(rows), "open": sum(by.get(s, 0) for s in OPEN_STATUSES), "by_status": by, "resolved": n,
            "wins": sum(1 for r in res if r[2] > 0), "mean_gross_r": round(sum(r[2] for r in res) / n, 4) if n else None,
            "with_net": len(net), "mean_net_r": round(sum(net) / len(net), 4) if net else None, "cost_unknown": n - len(net),
            "not_worth_the_cost": by.get("NOT_WORTH_THE_COST", 0), "ambiguous": by.get("AMBIGUOUS", 0), "label": evidence_label(n),
            "note": "n counts plans with a result (TP2, SL, or expired while open and marked to the close). Unfilled, invalidated, ambiguous and "
                    "not-worth-the-cost plans have no result and are counted apart. Mean net R is over the plans whose cost was estimated."}


def zigzag(db: Session, symbol: str, tf: str, now: datetime, bars: int = DEFAULT_BARS) -> dict:
    """The stored ZigZag of one pair for the bars the chart draws. Read-only; nothing is computed from candles."""
    from cryptohunter.settings import get_ch_settings

    symbol = clean_symbol(symbol)
    now = aware(now)
    bars = max(1, min(int(bars or DEFAULT_BARS), MAX_BARS))
    out = {"rule": RULE, "study": zz.STUDY, "engine": zz.ENGINE, "method": zz.METHOD, "symbol": symbol, "tf": tf, "as_of": now.isoformat(),
           "executable": False, "stored": True, "label": "RESEARCH — NON-EXECUTABLE", "pivots": [], "lines": [], "events": [], "plans_open": [],
           "plans_recent": [], "counts": None, "research": None, "recorder": None, "state": None}
    if tf not in TIMEFRAMES or not symbol:
        return {**out, "error": "unknown timeframe" if symbol else "no such pair"}
    limit = get_ch_settings().scan_every_min * 2 + 2                 # the job runs once per closed 5m candle, after the scan
    out["recorder"] = rec = _state(_latest(db, JOB), limit, now)
    res = zz.RESEARCH.get(symbol)
    out["research"] = {"text": zz.research_verdict(symbol), "short": zz.research_short(symbol), "scope": zz.RESEARCH_SCOPE, **(res or {})}
    if tf != zz.TF:
        return {**out, "error": "NOT RECORDED — the ZigZag study is recorded on %s only (the timeframe its offline test used); this chart is %s" % (zz.TF, tf)}
    if symbol not in zz.VARIANTS:
        return {**out, "error": "NOT RECORDED — the offline test chose a variant for %s only; nothing is tuned for another pair" % ", ".join(sorted(zz.VARIANTS))}
    st = db.query(ChStudyState).filter_by(study=zz.STUDY, version=zz.ENGINE, symbol=symbol, tf=tf).first()
    if st is None:
        said = rec.get("note") or str((rec.get("counts") or {}).get("note") or "")
        why = "its heartbeat does not exist: the service has not run this job" if rec.get("status") is None else "its last run ended %s%s" % (rec["status"], (" — " + said) if said else "")
        return {**out, "error": "NOT RECORDED — the study recorder has not stored this pair yet (%s)" % why}
    step = timedelta(minutes=zz.TF_MIN)
    through = candle_close(aware(st.processed_through), tf)
    behind = round((now - through).total_seconds() / 60, 1)
    out["state"] = {"first_run_at": _iso(st.first_run_at), "seeded_bars": st.seeded_bars, "seeded_pivots": st.seeded_pivots, "segment_start": _iso(st.segment_start),
                    "runs": st.segments, "read_through": _iso(through), "behind_min": behind, "behind": behind > zz.TF_MIN + limit, "source": st.data_source or "NONE",
                    "test_data": (st.data_source or "") == "synthetic", "reversal_atr": zz.VARIANTS[symbol], "note": st.note}
    shown = (db.query(ChCandle.open_time).filter(ChCandle.symbol == symbol, ChCandle.tf == tf, ChCandle.open_time <= now - step)
             .order_by(ChCandle.open_time.desc()).limit(bars).all())               # the bars the chart draws: same cut
    out["counts"] = _counts(db, symbol)
    q = db.query(ChStudyPlan).filter_by(study=zz.STUDY, version=zz.ENGINE, symbol=symbol)
    out["plans_open"] = [_plan(p) for p in q.filter(ChStudyPlan.status.in_(OPEN_STATUSES)).order_by(ChStudyPlan.created_at_bar.desc()).limit(RECENT).all()]
    out["plans_recent"] = [_plan(p) for p in q.filter(ChStudyPlan.status.notin_(OPEN_STATUSES)).order_by(ChStudyPlan.created_at_bar.desc()).limit(RECENT).all()]
    out["notes"] = {"structure": STRUCTURE_NOTE, "life": LIFE_NOTE,
                    "line": "The line joins the stored pivots still on it; its newest point moves to a more extreme pivot when one is CONFIRMED. A stored pivot never changes."}
    if not shown:
        return out
    first = aware(shown[-1][0])
    rows = (db.query(ChStudyPivot).filter_by(study=zz.STUDY, version=zz.ENGINE, symbol=symbol, tf=tf).filter(ChStudyPivot.pivot_time >= first)
            .order_by(ChStudyPivot.pivot_time, ChStudyPivot.id).all())
    piv = [r for r in rows if r.kind in ("H", "L")]
    lines: list = []
    for k, r in enumerate(piv):
        nxt = piv[k + 1] if k + 1 < len(piv) else None
        same_run = nxt is not None and aware(nxt.segment_start) == aware(r.segment_start)
        on_line = not (same_run and nxt.kind == r.kind)
        out["pivots"].append({"time": _ts(r.pivot_time), "kind": r.kind, "price": r.price, "label": r.label, "confirmed_at": _iso(r.confirmed_at),
                              "confirmed_time": _ts(r.confirmed_at) - zz.TF_MIN * 60, "seeded": bool(r.seeded), "on_line": on_line, "run": _ts(r.segment_start)})
        if on_line:
            if not lines or lines[-1]["run"] != _ts(r.segment_start):
                lines.append({"run": _ts(r.segment_start), "points": []})
            lines[-1]["points"].append({"time": _ts(r.pivot_time), "value": r.price})
    out["lines"] = lines
    out["events"] = [{"time": _ts(r.pivot_time), "event": r.event, "direction": r.label, "price": r.price, "ref_time": _ts(r.ref_time), "ref_kind": r.ref_kind,
                      "seeded": bool(r.seeded), "confirmed_at": _iso(r.confirmed_at)} for r in rows if r.kind == "E"]
    out["window"] = {"from": _iso(first), "pivots": len(piv), "on_line": sum(1 for p in out["pivots"] if p["on_line"]), "seeded": sum(1 for p in out["pivots"] if p["seeded"]),
                     "breaks": len(out["events"])}
    return out

"""🟪 PRE-COUNCIL candidate funnel — CANDIDATE → COUNCIL → CALL → OUTCOME
(v3.6, explicit user decision).

The candidate layer and the production call are TWO DIFFERENT EVENTS and
are recorded separately, so the conversion between them can be measured:

    generated  → how many candidates the layer produced
    approved   → how many the v18 council let through
    rejected   → how many it vetoed
    no-response→ how many the council never answered
    would-have → hypothetical outcome of REJECTED candidates' own levels
    conversion → approved / generated, with Evidence-Law sample labels

Constitutional position: a candidate is RESEARCH. It is never a production
order, never a gate, never counted in production statistics, and nothing
here executes. Outcomes use the lab's fixed rules (ai_analyst._resolve) so
the candidate lane is scored exactly like every other lane.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import BrainArtifact, Candle, SessionCandidate, Signal
from app.models.user import utcnow
from app.services.market_time import aware, closed_only, current_session

ARTIFACT_KINDS = ("session_call", "session_candidate")
COUNCIL_WINDOW_H = 3      # no brain decision within this ⇒ NO_RESPONSE
ENTRY_TOL = 0.002         # 0.2% — the brain may re-round the level
CARD_MAX_AGE_H = 12       # older than this is history, not today's card
EVAL_HORIZON_H = 24       # same fixed horizon as the AI/bot lanes


def _num(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def materialize(db: Session) -> int:
    """Capture PRE-COUNCIL artifacts as immutable candidate rows. Idempotent
    (one row per artifact); artifacts stay untouched and append-only."""
    from app.routers.webhooks import canonical_symbol

    seen = {c.artifact_id for c in db.query(SessionCandidate.artifact_id)
            .filter(SessionCandidate.artifact_id.isnot(None)).all()}
    rows = (db.query(BrainArtifact)
            .filter(BrainArtifact.kind.in_(ARTIFACT_KINDS),
                    BrainArtifact.created_at >= utcnow() - timedelta(days=30))
            .order_by(BrainArtifact.created_at.asc()).all())
    made = 0
    for a in rows:
        if a.id in seen:
            continue
        p = a.payload or {}
        direction = str(p.get("side") or p.get("direction") or "").upper()
        symbol = canonical_symbol(str(p.get("symbol") or p.get("display_symbol") or ""))
        if direction not in ("BUY", "SELL") or not symbol:
            continue                     # not a directional candidate — skip
        db.add(SessionCandidate(
            artifact_id=a.id, source=str(p.get("source") or "session_caller")[:32],
            created_at=a.created_at, session=str(p.get("session") or "")[:16],
            symbol=symbol, direction=direction,
            entry=_num(p.get("entry")), sl=_num(p.get("sl")),
            tp1=_num(p.get("tp1") if p.get("tp1") is not None else p.get("tp")),
            rr=_num(p.get("rr")), note=str(p.get("note") or "")[:500], payload=p))
        made += 1
    if made:
        db.commit()
    return made


def join_key(c) -> str | None:
    """The bot box mints ONE id per candidate (e.g. SC-BUY-20260814131138)
    and sends it as the artifact's pine_signal_id AND the council payload's
    signal_id. When present it is the authoritative join — v3.7, no
    price-tolerance guessing. Pre-deploy rows fall back to the window."""
    p = getattr(c, "payload", None) or {}
    v = p.get("pine_signal_id") or p.get("candidate_id") or p.get("signal_id")
    return str(v) if v not in (None, "") else None


def _by_join_key(db: Session, key: str):
    """Council decision carrying this id — matched on signal_id first
    (unique), then on the mirrored raw pine_signal_id."""
    hit = db.query(Signal).filter(Signal.signal_id == key).first()
    if hit is not None:
        return hit
    recent = (db.query(Signal)
              .filter(Signal.created_at >= utcnow() - timedelta(days=7))
              .order_by(Signal.created_at.desc()).limit(500).all())
    return next((s for s in recent
                 if str((s.raw_payload or {}).get("pine_signal_id") or "") == key), None)


def link_council(db: Session) -> int:
    """Attach the v18 council's verdict to each candidate. A candidate is
    matched to a brain Signal on symbol + direction + entry (0.2%) inside
    the response window — never on symbol alone, which would steal an
    unrelated decision. No decision in time ⇒ NO_RESPONSE, said out loud."""
    now = utcnow()
    open_ = (db.query(SessionCandidate)
             .filter(SessionCandidate.council_status == "PENDING").all())
    done = 0
    for c in open_:
        t0 = aware(c.created_at)
        key = join_key(c)
        if key:                                   # authoritative id join
            match = _by_join_key(db, key)
            if match is not None and match.status in ("approved", "executed",
                                                      "rejected", "cancelled"):
                c.council_status = ("APPROVED" if match.status in ("approved", "executed")
                                    else "REJECTED")
                c.council_signal_id = match.id
                c.council_reason = (((match.raw_payload or {}).get("rejected_by")
                                     or (match.reason or ""))[:200]
                                    + f" · id {key}")[:255]
                c.council_at = match.created_at
                done += 1
                continue
            if (now - t0).total_seconds() > COUNCIL_WINDOW_H * 3600:
                c.council_status = "NO_RESPONSE"
                c.council_reason = f"id {key} never reached a council decision"
                done += 1
            continue                              # never fall back once we have an id
        sigs = (db.query(Signal)
                .filter(Signal.symbol == c.symbol,
                        Signal.direction == c.direction,
                        Signal.created_at >= t0 - timedelta(minutes=10),
                        Signal.created_at <= t0 + timedelta(hours=COUNCIL_WINDOW_H))
                .order_by(Signal.created_at.asc()).all())
        match = next((s for s in sigs
                      if c.entry is None or s.entry is None
                      or abs(s.entry - c.entry) <= abs(c.entry) * ENTRY_TOL), None)
        if match is not None and match.status in ("approved", "executed",
                                                  "rejected", "cancelled"):
            c.council_status = ("APPROVED" if match.status in ("approved", "executed")
                                else "REJECTED")
            c.council_signal_id = match.id
            c.council_reason = ((match.raw_payload or {}).get("rejected_by")
                                or (match.reason or ""))[:255]
            c.council_at = match.created_at
            done += 1
        elif (now - t0).total_seconds() > COUNCIL_WINDOW_H * 3600:
            c.council_status = "NO_RESPONSE"
            c.council_reason = f"no brain decision within {COUNCIL_WINDOW_H}h"
            done += 1
    if done:
        db.commit()
    return done


def evaluate(db: Session) -> int:
    """Score each matured candidate on ITS OWN levels with the lab's fixed
    rules. This is the only way to answer 'would the rejected candidate
    have worked?' — and it is hypothetical research, never a trade."""
    from app.services.ai_analyst import _resolve

    now = utcnow()
    due = (db.query(SessionCandidate)
           .filter(SessionCandidate.evaluated_at.is_(None),
                   SessionCandidate.created_at <= now - timedelta(hours=EVAL_HORIZON_H))
           .all())
    done = 0
    for c in due:
        start = aware(c.created_at)
        candles = closed_only(
            db.query(Candle)
            .filter(Candle.symbol == c.symbol, Candle.tf == "15m",
                    Candle.ts >= start,
                    Candle.ts <= start + timedelta(hours=EVAL_HORIZON_H))
            .order_by(Candle.ts.asc()).all(), "15m")
        if not candles:
            if (now - start) > timedelta(days=5):
                c.outcome, c.evaluated_at = "NO_DATA", now
                done += 1
            continue
        c.outcome, c.outcome_r = _resolve(
            {"status": "OK", "direction": c.direction, "entry": c.entry,
             "sl": c.sl, "tp1": c.tp1}, candles)
        c.evaluated_at = now
        done += 1
    if done:
        db.commit()
    return done


def _class_stats(rows: list) -> dict:
    """Outcome block for one council class, Evidence-Law labelled."""
    from app.services.stats import sample_verdict, wilson_ci

    scored = [r for r in rows if r.outcome in ("TP1", "SL", "TIMEOUT")
              and r.outcome_r is not None]
    rs = [r.outcome_r for r in scored]
    wins = [r for r in rs if r > 0]
    n = len(scored)
    return {"n_total": len(rows), "n_scored": n,
            "pending": sum(1 for r in rows if r.outcome == "PENDING"),
            "no_fill": sum(1 for r in rows if r.outcome == "NO-FILL"),
            "wins": len(wins), "losses": n - len(wins),
            "wr": round(len(wins) / n * 100, 1) if n else None,
            "wr_ci": wilson_ci(len(wins), n),
            "expectancy_r": round(sum(rs) / n, 3) if n else None,
            "net_r": round(sum(rs), 2) if rs else None,
            "verdict": sample_verdict(n)}


def funnel_stats(db: Session, days: int = 30) -> dict:
    """The whole conversion story in one read-model. Counts are of
    CANDIDATES (research events), never of production orders."""
    from app.services.stats import sample_verdict, wilson_ci

    rows = (db.query(SessionCandidate)
            .filter(SessionCandidate.created_at >= utcnow() - timedelta(days=days))
            .all())
    by = {k: [r for r in rows if r.council_status == k]
          for k in ("APPROVED", "REJECTED", "NO_RESPONSE", "PENDING")}
    generated = len(rows)
    decided = len(by["APPROVED"]) + len(by["REJECTED"])
    return {
        "days": days, "generated": generated,
        "approved": len(by["APPROVED"]), "rejected": len(by["REJECTED"]),
        "no_response": len(by["NO_RESPONSE"]), "awaiting": len(by["PENDING"]),
        "conversion_pct": round(len(by["APPROVED"]) / decided * 100, 1) if decided else None,
        "conversion_ci": wilson_ci(len(by["APPROVED"]), decided),
        "decided": decided,
        "approved_stats": _class_stats(by["APPROVED"]),
        "rejected_stats": _class_stats(by["REJECTED"]),   # "would it have worked?"
        "all_stats": _class_stats(rows),
        "verdict": sample_verdict(decided),
    }


def latest_card(db: Session) -> dict | None:
    """Today's PRE-COUNCIL card: newest candidate within CARD_MAX_AGE_H,
    with its council state. Returns None when the layer has been quiet —
    an empty card is never invented."""
    now = utcnow()
    c = (db.query(SessionCandidate)
         .filter(SessionCandidate.created_at >= now - timedelta(hours=CARD_MAX_AGE_H))
         .order_by(SessionCandidate.created_at.desc()).first())
    if c is None:
        return None
    return {"symbol": c.symbol, "direction": c.direction, "entry": c.entry,
            "sl": c.sl, "tp1": c.tp1, "rr": c.rr, "note": c.note,
            "session": c.session or current_session(now),
            "source": c.source, "council": c.council_status,
            "council_reason": c.council_reason, "outcome": c.outcome,
            "outcome_r": c.outcome_r,
            "age_min": int((now - aware(c.created_at)).total_seconds() // 60)}


def refresh(db: Session) -> dict:
    """One call for the sweeper and page loads: capture, link, score."""
    return {"captured": materialize(db), "linked": link_council(db),
            "scored": evaluate(db)}

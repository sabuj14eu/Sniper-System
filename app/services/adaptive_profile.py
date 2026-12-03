"""🧠 ADAPTIVE DECISION CARD — read model (v4.65, ADAPTIVE_GATES_SPEC).

The platform twin of the bot box's `learning/conditional_profile.py`,
built to the approved spec's words: "gates protect, they do not blind."
DISPLAY ONLY — nothing here gates anything; the card EXPLAINS, and its
ADAPTIVE DECISION is labelled SHADOW until enforcement passes the
ceremony (shadow → evidence review → explicit human approval).

Population honesty, stated on the card: the cells are computed from THE
PLATFORM'S OWN resolved lane observations (the population that has
R-multiples and real n today). That is population ONE — a hypothesis
generator, never a gate authority. Mirrored v7 signal/trade counts ride
beside it as population TWO's early tally; both must agree before any
cell is trusted. Grade lives only on mirrored signals (lane rows carry
no grade), so the grade dimension is reported from that population and
is UNKNOWN until closes accumulate — named, never pretended.

Cell logic mirrors the bot side exactly: n<FLOOR(20) is UNKNOWN always;
`profile_verdict` backs off hierarchically — most specific cell first,
dropping dimensions in the fixed order news → dist → session → side →
aligned — and reports which level answered and which dims were dropped.
UNKNOWN renders as UNKNOWN with its n, never coloured as a verdict.
"""
from __future__ import annotations

from app.services.lane_words import LANE_ENGINES as V1_ENGINES      # JOB 4: v1 readers never read v2-lane rows

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import EconomicEvent, LaneObservation, Signal, Trade
from app.models.user import utcnow
from app.services.desk import _alignment
from app.services.evidence_integrity import (FILLED_OUTCOMES, _bucket_label,
                                             _read_model)
from app.services.market_time import aware, current_session

FLOOR = 20                      # the Evidence-Law floor, same as bot-side
BACKOFF = ("news", "dist", "session", "side", "aligned")   # drop order
RULE = "adaptive-profile-v1"


def context_of(row) -> dict:
    """Key one lane row (or a live candidate dict) by the spec's
    dimensions, with honest UNKNOWNs — a missing fact never defaults."""
    get = row.get if isinstance(row, dict) else lambda k, d=None: getattr(row, k, d)
    side = get("decision") or get("side") or "UNKNOWN"
    dist = get("entry_dist_atr")
    news = (get("news") or "").strip().lower()
    return {
        "side": side if side in ("BUY", "SELL") else "UNKNOWN",
        "aligned": _alignment(side, get("bias")),
        "session": (get("session") or "UNKNOWN").upper() or "UNKNOWN",
        "dist": _bucket_label(dist) if isinstance(dist, (int, float)) else "UNKNOWN",
        "news": news if news in ("low", "medium", "high") else "UNKNOWN",
    }


def cell_stats(rows: list) -> dict:
    """Resolved-filled expectancy — the ONLY population any EV uses,
    same law as every other table."""
    res = [r for r in rows
           if r.outcome in FILLED_OUTCOMES and r.outcome_r is not None]
    rs = [r.outcome_r for r in res]
    return {"n": len(res),
            "expectancy_r": round(sum(rs) / len(rs), 3) if rs else None,
            "wins": sum(1 for x in rs if x > 0),
            "losses": sum(1 for x in rs if x < 0)}


def confidence(n: int) -> str:
    if n >= 200:
        return "MEASURED"
    if n >= 50:
        return "DEVELOPING"
    return "LUCK-ZONE"          # above the floor but thin — says so


def profile_verdict(rows: list, ctx: dict) -> dict:
    """Hierarchical backoff, mirroring the bot side: match every known
    dimension first; drop dims in BACKOFF order until a cell reaches the
    floor; below the floor everywhere → UNKNOWN, 'do not pretend'."""
    dims = [d for d in ("side", "aligned", "session", "dist", "news")
            if ctx.get(d) not in (None, "UNKNOWN")]
    dropped: list = []
    order = [d for d in BACKOFF if d in dims]
    while True:
        sub = [r for r in rows
               if all(context_of(r)[d] == ctx[d] for d in dims)]
        st = cell_stats(sub)
        if st["n"] >= FLOOR:
            named = " · ".join(f"{d}={ctx[d]}" for d in dims) or "asset-wide"
            # v5.25 — the cell word is DERIVED from the one verdict
            # function (services/verdict): > 0 POSITIVE, ≤ 0 NEGATIVE.
            # ny 0.000R used to read POSITIVE here; 0 is not an edge.
            from app.services.verdict import evidence_verdict

            vd = evidence_verdict(st["expectancy_r"], st["n"], FLOOR)
            return {"cell": f"{vd['verdict']} CELL",
                    **st, "condition": named, "dropped": dropped,
                    "confidence": confidence(st["n"]), "verdict": vd,
                    "population": {"name": "platform lane observations",
                                   "dimensions": dims and list(dims) or ["asset-wide"],
                                   "period": "all stored resolved rows",
                                   "n": st["n"], "expectancy_r": st["expectancy_r"]}}
        nxt = next((d for d in order if d in dims), None)
        if nxt is None:
            return {"cell": "UNKNOWN", **st,
                    "condition": "no cell reaches n>=20 at any backoff level",
                    "dropped": dropped, "confidence": "UNKNOWN"}
        dims.remove(nxt)
        dropped.append(nxt)


def adaptive_decision(verdict: dict, setup_ready: bool,
                      position_open: bool = False) -> dict:
    """The SHADOW decision, mapped deterministically from the cell —
    never from feeling. It gates nothing; the label says so."""
    # v4.67 — THE ENTRY QUESTION IS CLOSED ONCE A POSITION EXISTS. The
    # live card rendered a green ALLOW directly above its own sentence
    # "a real broker position exists — entry conditions no longer do":
    # two contradictory claims on one card. ALLOW/CAUTION/BLOCK are
    # ENTRY verdicts; while a position is open the honest answer is
    # that this verdict does not apply, and the cell stays as context.
    if position_open:
        return {"state": "N/A", "why": "a position is open — this is an "
                                       "ENTRY verdict and the entry question "
                                       "is closed; management rules apply"}
    if not setup_ready:
        return {"state": "WAIT", "why": "setup not ready — the cell only "
                                        "matters when there is a setup"}
    if verdict["cell"] == "UNKNOWN":
        return {"state": "WAIT", "why": "cell UNKNOWN (n<20 everywhere) — "
                                        "never traded as if measured"}
    ev, n = verdict["expectancy_r"], verdict["n"]
    if ev < 0 and n >= 50:
        return {"state": "BLOCK", "why": f"measured negative cell "
                                         f"({ev:+.3f}R, n={n})"}
    if ev < 0:
        return {"state": "CAUTION", "why": f"negative but thin "
                                           f"({ev:+.3f}R, n={n})"}
    if n >= 50:
        return {"state": "ALLOW", "why": f"measured positive cell "
                                         f"({ev:+.3f}R, n={n})"}
    return {"state": "CAUTION", "why": f"positive but luck-zone "
                                       f"({ev:+.3f}R, n={n})"}


@_read_model
def symbol_card(db: Session, symbol: str, bot: dict | None = None) -> dict:
    """The full Adaptive Decision card for one symbol."""
    # v4.75 PERF: cells key on seven scalar fields; hydrating full ORM
    # rows (three JSON columns each) cost ~250ms/render at 25k
    # observations and grew daily. Column rows carry the same values.
    rows = (db.query(LaneObservation.decision, LaneObservation.bias,
                     LaneObservation.session, LaneObservation.entry_dist_atr,
                     LaneObservation.news, LaneObservation.outcome,
                     LaneObservation.outcome_r)
            .filter(LaneObservation.engine.in_(V1_ENGINES), LaneObservation.symbol == symbol,
                    LaneObservation.decision != "WAIT").all())
    overall = cell_stats(rows)
    bot = bot or {}
    cand = bot.get("candidate") or {}
    ctx = context_of({
        "decision": cand.get("decision"), "bias": bot.get("bias"),
        "session": current_session(),
        "entry_dist_atr": (cand.get("distance") or {}).get("atr_away"),
        "news": bot.get("news")})
    verdict = profile_verdict(rows, ctx)
    ready = bot.get("stage") in ("DEVELOPING", "READY", "ACTIVE")
    decision = adaptive_decision(verdict, ready,
                                 position_open=bool((bot.get("position_state") or {}).get(
                                     "entry_closed", bot.get("stage") == "ACTIVE")))
    # population TWO's early tally — mirrored v7 signals + closed money
    sigs = (db.query(Signal.id, Signal.raw_payload)
            .filter(Signal.system == "v7", Signal.symbol == symbol).all())
    closed = (db.query(Trade)
              .filter(Trade.signal_id.in_([s.id for s in sigs] or [0]),
                      Trade.status == "closed").count()) if sigs else 0
    grades = sorted({str((s.raw_payload or {}).get("grade") or "")
                     for s in sigs} - {""})
    from app.services.verdict import evidence_verdict

    overall_vd = evidence_verdict(overall["expectancy_r"], overall["n"], FLOOR)
    return {"rule": RULE, "symbol": symbol,
            "overall": {**overall, "confidence": confidence(overall["n"])
                        if overall["n"] >= FLOOR else "UNKNOWN",
                        # v5.25 — the verdict beside the number, and the
                        # population named, so "overall −0.094R n=725"
                        # and "conditional +0.262R n=239" stop being two
                        # unexplained numbers: one is every resolved
                        # lane row for this asset, the other is the cell
                        # matching the current context after backoff.
                        "verdict": overall_vd,
                        "population": {"name": "platform lane observations",
                                       "dimensions": ["asset-wide"],
                                       "period": "all stored resolved rows",
                                       "n": overall["n"],
                                       "expectancy_r": overall["expectancy_r"]}},
            "context": ctx, "verdict": verdict, "decision": decision,
            "shadow": True,
            "mirror": {"signals": len(sigs), "closed_trades": closed,
                       "grades_seen": grades},
            "note": ("SHADOW — this card explains, it gates nothing; cells "
                     "are the platform lane population (hypothesis "
                     "generator), the mirror tally is population two, and "
                     "both must agree before any cell is trusted. Grade "
                     "cells live on the mirrored population and stay "
                     "UNKNOWN until closes accumulate.")}


# News-regime thresholds. EVENT ±30m mirrors the existing HIGH_NEWS_RISK
# window (mgmt ny-v1); the PRE/POST 120m windows are OPERATIONAL DISPLAY
# windows for the card only — they gate nothing and are not the news
# gate, which stands unchanged until measured profiles exist.
EVENT_MIN = 30
PREPOST_MIN = 120


@_read_model
def news_regime(db: Session, symbol: str) -> dict:
    """v5.25 — the regime is READ from the canonical event window
    (services/event_window) instead of a second query with its own
    copy of the thresholds. Vocabulary kept (append-only); UNKNOWN added
    for a dead calendar, which used to read NORMAL — an absent feed is
    not a quiet one (Freshness Law)."""
    from app.services.event_window import event_window

    now = utcnow()
    evw = event_window(db, symbol, now)
    ph = evw.get("phase")
    title = (evw.get("event") or {}).get("title", "")
    dt_min = evw.get("minutes_to_event")
    if ph == "UNKNOWN":
        regime, detail = "UNKNOWN", (evw.get("detail") or
                                     "calendar UNKNOWN — never read as NORMAL")
    elif ph == "EVENT":
        regime = "EVENT"
        detail = (f"{title} — a REGIME, not a dead zone; participate "
                  f"only where the measured event profile is positive "
                  f"(none measured yet)")
    elif ph == "PRE_EVENT":
        regime, detail = "PRE-EVENT", (f"{title} in {dt_min:.0f}m — "
                                       f"tighter conditions, no chasing")
    elif ph == "POST_EVENT":
        regime = "POST-NEWS"
        detail = (f"{title} {-dt_min:.0f}m ago — waiting for "
                  f"post-news confirmation: vol stabilization + first "
                  f"structure + retest, then evaluate normally")
    else:
        regime, detail = "NORMAL", "no high-impact event within the window"
    hist = (db.query(EconomicEvent)
            .filter(EconomicEvent.impact == "high").count())
    return {"rule": "news-regime-v1", "regime": regime, "detail": detail,
            "recorded_high_events": hist,
            "window": evw,
            "profile": "UNKNOWN — per asset × event-type profiles need "
                       "outcomes around events; they accrue, they are "
                       "never invented",
            "note": ("display only — the HIGH-news block stands unchanged "
                     "until measured profiles exist and pass review")}

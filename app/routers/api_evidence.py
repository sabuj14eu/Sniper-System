"""EVIDENCE READ ROUTES (v5.202) — four GETs over builders that already exist.

WHY THIS EXISTS. On 2026-11-18 the bot side built a read-only research layer
(`brother_sniper_v7/evidence_layer`): it GETs this platform's evidence, labels
every reading FRESH / STALE / UNKNOWN and FACT / VALIDATED / INFERENCE, and
records an assessment beside each desk lane and each v7 decision row in its own
append-only store. Four of the five sources it was asked to combine had no door
a program could use — the Evidence Board, the COT board, the alignment and
combined-context cards and the lane history were HTML only. These are the
doors. Not one calculation is new.

    GET /api/v1/evidence/board                          evidence_board.panel()
    GET /api/v1/positioning/cot?symbol=                 cot.board()
    GET /api/v1/evidence/context?symbol=&lane=          alignment.evidence_alignment()
                                                        + combined_context.compact()
    GET /api/v1/evidence/lanes?engine=&symbol=&since=   resolved lane_observations rows,
                                    &after_id=&limit=   oldest first, paged

THE PROPERTIES, each deliberate:

* **Verbatim.** Each route returns the builder's own dict, with `as_of` and the
  builder's `rule` string on it, so a reader records WHICH rule version it read.
  A second computation here would be a second truth.
* **GET, and `api_or_brain`.** The bots already hold the read secret; an API key
  works too. Nothing here writes, and a GET starts no fetch: the COT route reads
  the stored weeks and never asks the CFTC.
* **Reading is not deciding.** The Evidence Board and the COT board were built
  under "no engine reads this". The wording, decided on Shyam's delegation on
  2026-11-18: NOTHING THAT CAN REACH AN EXECUTOR READS IT; THE RESEARCH LAYER
  RECORDS IT. The protection that sentence gives is unchanged — no lane, planner,
  council, slot or executor on this platform imports either builder (tested) —
  and this router is a reader that can reach nothing: it imports no decider and
  declares no write verb (tested, `tests/test_evidence_routes_5202.py`).
* **Paper lanes are a hypothesis generator, never a gate authority** (Evidence
  Authority, 2026-08-20). The lane rows say so on the payload. One population
  alone is a note.
* **UNKNOWN is a state, never an error.** A symbol with no CFTC market, a lane
  nobody has resolved yet, a builder that faulted: each is a 200 that says so.
  404 is kept for "this route does not exist", because that is how a reader
  tells a platform that has not shipped the route from one that has.
"""
from __future__ import annotations

from datetime import date, datetime
from math import isfinite

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import utcnow
from app.routers.api_v1 import api_or_brain
from app.services.market_time import aware

router = APIRouter(prefix="/api/v1", tags=["api-evidence"])

READER_CONTRACT = ("nothing that can reach an executor reads this; the research layer records it — "
                   "non-voting context, never a direction for a setup")
LANES = ("scalp", "intraday", "session", "swing")
LANE_ENGINES = ("auto-v1", "scalp-v1", "session-v1", "swing-v1")
LANES_DEFAULT_LIMIT = 200
LANES_MAX_LIMIT = 1000
# Every stored column of a lane observation, in the model's own order and under
# the model's own names. A list, not `__table__.columns`, so a column added to
# the model later is a decision to publish it, not an accident.
LANE_COLUMNS = ("id", "symbol", "engine", "tf", "lookback", "bar_ts", "created_at", "session",
                "decision", "order_type", "entry", "sl", "tp1", "tp2", "rr1", "wait_reasons",
                "structure", "atr", "last_close", "entry_dist_atr", "vol_ratio", "bias", "news",
                "regime", "spread", "score", "macro", "snapshot_fingerprint", "context",
                "ruleset", "outcome", "outcome_r", "time_to_fill_min", "mae_r", "mfe_r",
                "invalidated_before_fill", "evaluated_at")
# Model columns deliberately NOT on the tape, by name, so the decision is written down and the test that
# compares this list with the model still catches the next column. lane-resolve-v2 (the second outcome
# reading) is shown on /evidence only; publishing it to the bot box is the owner's decision, not a side effect.
LANE_COLUMNS_NOT_PUBLISHED = ("outcome_v2", "outcome_r_v2", "fill_bar_v2", "v2_detail", "evaluated_v2_at")


def wire(obj):
    """A builder's dict as JSON, with every stamp unambiguous.

    Datetimes leave as AWARE ISO strings (an offset-less stamp is read as local
    time by the receiver, and a series shifted by the reader's timezone is the
    clock incident again). Tuples and sets become lists — the builders use both,
    and the default encoder would hand a datetime inside one out untouched.
    A non-finite float is `null`: JSON has no NaN, and one costs the payload."""
    if isinstance(obj, dict):
        return {str(k): wire(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set, frozenset)):
        return [wire(v) for v in obj]
    if isinstance(obj, datetime):
        return aware(obj).isoformat()
    if isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, float) and not isfinite(obj):
        return None
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    return str(obj)


def _symbol(raw: str) -> str:
    from app.routers.webhooks import canonical_symbol

    s = (raw or "").strip()
    if not s:
        raise HTTPException(400, "symbol is required")
    return canonical_symbol(s)


@router.get("/evidence/board")
def evidence_board_feed(db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """The Evidence Board exactly as `/evidence-board` renders it: the summary
    word for the DOLLAR, the votes behind it, the conflicts and the unknowns.

    The word is about the dollar, from released figures only. It is not a
    direction for any other asset, and mapping it onto one is an unvalidated
    inference the reader would be making, not this platform."""
    from app.services.evidence_board import RULE, panel

    now = utcnow()
    p = panel(db, now)
    return wire({**p, "rule": p.get("rule") or RULE, "as_of": p.get("as_of") or now,
                 "read_only": True, "reader_contract": READER_CONTRACT})


@router.get("/positioning/cot")
def positioning_cot_feed(symbol: str = "", db: Session = Depends(get_db),
                         who: str = Depends(api_or_brain)):
    """The CFTC positioning board as `/external` renders it. Stored weeks only:
    this GET never starts a pull.

    `symbol` narrows the board to one instrument WHEN the CFTC set stored here
    has that market (GOLD, SILVER, BTC, ETH today). For any other symbol the
    whole board comes back with `tracked: false` — the absence is said, and no
    neighbouring market is offered in its place."""
    from app.routers.webhooks import canonical_symbol
    from app.services.cot import INSTRUMENTS, RULE, board

    now = utcnow()
    asked = (symbol or "").strip()
    sym = canonical_symbol(asked) if asked else ""
    b = board(db, sym, now)
    tracked = (sym in INSTRUMENTS) if sym else None
    return wire({**b, "rule": b.get("rule") or RULE, "as_of": b.get("now") or now,
                 "asked": asked or None, "symbol": sym or None, "tracked": tracked,
                 "tracked_instruments": list(INSTRUMENTS),
                 "tracked_note": ("" if tracked is not False else
                                  f"no CFTC market is stored here for {sym} — positioning for it is "
                                  "UNKNOWN; the rows below are the other instruments, not a proxy"),
                 "read_only": True, "reader_contract": READER_CONTRACT})


@router.get("/evidence/context")
def evidence_context_feed(symbol: str, lane: str = "intraday", db: Session = Depends(get_db),
                          who: str = Depends(api_or_brain)):
    """The alignment card and the combined-context card for one symbol and lane,
    so a reader QUOTES the platform's alignment instead of recomputing it.

    Built the way the desk page builds them: one desk view, one fact pack with
    the router-supplied trend context, then `alignment-v1` and
    `combined-context-v1` over that pack. `combined` is `compact()`'s short
    form; `combined_inputs` are the rows it was read from, each with its layer
    (FACT / CONTEXT / VALIDATED / RESPONSE) and whether it counts.

    Read with the brain secret there is no user scope: the plan's MT5 placement
    is UNKNOWN in the fact pack. MT5 exposure on the combined card is the
    platform-wide heartbeat read (`live_opps.mt5_exposure`, the sweeper's);
    since v5.240 the /desk page shows its reader's own accounts instead."""
    from app.routers.api_v1 import caller_scope
    from app.routers.intel import _desk_facts, _desk_trend
    from app.services.alignment import RULE as ALIGN_RULE, evidence_alignment
    from app.services.combined_context import RULE as CTX_RULE, combined_context, compact
    from app.services.desk import desk_view

    sym = _symbol(symbol)
    lane = (lane or "intraday").strip().lower()
    if lane not in LANES:
        # named, never silently replaced: `evidence_alignment` falls back to
        # intraday on an unknown lane, and a reader asking for "swing " would
        # record intraday's answer under swing's name
        raise HTTPException(400, f"unknown lane '{lane}'; known: {', '.join(LANES)}")
    user_id, scope = caller_scope(who)
    now = utcnow()

    view = desk_view(db, sym, user_id=user_id)
    facts = _desk_facts(db, sym, view, None, _desk_trend(db, sym))
    fp = facts if isinstance(facts, dict) and not facts.get("fault") else None
    plan = view.get("plan") if isinstance(view, dict) else None
    plan_ready = (plan.get("status") == "READY") if isinstance(plan, dict) else None

    al = evidence_alignment(db, sym, now, lane=lane, fp=fp)
    cc = combined_context(db, sym, now, fp=fp, lane=lane, plan_ready=plan_ready)
    return wire({
        "symbol": sym, "asked": symbol, "lane": lane, "as_of": now,
        "rule": f"{ALIGN_RULE} + {CTX_RULE}",
        "caller_scope": scope,
        "fact_pack": {"state": "OK" if fp is not None else "FAULT",
                      "note": "" if fp is not None else str((facts or {}).get("fault") or "no fact pack")[:200]},
        "alignment": {**al, "rule": al.get("rule") or ALIGN_RULE, "as_of": al.get("as_of") or now},
        "combined": {**compact(cc), "rule": cc.get("rule") or CTX_RULE, "as_of": cc.get("as_of") or now},
        "combined_inputs": cc.get("inputs") or [],
        "combined_authority": cc.get("authority"),
        "read_only": True, "reader_contract": READER_CONTRACT,
    })


def _parse_since(raw: str) -> datetime | None:
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        return aware(datetime.fromisoformat(raw.replace("Z", "+00:00").replace(" ", "+")))
    except ValueError:
        raise HTTPException(400, "since must be an ISO-8601 timestamp, e.g. 2026-11-01T00:00:00+00:00")


@router.get("/evidence/lanes")
def evidence_lanes_feed(engine: str = "", symbol: str = "", since: str = "", after_id: int = 0,
                        limit: int = LANES_DEFAULT_LIMIT, decision: str = "",
                        db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """Resolved lane observations — the Phase-1 tape — oldest first, paged.

    One row per (symbol, engine, closed bar), columns verbatim. "Resolved"
    means `evaluated_at` is set: a WAIT is complete at birth, a candidate when
    `lane-resolve-v1` has scored it (TP1 / SL / TIMEOUT / NO-FILL / NO_DATA).
    PENDING rows are not here — an outcome is never handed out early.

    THE ORDER IS THE RESOLUTION ORDER, not the bar order, and that is the
    point: a swing candidate born on Monday resolves on Saturday, so a reader
    paging by bar time would walk past it for ever. Rows are sorted by
    (`evaluated_at`, `id`). `since` is exclusive on `evaluated_at`; one resolve
    sweep stamps many rows with the same instant, so the cursor has two parts.
    To read on, send back `next.since` and `next.after_id` exactly as given.

    `decision` narrows to BUY, SELL, WAIT or SETUP (BUY and SELL). The outcome
    block is write-once; a row is never re-scored, so a page already read does
    not change."""
    from app.models.trading import LaneObservation as L
    from app.routers.webhooks import canonical_symbol

    engine = (engine or "").strip().lower()
    if engine and engine not in LANE_ENGINES:
        raise HTTPException(400, f"unknown engine '{engine}'; known: {', '.join(LANE_ENGINES)}")
    sym = canonical_symbol(symbol.strip()) if (symbol or "").strip() else ""
    want = (decision or "").strip().upper()
    if want not in ("", "BUY", "SELL", "WAIT", "SETUP"):
        raise HTTPException(400, "decision must be BUY, SELL, WAIT or SETUP")
    limit = max(1, min(int(limit), LANES_MAX_LIMIT))
    after_id = max(0, int(after_id))
    t0 = _parse_since(since)

    # the tape is the v1 engines' (JOB 4: v2-lane rows are read through their own columns and are never on it)
    q = db.query(L).filter(L.evaluated_at.isnot(None), L.engine.in_(LANE_ENGINES))
    if engine:
        q = q.filter(L.engine == engine)
    if sym:
        q = q.filter(L.symbol == sym)
    if want == "SETUP":
        q = q.filter(L.decision.in_(("BUY", "SELL")))
    elif want:
        q = q.filter(L.decision == want)
    if t0 is not None:
        q = q.filter(or_(L.evaluated_at > t0, and_(L.evaluated_at == t0, L.id > after_id)))
    elif after_id:
        q = q.filter(L.id > after_id)
    rows = q.order_by(L.evaluated_at.asc(), L.id.asc()).limit(limit + 1).all()
    has_more = len(rows) > limit
    rows = rows[:limit]

    out = [{c: getattr(r, c) for c in LANE_COLUMNS} for r in rows]
    last = rows[-1] if rows else None
    return wire({
        "as_of": utcnow(), "rule": "lane-resolve-v1",
        "filters": {"engine": engine or None, "symbol": sym or None, "decision": want or None,
                    "since": t0, "after_id": after_id, "limit": limit},
        "order": "evaluated_at ascending, then id — the order rows were RESOLVED in, oldest first",
        "count": len(out), "has_more": has_more,
        "next": ({"since": aware(last.evaluated_at), "after_id": last.id} if last is not None else
                 {"since": t0, "after_id": after_id}),
        "rows": out,
        "population": "desk lanes (paper) — the platform's own lane_observations, all four engines, WAITs included",
        "authority": ("PAPER LANES ARE A HYPOTHESIS GENERATOR, NEVER A GATE AUTHORITY: a lane statistic may "
                      "propose a rule change; only v7's own filled trades may justify one"),
        "notes": {
            "outcome": "WAIT (complete at birth) · TP1 / SL / TIMEOUT (filled, scored in R) · NO-FILL · NO_DATA",
            "expectancy": "every table here uses resolved FILLS only: outcome in TP1 / SL / TIMEOUT with outcome_r set",
            "context_at_birth": "bias, news, regime, spread, macro and context were written once, when the bar closed",
            "engines": "never pool engines: their horizons differ (scalp 12h → swing 120h)",
        },
        "read_only": True,
    })

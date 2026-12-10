"""🧾 EVIDENCE BOARD (v5.197) — macro and geopolitical evidence on one page, kept apart.

Shyam's approval, 2026-11-06 ("CHECKLIST = YES"): an evidence dashboard, not a trading predictor.
A SEPARATE PRESENTATION LAYER: this module only READS the builders the pages already use
(`macro_scorecard.board`, `macro_engine_snapshot.engine_context`, `news_facts.board`,
`macro_sources.series_status`, the first prints and the nowcast FAMILY) and arranges them. It stores
nothing, computes no probability, fits no model, and NOTHING THAT CAN REACH AN EXECUTOR READS IT; the
research layer records it (Iron Rule 1; tested). That sentence replaced "no engine reads it" in v5.202,
on Shyam's delegation of 2026-11-18, when the bot side's read-only research layer asked to record the
board as non-voting context through `GET /api/v1/evidence/board`. The protection is the same one: no
lane, planner, council, slot or executor imports this module — its only readers are its page and that
GET route, which imports no decider and can write nothing (`tests/test_evidence_routes_5202.py`).

THE LAWS, as they shape the page:
- EVIDENCE SEPARATION IS MANDATORY. Economic releases and geopolitical headlines are two evidence
  types. The summary word is computed from released figures ONLY (`summarize`); the geopolitical
  section cannot move it, and a headline's keyword class (BOMB, ENERGY, CONFLICT) is an inference that
  never becomes a direction: every event's market direction stays what `news_facts` says — UNKNOWN.
- The summary word is cautious: BULLISH CONTEXT / BEARISH CONTEXT only when at least three categories
  voted and they lean at least two to one; MIXED EVIDENCE when they disagree; INSUFFICIENT EVIDENCE
  when fewer than three voted or coverage is thin. It is a context for the DOLLAR from "latest vs
  previous" on validated rows, and it says so. No probability.
- Freshness Law: every number keeps its source, timestamp, freshness and authority; UNKNOWN is listed,
  never hidden; a proprietary input is UNKNOWN by name.
- The failed experiments stay closed: the PREVIEW CHECKLIST shows the named leading inputs of an
  upcoming release with their last first print, direction and vintage — facts, no "our call".
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import MacroFirstPrint, MacroObservation
from app.services.market_time import aware

log = logging.getLogger("brotherbot.evidence_board")

RULE = "evidence-board-v1"
BULLISH, BEARISH, MIXED, INSUFFICIENT = "BULLISH CONTEXT", "BEARISH CONTEXT", "MIXED EVIDENCE", "INSUFFICIENT EVIDENCE"
MIN_CATEGORIES = 3
MIN_COVERAGE_PCT = 50
LEAN = 2.0                     # two-to-one among the voting categories
PREVIEW_DAYS = 7
SCOPE = ("for the DOLLAR, from released figures vs their previous reading on validated rows only; "
         "geopolitical headlines never enter this word; not a probability, not a direction for any setup")


# ── the summary word: released figures only ───────────────────────────────────────────────────
def summarize(categories: list[dict], coverage_pct: int | None) -> dict:
    """Pure. `categories` are the scorecard's (name, verdict, n); `coverage_pct` its released share."""
    voting = [c for c in categories if (c.get("n") or 0) >= 1 and str(c.get("verdict", "")).startswith("USD ")]
    bull = sum(1 for c in voting if c["verdict"] == "USD Bullish")
    bear = sum(1 for c in voting if c["verdict"] == "USD Bearish")
    base = {"scope": SCOPE, "voting": len(voting), "bullish": bull, "bearish": bear,
            "coverage_pct": coverage_pct, "votes": [(c["name"], c["verdict"], c.get("n", 0)) for c in voting]}
    if len(voting) < MIN_CATEGORIES:
        return {**base, "word": INSUFFICIENT,
                "why": f"{len(voting)} of 5 categories carry a validated figure; {MIN_CATEGORIES} must vote"}
    if coverage_pct is not None and coverage_pct < MIN_COVERAGE_PCT:
        return {**base, "word": INSUFFICIENT,
                "why": f"coverage {coverage_pct} % of indicators released; {MIN_COVERAGE_PCT} % needed"}
    if bull >= 2 and bull >= LEAN * bear:
        return {**base, "word": BULLISH, "why": f"{bull} bullish vs {bear} bearish of {len(voting)} voting categories (≥ 2:1)"}
    if bear >= 2 and bear >= LEAN * bull:
        return {**base, "word": BEARISH, "why": f"{bear} bearish vs {bull} bullish of {len(voting)} voting categories (≥ 2:1)"}
    return {**base, "word": MIXED, "why": f"{bull} bullish vs {bear} bearish of {len(voting)} voting categories — no 2:1 lean"}


# ── the preview checklist: facts about the named inputs of an upcoming release ────────────────
def _prints(db: Session, series: str, n: int = 2) -> list[MacroFirstPrint]:
    return (db.query(MacroFirstPrint).filter(MacroFirstPrint.series == series)
              .order_by(MacroFirstPrint.period.desc()).limit(n).all())


def checklist(db: Session, label: str, now: datetime, category_rows: list[dict] | None = None) -> dict:
    """The leading inputs the frozen FAMILY names for `label`, each with its last FIRST PRINT: value,
    period, the day it was published, its age, and the direction vs the print before. No number of
    ours — the nowcast P1 verdict (2026-11-06) closed that; this is the checklist without the call."""
    from app.services.macro_nowcast import FAMILY
    from app.services.macro_sources import SERIES

    spec = FAMILY.get(label)
    inputs, unknown = [], []
    for sid, tr, lag in (spec or {}).get("leading") or []:
        ps = _prints(db, sid)
        if not ps:
            unknown.append({"input": sid, "why": "no first print stored for this series"})
            continue
        latest, prev = ps[0], (ps[1] if len(ps) > 1 else None)
        d = None if prev is None else (latest.value - prev.value)
        age = (now.date() - latest.released_on).days
        inputs.append({"input": sid, "transform": tr, "lag": lag, "value": latest.value, "period": latest.period,
                      "released_on": latest.released_on, "age_days": age,
                      "fresh": "FRESH" if age <= 45 else "AGEING",
                      "direction": "→" if d is None or abs(d) < 1e-12 else ("↑" if d > 0 else "↓"),
                      "change": d, "source": f"ALFRED first print, FRED:{sid}", "authority": "official series, first print"})
    # proprietary siblings in the same category: UNKNOWN by name, never substituted
    for r in category_rows or []:
        sp = SERIES.get(r.get("label", ""), {})
        if sp.get("fred") is None and r.get("label") != label:
            unknown.append({"input": r.get("label"), "why": sp.get("why", "no official series")})
    return {"label": label, "in_family": spec is not None, "inputs": inputs, "unknown": unknown,
            "note": ("facts only — the inputs the frozen family names, as first published; no call is made "
                     "(macro-nowcast P1, 2026-11-06: no row earned one)")}


def upcoming(db: Session, scorecard: dict, now: datetime, days: int = PREVIEW_DAYS) -> list[dict]:
    """Scorecard rows whose next release is inside `days`, newest first, each with its checklist and the
    consensus bar in words (consensus vs previous, which the scorecard already computes)."""
    out = []
    until = now + timedelta(days=days)
    for cat in scorecard.get("categories", []):
        for r in cat.get("rows", []):
            nxt = r.get("next_at")
            if nxt and now <= aware(nxt) <= until:
                out.append({"label": r["label"], "category": cat["name"], "at": aware(nxt),
                            "in_h": round((aware(nxt) - now).total_seconds() / 3600, 1),
                            # v5.272 — the UPCOMING release's own pair. The row's `expected` and
                            # `previous` belong to the release already printed; a row from before
                            # that release (no `next_*` keys) falls back to them, as it always did.
                            "consensus": r["next_expected"] if "next_expected" in r else r.get("expected"),
                            "previous": r["next_previous"] if "next_previous" in r else r.get("previous"),
                            "consensus_implies": (r["next_implies"] if "next_implies" in r
                                                  else r.get("expected_implies", "UNKNOWN")),
                            "checklist": checklist(db, r["label"], now, cat.get("rows"))})
    return sorted(out, key=lambda x: x["at"])


# ── conflicts and unknowns: listed, never resolved ────────────────────────────────────────────
def conflicts(scorecard: dict, engine: dict) -> list[dict]:
    out = []
    verdicts = [(c["name"], c["verdict"]) for c in scorecard.get("categories", []) if str(c.get("verdict", "")).startswith("USD ")]
    kinds = {v for _, v in verdicts if v in ("USD Bullish", "USD Bearish")}
    if len(kinds) == 2:
        out.append({"kind": "categories disagree", "what": " · ".join(f"{n}: {v}" for n, v in verdicts)})
    for cat in scorecard.get("categories", []):
        for r in cat.get("rows", []):
            if r.get("released") and r.get("validated") and r.get("vs_previous") != r.get("vs_expected") \
                    and "UNKNOWN" not in (r.get("vs_previous"), r.get("vs_expected")):
                out.append({"kind": "print vs previous ≠ print vs consensus",
                            "what": f"{r['label']}: vs previous {r['vs_previous']}, vs consensus {r['vs_expected']}"})
    for asset, a in (engine.get("assets") or {}).items():
        if isinstance(a, dict) and a.get("conflicts"):
            out.append({"kind": f"engine components pull against each other ({asset})",
                        "what": str(a.get("conflicts"))[:200] + " · weights are defaults, not validated"})
    return out


def unknowns(scorecard: dict, series: dict, news: dict, preview: list[dict]) -> list[dict]:
    out = []
    for cat in scorecard.get("categories", []):
        for r in cat.get("rows", []):
            if not r.get("released") or not r.get("validated"):
                out.append({"area": "economic", "what": f"{r['label']}: {r.get('state', 'UNKNOWN')}" + (f" — {r['why']}" if r.get("why") else "")})
            elif r.get("superseded"):
                # v5.272 — a figure is on the row, and it is the release BEFORE the newest one
                at = r.get("newer_release_at")
                out.append({"area": "economic", "what": (
                    f"{r['label']}: the {aware(at):%d %b %H:%M} UTC release has no figure yet — the row shows the "
                    f"release before it, not counted" + (f" — {r['newer_release_why']}" if r.get("newer_release_why") else ""))})
    # `series_status` returns {"rows": [...]} — one row per official series with five statuses
    for st in (series or {}).get("rows", []) if isinstance(series, dict) else []:
        bad = []
        if st.get("source") != "REACHABLE":
            bad.append(f"source {st.get('source')}")
        if st.get("retrieval") != "OK":
            bad.append(f"retrieval {st.get('retrieval')}")
        if st.get("observation") != "FRESH":
            bad.append(f"observation {st.get('observation')}" + (f" ({st.get('obs_age_d')} d)" if st.get("obs_age_d") is not None else ""))
        if not st.get("valid", True):
            bad.append(f"validity {st.get('validity')}")
        if bad:
            out.append({"area": "sources", "what": f"{st.get('label')} (FRED:{st.get('series')}): " + " · ".join(bad)})
    if isinstance(series, dict) and series.get("_fault"):
        out.append({"area": "sources", "what": f"series status UNAVAILABLE — {series['_fault'].get('why', '')}"})
    for u in preview:
        for x in u["checklist"]["unknown"]:
            out.append({"area": "preview inputs", "what": f"{u['label']} ← {x['input']}: UNKNOWN — {x['why']}"})
    out.append({"area": "geopolitical", "what": (f"market direction UNKNOWN on every event ({news.get('counts', {}).get('events', 0)} events): "
                                                 "no validated out-of-sample convention links an event type to a direction")})
    return out


# ── the panel ─────────────────────────────────────────────────────────────────────────────────
def panel(db: Session, now: datetime | None = None) -> dict:
    now = aware(now) if now else datetime.now(timezone.utc)
    from app.services.macro_engine_snapshot import engine_context
    from app.services.macro_scorecard import board as scorecard_board
    from app.services.macro_sources import series_status
    from app.services.news_facts import board as news_board

    sc = scorecard_board(db, now)
    try:
        eng = engine_context(db)
    except Exception as exc:       # the page must render without the engine: UNKNOWN, said
        eng = {"snap_ready": False, "snap_error": str(exc)[:160]}
    try:
        series = series_status(db, now)
    except Exception as exc:
        series = {"_fault": {"state": "UNAVAILABLE", "why": str(exc)[:120]}}
    news = news_board(db, "", now)
    prev = upcoming(db, sc, now)
    revisions = db.query(MacroObservation).filter(MacroObservation.revision_of.isnot(None)).count()
    prints = db.query(MacroFirstPrint.series).distinct().count()
    summary = summarize(sc.get("categories", []), (sc.get("coverage") or {}).get("released_pct"))
    # v5.273 — the quick view (six boxes + before-the-next-release card). Appended key; the page and
    # the feed must still answer if it faults, and the fault is said rather than drawn as an empty card.
    try:
        from app.services.market_intel import intel as market_intel

        quick = market_intel(db, sc, news, now)
    except Exception as exc:
        log.exception("evidence board: quick view failed")
        quick = {"rule": "market-intel-v1", "as_of": now, "boxes": [], "briefing": None, "stress": None,
                 "fault": f"quick view unavailable ({type(exc).__name__}: {str(exc)[:120]})"}
    return {"rule": RULE, "as_of": now, "summary": summary, "intel": quick,
            "scorecard": sc, "engine": eng, "series": series,
            "news": news, "upcoming": prev, "conflicts": conflicts(sc, eng),
            "unknowns": unknowns(sc, series if isinstance(series, dict) else {}, news, prev),
            "quality": {"revisions_seen": revisions, "first_print_series": prints,
                        "feed_actuals": sc.get("feed_actuals"), "fred": sc.get("fred")},
            "separation": ("economic releases and geopolitical headlines are two evidence types; the summary word "
                           "is computed from released figures only, and a headline's keyword class is an inference, "
                           "never a direction"),
            "authority": ("display and read-only; nothing that can reach an executor reads this page — the research "
                          "layer records it as non-voting context; it gates nothing, routes nothing, places nothing; "
                          "the validated Trade Desk production plan remains the only executable decision")}

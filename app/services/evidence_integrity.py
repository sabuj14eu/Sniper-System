"""🔬 Evidence integrity — the 12-item transparency order (v4.52).

Scope, fixed by the order that created this file: EVIDENCE TRANSPARENCY,
NOT STRATEGY. Nothing in here proposes, imposes or moves a trading gate;
every function is a read model over stored rows, and the page that renders
them says "evidence only" in as many words. The >3 ATR negative expectancy
stays an OBSERVATION until clean, correctly-timestamped, independently
resolved evidence justifies more.

Three jobs live here:

1. CONTAMINATION COUNT (order item 1) — the timestamp incident
   (2026-08-20 23:50 UTC → the rebuild) put wrong-stamped candles under
   GOLD/SILVER/BTC/ETH. Every lane observation BORN in that window on
   those symbols computed its `entry_dist_atr` (and its levels) from
   candles that may have been an hour wrong. This counts them per
   distance bucket AND per trend-split, because the load-bearing figure
   is `>3 ATR WITH-TREND`, not the pooled bucket. If the with-trend cell
   drops below the Evidence-Law floor once contaminated rows are set
   aside, the verdict is CANNOT SEPARATE — never a re-derivation from
   the survivors (a filtered sample is a different experiment).

2. EXPECTANCY FUNNEL (order item 2) — candidates / filled / no-fill /
   resolved / pending are separated explicitly and the denominator is
   stated as a formula string on the page, so a no-fill candidate can
   never silently sit inside a filled-trade expectancy.

3. CONSISTENCY (order items 3 + 11) — every stored distance must
   reproduce from its own row: |entry − reference_price| / ATR, both
   factors from the SAME snapshot. `distance_consistency` recomputes
   every row and reports mismatches loudly; `round_snapshot_proof`
   verifies that the three lanes of every recorded round reference one
   immutable snapshot fingerprint.
"""
from __future__ import annotations

from app.services.lane_words import V2_LANE_ENGINES      # JOB 4: v1 readers never read v2-lane rows

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.trading import LaneObservation
from app.services.read_cache import ttl_cache
from app.services.desk import DIST_BUCKETS, SPLIT_FLOOR, _alignment
from app.services.stats import sample_verdict

# ---------------------------------------------------------------- item 2

# The exact denominator, stated once and rendered verbatim on the page.
# TP1 / SL / TIMEOUT are the only outcomes that carry a scored R:
# TP1 = +reward R, SL = −1 R, TIMEOUT = mark-to-market R at horizon end.
# NO-FILL, PENDING, NO_DATA and INVALIDATED rows carry no R and are in
# neither the numerator nor the denominator.
EXPECTANCY_FORMULA = (
    "Expectancy R = Σ outcome_r over RESOLVED FILLED trades ÷ count of "
    "RESOLVED FILLED trades — where RESOLVED FILLED means outcome in "
    "(TP1, SL, TIMEOUT) with a scored R. NO-FILL candidates, PENDING "
    "(censored) rows, NO_DATA and INVALIDATED are excluded from both the "
    "numerator and the denominator."
)

# Order item 6 — sample-strength display labels. INFORMATIONAL ONLY:
# nothing reads these to gate, rank or decide, and the Evidence-Law
# verdicts (INSUFFICIENT DATA / LOW SAMPLE / MODERATE SAMPLE) keep their
# own thresholds unchanged beside them.
def sample_strength(n: int) -> str:
    if n < 50:
        return "SMALL SAMPLE"
    if n < 200:
        return "DEVELOPING SAMPLE"
    return "MEASURED SAMPLE"


FILLED_OUTCOMES = ("TP1", "SL", "TIMEOUT")


def _cols(*names: str) -> list:
    """5.262 — A SECTION ASKS FOR THE COLUMNS IT READS, NEVER FOR THE ROW.

    Every section below used to run `db.query(LaneObservation)….all()`: one full ORM object per lab row, with its
    `context`, `macro` and `wait_reasons` JSON parsed and held, to read three to nine scalars from it. Measured at
    12.1 MB per 1,000 rows; with 191,375 lab rows on the box that was the sweeper's 2.2-2.5 GB against a 3 GB cap,
    and ten restarts (8 Dec 2026). The same query over plain columns returns light rows that answer the SAME names
    (`r.outcome`, `r.entry_dist_atr`, …), so no line of arithmetic below changed and no number moved —
    `tests/test_evidence_lab_memory_5262.py` holds the output of the old code and compares.

    The WHERE clauses are untouched and no ORDER BY was added, so the database is asked for the same rows in the same
    way: old query and new get the identical plan. (The ORDER of the rows was never promised and still is not: on a
    table this size Postgres starts an unfiltered scan wherever the last one stopped, and runs the far-bucket query
    on parallel workers. Every count and every rounded figure came out the same either way at 191,250 rows; what
    moves with it is the listing order of `distance_consistency`'s mismatches. With the scan order pinned, old code
    and new returned byte-identical output.)

    A section that needs another column adds its NAME to its own list; one that needs `context` must stream it
    (`yield_per`) and is named in that test's MAY_READ_CONTEXT — today none does.
    """
    return [getattr(LaneObservation, n) for n in names]


def _read_model(fn):
    """RENDER THE REASON, NEVER THE ABSENCE (standing rule, 2026-08-20):
    a read model may not raise — a page section that can fail must render
    FAULT with its reason, never vanish and never take the page down."""
    from functools import wraps

    @wraps(fn)
    def guarded(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:            # named fault state, never a 500
            return {"state": "FAULT", "fault": f"{fn.__name__} failed",
                    "error": str(exc)[:300]}
    return guarded


def _bucket_label(dist: float) -> str | None:
    for lo, hi, label in DIST_BUCKETS:
        if lo <= dist < hi:
            return label
    return None


@_read_model
@ttl_cache(60)
def distance_funnel(db: Session, engine: str | None = None) -> dict:
    """Order item 2 — the full per-bucket funnel with the denominator
    stated. Unlike `desk.fill_rate_by_distance` (kept unchanged for its
    callers), this includes PENDING rows so censoring is visible instead
    of silently absent."""
    q = (db.query(*_cols("symbol", "created_at", "entry_dist_atr", "outcome", "outcome_r"))
         .filter(LaneObservation.engine.notin_(V2_LANE_ENGINES))
         .filter(LaneObservation.decision != "WAIT",
                 LaneObservation.entry_dist_atr.isnot(None)))
    if engine:
        q = q.filter(LaneObservation.engine == engine)
    rows = q.all()
    buckets = []
    for lo, hi, label in DIST_BUCKETS:
        got = [r for r in rows if lo <= r.entry_dist_atr < hi]
        filled = [r for r in got if r.outcome in FILLED_OUTCOMES]
        resolved = [r for r in filled if r.outcome_r is not None]
        rs = [r.outcome_r for r in resolved]
        no_fill = sum(1 for r in got if r.outcome == "NO-FILL")
        decided = len(filled) + no_fill        # rows whose fill question closed
        buckets.append({
            "label": label,
            "candidates": len(got),
            "filled": len(filled),
            "no_fill": no_fill,
            "resolved": len(resolved),
            "pending": sum(1 for r in got if r.outcome == "PENDING"),
            "no_data": sum(1 for r in got if r.outcome == "NO_DATA"),
            "invalidated": sum(1 for r in got if r.outcome == "INVALIDATED"),
            "wins": sum(1 for r in rs if r > 0),
            "losses": sum(1 for r in rs if r < 0),
            "flat": sum(1 for r in rs if r == 0),
            "fill_pct": round(len(filled) / decided * 100, 1) if decided else None,
            "expectancy_r": round(sum(rs) / len(rs), 3) if rs else None,
            "strength": sample_strength(len(resolved)),
            # v4.56 — contamination status OF THE EXPECTANCY POPULATION
            # (resolved filled), counted per bucket. The contamination
            # table counts candidates; this counts the rows the R figure
            # actually divides over. Counted, never repaired.
            "resolved_contaminated": sum(1 for r in resolved
                                         if is_contaminated(r)),
        })
    return {"buckets": buckets, "formula": EXPECTANCY_FORMULA,
            "engine": engine or "all engines",
            "note": ("fill rate uses DECIDED rows only (filled + no-fill); "
                     "PENDING rows are censored, counted, and in no rate")}


# ---------------------------------------------------------------- item 1

# THE TIMESTAMP INCIDENT window. The reporter began pushing wrong-stamped
# bars at 2026-08-20 23:50 UTC; the wipe+rebuild's final backfill landed
# 2026-08-21 21:45 UTC (399,404 candles). A lane observation BORN inside
# that window on an affected symbol computed its levels and its
# entry_dist_atr from candles that may have carried the bad hour — its
# stored distance cannot be trusted and cannot be recomputed (the candles
# it read no longer exist in that form).
CONTAMINATION_START = datetime(2026, 8, 20, 23, 50, tzinfo=timezone.utc)
CONTAMINATION_END = datetime(2026, 8, 21, 21, 45, tzinfo=timezone.utc)
# Canonical names plus raw broker names, defensively — ingest
# canonicalizes, but a count that silently missed a raw-named row would
# understate contamination, which is the one direction this must not err.
CONTAMINATED_SYMBOLS = {"GOLD", "XAUUSD", "SILVER", "XAGUSD",
                        "BTC", "BTCUSD", "ETH", "ETHUSD"}

SPLITS = ("ALL", "BUY", "SELL", "WITH-TREND", "AGAINST-BIAS", "UNKNOWN")


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def is_contaminated(obs: LaneObservation) -> bool:
    if obs.symbol not in CONTAMINATED_SYMBOLS or obs.created_at is None:
        return False
    return CONTAMINATION_START <= _aware(obs.created_at) <= CONTAMINATION_END


@_read_model
@ttl_cache(60)
def contamination_report(db: Session, engine: str | None = None) -> dict:
    """Order item 1 — contaminated observations per bucket AND per
    trend-split, counted before anything else is concluded.

    Counts only. This deliberately does NOT re-derive expectancy from the
    clean survivors: filtering the sample after seeing the pooled result
    is a different experiment, and the honest verdict when the deciding
    cell thins below the Evidence-Law floor is CANNOT SEPARATE."""
    q = (db.query(*_cols("symbol", "created_at", "evaluated_at", "decision", "bias", "entry_dist_atr"))
         .filter(LaneObservation.engine.notin_(V2_LANE_ENGINES))
         .filter(LaneObservation.decision != "WAIT",
                 LaneObservation.entry_dist_atr.isnot(None)))
    if engine:
        q = q.filter(LaneObservation.engine == engine)
    rows = q.all()

    def splits_of(r: LaneObservation) -> tuple[str, ...]:
        return ("ALL", r.decision, _alignment(r.decision, r.bias))

    table = []
    for lo, hi, label in DIST_BUCKETS:
        got = [r for r in rows if lo <= r.entry_dist_atr < hi]
        cells = {}
        for split in SPLITS:
            sub = [r for r in got if split in splits_of(r)]
            dirty = sum(1 for r in sub if is_contaminated(r))
            cells[split] = {"total": len(sub), "contaminated": dirty,
                            "clean": len(sub) - dirty}
        table.append({"bucket": label, "cells": cells})

    # The load-bearing cell: >3 ATR WITH-TREND (−0.643R, n=368 is the
    # figure that would retire a Pine rule — the pooled 827 is not).
    far = next((b for b in table if b["bucket"] == ">3 ATR"), None)
    wt = far["cells"]["WITH-TREND"] if far else {"total": 0,
                                                "contaminated": 0, "clean": 0}
    if wt["total"] == 0:
        verdict = "NO DATA"
        note = "no resolved with-trend candidates beyond 3 ATR are stored here"
    elif wt["clean"] < SPLIT_FLOOR:
        verdict = "CANNOT SEPARATE"
        note = (f"only {wt['clean']} CLEAN with-trend observations beyond "
                f"3 ATR (need {SPLIT_FLOOR}). The −0.643R finding cannot be "
                f"separated from the timestamp incident, and no verdict is "
                f"re-derived from the survivors — a filtered sample is a "
                f"different experiment.")
    else:
        verdict = "CLEAN SAMPLE SUFFICIENT"
        note = (f"{wt['clean']} of {wt['total']} with-trend observations "
                f"beyond 3 ATR were born outside the incident window on "
                f"unaffected data. The finding may be re-examined on clean "
                f"rows — by a human, deliberately; this page still imposes "
                f"nothing.")

    # Secondary axis, reported so it is not forgotten: rows whose OUTCOME
    # was scored while the window's candles were dirty. The order asked
    # for birth contamination; resolution contamination is counted here
    # once rather than silently ignored.
    resolved_dirty = sum(
        1 for r in rows
        if r.symbol in CONTAMINATED_SYMBOLS and r.evaluated_at is not None
        and CONTAMINATION_START <= _aware(r.evaluated_at) <= CONTAMINATION_END)

    dirty_total = sum(1 for r in rows if is_contaminated(r))
    return {"window": {"start": CONTAMINATION_START.isoformat(),
                       "end": CONTAMINATION_END.isoformat()},
            "symbols": sorted(CONTAMINATED_SYMBOLS),
            "table": table, "splits": list(SPLITS),
            "contaminated_total": dirty_total, "total": len(rows),
            "resolved_in_window": resolved_dirty,
            "load_bearing_cell": {"bucket": ">3 ATR", "split": "WITH-TREND",
                                  **wt},
            "split_floor": SPLIT_FLOOR,
            "verdict": verdict, "note": note, "engine": engine or "all engines"}


# ----------------------------------------------------------- items 3 + 11

# |entry − reference| is computed BEFORE px rounding while the stored
# entry/last_close are rounded for display, and the stored distance is
# rounded to 2 dp — so exact equality is not the test. 0.05 ATR absorbs
# both roundings while still catching what the check exists to catch: a
# numerator from one snapshot divided by an ATR from another.
DIST_TOLERANCE_ATR = 0.05


def recompute_distance(entry: float | None, reference: float | None,
                       atr_value: float | None) -> float | None:
    """The displayed formula, as one reusable function:
    |entry − reference_price| / ATR(timeframe) = distance_ATR."""
    if entry is None or reference is None or not atr_value:
        return None
    return round(abs(entry - reference) / atr_value, 2)


@_read_model
@ttl_cache(60)
def distance_consistency(db: Session, engine: str | None = None) -> dict:
    """Order item 11 — recompute every stored distance from its own row
    and report every row where the arithmetic does not reproduce. The
    page renders this loudly: a table with mismatches in it is showing
    contradictory numbers and must say so, not average over it."""
    q = (db.query(*_cols("id", "symbol", "engine", "tf", "bar_ts", "entry", "last_close", "atr", "entry_dist_atr"))
         .filter(LaneObservation.engine.notin_(V2_LANE_ENGINES))
         .filter(LaneObservation.decision != "WAIT",
                 LaneObservation.entry_dist_atr.isnot(None)))
    if engine:
        q = q.filter(LaneObservation.engine == engine)
    rows = q.all()
    checked = unverifiable = within_rounding = 0
    mismatches = []
    for r in rows:
        expect = recompute_distance(r.entry, r.last_close, r.atr)
        if expect is None:
            unverifiable += 1        # counted, never hidden inside "ok"
            continue
        checked += 1
        delta = abs(expect - r.entry_dist_atr)
        # v4.61 — THE TOLERANCE MUST KNOW THE SYMBOL'S TICK. The stored
        # entry and reference are px-rounded; the fixed ±0.05 ATR was
        # blind to that, and on a symbol whose ATR is only a few ticks
        # (DXY: tick 0.01, ATR ≈ 0.03) one tick of rounding is ~0.3 ATR
        # — six times the tolerance. That flagged 17 DXY rows whose
        # candle feed the bot side proved clean (single source, no
        # twins): the CHECK's arithmetic was wrong, not the data. A row
        # within one tick of stored-price rounding is counted separately
        # and named, never listed as a contradiction; a row beyond even
        # the rounding bound still fails loudly.
        from app.services.precision import px_decimals
        tick = 10.0 ** -px_decimals(r.symbol, r.entry)
        row_tol = max(DIST_TOLERANCE_ATR, tick / r.atr if r.atr else 0)
        if delta > row_tol:
            mismatches.append({
                "id": r.id, "symbol": r.symbol, "engine": r.engine,
                "tf": r.tf, "bar_ts": _aware(r.bar_ts).isoformat(),
                "stored": r.entry_dist_atr, "recomputed": expect,
                "entry": r.entry, "reference": r.last_close, "atr": r.atr,
                "tolerance_atr": round(row_tol, 3)})
        elif delta > DIST_TOLERANCE_ATR:
            within_rounding += 1
    return {"checked": checked, "unverifiable": unverifiable,
            "mismatches": mismatches, "ok": not mismatches,
            "within_rounding": within_rounding,
            "tolerance_atr": DIST_TOLERANCE_ATR,
            "tolerance_note": ("per-row tolerance is max(±0.05 ATR, one "
                               "price tick ÷ ATR) — stored prices are "
                               "px-rounded, and on a low-ATR symbol one "
                               "tick of rounding exceeds 0.05 ATR"),
            "formula": "|entry − reference_price| / ATR(timeframe) = distance_ATR",
            "engine": engine or "all engines"}


# ---------------------------------------------------------------- item 8

def round_snapshot_proof(records: list) -> dict:
    """Order item 8 — prove, per recorded round, that Pine, the Bot and
    the AI referenced ONE immutable snapshot.

    The chain, all from write-once stored JSON:
      pine  = bot_call.snapshot_fingerprint   (the production plan's ds)
      bot   = auto_call.snapshot_fingerprint  (the autonomous lane's ds)
      ai    = context.snapshot_fingerprint    (the blind projection's ds,
              recorded from v4.52) — and ai_call.context_fingerprint must
              equal the record's context_fingerprint, proving the AI
              answered THIS context and not a later one.
    A round from before v4.52 has no context.snapshot_fingerprint; it is
    labelled NOT RECORDED for the AI leg rather than assumed to match —
    history is reported, never repaired."""
    out = []
    for r in records:
        pine_fp = (r.bot_call or {}).get("snapshot_fingerprint")
        bot_fp = (r.auto_call or {}).get("snapshot_fingerprint")
        ctx_fp = (r.context or {}).get("snapshot_fingerprint")
        ai_ctx = (r.ai_call or {}).get("context_fingerprint")
        ai_answered_this_ctx = (ai_ctx is None or
                                ai_ctx == r.context_fingerprint)
        legs = [fp for fp in (pine_fp, bot_fp, ctx_fp) if fp]
        if not legs:
            verdict, note = "NOT RECORDED", "round predates snapshot stamping"
        elif len(set(legs)) > 1 or not ai_answered_this_ctx:
            verdict = "MISMATCH"
            note = (f"pine={pine_fp} bot={bot_fp} ai_ctx={ctx_fp} — the "
                    f"lanes of this round did NOT share one snapshot")
        elif ctx_fp is None:
            verdict = "MATCH (2 of 3 recorded)"
            note = ("pine and bot share one snapshot; the AI context's "
                    "snapshot id was not recorded before v4.52")
        else:
            verdict, note = "MATCH", "all three lanes reference one snapshot"
        out.append({"id": r.id, "symbol": r.symbol,
                    "round_snapshot_id": legs[0] if legs else None,
                    "pine": pine_fp, "bot": bot_fp, "ai_context": ctx_fp,
                    "ai_answered_recorded_context": ai_answered_this_ctx,
                    "verdict": verdict, "note": note})
    mismatched = [p for p in out if p["verdict"] == "MISMATCH"]
    return {"rounds": out, "ok": not mismatched,
            "mismatches": len(mismatched), "n": len(out)}


# ------------------------------------------------- v4.56 — the final audit

# One vocabulary, stated once and rendered beside the tables, because the
# contamination table and the expectancy figures COUNT DIFFERENT THINGS
# and that difference was (rightly) challenged: 612 observations vs an
# n=418 expectancy are not a contradiction — they are two populations,
# and the page must say which is which.
POPULATIONS = [
    {"name": "OBSERVATION",
     "definition": "one lane verdict recorded at one closed bar — WAITs "
                   "included, so the dataset has no survivorship bias.",
     "used_by": "Phase-1 coverage counts"},
    {"name": "CANDIDATE",
     "definition": "an observation whose verdict was BUY or SELL with a "
                   "stored entry_dist_atr — a limit was actually proposed. "
                   "WAITs are excluded.",
     "used_by": "contamination table (total/contaminated/clean) and the "
                "funnel's 'candidates' column"},
    {"name": "FILLED",
     "definition": "a candidate whose entry traded within its horizon "
                   "(outcome TP1, SL or TIMEOUT). NO-FILL, INVALIDATED, "
                   "NO_DATA and PENDING are candidates that never became "
                   "trades.",
     "used_by": "the funnel's 'filled' column and the fill rate"},
    {"name": "RESOLVED FILLED",
     "definition": "a filled candidate with a scored R. THE ONLY "
                   "POPULATION ANY EXPECTANCY USES: Expectancy R = "
                   "Σ outcome_r ÷ count, over these rows alone.",
     "used_by": "every R figure on this page — funnel, confounder cells, "
                "and the per-engine / per-symbol cuts below"},
]

POPULATIONS_NOTE = (
    "Why the totals differ: the contamination table counts CANDIDATES; "
    "every −R figure counts RESOLVED FILLED trades. A candidate that "
    "never filled, is still pending, or was invalidated appears in the "
    "first population and not the second. Same market, two denominators, "
    "each printed where it is used.")

_FAR_LO = 3.0  # the >3 ATR bucket's lower bound, from DIST_BUCKETS


def _far_rows(db: Session, engine: str | None = None):
    q = (db.query(*_cols("id", "symbol", "engine", "created_at", "decision", "bias", "entry_dist_atr", "outcome", "outcome_r"))
         .filter(LaneObservation.engine.notin_(V2_LANE_ENGINES))
         .filter(LaneObservation.decision != "WAIT",
                 LaneObservation.entry_dist_atr.isnot(None),
                 LaneObservation.entry_dist_atr >= _FAR_LO))
    if engine:
        q = q.filter(LaneObservation.engine == engine)
    return q.all()


def _far_cell(sub: list) -> dict:
    """The full arithmetic for one cut of the >3 ATR bucket. Counts and
    one division, shown rather than summarized. Contamination is COUNTED
    on the resolved population — no clean-row expectancy is derived here
    or anywhere (a sample filtered after seeing the pooled result is a
    different experiment)."""
    res = [r for r in sub
           if r.outcome in FILLED_OUTCOMES and r.outcome_r is not None]
    rs = [r.outcome_r for r in res]
    dirty = sum(1 for r in res if is_contaminated(r))
    return {
        "candidates": len(sub),
        "resolved": len(res),
        "tp1": sum(1 for r in res if r.outcome == "TP1"),
        "sl": sum(1 for r in res if r.outcome == "SL"),
        "timeout": sum(1 for r in res if r.outcome == "TIMEOUT"),
        "wins": sum(1 for x in rs if x > 0),
        "losses": sum(1 for x in rs if x < 0),
        "flat": sum(1 for x in rs if x == 0),
        "sum_r": round(sum(rs), 3) if rs else None,
        "expectancy_r": round(sum(rs) / len(rs), 3) if rs else None,
        "contaminated": dirty,
        "clean": len(res) - dirty,
        "verdict": sample_verdict(len(res)),
        "strength": sample_strength(len(res)),
    }


@_read_model
@ttl_cache(60)
def far_bucket_arithmetic(db: Session, engine: str | None = None) -> dict:
    """Audit item 5/7 — the exact resolved-filled calculation behind every
    >3 ATR figure, per split, with the contamination status OF THAT
    population. ΣR and the division are printed so the reader can redo
    the arithmetic from the page."""
    rows = _far_rows(db, engine)

    def of_split(split: str) -> list:
        if split == "ALL":
            return rows
        if split in ("BUY", "SELL"):
            return [r for r in rows if r.decision == split]
        return [r for r in rows if _alignment(r.decision, r.bias) == split]

    cells = {s: _far_cell(of_split(s))
             for s in ("ALL", "BUY", "SELL", "WITH-TREND", "AGAINST-BIAS")}
    return {"bucket": ">3 ATR", "formula": EXPECTANCY_FORMULA,
            "cells": cells, "engine": engine or "all engines",
            "note": ("contamination is counted on the resolved population; "
                     "no expectancy is re-derived from clean survivors — "
                     "evidence only, no threshold imposed")}


@_read_model
@ttl_cache(60)
def far_bucket_cuts(db: Session) -> dict:
    """Audit item 6 — does the >3 ATR result survive by ENGINE and by
    SYMBOL? Each cell carries its own n, verdict and contamination count;
    a cell under the Evidence-Law floor is labelled, never read as a
    finding — splitting a sample is how a thin sample becomes an
    invisible one."""
    rows = _far_rows(db)

    def group(key):
        keys = sorted({key(r) for r in rows})
        out = []
        for k in keys:
            sub = [r for r in rows if key(r) == k]
            out.append({"key": k, **_far_cell(sub)})
        out.sort(key=lambda c: -(c["resolved"] or 0))
        return out

    return {"bucket": ">3 ATR",
            "by_engine": group(lambda r: r.engine),
            "by_symbol": group(lambda r: r.symbol),
            "split_floor": SPLIT_FLOOR,
            "note": ("evidence only — cells under the floor say so and "
                     "decide nothing; no planner reads this")}


NEWS_STATES = ("low", "medium", "high", "UNKNOWN")


@_read_model
@ttl_cache(60)
def news_cut(db: Session) -> dict:
    """v4.57 — news-state at birth as a cut on the distance/expectancy
    table, exactly like the with-trend split. Answers "should news-time
    trading be unblocked" with data instead of feeling — and the grades
    lesson (ANTI-predictive) says the answer may surprise, which is
    precisely why it is measured before anyone touches the news gate.
    Missing news state is UNKNOWN, never assumed low (Freshness Law)."""
    q = (db.query(*_cols("symbol", "created_at", "news", "entry_dist_atr", "outcome", "outcome_r"))
         .filter(LaneObservation.engine.notin_(V2_LANE_ENGINES))
         .filter(LaneObservation.decision != "WAIT",
                 LaneObservation.entry_dist_atr.isnot(None)))
    rows = q.all()

    def news_of(r: LaneObservation) -> str:
        s = (r.news or "").strip().lower()
        return s if s in ("low", "medium", "high") else "UNKNOWN"

    table = []
    for lo, hi, label in DIST_BUCKETS:
        got = [r for r in rows if lo <= r.entry_dist_atr < hi]
        table.append({"bucket": label,
                      "cells": {ns: _far_cell([r for r in got
                                               if news_of(r) == ns])
                                for ns in NEWS_STATES}})
    return {"table": table, "states": list(NEWS_STATES),
            "formula": EXPECTANCY_FORMULA, "split_floor": SPLIT_FLOOR,
            "note": ("evidence only — the news gate is a live risk rule "
                     "and moves only on a human decision after BOTH "
                     "populations are cut this way; cells under the floor "
                     "decide nothing")}


@_read_model
@ttl_cache(60)
def mfe_mae_report(db: Session, engine: str | None = None) -> dict:
    """v4.66 — the MEASUREMENT SEED for adaptive trade management
    (Shyam's §11: 'do not assume management works — measure it').

    Every resolved lane row already stores its maximum favourable and
    adverse excursion (MAE/MFE, recorded at resolution from closed bars
    only — no future information). This counts the two populations any
    management rule would touch:

      · DIED WITH PROFIT ON THE TABLE — SL rows whose MFE reached ≥1R
        first: the rows a breakeven rule would have intercepted.
      · SURVIVED DEEP DRAWDOWN — TP1 rows whose MAE went ≤ −0.5R: the
        rows a tighter stop would have killed.

    COUNTS ONLY. No counterfactual expectancy is derived here: replaying
    a management rule against stored bars is the BACKTEST HARNESS'S job
    (bot-side, stage 6, one organ per week) — a managed-vs-unmanaged
    expectancy computed casually is hindsight wearing a lab coat."""
    q = (db.query(*_cols("outcome", "mae_r", "mfe_r"))
         .filter(LaneObservation.engine.notin_(V2_LANE_ENGINES))
         .filter(LaneObservation.outcome.in_(FILLED_OUTCOMES),
                 LaneObservation.outcome_r.isnot(None)))
    if engine:
        q = q.filter(LaneObservation.engine == engine)
    rows = q.all()
    by_outcome = {}
    for oc in FILLED_OUTCOMES:
        sub = [r for r in rows if r.outcome == oc]
        with_exc = [r for r in sub
                    if r.mae_r is not None and r.mfe_r is not None]
        by_outcome[oc] = {
            "n": len(sub), "with_excursions": len(with_exc),
            "avg_mae_r": round(sum(r.mae_r for r in with_exc)
                               / len(with_exc), 3) if with_exc else None,
            "avg_mfe_r": round(sum(r.mfe_r for r in with_exc)
                               / len(with_exc), 3) if with_exc else None,
        }
    sl_rows = [r for r in rows if r.outcome == "SL"
               and r.mfe_r is not None]
    tp_rows = [r for r in rows if r.outcome == "TP1"
               and r.mae_r is not None]
    return {
        "rule": "mgmt-evidence-v1", "by_outcome": by_outcome,
        "died_with_profit": sum(1 for r in sl_rows if r.mfe_r >= 1.0),
        "died_with_profit_of": len(sl_rows),
        "survived_drawdown": sum(1 for r in tp_rows if r.mae_r <= -0.5),
        "survived_drawdown_of": len(tp_rows),
        "engine": engine or "all engines",
        "note": ("counts only — the raw material for any management rule. "
                 "Whether a breakeven/trail rule ADDS expectancy is a "
                 "harness question (managed vs entry-only, same rows, "
                 "no hindsight), never a casual division here."),
    }


# ------------------------------------------------- v4.69 birth provenance

# A row's LAG is created_at − bar_ts: how long after the bar it describes
# the row was actually written. A live-born row is written within a bar
# or two of its own close. A row written 35 hours after its bar was
# REPLAYED — the engine re-judged an old bar with today's code and, worse,
# with TODAY's context (bias, news and spread are read at write time, not
# reconstructed as of the bar). That is a different population wearing the
# same table, and it must never be silently pooled with live rows.
BIRTH_BUCKETS = (("LIVE", 0, 90),            # within ~6 x 15m bars
                 ("LATE", 90, 24 * 60),      # same day, but not at the bar
                 ("REPLAYED", 24 * 60, None))


@_read_model
@ttl_cache(60)
def birth_provenance(db: Session, engine: str | None = None) -> dict:
    """v4.69 — WAS THIS ROW BORN LIVE, OR REPLAYED LATER?

    Caught by Shyam's own two screenshots: 5,954 observations appeared in
    23 minutes of wall clock (auto-v1 alone gained 35.7 hours of 15m bars
    per symbol), and in the same window the >3 ATR verdict flipped sign
    from DISTANCE SURVIVES to LIKELY COUNTER-TREND. `observe()` writes
    ONE row per symbol/engine per newly closed bar and is idempotent, so
    the normal path cannot produce that. Something replayed history.

    This splits every resolved row by its BIRTH LAG and reports the
    expectancy of each bucket separately, so the question "did the
    finding change because the market spoke, or because rows were
    replayed?" is answered by looking, not by arguing. Counts and one
    division per bucket — no bucket is repaired, deleted or preferred.
    """
    q = (db.query(*_cols("created_at", "bar_ts", "entry_dist_atr", "outcome", "outcome_r"))
         .filter(LaneObservation.engine.notin_(V2_LANE_ENGINES))
         .filter(LaneObservation.decision != "WAIT",
                 LaneObservation.entry_dist_atr.isnot(None)))
    if engine:
        q = q.filter(LaneObservation.engine == engine)
    rows = q.all()

    def lag_min(r) -> float | None:
        if r.created_at is None or r.bar_ts is None:
            return None
        return (_aware(r.created_at) - _aware(r.bar_ts)).total_seconds() / 60

    out, unknown = [], 0
    far = []
    for name, lo, hi in BIRTH_BUCKETS:
        sub = []
        for r in rows:
            lg = lag_min(r)
            if lg is None:
                continue
            if lg >= lo and (hi is None or lg < hi):
                sub.append(r)
        res = [r for r in sub
               if r.outcome in FILLED_OUTCOMES and r.outcome_r is not None]
        rs = [r.outcome_r for r in res]
        # the load-bearing cut, per birth bucket
        f = [r for r in res if r.entry_dist_atr >= 3.0]
        frs = [r.outcome_r for r in f]
        out.append({
            "bucket": name, "candidates": len(sub), "resolved": len(res),
            "expectancy_r": round(sum(rs) / len(rs), 3) if rs else None,
            "far_resolved": len(f),
            "far_expectancy_r": round(sum(frs) / len(frs), 3) if frs else None,
            "strength": sample_strength(len(res)),
        })
        if name == "REPLAYED":
            far = f
    unknown = sum(1 for r in rows if lag_min(r) is None)
    replayed = next((b for b in out if b["bucket"] == "REPLAYED"), {})
    live = next((b for b in out if b["bucket"] == "LIVE"), {})
    share = (replayed.get("resolved", 0)
             / max(1, sum(b["resolved"] for b in out)))
    if replayed.get("resolved", 0) == 0:
        verdict = "ALL LIVE-BORN"
        note = ("every resolved row was written within a day of the bar it "
                "describes — one population.")
    elif share >= 0.2:
        verdict = "MIXED POPULATION — READ SEPARATELY"
        note = (f"{replayed['resolved']} of "
                f"{sum(b['resolved'] for b in out)} resolved rows "
                f"({share:.0%}) were REPLAYED more than a day after their "
                f"bar. A replayed row re-judged an old bar with today's "
                f"code and today's context; pooling it with live rows "
                f"mixes two experiments. Compare the columns before "
                f"reading any verdict as a change in the market.")
    else:
        verdict = "MOSTLY LIVE-BORN"
        note = (f"{replayed.get('resolved', 0)} replayed rows "
                f"({share:.0%}) — named, not pooled silently.")
    return {"rule": "birth-provenance-v1", "buckets": out,
            "unknown_lag": unknown, "verdict": verdict, "note": note,
            "engine": engine or "all engines"}


@ttl_cache(60)
def sensor_versions(db: Session) -> dict:
    """v4.90 — SENSOR VERSION BOUNDARY. Pine is the sensor; when its
    CALCULATION changes, every statistic pooled across that moment mixes
    two different instruments ("a sensor that keeps changing measures
    nothing" — the constitution's own words). That is only unmanageable
    if the boundary is INVISIBLE, so this read model makes it visible:
    mirrored signals grouped by the `pine_ver` key their payload carries
    (present since v18.8), with first/last seen timestamps.

    Only PRE-v18.8 rows group as UNSTAMPED — honest, never guessed, and
    never back-filled: we cannot know which calculation produced a
    signal that did not say.

    Nothing here re-grades anything. It answers one question: is the
    evidence on this page measured by ONE sensor or several?
    """
    from app.models.trading import Signal
    from app.services.market_time import aware

    rows = (db.query(Signal.created_at, Signal.raw_payload, Signal.system)
            .filter(Signal.system.in_(("v18", "v7", "mt5", "BSmt5"))).all())   # v5.132: the MT5 sensor is a version too
    groups: dict[str, dict] = {}
    for created_at, payload, system in rows:
        # v5.134 — the first MT5-sensor row on the box carried pine_ver
        # "18.12" and merged into Pine's 18.12 bucket: two instruments, one
        # label. The group key is (ARM, version); Pine's labels are unchanged
        # and an MT5 row reads "mt5 · <version>", never Pine's word.
        arm = "mt5" if "mt5" in str(system or "").lower() else "pine"
        # v4.91 CORRECTION: the real key is `pine_ver` and it has been in
        # every payload since v18.8 — v4.90 read `pine_v`/`pine_version`
        # (neither exists) and would have called EVERY signal UNSTAMPED
        # forever. The Pine session caught it; a case-sensitive grep for
        # `pineVer`/`PINE_VER` had missed the lowercase key. Aliases are
        # kept as fallbacks ONLY for reading, never asked for: two
        # version keys would one day disagree.
        v = str((payload or {}).get("pine_ver")
                or (payload or {}).get("pine_v")
                or (payload or {}).get("pine_version") or "").strip()
        key = (v or "UNSTAMPED") if arm == "pine" else f"mt5 · {v or 'UNSTAMPED'}"
        ts = aware(created_at)
        g = groups.setdefault(key, {"n": 0, "first": ts, "last": ts, "arm": arm})
        g["n"] += 1
        g["first"] = min(g["first"], ts)
        g["last"] = max(g["last"], ts)
    versions = [{"version": k, **v,
                 # v5.127 — the snapshot is JSON in a shared row; the span is formatted here (append-only)
                 "first_label": v["first"].strftime("%d %b"), "last_label": v["last"].strftime("%d %b")}
                for k, v in sorted(groups.items(), key=lambda kv: kv[1]["first"])]
    mixed = len([v for v in versions if v["version"] != "UNSTAMPED"]) > 1 or (
        len(versions) > 1)
    return {
        "rule": "sensor-version-v1", "versions": versions,
        "mixed": mixed,
        "note": ("MIXED SENSOR POPULATION — signals on this page were "
                 "produced by more than one Pine calculation. Pooled "
                 "statistics across the boundary compare two different "
                 "instruments; cut by version before concluding anything."
                 if mixed else
                 "one sensor version across the mirrored population"),
        "ask": ("Grouped by Pine's OWN `pine_ver` key, present in every "
                "payload since v18.8 — no new key was asked for and none "
                "should be added: two version keys would one day "
                "disagree. Only pre-v18.8 rows read UNSTAMPED, and they "
                "are never back-filled — a signal that did not say which "
                "calculation produced it cannot be told later."),
    }

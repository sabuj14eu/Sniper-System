"""5.262 — the Evidence Lab reads COLUMNS, not whole rows, and not one number moves.

WHY. On 8 December 2026 the sweeper sat at 2.2-2.5 GB of its 3 GB cap and had been killed ten times. The cause was
measured, not guessed: nine places loaded every lab row of `lane_observations` as a full ORM object — `context`, `macro`
and `wait_reasons` JSON included — to read three to nine scalar columns from it. 12.1 MB per 1,000 lab rows; the box held
191,375.

TWO GUARDS, AND THEY ARE DIFFERENT CLAIMS:

1. THE NUMBERS. `tests/fixtures/evidence_lab_golden_5262.json` was written by the code BEFORE the change (commit ce5f7c4)
   from the seed below. Every section must still return exactly that. The golden file is never regenerated to make this
   pass — a difference here is a finding about the change, not about the file.
2. THE SHAPE. No statement the nine sections issue may select `macro`, `wait_reasons` or `context`, and none may leave a
   `LaneObservation` object behind in the session. A later edit that quietly goes back to `db.query(LaneObservation)` —
   or to `load_only`, which trims the SQL and still builds an object per row — fails here, by name.

The database is this file's own in-memory sqlite. It never touches the shared test database, so no other test can change
what is counted here and this one can change nothing for them.

NO CLOCK IS PINNED, because none is read: every section computes from stored columns only (the contamination window is
two fixed dates in the code). If a section ever starts reading `now`, the golden test will flap and say so.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.trading import LaneObservation
from app.services import desk, evidence_integrity as ei

GOLDEN = Path(__file__).parent / "fixtures" / "evidence_lab_golden_5262.json"
N_ROWS = 1500
ENGINES = (None, "auto-v1", "scalp-v1", "session-v1", "swing-v1", "scalp-v2")

# The sections that may select `lane_observations.context`. EMPTY ON PURPOSE: none of the nine reads it. A section that
# one day needs it is added here BY NAME, in the same commit, with the reason — and should stream, not load.
MAY_READ_CONTEXT: frozenset = frozenset()


# ------------------------------------------------------------------ the seed

class _Dice:
    """A fixed integer sequence (a plain LCG). Not `random`: the golden file pins outputs, so the seed must be the same
    rows on every Python version and platform, and integer arithmetic is the only thing that promises that."""

    def __init__(self, seed: int = 5262):
        self.x = seed

    def roll(self, n: int) -> int:
        self.x = (self.x * 1103515245 + 12345) % 2147483648
        return (self.x >> 8) % n

    def pick(self, seq):
        return seq[self.roll(len(seq))]


_ENG = ("auto-v1", "scalp-v1", "session-v1", "swing-v1", "auto-v1", "scalp-v1", "session-v1",
        "auto-v2", "scalp-v2", "session-v2", "swing-v2")
# symbol -> a believable price. Four are in the contamination set under canonical and raw names; WEIRD and TINY are
# unknown to the precision table, so the tick falls back on the price's magnitude (both fallback branches).
_SYM = (("GOLD", 4412.3), ("XAUUSD", 4412.3), ("SILVER", 51.27), ("BTC", 98450.0), ("BTCUSD", 98450.0),
        ("ETH", 3120.5), ("EURUSD", 1.0842), ("US100", 21540.0), ("DXY", 104.25), ("USDJPY", 151.42),
        ("OIL", 71.3), ("WEIRD", 412.0), ("TINY", 0.5412))
_DEC = ("BUY", "SELL", "BUY", "SELL", "WAIT")
_OUT = ("PENDING", "NO-FILL", "EXPIRED", "TP1", "SL", "TIMEOUT", "NO_DATA", "INVALIDATED", "TP1", "SL", "TP1", "SL")
# every DIST_BUCKETS edge from both sides, the far bucket several times, and None
_DIST = (0.0, 0.1, 0.25, 0.49, 0.5, 0.75, 0.99, 1.0, 1.2, 1.49, 1.5, 2.0, 2.99, 3.0, 3.5, 4.2, 7.9, 12.5,
         3.1, 5.0, None)
_BIAS = ("BULLISH", "BEARISH", "", "bullish", "strong bear", "NEUTRAL", "STALE", "sideways")
_NEWS = ("low", "medium", "high", "", "LOW", " High ", "UNKNOWN", "low", "medium")
_LAG_MIN = (-5, 1, 5, 89, 90, 600, 1439, 1440, 3000)          # both edges of LIVE / LATE / REPLAYED, and a negative lag
_TP_R = (1.5, 0.8, 1.2, 2.0)
_TO_R = (0.0, 0.35, -0.4, 0.0, 1.1, -0.9)
_MAE = (-0.1, -0.4, -0.5, -0.75, -0.95, 0.0)
_MFE = (0.2, 0.99, 1.0, 1.4, 2.2, 0.0)
_T0 = datetime(2026, 8, 18, 0, 0, tzinfo=timezone.utc)      # 1,500 x 15 min straddles the incident window of 20-21 Aug


def _decimals(symbol: str, price: float) -> int:
    from app.services.precision import px_decimals
    return px_decimals(symbol, price)


def _seed_rows() -> list[dict]:
    d = _Dice()
    rows = []
    for i in range(N_ROWS):
        engine = d.pick(_ENG)
        symbol, price = d.pick(_SYM)
        decision = d.pick(_DEC)
        dist = d.pick(_DIST)
        if decision == "WAIT" and d.roll(8):                     # a WAIT normally carries no distance; 1 in 8 does,
            dist = None                                          # so the decision filter is exercised, not assumed
        bar_ts = _T0 + timedelta(minutes=15 * i)
        created = bar_ts + timedelta(minutes=d.pick(_LAG_MIN))
        outcome = "WAIT" if decision == "WAIT" else d.pick(_OUT)
        outcome_r = None
        if outcome == "TP1":
            outcome_r = d.pick(_TP_R)
        elif outcome == "SL":
            outcome_r = d.pick((-1.0, -1.0, -0.6))
        elif outcome == "TIMEOUT":
            outcome_r = d.pick(_TO_R)
        if outcome in ("TP1", "SL", "TIMEOUT") and d.roll(17) == 0:
            outcome_r = None                                     # filled, never scored
        if outcome == "INVALIDATED" and d.roll(5) == 0:
            outcome_r = 0.0                                      # a non-filled row that carries an R
        evaluated = None if (outcome in ("PENDING", "WAIT") or d.roll(11) == 0) else bar_ts + timedelta(hours=6)

        # entry / reference / ATR — the five things distance_consistency can find
        dp = _decimals(symbol, price)
        tick = 10.0 ** -dp
        shape = d.roll(8)
        atr = round(price * 0.004, dp) or tick
        entry = last_close = None
        if decision != "WAIT":
            last_close = price
            gap = (dist if dist is not None else 1.0)
            if shape in (0, 1, 2):                               # reproduces
                entry = round(price - gap * atr, dp)
            elif shape == 3:                                     # does NOT reproduce: half an ATR out
                entry = round(price - (gap + 0.5) * atr, dp)
            elif shape == 4:                                     # an ATR of three ticks, entry one tick out:
                atr = 3 * tick                                   # beyond 0.05 ATR, inside one tick -> within_rounding
                entry = round(price - gap * atr + tick, dp)
            elif shape == 5:                                     # the same thin ATR, four ticks out -> a mismatch
                atr = 3 * tick
                entry = round(price - gap * atr + 4 * tick, dp)
            elif shape == 6:                                     # unverifiable, three ways
                entry = round(price - gap * atr, dp)
                which = d.roll(3)
                if which == 0:
                    atr = None
                elif which == 1:
                    last_close = None
                else:
                    atr = 0.0
            else:                                                # unverifiable: no entry stored
                entry = None

        mshape = d.roll(5)
        mae = None if mshape in (1, 3) else d.pick(_MAE)
        mfe = None if mshape in (2, 3) else d.pick(_MFE)
        if outcome not in ("TP1", "SL", "TIMEOUT"):
            mae = mfe = None

        prov = None
        if decision != "WAIT" and d.roll(4):
            prov = {"snapshot_id": f"snap-{i}", "symbol": symbol, "tf": "15m", "entry": entry,
                    "reference_price": last_close, "atr_value": atr, "distance_atr": dist,
                    "formula": "|entry - reference_price| / ATR(tf) = distance_ATR"}
        rows.append(dict(
            symbol=symbol, engine=engine, tf=d.pick(("5m", "15m", "1h", "4h")), lookback=40,
            bar_ts=bar_ts, created_at=created, session=d.pick(("LONDON", "NEW YORK", "ASIA")),
            decision=decision, order_type="" if decision == "WAIT" else "LIMIT",
            entry=entry, sl=None, tp1=None, tp2=None, rr1=None,
            wait_reasons=["STRUCTURE_UNKNOWN", "NO_PULLBACK_ZONE"] if decision == "WAIT" else [],
            structure="HH/HL", atr=atr, last_close=last_close, entry_dist_atr=dist, vol_ratio=1.1,
            bias=d.pick(_BIAS), news=d.pick(_NEWS), regime="TREND", spread=0.25, score=6.5,
            macro={"DXY": {"trend": "bearish", "state": "LIVE"}, "VIX": {"trend": "flat", "state": "STALE"}},
            snapshot_fingerprint=f"fp{i:06d}",
            context={"why": "pullback to the zone of the last impulse", "freshness": "LIVE",
                     "distance_provenance": prov, "behaviour": "BREAKOUT"},
            outcome=outcome, outcome_r=outcome_r,
            time_to_fill_min=None if d.roll(3) == 0 else 15 * d.roll(40),
            mae_r=mae, mfe_r=mfe, invalidated_before_fill=(outcome == "INVALIDATED"),
            evaluated_at=evaluated))
    return rows


# ------------------------------------------------------------- the database

@pytest.fixture(scope="module")
def lab_engine():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    LaneObservation.__table__.create(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Session() as s:
        s.add_all([LaneObservation(**r) for r in _seed_rows()])
        s.commit()
    yield engine, Session
    engine.dispose()


@pytest.fixture()
def lab_db(lab_engine):
    """A fresh session per test: nothing seeded is in its identity map, so anything found there was put there by the
    section under test."""
    _engine, Session = lab_engine
    db = Session()
    yield db
    db.close()


# ---------------------------------------------------------- the nine sections

def _sections() -> dict:
    """name -> callable(db). The nine loads, each with every `engine=` it accepts, plus the two readers that sit on
    `_far_rows`. `_far_rows` itself is pinned by its ids IN THE ORDER RETURNED — `scripts/v2_fence_witness.py` reads
    `r.id` from it, and the order is what a float sum is taken in."""
    out = {}
    for e in ENGINES:
        k = e or "all"
        out[f"desk.fill_rate_by_distance[{k}]"] = lambda db, e=e: desk.fill_rate_by_distance(db, e)
        out[f"desk.distance_confounders[{k}]"] = lambda db, e=e: desk.distance_confounders(db, e)
        out[f"ei.distance_funnel[{k}]"] = lambda db, e=e: ei.distance_funnel(db, e)
        out[f"ei.contamination_report[{k}]"] = lambda db, e=e: ei.contamination_report(db, e)
        out[f"ei.distance_consistency[{k}]"] = lambda db, e=e: ei.distance_consistency(db, e)
        out[f"ei._far_rows.ids[{k}]"] = lambda db, e=e: [r.id for r in ei._far_rows(db, e)]
        out[f"ei.far_bucket_arithmetic[{k}]"] = lambda db, e=e: ei.far_bucket_arithmetic(db, e)
        out[f"ei.mfe_mae_report[{k}]"] = lambda db, e=e: ei.mfe_mae_report(db, e)
        out[f"ei.birth_provenance[{k}]"] = lambda db, e=e: ei.birth_provenance(db, e)
    out["ei.far_bucket_cuts"] = lambda db: ei.far_bucket_cuts(db)
    out["ei.news_cut"] = lambda db: ei.news_cut(db)
    return out


def _normal(value):
    return json.loads(json.dumps(value, default=str))


def _compute(db) -> dict:
    return {name: _normal(fn(db)) for name, fn in _sections().items()}


def _faults(value, path=""):
    if isinstance(value, dict):
        if value.get("state") == "FAULT":
            yield f"{path}: {value.get('fault')} — {value.get('error')}"
        for k, v in value.items():
            yield from _faults(v, f"{path}/{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from _faults(v, f"{path}[{i}]")


# ------------------------------------------------------------------ guard 1

def test_the_seed_reaches_every_branch_it_claims():
    """A golden file over a seed that never reaches a branch pins nothing about that branch. These are the branches
    the change could break, each asserted to be populated IN THE GOLDEN FILE — so the proof is about the old code's
    output, not about this run."""
    g = json.loads(GOLDEN.read_text(encoding="utf-8"))
    funnel = g["ei.distance_funnel[all]"]["buckets"]
    assert [b["label"] for b in funnel] == [label for _lo, _hi, label in desk.DIST_BUCKETS]
    for b in funnel:                                             # every bucket, every outcome class
        for k in ("candidates", "filled", "no_fill", "resolved", "pending", "no_data", "invalidated",
                  "wins", "losses", "resolved_contaminated"):
            assert b[k] > 0, (b["label"], k)
    assert sum(b["flat"] for b in funnel) > 0
    cons = g["ei.distance_consistency[all]"]
    assert cons["checked"] > 0 and cons["unverifiable"] > 0 and cons["within_rounding"] > 0 and cons["mismatches"]
    cont = g["ei.contamination_report[all]"]
    assert cont["contaminated_total"] > 0 and cont["resolved_in_window"] > 0
    far_cell = cont["table"][-1]["cells"]
    assert all(far_cell[s]["total"] > 0 for s in ("BUY", "SELL", "WITH-TREND", "AGAINST-BIAS", "UNKNOWN"))
    births = {b["bucket"]: b for b in g["ei.birth_provenance[all]"]["buckets"]}
    assert all(births[k]["resolved"] > 0 and births[k]["far_resolved"] > 0 for k in ("LIVE", "LATE", "REPLAYED"))
    mgmt = g["ei.mfe_mae_report[all]"]
    assert mgmt["died_with_profit"] > 0 and mgmt["survived_drawdown"] > 0
    assert all(0 < v["with_excursions"] < v["n"] for v in mgmt["by_outcome"].values())
    news = g["ei.news_cut"]["table"][-1]["cells"]
    assert all(news[s]["resolved"] > 0 for s in ("low", "medium", "high", "UNKNOWN"))
    cuts = g["ei.far_bucket_cuts"]
    assert len(cuts["by_engine"]) == 4 and len(cuts["by_symbol"]) == len(_SYM)
    # the v2 fence: a v2 engine asked for by name is empty in every section, and never a fault
    assert g["ei._far_rows.ids[scalp-v2]"] == [] and g["ei.distance_funnel[scalp-v2]"]["buckets"][0]["candidates"] == 0
    # more than one verdict is reached, so a verdict that silently changed branch would show
    assert len({g[f"ei.contamination_report[{e or 'all'}]"]["verdict"] for e in ENGINES}) >= 2
    assert len({g[f"desk.distance_confounders[{e or 'all'}]"]["verdict"] for e in ENGINES}) >= 2
    assert not list(_faults(g)), "the golden file itself holds a FAULT — it pins a failure, not a number"


def test_not_one_number_changed(lab_db):
    """Every section, every engine: exactly what the code before 5.262 returned from the same rows."""
    want = json.loads(GOLDEN.read_text(encoding="utf-8"))
    got = _compute(lab_db)
    assert sorted(got) == sorted(want), "the set of sections under proof changed"
    assert not list(_faults(got)), list(_faults(got))[:3]
    wrong = [name for name in want if got[name] != want[name]]
    assert not wrong, f"{len(wrong)} section(s) differ from the pre-5.262 output: {wrong[:6]}"


# ------------------------------------------------------------------ guard 2

def test_no_section_selects_the_json_columns_or_builds_objects(lab_engine):
    """The memory was the JSON and the object, so that is what is forbidden — measured on the SQL actually sent and
    on what the session holds afterwards, not on the words in the source."""
    engine, Session = lab_engine
    seen: list[str] = []

    def spy(conn, cursor, statement, parameters, context, executemany):
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", spy)
    try:
        offenders, silent, objects = [], [], []
        for name, fn in _sections().items():
            db = Session()
            seen.clear()
            try:
                fn(db)
                lane_sql = [s for s in seen if "lane_observations" in s]
                if not lane_sql:
                    silent.append(name)                          # a guard that watched nothing proves nothing
                for s in lane_sql:
                    for col in ("macro", "wait_reasons", "context"):
                        if f"lane_observations.{col}" in s and not (col == "context" and name in MAY_READ_CONTEXT):
                            offenders.append(f"{name} selects {col}")
                held = sum(1 for o in db.identity_map.values() if isinstance(o, LaneObservation))
                if held:
                    objects.append(f"{name} left {held} LaneObservation objects in the session")
            finally:
                db.close()
    finally:
        event.remove(engine, "before_cursor_execute", spy)
    assert not silent, f"no lane_observations statement seen for: {silent}"
    assert not offenders, sorted(set(offenders))
    assert not objects, objects[:5]


def test_far_rows_still_carry_what_the_fence_witness_reads(lab_db):
    """`scripts/v2_fence_witness.py` does `sorted(r.id for r in ei._far_rows(db))`. The rows are no longer objects;
    they must still answer `.id`, and every other name `_far_cell` and the two far readers ask them for."""
    rows = ei._far_rows(lab_db)
    assert rows
    r = rows[0]
    for name in ("id", "symbol", "engine", "created_at", "decision", "bias", "entry_dist_atr", "outcome", "outcome_r"):
        assert hasattr(r, name), name
    assert all(x.entry_dist_atr >= 3.0 and x.decision != "WAIT" for x in rows)


def _write_golden():                                             # pragma: no cover — run once, on the OLD code
    """How the golden file was made (kept so the method is on the record, not so it can be repeated): on commit ce5f7c4,
    before any section was changed. It refuses to overwrite — a golden file rewritten by the code it judges is a mirror.
    """
    if GOLDEN.exists():
        raise SystemExit(f"{GOLDEN} exists; it is the pre-5.262 output and is not regenerated")
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    LaneObservation.__table__.create(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Session() as s:
        s.add_all([LaneObservation(**r) for r in _seed_rows()])
        s.commit()
    with Session() as db:
        value = _compute(db)
    GOLDEN.parent.mkdir(exist_ok=True)
    GOLDEN.write_text(json.dumps(value, sort_keys=True, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", GOLDEN, len(value), "sections")

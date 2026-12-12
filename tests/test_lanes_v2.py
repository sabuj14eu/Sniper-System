"""JOB 4, FIRST BUILD -- the v2 lane engines (auto-v2, scalp-v2, session-v2, swing-v2).

Each is the v1 lane with exactly TWO declared differences: structure read by `classify_v2` (a flat top is one
swing; an equal high is not a lower high) and the session word read by `session_of_v3` (Sunday evening is not
weekend). Their rows are recorded under their own engine names, scored ONLY by lane-resolve-v2 (their v1
`outcome` stays PENDING_V2 forever, so the frozen v1 sweep cannot touch them), and recording is OFF by default
(BB_LANES_V2_RECORD). The v1 engines stay byte-for-byte what they were: the hashes below pin them."""
from __future__ import annotations

import hashlib
import inspect
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

SYM = "LV2TEST"
ROOT = Path(__file__).resolve().parents[1]

#        index: 0   1   2   3    4   5   6     7     8     9   10  11  12    13    14    15
UP = [10, 11, 12, 13, 12, 11, 10.5, 11.5, 12.5, 14, 13, 12, 11.5, 12.5, 13.5, 14.5]
PLATEAU = [10, 11, 12, 13, 12, 11, 10.5, 11.5, 12.5, 14, 14, 12, 11.5, 12.5, 13.5, 14.5]      # a two-bar flat top
MIRROR = [24 - p for p in PLATEAU]                                                              # a two-bar flat bottom
DUR = {"15m": 15, "1h": 60, "4h": 240}
LANES = (("scalp", "15m", 12), ("session", "1h", 24), ("swing", "4h", 40))


def _bars(prices, tf, end=None):
    """Closed bars ending at the newest bar that has closed by the clock."""
    d = DUR[tf]
    now = end or datetime.now(timezone.utc)
    m = int(now.timestamp() // 60)
    last_open = datetime.fromtimestamp((m - m % d - d) * 60, tz=timezone.utc)
    n = len(prices)
    return [SimpleNamespace(ts=last_open - timedelta(minutes=d * (n - 1 - i)), open=float(p), high=p + 0.5,
                            low=p - 0.5, close=float(p), volume=100.0) for i, p in enumerate(prices)]


def _seed(db, prices, tfs=("15m", "1h", "4h"), sym=SYM, end=None):
    from app.models.trading import Candle

    db.rollback()
    db.query(Candle).filter_by(symbol=sym).delete()
    for tf in tfs:
        db.bulk_save_objects([Candle(symbol=sym, tf=tf, ts=b.ts, open=b.open, high=b.high, low=b.low,
                                     close=b.close, volume=b.volume) for b in _bars(prices, tf, end)])
    db.commit()


def _clean(db, sym=SYM):
    from app.models.trading import Candle, LaneObservation

    db.rollback()
    db.query(LaneObservation).filter_by(symbol=sym).delete()
    db.query(Candle).filter_by(symbol=sym).delete()
    db.commit()


FLAT = [10] * 50


@pytest.fixture()
def db(client):
    from app.database import SessionLocal

    s = SessionLocal()
    _clean(s)
    yield s
    _clean(s)
    s.close()


def _strip(c):
    """The clock-dependent keys of a candidate: everything else must be identical."""
    return {k: v for k, v in c.items() if k not in ("ts", "age_min", "bar_clock", "atr_vintage_ts",
                                                    "atr_vintage_close_ts", "atr_vintage")}


# ------------------------------------------------------------------ the engine names and the one switch

def test_the_engine_names_and_the_switch_default_off(monkeypatch):
    from app.config import Settings
    from app.services import lanes_v2

    from app.services.lane_words import V2_LANE_ENGINES

    assert V2_LANE_ENGINES == lanes_v2.V2_ENGINES
    assert lanes_v2.V2_ENGINES == ("auto-v2", "scalp-v2", "session-v2", "swing-v2")
    assert lanes_v2.HORIZON_V2 == {"auto-v2": 24, "scalp-v2": 12, "session-v2": 48, "swing-v2": 120}
    monkeypatch.delenv("BB_LANES_V2_RECORD", raising=False)
    assert Settings(_env_file=None).lanes_v2_record is False
    monkeypatch.setenv("BB_LANES_V2_RECORD", "true")
    assert Settings(_env_file=None).lanes_v2_record is True


# ------------------------------------------------------------------ the structure difference

@pytest.mark.parametrize("name,tf,lb", LANES)
def test_v1_reads_mixed_on_a_two_bar_flat_top_and_v2_builds_the_setup(db, name, tf, lb):
    from app.services.desk import _rules, tf_candidate
    from app.services.lanes_v2 import tf_candidate_v2

    _seed(db, FLAT + PLATEAU)
    v1 = tf_candidate(db, SYM, tf, lb, f"{name}-v1")
    assert v1["decision"] == "WAIT" and v1["reasons"] == ["STRUCTURE_MIXED"] and v1["structure"] == "MIXED"
    v2 = tf_candidate_v2(db, SYM, tf, lb, f"{name}-v2")
    assert v2["engine"] == f"{name}-v2" and v2["decision"] == "BUY" and v2["structure"] == "HH/HL"
    assert v2["structure_v1"] == "MIXED" and v2["structure_rule"] == "structure-v2"
    assert v2["order_type"] == "BUY LIMIT" and "reasons" not in v2
    d, ot, entry, sl, tp1, tp2 = _rules("HH/HL", v1["recent_high"], v1["recent_low"], v1["atr"], SYM)
    assert (v2["entry"], v2["tp1"]) == (round(entry, 5), round(tp1, 5)) or abs(v2["entry"] - entry) < 1e-4
    assert v2["rr1"] >= 1.0 and v2["entry_dist_atr"] is not None and v2["distance"]["side"] == "AWAITING"


def test_the_mirror_builds_a_sell(db):
    from app.services.lanes_v2 import tf_candidate_v2

    _seed(db, [14] * 50 + MIRROR)
    v2 = tf_candidate_v2(db, SYM, "4h", 40, "swing-v2")
    assert v2["decision"] == "SELL" and v2["structure"] == "LH/LL" and v2["order_type"] == "SELL LIMIT"
    assert v2["sl"] > v2["entry"] > v2["tp1"]


def test_v2_waits_with_the_other_gates_intact(db):
    """A flat top that v2 reads as HH/HL still waits when another gate refuses: here the data are stale."""
    from app.services.lanes_v2 import tf_candidate_v2

    _seed(db, FLAT + PLATEAU, end=datetime.now(timezone.utc) - timedelta(days=30))
    v2 = tf_candidate_v2(db, SYM, "4h", 40, "swing-v2")
    assert v2["decision"] == "WAIT" and v2["reasons"] == ["DATA_STALE"] and v2["structure"] == "HH/HL"


def test_where_v1_builds_v2_is_the_same_plan(db):
    from app.services.desk import tf_candidate
    from app.services.lanes_v2 import tf_candidate_v2

    _seed(db, FLAT + UP)
    v1 = tf_candidate(db, SYM, "1h", 24, "session-v1")
    v2 = tf_candidate_v2(db, SYM, "1h", 24, "session-v2")
    assert v1["decision"] == "BUY"
    a, b = _strip(v1), _strip(v2)
    for k in ("engine", "structure_v1", "structure_rule", "session_rule", "declared_differences"):
        a.pop(k, None), b.pop(k, None)
    assert a == b


def test_v1_output_is_unchanged_on_random_series_with_the_flag_on_and_off(db, monkeypatch):
    """N random series: tf_candidate (v1) answers identically with the switch off and on, and v2 equals v1
    wherever v1 builds or waits for a reason other than structure; where v1 waits on structure, v2 either
    builds a setup or names a structure reason -- never anything else."""
    from app.config import get_settings
    from app.services.desk import tf_candidate
    from app.services.lanes_v2 import tf_candidate_v2

    rng = random.Random(20261203)
    changed = built = 0
    for k in range(30):
        p, walk = 100.0, []
        for _ in range(90):
            p += rng.choice([-1.0, -0.5, 0.0, 0.0, 0.5, 1.0])          # ties are common on purpose
            walk.append(round(p, 1))
        _seed(db, walk, tfs=("15m",))
        outs = {}
        for flag in ("false", "true"):
            monkeypatch.setenv("BB_LANES_V2_RECORD", flag)
            get_settings.cache_clear()
            outs[flag] = _strip(tf_candidate(db, SYM, "15m", 12, "scalp-v1"))
        get_settings.cache_clear()
        assert outs["false"] == outs["true"], k
        v1, v2 = outs["false"], tf_candidate_v2(db, SYM, "15m", 12, "scalp-v2")
        structure_wait = v1["decision"] == "WAIT" and any(r.startswith("STRUCTURE_") for r in v1["reasons"])
        if not structure_wait:
            a, b = dict(v1), _strip(v2)
            for key in ("engine", "structure_v1", "structure_rule", "session_rule", "declared_differences"):
                a.pop(key, None), b.pop(key, None)
            assert _strip(a) == b, k
        else:
            changed += 1
            built += v2["decision"] in ("BUY", "SELL")
            assert v2["decision"] in ("BUY", "SELL") or all(r in ("STRUCTURE_MIXED", "STRUCTURE_UNKNOWN",
                                                                  "NO_HISTORY", "DATA_STALE", "NO_ATR",
                                                                  "RR_TOO_LOW") for r in v2["reasons"]), k
    assert changed > 0                                   # the walks do hit structure waits; the test is not vacuous


# ------------------------------------------------------------------ auto-v2 (shared snapshot lane)

def _ds(structure, bias=None, news="LOW", state="LIVE"):
    return {"meta": {"symbol": SYM, "session": "LONDON", "ts": "t"}, "fingerprint": "fp",
            "freshness": {"candles": {"state": state}}, "news": {"risk": news},
            "market": {"structure": structure, "validated_bias": bias, "last_close": 12.0, "tradeability": 5,
                       "levels": {"atr": 1.0, "recent_high": 15.0, "recent_low": 9.5}, "last_bar_ts": None}}


def test_auto_v2_builds_on_a_flat_top_that_auto_v1_refuses():
    from app.services.autonomous import autonomous_candidate
    from app.services.lanes_v2 import auto_candidate_v2

    rows = _bars(FLAT + PLATEAU, "15m")
    ds = _ds("MIXED")
    v1 = autonomous_candidate(ds)
    assert v1["decision"] == "WAIT" and v1["reasons"] == ["STRUCTURE_MIXED"]
    v2 = auto_candidate_v2(ds, rows)
    assert v2["engine"] == "auto-v2" and v2["decision"] == "BUY" and v2["structure"] == "HH/HL"
    assert v2["structure_v1"] == "MIXED" and v2["entry"] == 9.5 and v2["tp1"] == 15.0
    assert ds["market"]["structure"] == "MIXED"                  # the caller's snapshot is not mutated
    # the other gates are the frozen ones: a contradicting bias still waits, HIGH news still waits
    assert auto_candidate_v2(_ds("MIXED", bias="bearish"), rows)["reasons"] == ["BIAS_CONFLICT"]
    assert auto_candidate_v2(_ds("MIXED", news="HIGH"), rows)["reasons"] == ["NEWS_HIGH"]


def test_auto_v2_equals_auto_v1_where_v1_already_builds():
    from app.services.autonomous import autonomous_candidate
    from app.services.lanes_v2 import auto_candidate_v2

    ds = _ds("HH/HL")
    a, b = autonomous_candidate(ds), auto_candidate_v2(ds, _bars(FLAT + UP, "15m"))
    for k in ("engine", "structure_v1", "structure_rule", "session_rule", "declared_differences"):
        b.pop(k, None)
    assert {k: v for k, v in a.items() if k != "engine"} == {k: v for k, v in b.items() if k != "engine"}


# ------------------------------------------------------------------ the session difference

def test_a_sunday_evening_bar_is_weekend_to_v1_and_not_to_v2(db, monkeypatch):
    from app.models.trading import Candle, LaneObservation
    from app.services import lanes_v2
    from app.services.market_time import current_session, session_of, session_of_v3

    sunday = datetime(2026, 7, 12, 22, 30, tzinfo=timezone.utc)
    assert sunday.weekday() == 6 and session_of(sunday) == "WEEKEND" and session_of_v3(sunday) == "ASIA"
    assert current_session(sunday) == "WEEKEND"
    _seed(db, FLAT + PLATEAU, tfs=("4h",))
    monkeypatch.setattr(lanes_v2, "utcnow", lambda: sunday)
    n = lanes_v2.observe_v2(db, SYM, {"tf": "4h", "lookback": 40, "engine": "swing-v2"}, {"ctx": {}})
    db.commit()
    assert n == 1
    row = db.query(LaneObservation).filter_by(symbol=SYM, engine="swing-v2").one()
    assert row.session == "ASIA" and row.context["session_rule"] == "session-clock-v3"
    assert row.context["structure_rule"] == "structure-v2"
    del Candle


# ------------------------------------------------------------------ recording: off by default, own rows, own reader

def _flag(monkeypatch, value):
    from app.config import get_settings

    monkeypatch.setenv("BB_LANES_V2_RECORD", value)
    get_settings.cache_clear()


def test_flag_off_writes_zero_v2_rows(db, monkeypatch):
    from app.models.trading import LaneObservation
    from app.services.lanes_v2 import record_all_v2

    _seed(db, FLAT + PLATEAU)
    _flag(monkeypatch, "false")
    try:
        assert record_all_v2(db) == 0
        assert db.query(LaneObservation).filter(LaneObservation.engine.like("%-v2")).count() == 0
    finally:
        _flag(monkeypatch, "false")


def test_flag_on_records_the_tf_lanes_under_their_own_names_once_per_bar(db, monkeypatch):
    from app.models.trading import LaneObservation
    from app.services import lanes_v2
    from app.services.lanes_v2 import PENDING_V2, RULESET_V2, V2_ENGINES, record_all_v2

    from app.services import desk

    monkeypatch.setattr(desk, "tracked_symbols", lambda _db: [SYM])      # the suite's other symbols stay untouched
    _seed(db, FLAT + PLATEAU)
    _flag(monkeypatch, "true")
    try:
        n = record_all_v2(db)
        rows = db.query(LaneObservation).filter_by(symbol=SYM).all()
        assert n == len(rows) and {r.engine for r in rows} <= set(V2_ENGINES)
        assert {"scalp-v2", "session-v2", "swing-v2"} <= {r.engine for r in rows}
        assert not [r for r in rows if r.engine.endswith("-v1")]           # v2 never writes a v1 engine
        for r in rows:
            assert r.ruleset == RULESET_V2 and r.context["session_rule"] == "session-clock-v3"
            if r.decision in ("BUY", "SELL"):
                assert r.outcome == PENDING_V2 and r.evaluated_at is None and r.outcome_r is None
        assert any(r.decision == "BUY" and r.structure == "HH/HL" for r in rows)
        assert record_all_v2(db) == 0                                      # idempotent: one row per (symbol, engine, bar)
        assert lanes_v2.PENDING_V2 == "PENDING_V2"
    finally:
        _flag(monkeypatch, "false")


def test_the_v1_sweep_never_scores_a_v2_row_and_v2_columns_are_the_reading(db):
    from app.models.trading import Candle, LaneObservation
    from app.services.collector import resolve_all
    from app.services.collector_v2 import resolve_all_v2
    from app.services.lanes_v2 import PENDING_V2, RULESET_V2

    b0 = datetime(2026, 6, 1, 8, 0, tzinfo=timezone.utc)
    obs = LaneObservation(symbol=SYM, engine="swing-v2", tf="4h", bar_ts=b0, decision="BUY", entry=100.0,
                          sl=99.0, tp1=103.0, outcome=PENDING_V2, ruleset=RULESET_V2)
    db.add(obs)
    # the bar that fills the limit also reaches the target: v1 would credit +3R, v2 may not
    for k, (o, h, lo, c) in enumerate([(103.5, 104, 100, 100.2), (100.2, 100.5, 99.5, 100.0)], start=1):
        db.add(Candle(symbol=SYM, tf="4h", ts=b0 + timedelta(hours=4 * k), open=o, high=h, low=lo, close=c, volume=1))
    db.commit()
    resolve_all(db)
    db.expire_all()
    row = db.query(LaneObservation).filter_by(symbol=SYM, engine="swing-v2").one()
    assert row.outcome == PENDING_V2 and row.outcome_r is None and row.evaluated_at is None
    assert resolve_all_v2(db, now=b0 + timedelta(days=30)) == 1
    db.expire_all()
    row = db.query(LaneObservation).filter_by(symbol=SYM, engine="swing-v2").one()
    assert row.outcome == PENDING_V2 and row.outcome_v2 in ("TIMEOUT", "SL") and row.outcome_v2 != "TP1"
    assert row.v2_detail["ruleset"] == "lane-resolve-v2" and row.evaluated_at is None
    # the horizon of a v2 engine is its v1 twin's (swing 120 h), not the 24 h default of an unknown engine
    assert row.v2_detail["window_end"].startswith("2026-06-06T08:00")


def test_the_tape_and_the_v1_beside_v2_table_do_not_carry_v2_engines(db, client):
    """No v1 reader is changed by v2 rows: the Phase-1 tape lists v1 engines only, and the 'v1 beside v2' table
    (which is about the RULE) never lists an engine whose v1 column is not a score at all."""
    from app.models.trading import LaneObservation
    from app.services.collector_v2 import compare

    now = datetime.now(timezone.utc)
    db.add(LaneObservation(symbol=SYM, engine="swing-v2", tf="4h", bar_ts=now, decision="WAIT", outcome="WAIT",
                           evaluated_at=now, ruleset="lane-resolve-v2"))
    db.add(LaneObservation(symbol=SYM, engine="swing-v2", tf="4h", bar_ts=now - timedelta(hours=4),
                           decision="BUY", entry=1.0, sl=0.5, tp1=2.0, outcome="PENDING_V2",
                           ruleset="lane-resolve-v2", outcome_v2="TP1", outcome_r_v2=2.0, evaluated_v2_at=now))
    db.commit()
    assert "swing-v2" not in [l["engine"] for l in compare(db)["lanes"]]
    from app.routers.api_evidence import LANE_ENGINES, evidence_lanes_feed

    out = evidence_lanes_feed(symbol=SYM, db=db, who="test", limit=50)
    assert out["rows"] == [] and not set(LANE_ENGINES) & {"swing-v2"}


# ------------------------------------------------------------------ the frozen engines stay frozen

FROZEN = {
    "desk.tf_candidate": "FILL", "desk._rules": "FILL", "desk.distance_note": "FILL",
    "autonomous.autonomous_candidate": "FILL", "structure.classify": "FILL", "market_time.session_of": "FILL",
    "collector.observe": "FILL", "collector.record_all": "FILL", "collector.resolve_all": "FILL",
    "collector.resolve_detailed": "FILL", "ai_analyst._resolve": "FILL",
}


def test_the_v1_engines_are_byte_for_byte_what_they_were():
    from app.services import ai_analyst, autonomous, collector, desk, market_time, structure

    mods = {"desk": desk, "autonomous": autonomous, "structure": structure, "market_time": market_time,
            "collector": collector, "ai_analyst": ai_analyst}
    got = {}
    for name in FROZEN:
        mod, fn = name.split(".")
        got[name] = hashlib.sha256(inspect.getsource(getattr(mods[mod], fn)).encode()).hexdigest()
    assert got == PINNED, "\n".join(f"{k}: {v}" for k, v in got.items())


PINNED = {
    "desk.tf_candidate": "227bd9a10d566794a539cbbfe031149e449256484e68833a556e23b38c9f45ec",
    "desk._rules": "9b0a8f3dc250e8d678b70f328dab8f24a673262725ad25ca025e31efe3f7cda7",
    "desk.distance_note": "fdab2bef9e20192c96ffebcbc7c9206a186592353203bd979d0178900f23c7f7",
    "autonomous.autonomous_candidate": "eadef7791860d682532329eac89bda891f9050d133e1a2936fea9a67c14d1558",
    "structure.classify": "56d7e8078c5dcfd3d8da8e43daae81b91f81f56034bd7518836470ed373cf986",
    "market_time.session_of": "3a5f6016d7424e9926ac523ca4df04b8b690b699df32060f15f4cfd5d1099bff",
    "collector.observe": "918fbdf00acd862547122b7225c51c864f28e411b28ce2be928e250047a6ad7f",
    "collector.record_all": "a2f46d5322162df9a9d865d0fd232b61ea3e49349e15b0741f6e379bdfd3d4c1",
    "collector.resolve_all": "e5cb905a504950123ee3c8fe6cefacc34069f9f6d4f40f14eb0dda8f0a320429",
    "collector.resolve_detailed": "c993d3908f10ebcdcffaec40b4b9b46dd0f13b638b296e43a703a198a5cc22ac",
    "ai_analyst._resolve": "c84e60440ffd29b024ca2eeeac15e01d836a63874ffd5a0d2d07025bf7ab615d",
}      # sha256 of each function's source, taken from the unmodified 5.249 tree before JOB 4


def test_v2_is_declared_in_one_place_and_never_names_an_executor():
    src = (ROOT / "app/services/lanes_v2.py").read_text()
    for forbidden in ("place_order", "dispatch", "send_order", "requests", "httpx", "resolve_all(", "resolve_detailed"):
        assert forbidden not in src
    assert "classify_v2" in src and "current_session_v3" in src


# ------------------------------------------------------------------ PART B: their own rows, never pooled

def _v2_row(db, engine, structure, decision, r, k):
    from app.models.trading import LaneObservation

    now = datetime(2026, 6, 1, tzinfo=timezone.utc) + timedelta(hours=k)
    db.add(LaneObservation(symbol=SYM, engine=engine, tf="4h", bar_ts=now, decision=decision, entry=1.0, sl=0.5,
                           tp1=2.0, structure=structure, outcome="PENDING_V2", ruleset="lane-resolve-v2",
                           outcome_v2="TP1" if r > 0 else "SL", outcome_r_v2=r, evaluated_v2_at=now))


def test_the_v2_board_lists_each_engine_and_class_on_its_own_with_the_evidence_labels(db):
    from app.models.trading import LaneObservation
    from app.services.lanes_v2 import lane_board

    for k in range(25):                                   # 25 fills, mean +0.2R, wide spread: CANNOT SEPARATE
        _v2_row(db, "swing-v2", "HH/HL", "BUY", 2.0 if k % 5 == 0 else -0.5, k)
    for k in range(5):                                    # 5 fills: luck
        _v2_row(db, "scalp-v2", "LH/LL", "SELL", 1.0, 100 + k)
    # a v1 row of the same symbol and class must not enter any v2 cell
    now = datetime(2026, 6, 2, tzinfo=timezone.utc)
    db.add(LaneObservation(symbol=SYM, engine="swing-v1", tf="4h", bar_ts=now, decision="BUY", entry=1.0, sl=0.5,
                           tp1=2.0, structure="HH/HL", outcome="TP1", outcome_r=9.0, evaluated_at=now))
    db.commit()
    board = lane_board(db, SYM)
    assert board["state"] == "OK" and board["pooled_with_v1"] is False
    by = {(r["engine"], r["key"]): r for r in board["rows"]}
    assert set(e for e, _ in by) == {"auto-v2", "scalp-v2", "session-v2", "swing-v2"}      # every v2 engine, always
    swing = by[("swing-v2", "HH/HL-BUY")]
    assert swing["n"] == 25 and swing["verdict"]["verdict"] == "CANNOT SEPARATE" and swing["low_sample"] is False
    assert abs(swing["expectancy_r"] - (5 * 2.0 + 20 * -0.5) / 25) < 1e-9
    assert by[("scalp-v2", "LH/LL-SELL")]["n"] == 5 and by[("scalp-v2", "LH/LL-SELL")]["low_sample"] is True
    assert "luck" in by[("scalp-v2", "LH/LL-SELL")]["label"]
    assert by[("auto-v2", "HH/HL-BUY")]["n"] == 0 and by[("auto-v2", "HH/HL-BUY")]["verdict"]["verdict"] == "UNKNOWN"
    all_rows = lane_board(db)                              # no symbol: the lab's table, still v2 only
    assert all(r["engine"].endswith("-v2") for r in all_rows["rows"])


def test_the_verdict_board_carries_the_v2_rows_beside_not_inside_the_v1_rows(db):
    from app.routers.intel import _desk_verdict_board
    from app.services.desk import BOARD_ENGINES

    board = _desk_verdict_board(db, SYM, None)
    assert [r["engine"] for r in board["rows"]] == [e for e, _l, _t in BOARD_ENGINES for _ in range(2)]
    assert board["v2_lanes"]["pooled_with_v1"] is False and board["v2_lanes"]["rows"]
    assert BOARD_ENGINES == (("scalp-v1", "⚡ Scalp", "15m"), ("auto-v1", "🟩 Intraday", "15m"),
                             ("session-v1", "🕐 Session", "1h"), ("swing-v1", "🟪 Swing", "4h"))


# ------------------------------------------------------------------ PART C: a limit the price has already passed

@pytest.mark.parametrize("order,entry,live,state", [
    ("SELL LIMIT", 46.242, 46.521, "PAST"),        # the SILVER card: price ABOVE a sell limit
    ("SELL LIMIT", 46.242, 46.242, "PAST"),        # touching it fills it on paper (high >= entry)
    ("SELL LIMIT", 46.242, 45.900, "AHEAD"),
    ("BUY LIMIT", 100.0, 99.0, "PAST"),
    ("BUY LIMIT", 100.0, 100.0, "PAST"),
    ("BUY LIMIT", 100.0, 101.0, "AHEAD"),
])
def test_price_vs_entry_says_when_the_limit_is_already_behind_the_price(order, entry, live, state):
    from app.services.desk import price_vs_entry

    out = price_vs_entry({"decision": order.split()[0], "order_type": order, "entry": entry, "sl": entry + 1
                          if order.startswith("SELL") else entry - 1}, live)
    assert out["state"] == state and out["rule"] == "price-vs-entry-v1"
    if state == "PAST":
        assert "fill at once" in out["note"] and "not a broker fact" in out["note"]
    else:
        assert "fill" not in out["note"].replace("fills FROM", "")


def test_price_vs_entry_unknown_and_stop_side():
    from app.services.desk import price_vs_entry

    assert price_vs_entry({"decision": "WAIT"}, 1.0)["state"] == "NOT_APPLICABLE"
    assert price_vs_entry({"decision": "SELL", "order_type": "SELL LIMIT", "entry": 46.242, "sl": 47.196}, None)[
        "state"] == "UNKNOWN"
    beyond = price_vs_entry({"decision": "SELL", "order_type": "SELL LIMIT", "entry": 46.242, "sl": 47.196}, 47.5)
    assert beyond["state"] == "PAST" and beyond["beyond_stop"] is True
    inside = price_vs_entry({"decision": "SELL", "order_type": "SELL LIMIT", "entry": 46.242, "sl": 47.196}, 46.521)
    assert inside["beyond_stop"] is False and inside["r_if_filled"] == pytest.approx(-0.29, abs=0.01)


def test_the_desk_payload_carries_the_new_key_beside_the_old_ones(db):
    from app.services.desk import desk_view

    _seed(db, [14] * 50 + [24 - p for p in UP])            # a SELL setup (LH/LL) the frozen lanes build
    view = desk_view(db, SYM)
    held = [ln["c"] for ln in view["lanes"] if ln["c"].get("decision") in ("BUY", "SELL")]
    assert held, "the seeded series should leave at least one lane holding a setup"
    for c in held:
        assert {"distance", "live_distance", "entry_state"} <= set(c)         # old keys intact, new one beside
        assert c["entry_state"]["rule"] == "price-vs-entry-v1"

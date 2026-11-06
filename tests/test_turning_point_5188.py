"""v5.188 — TURNING POINT P1: the frozen question, the first-touch rule, the freshness gate, the
holdout spent once, the fake sampler end to end, and the laws (no executor reach; torch out of the
web image; the vendored Kronos returns paths)."""
from __future__ import annotations

import ast
import pathlib
import re
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PKG = ROOT / "turning_point"
T0 = datetime(2026, 10, 1, tzinfo=timezone.utc)


def _bars(n, start=T0, tf_min=60, price=100.0, step=0.5, seed=7):
    """Deterministic zig-zag bars (objects with ts/open/high/low/close/volume), oldest first."""
    import random
    rng = random.Random(seed)
    out, c = [], price
    for i in range(n):
        o = c
        c = o + rng.choice((-1, 1)) * step * rng.random() * 2
        hi, lo = max(o, c) + step * 0.3, min(o, c) - step * 0.3
        out.append(SimpleNamespace(ts=start + timedelta(minutes=tf_min * i), open=o, high=hi, low=lo, close=c, volume=10.0))
    return out


# ── the frozen question ───────────────────────────────────────────────────────────────────────
def test_config_hash_is_frozen_and_a_changed_number_is_a_new_population():
    from turning_point.config import FROZEN_HASH, QUESTION, config_hash

    assert FROZEN_HASH == "88c19c433d611210", "the question changed — that is a NEW population; pin the new hash deliberately"
    assert config_hash(dict(QUESTION, threshold=0.55)) != FROZEN_HASH
    assert QUESTION["min_bars"] == 200 and QUESTION["threshold"] == 0.60 and QUESTION["horizon_bars"] == 24


def test_first_touch_rule_down_up_none_and_horizon():
    from turning_point.question import DOWN, NONE, UP, first_touch

    assert first_touch([100.5, 99.0, 102.0], 100.0, 1.0) == DOWN          # −1 ATR touched first
    assert first_touch([100.5, 101.2, 98.0], 100.0, 1.0) == UP            # +1 ATR touched first
    assert first_touch([100.5, 100.2, 99.8], 100.0, 1.0) == NONE          # neither within H
    assert first_touch([100.0] * 24 + [97.0], 100.0, 1.0) == NONE          # bar 25 is outside H=24
    assert first_touch([100.0] * 23 + [97.0], 100.0, 1.0) == DOWN


def test_probabilities_words_threshold_and_tie():
    from turning_point.question import BOTTOM, NO_EDGE, TOP, UNKNOWN, probabilities, word

    down = [[98.0]]; up = [[102.0]]; flat = [[100.0]]
    pr = probabilities(down * 7 + up * 2 + flat * 1, 100.0, 1.0)
    assert pr == {"n": 10, "p_down": 0.7, "p_up": 0.2, "p_range": pytest.approx(0.1)}
    assert word(pr["p_up"], pr["p_down"]) == TOP
    assert word(0.65, 0.2) == BOTTOM
    assert word(0.59, 0.41) == NO_EDGE                      # below the threshold: a number, no word
    assert word(0.6, 0.6) == NO_EDGE                        # a tie is no edge
    assert word(None, None) == UNKNOWN
    assert probabilities([], 100.0, 1.0)["p_down"] is None


def test_evidence_labels_follow_the_law():
    from turning_point.question import EARLY, JUDGEABLE, UNPROVEN, evidence_label

    assert evidence_label(19) == UNPROVEN and evidence_label(20) == EARLY and evidence_label(100) == JUDGEABLE


# ── freshness ─────────────────────────────────────────────────────────────────────────────────
def test_freshness_gate_stale_thin_future_and_ok():
    from turning_point.freshness import OK, STALE, TOO_FEW, candle_state

    bars = _bars(250)
    newest_close = bars[-1].ts + timedelta(hours=1)
    assert candle_state(bars, "1h", newest_close + timedelta(minutes=30))["state"] == OK
    st = candle_state(bars, "1h", newest_close + timedelta(hours=3))
    assert st["state"] == STALE and "min old" in st["reason"]
    assert candle_state(bars[:150], "1h", newest_close)["state"] == TOO_FEW
    st = candle_state(bars, "1h", bars[-1].ts + timedelta(minutes=30))   # the newest bar is still forming
    assert st["closed"] == 249                                            # closed_only drops it
    # a clock fault: bars stamped after "now" never become a direction
    st = candle_state(bars, "1h", bars[100].ts)
    assert st["state"] in (STALE, TOO_FEW) and st["closed"] <= 100


# ── the harness, end to end with the fake sampler ─────────────────────────────────────────────
def _seed_candles(db, symbol, n=900, tf="1h"):
    from app.models.trading import Candle

    db.query(Candle).filter(Candle.symbol == symbol).delete(synchronize_session=False)
    for b in _bars(n, tf_min=60):
        db.add(Candle(symbol=symbol, tf=tf, ts=b.ts, open=b.open, high=b.high, low=b.low, close=b.close,
                      volume=b.volume, source="test"))
    db.commit()
    return T0 + timedelta(hours=n + 1)


def test_skill_test_search_then_holdout_spent_once(client):
    from app.database import SessionLocal
    from turning_point.models import TpCall, TpConfig
    from turning_point.sampler import FakeSampler
    from turning_point.skill_test import HOLDOUT, SEARCH, as_of_indexes, report_text, run_cell

    idx = as_of_indexes(900, SEARCH, 24, 60)
    assert idx and min(idx) >= 399 and max(idx) <= int(900 * 0.8) - 1 - 24
    hold = as_of_indexes(900, HOLDOUT, 24, 60)
    assert hold and min(hold) >= 720 and max(hold) <= 875 and len(hold) <= 60
    assert as_of_indexes(300, SEARCH, 24, 60) == []          # nothing fits lookback + horizon
    n10 = len(as_of_indexes(900, SEARCH, 24, 10))            # a nested cap: every 2nd of 13 → 7, never "exactly 10"
    n5 = len(as_of_indexes(900, HOLDOUT, 24, 5, anchor=399))   # the holdout anchors on the search run's first point
    assert 5 <= n10 <= 10 and 3 <= n5 <= 5

    db = SessionLocal()
    try:
        now = _seed_candles(db, "TPTEST")
        db.query(TpCall).filter(TpCall.symbol == "TPTEST").delete(synchronize_session=False); db.commit()
        s = FakeSampler(seed=1)
        cell = run_cell(db, s, "TPTEST", "1h", SEARCH, step=24, max_points=10, now=now)
        assert cell["state"] == "DONE" and cell["points"] == n10 and cell["sampler"] == "fake"
        assert set(cell["base"]) == {"down", "up", "none"} and abs(sum(cell["base"].values()) - 1) < 1e-9
        for w in ("PROBABLE TOP", "PROBABLE BOTTOM"):
            assert cell["words"][w]["label"] == "UNPROVEN" and "n<20" in cell["words"][w]["verdict"]
        rows = db.query(TpCall).filter(TpCall.symbol == "TPTEST", TpCall.segment == SEARCH).all()
        assert len(rows) == n10 and all(r.outcome in ("up", "down", "none") and r.outcome_at for r in rows)
        assert all(r.config_hash == "88c19c433d611210" and r.kind == "skill" and r.n_paths == 32 for r in rows)
        assert db.get(TpConfig, "88c19c433d611210") is not None
        txt = report_text([cell])
        assert "cells examined: 1" in txt and "selection bias" in txt and "TPTEST 1h [search]" in txt
        # the holdout is spent once and never re-arms
        h1 = run_cell(db, s, "TPTEST", "1h", HOLDOUT, step=24, max_points=5, now=now)
        assert h1["state"] == "DONE" and h1["points"] == n5
        h2 = run_cell(db, s, "TPTEST", "1h", HOLDOUT, step=24, max_points=5, now=now)
        assert h2["state"] == "HOLDOUT_SPENT" and "never re-arms" in h2["reason"]
        # a different sampler revision is a different population: its holdout is its own
        s2 = FakeSampler(seed=2); s2.revision = "fake-2"
        assert run_cell(db, s2, "TPTEST", "1h", HOLDOUT, step=24, max_points=5, now=now)["state"] == "DONE"
        thin = run_cell(db, s, "TPTEST", "15m", SEARCH, now=now)
        assert thin["state"] == "TOO_FEW" and thin["points"] == 0
    finally:
        db.close()


def test_shadow_call_outcome_fill_and_calibration(client):
    from app.database import SessionLocal
    from turning_point.calls import calibration, fill_outcomes, make_call
    from turning_point.models import TpCall
    from turning_point.sampler import FakeSampler

    db = SessionLocal()
    try:
        last_close = _seed_candles(db, "TPSHADOW", n=450)        # now = one bar after the newest close
        db.query(TpCall).filter(TpCall.symbol == "TPSHADOW").delete(synchronize_session=False); db.commit()
        s = FakeSampler(seed=3)
        c = make_call(db, s, "TPSHADOW", "1h", last_close)
        assert c["stored"] and c["word"] in ("PROBABLE TOP", "PROBABLE BOTTOM", "NO EDGE") and c["outcome"] is None
        assert make_call(db, s, "TPSHADOW", "1h", last_close)["stored"] is False     # same bar: no second row
        stale = make_call(db, s, "TPSHADOW", "1h", last_close + timedelta(days=2))
        assert stale["word"] == "UNKNOWN" and stale["state"] == "STALE" and stale["stored"] is False
        assert fill_outcomes(db, last_close) == 0                                    # no bars after as_of yet
        # 30 more closed bars arrive → the outcome fills once, from closed candles, by the same rule
        from app.models.trading import Candle
        base_ts = T0 + timedelta(hours=450)
        for i, b in enumerate(_bars(30, start=base_ts, seed=11)):
            db.add(Candle(symbol="TPSHADOW", tf="1h", ts=b.ts, open=b.open, high=b.high, low=b.low, close=b.close,
                          volume=1, source="test"))
        db.commit()
        assert fill_outcomes(db, base_ts + timedelta(hours=31)) == 1
        row = db.query(TpCall).filter(TpCall.symbol == "TPSHADOW").one()
        assert row.outcome in ("up", "down", "none") and row.outcome_filled_at is not None
        cells = calibration(db, "TPSHADOW", "1h")
        assert len(cells) == 1 and cells[0]["n"] == 1 and cells[0]["label"] == "UNPROVEN"
    finally:
        db.close()


# ── the laws ──────────────────────────────────────────────────────────────────────────────────
FORBIDDEN = ("bridge", "executor", "dispatch", "lane", "mt5", "order", "v7", "brain", "notify", "telegram")


def test_the_package_cannot_reach_an_executor():
    for f in PKG.glob("*.py"):
        tree = ast.parse(f.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            for n in names:
                low = n.lower()
                assert not any(x in low for x in FORBIDDEN), f"{f.name} imports {n}"
    from turning_point.models import TpCall, TpConfig
    cols = {c.name for t in (TpCall, TpConfig) for c in t.__table__.columns}
    for bad in ("lot", "lots", "ticket", "order_id", "account_id", "volume_lots"):
        assert bad not in cols, f"tp tables must not carry {bad}"


def test_torch_stays_out_of_the_web_image():
    for m in ("turning_point", "turning_point.sampler", "turning_point.calls", "turning_point.skill_test"):
        __import__(m)
    assert "torch" not in sys.modules and "turning_point.kronos_vendor.kronos" not in sys.modules
    assert "torch" not in (ROOT / "requirements.txt").read_text()


def test_vendored_kronos_is_pinned_and_returns_every_path():
    v = PKG / "kronos_vendor"
    assert (v / "LICENSE").exists() and "67b630e" in (v / "__init__.py").read_text()
    k = (v / "kronos.py").read_text()
    assert "return_paths" in k and "from model.module import" not in k
    assert k.index("if return_paths:") < k.index("preds = np.mean(preds, axis=1)")


def test_images_and_compose_ship_the_service_as_a_hand_started_profile():
    assert re.search(r"^COPY turning_point ./turning_point", (ROOT / "Dockerfile").read_text(), re.M)
    rd = (ROOT / "Dockerfile.turning_point").read_text()
    assert "COPY turning_point" in rd and "COPY app" in rd and "download.pytorch.org/whl/cpu" in rd
    c = (ROOT / "docker-compose.yml").read_text()
    assert "turning_point:" in c and 'profiles: ["research"]' in c and "tpmodels:" in c


# ── 5.189: the forecast is the LAST horizon steps of the decoded sequence, never the context ──
def test_closes_from_paths_keeps_only_the_forecast_and_refuses_a_short_path():
    from turning_point.sampler import closes_from_paths, paths_diagnostics

    # two paths, L = 5 decoded steps (3 context + 2 forecast), feat index 3 = close (normalised)
    ctx = [[0, 0, 0, 9.0, 0, 0]] * 3
    p1 = ctx + [[0, 0, 0, 1.0, 0, 0], [0, 0, 0, 2.0, 0, 0]]
    p2 = ctx + [[0, 0, 0, -1.0, 0, 0], [0, 0, 0, -2.0, 0, 0]]
    out = closes_from_paths([p1, p2], mean_close=100.0, std_close=10.0, horizon=2)
    assert out == [pytest.approx([110.00001, 120.00002]), pytest.approx([89.99999, 79.99998])]
    assert all(abs(c - 190) > 1 for path in out for c in path)        # the context close (9.0) never leaks
    with pytest.raises(ValueError, match="less than asked"):
        closes_from_paths([p1[:1]], 100.0, 10.0, horizon=2)
    d = paths_diagnostics(out, 100.0)
    assert d["paths"] == 2 and d["distinct_paths"] == 2 and d["fault"] == ""
    d = paths_diagnostics([[101.0, 102.0]] * 32, 100.0)
    assert d["distinct_paths"] == 1 and "IDENTICAL" in d["fault"]


def test_measure_reports_a_fault_instead_of_a_word_when_every_path_is_identical(client, capsys, monkeypatch):
    from app.database import SessionLocal
    from turning_point import run as tp_run

    db = SessionLocal()
    try:
        now = _seed_candles(db, "TPMEASURE", n=450)
    finally:
        db.close()

    class Degenerate:
        name, repo, revision = "fake", "fake", "fake"

        def sample(self, bars, tf, n, horizon):
            return [[bars[-1].close + 1000.0] * horizon for _ in range(n)]   # 32 identical paths, all "up"

    monkeypatch.setattr("turning_point.sampler.build_sampler", lambda name: Degenerate())
    monkeypatch.setenv("BB_TURNING_POINT_SYMBOLS", "TPMEASURE")
    monkeypatch.setenv("BB_TURNING_POINT_TIMEFRAMES", "1h")
    from turning_point.settings import get_tp_settings
    get_tp_settings.cache_clear()
    assert tp_run.main(["--job", "measure", "--sampler", "fake", "--now", now.isoformat()]) == 0
    import json
    out = json.loads(capsys.readouterr().out)
    assert out["state"] == "FAULT" and out["word"] == "UNKNOWN" and out["p_up"] == 1.0
    assert out["diagnostics"]["distinct_paths"] == 1 and "IDENTICAL" in out["diagnostics"]["fault"]
    get_tp_settings.cache_clear()


# ── 5.190: a search run is restart-safe, every row commits as it is made, progress is printed ──
def test_search_run_resumes_and_reports_from_rows(client, capsys):
    from app.database import SessionLocal
    from turning_point.models import TpCall
    from turning_point.sampler import FakeSampler
    from turning_point.skill_test import SEARCH, as_of_indexes, run_cell

    class Dies(FakeSampler):
        """Samples 4 points, then the container 'dies'."""
        calls = 0

        def sample(self, bars, tf, n, horizon):
            Dies.calls += 1
            if Dies.calls > 4:
                raise RuntimeError("container killed")
            return super().sample(bars, tf, n, horizon)

    db = SessionLocal()
    try:
        now = _seed_candles(db, "TPRESUME")
        db.query(TpCall).filter(TpCall.symbol == "TPRESUME").delete(synchronize_session=False); db.commit()
        with pytest.raises(RuntimeError):
            run_cell(db, Dies(seed=4), "TPRESUME", "1h", SEARCH, step=24, max_points=10, now=now)
        db.rollback()
        assert db.query(TpCall).filter(TpCall.symbol == "TPRESUME").count() == 4     # hour one is kept
        total = len(as_of_indexes(900, SEARCH, 24, 10))                           # 7 on this history
        assert f"[4/{total}] TPRESUME 1h search" in capsys.readouterr().err
        cell = run_cell(db, FakeSampler(seed=4), "TPRESUME", "1h", SEARCH, step=24, max_points=10, now=now)
        assert cell["state"] == "DONE" and cell["points"] == total
        assert cell["skipped_stored"] == 4 and cell["new_rows"] == total - 4       # resumed, not redone
        assert db.query(TpCall).filter(TpCall.symbol == "TPRESUME").count() == total
        again = run_cell(db, FakeSampler(seed=4), "TPRESUME", "1h", SEARCH, step=24, max_points=10, now=now)
        assert again["points"] == total and again["new_rows"] == 0                # the report is the rows
    finally:
        db.close()


# ── 5.191: the grid is anchored to the data and nested; the report counts independent points ──
def test_grid_is_anchored_nested_and_lands_on_stored_points():
    from turning_point.skill_test import HOLDOUT, SEARCH, as_of_indexes

    g30 = as_of_indexes(20000, SEARCH, 24, 30)
    g60 = as_of_indexes(20000, SEARCH, 24, 60)
    assert 25 <= len(g30) <= 30 and 55 <= len(g60) <= 60 and set(g30) <= set(g60)     # nested, never shifted
    assert g30[0] == 399 and all((b - a) % 24 == 0 for a, b in zip(g30, g30[1:]))
    # two more bars arrive: the same points, plus at most the newest grid steps — nothing moves
    assert set(g30) <= set(as_of_indexes(20002, SEARCH, 24, 0))
    # a cell whose first run stored a point at index 410 anchors every later run on its residue
    ga = as_of_indexes(20000, SEARCH, 24, 0, anchor=410)
    assert 410 in ga and ga[0] == 410 and all((i - 410) % 24 == 0 for i in ga)
    gh = as_of_indexes(20000, HOLDOUT, 24, 0, anchor=410)
    assert gh and all((i - 410) % 24 == 0 for i in gh) and min(gh) >= 16000
    assert as_of_indexes(300, SEARCH, 24, 60) == []


def test_report_counts_only_non_overlapping_points():
    from turning_point.question import DOWN, TOP, UP
    from turning_point.skill_test import cell_report, independent_rows

    def row(hours, word=TOP, outcome=DOWN, p_down=0.9):
        return SimpleNamespace(as_of=T0 + timedelta(hours=hours), word=word, outcome=outcome,
                               p_down=p_down, p_up=1 - p_down, seconds=1.0)

    rows = [row(0), row(2), row(24), row(30), row(48, outcome=UP)]        # 2 and 30 overlap their neighbours
    ind = independent_rows(rows, "1h")
    assert [r.as_of.hour for r in ind] == [0, 0, 0] and len(ind) == 3
    rep = cell_report(rows, "1h")
    assert rep["independent"] == 3 and rep["words"][TOP]["n"] == 3 and rep["words"][TOP]["hits"] == 2
    assert rep["base"][DOWN] == pytest.approx(2 / 3)


# ── 5.192: a hit rate a hair above the base rate is noise, not an edge candidate ──
def test_verdict_needs_a_lift_above_sampling_noise():
    from turning_point.skill_test import lift_needed, verdict

    assert lift_needed(22, 0.53) == pytest.approx(0.175, abs=0.005)
    assert "NO ROBUST EDGE" in verdict(22, 0.55, 0.53) and "within sampling noise" in verdict(22, 0.55, 0.53)
    assert "NO ROBUST EDGE" in verdict(28, 0.32, 0.43) and "not above" in verdict(28, 0.32, 0.43)
    assert verdict(19, 0.90, 0.50).startswith("UNPROVEN")
    assert verdict(100, 0.70, 0.50).startswith("EDGE CANDIDATE") and "JUDGEABLE" in verdict(100, 0.70, 0.50)
    assert verdict(40, 0.66, 0.50).startswith("EDGE CANDIDATE") and "EARLY" in verdict(40, 0.66, 0.50)

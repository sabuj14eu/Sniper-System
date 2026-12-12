"""v5.204 — TURNING POINT: the test record page (`/turning-points`) and the ANALOG challenger sampler.

Shyam, 2026-11-19: "I tried to make a forecast card, it stored some data — can you finish this", then
"maybe you can make better than Kronos model". Two things are pinned here:
  1. the record: every word on the page is recomputed from tp_calls rows; a model that lost to its base
     rate reads NO ROBUST EDGE and NO FORECAST CARD; the page carries no reading for today;
  2. the challenger: a frozen, point-in-time, scale-free nearest-neighbour sampler that goes through the
     SAME harness — and the proof that the harness can say YES on a planted edge and NO on a random walk.
Nothing here claims the challenger beats Kronos on real candles: only the box's candles can say.
"""
from __future__ import annotations

import ast
import pathlib
import random
import re
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
T0 = datetime(2020, 1, 6, tzinfo=timezone.utc)
HASH = "88c19c433d611210"


# ── helpers ───────────────────────────────────────────────────────────────────────────────────
def _row(symbol, k, word, outcome, p_down, p_up, *, sampler="kronos", rev="rev-a", segment="search",
         config_hash=HASH, kind="skill", tf="1h"):
    from turning_point.models import TpCall

    return TpCall(kind=kind, segment=segment, symbol=symbol, tf=tf, as_of=T0 + timedelta(hours=24 * k),
                  sampler=sampler, model_repo="repo/x", model_revision=rev, config_hash=config_hash, n_paths=32,
                  horizon=24, atr=1.0, now_close=100.0, p_up=p_up, p_down=p_down, p_range=max(0.0, 1 - p_up - p_down),
                  word=word, seconds=1.0, outcome=outcome, outcome_at=T0 + timedelta(hours=24 * k + 24),
                  outcome_filled_at=T0 + timedelta(hours=24 * k + 25))


def _seed_cell(db, symbol, spec, **kw):
    """spec: list of (word, outcome, p_down, p_up, count). Rows 24 h apart → every row independent."""
    from turning_point.models import TpCall

    db.query(TpCall).filter(TpCall.symbol == symbol).delete(synchronize_session=False)
    k = 0
    for word, outcome, p_down, p_up, count in spec:
        for _ in range(count):
            db.add(_row(symbol, k, word, outcome, p_down, p_up, **kw))
            k += 1
    db.commit()


def _cell(p, symbol):
    return [c for c in p["cells"] if c["symbol"] == symbol]


def _cleanup(db, *symbols):
    from turning_point.models import TpCall

    db.query(TpCall).filter(TpCall.symbol.in_(symbols)).delete(synchronize_session=False)
    db.commit()


TOP, BOTTOM, NOEDGE = "PROBABLE TOP", "PROBABLE BOTTOM", "NO EDGE"
# The shape of the real GOLD 1h verdict (2026-11-06): TOP 9 of 28, BOTTOM 10 of 21, confident and wrong.
LOSER = [(TOP, "down", 0.9, 0.1, 9), (TOP, "up", 0.9, 0.1, 19), (BOTTOM, "up", 0.1, 0.9, 10),
         (BOTTOM, "down", 0.1, 0.9, 11), (NOEDGE, "up", 0.5, 0.5, 5), (NOEDGE, "down", 0.5, 0.5, 4)]
WINNER = [(TOP, "down", 0.8, 0.2, 27), (TOP, "up", 0.8, 0.2, 3), (BOTTOM, "up", 0.2, 0.8, 26),
          (BOTTOM, "down", 0.2, 0.8, 4)]


# ── 1. the record ─────────────────────────────────────────────────────────────────────────────
def test_a_model_that_lost_to_its_base_rate_reads_no_robust_edge_from_rows(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services.turning_point_record import NO_EDGE, record

    db = SessionLocal()
    try:
        _seed_cell(db, "TPREC_LOSE", LOSER)
        (c,) = _cell(record(db, utcnow()), "TPREC_LOSE")
        s = c["search"]
        assert c["word"] == NO_EDGE and c["readable"] and c["rows"] == 58 and c["holdout_state"] == "NOT SPENT"
        assert s["points"] == 58 and s["independent"] == 58
        top, bot = s["words"][TOP], s["words"][BOTTOM]
        assert (top["n"], top["hits"]) == (28, 9) and (bot["n"], bot["hits"]) == (21, 10)
        assert top["base_rate"] == pytest.approx(24 / 58) and bot["base_rate"] == pytest.approx(34 / 58)
        assert top["verdict"].startswith("NO ROBUST EDGE") and bot["verdict"].startswith("NO ROBUST EDGE")
        # the Brier reference is computed from the rows' own base rate, never the typed 0.25
        assert s["brier_ref_down"] == pytest.approx((24 / 58) * (34 / 58))
        assert s["brier_down"] > s["brier_ref_down"] and s["brier_up"] > s["brier_ref_up"]
        assert len(s["rows"]) == 58 and all(r["counted"] for r in s["rows"])
        assert [r["hit"] for r in s["rows"][:1]] == [True] and s["rows"][-1]["hit"] is None   # NO EDGE: no word to judge
    finally:
        _cleanup(db, "TPREC_LOSE")
        db.close()


def test_candidate_is_named_but_no_card_opens_before_holdout_and_shadow(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services.turning_point_record import CANDIDATE, card_gate, overall, record

    db = SessionLocal()
    try:
        _seed_cell(db, "TPREC_WIN", WINNER)
        p = record(db, utcnow())
        (c,) = _cell(p, "TPREC_WIN")
        assert c["word"] == CANDIDATE and c["holdout_word"] is None
        o = overall([c])
        assert o["word"] == "EDGE CANDIDATE — NOT CONFIRMED" and "TPREC_WIN 1h" in o["why"] and "best of 1" in o["why"]
        g = card_gate([c], 0)
        assert g["open"] is False and [s["passed"] for s in g["steps"]] == [True, False, False]
        assert "holdout" in g["why"] and p["gate"]["open"] is False
        # the same word on the holdout passes gate two; the card still waits for the shadow days
        # (a word that fires on EVERY point can never beat its base rate — so the holdout needs both kinds)
        for k in range(30):
            word_, out_ = (TOP, "down" if k < 18 else "up") if k < 20 else (NOEDGE, "up")
            db.add(_row("TPREC_WIN", 100 + k, word_, out_, 0.8 if k < 20 else 0.5, 0.2 if k < 20 else 0.5, segment="holdout"))
        db.commit()
        (c2,) = _cell(record(db, utcnow()), "TPREC_WIN")
        assert c2["holdout_state"] == "SPENT (30 point(s))" and c2["holdout_word"] == CANDIDATE
        assert c2["word"] == "CANDIDATE HELD ON ITS HOLDOUT" and c2["held_words"] == [TOP]      # 5.207
        g2 = card_gate([c2], 0)
        assert [s["passed"] for s in g2["steps"]] == [True, True, False] and g2["open"] is False and "shadow" in g2["why"]
    finally:
        _cleanup(db, "TPREC_WIN")
        db.close()


def test_overall_word_no_record_unproven_and_mixed():
    from app.services.turning_point_record import NO_EDGE, NO_RECORD, UNPROVEN, cell_word, overall

    assert overall([])["word"] == NO_RECORD and "nothing is known" in overall([])["why"]
    mk = lambda w, readable=True: {"symbol": "X", "tf": "1h", "word": w, "readable": readable, "holdout_word": None}
    assert overall([mk(UNPROVEN), mk(UNPROVEN)])["word"] == UNPROVEN
    assert overall([mk(NO_EDGE), mk(UNPROVEN)])["word"] == NO_EDGE and "1 of 2" in overall([mk(NO_EDGE), mk(UNPROVEN)])["why"]
    assert overall([mk("OTHER QUESTION", False)])["word"] == NO_RECORD        # another question is not this record
    assert cell_word(None) == NO_RECORD
    thin = {"words": {TOP: {"verdict": "UNPROVEN (n<20 is luck)"}, BOTTOM: {"verdict": "UNPROVEN (n<20 is luck)"}}}
    assert cell_word(thin) == UNPROVEN                                         # two thin words: not a failure, not a pass


def test_fake_rows_never_count_and_another_question_is_not_reread(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services.turning_point_record import record

    db = SessionLocal()
    try:
        before = record(db, utcnow())
        _seed_cell(db, "TPREC_FAKE", WINNER, sampler="fake", rev="fake")
        _seed_cell(db, "TPREC_OLDQ", WINNER, config_hash="0000000000000000")
        p = record(db, utcnow())
        assert _cell(p, "TPREC_FAKE") == [] and p["fake_rows"] == before["fake_rows"] + 60
        (c,) = _cell(p, "TPREC_OLDQ")
        assert c["readable"] is False and c["word"] == "OTHER QUESTION" and c["search"] is None and c["rows"] == 60
        assert c["holdout_state"] == "—"
    finally:
        _cleanup(db, "TPREC_FAKE", "TPREC_OLDQ")
        db.close()


def test_page_renders_the_verdict_the_gate_and_no_reading_for_today(user_client):
    from app.database import SessionLocal
    from tests.conftest import page_content

    db = SessionLocal()
    try:
        _seed_cell(db, "TPREC_PAGE", LOSER)
        r = user_client.get("/turning-points")
        assert r.status_code == 200
        t = page_content(r.text)
        assert "Turning Point — the test record" in t and "no reading for today" in t
        assert "NO FORECAST CARD — stopped at" in t and 'id="tp-gate"' in t and 'id="tp-verdict"' in t
        cell = t.split('data-cell="TPREC_PAGE|1h|rev-a"')[1].split('class="tp-cell')[0]
        assert "NO ROBUST EDGE" in cell and "9 (32%)" in cell and "10 (48%)" in cell and "holdout NOT SPENT" in cell
        assert "worse than no model on both sides" in cell and "58 point(s), 58 independent" in cell
        assert "Selection bias" in t and "n&lt;20 is luck" in t
        assert "Turning Point (test record)" in t                                  # the EVIDENCE menu entry
    finally:
        _cleanup(db, "TPREC_PAGE")
        db.close()
    assert user_client.get("/turning-points").status_code == 200                   # and with those rows gone


def test_page_is_login_gated_read_only_and_nothing_else_reads_it(client):
    from app.routers import turning_points as r

    assert [rt.path for rt in r.router.routes] == ["/turning-points"]
    assert all(rt.methods == {"GET"} for rt in r.router.routes)
    forbidden = ("bridge", "executor", "dispatch", "lane", "mt5", "order", "notify", "telegram", "desk", "webhook")
    files = (ROOT / "app/services/turning_point_record.py", ROOT / "app/routers/turning_points.py",
             ROOT / "turning_point/analog.py")
    for f in files:
        for node in ast.walk(ast.parse(f.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            for n in names:
                assert not any(x in n.lower() for x in forbidden), f"{f.name} imports {n}"
    svc = files[0].read_text()
    assert "db.add(" not in svc and "db.commit(" not in svc and "db.delete(" not in svc and ".flush(" not in svc
    readers = [f.name for f in ROOT.glob("app/**/*.py")
               if "turning_point_record" in f.read_text()
               and f.name not in ("turning_point_record.py", "turning_points.py", "api_outlook.py")]   # 5.210: its read route
    assert readers == [], f"only the page may read the record: {readers}"
    from fastapi.testclient import TestClient
    from app.main import app
    anon = TestClient(app).get("/turning-points", follow_redirects=False)
    assert anon.status_code in (302, 303, 307, 401)


# ── 2. the ANALOG challenger ──────────────────────────────────────────────────────────────────
def _series(n, seed, regime=0, drift=0.0, scale=1.0):
    """Gaussian walk; with `regime`, a drift whose sign is redrawn every `regime` bars (a planted edge)."""
    rng = random.Random(seed)
    out, c, sign = [], 1000.0, 1
    for i in range(n):
        if regime and i % regime == 0:
            sign = rng.choice((-1, 1))
        o = c
        c = o + rng.gauss(sign * drift, 1.0)
        out.append(SimpleNamespace(ts=T0 + timedelta(hours=i), open=o * scale, high=(max(o, c) + 0.2) * scale,
                                   low=(min(o, c) - 0.2) * scale, close=c * scale, volume=1.0))
    return out


def _replay(bars, segment="search"):
    """The harness's loop without a database: the same grid, the same rule, the same report."""
    from turning_point.analog import AnalogSampler
    from turning_point.question import atr, first_touch, probabilities, word
    from turning_point.skill_test import as_of_indexes, cell_report

    s, rows = AnalogSampler(), []
    for k, i in enumerate(as_of_indexes(len(bars), segment, 24, 0, lookback=s.min_history)):
        w = bars[i - 399:i + 1]
        a = atr(w)
        pr = probabilities(s.sample(w, "1h", 32, 24, history=bars[:i + 1]), w[-1].close, a)
        rows.append(SimpleNamespace(id=k, as_of=w[-1].ts, word=word(pr["p_up"], pr["p_down"]), p_up=pr["p_up"],
                                    p_down=pr["p_down"], seconds=0.0,
                                    outcome=first_touch([b.close for b in bars[i + 1:i + 25]], w[-1].close, a)))
    return cell_report(rows, "1h")


def test_analog_model_is_frozen_and_its_revision_is_its_parameters():
    from turning_point import analog

    assert analog.REVISION == "analog-v1-49c89ab3c554", "PARAMS changed — that is a NEW model revision, a new population"
    assert analog.AnalogSampler.revision == analog.REVISION and analog.AnalogSampler.min_history == 2000
    assert analog.PARAMS["min_history"] >= 32 * (2 * 24 - 1) + 97 + 24      # 32 spaced neighbours always exist


def test_analog_paths_are_real_past_futures_point_in_time_spaced_and_scale_free():
    from turning_point.analog import AnalogSampler
    from turning_point.question import atr, probabilities

    bars = _series(2600, seed=5)
    i = 2400
    s = AnalogSampler()
    paths = s.sample(bars[i - 399:i + 1], "1h", 32, 24, history=bars[:i + 1])
    assert len(paths) == 32 and all(len(p) == 24 for p in paths) and len({tuple(p) for p in paths}) == 32
    pos = {b.ts: j for j, b in enumerate(bars)}
    js = sorted(pos[t] for t in s.last_neighbours)
    assert max(js) + 24 <= i, "a neighbour's future must have closed at or before the as-of bar"
    assert all(b - a >= 24 for a, b in zip(js, js[1:])), "neighbours' futures must not overlap"
    # deterministic, and blind to everything after the as-of bar
    assert paths == AnalogSampler().sample(bars[i - 399:i + 1], "1h", 32, 24, history=bars[:i + 1])
    with pytest.raises(ValueError, match="does not end at the as-of bar"):
        s.sample(bars[i - 399:i + 1], "1h", 32, 24, history=bars[:i + 50])
    with pytest.raises(ValueError, match="needs 2000"):
        s.sample(bars[100:500], "1h", 32, 24, history=bars[:500])
    # every term is in ATR units: the same market quoted ×10 gives the same probabilities
    big = _series(2600, seed=5, scale=10.0)
    w, wb = bars[i - 399:i + 1], big[i - 399:i + 1]
    pr = probabilities(paths, w[-1].close, atr(w))
    prb = probabilities(AnalogSampler().sample(wb, "1h", 32, 24, history=big[:i + 1]), wb[-1].close, atr(wb))
    assert pr == prb


def test_the_harness_says_no_on_a_random_walk_and_yes_on_a_planted_edge():
    """The test of the test. If it could not say YES here, a NO on real candles would mean nothing."""
    walk = _replay(_series(6000, seed=1))
    assert walk["independent"] > 100
    assert not any(d["verdict"].startswith("EDGE CANDIDATE") for d in walk["words"].values())
    # real past paths keep the confidence honest: on noise the Brier sits at the no-model reference
    ref = walk["base"]["down"] * (1 - walk["base"]["down"])
    assert abs(walk["brier_down"] - ref) < 0.02

    planted = _replay(_series(6000, seed=2, regime=150, drift=0.35))
    for w in (TOP, BOTTOM):
        d = planted["words"][w]
        assert d["n"] >= 20 and d["verdict"].startswith("EDGE CANDIDATE") and d["lift"] > d["lift_needed"]
    assert planted["brier_down"] < planted["base"]["down"] * (1 - planted["base"]["down"])
    # and the candidate holds on the newest 20%, which the search never touched
    hold = _replay(_series(6000, seed=2, regime=150, drift=0.35), "holdout")
    assert hold["words"][TOP]["verdict"].startswith("EDGE CANDIDATE")


def test_analog_goes_through_the_same_harness_and_kronos_calls_are_untouched(client):
    from app.database import SessionLocal
    from app.models.trading import Candle
    from turning_point.analog import REVISION, AnalogSampler
    from turning_point.calls import make_call
    from turning_point.models import TpCall
    from turning_point.sampler import build_sampler, draw, history_needed
    from turning_point.skill_test import HOLDOUT, SEARCH, run_cell

    assert isinstance(build_sampler("analog"), AnalogSampler) and "torch" not in sys.modules

    class Old:                                   # a pre-5.204 sampler: no `history` keyword, no min_history
        name = repo = revision = "old"
        def sample(self, bars, tf, n, horizon):
            return [[bars[-1].close] * horizon] * n
    assert history_needed(Old()) == 0 and len(draw(Old(), _series(30, 1), "1h", 4, 24, history=[1, 2, 3])) == 4

    db = SessionLocal()
    sym = "TPANALOG"
    try:
        db.query(Candle).filter(Candle.symbol == sym).delete(synchronize_session=False)
        db.query(TpCall).filter(TpCall.symbol == sym).delete(synchronize_session=False)
        bars = _series(2700, seed=9)
        for b in bars:
            db.add(Candle(symbol=sym, tf="1h", ts=b.ts, open=b.open, high=b.high, low=b.low, close=b.close,
                          volume=b.volume, source="test"))
        db.commit()
        now = bars[-1].ts + timedelta(hours=1, minutes=5)
        cell = run_cell(db, AnalogSampler(), sym, "1h", SEARCH, step=24, max_points=0, now=now)
        assert cell["state"] == "DONE" and cell["sampler"] == "analog" and cell["model_revision"] == REVISION
        rows = db.query(TpCall).filter(TpCall.symbol == sym, TpCall.segment == SEARCH).order_by(TpCall.as_of).all()
        assert len(rows) == cell["points"] >= 5 and all(r.n_paths == 32 and r.config_hash == HASH for r in rows)
        # the first point waits until the library is 2000 closed bars deep; the search stays inside the first 80%
        assert rows[0].as_of.replace(tzinfo=timezone.utc) == bars[1999].ts
        assert rows[-1].as_of.replace(tzinfo=timezone.utc) <= bars[int(2700 * 0.8) - 1 - 24].ts
        h1 = run_cell(db, AnalogSampler(), sym, "1h", HOLDOUT, step=24, max_points=0, now=now)
        assert h1["state"] == "DONE" and h1["points"] >= 20
        assert run_cell(db, AnalogSampler(), sym, "1h", HOLDOUT, now=now)["state"] == "HOLDOUT_SPENT"
        # a live-style call with a deep library stores one row; a thin library is UNKNOWN, never a word
        call = make_call(db, AnalogSampler(), sym, "1h", now=now)
        assert call["stored"] is True and call["sampler"] == "analog" and call["word"] in (TOP, BOTTOM, NOEDGE)
        db.query(Candle).filter(Candle.symbol == sym, Candle.ts < bars[1500].ts).delete(synchronize_session=False)
        db.commit()
        thin = make_call(db, AnalogSampler(), sym, "1h", now=now + timedelta(hours=1))
        assert thin["word"] == "UNKNOWN" and thin["state"] == "TOO_FEW" and thin["stored"] is False
        short = run_cell(db, AnalogSampler(), sym, "1h", SEARCH, now=now)
        assert short["state"] == "TOO_FEW" and "need 2024" in short["reason"]
    finally:
        db.query(Candle).filter(Candle.symbol == sym).delete(synchronize_session=False)
        db.query(TpCall).filter(TpCall.symbol == sym).delete(synchronize_session=False)
        db.commit()
        db.close()


# ── 3. the release ────────────────────────────────────────────────────────────────────────────
def test_release_is_documented_with_no_schema_change():
    from app.version import VERSION

    text = (ROOT / "docs" / "CHANGELOG.md").read_text()
    # v5.206 moved the version on; this test pins what the 5.204 ENTRY says, wherever it now sits in the log.
    # The newest-version pin lives in tests/test_version_marker_552.py.
    assert VERSION >= "5.204" and "## 5.204 — " in text
    head = "## 5.204 — " + text.split("## 5.204 — ")[1].split("## 5.203")[0]
    assert "No schema change" in head and "analog-v1-49c89ab3c554" in head and "/turning-points" in head
    assert re.search(r"NOT RUN|not run", head), "the release must say the challenger has not been run on real candles"
    assert "2026-11-19 — TURNING POINT" in (ROOT / "docs" / "OPEN_ITEMS.md").read_text()

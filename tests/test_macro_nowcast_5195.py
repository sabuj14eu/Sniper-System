"""v5.195 — MACRO NOWCAST P1: first prints are point-in-time, the family is frozen, least squares is right,
the backtest refuses to peek, the holdout is spent once, the report needs a Wilson low above 50 %."""
from __future__ import annotations

import ast
import json
import pathlib
import random
from datetime import date, timedelta

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _month(i: int) -> date:
    y, m = 2010 + (i // 12), 1 + (i % 12)
    return date(y, m, 1)


def _seed_prints(db, n=120, seed=1, leak=False):
    """Synthetic monthly first prints: the target level grows by 0.6×ADP-change + noise. ADP for the same
    month releases 2 days BEFORE the target; with leak=True it releases 2 days AFTER (must be unusable)."""
    from app.services.macro_nowcast import store_first_prints

    rng = random.Random(seed)
    pay, adp, cl = 100000.0, 50000.0, 300.0
    pay_rows, adp_rows, cl_rows = [], [], []
    for i in range(n):
        d_adp = rng.gauss(0, 100)
        adp += d_adp
        pay += 0.6 * d_adp + rng.gauss(0, 20)
        cl += rng.gauss(0, 5)
        rel = _month(i) + timedelta(days=36)          # the month's print lands ~6 days into the next month
        pay_rows.append((_month(i), round(pay, 1), rel))
        adp_rows.append((_month(i), round(adp, 1), rel + timedelta(days=2 if leak else -2)))
        for w in range(4):
            cl_rows.append((_month(i) + timedelta(days=7 * w), round(cl, 1), _month(i) + timedelta(days=7 * w + 5)))
    for sid, rows in (("PAYEMS", pay_rows), ("ADPMNUSNERSA", adp_rows), ("ICSA", cl_rows)):
        store_first_prints(db, sid, rows, source="TEST")


def test_config_hash_is_frozen_and_family_is_small():
    from app.services.macro_nowcast import CONFIG_HASH, FAMILY, config_hash

    assert CONFIG_HASH == config_hash() and len(CONFIG_HASH) == 16
    assert all(len(s.get("leading") or []) <= 3 for s in FAMILY.values()), "at most three named inputs"
    assert FAMILY["Non-Farm Payrolls"]["leading"][0][0] == "ADPMNUSNERSA"


def test_ols_recovers_a_known_line():
    from app.services.macro_nowcast import ols, predict

    X = [[float(i), float(i % 3)] for i in range(30)]
    y = [2.0 + 3.0 * a - 1.5 * b for a, b in X]
    coef = ols(X, y)
    assert coef == pytest.approx([2.0, 3.0, -1.5], abs=1e-6)
    assert predict(coef, [10.0, 1.0]) == pytest.approx(30.5)
    assert ols([[1.0]] * 5, [1.0] * 5) is None                      # singular: said, not guessed


def test_parse_fred_observations_reads_first_prints_and_release_days():
    from app.services.macro_nowcast import parse_fred_observations

    txt = json.dumps({"observations": [
        {"realtime_start": "2026-10-03", "realtime_end": "2026-11-06", "date": "2026-09-01", "value": "159044"},
        {"realtime_start": "2026-11-07", "realtime_end": "9999-12-31", "date": "2026-10-01", "value": "."}]})
    rows, status = parse_fred_observations(txt)
    assert status == "OK" and rows == [(date(2026, 9, 1), 159044.0, date(2026, 10, 3))]
    assert parse_fred_observations("not json") == ([], "PARSE_ERROR")


def test_fetch_without_key_is_not_runnable_and_the_key_never_leaks(monkeypatch):
    from app.services.macro_nowcast import fetch_first_prints

    rows, status = fetch_first_prints("PAYEMS", "")
    assert rows == [] and status.startswith("NOT RUNNABLE")
    seen = {}

    def fake_get(url, params):
        seen["url"], seen["params"] = url, dict(params)
        return 200, json.dumps({"observations": [{"realtime_start": "2020-02-07", "date": "2020-01-01", "value": "1"}]})

    rows, status = fetch_first_prints("PAYEMS", "SECRET-KEY-123", get=fake_get)
    assert status == "OK" and rows[0][1] == 1.0
    assert seen["url"].startswith("https://api.stlouisfed.org/") and seen["params"]["output_type"] == 4
    assert "SECRET-KEY-123" not in status and "SECRET-KEY-123" not in json.dumps(rows, default=str)


def test_first_prints_are_append_only_and_disagreements_are_not_written(client):
    from app.database import SessionLocal
    from app.models.trading import MacroFirstPrint
    from app.services.macro_nowcast import store_first_prints

    db = SessionLocal()
    try:
        db.query(MacroFirstPrint).filter(MacroFirstPrint.series == "TESTX").delete(synchronize_session=False); db.commit()
        r = store_first_prints(db, "TESTX", [(date(2020, 1, 1), 1.0, date(2020, 2, 7))])
        assert r["added"] == 1
        r = store_first_prints(db, "TESTX", [(date(2020, 1, 1), 2.0, date(2020, 2, 7)), (date(2020, 2, 1), 3.0, date(2020, 3, 6))])
        assert r["added"] == 1 and r["disagreements"] == 1
        assert db.query(MacroFirstPrint).filter_by(series="TESTX", period=date(2020, 1, 1)).one().value == 1.0
    finally:
        db.close()


def _wipe(db):
    from app.models.trading import MacroFirstPrint, MacroNowcast
    db.query(MacroNowcast).delete(synchronize_session=False)
    db.query(MacroFirstPrint).filter(MacroFirstPrint.series.in_(["PAYEMS", "ADPMNUSNERSA", "ICSA"])).delete(synchronize_session=False)
    db.commit()


def test_backtest_is_point_in_time_and_the_leading_variant_beats_persistence_when_the_signal_is_real(client):
    from app.database import SessionLocal
    from app.services.macro_nowcast import holdout_spent, report_text, run_backtest

    db = SessionLocal()
    try:
        _wipe(db)
        _seed_prints(db, n=120, seed=3)
        lead = run_backtest(db, "Non-Farm Payrolls", "leading", "search")
        pers = run_backtest(db, "Non-Farm Payrolls", "persist", "search")
        assert lead["state"] == "DONE" and lead["n"] >= 20 and pers["state"] == "DONE"
        assert lead["mae"] < lead["mae_persistence"] and lead["verdict"].startswith("EDGE CANDIDATE")
        assert pers["n"] >= 20 and lead["mae"] < pers["mae"]          # the named inputs beat prev+trend on this signal
        txt = report_text([lead, pers])
        assert "cells examined: 2" in txt and "selection bias" in txt and "Non-Farm Payrolls [leading/search]" in txt
        # a rerun stores nothing new and reports the same rows
        again = run_backtest(db, "Non-Farm Payrolls", "leading", "search")
        assert again["new_rows"] == 0 and again["points"] == lead["points"]
        # the holdout: once
        h = run_backtest(db, "Non-Farm Payrolls", "leading", "holdout")
        assert h["state"] == "DONE" and h["points"] > 0 and holdout_spent(db, "Non-Farm Payrolls", "leading")
        assert run_backtest(db, "Non-Farm Payrolls", "leading", "holdout")["state"] == "HOLDOUT_SPENT"
        # LEAK: the same-month ADP print arrives AFTER the payroll day → it must not be used; rows read UNKNOWN
        _wipe(db)
        _seed_prints(db, n=120, seed=3, leak=True)
        leak = run_backtest(db, "Non-Farm Payrolls", "leading", "search")
        assert leak["state"] == "NOT TESTABLE YET" and leak["usable"] == 0 and "0 releases with every input known" in leak["reason"]
    finally:
        _wipe(db)
        db.close()


def test_report_verdict_needs_wilson_low_above_fifty_and_lower_mae():
    from types import SimpleNamespace

    from app.services.macro_nowcast import report

    def row(v, a, p):
        return SimpleNamespace(value=v, actual=a, baselines={"persistence": p, "trailing12": p})

    # 30 rows, ours closer in 16 of 30 → Wilson low below 50 → NO ROBUST EDGE
    rows = [row(1.0, 1.0 + (0.5 if i < 16 else 2.0), 3.0) for i in range(30)]   # closer: 0.5 < 1.5; else 2.0 > 0
    r = report(rows)
    assert r["n"] == 30 and "NO ROBUST EDGE" in r["verdict"]
    # 100 rows, ours closer in 80 → EDGE CANDIDATE
    rows = [row(1.0, 1.0 + (0.5 if i < 80 else 2.0), 3.0) for i in range(100)]
    r = report(rows)
    assert r["verdict"].startswith("EDGE CANDIDATE") and r["label"] == "JUDGEABLE"
    assert report([row(None, 1.0, 1.0)])["n"] == 0


FORBIDDEN = ("bridge", "executor", "dispatch", "lane", "mt5", "order", "notify", "telegram")


def test_the_nowcast_cannot_reach_an_executor_and_is_not_read_by_the_engine():
    for f in (ROOT / "app/services/macro_nowcast.py", ROOT / "scripts/macro_nowcast.py"):
        for node in ast.walk(ast.parse(f.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            for n in names:
                assert not any(x in n.lower() for x in FORBIDDEN), f"{f.name} imports {n}"
    for f in (ROOT / "app/services/macro_engine.py", ROOT / "app/services/macro_scorecard.py",
              ROOT / "app/services/desk.py"):
        assert "macro_nowcast" not in f.read_text() and "MacroNowcast" not in f.read_text()


# ── 5.196: the bar is the better baseline; the split is over usable releases; claims variant; FRED's words ──
def test_the_bar_is_the_better_baseline_so_a_smoother_is_not_a_candidate():
    from types import SimpleNamespace

    from app.services.macro_nowcast import report

    def row(v, a, p, t):
        return SimpleNamespace(value=v, actual=a, baselines={"persistence": p, "trailing12": t})

    # ours beats noisy persistence on every row but never the trailing mean → NO ROBUST EDGE vs trailing12
    rows = [row(1.0, 1.1, 3.0, 1.05) for _ in range(60)]
    r = report(rows)
    assert r["bar"] == "trailing12" and "NO ROBUST EDGE vs trailing12" in r["verdict"]
    assert r["closer_than_persistence"] == 60 and r["closer_than_bar"] == 0
    # ours beats both → candidate vs the better one
    rows = [row(1.0, 1.1, 3.0, 2.0) for _ in range(60)]
    r = report(rows)
    assert r["verdict"].startswith("EDGE CANDIDATE vs trailing12")


def test_a_variant_whose_inputs_start_late_is_not_testable_yet_and_claims_is_its_own_variant(client):
    from app.database import SessionLocal
    from app.models.trading import MacroFirstPrint
    from app.services.macro_nowcast import inputs_for, FAMILY, run_backtest

    assert inputs_for("claims", FAMILY["Non-Farm Payrolls"])[0][0] == "ICSA"
    assert inputs_for("claims", FAMILY["CPI"]) is None
    db = SessionLocal()
    try:
        _wipe(db)
        _seed_prints(db, n=120, seed=5)
        # cut ADP to its last 40 months: the leading variant has too few usable releases
        cutoff = _month(80)
        db.query(MacroFirstPrint).filter(MacroFirstPrint.series == "ADPMNUSNERSA", MacroFirstPrint.period < cutoff) \
          .delete(synchronize_session=False); db.commit()
        lead = run_backtest(db, "Non-Farm Payrolls", "leading", "search")
        assert lead["state"] == "NOT TESTABLE YET" and lead["usable"] == 39 and "need 56" in lead["reason"]   # 40 months, 39 changes
        assert run_backtest(db, "Non-Farm Payrolls", "nosuch", "search")["state"] == "NO SUCH VARIANT FOR THIS INDICATOR"
        claims = run_backtest(db, "Non-Farm Payrolls", "claims", "search")
        assert claims["state"] == "DONE" and claims["points"] > 0 and claims["n"] >= 20
    finally:
        _wipe(db)
        db.close()


def test_fetch_status_carries_freds_sentence_but_never_the_key():
    from app.services.macro_nowcast import fetch_first_prints

    def bad(url, params):
        return 400, json.dumps({"error_code": 400, "error_message": "Bad Request. The value for variable api_key is not a 32 character lower-cased alpha-numeric string. key=SECRET-KEY-123"})

    rows, status = fetch_first_prints("PAYEMS", "SECRET-KEY-123", get=bad)
    assert rows == [] and status.startswith("HTTP 400: Bad Request") and "SECRET-KEY-123" not in status and "<key>" in status

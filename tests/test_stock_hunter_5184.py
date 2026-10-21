"""v5.184 — the FREEZE release (Shyam, 2026-10-21 evening): the seven-calendar-day observation starts; nothing
in the strategy, thresholds, gates, costs, cap or lifecycle may move, and this file is the control — not a
sentence in a document. Plus the two report defects the 5.183 deploy exposed (rejections keyed by the
sentence; stop/target exits pooled with mark-to-market closes) and the day-eight reading at a fixed date.
"""
from __future__ import annotations

from datetime import timedelta

from tests.test_stock_hunter_5162 import _db, _day, _now
from tests.test_stock_hunter_5183 import _sig

# ── the freeze (docs/STOCK_HUNTER_FREEZE.md) ─────────────────────────────────────────────────────────────────
FROZEN_CONFIG_VERSION = "d019b23500e2"          # the hash the box printed on every page on 2026-10-21 (strip: "Config d019b23500e2")
FROZEN_FAMILIES = ("BREAKOUT_RVOL", "BREAKDOWN_RVOL", "GAP_CONTINUATION", "VOLATILITY_EXPANSION", "PULLBACK_RETEST")
FROZEN_LIFECYCLE_KINDS = ("TRIGGERED", "TP1", "INVALIDATED", "EXPIRED", "COMPLETED")


def test_the_frozen_thresholds_and_rules_have_not_moved():
    """Deliberately changing any of these during the observation means: update docs/STOCK_HUNTER_FREEZE.md
    (the disclosure ledger) AND this test, in the same commit, saying what changed and why comparability breaks."""
    from stockhunter.alerts import LIFECYCLE_KINDS
    from stockhunter.config import load_thresholds
    from stockhunter.families import FAMILIES
    from stockhunter.settings import StockHunterSettings

    cfg = load_thresholds()
    assert cfg["version"] == FROZEN_CONFIG_VERSION, "config/stock_hunter.yaml changed during the freeze — see docs/STOCK_HUNTER_FREEZE.md"
    assert cfg.get("validated") is False or not cfg.get("validated")
    assert tuple(FAMILIES) == FROZEN_FAMILIES
    assert tuple(LIFECYCLE_KINDS) == FROZEN_LIFECYCLE_KINDS
    assert int(cfg["lifecycle"]["entry_window_min"]) == 60
    assert float(cfg["levels"]["max_past_entry_r"]) == 0.0 and float(cfg["levels"]["limit_offset_atr1d"]) == 0.02
    assert cfg["gates"]["costs"]["slippage_bps"] == 5 and cfg["gates"]["costs"]["commission_bps"] == 0
    s = StockHunterSettings(_env_file=None)
    assert (s.new_per_day_scanner, s.daily_cap, s.max_survivors) == (3, 15, 200)
    assert (s.scan_every_min_regular, s.scan_every_min_extended, s.outcomes_every_min) == (5, 15, 15)
    assert s.alerts_regular_session_only is True and s.alert_on_synthetic is False


# ── the report defects of the 5.183 deploy ───────────────────────────────────────────────────────────────────

def test_rejections_are_keyed_by_gate_or_kind_of_miss_and_exits_are_split(user_client, client):
    from stockhunter.models import ShCandidate, ShScanRun
    from stockhunter.readmodel import performance_7d, report_as_of

    db = _db()
    now = _now(50)
    t = now - timedelta(minutes=50)
    run = ShScanRun(run_id="scan-test-fz1", job="scan", tier="REGULAR", session_date=_day(50), started_at=now - timedelta(hours=2),
                    finished_at=now - timedelta(hours=2), status="COMPLETE", counts={"evaluated": 9, "qualified": 0})
    db.add(run)
    rows = (("MISSED", "price 48.21 already 1.08 daily-ATR past entry 47.90 (max 0.50) — do not chase"),
            ("MISSED", "price 26.03 is 1.19 R past entry 25.80 (max 0.0 R) — do not chase"),
            ("MISSED", "price 101.90 already beyond TP1 101.50 — target passed before entry"),
            ("MISSED", "price 10.27 already 0.77 daily-ATR past entry 10.10 (max 0.50) — do not chase"),
            ("GATE_FAIL", "gate D volume/liquidity: RVOL 1.1 < 1.5; gate E levels/costs: RR 1.2 < 1.5"),
            ("BLOCKED_DATA", "gate A: bar 40 min old (limit 23)"), ("WAITING_CONFIRMATION", "gate C: next bar must hold"),
            ("REJECTED", "rvol 0.9 < 1.5"), ("STALE_DATA", "bar 70 min old"))
    for i, (st, reason) in enumerate(rows):
        db.add(ShCandidate(run_id=run.run_id, symbol=f"FZ{i}", family="BREAKOUT_RVOL", direction="BUY", status=st, reject_reason=reason,
                           price=10.0, data_ts=t))
    db.commit()
    # four ways to close an entered trade: a target, the stop, a close back through the trigger (MTM), the session end (MTM)
    _sig(db, "SH-TEST-FZ-TP2", 50, now, status="COMPLETED", entry_state="TRIGGERED", triggered_at=t, fill_price=100.1,
         status_bar_ts=t + timedelta(minutes=10), result_r=2.0, status_reason="TP2 102.1 hit")
    _sig(db, "SH-TEST-FZ-SL", 50, now, status="COMPLETED", entry_state="TRIGGERED", triggered_at=t, fill_price=100.1,
         status_bar_ts=t + timedelta(minutes=10), result_r=-1.0, status_reason="SL 99.1 hit (bar low/high)")
    _sig(db, "SH-TEST-FZ-INV", 50, now, status="INVALIDATED", entry_state="TRIGGERED", triggered_at=t, fill_price=100.1,
         status_bar_ts=t + timedelta(minutes=10), result_r=-0.35, status_reason="closed back through the trigger level 100.0 at 99.75")
    _sig(db, "SH-TEST-FZ-EXP", 50, now, status="EXPIRED", entry_state="TRIGGERED", triggered_at=t, fill_price=100.1,
         status_bar_ts=t + timedelta(minutes=10), result_r=0.4, status_reason="regular session ended with the setup still open")
    r = performance_7d(db, now)
    assert r["candidates"]["rejections_by_gate"] == {"MISSED: past entry (ATR)": 2, "MISSED: past entry (R)": 1, "MISSED: target passed": 1,
                                                     "gate D volume/liquidity": 1, "gate A data": 1, "gate C confirmation": 1,
                                                     "REJECTED": 1, "STALE_DATA": 1}
    q = r["resolved"]
    assert q["n"] == 4 and q["wins"] == 2 and q["losses"] == 2          # pooled, with its n
    assert q["by_exit"] == {"EXPIRED_MTM": 1, "INVALIDATED_MTM": 1, "SL": 1, "TP2": 1}
    assert q["stop_target_only"] == {"n": 2, "wins": 1, "losses": 1, "win_rate_pct": 50.0, "mean_r": 0.5, "label": "LUCK — n<20"}
    assert any("MTM" in n_ for n_ in r["notes"])
    # the day-eight reading: a fixed last session date, the window ending there
    as_of = report_as_of(_day(50))
    r2 = performance_7d(db, as_of)
    assert r2["to"] == _day(50).isoformat() and r2["from"] == (_day(50) - timedelta(days=6)).isoformat() and r2["resolved"]["n"] == 4
    page = user_client.get(f"/stocks/performance?to={_day(50).isoformat()}")
    assert page.status_code == 200 and f"→ {_day(50).isoformat()}" in page.text and "INVALIDATED_MTM 1" in page.text
    assert "stop/target exits only:" in page.text and "MISSED: past entry (ATR) 2" in page.text
    db.close()


def test_the_strip_names_the_gate_stages_and_the_cards_header_says_when_a_run_wrote_no_counts(user_client, client):
    from stockhunter.models import ShScanRun

    db = _db()
    now = _now(500)        # beyond every other test's day (5171 uses 400): the strip reads the NEWEST run row; deleted below
    db.add(ShScanRun(run_id="scan-test-fz-strip", job="scan", tier="REGULAR", session_date=_day(500), started_at=now - timedelta(minutes=3),
                     finished_at=now - timedelta(minutes=2), status="COMPLETE", data_ts=now - timedelta(minutes=20),
                     counts={"survivors": 200, "evaluated": 60, "qualified": 0, "rejected": 0, "missed": 41, "gate_fail": 12,
                             "waiting_confirmation": 5, "blocked_data": 2, "stale": 0}))
    db.commit()
    page = user_client.get("/stocks/runs")
    assert page.status_code == 200 and "41 missed · 12 gate-fail · 5 waiting · 2 blocked" in page.text
    db.query(ShScanRun).filter(ShScanRun.run_id == "scan-test-fz-strip").delete()
    db.commit()
    db.close()

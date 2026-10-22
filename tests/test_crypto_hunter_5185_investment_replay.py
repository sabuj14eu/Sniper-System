"""v5.185 — CRYPTO HUNTER, part 4: the INVESTMENT page, HISTORY and REPLAY, the pages and the API (spec §12–§15, §17).

Missing data is displayed honestly; verified facts are separated from estimates; a thesis revision never
overwrites; no supply or unlock number is invented; an intraday signal never becomes an investment view. A replay
runs only on VALIDATED coverage, spends the holdout once, and judges a candle the way the live lifecycle does.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from tests.test_crypto_hunter_5185 import NOW, _db, _scan, _settings, _wipe
from tests.test_crypto_hunter_5185_lifecycle import _B

ROOT = Path(__file__).resolve().parents[1]


def test_missing_data_is_displayed_honestly_and_nothing_fundamental_is_invented(client, user_client):
    from cryptohunter.config import load_thresholds
    from cryptohunter.investment import research

    db = _db()
    _wipe(db)
    r = research(db, "NOPEUSDT", NOW, load_thresholds())
    assert r["data_confidence"] == "NONE" and r["verdict"] == "NOT_RECOMMENDED_NOW" and "DATA UNAVAILABLE" in r["verdict_reason"] and r["zones"] == []
    assert all(it["status"] == "UNAVAILABLE" for it in r["criteria"]) and all(it["value"] is None for it in r["criteria"])
    page = user_client.get("/crypto-hunter/investment?symbol=NOPEUSDT")
    assert page.status_code == 200 and "DATA UNAVAILABLE" in page.text and "UNAVAILABLE" in page.text
    # with stored daily candles: the exchange facts are VERIFIED, zones are ESTIMATES, fundamentals stay UNAVAILABLE / QUALITATIVE
    from cryptohunter.provider.synthetic import SyntheticProvider

    _scan(db, SyntheticProvider())
    r = research(db, "SOLUSDT", NOW, load_thresholds())
    by = {it["key"]: it for it in r["criteria"]}
    assert by["price"]["status"] == "VERIFIED" and by["history"]["status"] == "VERIFIED" and by["drawdown"]["status"] == "VERIFIED"
    assert by["supply_dilution"]["status"] == "UNAVAILABLE" and by["supply_dilution"]["value"] is None and "not invented" in by["supply_dilution"]["note"]
    assert by["unlock_concentration"]["status"] == "UNAVAILABLE" and by["network_activity"]["status"] == "UNAVAILABLE"
    assert by["asset_purpose"]["status"] == "QUALITATIVE" and by["competitive_position"]["status"] == "QUALITATIVE"
    assert all(z["status"] == "ESTIMATE" for z in r["zones"]) and r["verdict"] in ("FURTHER_RESEARCH", "WATCHLIST", "NOT_RECOMMENDED_NOW")
    assert "not individualised financial advice" in r["disclaimer"]
    src = (ROOT / "cryptohunter" / "investment.py").read_text()
    assert "ChSignal" not in src and "ch_signals" not in src          # an intraday signal cannot reach a thesis
    db.close()


def test_thesis_revisions_are_appended_never_overwritten_and_a_signal_does_not_become_a_thesis(client, user_client):
    from cryptohunter.models import ChSignal, ChThesisRevision, ChWatchlist

    db = _db()
    db.query(ChThesisRevision).delete()
    db.query(ChWatchlist).delete()
    db.commit()
    r = user_client.post("/crypto-hunter/investment/watch", data={"symbol": "SOLUSDT", "horizon": "LONG", "thesis": "first view", "risks": "r1", "invalidation": "i1",
                                                                  "reason": "original"}, follow_redirects=False)
    assert r.status_code == 302
    r = user_client.post("/crypto-hunter/investment/watch", data={"symbol": "SOLUSDT", "horizon": "MEDIUM", "thesis": "second view", "risks": "r2", "invalidation": "i2",
                                                                  "reason": "horizon shortened after the drawdown"}, follow_redirects=False)
    assert r.status_code == 302
    w = db.query(ChWatchlist).filter_by(asset="SOL").one()
    revs = db.query(ChThesisRevision).filter_by(watchlist_id=w.id).order_by(ChThesisRevision.seq).all()
    assert w.current_seq == 2 and w.horizon == "MEDIUM" and [x.seq for x in revs] == [1, 2]
    assert revs[0].thesis == "first view" and revs[0].reason == "original" and revs[0].created_at <= revs[1].created_at
    assert revs[1].thesis == "second view" and revs[1].reason == "horizon shortened after the drawdown"
    page = user_client.get("/crypto-hunter/investment?symbol=SOLUSDT")
    assert "first view" in page.text and "second view" in page.text and "horizon shortened" in page.text
    # scanning (which writes intraday signals) changes nothing on the watchlist
    before = (w.current_seq, w.verdict, w.horizon, len(revs))
    from cryptohunter.provider.synthetic import SyntheticProvider

    _wipe(db)
    _scan(db, SyntheticProvider())
    assert db.query(ChSignal).count() >= 2
    db.refresh(w)
    assert (w.current_seq, w.verdict, w.horizon, db.query(ChThesisRevision).filter_by(watchlist_id=w.id).count()) == before
    db.query(ChThesisRevision).delete()
    db.query(ChWatchlist).delete()
    db.commit()
    db.close()


def test_history_coverage_is_recorded_and_a_replay_refuses_unvalidated_history(client):
    from cryptohunter.config import load_thresholds, load_universe_rule
    from cryptohunter.history import fetch_history
    from cryptohunter.models import ChBacktestRun, ChCoverage, ChSignal
    from cryptohunter.provider.synthetic import SyntheticProvider
    from cryptohunter.replay import replay

    db = _db()
    _wipe(db)
    cfg, urule = load_thresholds(), load_universe_rule()
    run = replay(db, ["SOLUSDT"], NOW - timedelta(days=5), NOW, cfg, urule, NOW)
    assert run.status == "NOT_RUNNABLE" and "coverage not VALIDATED" in run.reason
    p = SyntheticProvider()
    out = fetch_history(db, p, ["SOLUSDT", "LINKUSDT", "BTCUSDT", "ETHUSDT", "GAPUSDT"], ["4h", "1h", "15m", "5m", "1d"], 15, NOW)
    cov = {(c.symbol, c.tf): c for c in db.query(ChCoverage).all()}
    assert cov[("SOLUSDT", "5m")].status == "VALIDATED" and cov[("SOLUSDT", "5m")].n_candles > 4000 and cov[("SOLUSDT", "5m")].n_gaps == 0
    assert cov[("GAPUSDT", "5m")].status == "GAPPED" and cov[("GAPUSDT", "5m")].n_gaps == 6
    assert out["fetched"]["SOLUSDT:5m"]["forming_dropped"] == 1
    run = replay(db, ["SOLUSDT", "LINKUSDT"], NOW - timedelta(days=3), NOW, cfg, urule, NOW)
    assert run.status == "COMPLETE" and run.results["search"]["plans"] >= 0 and run.split["holdout_spent"] is False and run.results["holdout"]["status"] == "NOT SPENT"
    assert run.assumptions["order_book"].startswith("UNAVAILABLE") and run.assumptions["no_future_data"] is True and run.kind == "BACKTEST"
    assert "BACKTEST" in run.results["label"] and "selection_bias" in run.results
    # the holdout is spent exactly once per (symbols, config version)
    run2 = replay(db, ["SOLUSDT", "LINKUSDT"], NOW - timedelta(days=3), NOW, cfg, urule, NOW, spend_holdout=True)
    assert run2.split["holdout_spent"] is True and run2.results["holdout"]["plans"] >= 0
    run3 = replay(db, ["SOLUSDT", "LINKUSDT"], NOW - timedelta(days=3), NOW, cfg, urule, NOW, spend_holdout=True)
    assert run3.split["holdout_spent"] is False and "already spent" in run3.split["holdout_refused"]
    # a replay writes no signal and no alert
    assert db.query(ChSignal).count() == 0 and db.query(ChBacktestRun).count() == 4
    db.close()


def test_the_replay_judge_agrees_with_the_live_lifecycle_on_the_same_candles(client):
    from cryptohunter.replay import Plan, judge
    from tests.test_crypto_hunter_5185_lifecycle import _advance, _cand, _open

    db = _db()
    _wipe(db)
    t = NOW - timedelta(hours=1)
    scenarios = {
        "tp2": [_B(t + timedelta(minutes=5), 101.0, 101.0, 100.0, 100.5), _B(t + timedelta(minutes=10), 100.5, 101.3, 100.4, 101.1), _B(t + timedelta(minutes=15), 101.1, 102.9, 101.0, 102.7)],
        "sl": [_B(t + timedelta(minutes=5), 101.0, 101.0, 100.0, 100.5), _B(t + timedelta(minutes=10), 100.5, 100.6, 98.9, 99.0)],
        "ambiguous": [_B(t + timedelta(minutes=5), 101.0, 101.0, 98.5, 99.5)],
        "unfilled": [_B(t + timedelta(minutes=5 * i), 101.0, 101.5, 100.5, 101.2) for i in range(1, 60)],
        "touch_only": [_B(t + timedelta(minutes=5), 101.0, 101.1, 100.1, 100.6)],
    }
    for name, candles in scenarios.items():
        sig, _ = _open(db, _cand("PAR", "BUY", "LIMIT", 100.0, 100.1, 99.0, 101.2, 102.85, 101.0, t), window_h=4)
        db.commit()
        _advance(db, sig, candles, now=candles[-1].open_time + timedelta(minutes=10))
        pl = Plan("PAR", "PULLBACK_LIMIT", "BUY", "LIMIT", t, 100.1, 99.0, 101.2, 102.85, 1.1, 99.0, 0.01, t + timedelta(hours=4), 12, 0.1, "NEW_YORK")
        for c in candles:
            judge(pl, c)
        live = ("TRIGGERED" if sig.entry_state == "TRIGGERED" else "WAITING", sig.status if sig.status in ("COMPLETED", "AMBIGUOUS", "UNFILLED", "INVALIDATED", "EXPIRED") else "ACTIVE", sig.result_r)
        rep = (pl.state, pl.status, pl.result_r)
        assert live == rep, (name, live, rep)
        db.delete(sig)
        db.commit()
    db.close()


def test_every_page_and_api_route_answers_with_the_right_words(client, user_client, admin_client):
    from cryptohunter.models import ChSignal
    from cryptohunter.provider.synthetic import SyntheticProvider

    db = _db()
    _wipe(db)
    run = _scan(db, SyntheticProvider())
    sid = db.query(ChSignal).first().signal_id
    db.close()
    P = "/crypto-hunter"
    pages = [P, f"{P}/cards", f"{P}/cards?all=1", f"{P}/signals", f"{P}/signal/{sid}", f"{P}/signal/{sid}/card", f"{P}/alerts", f"{P}/performance", f"{P}/universe",
             f"{P}/universe?coverage=1", f"{P}/settings", f"{P}/investment", f"{P}/runs", f"{P}/candidate/{run.run_id}/LINKUSDT/BREAKOUT_STOP"]
    for u in pages:
        r = user_client.get(u)
        assert r.status_code == 200, u
        assert "RESEARCH — NON-EXECUTABLE" in r.text and "Crypto Hunter" in r.text, u
        assert "TEST DATA" in r.text, u          # the synthetic market is labelled on every page
    card = user_client.get(f"{P}/signal/{sid}/card").text
    for word in ("Binance SPOT", "PENDING-ORDER PLAN", "RR before / after costs", "Cancel / invalid if", "NOT AN ORDER", "Reference price", "UNTESTED"):
        assert word in card
    cards = user_client.get(f"{P}/cards").text
    assert ("WAIT FOR ENTRY" in cards) or ("NO CARD" in cards)
    assert admin_client.get("/admin/crypto-hunter").status_code == 200
    assert user_client.get("/admin/crypto-hunter").status_code == 403
    # the nav carries the eight entries; Stock Hunter's entries are untouched
    nav = user_client.get("/dashboard").text
    for label in ("1.</span>Screener", "2.</span>Cards", "3.</span>Signals", "4.</span>Alerts", "5.</span>Performance", "6.</span>Universe", "7.</span>Settings", "8.</span>Investment Plan"):
        assert label in nav                                   # compact numbered group (folded away off its own pages)
    assert "CRYPTO HUNTER" in nav and '<details class="md:block" >' in nav      # folded on a non-crypto page
    assert '<details class="md:block" open' in user_client.get(f"{P}/cards").text  # open on its own pages
    for label in ("Stock Cards", "Stock Signals", "Stock Alert Settings"):
        assert label in nav
    # the existing Crypto Analysis page keeps /crypto
    assert user_client.get("/crypto").status_code == 200
    # the read-only API
    from app.models.platform import ApiKey
    from app.security import hash_api_key

    db = _db()
    db.query(ApiKey).filter_by(label="ch-test").delete()
    db.add(ApiKey(user_id=2, label="ch-test", prefix="bb_chtst", key_hash=hash_api_key("bb_chtest_key"), permissions=["read"], active=True))
    db.commit()
    db.close()
    H = {"Authorization": "Bearer bb_chtest_key"}
    for u in ("/api/v1/crypto-hunter/health", "/api/v1/crypto-hunter/runs", "/api/v1/crypto-hunter/candidates", "/api/v1/crypto-hunter/cards", "/api/v1/crypto-hunter/signals",
              f"/api/v1/crypto-hunter/signals/{sid}", "/api/v1/crypto-hunter/alerts", "/api/v1/crypto-hunter/universe", "/api/v1/crypto-hunter/config", "/api/v1/crypto-hunter/performance"):
        r = user_client.get(u, headers=H)
        assert r.status_code == 200, u
        js = r.json()
        assert js["executable"] is False and js["system"] == "cryptohunter" and js["market"] == "BINANCE_SPOT"
    assert user_client.get("/api/v1/crypto-hunter/health").status_code == 401
    # no POST exists under the API prefix
    from app.main import app

    for route in app.routes:
        if getattr(route, "path", "").startswith("/api/v1/crypto-hunter"):
            assert route.methods == {"GET"}, route.path


def test_the_strip_keeps_the_seven_health_facts_apart_and_a_failed_scan_blocks_the_cards(client, user_client):
    from cryptohunter.models import ChScanRun
    from cryptohunter.provider.synthetic import SyntheticProvider
    from cryptohunter.readmodel import session_cards

    db = _db()
    _wipe(db)
    _scan(db, SyntheticProvider())
    page = user_client.get("/crypto-hunter/cards").text
    for title in ("SERVICE HEALTH", "LAST SCAN STATUS", "MARKET-DATA FRESHNESS", "LAST COMPLETED CANDLE", "LATEST SIGNAL TIME", "ORDER-BOOK FRESHNESS", "CONFIGURATION VERSION"):
        assert title in page
    # a later INCOMPLETE scan: the cards page shows the failure and holds no pending card
    db.add(ChScanRun(run_id="scan-fail", job="scan", started_at=NOW + timedelta(minutes=5), finished_at=NOW + timedelta(minutes=5), status="INCOMPLETE",
                     reason="fault: ProviderError: HTTP 503", utc_day=date(2026, 10, 21)))
    db.commit()
    p = session_cards(db, NOW + timedelta(minutes=6))
    assert p["run"]["ok"] is False and "INCOMPLETE" in p["run"]["reason"] and p["pending"] == [] and all("refresh failure" in c["pending_block"] for c in p["all_cards"])
    db.close()


def test_version_and_changelog_name_the_release():
    from app.version import VERSION

    text = (ROOT / "docs" / "CHANGELOG.md").read_text()
    assert VERSION == "5.185" and text.lstrip().startswith("## 5.185")
    assert "ch_" in text.split("## 5.184")[0]             # the schema note names the new tables
    assert (ROOT / "docs" / "CRYPTO_HUNTER_PLAN.md").exists() and (ROOT / "docs" / "CRYPTO_HUNTER_BINANCE.md").exists() and (ROOT / "docs" / "CRYPTO_HUNTER_HANDOFF.md").exists()

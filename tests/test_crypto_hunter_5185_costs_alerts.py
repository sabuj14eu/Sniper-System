"""v5.185 — CRYPTO HUNTER, part 3: COSTS and RISK, PERFORMANCE and ALERTS (spec §8, §10, §11, §17).

Fees, spread and slippage are estimates that are never zero and never assumed; a setup whose reward is too small
after them is rejected; the seven-day arithmetic keeps open, unfilled and ambiguous apart from resolved and never
counts a synthetic row; the alert cap holds across the whole scanner; a duplicate is never sent twice; a synthetic
row never leaves the box; a failed gate never alerts; the switch is Crypto Hunter's own; everything survives a
fresh session.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from tests.test_crypto_hunter_5185 import NOW, _db, _rows, _scan, _settings, _wipe
from tests.test_crypto_hunter_5185_lifecycle import _B, _advance, _cand, _open

CCFG = {"maker_fee_bps": 10, "taker_fee_bps": 10, "slippage_bps": 5, "fee_label": "ASSUMED standard", "risk_budget_quote": 100}


def test_fee_spread_slippage_and_net_reward_to_risk_arithmetic():
    from cryptohunter.costs import estimate, walk_book
    from cryptohunter.provider.base import Depth

    # LIMIT BUY: entry 100, stop 99 (100 bps risk), TP1 101, TP2 102.5 (250 bps); spread 2 bps; no book → slippage floor only
    c = estimate("BUY", "LIMIT", 100.0, 99.0, 101.0, 102.5, 2.0, None, 100.0, CCFG)
    assert c.status == "OK" and c.entry_fee_bps == 10 and c.exit_fee_bps == 10 and c.spread_bps == 2.0 and c.slippage_bps == 5.0
    assert c.total_bps == 27.0 and c.risk_bps == 100.0 and c.reward_tp2_bps == 250.0
    assert c.cost_r == 0.27 and abs(c.rr_net - (250 - 27) / (100 + 27)) < 1e-3 and c.position["notional_quote"] == 10000.0 and c.position["base_qty"] == 100.0
    # a STOP entry crosses the spread twice and pays the taker fee both ways
    s = estimate("BUY", "STOP", 100.0, 99.0, 101.0, 102.5, 2.0, None, 100.0, CCFG)
    assert s.total_bps == 29.0 and s.entry_fee_bps == 10
    # the visible book is walked for the hypothetical notional: 10,000 USDT against thin asks moves the average fill
    depth = Depth("X", 1, [(99.9, 100)], [(100.0, 20), (100.2, 20), (100.4, 20), (100.6, 20), (100.8, 20)], NOW)
    assert abs(walk_book(depth.asks, 2000.0, "BUY") - 100.0) < 1e-9
    d = estimate("BUY", "LIMIT", 100.0, 99.0, 101.0, 102.5, 2.0, depth, 100.0, CCFG)
    assert d.book_slippage_bps is not None and d.book_slippage_bps > 0 and d.total_bps > c.total_bps
    # a notional the visible book cannot absorb: slippage beyond the floor is UNKNOWN, said so
    e = estimate("BUY", "LIMIT", 100.0, 99.0, 101.0, 102.5, 2.0, Depth("X", 1, [], [(100.0, 1)], NOW), 100.0, CCFG)
    assert e.book_slippage_bps is None and any("cannot absorb" in n for n in e.notes)
    # no spread (no book ticker) → UNKNOWN; no fee config → UNKNOWN; neither is ever zero
    assert estimate("BUY", "LIMIT", 100.0, 99.0, 101.0, 102.5, None, None, 100.0, CCFG).status == "UNKNOWN"
    assert estimate("BUY", "LIMIT", 100.0, 99.0, 101.0, 102.5, 2.0, None, 100.0, {"maker_fee_bps": 10}).status == "UNKNOWN"
    # no risk budget: no position line, the rest still computed
    n = estimate("BUY", "LIMIT", 100.0, 99.0, 101.0, 102.5, 2.0, None, None, CCFG)
    assert n.status == "OK" and "notional_quote" not in n.position and n.position["label"].startswith("HYPOTHETICAL")


def test_a_missing_fee_assumption_refuses_the_config_and_an_inadequate_net_reward_fails_gate_e(tmp_path, client):
    import yaml

    from cryptohunter.config import ConfigError, load_thresholds

    cfg = yaml.safe_load(open("config/crypto_hunter.yaml"))
    del cfg["costs"]["taker_fee_bps"]
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ConfigError, match="never assumed zero"):
        load_thresholds(str(p))
    # a tight stop makes the costs a large share of R: gate E fails with both the RR-after-costs and the cost-share sentence
    from cryptohunter.provider.synthetic import SyntheticProvider

    db = _db()
    _wipe(db)
    run = _scan(db, SyntheticProvider())
    btc = _rows(db, run)["BTCUSDT"]
    assert btc.status == "GATE_FAIL" and "RR after costs" in btc.reject_reason and btc.signal_id is None
    e = next(g for g in btc.evidence["gates"]["gates"] if g["gate"].startswith("E"))
    assert e["verdict"] == "FAIL" and e["values"]["cost"]["cost_r"] > 0.35
    db.close()


def test_the_seven_day_report_keeps_resolved_apart_counts_exits_and_excludes_synthetic(client, user_client):
    from cryptohunter.models import ChAlert, ChCandidate, ChScanRun, ChSignal
    from cryptohunter.outcomes import compute_for
    from cryptohunter.readmodel import performance, performance_7d

    db = _db()
    _wipe(db)
    t = NOW - timedelta(hours=2)
    run = ChScanRun(run_id="scan-test-7d", job="scan", session="NEW_YORK", utc_day=date(2026, 10, 21), started_at=NOW - timedelta(hours=3),
                    finished_at=NOW - timedelta(hours=3), status="COMPLETE", counts={"evaluated": 5, "qualified": 2, "rejected_by": {"candle integrity": 1}})
    db.add(run)
    for i, (st, reason) in enumerate((("GATE_FAIL", "gate D volume/liquidity: spread 12 bps > 10"), ("GATE_FAIL", "gate E levels/costs: RR after costs 1.1 < 1.5"),
                                      ("BLOCKED_DATA", "gate A: stale/unknown timeframes ['5m']"), ("MISSED", "price 1 is 0.3 R past the STOP entry"), ("QUALIFIED", ""))):
        db.add(ChCandidate(run_id=run.run_id, symbol=f"R{i}USDT", family="PULLBACK_LIMIT", direction="BUY", status=st, reject_reason=reason, price=10.0, data_ts=t))
    db.commit()

    def mk(sym, **kw):
        c = _cand(sym, kw.pop("direction", "BUY"), kw.pop("order_type", "LIMIT"), 100.0, 100.1, 99.1, 101.1, 102.6, 101.0, t)
        sig, _ = _open(db, c, run_id=run.run_id)
        for k, v in kw.items():
            setattr(sig, k, v)
        db.commit()
        return sig

    win = mk("WINUSDT")
    fill = _B(t + timedelta(minutes=5), 101.0, 101.0, 100.0, 100.5)
    _advance(db, win, [fill, _B(t + timedelta(minutes=10), 100.5, 101.2, 100.4, 101.1), _B(t + timedelta(minutes=15), 101.1, 102.7, 101.0, 102.6)])
    loss = mk("LOSSUSDT")
    _advance(db, loss, [fill, _B(t + timedelta(minutes=10), 100.5, 100.6, 99.0, 99.2)])
    unf = mk("UNFUSDT")
    _advance(db, unf, [_B(t + timedelta(minutes=5 * i), 101.0, 101.5, 100.5, 101.2) for i in range(1, 60)])
    amb = mk("AMBUSDT")
    _advance(db, amb, [_B(t + timedelta(minutes=5), 101.0, 101.0, 98.0, 99.0)])
    wait = mk("WAITUSDT")
    openp = mk("OPENUSDT")
    _advance(db, openp, [fill])
    exp = mk("EXPUSDT")
    exp.evidence = {**exp.evidence, "max_hold_h": 0.5}
    db.commit()
    _advance(db, exp, [fill] + [_B(t + timedelta(minutes=5 * i), 100.5, 100.9, 100.2, 100.7) for i in range(2, 10)])
    syn = mk("SYNUSDT", data_source="synthetic", data_label="SYNTHETIC")
    _advance(db, syn, [fill, _B(t + timedelta(minutes=10), 100.5, 102.7, 100.4, 102.6)])
    db.commit()
    assert (win.status, loss.status, unf.status, amb.status, wait.status, openp.status, exp.status, syn.status) == \
        ("COMPLETED", "COMPLETED", "UNFILLED", "AMBIGUOUS", "NEW", "TRIGGERED", "EXPIRED", "COMPLETED")
    db.add(ChAlert(signal_id=win.signal_id, event_seq=1, kind="NEW", recipient="operator", status="SENT", text="x", cap_day=date(2026, 10, 21)))
    db.add(ChAlert(signal_id=loss.signal_id, event_seq=1, kind="NEW", recipient="operator", status="CAPPED", text="x", cap_day=date(2026, 10, 21)))
    db.commit()
    for s_ in (win, loss, unf, amb, openp, exp, syn):
        compute_for(db, s_, NOW)
    db.commit()
    r = performance_7d(db, NOW)
    q = r["resolved"]
    assert r["label"].startswith("PRELIMINARY") and r["from"] <= "2026-10-21" <= r["to"]
    assert r["signals"]["qualified"] == 7 and r["signals"]["entered"] == 5 and r["signals"]["unfilled"] == 1 and r["signals"]["waiting"] == 1
    assert r["signals"]["open"] == 1 and r["signals"]["ambiguous"] == 1 and r["signals"]["expired_after_entry"] == 1 and r["signals"]["resolved"] == 3
    assert r["signals"]["alerted_operator_sent"] == 1 and r["signals"]["alerts_capped"] == 1
    assert q["n"] == 3 and q["wins"] == 2 and q["losses"] == 1 and q["gross_r"] == round(2.5 - 1.0 + exp.result_r, 2)
    assert q["cost_r_total"] == 0.3 and q["n_with_cost_model"] == 3 and q["net_r"] == round(q["gross_r"] - 0.3, 2)
    assert q["profit_factor"] is None and "≥ 20" in q["profit_factor_note"] and q["max_drawdown_r"] is None
    assert q["by_exit"] == {"EXPIRED_MTM": 1, "SL": 1, "TP2": 1} and q["stop_target_only"]["n"] == 2 and q["stop_target_only"]["win_rate_pct"] == 50.0
    assert q["hits"] == {"TP1": 1, "TP2": 1, "SL": 1, "EXPIRED_MTM": 1}      # the synthetic winner is not counted
    assert r["candidates"]["rejections_by_gate"] == {"gate D volume/liquidity": 1, "gate E levels/costs": 1, "gate A data": 1, "MISSED: past entry": 1}
    assert r["data_quality"]["blocked_data_candidates"] == 1 and r["data_quality"]["rejected_integrity"] == 1 and r["data_quality"]["ambiguous_outcomes"] == 1
    assert "SYNUSDT" not in r["by"]["pair"] and r["by"]["session"]["NEW_YORK"]["resolved"] == 3
    p = performance(db, date(2026, 10, 21), date(2026, 10, 21))
    assert p["total"]["n"] == 3 and p["ambiguous"] == 1 and p["unfilled"] == 1 and p["open"] == 2
    page = user_client.get("/crypto-hunter/performance")
    assert page.status_code == 200 and "Seven-day report" in page.text and "PRELIMINARY" in page.text and "(n=" in page.text
    db.close()


def test_the_global_cap_holds_across_the_scanner_and_duplicates_are_never_sent_twice(client):
    from cryptohunter.alerts import enqueue, scanner_new_today
    from cryptohunter.models import ChAlert, ChSubscription
    from app.models.platform import TelegramSettings

    db = _db()
    _wipe(db)
    t = NOW - timedelta(hours=1)
    s = _settings(new_per_day_scanner=5, daily_cap=5)
    # a subscriber with a verified bot and a higher personal wish: the global cap still wins
    db.query(ChSubscription).delete()
    db.add(ChSubscription(user_id=2, enabled=True, max_per_day=5))
    tg = db.query(TelegramSettings).filter_by(user_id=2).first()
    if tg is None:
        tg = TelegramSettings(user_id=2)
        db.add(tg)
    tg.verified, tg.bot_token_enc, tg.chat_id = True, "enc", "123"
    db.commit()
    sigs = []
    for i in range(7):
        sig, ev = _open(db, _cand(f"C{i}USDT", "BUY", "LIMIT", 100.0, 100.1, 99.1, 101.1, 102.6, 101.0, t + timedelta(minutes=i)), now=NOW + timedelta(minutes=i))
        sig.data_source = "binance"
        db.commit()
        sigs.append((sig, ev))
        enqueue(db, sig, ev, NOW + timedelta(minutes=i), s)
    assert scanner_new_today(db, date(2026, 10, 21)) == 5
    rows = db.query(ChAlert).filter(ChAlert.kind == "NEW").all()
    assert sum(1 for a in rows if a.status == "PENDING") == 10 and sum(1 for a in rows if a.status == "CAPPED") == 4    # 5 setups × 2 recipients; 2 setups × 2 capped
    assert {a.signal_id for a in rows if a.status == "CAPPED"} == {sigs[5][0].signal_id, sigs[6][0].signal_id}
    # the same event enqueued again is a duplicate at the unique key; nothing new is written
    again = enqueue(db, sigs[0][0], sigs[0][1], NOW, s)
    assert again["duplicate"] == 2 and again["pending"] == 0
    # a lifecycle follow-up of an alerted setup rides free of the cap, only to the recipients that hold its NEW row
    sig0 = sigs[0][0]
    ev2 = _advance(db, sig0, [_B(t + timedelta(minutes=5), 101.0, 101.0, 100.0, 100.5)])
    db.commit()
    out = enqueue(db, sig0, ev2, NOW + timedelta(minutes=30), s)
    assert ev2.kind == "TRIGGERED" and out["pending"] == 2 and scanner_new_today(db, date(2026, 10, 21)) == 5
    # a capped setup's follow-up goes nowhere: nobody holds its NEW row
    sig6 = sigs[6][0]
    ev6 = _advance(db, sig6, [_B(t + timedelta(minutes=10), 101.0, 101.0, 100.0, 100.5)])
    db.commit()
    assert enqueue(db, sig6, ev6, NOW + timedelta(minutes=31), s)["pending"] == 0
    db.query(ChSubscription).delete()
    db.commit()
    db.close()


def test_synthetic_rows_never_leave_the_box_and_a_failed_gate_never_alerts(client):
    from cryptohunter.alerts import deliver, enqueue
    from cryptohunter.models import ChAlert, ChSignal
    from cryptohunter.provider.synthetic import SyntheticProvider

    db = _db()
    _wipe(db)
    # the default settings: synthetic never alerted even with an operator channel configured
    run = _scan(db, SyntheticProvider(), settings=_settings(alert_on_synthetic=False))
    assert run.counts["qualified"] >= 2 and run.counts["alerts"]["pending"] == 0 and run.counts["alerts"]["skipped"] >= 2
    for sg in db.query(ChSignal).all():
        assert sg.alert_eligible is False and "synthetic" in sg.alert_block_reason
    # even a row written PENDING by hand is SUPPRESSED at delivery when its source is synthetic
    sg = db.query(ChSignal).first()
    db.add(ChAlert(signal_id=sg.signal_id, event_seq=1, kind="NEW", recipient="operator", status="PENDING", text="x", next_attempt_at=NOW, cap_day=date(2026, 10, 21)))
    db.commit()
    sent = []
    out = deliver(db, NOW, _settings(alert_on_synthetic=False), send=lambda tok, chat, text: sent.append(text) or True)
    assert out["paused"] == 1 and sent == [] and db.query(ChAlert).filter_by(status="SUPPRESSED").count() == 1
    # a GATE_FAIL / CONFLICT_REVIEW / BLOCKED_DATA row never becomes a signal, so it can never enqueue
    rows = _rows(db, run)
    for sym in ("BTCUSDT", "ADAUSDT"):
        assert rows[sym].status in ("GATE_FAIL", "CONFLICT_REVIEW") and rows[sym].signal_id is None
    assert db.query(ChAlert).count() == 1
    db.close()


def test_the_crypto_kill_switch_is_independent_of_stock_hunter_and_the_test_message_is_not_an_alert(client, user_client):
    from cryptohunter.alerts import deliver, enqueue
    from cryptohunter.models import ChAlert, ChControl, ChSubscription
    from stockhunter.models import ShSubscription
    from stockhunter.settings import get_sh_settings

    db = _db()
    _wipe(db)
    t = NOW - timedelta(hours=1)
    sig, ev = _open(db, _cand("KSUSDT", "BUY", "LIMIT", 100.0, 100.1, 99.1, 101.1, 102.6, 101.0, t))
    sig.data_source = "binance"
    db.commit()
    # env switch off: SUPPRESSED rows, nothing sent
    out = enqueue(db, sig, ev, NOW, _settings(alerts_enabled=False))
    assert out["suppressed"] == 1 and out["pending"] == 0
    # operator switch (ch_controls) on: the same, written with a reason by an admin
    db.query(ChAlert).delete()
    db.add(ChControl(key="alerts_paused", value="on", reason="test", actor="test"))
    db.commit()
    assert enqueue(db, sig, ev, NOW, _settings())["suppressed"] == 1
    db.query(ChControl).delete()
    db.query(ChAlert).delete()
    db.commit()
    assert enqueue(db, sig, ev, NOW, _settings())["pending"] == 1
    # Stock Hunter's settings and subscription rows are not read or written by any of it
    sh_before = db.query(ShSubscription).count()
    user_client.post("/crypto-hunter/settings", data={"enabled": "on", "dir_BUY": "on", "max_per_day": "99"})
    sub = db.query(ChSubscription).filter_by(user_id=2).one()
    assert sub.enabled and sub.max_per_day == 5 and db.query(ShSubscription).count() == sh_before      # the ceiling can never be raised
    assert get_sh_settings().new_per_day_scanner == 3 and _settings().new_per_day_scanner == 5
    page = user_client.get("/crypto-hunter/settings")
    assert page.status_code == 200 and "Crypto Settings" in page.text and "Stock" not in page.text.split("<main")[1].split("Crypto Hunter alert subscription")[0][-200:]
    db.query(ChSubscription).delete()
    db.commit()
    db.close()


def test_every_lifecycle_change_survives_a_fresh_session(client):
    from cryptohunter.models import ChSignal, ChSignalEvent

    db = _db()
    _wipe(db)
    t = NOW - timedelta(hours=1)
    sig, _ = _open(db, _cand("PERUSDT", "BUY", "LIMIT", 100.0, 100.1, 99.1, 101.1, 102.6, 101.0, t))
    db.commit()
    sid = sig.signal_id
    _advance(db, sig, [_B(t + timedelta(minutes=5), 101.0, 101.0, 100.0, 100.5)])
    db.commit()
    db.close()
    db = _db()
    s = db.query(ChSignal).filter_by(signal_id=sid).one()
    assert s.status == "TRIGGERED" and s.fill_price == 100.1 and s.entry_state == "TRIGGERED" and (s.entry, s.sl, s.tp1, s.tp2) == (100.1, 99.1, 101.1, 102.6)
    assert [e.kind for e in db.query(ChSignalEvent).filter_by(signal_id=sid).order_by(ChSignalEvent.seq).all()] == ["NEW", "ACTIVE", "TRIGGERED"]
    _advance(db, s, [_B(t + timedelta(minutes=5), 101.0, 101.0, 100.0, 100.5), _B(t + timedelta(minutes=10), 100.5, 102.7, 100.4, 102.6)])
    db.commit()
    db.close()
    db = _db()
    s = db.query(ChSignal).filter_by(signal_id=sid).one()
    assert s.status == "COMPLETED" and s.result_r == 2.5 and (s.entry, s.sl) == (100.1, 99.1) and s.tp1_reached
    assert [e.kind for e in db.query(ChSignalEvent).filter_by(signal_id=sid).order_by(ChSignalEvent.seq).all()] == ["NEW", "ACTIVE", "TRIGGERED", "COMPLETED"]
    db.close()


def test_the_operator_channel_inherits_stock_hunters_env_only_when_its_own_is_empty(client, monkeypatch):
    """2026-10-22 (Shyam): the box already holds a Telegram channel under BB_STOCKHUNTER_TELEGRAM_*; Crypto Hunter uses it
    when its own names are empty, says so, and never when told not to. Values never reach a log: only the SOURCE is named."""
    from cryptohunter.settings import CryptoHunterSettings

    for k in ("BB_CRYPTOHUNTER_TELEGRAM_BOT_TOKEN", "BB_CRYPTOHUNTER_TELEGRAM_CHAT_ID", "BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN", "BB_STOCKHUNTER_TELEGRAM_CHAT_ID"):
        monkeypatch.delenv(k, raising=False)
    assert CryptoHunterSettings().telegram_source == "" and CryptoHunterSettings().telegram_bot_token == ""
    monkeypatch.setenv("BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN", "sh-token")
    monkeypatch.setenv("BB_STOCKHUNTER_TELEGRAM_CHAT_ID", "sh-chat")
    s = CryptoHunterSettings()
    assert (s.telegram_bot_token, s.telegram_chat_id) == ("sh-token", "sh-chat") and s.telegram_source.startswith("inherited from BB_STOCKHUNTER_TELEGRAM_*")
    assert "sh-token" not in s.telegram_source and "sh-chat" not in s.telegram_source
    # half a channel is no channel
    monkeypatch.delenv("BB_STOCKHUNTER_TELEGRAM_CHAT_ID")
    assert CryptoHunterSettings().telegram_bot_token == ""
    monkeypatch.setenv("BB_STOCKHUNTER_TELEGRAM_CHAT_ID", "sh-chat")
    # its own names win
    own = CryptoHunterSettings(telegram_bot_token="ch-token", telegram_chat_id="ch-chat")
    assert own.telegram_chat_id == "ch-chat" and own.telegram_source == "BB_CRYPTOHUNTER_TELEGRAM_*"
    # the opt-out keeps the two channels apart
    assert CryptoHunterSettings(telegram_inherit=False).telegram_bot_token == "" and CryptoHunterSettings(telegram_inherit=False).telegram_source == ""
    # health names the source, not the value
    from cryptohunter.health import service_health
    from cryptohunter.config import load_thresholds
    from tests.test_crypto_hunter_5185 import NOW, _db

    h = service_health(_db(), NOW, s, load_thresholds())
    assert h["operator_channel"] is True and h["operator_channel_source"].startswith("inherited") and "sh-token" not in str(h)


def test_a_pending_card_stays_pending_while_its_window_is_open_and_the_pairs_newest_candle_is_fresh(client):
    """Production 2026-10-22 17:16Z: QNTUSDT was ACTIVE, waiting, window to 17:40Z, and the cards page said "0 pending":
    the card judged the TRIGGER candle's age (216 min) against the 18-min data limit. That limit is for the pair's NEWEST
    stored closed candle (is the data current now?); the plan's own age is information. No lifecycle rule changes."""
    from cryptohunter.clock import aware
    from cryptohunter.models import ChCandle, ChScanRun, ChSignal
    from cryptohunter.provider.synthetic import SyntheticProvider
    from cryptohunter.readmodel import session_cards
    from tests.test_crypto_hunter_5185 import NOW, _db, _scan, _wipe

    db = _db()
    _wipe(db)
    run = _scan(db, SyntheticProvider())
    sig = db.query(ChSignal).filter(ChSignal.status.in_(("NEW", "ACTIVE")), ChSignal.entry_state == "WAITING_FOR_ENTRY").first()
    assert sig is not None and aware(sig.expires_at) > NOW + timedelta(hours=1)
    later = NOW + timedelta(minutes=41)
    row = db.query(ChScanRun).filter_by(run_id=run.run_id).one()
    row.started_at, row.data_ts = later - timedelta(minutes=1), later - timedelta(minutes=1)     # a fresh COMPLETE scan exists
    db.commit()
    # the pair's newest stored candle is 41 min old: NOT pending, and the block names the pair's candle, not the plan
    page = session_cards(db, later)
    card = next(c for c in page["all_cards"] if c["signal_id"] == sig.signal_id)
    assert not card["valid"] and card["pending_block"].startswith("newest closed 5m candle of this pair is") and card["card"]["plan_age_min"] == 41.0
    assert card["card"]["stale_now"] is True and "DATA NOT RELIABLE" in card["card"]["decision"]
    # candles stored up to a minute ago (a later scan did that): the plan is 41 min old, the data is current → PENDING
    last = db.query(ChCandle).filter_by(symbol=sig.symbol, tf="5m").order_by(ChCandle.open_time.desc()).first()
    t0 = aware(last.open_time)
    for k in range(1, 9):
        ot = t0 + timedelta(minutes=5 * k)
        if ot + timedelta(minutes=5) > later:
            break
        vals = {c.name: getattr(last, c.name) for c in ChCandle.__table__.columns if c.name != "id"}
        vals.update(open_time=ot, close_time=ot + timedelta(minutes=5), open=last.close, high=last.close, low=last.close, close=last.close)
        db.add(ChCandle(**vals))
    db.commit()
    page = session_cards(db, later)
    card = next(c for c in page["all_cards"] if c["signal_id"] == sig.signal_id)
    assert card["valid"] and card["pending_block"] == "" and card["card"]["plan_age_min"] == 41.0 and card["card"]["reference_age_min"] <= 6.0
    assert sig.signal_id in {c["signal_id"] for c in page["pending"]} and page["counts"]["pending"] >= 1
    # the window still ends the card: at the deadline it is no longer pending whatever the data age
    page = session_cards(db, aware(sig.expires_at) + timedelta(minutes=1))
    card = next(c for c in page["all_cards"] if c["signal_id"] == sig.signal_id)
    assert not card["valid"]
    db.close()

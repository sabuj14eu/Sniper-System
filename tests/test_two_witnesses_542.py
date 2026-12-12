"""v5.42 — the bot side's answers of 15 Sep change four rulers.

1. v7's verdict and v18's verdict on one Pine id are two arms, never a
   duplicate: dimension 4 keys by system.
2. v18 stops are computed with an ATR pad and never equal the print:
   dimension 5 compares the broker stop with exec_sl when the mirror
   carries it, and says "printed stop" only when it does not.
3. Two broker rows for one ticket under two users is the v5.23 twin
   shape, named once — not two stop findings.
4. A re-posted close flagged exec_update is a NEW row (append-only);
   readers take the newest, so exec_sl appears without overwriting.
5. The hit check places close_price against the printed levels and
   replays the executor's own levels, so ladder-vs-print reads AGREE.
"""
from datetime import datetime, timedelta, timezone

from tests.test_soak_530 import _key, _signal, _trade

H = {"X-Brain-Secret": "test-brain-secret"}


def _decision(client, sid, system, status, symbol="TWGOLD"):
    r = client.post("/webhooks/brain/decision", headers=H, json={
        "signal_id": sid, "system": system, "symbol": symbol, "direction": "BUY",
        "status": status, "reason": "fixture"})
    assert r.status_code == 200, r.text


def test_two_arms_on_one_pine_id_are_not_a_duplicate(client):
    from app.database import SessionLocal
    from app.services.soak import dim_duplicates, soak_window

    _decision(client, "TW-ARMS", "v7", "rejected")
    _decision(client, "TW-ARMS", "v18", "rejected")          # the other arm's word
    _decision(client, "TW-TWICE", "v7", "ignored")
    _decision(client, "TW-TWICE", "v7", "ignored")           # the same arm, twice
    db = SessionLocal()
    try:
        d = dim_duplicates(db, soak_window(db))
        refs = [f["ref"] for f in d["findings"] if f["kind"] == "duplicate_decision"]
        assert not any("TW-ARMS" in r for r in refs)
        assert "TW-TWICE (v7)" in refs
    finally:
        db.close()


def test_stop_is_compared_with_exec_sl_when_sent_and_with_the_print_only_when_not(client, user_client):
    from app.database import SessionLocal
    from app.services.soak import dim_stops, soak_window

    key = _key(user_client)
    # printed 99.0, executor placed 98.0 (ATR pad), broker holds 98.0 → no finding
    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": "TW-XSL", "system": "v18", "symbol": "TWETH", "direction": "BUY",
        "entry": 100.0, "sl": 99.0, "tp1": 103.0, "status": "approved",
        "exec_sl": 98.0, "exec_tp": 102.5})
    assert r.status_code == 200
    _trade(user_client, key, "TW-T1", "TWETH", "BUY", signal_id="TW-XSL", sl=98.0)
    # printed 99.0, executor placed 98.0, broker holds 97.0 → widened vs the EXECUTOR stop
    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": "TW-XSL2", "system": "v18", "symbol": "TWETH", "direction": "BUY",
        "entry": 100.0, "sl": 99.0, "tp1": 103.0, "status": "approved", "exec_sl": 98.0})
    _trade(user_client, key, "TW-T2", "TWETH", "BUY", signal_id="TW-XSL2", sl=97.0)
    # no exec_sl sent → compared with the print, and the detail says so
    _signal(client, "TW-PRINT", "TWETH", "BUY", sl=99.0)
    _trade(user_client, key, "TW-T3", "TWETH", "BUY", signal_id="TW-PRINT", sl=98.0)
    db = SessionLocal()
    try:
        d = dim_stops(db, soak_window(db))
        by = {f["ref"]: f for f in d["findings"]}
        assert not any("TW-T1" in r for r in by)
        w2 = next(f for r, f in by.items() if "TW-T2" in r)
        assert w2["kind"] == "stop_widened" and "executor stop (exec_sl) 98.0" in w2["detail"]
        w3 = next(f for r, f in by.items() if "TW-T3" in r)
        assert "printed stop" in w3["detail"] and "no exec_sl" in w3["detail"]
    finally:
        db.close()


def test_one_ticket_under_two_users_is_named_once_as_a_twin(client, user_client):
    from app.database import SessionLocal
    from app.models.platform import ApiKey
    from app.models.trading import MT5Account
    from app.models.user import User
    from app.security import generate_api_key, hash_password
    from app.services.soak import dim_stops, soak_window

    key1 = _key(user_client)
    _signal(client, "TW-TWIN", "TWSILV", "SELL", sl=101.0)
    _trade(user_client, key1, "TW-TK", "TWSILV", "SELL", signal_id="TW-TWIN", sl=102.0)  # widened
    db = SessionLocal()
    try:
        # v5.223: an API key works only for an APPROVED account, so the second
        # writer in this scenario is one — stated here, not assumed by a default.
        u2 = User(email="twin2@example.com", password_hash=hash_password("twin2pass"), name="Twin 2",
                  referral_code="reftwin2", approval_status="APPROVED")
        db.add(u2)
        db.flush()
        db.add(MT5Account(user_id=u2.id, broker="IC", server="Demo", login="52901228", status="active"))
        full, prefix, key_hash = generate_api_key()
        db.add(ApiKey(user_id=u2.id, label="twin", prefix=prefix, key_hash=key_hash,
                      permissions=["read", "write"]))
        db.commit()
    finally:
        db.close()
    r = client.post("/api/v1/heartbeat/trade", headers={"Authorization": f"Bearer {full}"},
                    json={"account_login": "52901228", "ticket": "TW-TK", "symbol": "TWSILV",
                          "direction": "SELL", "lots": 0.1, "entry_price": 100.0, "sl": 102.0,
                          "tp": 97.0, "signal_id": "TW-TWIN"})
    assert r.status_code == 200, r.text
    db = SessionLocal()
    try:
        d = dim_stops(db, soak_window(db))
        twins = [f for f in d["findings"] if f["kind"] == "trade_twin_across_users" and "TW-TK" in f["ref"]]
        stops = [f for f in d["findings"] if f["kind"] == "stop_widened" and "TW-TK" in f["ref"]]
        assert len(twins) == 1 and "two writers" in twins[0]["detail"]
        assert len(stops) == 1                                   # once, not twice
    finally:
        db.close()


def test_an_exec_update_repost_is_a_new_row_and_readers_take_the_newest(client):
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent, Signal
    from app.services.soak import _executor_word

    _signal(client, "TW-UPD", "TWBTC", "SELL", sl=101.0)
    base = {"kind": "executor_outcome", "signal_id": "TW-UPD", "system": "v18", "symbol": "TWBTC",
            "direction": "SELL", "status": "executed", "executor_status": "closed",
            "ticket": "555001", "executor_account": "52901228", "outcome": "TP",
            "pnl_net": 3.1, "exit_reason": "take_profit", "closed_at": "2026-09-15T12:00:00Z",
            "ts": "2026-09-15T11:00:00Z"}
    def _n():
        db = SessionLocal()
        try:
            return db.query(DecisionEvent).filter_by(signal_ref="TW-UPD").count()
        finally:
            db.close()
    n0 = _n()                                                       # the signal ingest's own row(s)
    assert client.post("/webhooks/brain/decision", headers=H, json=base).json()["stored"] == 1
    assert client.post("/webhooks/brain/decision", headers=H, json=base).json()["skipped"] == 1
    upd = {**base, "exec_update": True, "exec_sl": 101.8, "exec_tp": 97.4, "close_price": 97.41}
    assert client.post("/webhooks/brain/decision", headers=H, json=upd).json() == {"ok": True, "stored": 1, "skipped": 0}
    assert client.post("/webhooks/brain/decision", headers=H, json=upd).json()["skipped"] == 1
    db = SessionLocal()
    try:
        assert _n() == n0 + 2                                       # a new row, never an overwrite
        sig = db.query(Signal).filter_by(signal_id="TW-UPD").first()
        w = _executor_word(db, sig)
        assert w["exec_sl"] == "101.8" and w["exec_tp"] == "97.4" and w["close_price"] == "97.41"
        assert w["outcome"] == "TP"
    finally:
        db.close()


def test_hit_check_places_the_close_and_reads_ladder_vs_print_as_agree(client):
    from app.database import SessionLocal
    from app.models.trading import Candle
    from scripts.signal_hit_check import close_placement, run

    assert close_placement("BUY", 100.0, 99.0, 102.0, 101.95) == "AT_TP1"
    assert close_placement("BUY", 100.0, 99.0, 102.0, 99.05) == "AT_SL"
    assert close_placement("SELL", 100.0, 101.0, 98.0, 99.0) == "BETWEEN"
    assert close_placement("SELL", 100.0, 101.0, 98.0, 101.5) == "BEYOND_SL"
    assert close_placement("BUY", 100.0, 99.0, 102.0, None) == ""
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    t0 = (now - timedelta(hours=6)).replace(minute=(now.minute // 15) * 15)
    # printed: entry 100, sl 99, tp1 102.  executor placed sl 98.5, tp 101 (ladder).
    # candles: fill, dip to 98.8 (printed SL hit, executor SL not), then 101.2 (executor TP hit)
    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": "TW-LADDER", "system": "v18", "symbol": "TWLAD", "direction": "BUY",
        "entry": 100.0, "sl": 99.0, "tp1": 102.0, "status": "approved", "fired_at": t0.isoformat(),
        "ticket": "555002", "executor_account": "52901228", "outcome": "TP",
        "exec_sl": 98.5, "exec_tp": 101.0, "close_price": 101.0})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        for i, (lo, hi) in enumerate([(99.9, 100.4), (98.8, 100.1), (100.0, 101.2)], start=1):
            db.add(Candle(symbol="TWLAD", tf="15m", ts=t0 + timedelta(minutes=15 * i),
                          open=lo, high=hi, low=lo, close=hi, source="test"))
        db.commit()
        rep = run(db, now=now + timedelta(minutes=1), days=1)
        row = next(x for x in rep["rows"] if x["signal_id"] == "TW-LADDER")
        assert row["candle_outcome"] == "SL"                      # the PRINT's stop was hit
        assert row["exec_candle_outcome"] == "TP1"                # the executor's levels won
        assert row["verdict"] == "AGREE" and "ladder vs print" in row["note"]
        assert row["close_at"] == "BETWEEN"
    finally:
        db.close()


# ---- v5.44 ----

def test_exec_update_rows_are_counted_apart_never_as_duplicate_outcomes(client):
    from app.database import SessionLocal
    from app.services.soak import dim_duplicates, soak_window

    _signal(client, "TW-UPD2", "TWXRP", "BUY", sl=99.0)
    base = {"kind": "executor_outcome", "signal_id": "TW-UPD2", "system": "v18", "symbol": "TWXRP",
            "direction": "BUY", "status": "executed", "executor_status": "closed", "ticket": "555010",
            "executor_account": "52901228", "outcome": "SL", "ts": "2026-09-15T11:00:00Z"}
    assert client.post("/webhooks/brain/decision", headers=H, json=base).json()["stored"] == 1
    upd = {**base, "exec_update": True, "exec_sl": 98.6, "exec_tp": 103.2}
    assert client.post("/webhooks/brain/decision", headers=H, json=upd).json()["stored"] == 1
    db = SessionLocal()
    try:
        d = dim_duplicates(db, soak_window(db))
        assert not any(f["kind"] == "duplicate_outcome" and "555010" in f["ref"] for f in d["findings"])
        assert "exec_update rows (placed levels re-posted" in d["detail"]
    finally:
        db.close()


def test_a_v7_decision_id_makes_a_re_post_one_row_and_a_new_evaluation_two(client):
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent

    row = {"signal_id": "TW-DID", "system": "v7", "symbol": "TWGOLD", "direction": "SELL",
           "status": "ignored", "reason": "grade D below threshold", "ts": "2026-09-15T09:00:00Z",
           "decision_id": "a1b2c3d4e5f60718"}
    assert client.post("/webhooks/brain/decision", headers=H, json=row).json()["stored"] == 1
    assert client.post("/webhooks/brain/decision", headers=H, json=row).json()["skipped"] == 1   # same record
    again = {**row, "ts": "2026-09-15T09:00:11Z", "decision_id": "0918f6e5d4c3b2a1"}          # evaluated again
    assert client.post("/webhooks/brain/decision", headers=H, json=again).json()["stored"] == 1
    db = SessionLocal()
    try:
        assert db.query(DecisionEvent).filter_by(signal_ref="TW-DID").count() == 2
    finally:
        db.close()

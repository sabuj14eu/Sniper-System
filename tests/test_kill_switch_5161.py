"""v5.161 — the kill-switch card: shows and counts, never clears.

The laws under test:
- the VPS heartbeat's `executor_health` is kept as ONE ROW PER CHANGE of the
  guard state in executor_states (the trip ledger); a repeat bumps last_seen_at;
- the card reads KILLED / LIVE with the trip's kind, reason, since and standing
  hours; a stale health is UNKNOWN with its age, never a live word;
- a daily-loss trip lists the account's closed tickets of that UTC day (the
  "why") and says whether the executor build re-arms itself or needs a hand;
- v7's account reads v7's own heartbeat (hard_stopped) — its reset is v7's;
- an account with no health reported is UNKNOWN with the reporter setting named;
- the dashboard renders the card; nothing on it posts anywhere.
"""
from datetime import timedelta

from app.database import SessionLocal
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}


def _key(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "ks61", "permissions": "write"},
                         follow_redirects=False)
    return {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}


def _account(db, login, name):
    from app.models.trading import MT5Account
    from app.models.user import User

    uid = db.query(User).filter_by(phone="+10000000001").first().id      # the user_client logs in as the demo user
    acc = MT5Account(user_id=uid, broker="demo", server="d1", login=login, account_name=name, status="active",
                     last_heartbeat_at=utcnow())
    db.add(acc)
    db.commit()
    return uid, acc


def _clean(db, *logins):
    from app.models.platform import ExecutorState
    from app.models.trading import BrainArtifact, MT5Account, Trade

    for lg in logins:
        for a in db.query(MT5Account).filter_by(login=lg).all():
            db.query(Trade).filter_by(account_id=a.id).delete()
            db.delete(a)
        db.query(ExecutorState).filter_by(account_login=lg).delete()
    db.query(BrainArtifact).filter(BrainArtifact.kind == "v7_heartbeat",
                                   BrainArtifact.payload["account_login"].as_string() == "KS61V7").delete(synchronize_session=False)
    db.commit()


def _health(**over):
    base = {"kill_switch": True, "kill_reason": "daily loss limit hit (-3.10% <= -3.0%)", "account_login": "KS61",
            "global_stop": "CLEAR", "trades_today": 3, "pnl_pct_today": -3.1, "git_commit": "abc1234",
            "service_version": "executor-ic-markets", "mt5_connected": True}
    base.update(over)
    return base


def test_the_ledger_keeps_one_row_per_change_and_the_card_reads_it(user_client):
    from app.models.platform import ExecutorState
    from app.models.trading import Trade
    from app.services.kill_switch import card

    db = SessionLocal()
    _clean(db, "KS61")
    try:
        uid, acc = _account(db, "KS61", "v18 executor (test)")
        h = _key(user_client)
        for _ in range(2):      # the same state twice: one row, bumped
            assert user_client.post("/api/v1/heartbeat/vps", headers=h,
                                    json={"executor_health": _health()}).status_code == 200
        rows = db.query(ExecutorState).filter_by(account_login="KS61").order_by(ExecutorState.id).all()
        assert len(rows) == 1 and rows[0].kill_switch and rows[0].kill_kind == "daily_loss"
        assert rows[0].last_seen_at >= rows[0].first_seen_at
        # the closed loser of that UTC day is the "why" — closed inside TODAY's UTC day even when the
        # suite runs in the first hour after midnight (5.173: "now − 1h" fell on yesterday at 00:40Z)
        t_close = utcnow() - timedelta(hours=1)
        if t_close.date() != utcnow().date():
            t_close = utcnow().replace(hour=0, minute=5, second=0, microsecond=0)
        db.add(Trade(user_id=uid, account_id=acc.id, symbol="GOLD", direction="SELL", lots=0.1, entry_price=4150.0,
                     exit_price=4160.0, status="closed", ticket="KS61-L1", profit=-41.14,
                     open_time=t_close - timedelta(hours=2), close_time=t_close))
        db.commit()
        db.expire_all()
        c = card(db, acc, utcnow())
        assert c["state"] == "KILLED" and c["kind"] == "daily_loss" and c["kind_label"] == "daily loss cap"
        assert c["fresh"] and c["standing_h"] is not None and c["since"] is not None
        assert "never re-arms" in c["rearm"] and "by hand" in c["rearm"]       # this build publishes no kill_kind
        assert [w["ticket"] for w in c["why"]] == ["KS61-L1"] and c["why"][0]["profit"] == -41.14
        assert c["ledger"]["trips"] == 1 and c["ledger"]["by_kind"] == {"daily loss cap": 1}
        assert "never clears" in c["authority"]
        # the executor re-arms (kill false) → a second row; the card reads LIVE
        assert user_client.post("/api/v1/heartbeat/vps", headers=h, json={"executor_health": _health(
            kill_switch=False, kill_reason="", kill_kind="", kill_rearmed_at="2026-10-21T00:00:00+00:00")}).status_code == 200
        db.expire_all()
        assert db.query(ExecutorState).filter_by(account_login="KS61").count() == 2
        c = card(db, acc, utcnow())
        assert c["state"] == "LIVE" and c["reason"] == "" and c["ledger"]["trips"] == 1
        # a drift trip from the re-arm build: kind published, waits for a person
        assert user_client.post("/api/v1/heartbeat/vps", headers=h, json={"executor_health": _health(
            kill_reason="reconciliation: 1 MT5 position not in the book", kill_kind="drift",
            kill_tripped_at="2026-10-20T12:00:00+00:00")}).status_code == 200
        db.expire_all()
        c = card(db, acc, utcnow())
        assert c["state"] == "KILLED" and c["kind"] == "drift" and "waits for a person" in c["rearm"]
        assert c["ledger"]["trips"] == 2 and c["ledger"]["by_kind"]["reconciliation drift"] == 1
        # a stale health is UNKNOWN with its age — never a live KILLED
        c = card(db, acc, utcnow() + timedelta(minutes=30))
        assert c["state"] == "UNKNOWN" and "it read KILLED then" in c["note"] and c["age_min"] >= 30
        # the dashboard renders it, and renders nothing that posts
        r = user_client.get(f"/dashboard?account={acc.id}")
        assert r.status_code == 200 and "KILL SWITCH" in r.text and "reconciliation: 1 MT5 position" in r.text
        assert "never clears a switch" in r.text
    finally:
        _clean(db, "KS61")
        db.close()


def test_an_unreadable_executor_is_a_reported_fact_not_live(user_client):
    from app.services.kill_switch import card

    db = SessionLocal()
    _clean(db, "KS61E")
    try:
        _, acc = _account(db, "KS61E", "v18 executor (test)")
        h = _key(user_client)
        assert user_client.post("/api/v1/heartbeat/vps", headers=h, json={
            "executor_health_error": "http://127.0.0.1:8080/health: connection refused"}).status_code == 200
        c = card(db, acc, utcnow())
        # the error row carries no login, so this account reads: nothing reported for its login
        assert c["state"] == "UNKNOWN" and "BB_EXECUTOR_HEALTH_URL" in c["note"]
    finally:
        _clean(db, "KS61E")
        db.close()


def test_v7s_account_reads_v7s_own_hard_stop(client, user_client):
    from app.services.kill_switch import card

    db = SessionLocal()
    _clean(db, "KS61V7")
    try:
        _, acc = _account(db, "KS61V7", "v7 bot (test)")
        r = client.post("/webhooks/brain/artifact", headers=H, json={
            "kind": "v7_heartbeat", "system": "v7", "title": "v7 heartbeat", "paused": False, "bridge_ok": True,
            "balance": 1000.0, "hard_stopped": True, "account_login": "KS61V7"})
        assert r.status_code == 200, r.text
        c = card(db, acc, utcnow())
        assert c["state"] == "KILLED" and c["kind"] == "v7_hard_stop" and "v7" in c["source"]
        assert "Contabo" in c["manual_reset"]
    finally:
        _clean(db, "KS61V7")
        db.close()

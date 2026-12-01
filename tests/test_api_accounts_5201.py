"""v5.201 — the read API hands over ONE ROW PER MT5 ACCOUNT, and a trade row
names the ticket, the account and the signal it was attributed to.

Why: `/api/v1/portfolio` is a sum over every account of the user. That is a
total, and a reader that must never mix a demo account with a live one
cannot use a total. And `trades.signal_id` — the join attribution-v1 keeps —
had no way out through the API, so an API reader could not say which broker
trade belonged to which decision.

What is tested is mostly what these must NOT do: not sum, not leak a
credential, not show another user's account, not infer a link, not write.
"""
from __future__ import annotations

from datetime import timedelta

import pytest

from app.database import SessionLocal
from app.models.trading import MT5Account, Signal, Trade
from app.models.user import User, utcnow

LOGINS = ("5201001", "5201002")
SIGNAL = "T5201-SIG-1"


@pytest.fixture(scope="module")
def api(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "accounts-5201", "permissions": ""}, follow_redirects=False)
    return {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}


@pytest.fixture(scope="module")
def rows(user_client):
    """Two accounts for the demo user (one online, one silent), one for another
    user, and two trades on the first: one attributed to a signal, one not."""
    db = SessionLocal()
    me = db.query(User).filter_by(phone="+10000000001").first()
    other = db.query(User).filter(User.id != me.id).order_by(User.id).first()
    now = utcnow()
    a1 = MT5Account(user_id=me.id, broker="Broker One", server="One-Demo", login=LOGINS[0], status="active", currency="USD",
                    balance=1000.0, equity=1010.5, free_margin=900.0, floating_pnl=10.5, last_heartbeat_at=now,
                    password_enc="SECRET-ENC", password_kind="investor")
    a2 = MT5Account(user_id=me.id, broker="Broker Two", server="Two-Live", login=LOGINS[1], status="active", currency="EUR",
                    balance=2000.0, equity=1990.0, free_margin=1500.0, floating_pnl=-10.0,
                    last_heartbeat_at=now - timedelta(hours=2))
    theirs = MT5Account(user_id=other.id, broker="Other", server="Other", login="5201999", balance=777.0, equity=777.0)
    sig = Signal(signal_id=SIGNAL, system="v18", symbol="GOLD", direction="BUY", status="executed",
                 reason="t5201 reason", market_structure="HH/HL", outcome="open")
    db.add_all([a1, a2, theirs, sig])
    db.flush()
    db.add_all([
        Trade(user_id=me.id, account_id=a1.id, signal_id=sig.id, ticket="T5201-1", symbol="GOLD", direction="BUY",
              lots=0.1, entry_price=100.0, status="open", comment="BS_t5201", open_time=now),
        Trade(user_id=me.id, account_id=a1.id, ticket="T5201-2", symbol="GOLD", direction="SELL", lots=0.1,
              entry_price=101.0, status="pending", open_time=now - timedelta(minutes=1)),
        Trade(user_id=other.id, account_id=theirs.id, ticket="T5201-9", symbol="GOLD", direction="BUY", lots=0.1,
              entry_price=1.0, status="open", open_time=now),
    ])
    db.commit()
    yield
    db.query(Trade).filter(Trade.ticket.in_(("T5201-1", "T5201-2", "T5201-9"))).delete(synchronize_session=False)
    db.query(MT5Account).filter(MT5Account.login.in_(LOGINS + ("5201999",))).delete(synchronize_session=False)
    db.query(Signal).filter_by(signal_id=SIGNAL).delete()
    db.commit()
    db.close()


class TestAuthentication:
    def test_no_key_is_denied(self, user_client):
        assert user_client.get("/api/v1/accounts").status_code == 401

    def test_a_bad_key_is_denied(self, user_client):
        assert user_client.get("/api/v1/accounts", headers={"Authorization": "Bearer bb_not_a_real_key"}).status_code == 401

    def test_a_read_only_key_is_enough(self, user_client, api):
        assert user_client.get("/api/v1/accounts", headers=api).status_code == 200


class TestAccounts:
    def test_one_row_per_account_with_the_stored_columns_never_summed(self, user_client, api, rows):
        mine = {a["login"]: a for a in user_client.get("/api/v1/accounts", headers=api).json() if a["login"] in LOGINS}
        assert set(mine) == set(LOGINS)
        a1, a2 = mine[LOGINS[0]], mine[LOGINS[1]]
        assert (a1["broker"], a1["server"], a1["currency"], a1["platform"]) == ("Broker One", "One-Demo", "USD", "mt5")
        assert (a1["balance"], a1["equity"], a1["free_margin"], a1["floating_pnl"]) == (1000.0, 1010.5, 900.0, 10.5)
        assert (a2["balance"], a2["equity"], a2["currency"]) == (2000.0, 1990.0, "EUR")

    def test_online_is_a_fresh_heartbeat(self, user_client, api, rows):
        mine = {a["login"]: a for a in user_client.get("/api/v1/accounts", headers=api).json()}
        assert mine[LOGINS[0]]["online"] is True and mine[LOGINS[1]]["online"] is False     # 2h silent: status "active" is not online
        assert mine[LOGINS[0]]["last_heartbeat"] and mine[LOGINS[1]]["status"] == "active"

    def test_another_users_account_never_appears(self, user_client, api, rows):
        assert "5201999" not in {a["login"] for a in user_client.get("/api/v1/accounts", headers=api).json()}

    def test_no_credential_and_nothing_the_platform_does_not_store(self, user_client, api, rows):
        r = user_client.get("/api/v1/accounts", headers=api)
        assert "SECRET-ENC" not in r.text
        for a in r.json():
            assert not {"password_enc", "password_kind", "password"} & set(a)
            # v5.213 (change B, approved 2026-11-21): the three keys are now PRESENT and carry what a
            # reporter sent — null until one has. The intent this line always had is unchanged: nothing
            # is guessed, and no derived word (is_demo) is offered. Until 5.213 the keys were absent.
            assert {"trade_mode", "margin", "margin_level"} <= set(a) and "is_demo" not in a
            if a["login"] in LOGINS:               # no reporter has ever reported on these two
                assert (a["trade_mode"], a["margin"], a["margin_level"]) == (None, None, None)

    def test_portfolio_is_still_the_total(self, user_client, api, rows):
        accs = user_client.get("/api/v1/accounts", headers=api).json()
        pf = user_client.get("/api/v1/portfolio", headers=api).json()
        assert pf["accounts"] == len(accs) and pf["balance"] == round(sum(a["balance"] for a in accs), 2)

    def test_get_changes_nothing(self, user_client, api, rows):
        db = SessionLocal()
        before = [(a.id, a.balance, a.equity, a.last_heartbeat_at, a.status) for a in db.query(MT5Account).order_by(MT5Account.id)]
        db.close()
        for _ in range(3):
            user_client.get("/api/v1/accounts", headers=api)
            user_client.get("/api/v1/trades", headers=api)
        db = SessionLocal()
        after = [(a.id, a.balance, a.equity, a.last_heartbeat_at, a.status) for a in db.query(MT5Account).order_by(MT5Account.id)]
        db.close()
        assert before == after


class TestTradeAndSignalRows:
    def test_trade_rows_name_ticket_account_and_the_attributed_signal(self, user_client, api, rows):
        t = {x["ticket"]: x for x in user_client.get("/api/v1/trades?limit=200", headers=api).json() if x.get("ticket")}
        assert t["T5201-1"]["account_login"] == LOGINS[0] and t["T5201-1"]["signal_id"] == SIGNAL and t["T5201-1"]["comment"] == "BS_t5201"
        # an unattributed row says so: the link is read, never inferred from symbol and direction
        assert t["T5201-2"]["signal_id"] is None and t["T5201-2"]["account_login"] == LOGINS[0] and t["T5201-2"]["comment"] is None
        assert "T5201-9" not in t                                   # another user's trade

    def test_the_old_trade_keys_are_all_still_there(self, user_client, api, rows):
        row = user_client.get("/api/v1/trades?status=open&limit=200", headers=api).json()[0]
        assert {"id", "symbol", "direction", "lots", "entry", "exit", "sl", "tp", "status", "profit", "session",
                "open_time", "close_time"} <= set(row)

    def test_signal_rows_carry_reason_structure_and_outcome(self, user_client, api, rows):
        s = next(x for x in user_client.get("/api/v1/signals?limit=200", headers=api).json() if x["signal_id"] == SIGNAL)
        assert (s["reason"], s["market_structure"], s["outcome"]) == ("t5201 reason", "HH/HL", "open")
        assert {"signal_id", "system", "symbol", "tf", "direction", "entry", "sl", "tp1", "tp2", "rr", "grade", "status",
                "confidence", "council", "created_at"} <= set(s)

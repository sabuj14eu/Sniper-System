"""A stand-in for the Windows bridge, for the Trading Terminal's platform tests (v5.306).

It speaks the bridge wire of `docs/TRADING_TERMINAL_CONTRACT.md` through the test client. Every price and balance in
it is MADE UP for the test; nothing here is market data. The real bridge and its own tests against a fake
MetaTrader are `agents/terminal_bridge/` and `tests/test_tt_bridge_5306.py`.
"""
from __future__ import annotations

import base64
import os

BRIDGE = "/webhooks/tt/bridge"
PREFIX = "/trading-terminal"
HDR = {"X-TT": "1"}


def fake_key() -> str:
    """65 bytes shaped like an uncompressed P-256 point. The platform never does arithmetic on it."""
    return base64.b64encode(b"\x04" + os.urandom(64)).decode()


def fake_sealed() -> str:
    """A blob in the sealed FORM (the platform cannot open a real one either)."""
    b = lambda n: base64.b64encode(os.urandom(n)).decode()  # noqa: E731
    return f"tt1.{b(65)}.{b(12)}.{b(80)}"


SPEC = {  # made-up contract rules, shaped like the broker's
    "XAUUSD": {"digits": 2, "point": 0.01, "tick_size": 0.01, "tick_value": 1.0, "tick_value_loss": 1.0, "tick_value_profit": 1.0, "contract_size": 100,
               "volume_min": 0.01, "volume_max": 50.0, "volume_step": 0.01, "stops_level": 0, "freeze_level": 0, "filling_mode": 2, "trade_mode": 4,
               "margin_1lot_buy": 800.0, "margin_1lot_sell": 800.0},
    "EURUSD": {"digits": 5, "point": 0.00001, "tick_size": 0.00001, "tick_value": 1.0, "tick_value_loss": 1.0, "tick_value_profit": 1.0, "contract_size": 100000,
               "volume_min": 0.01, "volume_max": 100.0, "volume_step": 0.01, "stops_level": 10, "freeze_level": 0, "filling_mode": 1, "trade_mode": 4,
               "margin_1lot_buy": 200.0, "margin_1lot_sell": 200.0},
}
QUOTES = {"XAUUSD": {"bid": 2000.00, "ask": 2000.20, "last": 2000.1, "time": 1_800_000_000, "time_msc": 1_800_000_000_000, "age_s": 0.4, "spread_points": 20.0},
          "EURUSD": {"bid": 1.10000, "ask": 1.10010, "last": 1.1, "time": 1_800_000_000, "time_msc": 1_800_000_000_000, "age_s": 0.2, "spread_points": 10.0}}


def account(trade_mode: int = 0, **kw) -> dict:
    a = {"login": 1, "trade_mode": trade_mode, "name": "Test Person", "server": "TEST-Server", "company": "TEST BROKER (made up)", "currency": "USD",
         "leverage": 100, "balance": 10000.0, "equity": 10000.0, "margin": 0.0, "margin_free": 10000.0, "margin_level": None, "profit": 0.0, "credit": 0.0,
         "trade_allowed": True, "trade_expert": True}
    a.update(kw)
    return a


class FakeBridge:
    def __init__(self, client, token: str, key: str | None = None):
        self.c, self.token, self.key = client, token, key or fake_key()
        self.seq = 0

    def post(self, door: str, body: dict):
        return self.c.post(f"{BRIDGE}/{door}", json=body, headers={"Authorization": f"Bearer {self.token}"})

    def hello(self, **kw):
        return self.post("hello", {"version": "test", "host": "TESTBOX", "public_key": self.key, "simulated": False, "python": "3", "mt5_package": "fake", **kw})

    def sync(self, workers: dict | None = None):
        return self.post("sync", {"workers": workers or {}})

    def state(self, account_id: int, cred_revision: int = 1, **parts):
        """A full, live state unless parts say otherwise. Pass `account=None` etc. to leave a part out."""
        self.seq += 1
        body = {"account_id": account_id, "cred_revision": cred_revision, "seq": self.seq, "full": True,
                "conn": {"status": "connected", "detail": "", "terminal_connected": True, "trade_allowed": True, "ping_ms": 20},
                "account": account(), "positions": [], "orders": [], "quotes": {k: dict(v) for k, v in QUOTES.items()},
                "symbols": {k: dict(v) for k, v in SPEC.items()}, "deals": [], "hist_orders": [], "server_now": 1_800_000_000}
        body.update(parts)
        return self.post("state", {k: v for k, v in body.items() if v is not None})

    def result(self, account_id: int, command_id: int, outcome: str = "done", **kw):
        body = {"account_id": account_id, "command_id": command_id, "outcome": outcome, "retcode": 10009 if outcome == "done" else None,
                "retcode_name": "DONE" if outcome == "done" else "", "comment": "", "order": 9001, "deal": 9002, "price": 2000.20, "volume": 0.1,
                "bid": 2000.0, "ask": 2000.2, "guard": None, "latency_ms": 35, "request": {}}
        body.update(kw)
        return self.post("result", body)


def switch_on(admin_client, execution: bool = True) -> None:
    for key, on in (("trading_terminal", True), ("trading_terminal_execution", execution)):
        r = admin_client.post(f"{PREFIX}/flags", json={"key": key, "on": on}, headers=HDR)
        assert r.status_code == 200 and r.json()["ok"], r.text


def enrol(admin_client, name: str = "test bridge") -> tuple[FakeBridge, int]:
    """A bridge, enrolled, greeted, and its key confirmed by the admin. Returns (bridge, bridge_id)."""
    r = admin_client.post(f"{PREFIX}/bridges/new", json={"name": name}, headers=HDR).json()
    assert r["ok"], r
    fb = FakeBridge(admin_client, r["token"])
    h = fb.hello().json()
    assert h["key_status"] == "awaiting_confirmation", h
    ok = admin_client.post(f"{PREFIX}/bridges/{r['bridge']['id']}/confirm", json={"fingerprint": h["fingerprint"]}, headers=HDR).json()
    assert ok["ok"], ok
    return fb, r["bridge"]["id"]


def add_account(client, bridge_id: int, fingerprint: str, login: str = "70001", server: str = "TEST-Server", claimed: str = "demo") -> dict:
    r = client.post(f"{PREFIX}/accounts/add", json={"label": "t", "broker": "Test Broker", "server": server, "login": login, "claimed_type": claimed,
                                                    "bridge_id": bridge_id, "sealed": fake_sealed(), "fp": fingerprint}, headers=HDR).json()
    assert r["ok"], r
    return r["account"]

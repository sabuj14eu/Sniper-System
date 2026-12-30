"""5.310 — the Trading Terminal's Market Watch speaks the BROKER'S names, and follows the platform's assets.

Seen on the real account on 30 Dec 2026: eight of nine default rows had quotes and `US100` had none for ever, because
IC Markets calls that index `USTEC`. Shyam: "if you update USTEC then can update. before i think automatic come all
signalmash asset here." So: a watched name the broker does not offer is replaced by the broker's own name for the same
asset when one is known and offered, and a list nobody has edited follows the assets the platform holds candles for.
Nothing here is order code: it decides which names are quoted and shown.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.services.tt import core
from app.services.tt import watch as W
from tests._tt_fake import HDR, PREFIX, QUOTES, add_account, enrol, switch_on

OFFERED = {"XAUUSD", "XAGUSD", "EURUSD", "GBPUSD", "USDJPY", "USTEC", "US500", "US30", "ETHUSD", "BTCUSD", "XTIUSD", "DE40"}
ASSETS = ["BTC", "DXY", "EURUSD", "GER40", "GOLD", "SILVER", "US100"]
_N = {"n": 73100}


@pytest.fixture(autouse=True)
def _assets(monkeypatch):
    """The platform's assets are whatever the shared test database holds candles for; these tests fix the list."""
    monkeypatch.setattr(W, "platform_assets", lambda db: list(ASSETS))


@pytest.fixture(scope="module")
def tt(client, admin_client):
    switch_on(admin_client)
    fb, bid = enrol(admin_client, "watch bridge")
    fp = next(b for b in admin_client.get(PREFIX + "/accounts.json").json()["bridges"] if b["id"] == bid)["fingerprint"]
    yield {"fb": fb, "bid": bid, "fp": fp}
    for key in ("trading_terminal_execution", "trading_terminal"):
        admin_client.post(PREFIX + "/flags", json={"key": key, "on": False}, headers=HDR)


def _account(tt, client) -> int:
    _N["n"] += 1
    return add_account(client, tt["bid"], tt["fp"], login=str(_N["n"]))["id"]


# ── the names ───────────────────────────────────────────────────────────

def test_the_brokers_own_name_is_found_for_a_platform_asset():
    assert W.broker_name("US100", OFFERED) == "USTEC"
    assert W.broker_name("GOLD", OFFERED) == "XAUUSD"
    assert W.broker_name("SILVER", OFFERED) == "XAGUSD"
    assert W.broker_name("BTC", OFFERED) == "BTCUSD"
    assert W.broker_name("GER40", OFFERED) == "DE40"
    assert W.broker_name("EURUSD", OFFERED) == "EURUSD"


def test_a_name_the_broker_offers_is_never_replaced():
    assert W.broker_name("US100", OFFERED | {"US100"}) == "US100"


def test_an_asset_the_broker_does_not_offer_has_no_name_and_none_is_made_up():
    assert W.broker_name("DXY", OFFERED) is None
    assert W.broker_name("", OFFERED) is None


def test_a_stored_list_keeps_its_order_and_gets_the_brokers_names():
    assert W.resolve(["XAUUSD", "US100", "EURUSD", "USTEC"], OFFERED) == ["XAUUSD", "USTEC", "EURUSD"]


def test_a_stored_name_with_no_known_broker_name_stays_and_shows_that_it_has_no_quote():
    assert W.resolve(["XAUUSD", "NOSUCH"], OFFERED) == ["XAUUSD", "NOSUCH"]


def test_before_the_broker_has_said_what_it_offers_nothing_is_changed():
    acc = SimpleNamespace(watch=list(core.DEFAULT_WATCH))
    out = W.watch_for(None, acc, None)
    assert out["watch"] == core.DEFAULT_WATCH and out["not_offered"] == [] and out["known"] is False
    assert W.watch_for(None, acc, SimpleNamespace(all_symbols=None))["watch"] == core.DEFAULT_WATCH


# ── the list nobody edited follows the platform ─────────────────────────

def test_an_unedited_list_is_the_old_default_and_the_platforms_assets_by_the_brokers_names():
    st = SimpleNamespace(all_symbols=sorted(OFFERED))
    for stored in (list(core.DEFAULT_WATCH), [], None):
        out = W.watch_for(None, SimpleNamespace(watch=stored), st)
        w = out["watch"]
        assert out["auto"] is True and out["known"] is True
        assert w[:9] == ["XAUUSD", "XAGUSD", "EURUSD", "GBPUSD", "USDJPY", "USTEC", "US500", "US30", "ETHUSD"]
        assert "US100" not in w, "the name with no quote is gone"
        assert w[9:] == ["BTCUSD", "DE40"], "the platform's other assets follow, each once, by the broker's name"
        assert len(w) == len(set(w))
        assert out["not_offered"] == ["DXY"], "an asset with no name at this broker is NAMED, not dropped in silence"


def test_a_default_name_this_broker_does_not_offer_is_named_too_and_not_dropped_in_silence():
    st = SimpleNamespace(all_symbols=sorted(OFFERED - {"US500"}))
    out = W.watch_for(None, SimpleNamespace(watch=[]), st)
    assert "US500" not in out["watch"] and out["not_offered"] == ["US500", "DXY"]


def test_a_failed_read_of_the_asset_list_is_not_tried_again_every_second(monkeypatch):
    monkeypatch.undo()
    import app.services.desk as desk
    calls = []

    def boom(db):
        calls.append(1)
        raise RuntimeError("no table")
    monkeypatch.setattr(desk, "tracked_symbols", boom)
    t = {"now": 5000.0}
    W._ASSETS.update(at=None, names=[])
    for _ in range(5):
        assert W.platform_assets(None, clock=lambda: t["now"]) == []
        t["now"] += 1
    assert len(calls) == 1
    t["now"] += W.ASSETS_RETRY_S
    W.platform_assets(None, clock=lambda: t["now"])
    assert len(calls) == 2
    W._ASSETS.update(at=None, names=[])


def test_an_edited_list_is_the_users_and_is_not_added_to():
    st = SimpleNamespace(all_symbols=sorted(OFFERED))
    out = W.watch_for(None, SimpleNamespace(watch=["XAUUSD", "US100"]), st)
    assert out == {"watch": ["XAUUSD", "USTEC"], "auto": False, "not_offered": [], "known": True}


def test_the_list_never_grows_past_what_the_page_may_store():
    many = sorted(f"SYM{i:03d}" for i in range(100))
    st = SimpleNamespace(all_symbols=many + sorted(OFFERED))
    import app.services.tt.watch as mod
    orig = mod.platform_assets
    mod.platform_assets = lambda db: many
    try:
        assert len(W.watch_for(None, SimpleNamespace(watch=[]), st)["watch"]) == W.AUTO_MAX == 32 < W.MAX_WATCH == 40, \
            "room is left: a symbol can still be added on the page, which stores at most 40"
    finally:
        mod.platform_assets = orig


def test_the_platforms_asset_list_is_read_once_and_kept(monkeypatch):
    monkeypatch.undo()                                   # the real `platform_assets` for this one
    calls = []
    import app.services.desk as desk
    monkeypatch.setattr(desk, "tracked_symbols", lambda db: calls.append(1) or ["GOLD", "US100"])
    t = {"now": 1000.0}
    W._ASSETS.update(at=None, names=[])
    assert W.platform_assets(None, clock=lambda: t["now"]) == ["GOLD", "US100"]
    t["now"] += W.ASSETS_TTL_S - 1
    assert W.platform_assets(None, clock=lambda: t["now"]) == ["GOLD", "US100"] and len(calls) == 1, \
        "the service asks every second: the candle table is not walked every second for it"
    t["now"] += 2
    W.platform_assets(None, clock=lambda: t["now"])
    assert len(calls) == 2
    W._ASSETS.update(at=None, names=[])


def test_an_asset_list_that_cannot_be_read_is_no_assets_and_never_a_crash(monkeypatch):
    monkeypatch.undo()
    import app.services.desk as desk

    def boom(db):
        raise RuntimeError("no table")
    monkeypatch.setattr(desk, "tracked_symbols", boom)
    W._ASSETS.update(at=None, names=[])
    assert W.platform_assets(None) == []
    W._ASSETS.update(at=None, names=[])


# ── through the doors ───────────────────────────────────────────────────

def test_the_service_is_told_the_brokers_name_and_the_page_shows_it(tt, admin_client):
    aid = _account(tt, admin_client)
    first = tt["fb"].state(aid).json()
    assert "US100" in first["watch"] and "USTEC" not in first["watch"], "nothing is known yet: the list as stored"
    quotes = {k: dict(v) for k, v in QUOTES.items()}
    quotes["USTEC"] = dict(next(iter(QUOTES.values())))
    reply = tt["fb"].state(aid, all_symbols=sorted(OFFERED), quotes=quotes).json()
    assert reply["ok"] and "USTEC" in reply["watch"] and "US100" not in reply["watch"]
    assert "BTCUSD" in reply["watch"] and reply["watch"].count("XAUUSD") == 1
    page = admin_client.get(PREFIX + f"/state.json?account={aid}").json()
    assert page["watch"] == reply["watch"][:len(page["watch"])]
    assert page["watch_auto"] is True and page["watch_not_offered"] == ["DXY"]
    assert "USTEC" in page["quotes"]


def test_an_edit_on_the_page_is_kept_exactly(tt, admin_client):
    aid = _account(tt, admin_client)
    tt["fb"].state(aid, all_symbols=sorted(OFFERED))
    r = admin_client.post(PREFIX + f"/account/{aid}/watch", json={"symbols": ["XAUUSD", "USTEC", "XAGUSD"]}, headers=HDR).json()
    assert r["ok"]
    page = admin_client.get(PREFIX + f"/state.json?account={aid}").json()
    assert page["watch"] == ["XAUUSD", "USTEC", "XAGUSD"] and page["watch_auto"] is False and page["watch_not_offered"] == []
    assert tt["fb"].state(aid).json()["watch"][:3] == ["XAUUSD", "USTEC", "XAGUSD"]


def test_the_page_says_which_assets_this_broker_does_not_offer():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "app" / "templates" / "dash" / "tt"
    assert 'id="mw-note"' in (root / "terminal.html").read_text(encoding="utf-8")
    js = (root / "_tt_panels.js").read_text(encoding="utf-8")
    assert "watch_not_offered" in js and "watch_auto" in js

"""5.317 — the Trading Terminal's chart moves with the price: the door `tick`, `live.json`, the service's small chart
messages, and the page's own code that lays new bars over the drawn ones.

Shyam, 31 Dec 2026: "our chart is not smoothly run. sleep, jump so can you update solve".

MEASURED BEFORE (a stand-in service, a made-up price that changed four times a second, a headless browser): the
forming candle changed once in 2.0 s, and once in 4.0 s whenever a reading fell between two of the service's
messages. Three rhythms never met: the service's state message (about 1 s), the page's quotes (1 s), the page's bars
(2 s). AFTER, same stand, the real service code on the repository's made-up broker: once in 0.25 s (longest 1.0 s in
150 s), no whole-series redraw, no long task. Those two measurements are in `docs/CHANGELOG.md`; a test cannot hold a
stopwatch to a browser, so this file holds the RULES that make the second one true and keep it honest:

* the bars the page draws are the BROKER'S bars as the service read them: nothing is built from quotes;
* the tick door hands out no command, does not keep the link LIVE, and stores nothing for a chart nobody has open;
* an old end is never served as live, and an answer older than the drawn end never steps the candle back;
* bars missing between the chart's end and a new bar are READ, never bridged;
* the order path is untouched: the state message, its pace and its answer are what they were.
Nothing in this file is order code.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections import namedtuple
from datetime import timedelta
from pathlib import Path

import pytest

from tests._tt_fake import HDR, PREFIX, FakeBridge, add_account, enrol, switch_on

ROOT = Path(__file__).resolve().parents[1]
TT = ROOT / "app" / "templates" / "dash" / "tt"
BRIDGE_DIR = ROOT / "agents" / "terminal_bridge"
NODE = shutil.which("node")
sys.path.insert(0, str(BRIDGE_DIR))

import fake_mt5 as fake  # noqa: E402
import tt_bridge_core as core  # noqa: E402

from app.services.tt import live  # noqa: E402

_N = {"n": 75300}                  # logins of this file alone: 70100 and 73100 belong to two other files
T0 = 1_800_000_000
BARS = [[T0 - 600, 2000.0, 2001.0, 1999.0, 2000.5, 10], [T0 - 300, 2000.5, 2002.0, 2000.0, 2001.5, 12], [T0, 2001.5, 2001.9, 2001.2, 2001.7, 3]]
TICK = {"bid": 2001.7, "ask": 2001.9, "last": 0.0, "time": T0 + 20, "time_msc": (T0 + 20) * 1000 + 250}


def _login() -> str:
    _N["n"] += 1
    return str(_N["n"])


@pytest.fixture(scope="module")
def tt(client, admin_client):
    switch_on(admin_client, execution=True)
    fb, bid = enrol(admin_client, "live bridge 5317")
    fp = next(b for b in admin_client.get(PREFIX + "/accounts.json").json()["bridges"] if b["id"] == bid)["fingerprint"]
    yield {"fb": fb, "bid": bid, "fp": fp}
    for key in ("trading_terminal_execution", "trading_terminal"):
        admin_client.post(PREFIX + "/flags", json={"key": key, "on": False}, headers=HDR)


def _acc(tt, client) -> int:
    acc = add_account(client, tt["bid"], tt["fp"], login=_login())
    assert tt["fb"].state(acc["id"]).json()["ok"]
    return acc["id"]


def _tick(tt, aid, **kw):
    body = {"account_id": aid, "cred_revision": 1, "n": 1, "symbol": "XAUUSD", "tf": "M5", "bars": BARS[-2:], "tick": dict(TICK)}
    body.update(kw)
    return tt["fb"].post("tick", {k: v for k, v in body.items() if v is not None}).json()


def _live(client, aid, sym="XAUUSD", tf="M5", book=False):
    return client.get(PREFIX + f"/live.json?account={aid}&symbol={sym}&tf={tf}" + ("&book=1" if book else ""))


# ---------------------------------------------------------------- the platform: the door `tick` and `live.json`

def test_a_tick_is_stored_only_for_the_chart_a_page_has_open_and_is_read_back_as_the_brokers_own_bars(tt, admin_client):
    aid = _acc(tt, admin_client)
    assert _tick(tt, aid) == {"ok": False, "tick_s": None}                    # nobody has a chart open: nothing is stored, and the service is told to stop
    r = _live(admin_client, aid).json()
    assert r["src"] is None and r["bars"] == [] and r["tick"] is None and r["age_s"] is None and r["time_is"] == "broker server time"
    st = tt["fb"].state(aid).json()                                           # the page asked: the state answer names the chart and the pace
    assert st["chart"] == {"symbol": "XAUUSD", "tf": "M5", "count": 500} and st["tick_s"] == live.TICK_S == 0.25 and st["book"] is False
    assert _tick(tt, aid, n=7) == {"ok": True, "tick_s": 0.25}
    r = _live(admin_client, aid).json()
    assert r["src"] == "tick" and r["bars"] == BARS[-2:] and r["n"] == 7 and 0 <= r["age_s"] < 3
    assert r["tick"] == {"bid": 2001.7, "ask": 2001.9, "last": 0.0, "time": T0 + 20, "time_msc": (T0 + 20) * 1000 + 250}
    assert _tick(tt, aid, symbol="EURUSD") == {"ok": False, "tick_s": None}   # another chart than the open one
    assert _tick(tt, aid, tf="H1") == {"ok": False, "tick_s": None}
    assert _live(admin_client, aid).json()["bars"] == BARS[-2:]               # ... and it replaced nothing


def test_no_chart_no_pace_and_an_older_service_is_asked_nothing_new(tt, admin_client):
    aid = _acc(tt, admin_client)
    st = tt["fb"].state(aid).json()
    assert st["chart"] is None and st["tick_s"] is None and st["book"] is False
    # every key the service of 1.0.1 reads is still there, with the shape it had
    assert {"ok", "now", "desired", "cred_revision", "fast", "watch", "chart", "history_from", "commands", "unresolved"} <= set(st)


def test_a_tick_hands_out_no_command_and_does_not_keep_the_link_live(tt, admin_client, client):
    from app.database import SessionLocal
    from app.models.tt import TTAccount, TTCommand
    from app.services.tt import core as tcore

    aid = _acc(tt, admin_client)
    assert _live(admin_client, aid).status_code == 200
    body = {"account": aid, "kind": "open", "symbol": "XAUUSD", "side": "BUY", "order_type": "MARKET", "volume": 0.05, "sl": 1995.0, "tp": 2010.0, "client_id": "live-5317-a"}
    made = admin_client.post(PREFIX + "/order", json=body, headers=HDR).json()
    assert made["ok"], made
    for i in range(5):
        r = _tick(tt, aid, n=i + 1)
        assert r == {"ok": True, "tick_s": 0.25} and "commands" not in r
    with SessionLocal() as db:
        cmd = db.query(TTCommand).filter_by(account_id=aid).order_by(TTCommand.id.desc()).first()
        assert cmd.status == "QUEUED" and cmd.sent_at is None                 # five ticks later it has not left
        acc = db.get(TTAccount, aid)
        acc.last_sync_at = tcore.now_utc() - timedelta(seconds=45)            # no state message for 45 s ...
        db.commit()
    for i in range(3):
        assert _tick(tt, aid, n=10 + i)["ok"] is True                         # ... while ticks keep arriving
    s = admin_client.get(PREFIX + f"/state.json?account={aid}").json()
    assert s["account"]["link"] == "STALE" and s["account"]["can_trade"] is False     # a tick is not a heartbeat
    st = tt["fb"].state(aid).json()                                           # the command leaves by the state door, once, as before
    assert [c["id"] for c in st["commands"]] == [cmd.id]
    assert tt["fb"].state(aid).json()["commands"] == []


def test_a_tick_of_another_bridge_or_another_login_or_a_disconnected_account_is_dropped(tt, admin_client):
    aid = _acc(tt, admin_client)
    assert _live(admin_client, aid).status_code == 200 and _tick(tt, aid)["ok"] is True
    other, _ = enrol(admin_client, "a second bridge 5317")
    assert other.post("tick", {"account_id": aid, "cred_revision": 1, "symbol": "XAUUSD", "tf": "M5", "bars": [[T0 + 300, 1.0, 1.0, 1.0, 1.0, 1]], "tick": TICK}).json() == {"ok": False, "tick_s": None}
    assert _tick(tt, aid, cred_revision=2) == {"ok": False, "tick_s": None}
    assert _tick(tt, aid, account_id="x") == {"ok": False, "tick_s": None}
    assert FakeBridge(admin_client, "ttb_not-a-token").post("tick", {"account_id": aid}).status_code == 401
    assert _live(admin_client, aid).json()["bars"] == BARS[-2:]               # none of them wrote
    assert admin_client.post(PREFIX + f"/account/{aid}/disconnect", json={}, headers=HDR).json()["ok"]
    assert _tick(tt, aid) == {"ok": False, "tick_s": None}


@pytest.mark.parametrize("bars,tick", [
    ([[T0, 2001.0, 2000.0, 2002.0, 2001.0, 1]], TICK),                        # high under low
    ([[T0, 2001.0, 2002.0, 2000.0, 2003.0, 1]], TICK),                        # close outside high / low
    ([[T0, "2001", 2002.0, 2000.0, 2001.0, 1]], TICK),                        # a text where a price belongs
    ([[0, 2001.0, 2002.0, 2000.0, 2001.0, 1]], TICK),                         # no time
    ([[T0, 2001.0, 2002.0, 2000.0]], TICK),                                   # a short row
    ("not a list", TICK),
    (BARS[-2:], {"bid": 0, "ask": 2001.9}),                                   # no bid
    (BARS[-2:], {"bid": 2001.7}),                                             # no ask
    (BARS[-2:], None),
])
def test_a_row_that_is_not_a_bar_or_a_quote_that_is_not_one_is_dropped_never_mended(tt, admin_client, bars, tick):
    aid = _acc(tt, admin_client)
    assert _live(admin_client, aid).status_code == 200
    r = _tick(tt, aid, bars=bars, tick=tick)
    assert r["ok"] is False and r["tick_s"] == 0.25 and "no bar or no quote" in r["error"]
    assert _live(admin_client, aid).json()["src"] is None


def test_rows_out_of_order_are_dropped_and_at_most_three_are_kept(tt, admin_client):
    aid = _acc(tt, admin_client)
    assert _live(admin_client, aid).status_code == 200
    five = [[T0 + 300 * i, 2000.0, 2001.0, 1999.0, 2000.5, 1] for i in range(5)]
    assert _tick(tt, aid, bars=five)["ok"] is True
    assert [r[0] for r in _live(admin_client, aid).json()["bars"]] == [T0 + 600, T0 + 900, T0 + 1200]
    assert _tick(tt, aid, bars=[five[2], five[1], five[3]])["ok"] is True     # the middle row goes backwards in time
    assert [r[0] for r in _live(admin_client, aid).json()["bars"]] == [T0 + 600, T0 + 900]


def test_an_old_tick_is_not_served_as_live_the_state_messages_own_bars_are(tt, admin_client):
    from app.database import SessionLocal
    from app.models.tt import TTLive
    from app.services.tt import core as tcore

    aid = _acc(tt, admin_client)
    assert _live(admin_client, aid).status_code == 200 and _tick(tt, aid)["ok"] is True
    assert tt["fb"].state(aid, bars=[{"symbol": "XAUUSD", "tf": "M5", "bars": BARS}]).json()["ok"]
    assert _live(admin_client, aid).json()["src"] == "tick"
    with SessionLocal() as db:
        db.get(TTLive, aid).at = tcore.now_utc() - timedelta(seconds=live.LIVE_FRESH_S + 1)
        db.commit()
    r = _live(admin_client, aid).json()
    assert r["src"] == "state" and r["bars"] == BARS[-2:] and 0 <= r["age_s"] < 3      # the newest two of the state message, with THEIR age
    assert r["tick"]["bid"] == 2000.00 and r["tick"]["ask"] == 2000.20                  # and the state's own quote of that symbol
    # another timeframe than the tick's: never the tick's bars
    assert _live(admin_client, aid, tf="H1").json()["src"] is None


def test_the_depth_of_market_is_kept_only_while_the_page_asks_for_it(tt, admin_client):
    aid = _acc(tt, admin_client)
    book = [["SELL", 2002.1, 5.0], ["SELL", 2002.0, 1.5], ["BUY", 2001.7, 2.0], ["BUY", 2001.6, 7.25]]
    assert _live(admin_client, aid).status_code == 200
    assert _tick(tt, aid, book=book)["ok"] is True                            # not asked for: not kept
    r = _live(admin_client, aid).json()
    assert r["book"] is None and r["book_state"] == "" and r["book_age_s"] is None
    assert _live(admin_client, aid, book=True).status_code == 200             # the panel is open now
    assert tt["fb"].state(aid).json()["book"] is True                         # ... and the state answer tells the service
    bad = book + [["HOLD", 2001.0, 1.0], ["BUY", -1, 1.0], ["BUY", 2001.5, "x"], "row"]
    assert _tick(tt, aid, book=bad)["ok"] is True
    r = _live(admin_client, aid, book=True).json()
    assert r["book"] == book and r["book_state"] == "ok" and 0 <= r["book_age_s"] < 3
    assert _tick(tt, aid, book=None, book_state="none")["ok"] is True         # the terminal gave no book for this symbol
    r = _live(admin_client, aid, book=True).json()
    assert r["book"] is None and r["book_state"] == "none"
    assert _live(admin_client, aid).status_code == 200                        # the panel was closed
    assert tt["fb"].state(aid).json()["book"] is False
    assert _tick(tt, aid, book=book)["ok"] is True
    assert _live(admin_client, aid).json()["book_state"] == ""


def test_live_json_is_the_owners_only_and_follows_the_modules_switch(tt, admin_client, user_client):
    aid = _acc(tt, admin_client)
    assert _live(user_client, aid).status_code == 403
    assert _live(admin_client, aid, sym="XAU USD").status_code == 400 and _live(admin_client, aid, tf="M7").status_code == 400
    admin_client.post(PREFIX + "/flags", json={"key": "trading_terminal", "on": False}, headers=HDR)
    try:
        assert _live(admin_client, aid).status_code == 404
        assert tt["fb"].post("tick", {"account_id": aid}).status_code == 404
    finally:
        admin_client.post(PREFIX + "/flags", json={"key": "trading_terminal", "on": True}, headers=HDR)


def test_nothing_that_checks_or_sends_an_order_reads_the_live_table():
    """`tt_live` is a display cache. The day a check, a limit or the order builder reads it, this fails."""
    for name in ("orders.py", "risk.py", "algo.py", "core.py", "history.py", "watch.py"):
        text = (ROOT / "app" / "services" / "tt" / name).read_text(encoding="utf-8")
        assert "TTLive" not in text and "tt_live" not in text and "services.tt import live" not in text, name
    door = (ROOT / "app" / "services" / "tt" / "bridge_door.py").read_text(encoding="utf-8")
    assert "TTLive" not in door                                               # the state door only names the chart and the pace
    src = (ROOT / "app" / "services" / "tt" / "live.py").read_text(encoding="utf-8")
    for word in ("TTCommand", "last_sync_at", "last_seen_at", "orders.", "risk"):
        assert word not in src.split('"""', 2)[2], word                       # the code, not its opening words


# ---------------------------------------------------------------- the service: small chart messages between two states

class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


class Platform:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.state_reply = {"ok": True, "now": "x", "desired": "connected", "cred_revision": 1, "fast": True, "watch": ["XAUUSD"],
                            "chart": {"symbol": "XAUUSD", "tf": "M5", "count": 500}, "history_from": 0, "commands": [], "unresolved": [],
                            "tick_s": 0.25, "book": False}
        self.tick_reply: dict | Exception = {"ok": True, "tick_s": 0.25}
        self.once: list[dict] = []

    def post(self, door: str, body: dict) -> dict:
        self.calls.append((door, json.loads(json.dumps(body, allow_nan=False))))
        if door == "state":
            return {**self.state_reply, **(self.once.pop(0) if self.once else {})}
        if door == "tick":
            if isinstance(self.tick_reply, Exception):
                raise self.tick_reply
            return dict(self.tick_reply)
        return {"ok": True, "status": "stored"}

    def doors(self) -> list[str]:
        return [d for d, _ in self.calls]


@pytest.fixture
def svc(tmp_path):
    fake.reset(password="pw-5317-made-up")
    plat, clock = Platform(), Clock()
    tdir = tmp_path / "accounts"
    (tdir / "7").mkdir(parents=True)

    def make(mt5=fake) -> core.Worker:
        return core.Worker(mt5=mt5, post=plat.post, account_id=7, login=str(fake.broker().login), server="SIMULATED", password="pw-5317-made-up",
                           cred_revision=1, terminal_path=tdir / "7" / "terminal64.exe", terminals_dir=tdir, journal=core.Journal(tmp_path / "journal" / "7.jsonl"),
                           max_lot=1.0, stop_file=tmp_path / "GLOBAL_STOP", clock=clock, wall=lambda: fake.broker().now(), seq_start=0)

    def drive(w: core.Worker, seconds: float) -> None:
        """The worker's own loop, with the clock moved by exactly what each step asks to wait."""
        end = clock.t + seconds
        while clock.t < end:
            wait = w.step()
            assert wait is not None and wait >= 0
            clock.t += max(wait, 0.001)
            fake.advance(max(wait, 0.001))

    return namedtuple("Svc", "plat clock make drive")(plat, clock, make, drive)


def test_the_service_sends_three_chart_messages_between_two_states_and_the_state_keeps_its_second(svc):
    w = svc.make()
    svc.drive(w, 10.0)
    doors = svc.plat.doors()
    assert doors[0] == "state" and w.status == "connected"
    states = [i for i, d in enumerate(doors) if d == "state"]
    assert 10 <= len(states) <= 11                                            # one state message a second, as in 1.0.1
    assert all(doors[a + 1:b] == ["tick"] * 3 for a, b in zip(states[1:], states[2:]))   # 0.25, 0.50, 0.75 s after each
    t = next(b for d, b in svc.plat.calls if d == "tick")
    assert set(t) == {"account_id", "cred_revision", "n", "symbol", "tf", "bars", "tick"}     # no account, no position, no order, no history
    assert t["symbol"] == "XAUUSD" and t["tf"] == "M5" and len(t["bars"]) == 2 and t["bars"][0][0] + 300 == t["bars"][1][0]
    rates = fake.copy_rates_from_pos("XAUUSD", fake.TIMEFRAME_M5, 0, 2)
    assert t["bars"][1][0] <= rates[1]["time"] and all(len(r) == 6 for r in t["bars"])      # the terminal's own rows, times untouched
    assert set(t["tick"]) == {"bid", "ask", "last", "time", "time_msc"} and t["tick"]["ask"] > t["tick"]["bid"] > 0
    ns = [b["n"] for d, b in svc.plat.calls if d == "tick"]
    assert ns == list(range(1, len(ns) + 1))


def test_no_pace_from_the_platform_no_chart_message_ever(svc):
    """An older platform (5.316 and before) answers the state without `tick_s`: the service behaves as 1.0.1 did."""
    svc.plat.state_reply.pop("tick_s")
    svc.plat.state_reply.pop("book")
    w = svc.make()
    waits = [w.step() for _ in range(4)]
    assert set(svc.plat.doors()) == {"state"} and waits[-1] == core.FAST_S and w.tick_s is None
    svc.plat.state_reply.update(tick_s=0.25, chart=None)                      # a pace but no chart: nothing to send either
    assert w.step() == core.FAST_S and w.tick_s is None
    svc.plat.state_reply.update(chart={"symbol": "XAUUSD", "tf": "M5", "count": 500}, fast=False)   # not looked at
    assert w.step() == core.SLOW_S and set(svc.plat.doors()) == {"state"}


@pytest.mark.parametrize("asked,held", [(0.25, 0.25), (0.001, core.TICK_MIN_S), (30, core.TICK_MAX_S), (0, None), (-1, None), ("fast", None), (None, None), (float("nan"), None)])
def test_the_pace_is_held_inside_the_services_own_bounds(asked, held):
    assert core._tick_pace(asked) == held


def test_a_chart_message_that_fails_stops_them_for_half_a_minute_and_a_refused_one_until_the_next_state(svc):
    w = svc.make()
    svc.drive(w, 2.0)
    assert "tick" in svc.plat.doors()
    for failure in (core.PlatformError("tick: HTTP 502"), core.ModuleOff("tick"), core.Unauthorized("tick")):
        svc.plat.tick_reply = {"ok": True, "tick_s": 0.25}
        svc.drive(w, core.TICK_HOLD_S + 2)                                    # any hold of the round before is over
        assert svc.plat.doors()[-4:].count("tick") == 3
        svc.plat.calls.clear()
        svc.plat.tick_reply = failure
        svc.drive(w, 10.0)                                                    # never raised out of the worker: the state message decides what a failure means
        doors = svc.plat.doors()
        assert doors.count("tick") == 1 and 9 <= doors.count("state") <= 11   # one try, then silence; the state keeps its second
        assert w.ended is False and w.status == "connected"
    svc.drive(w, core.TICK_HOLD_S - 8)
    assert svc.plat.doors().count("tick") == 2                                # after the hold: one more try
    svc.plat.tick_reply = {"ok": False, "tick_s": None}                       # the platform says: not this chart
    svc.drive(w, core.TICK_HOLD_S + 2)
    svc.plat.calls.clear()
    svc.drive(w, 3.0)
    assert svc.plat.doors().count("tick") == svc.plat.doors().count("state") == 3     # asked once after each state answer, no hold
    svc.plat.calls.clear()
    svc.plat.tick_reply = {"ok": True, "tick_s": 0.25}
    svc.drive(w, 2.0)
    assert svc.plat.doors().count("tick") >= 5                                # and they come back by themselves


def test_a_slow_chart_message_cannot_hold_the_state_message_back_twice(svc):
    """The state message carries the commands and keeps the link LIVE. A door that answers slowly costs it one wait."""
    w = svc.make()
    svc.drive(w, 2.0)
    real = svc.plat.post

    def slow(door, body):
        if door == "tick":
            svc.clock.t += 5.0                                                # the platform took five seconds over this one
        return real(door, body)

    w.post = slow
    svc.plat.calls.clear()
    t0 = svc.clock.t
    svc.drive(w, 20.0)
    doors = svc.plat.doors()
    assert doors.count("tick") == 1                                           # one slow answer, then none for TICK_HOLD_S
    assert doors.count("state") >= 14                                         # 20 s less the 5 lost: the state kept its second
    assert svc.clock.t - t0 < 21.5 and w.tick_s is None


def test_after_a_command_the_next_message_is_a_state_message_at_once(svc):
    w = svc.make()
    svc.drive(w, 1.5)
    cmd = {"id": 1, "tag": "SM1", "kind": "open", "symbol": "XAUUSD", "side": "BUY", "order_type": "MARKET", "volume": 0.10, "price": None, "stoplimit": None,
           "sl": None, "tp": None, "expire_minutes": None, "deviation": 20, "ticket": None, "magic": 530600, "comment": "SM1", "ttl_s": 10}
    while svc.plat.doors()[-1] != "state" or len(svc.plat.calls) < 2:         # run to just before a state message
        svc.clock.t += max(w.step(), 0.001)
    while w._tick_due(svc.clock.t):
        svc.clock.t += max(w.step(), 0.001)
    svc.plat.once.append({"commands": [cmd]})
    svc.plat.calls.clear()
    assert w.step() == 0.0                                                    # the command was handled: "come again at once"
    assert w.step() is not None
    doors = svc.plat.doors()
    assert doors[0] == "state" and "result" in doors and doors[-1] == "state" and "tick" not in doors
    assert len(fake.send_log()) == 1                                          # the order went to the broker once


def test_a_result_that_was_not_delivered_comes_before_any_chart_message(svc):
    w = svc.make()
    svc.drive(w, 1.2)
    w._unsent_results.append(({"account_id": 7, "command_id": 99, "outcome": "unknown"}, 0))
    assert w._ticking() is False and w._tick_due(svc.clock.t) is False


def test_a_link_that_is_not_connected_sends_no_chart_message(svc):
    w = svc.make()
    svc.drive(w, 1.2)
    fake.set_connected(False)
    svc.plat.calls.clear()
    svc.drive(w, 3.0)
    assert "tick" not in svc.plat.doors() and w.status == "lost"              # the terminal's memory is not sent as the market
    fake.set_connected(True)
    svc.drive(w, 2.5)
    assert w.status == "connected" and svc.plat.doors()[-4:].count("tick") >= 2


def test_no_bar_or_no_quote_means_no_message_not_an_empty_one(svc):
    w = svc.make()
    svc.drive(w, 1.2)
    fake.broker().fail_reads.add("copy_rates_from_pos")
    svc.plat.calls.clear()
    svc.drive(w, 2.0)
    assert svc.plat.doors().count("tick") == 0
    fake.broker().fail_reads.discard("copy_rates_from_pos")
    fake.broker().fail_reads.add("symbol_info_tick")
    svc.plat.calls.clear()
    svc.drive(w, 2.0)
    assert svc.plat.doors().count("tick") == 0


class WithBook:
    """The made-up broker plus a made-up book, as MetaTrader's package shapes one. Every other name goes through."""
    Row = namedtuple("BookInfo", "type price volume volume_dbl")

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.refuse: set[str] = set()

    def __getattr__(self, name):
        return getattr(fake, name)

    def market_book_add(self, sym):
        self.calls.append(("add", sym))
        return sym not in self.refuse

    def market_book_release(self, sym):
        self.calls.append(("release", sym))
        return True

    def market_book_get(self, sym):
        if ("add", sym) not in self.calls:
            return None
        rows = [self.Row(1, 2000.0 + i, 0, float(i + 1)) for i in range(40, 0, -1)] + [self.Row(2, 1999.0 - i, 0, float(i + 1)) for i in range(40)]
        return tuple(rows) + (self.Row(9, 1.0, 0, 1.0), self.Row(2, None, 0, 1.0))


def test_the_depth_of_market_is_read_only_when_asked_and_the_rows_nearest_the_spread_are_kept(svc):
    mt5 = WithBook()
    w = svc.make(mt5)
    svc.drive(w, 2.0)
    assert mt5.calls == [] and all("book" not in b for d, b in svc.plat.calls if d == "tick")
    svc.plat.state_reply["book"] = True
    svc.plat.calls.clear()
    svc.drive(w, 2.0)
    assert mt5.calls == [("add", "XAUUSD")]                                   # one subscription, not one per message
    book = [b for d, b in svc.plat.calls if d == "tick" and "book" in b][-1]["book"]
    asks, bids = [r for r in book if r[0] == "SELL"], [r for r in book if r[0] == "BUY"]
    assert len(asks) == len(bids) == core.BOOK_ROWS // 2 and book == asks + bids
    assert [r[1] for r in asks] == sorted((r[1] for r in asks), reverse=True) and asks[-1][1] == 2001.0     # the best ask last, just above the spread
    assert [r[1] for r in bids] == sorted((r[1] for r in bids), reverse=True) and bids[0][1] == 1999.0     # the best bid first
    svc.plat.state_reply["chart"] = {"symbol": "EURUSD", "tf": "M5", "count": 500}     # the chart goes to another symbol
    svc.drive(w, 2.0)
    assert mt5.calls == [("add", "XAUUSD"), ("release", "XAUUSD"), ("add", "EURUSD")]
    svc.plat.state_reply["book"] = False                                       # the panel is closed
    svc.drive(w, 2.0)
    assert mt5.calls[-1] == ("release", "EURUSD") and w._book_sym is None


def test_a_terminal_that_gives_no_book_is_asked_once_and_the_message_says_none(svc):
    mt5 = WithBook()
    mt5.refuse.add("XAUUSD")
    svc.plat.state_reply["book"] = True
    w = svc.make(mt5)
    svc.drive(w, 4.0)
    assert mt5.calls == [("add", "XAUUSD")]
    ticks = [b for d, b in svc.plat.calls if d == "tick"]
    assert ticks and all(b.get("book_state") == "none" and "book" not in b for b in ticks)
    # the repository's made-up broker has no book functions at all: the same answer, and nothing raised
    svc.plat.calls.clear()
    w2 = svc.make()
    svc.drive(w2, 3.0)
    ticks = [b for d, b in svc.plat.calls if d == "tick"]
    assert ticks and all(b.get("book_state") == "none" for b in ticks) and w2.status == "connected"


def test_the_service_names_its_version_and_the_platform_contract_names_the_door():
    assert core.VERSION == "1.1.0"
    contract = (ROOT / "docs" / "TRADING_TERMINAL_CONTRACT.md").read_text(encoding="utf-8")
    assert "/webhooks/tt/bridge/tick" in contract and "tick_s" in contract and "5.317" in contract


# ---------------------------------------------------------------- the page: new bars are laid over the drawn ones

def _src(name: str) -> str:
    return (TT / name).read_text(encoding="utf-8").replace("{% raw %}", "").replace("{% endraw %}", "")


_STUBS = r"""
var CALLS = {set: 0, upd: 0, ind: 0, lines: 0, get: [], last: null}, T = 0, LIVE = true, QUOTE = {bid: 1, ask: 2};
function now() { return T; }
function isNum(v) { return typeof v === 'number' && isFinite(v); }
var UI = {tf: 'M5'}, UID = '1', TFS = ['M5'], TF_SEC = {M5: 300, D1: 86400}, UP = '', DOWN = '', BLUE = '', AMBER = '', GREY = '', VIOLET = '';
var A = {id: 1}, ST = {quotes: {}}, POLL = {off: false}, P = '/tt', document = {hidden: false}, wide = {matches: true};
function lsGet(k, d) { return d; } function lsSet() {} function keepUI() {}
function getJSON(u) { CALLS.get.push(u); return {then: function () { return {catch: function () { return {then: function () {}}; }}; }}; }
function setTimeout() { return 0; } function clearTimeout() {}
function quote() { return QUOTE; } function digitsOf() { return 2; }
"""
_AFTER = r"""
function veil() {} function legend() {} function tradeLines() { CALLS.lines++; } function indCompute() { CALLS.ind++; } function planTick() {} function chartInfo() {}
function linkLive() { return LIVE; } function autoFit() {}
CH.chart = {}; CH.sym = 'XAUUSD'; CH.tf = 'M5'; CH.redraw = function () {};
CH.candle = {
  data: [],
  setData: function (d) { CALLS.set++; this.data = d.slice(); },
  update: function (b) {                                  // the chart library's own rule: only the last bar, or a newer one
    var n = this.data.length; CALLS.upd++;
    if (n && b.time < this.data[n - 1].time) throw new Error('Cannot update oldest data');
    if (n && b.time === this.data[n - 1].time) this.data[n - 1] = b; else this.data.push(b);
  },
  applyOptions: function () {}
};
function rows(n, t0) { var o = []; for (var i = 0, k; i < n; i++) { k = (t0 - 3000) / 300 + i; o.push([t0 + i * 300, 100 + k, 101 + k, 99 + k, 100.5 + k, 10]); } return o; }   // a bar's prices follow its TIME
function drawn() { return CH.candle.data.map(function (b) { return [b.time, b.open, b.high, b.low, b.close]; }); }
function held() { return CH.bars.map(function (b) { return [b.time, b.open, b.high, b.low, b.close]; }); }
function agree() { return JSON.stringify(drawn()) === JSON.stringify(held()); }
function reset() { CALLS.set = 0; CALLS.upd = 0; CALLS.ind = 0; CALLS.lines = 0; CALLS.get = []; }
function first(n) { CH.fit = true; CH.bars = []; CH.sig = ''; liveReset(); applyBars(rows(n, 3000)); reset(); }
function ans(bars, age, tick) { return {symbol: 'XAUUSD', tf: 'M5', src: 'tick', bars: bars, tick: tick === undefined ? {bid: 110.4, ask: 110.6} : tick, age_s: age === undefined ? 0.1 : age}; }
"""


def _page(js: str) -> object:
    if NODE is None:
        pytest.skip("node is not installed here: the page's JavaScript cannot be run")
    prog = _STUBS + _src("_tt_chart.js") + _AFTER + "\nconsole.log(JSON.stringify((function () { " + js + " })()));"
    out = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-1200:]
    return json.loads(out.stdout)


def test_page_the_forming_bar_moves_by_one_update_and_the_whole_series_is_not_redrawn():
    r = _page("""
      first(10); var last = rows(10, 3000)[9];
      liveApply(ans([rows(10, 3000)[8], [last[0], last[1], 120, last[3], 119, 11]]));
      return {set: CALLS.set, upd: CALLS.upd, close: CH.bars[9].close, high: CH.bars[9].high, n: CH.bars.length, agree: agree(), lines: CALLS.lines, fresh: liveFresh(), age: CH.age};""")
    assert r == {"set": 0, "upd": 1, "close": 119, "high": 120, "n": 10, "agree": True, "lines": 1, "fresh": True, "age": 0.1}


def test_page_a_new_bar_is_added_only_right_after_the_last_one_and_the_bar_before_it_gets_its_final_values():
    r = _page("""
      first(10); var b = rows(11, 3000);
      liveApply(ans([[b[9][0], b[9][1], 130, b[9][3], 129, 30], b[10]]));
      return {set: CALLS.set, upd: CALLS.upd, n: CH.bars.length, prevClose: CH.bars[9].close, newTime: CH.bars[10].time === b[10][0], agree: agree(), ind: CALLS.ind, get: CALLS.get.length};""")
    assert r == {"set": 0, "upd": 2, "n": 11, "prevClose": 129, "newTime": True, "agree": True, "ind": 1, "get": 0}


def test_page_bars_missing_before_a_new_one_are_read_never_bridged():
    r = _page("""
      first(10); var b = rows(13, 3000), out = [];
      liveApply(ans([b[11], b[12]]));                       // two bars are missing between the chart's end and these
      out.push({n: CH.bars.length, upd: CALLS.upd, get: CALLS.get.filter(function (u) { return u.indexOf('/bars.json') > 0; }).length, fresh: liveFresh()});
      reset(); CH.busy = false;
      liveApply(ans([b[10]]));                              // one new bar alone: nothing says it follows the last one
      out.push({n: CH.bars.length, upd: CALLS.upd, get: CALLS.get.filter(function (u) { return u.indexOf('/bars.json') > 0; }).length, fresh: liveFresh()});
      return out;""")
    assert r == [{"n": 10, "upd": 0, "get": 1, "fresh": False}, {"n": 10, "upd": 0, "get": 1, "fresh": False}]


def test_page_an_old_end_and_an_end_behind_the_chart_change_nothing():
    r = _page("""
      first(10); var b = rows(10, 3000), out = [];
      liveApply(ans([b[8], [b[9][0], b[9][1], 150, b[9][3], 149, 1]], 3.5));               // older than 3 s: not live
      out.push([CALLS.upd, CH.bars[9].close, liveFresh()]);
      liveApply(ans([b[7], [b[8][0], b[8][1], 150, b[8][3], 149, 1]]));                    // the bar BEFORE the chart's last one
      out.push([CALLS.upd, CH.bars[8].close, liveFresh()]);
      liveApply({symbol: 'EURUSD', tf: 'M5', src: 'tick', bars: [b[8], b[9]], tick: {bid: 1, ask: 2}, age_s: 0.1});   // another symbol's answer, late
      liveApply({symbol: 'XAUUSD', tf: 'H1', src: 'tick', bars: [b[8], b[9]], tick: {bid: 1, ask: 2}, age_s: 0.1});
      liveApply(ans([[b[9][0], 'x', 1, 1, 1, 1]]));                                         // not a bar
      out.push([CALLS.upd, CALLS.set, liveFresh()]);
      return out;""")
    assert r == [[0, 109.5, False], [0, 108.5, False], [0, 0, False]]


def test_page_the_whole_series_answer_slides_by_one_bar_without_a_redraw():
    """The service sends the newest N bars, so with every new bar the first one changes. That redrew everything."""
    r = _page("""
      first(10);
      applyBars(rows(10, 3300));                             // the same series one bar later: 9 bars shared, 1 new
      return {set: CALLS.set, upd: CALLS.upd, n: CH.bars.length, firstKept: CH.bars[0].time === 3000, agree: agree()};""")
    assert r == {"set": 0, "upd": 1, "n": 11, "firstKept": True, "agree": True}


def test_page_an_answer_older_than_the_drawn_end_never_steps_the_candle_back():
    r = _page("""
      first(10); var b = rows(11, 3000), out = [];
      liveApply(ans([b[8], [b[9][0], b[9][1], 140, b[9][3], 139, 50]]));                   // the live end moved the forming bar to 139
      applyBars(rows(10, 3000).map(function (x, i) { return i === 9 ? [x[0], x[1], 120, x[3], 119, 20] : x; }));   // a whole-series answer read BEFORE that
      out.push({close: CH.bars[9].close, set: CALLS.set, agree: agree()});
      liveApply(ans([[b[9][0], b[9][1], 140, b[9][3], 139.5, 60], b[10]]));                // a new bar by the live end
      applyBars(rows(10, 3000));                             // and a whole-series answer that does not know it yet
      out.push({n: CH.bars.length, close: CH.bars[9].close, set: CALLS.set, agree: agree()});
      T = 10000;                                             // 10 s later nothing live has arrived: the whole series speaks again
      applyBars(rows(11, 3000).map(function (x, i) { return i === 10 ? [x[0], x[1], 160, x[3], 159, 5] : x; }));
      out.push({n: CH.bars.length, close: CH.bars[10].close, agree: agree()});
      return out;""")
    assert r[0] == {"close": 139, "set": 0, "agree": True}
    assert r[1] == {"n": 11, "close": 139.5, "set": 0, "agree": True}
    assert r[2]["n"] == 11 and r[2]["close"] == 159 and r[2]["agree"] is True


def test_page_a_changed_bar_inside_the_series_is_drawn_as_the_broker_now_gives_it():
    r = _page("""
      first(10); var b = rows(10, 3000); b[4] = [b[4][0], 1, 2, 0.5, 1.5, 9]; b[9] = [b[9][0], b[9][1], 200, b[9][3], 199, 11];
      applyBars(b);                                          // history differs: nothing of the old drawing is kept
      var one = {set: CALLS.set, same: agree(), c4: CH.bars[4].close};
      reset(); var c = b.slice(); c[8] = [c[8][0], c[8][1], 300, c[8][3], 250, 7];
      applyBars(c);                                          // the bar before the last got its final values: the library takes that only as a series
      return [one, {set: CALLS.set, upd: CALLS.upd, same: agree(), c8: CH.bars[8].close}];""")
    assert r == [{"set": 1, "same": True, "c4": 1.5}, {"set": 1, "upd": 0, "same": True, "c8": 250}]


def test_page_the_charts_price_lines_follow_the_live_quote_only_while_it_is_fresh_and_only_for_the_charts_symbol():
    r = _page("""
      first(10); var b = rows(10, 3000), out = [];
      out.push(chartQuote('XAUUSD'));                        // nothing live yet: the state's quote
      liveApply(ans([b[8], b[9]], 0.2, {bid: 110.4, ask: 110.6}));
      out.push(chartQuote('XAUUSD')); out.push(chartQuote('EURUSD'));
      T = 3500; out.push(chartQuote('XAUUSD'));              // 3.5 s without a live answer
      T = 3600; liveApply(ans([b[8], b[9]], 0.2, null));     // bars but no quote in the answer
      out.push(chartQuote('XAUUSD'));
      return out;""")
    live_q, state_q = {"bid": 110.4, "ask": 110.6}, {"bid": 1, "ask": 2}
    assert r == [state_q, live_q, state_q, state_q, state_q]


def test_page_the_numbers_an_order_is_made_from_do_not_read_the_live_end():
    """The ticket, the Sell / Buy prices, Market Watch and the checks read the state, as before 5.317."""
    for name in ("_tt_ticket.js", "_tt_panels.js", "_tt_tabs.js", "_tt_core.js"):
        text = _src(name)
        assert "LV.tick" not in text and "chartQuote" not in text, name
    side = _src("_tt_side.js")
    assert "LV.tick" not in side and "chartQuote" not in side and "postJSON" not in side      # the panel's prices are the state's; it sends nothing
    chart = _src("_tt_chart.js")
    assert chart.count("chartQuote(") == 2                                      # its definition and the chart's own price lines


def test_page_the_side_panel_is_on_the_page_and_every_part_it_names_exists():
    html = (TT / "terminal.html").read_text(encoding="utf-8")
    side = _src("_tt_side.js")
    assert '{% include "dash/tt/_tt_side.js" %}' in html
    import re
    for ident in set(re.findall(r"\$\('((?:sd|side)-[a-z-]+)'\)", side)):
        assert f'id="{ident}"' in html, ident
    for ident in ("sd-book", "sd-book-note", "sd-book-full", "sd-book-full-note", "sd-cal-short", "sd-cal-full"):
        assert f'id="{ident}"' in html, ident
    assert "#side, #side-btn { display: none !important; }" in html           # a phone keeps its own four views
    assert "UNKNOWN" in side and "is not \"no news\"" in side                 # an empty calendar is not "no news"
    assert "STALE" in side                                                    # an old book says so


# ---------------------------------------------------------------- the SignalMesh tab: links, never a second copy

SM_LINKS = {"sm-radar": "/early-move", "sm-outlook": "/market-outlook", "sm-news": "/news",
            "sm-decision": "/terminal/", "sm-toolbox": "/terminal/", "sm-ai": "/terminal/"}


def test_the_signalmesh_tab_is_six_links_that_open_a_new_tab_and_nothing_is_read_a_second_time():
    """His word, 31 Dec 2026: "just link show here is good idea sir? So no need to make double anything is it?" """
    import re
    html = (TT / "terminal.html").read_text(encoding="utf-8")
    part = html[html.index('<div class="sd-body hide" id="sd-sm">'):html.index("</aside>", html.index('id="sd-sm"'))]
    found = dict(re.findall(r'<a class="sm-l" id="([a-z-]+)" href="([^"]+)" target="_blank" rel="noopener">', part))
    assert found == SM_LINKS and part.count("<a ") == 6                       # six links, each in a new tab, and no other
    assert "<script" not in part and "<iframe" not in part and "<form" not in part and "<button" not in part
    side = _src("_tt_side.js")
    assert "['sm', 'SignalMesh']" in side and "$('sd-sm').classList.toggle('hide', SD.tab !== 'sm')" in side
    for name in sorted(p.name for p in TT.glob("_tt_*.js")):                  # no script of the page fetches one of them
        text = _src(name)
        for path in ("/early-move", "/market-outlook", "/api/terminal", "getJSON('/news"):
            assert path not in text, (name, path)
    # the address of the main Terminal is the one the platform's own menu and this page's older link use
    assert "('terminal','/terminal/'," in (ROOT / "app" / "templates" / "dash" / "_base.html").read_text(encoding="utf-8")
    assert 'the symbol and the part are chosen there, not from here' in part  # what a link cannot do is said on the page


def test_every_platform_page_the_tab_links_to_exists_for_a_signed_in_user_and_the_page_carries_the_tab(tt, admin_client, user_client):
    from app.main import app
    from fastapi.testclient import TestClient

    for path in sorted({v for v in SM_LINKS.values() if v != "/terminal/"}):   # `/terminal/` is another container's, behind the web server
        assert admin_client.get(path).status_code == 200, path
        assert user_client.get(path).status_code == 200, path
        assert TestClient(app).get(path, follow_redirects=False).status_code in (302, 303, 401), path
    page = admin_client.get(PREFIX)
    assert page.status_code == 200
    for ident, href in SM_LINKS.items():
        assert f'id="{ident}" href="{href}" target="_blank" rel="noopener"' in page.text, ident

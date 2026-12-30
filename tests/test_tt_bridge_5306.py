"""The Trading Terminal BRIDGE (agents/terminal_bridge/) against a made-up MetaTrader and a made-up platform.

No network, no Windows, no subprocess: the worker is driven in-process through the three things it is handed (the
`mt5` module, a post function, a clock). What these tests can say is what the bridge DECIDES. What a real terminal
answers to those decisions is NOT SEEN here and is listed in agents/terminal_bridge/README.md.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import sys
from pathlib import Path

import pytest

import cryptography  # noqa: F401  A missing package must FAIL here, not skip: a skipped guard test guards nothing.

BRIDGE_DIR = Path(__file__).resolve().parents[1] / "agents" / "terminal_bridge"
sys.path.insert(0, str(BRIDGE_DIR))

import fake_mt5 as fake  # noqa: E402
import tt_bridge as bridge  # noqa: E402
import tt_bridge_core as core  # noqa: E402

PASSWORD = "Zx9-correct-horse-PW!"      # made up; the tests look for this exact text where it must never be
SERVER = "SIMULATED"


# --- helpers ----------------------------------------------------------------------------------------------------------
def seal(public_raw: bytes, login: str, server: str, password: str, *, inner: dict | None = None) -> str:
    """Contract §1, written here a second time on purpose: the bridge must open what an independent sealer made."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    e = ec.generate_private_key(ec.SECP256R1())
    e_pub = e.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    shared = e.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), public_raw))
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=e_pub + public_raw, info=b"signalmesh-tt-seal-v1").derive(shared)
    nonce = os.urandom(12)
    plain = json.dumps(inner or {"login": login, "server": server, "password": password}).encode("utf-8")
    ct = AESGCM(key).encrypt(nonce, plain, f"tt1|{login}|{server}".encode("utf-8"))
    b64 = lambda b: base64.b64encode(b).decode("ascii")  # noqa: E731
    return f"tt1.{b64(e_pub)}.{b64(nonce)}.{b64(ct)}"


class Clock:
    """The bridge's stopwatch, moved by hand."""

    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


class Platform:
    """The platform's bridge doors, scripted. Every body is passed through JSON, as it would be on the wire."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.queue: list[dict] = []
        self.base = {"ok": True, "now": "x", "desired": "connected", "cred_revision": 1, "fast": True, "watch": [],
                     "chart": None, "history_from": 0, "commands": [], "unresolved": []}
        self.fail: Exception | None = None

    def post(self, door: str, body: dict) -> dict:
        self.calls.append((door, json.loads(json.dumps(body, allow_nan=False))))
        if self.fail is not None:
            raise self.fail
        if door == "state":
            return {**self.base, **(self.queue.pop(0) if self.queue else {})}
        return {"ok": True, "status": "stored"}

    def next(self, **reply) -> None:
        self.queue.append(reply)

    def states(self) -> list[dict]:
        return [b for d, b in self.calls if d == "state"]

    def results(self) -> list[dict]:
        return [b for d, b in self.calls if d == "result"]


def cmd(cid: int, kind: str, **kw) -> dict:
    base = {"id": cid, "tag": f"SM{cid}", "kind": kind, "symbol": None, "side": None, "order_type": None,
            "volume": None, "price": None, "stoplimit": None, "sl": None, "tp": None, "expire_minutes": None,
            "deviation": 20, "ticket": None, "magic": 530600, "comment": f"SM{cid}", "ttl_s": 10}
    base.update(kw)
    return base


@pytest.fixture
def env(tmp_path):
    """A fresh made-up broker, platform and clock, and a factory for workers that share one journal file."""
    fake.reset(password=PASSWORD)
    plat, clock = Platform(), Clock()
    tdir = tmp_path / "accounts"
    (tdir / "7").mkdir(parents=True)

    class Env:
        pass

    e = Env()
    e.tmp, e.plat, e.clock, e.tdir = tmp_path, plat, clock, tdir
    e.stop_file = tmp_path / "GLOBAL_STOP"
    e.journal_path = tmp_path / "journal" / "7.jsonl"

    def make(**kw) -> core.Worker:
        args = dict(mt5=fake, post=plat.post, account_id=7, login=str(fake.broker().login), server=SERVER,
                    password=PASSWORD, cred_revision=1, terminal_path=tdir / "7" / "terminal64.exe",
                    terminals_dir=tdir, journal=core.Journal(e.journal_path), max_lot=1.0, stop_file=e.stop_file,
                    clock=clock, wall=lambda: fake.broker().now(), seq_start=0)
        args.update(kw)
        return core.Worker(**args)

    def connected(**kw) -> core.Worker:
        w = make(**kw)
        assert w.step() is not None and w.status == "connected"
        return w

    def run(w: core.Worker, *commands: dict) -> list[dict]:
        before = len(plat.results())
        plat.next(commands=list(commands))
        w.step()
        return plat.results()[before:]

    e.make, e.connected, e.run = make, connected, run
    return e


def open_buy(env, w, cid=1, volume=0.10, symbol="XAUUSD", **kw) -> int:
    (res,) = env.run(w, cmd(cid, "open", symbol=symbol, side="BUY", volume=volume, **kw))
    assert res["outcome"] == "done", res
    return res["order"]


def place_limit(env, w, cid=2, **kw) -> int:
    bid = fake.symbol_info_tick("EURUSD").bid
    (res,) = env.run(w, cmd(cid, "pending", symbol="EURUSD", order_type="BUY_LIMIT", volume=0.10,
                            price=round(bid - 0.0100, 5), **kw))
    assert res["outcome"] == "done", res
    return res["order"]


# --- §1: the seal -----------------------------------------------------------------------------------------------------
def test_seal_round_trip_and_fingerprint_form():
    key = bridge.generate_key()
    raw = core.public_key_raw(key)
    assert len(raw) == 65 and raw[0] == 4 and base64.b64decode(core.public_key_b64(key)) == raw
    fp = core.fingerprint(key)
    assert len(fp) == 64 and fp == fp.lower() and int(fp, 16) >= 0
    shown = core.fingerprint_display(fp)
    assert shown.split(" ") == [fp[i:i + 4] for i in range(0, 32, 4)] and len(shown.split(" ")) == 8
    opened = core.open_seal(key, seal(raw, "90000001", "ICMarketsEU-Demo", PASSWORD), "90000001", "ICMarketsEU-Demo")
    assert opened == {"login": "90000001", "server": "ICMarketsEU-Demo", "password": PASSWORD}


def test_a_seal_for_another_login_or_server_is_refused():
    key = bridge.generate_key()
    raw = core.public_key_raw(key)
    blob = seal(raw, "90000001", "ICMarketsEU-Demo", PASSWORD)
    for login, server in (("90000002", "ICMarketsEU-Demo"), ("90000001", "ICMarketsEU-MT5-5")):
        with pytest.raises(core.SealError) as err:
            core.open_seal(key, blob, login, server)
        assert PASSWORD not in str(err.value)
    # The outside (AAD) says this account, the inside says another: opened, read, and still refused.
    for inner in ({"login": "99", "server": "ICMarketsEU-Demo", "password": PASSWORD},
                  {"login": "90000001", "server": "Other-Live", "password": PASSWORD}):
        crossed = seal(raw, "90000001", "ICMarketsEU-Demo", PASSWORD, inner=inner)
        with pytest.raises(core.SealError, match="another login / server") as err:
            core.open_seal(key, crossed, "90000001", "ICMarketsEU-Demo")
        assert PASSWORD not in str(err.value)


def test_a_tampered_or_foreign_seal_does_not_open():
    key = bridge.generate_key()
    raw = core.public_key_raw(key)
    blob = seal(raw, "1", "S", PASSWORD)
    head, e_pub, nonce, ct = blob.split(".")
    body = bytearray(base64.b64decode(ct))
    body[3] ^= 0x01
    with pytest.raises(core.SealError):
        core.open_seal(key, ".".join([head, e_pub, nonce, base64.b64encode(bytes(body)).decode()]), "1", "S")
    with pytest.raises(core.SealError):
        core.open_seal(bridge.generate_key(), blob, "1", "S")          # sealed to another bridge's key
    for junk in ("", "tt2.a.b.c", "tt1.only.three", "tt1.!!!.###.$$$", None):
        with pytest.raises(core.SealError):
            core.open_seal(key, junk, "1", "S")


# --- configuration, key file, HTTP ------------------------------------------------------------------------------------
def test_http_is_refused_for_any_host_but_this_machine():
    assert bridge.check_platform_url("https://app.example.test/") == "https://app.example.test"
    assert bridge.check_platform_url("http://127.0.0.1:8000") == "http://127.0.0.1:8000"
    assert bridge.check_platform_url("http://localhost:8000") == "http://localhost:8000"
    for bad in ("http://app.example.test", "http://10.0.0.5:8000", "ftp://x", "app.example.test", "",
                "http://localhost.evil.test"):
        with pytest.raises(bridge.ConfigError):
            bridge.check_platform_url(bad)
    with pytest.raises(bridge.ConfigError):
        bridge.PlatformClient("http://app.example.test", "ttb_x", session=object())


def test_init_writes_config_and_key_and_fingerprint_prints_the_same(tmp_path, capsys, monkeypatch):
    cfg_path = tmp_path / "bridge" / "config.json"
    assert bridge.main(["--config", str(cfg_path), "init", "--platform", "https://app.example.test", "--name", "desk"]) == 0
    first = capsys.readouterr().out
    cfg = bridge.load_config(cfg_path)
    assert cfg.max_lot == 1.0 and cfg.global_stop_file == r"C:\brotherbot\GLOBAL_STOP"
    assert str(cfg.terminals_dir) == r"C:\SignalMeshTerminal\accounts" and cfg.platform == "https://app.example.test"
    shown = core.fingerprint_display(core.fingerprint(bridge.load_key(cfg.key_path)))
    assert shown in first
    assert bridge.main(["--config", str(cfg_path), "fingerprint"]) == 0
    assert capsys.readouterr().out.splitlines()[0] == shown
    # A second init never replaces the key: every sealed password depends on it.
    before = cfg.key_path.read_bytes()
    assert bridge.main(["--config", str(cfg_path), "init", "--platform", "https://app.example.test", "--name", "desk"]) == 0
    assert cfg.key_path.read_bytes() == before
    assert bridge.main(["--config", str(cfg_path), "init", "--platform", "http://app.example.test", "--name", "d"]) == 2
    # The token: the environment first, then token.txt; neither is ever in config.json.
    monkeypatch.delenv("TT_BRIDGE_TOKEN", raising=False)
    with pytest.raises(bridge.ConfigError):
        bridge.read_token(cfg.dir)
    (cfg.dir / "token.txt").write_text("ttb_from_file\n", encoding="utf-8")
    assert bridge.read_token(cfg.dir) == "ttb_from_file"
    monkeypatch.setenv("TT_BRIDGE_TOKEN", "ttb_from_env")
    assert bridge.read_token(cfg.dir) == "ttb_from_env"
    assert "ttb_" not in cfg_path.read_text(encoding="utf-8")


def test_platform_client_gives_401_and_404_their_own_meaning():
    class Resp:
        def __init__(self, code, data=None):
            self.status_code, self._data = code, data

        def json(self):
            if self._data is None:
                raise ValueError("no json")
            return self._data

    class Session:
        def __init__(self):
            self.seen, self.answer = [], Resp(200, {"ok": True})

        def post(self, url, **kw):
            self.seen.append((url, kw))
            return self.answer

    s = Session()
    client = bridge.PlatformClient("https://app.example.test", "ttb_secret", session=s)
    assert client.post("hello", {"a": 1}) == {"ok": True}
    url, kw = s.seen[0]
    assert url == "https://app.example.test/webhooks/tt/bridge/hello"
    assert kw["headers"]["Authorization"] == "Bearer ttb_secret" and kw["allow_redirects"] is False
    s.answer = Resp(401)
    with pytest.raises(core.Unauthorized):
        client.post("state", {})
    s.answer = Resp(404)
    with pytest.raises(core.ModuleOff):
        client.post("state", {})
    for other in (Resp(500), Resp(302), Resp(200, None), Resp(200, [1])):
        s.answer = other
        with pytest.raises(core.PlatformError) as err:
            client.post("state", {})
        assert "ttb_secret" not in str(err.value)


# --- the terminal folder ----------------------------------------------------------------------------------------------
def test_a_terminal_outside_terminals_dir_is_never_initialised(env):
    outside = env.tmp / "MT5_real"
    outside.mkdir()
    for bad in (outside / "terminal64.exe", env.tdir / ".." / "MT5_real" / "terminal64.exe", env.tdir,
                env.tdir / "7" / "notepad.exe"):
        with pytest.raises(core.PathRefused):
            core.ensure_inside(bad, env.tdir)
    assert core.ensure_inside(env.tdir / "7" / "terminal64.exe", env.tdir).name == "terminal64.exe"
    w = env.make(terminal_path=outside / "terminal64.exe")
    w.step()
    env.clock.t += 600
    w.step()
    assert fake.broker().init_calls == [] and w.status == "error" and "outside" in w.detail
    assert env.plat.states()[-1]["conn"]["status"] == "error"


@pytest.mark.skipif(os.name == "nt", reason="needs a symlink without admin rights")
def test_a_link_inside_the_folder_that_points_outside_is_refused(env):
    real = env.tmp / "MT5_real"
    real.mkdir()
    (real / "terminal64.exe").write_text("x")
    (env.tdir / "9").symlink_to(real, target_is_directory=True)
    with pytest.raises(core.PathRefused):
        core.ensure_inside(env.tdir / "9" / "terminal64.exe", env.tdir)


# --- connect and the state push ---------------------------------------------------------------------------------------
def test_first_state_after_connect_is_full_and_says_simulated(env):
    w = env.make()
    assert w.step() == core.FAST_S
    call = fake.broker().init_calls[0]
    assert call["portable"] is True and call["login"] == fake.broker().login and call["server"] == SERVER
    assert call["timeout"] == 60000 and Path(call["path"]) == (env.tdir / "7" / "terminal64.exe").resolve()
    st = env.plat.states()[0]
    assert st["account_id"] == 7 and st["cred_revision"] == 1 and st["seq"] == 1 and st["full"] is True
    assert st["conn"] == {"status": "connected", "detail": "", "terminal_connected": True, "trade_allowed": True,
                          "ping_ms": 21.0}
    assert st["account"]["trade_mode"] == 0 and st["account"]["company"] == "SIMULATED BROKER — NOT REAL"
    assert st["account"]["server"] == "SIMULATED" and st["positions"] == [] and st["orders"] == []
    assert set(st["all_symbols"]) >= {"XAUUSD", "XAGUSD", "EURUSD", "GBPUSD", "USDJPY", "US100", "US500", "US30", "ETHUSD"}
    assert st["server_now"] is None and "quotes" not in st
    w.step()
    second = env.plat.states()[1]
    assert second["full"] is False and "all_symbols" not in second and second["seq"] == 2
    env.clock.t += 31
    w.step()
    assert env.plat.states()[2]["full"] is True               # and again every 30 s


def test_quote_age_is_null_until_the_bridge_itself_saw_a_change(env):
    w = env.connected()
    env.plat.base["watch"] = ["XAUUSD", "EURUSD"]
    w.step()                                                   # this reply carries the watch list
    w.step()
    st = env.plat.states()[-1]
    q = st["quotes"]["XAUUSD"]
    assert q["age_s"] is None and q["bid"] > 0 and q["time"] == int(fake.broker().now())
    assert q["spread_points"] == 12.0 and st["server_now"] == q["time"]
    rules = st["symbols"]["XAUUSD"]
    assert rules["digits"] == 2 and rules["contract_size"] == 100.0 and rules["volume_step"] == 0.01
    assert rules["margin_1lot_buy"] > 0 and rules["margin_1lot_sell"] > 0 and rules["filling_mode"] == 3
    env.clock.t += 5
    w.step()                                                   # five seconds later, the same quote: still not known
    assert env.plat.states()[-1]["quotes"]["XAUUSD"]["age_s"] is None
    fake.advance(1)
    env.clock.t += 1
    w.step()
    assert env.plat.states()[-1]["quotes"]["XAUUSD"]["age_s"] == 0.0
    env.clock.t += 4
    w.step()                                                   # no new tick for four seconds
    assert env.plat.states()[-1]["quotes"]["XAUUSD"]["age_s"] == 4.0
    assert "symbols" not in env.plat.states()[-1]
    env.clock.t += 61
    fake.broker().margin_calc_none = True
    w.step()
    assert env.plat.states()[-1]["symbols"]["EURUSD"]["margin_1lot_buy"] is None      # null, never an estimate


def test_wrong_password_is_login_failed_and_is_not_hammered(env):
    w = env.make(password="not-the-password-123")
    w.step()
    st = env.plat.states()[-1]
    assert st["conn"]["status"] == "login_failed" and "Authorization failed" in st["conn"]["detail"]
    assert "not-the-password-123" not in json.dumps(st) and "account" not in st and "positions" not in st
    assert len(fake.broker().init_calls) == 1
    for _ in range(5):
        w.step()
    assert len(fake.broker().init_calls) == 1                  # asking the platform again is not logging in again
    env.clock.t += 31
    w.step()
    assert len(fake.broker().init_calls) == 2
    env.clock.t += 31
    w.step()
    assert len(fake.broker().init_calls) == 2                  # the second wait is 60 s
    env.clock.t += 30
    w.step()
    assert len(fake.broker().init_calls) == 3
    # A command that arrives while not logged in is refused, not queued.
    (res,) = env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.1))
    assert (res["outcome"], res["guard"]) == ("not_executed", "NOT_CONNECTED") and fake.send_log() == []


def test_lost_link_sends_no_old_numbers_and_a_full_state_on_return(env):
    w = env.connected()
    open_buy(env, w)
    fake.set_connected(False)
    w.step()
    st = env.plat.states()[-1]
    assert st["conn"]["status"] == "lost" and st["conn"]["terminal_connected"] is False and st["full"] is False
    assert "positions" not in st and "account" not in st and "orders" not in st and "quotes" not in st
    fake.set_connected(True)
    w.step()
    st = env.plat.states()[-1]
    assert st["conn"]["status"] == "connected" and st["full"] is True and len(st["positions"]) == 1


def test_a_read_that_failed_is_left_out_and_never_becomes_an_empty_list(env):
    w = env.connected()
    open_buy(env, w)
    fake.broker().fail_reads.add("positions_get")
    env.clock.t += 31
    w.step()
    st = env.plat.states()[-1]
    assert "positions" not in st and st["full"] is False and "account" in st and st["orders"] == []
    fake.broker().fail_reads.clear()
    w.step()
    assert env.plat.states()[-1]["full"] is True and len(env.plat.states()[-1]["positions"]) == 1


@pytest.mark.parametrize("reply", [{"desired": "disconnected"}, {"cred_revision": 2}, {"desired": None}])
def test_not_wanted_or_a_new_credential_ends_the_worker(env, reply):
    w = env.connected()
    env.plat.next(commands=[cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.1)], **reply)
    assert w.step() is None
    assert fake.broker().shutdown_calls == 1 and fake.broker().initialized is False
    assert w.ended and w._password is None and fake.send_log() == []     # the command in that reply is not run
    n = len(env.plat.calls)
    assert w.step() is None and len(env.plat.calls) == n


def test_bars_for_the_open_chart_and_history_after_a_command(env):
    w = env.connected()
    env.plat.base["chart"] = {"symbol": "EURUSD", "tf": "M5", "count": 5000}
    w.step()
    w.step()
    (item,) = env.plat.states()[-1]["bars"]
    assert item["symbol"] == "EURUSD" and item["tf"] == "M5" and len(item["bars"]) == 1000      # capped
    newest = item["bars"][-1]
    assert len(newest) == 6 and newest[0] == int(fake.broker().now() // 300) * 300
    assert all(b[2] >= max(b[1], b[4]) and b[3] <= min(b[1], b[4]) for b in item["bars"])
    env.plat.base["chart"] = None
    assert "deals" not in env.plat.states()[-1]                # not due: read at connect, then every 10 s
    assert env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.1))[0]["outcome"] == "done"
    w.step()                                                   # right after a command: the broker's own books
    st = env.plat.states()[-1]
    assert [d["type"] for d in st["deals"]] == ["BUY"] and st["deals"][0]["entry"] == "IN"
    assert st["deals"][0]["comment"] == "SM1" and st["deals"][0]["time"] == int(fake.broker().now())
    assert st["hist_orders"][0]["state"] == "FILLED" and st["positions"][0]["type"] == "BUY"
    assert "bars" not in st


def test_401_ends_the_worker_and_forgets_the_password(env):
    w = env.connected()
    env.plat.fail = core.Unauthorized("state")
    with pytest.raises(core.Unauthorized):
        w.step()
    assert w.ended and w._password is None and fake.broker().shutdown_calls == 1
    assert w.step() is None


def test_404_keeps_the_link_and_a_network_error_is_survived(env):
    w = env.connected()
    env.plat.fail = core.ModuleOff("state")
    assert w.step() == 60.0 and not w.ended and fake.broker().initialized
    env.plat.fail = core.PlatformError("state: ConnectionError")
    assert w.step() == core.FAST_S and not w.ended
    env.plat.fail = None
    assert w.step() == core.FAST_S


def test_a_result_that_cannot_be_delivered_is_offered_again_then_left_to_the_journal(env):
    w = env.connected()

    def flaky(door, body, real=env.plat.post):
        if door == "result":
            env.plat.calls.append(("result-failed", body))
            raise core.PlatformError("result: HTTP 502")
        return real(door, body)

    w.post = flaky
    env.plat.next(commands=[cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.1)])
    w.step()
    for _ in range(30):
        w.step()
    failed = [b for d, b in env.plat.calls if d == "result-failed"]
    assert len(failed) == core.RESULT_RETRIES and len(fake.send_log()) == 1       # not for ever, and never re-sent
    w.post = env.plat.post
    env.plat.next(unresolved=[{"id": 1, "tag": "SM1", "kind": "open"}])           # the platform asks: the journal answers
    w.step()
    assert env.plat.results()[-1]["outcome"] == "done" and env.plat.results()[-1]["command_id"] == 1
    assert len(fake.send_log()) == 1


# --- guards at the last hop -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("mode", [2, 1])
def test_an_account_the_broker_does_not_call_demo_refuses_every_kind(env, mode):
    w = env.connected()
    pos = open_buy(env, w, 1)
    order = place_limit(env, w, 2)
    sent = len(fake.send_log())
    fake.set_trade_mode(mode)
    every = [cmd(10, "open", symbol="XAUUSD", side="BUY", volume=0.01),
             cmd(11, "pending", symbol="EURUSD", order_type="BUY_LIMIT", volume=0.01, price=1.0),
             cmd(12, "modify", ticket=pos, sl=1.0), cmd(13, "close", ticket=pos),
             cmd(14, "cancel", ticket=order), cmd(15, "modify_order", ticket=order, price=1.0)]
    results = env.run(w, *every)
    assert [(r["outcome"], r["guard"]) for r in results] == [("not_executed", "LIVE_ACCOUNT")] * 6
    assert len(fake.send_log()) == sent and pos in fake.book()["positions"] and order in fake.book()["orders"]
    assert not hasattr(w, "allow_live") and "allow_live" not in bridge.DEFAULTS


def test_trade_mode_that_cannot_be_read_is_unknown_and_refused(env):
    w = env.connected()
    fake.set_trade_mode(None)
    (res,) = env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.01))
    assert (res["outcome"], res["guard"]) == ("not_executed", "TRADE_MODE_UNKNOWN")
    fake.set_trade_mode(0)
    fake.broker().fail_reads.add("account_info")
    (res,) = env.run(w, cmd(2, "open", symbol="XAUUSD", side="BUY", volume=0.01))
    assert (res["outcome"], res["guard"]) == ("not_executed", "TRADE_MODE_UNKNOWN") and fake.send_log() == []


def test_a_terminal_on_another_login_is_refused(env):
    w = env.connected()
    fake.broker().login += 1                                   # the terminal now answers for somebody else
    (res,) = env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.01))
    assert (res["outcome"], res["guard"]) == ("not_executed", "LOGIN_MISMATCH") and fake.send_log() == []


def test_global_stop_refuses_new_exposure_and_never_a_close(env):
    w = env.connected()
    pos = open_buy(env, w, 1)
    order = place_limit(env, w, 2)
    other = place_limit(env, w, 3)
    env.stop_file.write_text("stop")
    results = env.run(w, cmd(10, "open", symbol="XAUUSD", side="BUY", volume=0.01),
                      cmd(11, "pending", symbol="EURUSD", order_type="BUY_LIMIT", volume=0.01, price=1.0),
                      cmd(12, "modify_order", ticket=order, price=1.0),
                      cmd(13, "modify", ticket=pos, sl=1.0), cmd(14, "cancel", ticket=other), cmd(15, "close", ticket=pos))
    assert [(r["outcome"], r["guard"]) for r in results] == [("not_executed", "GLOBAL_STOP")] * 3 + [("done", None)] * 3
    book = fake.book()
    assert pos not in book["positions"] and other not in book["orders"] and order in book["orders"]
    env.stop_file.unlink()
    assert env.run(w, cmd(16, "open", symbol="XAUUSD", side="BUY", volume=0.01))[0]["outcome"] == "done"


@pytest.mark.parametrize("error", [PermissionError("denied"), OSError("the device is not ready"), RuntimeError("x")])
def test_a_stop_file_that_cannot_be_read_counts_as_present_for_opens_only(env, error):
    def stat(_path):
        raise error

    w = env.connected()
    pos = open_buy(env, w, 1)
    w._stat = stat
    (res,) = env.run(w, cmd(2, "open", symbol="XAUUSD", side="BUY", volume=0.01))
    assert (res["outcome"], res["guard"]) == ("not_executed", "GLOBAL_STOP") and "cannot be read" in res["comment"]
    assert env.run(w, cmd(3, "close", ticket=pos))[0]["outcome"] == "done"
    assert env.run(env.connected(stop_file=None, journal=core.Journal(env.tmp / "j2.jsonl")),
                   cmd(4, "open", symbol="XAUUSD", side="BUY", volume=0.01))[0]["guard"] == "GLOBAL_STOP"


def test_max_lot_too_old_not_connected_symbol_unknown(env):
    w = env.connected(max_lot=0.5)
    (res,) = env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.51))
    assert (res["outcome"], res["guard"]) == ("not_executed", "MAX_LOT")
    (res,) = env.run(w, cmd(2, "pending", symbol="EURUSD", order_type="SELL_STOP", volume=2.0, price=1.0))
    assert res["guard"] == "MAX_LOT"
    assert env.run(w, cmd(3, "open", symbol="XAUUSD", side="BUY", volume=0.5))[0]["outcome"] == "done"

    res = w.handle_command(cmd(4, "open", symbol="XAUUSD", side="BUY", volume=0.1, ttl_s=10), env.clock() - 10.5)
    assert (res["outcome"], res["guard"]) == ("not_executed", "TOO_OLD")
    res = w.handle_command(cmd(5, "open", symbol="XAUUSD", side="BUY", volume=0.1, ttl_s=10), env.clock() - 9.5)
    assert res["outcome"] == "done"

    (res,) = env.run(w, cmd(6, "open", symbol="DOGEUSD", side="BUY", volume=0.1))
    assert (res["outcome"], res["guard"]) == ("not_executed", "SYMBOL_UNKNOWN")
    fake.set_connected(False)
    res = w.handle_command(cmd(7, "open", symbol="XAUUSD", side="BUY", volume=0.1), env.clock())
    assert (res["outcome"], res["guard"]) == ("not_executed", "NOT_CONNECTED")
    assert len(fake.send_log()) == 2


@pytest.mark.parametrize("bad", [
    dict(kind="open", symbol="XAUUSD", side="BUY", volume=None),            # no lot is NOT 0.01
    dict(kind="open", symbol="XAUUSD", side="BUY", volume=0),
    dict(kind="open", symbol="XAUUSD", side="LONG", volume=0.1),
    dict(kind="open", symbol="XAUUSD", side="BUY", volume="0.1"),
    dict(kind="open", symbol="XAUUSD", side="BUY", volume=0.1, ttl_s=None),
    dict(kind="open", symbol="XAUUSD", side="BUY", volume=0.1, comment="hello"),
    dict(kind="open", symbol="XAUUSD", side="BUY", volume=0.1, sl=-1),
    dict(kind="open", symbol="XAUUSD", side="BUY", volume=True),
    dict(kind="buy", symbol="XAUUSD", side="BUY", volume=0.1),
    dict(kind="pending", symbol="EURUSD", order_type="MARKET", volume=0.1, price=1.0),
    dict(kind="pending", symbol="EURUSD", order_type="BUY_STOP_LIMIT", volume=0.1, price=1.2),
    dict(kind="pending", symbol="EURUSD", order_type="BUY_LIMIT", volume=0.1),
    dict(kind="close", ticket=None), dict(kind="cancel", ticket="12"), dict(kind="modify", ticket=0),
])
def test_a_malformed_command_is_refused_and_nothing_is_filled_in(env, bad):
    w = env.connected()
    kind = bad.pop("kind")
    (res,) = env.run(w, cmd(1, kind, **bad))
    assert (res["outcome"], res["guard"]) == ("not_executed", "BAD_COMMAND") and fake.send_log() == []


def test_order_check_gates_new_exposure_and_only_notes_on_a_close(env):
    w = env.connected()
    pos = open_buy(env, w, 1)
    fake.force_next_check(retcode=10019, comment="No money")
    (res,) = env.run(w, cmd(2, "open", symbol="XAUUSD", side="BUY", volume=0.1))
    assert (res["outcome"], res["guard"], res["retcode"]) == ("not_executed", "ORDER_CHECK", 10019)
    assert "No money" in res["comment"] and res["retcode_name"] == "NO_MONEY" and len(fake.send_log()) == 1
    fake.force_next_check(returns_none=True)
    (res,) = env.run(w, cmd(3, "pending", symbol="EURUSD", order_type="BUY_LIMIT", volume=0.1, price=1.0))
    assert (res["outcome"], res["guard"]) == ("not_executed", "ORDER_CHECK") and len(fake.send_log()) == 1
    # A pre-flight check must never be the thing that stops a position from being closed.
    fake.force_next_check(retcode=10019, comment="No money")
    (res,) = env.run(w, cmd(4, "close", ticket=pos))
    assert res["outcome"] == "done" and "order_check" in res["comment"] and pos not in fake.book()["positions"]


# --- each kind, end to end, checked in the broker's own book ----------------------------------------------------------
@pytest.mark.parametrize("side", ["BUY", "SELL"])
def test_market_order(env, side):
    w = env.connected()
    tick = fake.symbol_info_tick("XAUUSD")
    (res,) = env.run(w, cmd(1, "open", symbol="XAUUSD", side=side, volume=0.13, sl=None, tp=None, deviation=25))
    assert (res["outcome"], res["retcode"], res["retcode_name"], res["guard"]) == ("done", 10009, "DONE", None)
    assert res["account_id"] == 7 and res["command_id"] == 1 and res["volume"] == 0.13 and res["latency_ms"] == 0
    req = res["request"]
    assert req["action"] == fake.TRADE_ACTION_DEAL and req["volume"] == 0.13 and req["deviation"] == 25
    assert req["price"] == (tick.ask if side == "BUY" else tick.bid) == res["price"]
    assert req["type_filling"] == fake.ORDER_FILLING_FOK and req["magic"] == 530600 and req["comment"] == "SM1"
    assert "sl" not in req and "tp" not in req and "password" not in json.dumps(req)
    (pos,) = fake.book()["positions"].values()
    assert pos["ticket"] == res["order"] and pos["volume"] == 0.13 and pos["comment"] == "SM1"
    assert pos["type"] == (0 if side == "BUY" else 1) and fake.book()["deals"][0]["ticket"] == res["deal"]


def test_filling_mode_follows_the_symbol_and_long_comments_are_cut(env, monkeypatch):
    w = env.connected()
    info = fake.symbol_info("XAUUSD")
    for mask, want in ((1, fake.ORDER_FILLING_FOK), (2, fake.ORDER_FILLING_IOC), (3, fake.ORDER_FILLING_FOK),
                       (0, fake.ORDER_FILLING_RETURN)):
        assert w._filling(info._replace(filling_mode=mask)) == want
    (res,) = env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.1, comment="SM1 " + "x" * 60))
    assert len(res["request"]["comment"]) == 31 and res["request"]["comment"].startswith("SM1 ")


@pytest.mark.parametrize("order_type,offset", [("BUY_LIMIT", -0.01), ("SELL_LIMIT", 0.01), ("BUY_STOP", 0.01),
                                               ("SELL_STOP", -0.01), ("BUY_STOP_LIMIT", 0.01), ("SELL_STOP_LIMIT", -0.01)])
def test_pending_order_of_every_type(env, order_type, offset):
    w = env.connected()
    tick = fake.symbol_info_tick("EURUSD")
    price = round(tick.bid + offset, 5)
    extra = {"stoplimit": round(price - offset / 2, 5)} if order_type.endswith("STOP_LIMIT") else {}
    (res,) = env.run(w, cmd(1, "pending", symbol="EURUSD", order_type=order_type, volume=0.2, price=price,
                            sl=round(price - 0.005, 5), tp=round(price + 0.005, 5), **extra))
    assert (res["outcome"], res["retcode"], res["retcode_name"]) == ("done", 10008, "PLACED")
    req = res["request"]
    assert req["action"] == fake.TRADE_ACTION_PENDING and req["type"] == getattr(fake, f"ORDER_TYPE_{order_type}")
    assert req["type_filling"] == fake.ORDER_FILLING_RETURN and req["type_time"] == fake.ORDER_TIME_GTC
    assert "expiration" not in req and req["price"] == price
    (order,) = fake.book()["orders"].values()
    assert order["ticket"] == res["order"] and order["price_open"] == price and order["volume_initial"] == 0.2
    assert order["price_stoplimit"] == extra.get("stoplimit", 0.0) and order["comment"] == "SM1"
    env.clock.t += 31
    w.step()
    shown = env.plat.states()[-1]["orders"][0]
    assert shown["type"] == order_type and shown["state"] == "PLACED" and shown["type_time"] == "GTC"


def test_pending_expiry_is_counted_on_the_brokers_clock_never_the_pc(env):
    w = env.connected(wall=lambda: 123.0)                      # a PC clock that is plainly wrong
    tick = fake.symbol_info_tick("EURUSD")
    (res,) = env.run(w, cmd(1, "pending", symbol="EURUSD", order_type="BUY_LIMIT", volume=0.1,
                            price=round(tick.bid - 0.01, 5), expire_minutes=90))
    assert res["outcome"] == "done"
    assert res["request"]["type_time"] == fake.ORDER_TIME_SPECIFIED
    assert res["request"]["expiration"] == tick.time + 90 * 60
    (order,) = fake.book()["orders"].values()
    assert order["time_expiration"] == tick.time + 5400


def test_modify_sets_and_removes_sl_tp(env):
    w = env.connected()
    pos = open_buy(env, w, 1)
    price = fake.book()["positions"][pos]["price_open"]
    (res,) = env.run(w, cmd(2, "modify", ticket=pos, sl=round(price - 20, 2), tp=round(price + 40, 2)))
    assert (res["outcome"], res["retcode"]) == ("done", 10009)
    assert res["request"]["action"] == fake.TRADE_ACTION_SLTP and res["request"]["position"] == pos
    held = fake.book()["positions"][pos]
    assert (held["sl"], held["tp"]) == (round(price - 20, 2), round(price + 40, 2))
    (res,) = env.run(w, cmd(3, "modify", ticket=pos, sl=None, tp=round(price + 40, 2)))
    assert res["outcome"] == "done" and fake.book()["positions"][pos]["sl"] == 0.0        # null = none
    (res,) = env.run(w, cmd(4, "modify", ticket=pos + 999, sl=1.0))
    assert (res["outcome"], res["guard"]) == ("not_executed", "BAD_COMMAND") and "not open" in res["comment"]


def test_close_whole_and_partial(env):
    w = env.connected()
    pos = open_buy(env, w, 1, volume=0.30)
    tick = fake.symbol_info_tick("XAUUSD")
    (res,) = env.run(w, cmd(2, "close", ticket=pos, volume=0.10))
    assert res["outcome"] == "done" and res["volume"] == 0.10
    req = res["request"]
    assert req["position"] == pos and req["type"] == fake.ORDER_TYPE_SELL and req["price"] == tick.bid
    assert req["volume"] == 0.10 and req["symbol"] == "XAUUSD"
    assert fake.book()["positions"][pos]["volume"] == pytest.approx(0.20)
    (res,) = env.run(w, cmd(3, "close", ticket=pos))                 # null volume = all that is left
    assert res["outcome"] == "done" and res["request"]["volume"] == pytest.approx(0.20)
    assert fake.book()["positions"] == {}
    assert [d["entry"] for d in fake.book()["deals"]] == [0, 1, 1]
    (res,) = env.run(w, cmd(4, "close", ticket=pos))
    assert (res["outcome"], res["guard"]) == ("not_executed", "BAD_COMMAND")
    # More than is held goes out exactly as given; it is the BROKER that says no.
    pos2 = open_buy(env, w, 5, volume=0.10)
    (res,) = env.run(w, cmd(6, "close", ticket=pos2, volume=0.50))
    assert (res["outcome"], res["retcode"], res["retcode_name"]) == ("rejected", 10038, "INVALID_CLOSE_VOLUME")
    assert fake.book()["positions"][pos2]["volume"] == 0.10


def test_cancel_and_modify_order(env):
    w = env.connected()
    order = place_limit(env, w, 1, sl=1.0, tp=1.5)
    old_price = fake.book()["orders"][order]["price_open"]
    (res,) = env.run(w, cmd(2, "modify_order", ticket=order, price=round(old_price - 0.002, 5), sl=1.01, tp=None,
                            expire_minutes=30))
    assert (res["outcome"], res["retcode"]) == ("done", 10009)
    assert res["request"]["action"] == fake.TRADE_ACTION_MODIFY and res["request"]["order"] == order
    book = fake.book()["orders"][order]
    assert (book["price_open"], book["sl"], book["tp"]) == (round(old_price - 0.002, 5), 1.01, 0.0)
    assert book["type_time"] == fake.ORDER_TIME_SPECIFIED
    assert book["time_expiration"] == fake.symbol_info_tick("EURUSD").time + 1800
    (res,) = env.run(w, cmd(3, "cancel", ticket=order))
    assert (res["outcome"], res["retcode"]) == ("done", 10009)
    assert res["request"] == {"action": fake.TRADE_ACTION_REMOVE, "order": order, "comment": "SM3", "magic": 530600}
    assert fake.book()["orders"] == {} and fake.book()["hist_orders"][-1]["state"] == fake.ORDER_STATE_CANCELED
    (res,) = env.run(w, cmd(4, "cancel", ticket=order))
    assert (res["outcome"], res["guard"]) == ("not_executed", "BAD_COMMAND")


def test_partial_fill_is_partial_with_the_filled_volume_not_an_error(env):
    w = env.connected()
    fake.force_next_send(fill=0.04)
    (res,) = env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.10))
    assert (res["outcome"], res["retcode"], res["retcode_name"]) == ("partial", 10010, "DONE_PARTIAL")
    assert res["volume"] == 0.04 and res["request"]["volume"] == 0.10
    (pos,) = fake.book()["positions"].values()
    assert pos["volume"] == 0.04


def test_broker_rejection_carries_the_brokers_code_and_words(env):
    w = env.connected()
    fake.force_next_send(retcode=10006, comment="Request rejected")
    (res,) = env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.10))
    assert (res["outcome"], res["retcode"], res["retcode_name"], res["comment"]) == ("rejected", 10006, "REJECT", "Request rejected")
    assert res["guard"] is None and res["order"] is None and res["deal"] is None and res["volume"] is None
    assert fake.book()["positions"] == {}
    fake.force_next_send(retcode=10999, comment="?")
    assert env.run(w, cmd(2, "open", symbol="XAUUSD", side="BUY", volume=0.10))[0]["retcode_name"] == "RETCODE_10999"
    # A volume the broker's step does not allow goes out as given and comes back as the broker's own refusal.
    (res,) = env.run(w, cmd(3, "open", symbol="XAUUSD", side="BUY", volume=0.105))
    assert res["request"] is None or res["request"]["volume"] == 0.105
    assert res["outcome"] == "not_executed" and res["guard"] == "ORDER_CHECK" and res["retcode"] == 10014


# --- never twice, never assumed ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("how", ["none", "raise"])
def test_no_answer_is_looked_up_by_tag_and_found(env, how):
    w = env.connected()
    fake.force_next_send(**({"returns_none": True} if how == "none" else {"raises": RuntimeError("pipe broken")}))
    (res,) = env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.10))
    assert res["outcome"] == "done" and res["volume"] == 0.10 and "tag" in res["comment"]
    assert res["deal"] == fake.book()["deals"][0]["ticket"] and res["price"] == fake.book()["deals"][0]["price"]
    assert len(fake.send_log()) == 1 and len(fake.book()["positions"]) == 1


def test_no_answer_and_not_at_the_broker_is_unknown_then_absent_after_20s(env):
    w = env.connected()
    fake.force_next_send(returns_none=True, apply=False)
    (res,) = env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.10))
    assert res["outcome"] == "unknown" and res["guard"] is None and res["request"]["volume"] == 0.10
    lost = {"id": 1, "tag": "SM1", "kind": "open", "symbol": "XAUUSD", "ticket": None, "sent_at": "x"}
    env.clock.t += 19
    env.plat.next(unresolved=[lost])
    w.step()
    assert env.plat.results()[-1]["outcome"] == "unknown"               # 19 s: too early to call it absent
    env.clock.t += 2
    env.plat.next(unresolved=[lost])
    w.step()                                                            # asked again too soon: the broker is left alone
    assert len(env.plat.results()) == 2
    env.clock.t += 5
    env.plat.next(unresolved=[lost])
    w.step()
    last = env.plat.results()[-1]
    assert (last["outcome"], last["guard"]) == ("not_executed", "NOT_FOUND_AT_BROKER")
    assert len(fake.send_log()) == 1 and fake.book()["positions"] == {}
    # ... and from then on the same answer, without asking the broker.
    env.plat.next(commands=[cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.10)])
    w.step()
    assert env.plat.results()[-1]["guard"] == "NOT_FOUND_AT_BROKER" and len(fake.send_log()) == 1


def test_absence_is_never_concluded_from_a_book_that_could_not_be_read(env):
    w = env.connected()
    fake.force_next_send(returns_none=True, apply=True)
    fake.broker().fail_reads.add("history_deals_get")
    (res,) = env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.10))
    assert res["outcome"] == "unknown"
    env.clock.t += 60
    env.plat.next(unresolved=[{"id": 1, "tag": "SM1", "kind": "open"}])
    w.step()
    assert env.plat.results()[-1]["outcome"] == "unknown"               # a minute later and still not "absent"
    fake.broker().fail_reads.clear()
    env.clock.t += 6
    env.plat.next(unresolved=[{"id": 1, "tag": "SM1", "kind": "open"}])
    w.step()
    assert env.plat.results()[-1]["outcome"] == "done"


def test_the_same_command_id_twice_reaches_the_broker_once(env):
    w = env.connected()
    order = cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.10)
    first, second = env.run(w, order, dict(order))
    assert first == second and first["outcome"] == "done"
    (third,) = env.run(w, dict(order))
    assert third == first and len(fake.send_log()) == 1 and len(fake.book()["positions"]) == 1
    # A refusal is final too: the same id is not tried again when the stop file is gone.
    env.stop_file.write_text("stop")
    assert env.run(w, cmd(2, "open", symbol="XAUUSD", side="BUY", volume=0.10))[0]["guard"] == "GLOBAL_STOP"
    env.stop_file.unlink()
    assert env.run(w, cmd(2, "open", symbol="XAUUSD", side="BUY", volume=0.10))[0]["guard"] == "GLOBAL_STOP"
    assert len(fake.send_log()) == 1


def test_a_restart_with_a_sending_entry_reconciles_and_does_not_resend(env):
    # A worker died between the journal line and the broker's answer. Case A: the order DID reach the broker.
    w1 = env.connected()
    order = cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.10)
    request = w1._build_request(order)
    w1.journal.sending(1, "open", "SM1", None, request)
    assert fake.order_send(request).retcode == 10009
    lines = [json.loads(x) for x in env.journal_path.read_text().splitlines()]
    assert [x["state"] for x in lines] == ["sending"]
    fake.shutdown()

    w2 = env.connected()                                       # a new process: a new Worker on the same journal file
    (res,) = env.run(w2, dict(order))
    assert res["outcome"] == "done" and res["volume"] == 0.10 and len(fake.send_log()) == 1
    assert len(fake.book()["positions"]) == 1

    # Case B: the journal line was written and the process died BEFORE the broker was called.
    w2.journal.sending(2, "open", "SM2", None, {**request, "comment": "SM2"})
    fake.shutdown()
    w3 = env.connected()
    order2 = cmd(2, "open", symbol="XAUUSD", side="BUY", volume=0.10)
    (res,) = env.run(w3, dict(order2))
    assert res["outcome"] == "unknown" and len(fake.send_log()) == 1
    env.clock.t += 21
    (res,) = env.run(w3, dict(order2))
    assert (res["outcome"], res["guard"]) == ("not_executed", "NOT_FOUND_AT_BROKER")
    assert len(fake.send_log()) == 1 and len(fake.book()["positions"]) == 1      # never sent a second time


def test_an_unresolved_command_this_bridge_never_saw(env):
    w = env.connected()
    lost = {"id": 44, "tag": "SM44", "kind": "open", "symbol": "XAUUSD", "ticket": None, "sent_at": "x"}
    env.plat.next(unresolved=[lost])
    w.step()
    assert env.plat.results()[-1]["outcome"] == "unknown"
    env.clock.t += 21
    env.plat.next(unresolved=[lost])
    w.step()
    last = env.plat.results()[-1]
    assert (last["command_id"], last["outcome"], last["guard"]) == (44, "not_executed", "NOT_FOUND_AT_BROKER")
    assert "no send" in last["comment"] and fake.send_log() == []


def test_lost_answers_of_the_other_kinds_are_settled_from_the_brokers_book(env):
    w = env.connected()
    pos = open_buy(env, w, 1, volume=0.30)
    order = place_limit(env, w, 2)
    price = fake.book()["positions"][pos]["price_open"]
    for _ in range(4):
        fake.force_next_send(returns_none=True)
    results = env.run(w, cmd(10, "modify", ticket=pos, sl=round(price - 30, 2)),
                      cmd(11, "close", ticket=pos, volume=0.10),
                      cmd(12, "pending", symbol="EURUSD", order_type="SELL_STOP", volume=0.1, price=1.0),
                      cmd(13, "cancel", ticket=order))
    # The close asked for 0.10 of 0.30 and 0.10 was dealt: the COMMAND is done in full (the journal knows what it asked).
    assert [r["outcome"] for r in results] == ["done", "done", "done", "done"]
    assert results[1]["volume"] == 0.10 and results[2]["order"] in fake.book()["orders"]
    assert fake.book()["positions"][pos]["volume"] == pytest.approx(0.20) and order not in fake.book()["orders"]
    assert fake.book()["positions"][pos]["sl"] == round(price - 30, 2) and len(fake.send_log()) == 6
    fake.force_next_send(returns_none=True, apply=False)
    (res,) = env.run(w, cmd(14, "modify", ticket=pos, sl=round(price - 50, 2)))
    assert res["outcome"] == "unknown"
    env.clock.t += 21
    (res,) = env.run(w, cmd(14, "modify", ticket=pos, sl=round(price - 50, 2)))
    assert (res["outcome"], res["guard"]) == ("not_executed", "NOT_FOUND_AT_BROKER")


def test_a_tag_is_matched_whole():
    assert core.tag_matches("SM12", "SM12") and core.tag_matches("SM12 manual", "SM12")
    assert not core.tag_matches("SM123", "SM12") and not core.tag_matches("SM1", "SM12")
    assert not core.tag_matches(None, "SM12") and not core.tag_matches("SM12", "")


def test_journal_survives_a_torn_last_line(env):
    j = core.Journal(env.journal_path)
    j.sending(1, "open", "SM1", None, {"volume": 0.1})
    j.result(1, {"outcome": "done"}, final=True)
    j.sending(2, "open", "SM2", None, {"volume": 0.1})
    with open(env.journal_path, "a", encoding="utf-8") as fh:
        fh.write('{"id": 3, "state": "send')                   # the power went here
    again = core.Journal(env.journal_path)
    assert again.final(1) == {"outcome": "done"} and again.sent(2)["tag"] == "SM2" and again.final(2) is None
    assert again.sent(3) is None


# --- secrets ----------------------------------------------------------------------------------------------------------
def test_the_password_is_in_no_log_no_journal_and_no_message(env, caplog):
    caplog.set_level(logging.DEBUG)
    records: list[str] = []

    class Capture(logging.Handler):
        def emit(self, record):
            records.append(self.format(record))

    handler = Capture()
    handler.addFilter(core.SECRETS)
    root = logging.getLogger("tt_bridge")
    level_before = root.level
    root.addHandler(handler)
    root.setLevel(logging.DEBUG)
    try:
        w = env.connected()
        pos = open_buy(env, w, 1)
        fake.force_next_send(returns_none=True, apply=False)
        env.run(w, cmd(2, "open", symbol="XAUUSD", side="BUY", volume=0.1), cmd(3, "close", ticket=pos),
                cmd(4, "open", symbol="XAUUSD", side="BUY", volume=9.0))
        fake.shutdown()
        fake.broker().password = "the-broker-changed-it"       # now the same password fails to log in
        w2 = env.make()
        w2.step()
        assert w2.status == "login_failed"
        logging.getLogger("tt_bridge.worker").error("a careless line: %s", PASSWORD)     # even this is caught
        w2.end("test")
    finally:
        root.removeHandler(handler)
        root.setLevel(level_before)
    assert records and any("command id=1 kind=open symbol=XAUUSD volume=0.1 outcome=done retcode=10009" in r for r in records)
    assert PASSWORD not in "\n".join(records) and "a careless line: ***" in "\n".join(records)
    assert PASSWORD not in "\n".join(r.getMessage() for r in caplog.records if "careless" not in r.getMessage())
    for path in env.tmp.rglob("*"):
        if path.is_file():
            assert PASSWORD not in path.read_text(encoding="utf-8", errors="replace"), path
    assert env.journal_path.exists() and PASSWORD not in json.dumps(env.plat.calls)
    assert all(c["password_given"] for c in fake.broker().init_calls) and "password" not in fake.broker().init_calls[0]


# --- the supervisor ---------------------------------------------------------------------------------------------------
class Handle:
    def __init__(self):
        self.is_alive, self.code, self.stopped, self.killed, self.state = True, None, 0, 0, ("connecting", "")

    def alive(self):
        return self.is_alive

    def exit_code(self):
        return self.code

    def status(self):
        return self.state

    def stop(self):
        self.stopped += 1

    def kill(self):
        self.killed += 1
        self.is_alive, self.code = False, -9


@pytest.fixture
def sup_env(tmp_path):
    key = bridge.generate_key()
    cfg = bridge.Config(path=tmp_path / "config.json", platform="https://app.example.test", name="desk",
                        terminals_dir=tmp_path / "accounts", template_dir=tmp_path / "mt5_template", max_lot=1.0,
                        global_stop_file=str(tmp_path / "GLOBAL_STOP"), wipe_terminal_on_disconnect=True)

    class Env:
        pass

    e = Env()
    e.key, e.cfg, e.clock, e.calls, e.spawned, e.accounts, e.fail = key, cfg, Clock(), [], [], [], None
    e.killed_terminals = []

    def post(door, body):
        e.calls.append((door, json.loads(json.dumps(body))))
        if e.fail is not None:
            raise e.fail
        if door == "hello":
            return {"ok": True, "bridge_id": 3, "name": "desk", "key_status": "awaiting_confirmation",
                    "fingerprint": core.fingerprint(key), "poll_s": 2, "now": "x"}
        return {"ok": True, "now": "x", "accounts": e.accounts}

    def spawn(acc, creds, exe):
        h = Handle()
        e.spawned.append((acc, creds, exe, h))
        return h

    def account(aid=7, login="90000001", desired="connected", rev=1, sealed=None, password=PASSWORD):
        if sealed is None:
            sealed = seal(core.public_key_raw(key), login, "ICMarketsEU-Demo", password)
        return {"id": aid, "login": login, "server": "ICMarketsEU-Demo", "broker": "IC Markets EU",
                "desired": desired, "cred_revision": rev, "sealed": sealed}

    def make(is_simulated=True):
        return bridge.Supervisor(cfg=cfg, private_key=key, post=post, spawn=spawn, clock=e.clock,
                                 stop_terminal=lambda exe, base: e.killed_terminals.append(Path(exe)),
                                 is_simulated=is_simulated)

    e.account, e.make = account, make
    return e


def test_hello_says_who_it_is_and_whether_the_broker_is_made_up(sup_env):
    sup = sup_env.make(is_simulated=True)
    sup.hello()
    door, body = sup_env.calls[0]
    assert door == "hello" and set(body) == {"version", "host", "public_key", "simulated", "python", "mt5_package"}
    assert body["simulated"] is True and body["version"] == core.VERSION
    assert base64.b64decode(body["public_key"]) == core.public_key_raw(sup_env.key) and sup.poll_s == 2.0
    assert sup_env.make(is_simulated=False).simulated is False


def test_sync_starts_a_worker_with_the_opened_credential_and_reports_it(sup_env):
    sup = sup_env.make()
    sup_env.accounts = [sup_env.account(7), sup_env.account(8, login="90000002", desired="disconnected", sealed="")]
    sup.sync()
    assert sup_env.calls[0] == ("sync", {"workers": {}})
    ((acc, creds, exe, handle),) = sup_env.spawned
    assert acc["id"] == 7 and creds == {"login": "90000001", "server": "ICMarketsEU-Demo", "password": PASSWORD}
    assert exe == (sup_env.cfg.terminals_dir / "7" / "terminal64.exe").resolve()
    assert (sup_env.cfg.terminals_dir / "7" / bridge.MARKER).is_file()
    handle.state = ("connected", "")
    sup.sync()
    assert sup_env.calls[1][1] == {"workers": {"7": {"alive": True, "cred_revision": 1, "status": "connected", "detail": ""}}}
    assert len(sup_env.spawned) == 1 and PASSWORD not in json.dumps(sup_env.calls)
    assert PASSWORD not in repr(vars(sup))                     # the supervisor keeps no password of its own


def test_seal_failed_and_no_terminal_are_reported_not_retried_blindly(sup_env):
    sup = sup_env.make(is_simulated=False)                     # a real run needs the template; there is none
    wrong = seal(core.public_key_raw(bridge.generate_key()), "90000001", "ICMarketsEU-Demo", PASSWORD)
    sup_env.accounts = [sup_env.account(7, sealed=wrong), sup_env.account(8, login="90000002"),
                        sup_env.account(9, login="90000003", sealed="")]
    sup.sync()
    sup.sync()
    report = sup_env.calls[1][1]["workers"]
    assert report["7"]["status"] == "seal_failed" and report["7"]["alive"] is False
    assert report["8"]["status"] == "no_terminal" and "template" in report["8"]["detail"]
    assert report["9"]["status"] == "seal_failed" and sup_env.spawned == []
    assert PASSWORD not in json.dumps(sup_env.calls)
    # The template appears: the next sync copies it and starts account 8.
    sup_env.cfg.template_dir.mkdir()
    (sup_env.cfg.template_dir / "terminal64.exe").write_text("MZ")
    (sup_env.cfg.template_dir / "config").mkdir()
    sup.sync()
    assert [s[0]["id"] for s in sup_env.spawned] == [8]
    assert (sup_env.cfg.terminals_dir / "8" / "terminal64.exe").read_text() == "MZ"
    assert (sup_env.cfg.terminals_dir / "8" / "config").is_dir()
    with pytest.raises(bridge.NoTerminal):
        sup.prepare_terminal("../8")


def test_disconnect_new_credential_and_missing_account_stop_the_worker(sup_env):
    sup = sup_env.make()
    sup_env.accounts = [sup_env.account(7), sup_env.account(8, login="90000002"), sup_env.account(9, login="90000003")]
    sup.sync()
    h7, h8, h9 = (s[3] for s in sup_env.spawned)
    foreign = sup_env.cfg.terminals_dir / "55"                 # a folder this bridge did not make: no marker
    foreign.mkdir()
    sup_env.accounts = [sup_env.account(7, desired="disconnected", sealed=""), sup_env.account(8, login="90000002", rev=2)]
    sup.sync()
    assert (h7.stopped, h8.stopped, h9.stopped) == (1, 1, 1) and h7.killed == 0
    sup_env.clock.t += bridge.STOP_GRACE_S + 1
    sup.sync()
    assert (h7.killed, h8.killed, h9.killed) == (1, 1, 1)       # they did not leave by themselves in time
    sup_env.clock.t += bridge.RESPAWN_MIN_S + 1
    sup.sync()
    assert [s[0]["id"] for s in sup_env.spawned] == [7, 8, 9, 8] and sup_env.spawned[-1][0]["cred_revision"] == 2
    # A disconnected account leaves no terminal folder behind (MetaTrader keeps the login in it) ...
    assert not (sup_env.cfg.terminals_dir / "7").exists() and not (sup_env.cfg.terminals_dir / "9").exists()
    assert (sup_env.cfg.terminals_dir / "8").exists()
    assert foreign.exists()                                    # ... and a folder without the marker is never removed
    assert {p.parent.name for p in sup_env.killed_terminals} >= {"7", "9"}


def test_a_dead_worker_is_restarted_but_not_faster_than_the_backoff(sup_env):
    sup = sup_env.make()
    sup_env.accounts = [sup_env.account(7)]
    sup.sync()
    sup_env.spawned[0][3].is_alive, sup_env.spawned[0][3].code = False, 1
    sup.sync()
    sup.sync()
    assert len(sup_env.spawned) == 1
    sup_env.clock.t += bridge.RESPAWN_MIN_S + 1
    sup.sync()
    assert len(sup_env.spawned) == 2 and (sup_env.cfg.terminals_dir / "7").exists()


def test_401_drops_every_worker_and_credential(sup_env):
    sup = sup_env.make()
    sup_env.accounts = [sup_env.account(7), sup_env.account(8, login="90000002")]
    sup.sync()
    handles = [s[3] for s in sup_env.spawned]
    sup_env.fail = core.Unauthorized("sync")
    with pytest.raises(core.Unauthorized):
        sup.sync()
    assert all(h.killed == 0 for h in handles)                 # the caller decides: run_supervisor drops everything
    sup.drop_everything("401")
    assert all(h.killed == 1 for h in handles) and sup.slots == {} and sup.notes == {}
    assert not (sup_env.cfg.terminals_dir / "7").exists() and not (sup_env.cfg.terminals_dir / "8").exists()
    assert len(sup_env.killed_terminals) >= 2

    # A worker that was itself answered 401 says so with its exit code, and that too stops everything.
    sup2 = sup_env.make()
    sup_env.fail = None
    sup2.sync()
    sup_env.spawned[-1][3].is_alive, sup_env.spawned[-1][3].code = False, bridge.EXIT_UNAUTHORIZED
    with pytest.raises(core.Unauthorized):
        sup2.sync()


def test_a_sync_answer_that_is_not_the_contract_stops_nothing(sup_env):
    sup = sup_env.make()
    sup_env.accounts = [sup_env.account(7)]
    sup.sync()
    sup_env.accounts = None
    with pytest.raises(core.PlatformError):
        sup.sync()
    sup_env.fail = core.ModuleOff("sync")
    with pytest.raises(core.ModuleOff):
        sup.sync()
    handle = sup_env.spawned[0][3]
    assert handle.stopped == 0 and handle.killed == 0 and "7" in sup.slots


# ---------------------------------------------------------------------------------------------------------------------
# the wipe (29 Dec 2026): MetaEditor64.exe of the copy kept two files locked, the marker went with the rest, and from
# then on the folder was nobody's: no later wipe touched it and the next run refused it
# ---------------------------------------------------------------------------------------------------------------------
@pytest.fixture
def in_use(monkeypatch):
    """File names that are "in use": removing one fails, as it does on Windows while a program holds the file.
    A stand-in. What Windows itself does with a locked file is NOT SEEN here."""
    names: set[str] = set()
    real = os.unlink

    def unlink(path, *args, **kw):
        if os.path.basename(os.fspath(path)) in names:
            raise PermissionError(13, "The process cannot access the file because it is being used by another process")
        return real(path, *args, **kw)

    monkeypatch.setattr(os, "unlink", unlink)
    monkeypatch.setattr(os, "remove", unlink)
    return names


def _a_template(cfg) -> None:
    (cfg.template_dir / "config").mkdir(parents=True)
    (cfg.template_dir / "terminal64.exe").write_text("MZ")
    (cfg.template_dir / "MetaEditor64.exe").write_text("MZ editor")
    (cfg.template_dir / "config" / "common.ini").write_text("[Common]")


def _a_started_copy(sup_env, sup, aid: str = "7") -> Path:
    """The account's own copy, with what a started terminal leaves in it: a saved login and the editor's log."""
    sup.prepare_terminal(aid)
    folder = sup_env.cfg.terminals_dir / aid
    (folder / "config" / "accounts.dat").write_text("the login MetaTrader saved")
    (folder / "logs").mkdir()
    (folder / "logs" / "metaeditor.log").write_text("editor log")
    return folder


def _names(folder: Path) -> set[str]:
    return {str(p.relative_to(folder)).replace(os.sep, "/") for p in folder.rglob("*") if p.is_file()}


def test_a_wipe_that_cannot_finish_keeps_the_marker_and_the_next_wipe_finishes_it(sup_env, in_use):
    sup = sup_env.make(is_simulated=False)
    _a_template(sup_env.cfg)
    folder = _a_started_copy(sup_env, sup)
    assert (folder / bridge.MARKER).read_text() == "7"
    in_use.update({"MetaEditor64.exe", "metaeditor.log"})      # what was locked on the box
    sup._wipe("7")
    # everything that could go is gone, the saved login first of all; the marker is still there
    assert _names(folder) == {bridge.MARKER, "MetaEditor64.exe", "logs/metaeditor.log"}
    assert (folder / bridge.MARKER).is_file() and bridge.REMOVING in (folder / bridge.MARKER).read_text()
    stops = len(sup_env.killed_terminals)
    sup._wipe("7")                                              # a later wipe is a real one, not a return at "no marker"
    assert len(sup_env.killed_terminals) == stops + 1 and (folder / bridge.MARKER).is_file()
    assert _names(folder) == {bridge.MARKER, "MetaEditor64.exe", "logs/metaeditor.log"}
    in_use.clear()                                              # the editor has ended
    sup._wipe("7")
    assert not folder.exists()
    assert sup_env.killed_terminals == [folder / "terminal64.exe"] * 3     # asked for by the terminal's own path only


def test_the_sweep_of_a_disconnected_account_tries_again_at_every_sync(sup_env, in_use):
    sup = sup_env.make(is_simulated=False)
    _a_template(sup_env.cfg)
    folder = _a_started_copy(sup_env, sup)
    foreign = sup_env.cfg.terminals_dir / "55"                 # not made by this bridge: no marker
    foreign.mkdir()
    (foreign / "MetaEditor64.exe").write_text("somebody's")
    in_use.add("metaeditor.log")
    sup.sync()                                                  # the platform wants no account: the folder is swept
    sup.sync()
    assert _names(folder) == {bridge.MARKER, "logs/metaeditor.log"}
    in_use.clear()
    sup.sync()
    assert not folder.exists()
    assert _names(foreign) == {"MetaEditor64.exe"}              # and a folder without the marker is never removed


def test_the_folder_itself_still_held_keeps_the_marker(sup_env, monkeypatch):
    """Everything in it could be removed, but the folder could not (a program still stands in it): it stays ours."""
    sup = sup_env.make(is_simulated=False)
    _a_template(sup_env.cfg)
    folder = _a_started_copy(sup_env, sup)
    real, held = os.rmdir, [str(folder)]

    def rmdir(path, *args, **kw):
        if os.fspath(path) in held:
            raise PermissionError(13, "in use")
        return real(path, *args, **kw)

    monkeypatch.setattr(os, "rmdir", rmdir)
    sup._wipe("7")
    assert _names(folder) == {bridge.MARKER} and bridge.REMOVING in (folder / bridge.MARKER).read_text()
    with pytest.raises(bridge.NoTerminal, match="still being removed"):
        sup.prepare_terminal("7")
    held.clear()
    sup._wipe("7")
    assert not folder.exists()


def test_a_half_removed_folder_is_never_started_as_a_terminal(sup_env, in_use):
    sup = sup_env.make(is_simulated=False)
    _a_template(sup_env.cfg)
    folder = _a_started_copy(sup_env, sup)
    # (a) the marker is there, terminal64.exe is not
    in_use.add("MetaEditor64.exe")
    sup._wipe("7")
    assert (folder / bridge.MARKER).is_file() and not (folder / "terminal64.exe").exists()
    with pytest.raises(bridge.NoTerminal, match="still being removed"):
        sup.prepare_terminal("7")
    # ... and the platform is told so; no worker is started on it
    sup_env.accounts = [sup_env.account(7)]
    sup.sync()
    sup.sync()
    report = sup_env.calls[-1][1]["workers"]
    assert report["7"]["status"] == "no_terminal" and "still being removed" in report["7"]["detail"]
    assert sup_env.spawned == [] and PASSWORD not in json.dumps(sup_env.calls)
    # when the file is free the same call finishes the wipe and makes the copy NEW: nothing of the old one is kept
    in_use.clear()
    (folder / "old_login.dat").write_text("left over")
    exe = sup.prepare_terminal("7")
    assert exe == (folder / "terminal64.exe").resolve() and (folder / bridge.MARKER).read_text() == "7"
    assert _names(folder) == {bridge.MARKER, "terminal64.exe", "MetaEditor64.exe", "config/common.ini"}

    # (b) terminal64.exe ITSELF could not be removed: the folder looks like a terminal and is not one
    (folder / "config" / "accounts.dat").write_text("the login MetaTrader saved")
    in_use.add("terminal64.exe")
    sup._wipe("7")
    assert _names(folder) == {bridge.MARKER, "terminal64.exe"}
    with pytest.raises(bridge.NoTerminal, match="still being removed"):
        sup.prepare_terminal("7")
    in_use.clear()
    sup.prepare_terminal("7")
    assert _names(folder) == {bridge.MARKER, "terminal64.exe", "MetaEditor64.exe", "config/common.ini"}

    # a whole folder is used as it is (a service restart must not log every account out and in again)
    (folder / "config" / "accounts.dat").write_text("kept")
    sup.prepare_terminal("7")
    assert (folder / "config" / "accounts.dat").read_text() == "kept"
    # and a folder of ours whose terminal64.exe is simply missing is still NoTerminal, as it was
    (folder / "terminal64.exe").unlink()
    with pytest.raises(bridge.NoTerminal, match="does not exist"):
        sup.prepare_terminal("7")
    assert (folder / "config" / "accounts.dat").read_text() == "kept"


def test_the_wipe_never_follows_a_link_out_of_the_folder(sup_env, tmp_path):
    sup = sup_env.make(is_simulated=False)
    _a_template(sup_env.cfg)
    folder = _a_started_copy(sup_env, sup)
    outside = tmp_path / "MT5_real"
    (outside / "config").mkdir(parents=True)
    (outside / "config" / "accounts.dat").write_text("real money")
    try:
        os.symlink(outside, folder / "link_to_dir", target_is_directory=True)
        os.symlink(outside / "config" / "accounts.dat", folder / "link_to_file")
    except (OSError, NotImplementedError):
        pytest.skip("this machine cannot make a link")
    sup._wipe("7")
    assert not folder.exists()
    assert (outside / "config" / "accounts.dat").read_text() == "real money"
    # a marker that is itself a link is never written through
    folder = _a_started_copy(sup_env, sup, "8")
    target = outside / "not_ours.txt"
    target.write_text("8")
    (folder / bridge.MARKER).unlink()
    os.symlink(target, folder / bridge.MARKER)
    sup._wipe("8")
    assert target.read_text() == "8"


def test_the_stop_ends_three_programs_of_one_terminal_folder_each_by_its_whole_path(tmp_path, caplog):
    base = tmp_path / "accounts"
    exe = base / "7" / "terminal64.exe"
    calls = []

    def run(cmd, **kw):
        calls.append((cmd, kw))

    if os.name != "nt":
        bridge.stop_terminal_process(exe, base, run=run)       # not Windows: nothing is run
        bridge.stop_terminal_process(exe, base)                # ... also as the supervisor calls it, with two arguments
        assert calls == []
    bridge.stop_terminal_process(exe, base, run=run, windows=True)
    ((cmd, kw),) = calls                                        # ONE PowerShell call
    assert cmd[:4] == ["powershell", "-NoProfile", "-NonInteractive", "-Command"] and len(cmd) == 5
    script = cmd[4]
    assert script is bridge.STOP_SCRIPT
    # the three program names, and no other
    assert "Get-Process -Name terminal64,MetaEditor64,metatester64 -ErrorAction SilentlyContinue | " in script
    # never by a name alone: what is ended is what passed a comparison of its WHOLE path, and there is one way out
    variables = ("TT_BRIDGE_KILL_PATH", "TT_BRIDGE_KILL_EDITOR", "TT_BRIDGE_KILL_TESTER")
    for variable in variables:
        assert f"($_.Path -eq $env:{variable})" in script
    assert script.count("-eq") == 3 and script.count("$env:") == 3 and "-like" not in script and "-match" not in script
    assert script.count("Stop-Process") == 1 and script.endswith("} | Stop-Process -Force")
    assert script.index("Get-Process") < script.index("Where-Object { $_.Path -and (") < script.index("Stop-Process")
    # the paths travel in the environment; the script text holds no path at all
    assert "\\" not in script and "/" not in script and ".exe" not in script and str(tmp_path) not in script
    assert "accounts" not in script and ":" not in script.replace("$env:", "")
    folder = exe.resolve().parent
    assert kw["env"]["TT_BRIDGE_KILL_PATH"] == str(folder / "terminal64.exe")
    assert kw["env"]["TT_BRIDGE_KILL_EDITOR"] == str(folder / "MetaEditor64.exe")
    assert kw["env"]["TT_BRIDGE_KILL_TESTER"] == str(folder / "metatester64.exe")
    assert all(Path(kw["env"][v]).parent == folder for v in variables)     # the SAME terminal folder, nothing beside it
    assert {name for _, name in bridge.STOP_BESIDE} == {"MetaEditor64.exe", "metatester64.exe"}
    # a path outside our folder, or a program that is not terminal64.exe, is refused before anything is run
    for other in (tmp_path / "MT5_real" / "terminal64.exe", base / "7" / "MetaEditor64.exe",
                  base / ".." / "MT5_real" / "terminal64.exe", base):
        bridge.stop_terminal_process(other, base, run=run, windows=True)
    assert len(calls) == 1

    def broken(cmd, **kw):
        raise OSError("no powershell")

    with caplog.at_level(logging.WARNING, logger="tt_bridge"):
        bridge.stop_terminal_process(exe, base, run=broken, windows=True)      # best effort: it does not raise
    assert "could not stop the terminal" in caplog.text


def test_the_made_up_broker_cannot_be_mistaken_for_a_real_one():
    fake.reset()
    assert fake.initialize(path="x", login=fake.broker().login, password="any", server="SIMULATED", portable=True)
    info = fake.account_info()
    assert info.company == "SIMULATED BROKER — NOT REAL" and info.server == "SIMULATED" and info.trade_mode == 0
    assert fake.terminal_info().company == "SIMULATED BROKER — NOT REAL" and fake.__version__ == "SIMULATED"
    assert all("SIMULATED" in s.description for s in fake.symbols_get())
    a = [fake.symbol_info_tick(s).bid for s in ("XAUUSD", "ETHUSD")]
    fake.reset()
    fake.initialize(login=fake.broker().login)
    assert a == [fake.symbol_info_tick(s).bid for s in ("XAUUSD", "ETHUSD")]      # seeded: the same walk every time
    fake.advance(1)
    assert a != [fake.symbol_info_tick(s).bid for s in ("XAUUSD", "ETHUSD")]


# ---------------------------------------------------------------------------------------------------------------------
# which terminal answered (29 Dec 2026): the login is one witness, the folder the terminal names is the second
# ---------------------------------------------------------------------------------------------------------------------
def test_a_terminal_in_another_folder_is_never_read_and_never_traded(env, tmp_path):
    """The box also runs MetaTrader installs that are not ours, one of them with real money. If the program that
    answers `initialize` says it runs from any folder but this account's own, the worker disconnects at once."""
    other = tmp_path / "MT5_real"
    other.mkdir()
    fake.broker().terminal_dir_forced = str(other)
    w = env.make()
    w.step()
    assert w.status == "error" and "another terminal answered" in w.detail and w.initialized is False
    assert fake.broker().shutdown_calls >= 1
    results = env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.10))
    assert fake.broker().send_log == [] and all(r["outcome"] != "done" for r in results)
    for st in env.plat.states():                         # and nothing of that terminal is passed on as this account's
        assert not st.get("positions") and not st.get("quotes") and not st.get("account")


def test_a_terminal_that_does_not_name_its_folder_is_refused_too(env):
    fake.broker().terminal_dir_forced = ""
    w = env.make()
    w.step()
    assert w.status == "error" and "cannot tell that it is ours" in w.detail and w.initialized is False
    env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.10))
    assert fake.broker().send_log == []


def test_the_terminal_in_the_accounts_own_folder_is_accepted(env):
    w = env.connected()
    assert w.initialized is True
    assert os.path.normcase(fake.terminal_info().path) == os.path.normcase(str((env.tdir / "7").resolve()))


# --- 5.308: after MetaTrader accepted the start, the account is read with a short wait, and a failure says which ------
class _Account:
    """The made-up broker with an `account_info` that answers nothing for its first reads, or answers as somebody
    else. What a real terminal does in its first second after a login is NOT SEEN here: this is the stand-in for
    the one real run (29 Dec 2026, 20:32 UTC) where `initialize` returned TRUE and the next read did not match."""

    def __init__(self, silent_reads: int = 0, other_login: int | None = None) -> None:
        self.silent_reads, self.other_login, self.reads, self.names = silent_reads, other_login, 0, []

    def __getattr__(self, name: str):
        self.names.append(name)
        return getattr(fake, name)

    def account_info(self):
        self.reads += 1
        info = fake.account_info()
        if self.reads <= self.silent_reads or info is None:
            return None
        return info if self.other_login is None else info._replace(login=self.other_login)


def _sleeper(env):
    slept: list[float] = []

    def sleep(seconds: float) -> None:
        slept.append(seconds)
        env.clock.t += seconds

    return slept, sleep


def test_an_account_that_is_readable_at_once_costs_no_wait(env):
    def never(_seconds):
        raise AssertionError("the normal start must not wait")

    mt5 = _Account()
    w = env.make(mt5=mt5, sleep=never)
    assert w.step() is not None and w.status == "connected" and w.detail == ""
    assert w.account_reads == 1 and w.account_wait_s == 0.0


def test_an_account_that_answers_a_moment_after_the_start_is_waited_for_and_the_wait_is_kept(env):
    slept, sleep = _sleeper(env)
    mt5 = _Account(silent_reads=3)
    w = env.make(mt5=mt5, sleep=sleep)
    assert w.step() is not None and w.status == "connected"
    assert w.account_reads == 4 and slept == [core.ACCOUNT_POLL_S] * 3
    assert w.account_wait_s == pytest.approx(3 * core.ACCOUNT_POLL_S)
    assert fake.broker().shutdown_calls == 0 and len(fake.broker().init_calls) == 1


def test_while_the_account_is_not_this_login_nothing_else_is_read_through_the_terminal(env):
    slept, sleep = _sleeper(env)
    mt5 = _Account(silent_reads=10 ** 9)
    w = env.make(mt5=mt5, sleep=sleep)
    w.step()
    assert set(mt5.names) <= {"initialize", "last_error", "shutdown"}, mt5.names
    assert all("account" not in s for s in env.plat.states())          # and nothing of an account was posted


def test_an_account_that_never_answers_fails_with_its_own_words_after_a_bounded_wait(env):
    slept, sleep = _sleeper(env)
    mt5 = _Account(silent_reads=10 ** 9)
    w = env.make(mt5=mt5, sleep=sleep)
    w.step()
    assert w.status == "error" and not w.initialized
    assert w.detail.startswith("the terminal did not answer as this login: account_info gave no answer")
    assert f"{mt5.reads} reads" in w.detail and "last_error" in w.detail and "(next try in 30 s)" in w.detail
    assert core.ACCOUNT_WAIT_S <= sum(slept) <= core.ACCOUNT_WAIT_S + core.ACCOUNT_POLL_S      # bounded: never a hang
    assert fake.broker().shutdown_calls == 1 and len(fake.broker().init_calls) == 1
    w.step()                                                           # the next cycle waits its back-off out
    assert len(fake.broker().init_calls) == 1


@pytest.mark.parametrize("other,words", [(0, "no account is logged in (login 0)"), (None, "another account")])
def test_a_terminal_on_another_login_after_the_start_says_so_and_names_no_number(env, other, words):
    slept, sleep = _sleeper(env)
    stranger = fake.broker().login + 1 if other is None else other
    mt5 = _Account(other_login=stranger)
    w = env.make(mt5=mt5, sleep=sleep)
    w.step()
    assert w.status == "error" and not w.initialized and fake.broker().shutdown_calls == 1
    assert w.detail.startswith("the terminal did not answer as this login: ") and words in w.detail
    assert "gave no answer" not in w.detail
    assert str(fake.broker().login + 1) not in w.detail and str(fake.broker().login) not in w.detail
    assert sum(slept) >= core.ACCOUNT_WAIT_S                           # it was given the same bounded time


# --- 5.309: the worker never waits in a READ on its STDIN on Windows --------------------------------------------------
# Found on the Windows box, 30 Dec 2026 (blocks W-TT15 to W-TT17): the worker started a thread in `sys.stdin.read()` and
# THEN imported MetaTrader5. On Windows a read pending on the STDIN pipe makes every load of compiled code wait for
# ever, so `import numpy` never returned: a worker alive for 15 minutes, an empty log, MetaTrader never started.
class _NeverRead:
    """A STDIN that fails the test when it is read."""

    def read(self):
        raise AssertionError("STDIN was READ on the Windows branch")

    def readline(self):
        raise AssertionError("STDIN was READ on the Windows branch")

    def fileno(self) -> int:
        return 0


def _watch(**kw):
    import threading
    stop, errors = threading.Event(), []
    th = threading.Thread(target=bridge.watch_supervisor, args=(stop, kw.pop("stdin", _NeverRead())),
                          kwargs={"on_error": errors.append, "poll_s": 0.01, **kw}, daemon=True)
    th.start()
    return stop, errors, th


def test_on_windows_the_worker_asks_about_the_pipe_and_never_reads_it():
    asks = []
    stop, errors, th = _watch(windows=True, peek=lambda: asks.append(1))
    assert not stop.wait(0.2), "an open pipe must not stop the worker"
    assert len(asks) >= 3, "the pipe is asked about again and again"
    stop.set()                                   # the worker ends for another reason: the watcher must end too
    th.join(2)
    assert not th.is_alive() and errors == []


@pytest.mark.parametrize("gone", [BrokenPipeError(), type("WinErr", (OSError,), {"winerror": 109})()])
def test_a_closed_pipe_stops_the_worker_and_is_not_an_error(gone):
    asks = []

    def peek():
        asks.append(1)
        if len(asks) >= 3:
            raise gone

    stop, errors, th = _watch(windows=True, peek=peek)
    assert stop.wait(2), "the supervisor closed the pipe (or died): the worker must stop"
    th.join(2)
    assert errors == [] and len(asks) == 3


def test_a_pipe_that_cannot_be_asked_about_stops_the_worker_and_says_why():
    """A worker that cannot see its supervisor go must not run on: it stops, and the reason reaches its log."""
    def peek():
        raise OSError("the handle is not a pipe")

    stop, errors, th = _watch(windows=True, peek=peek)
    assert stop.wait(2)
    th.join(2)
    assert len(errors) == 1 and "not a pipe" in str(errors[0])


def test_off_windows_the_worker_still_waits_for_its_stdin_to_close():
    r, w = os.pipe()
    with os.fdopen(r) as stdin:
        stop, errors, th = _watch(windows=False, stdin=stdin)
        assert not stop.wait(0.2)
        os.close(w)
        assert stop.wait(2)
        th.join(2)
    assert errors == []


def test_the_worker_process_has_no_blocking_read_of_stdin_left():
    """The words of the fault itself: nothing in `run_worker` may wait in `sys.stdin.read()` any more, and the
    watcher is started through `watch_supervisor`."""
    import inspect
    src = inspect.getsource(bridge.run_worker)
    assert "sys.stdin.read()" not in src
    assert "watch_supervisor" in src


# ── 5.310: the first order on a real MetaTrader was refused by the check itself ─────────────────────────────────────
# 30 Dec 2026, his account, his words with the page's: "NOT EXECUTED · guard ORDER_CHECK · order_check gave no answer:
# (-2, 'Unnamed arguments not allowed')". Read from MetaTrader's own program file (`_core.cp311-win_amd64.pyd` of
# package 5.0.6231): `order_check` and `order_send` take the request EITHER as the one unnamed argument, OR as named
# arguments. Handed a keywords dictionary at all - even an EMPTY one - together with the unnamed request, they answer
# exactly that and check nothing. `Worker._safe` called every read as `fn(*args, **kwargs)`, and for a built-in function
# of that kind Python hands the empty dictionary over. The made-up MetaTrader is written in Python and cannot see the
# difference, which is why every test passed. The stand-in below is a real built-in, so it can.

def _strict_mt5():
    """The made-up MetaTrader with `order_check` and `order_send` as REAL built-in functions that refuse as the
    real package does. Everything else is the made-up one, untouched."""
    import ctypes

    proto = ctypes.PYFUNCTYPE(ctypes.py_object, ctypes.py_object, ctypes.py_object, ctypes.c_void_p)

    class MethodDef(ctypes.Structure):
        _fields_ = [("ml_name", ctypes.c_char_p), ("ml_meth", proto), ("ml_flags", ctypes.c_int), ("ml_doc", ctypes.c_char_p)]

    new = ctypes.pythonapi.PyCFunction_NewEx
    new.restype, new.argtypes = ctypes.py_object, [ctypes.POINTER(MethodDef), ctypes.py_object, ctypes.py_object]

    class Strict:
        def __init__(self):
            self.err, self.keep, self.calls = None, [], []
            for name in ("order_check", "order_send"):
                setattr(self, name, self._builtin(name))

        def _builtin(self, name):
            def impl(_self, args, keywords):                 # `keywords` is None only when NO dictionary was handed over
                self.calls.append((name, len(args), keywords is not None))
                if keywords is not None and len(args) != 0:
                    self.err = (-2, "Unnamed arguments not allowed")
                    return None
                self.err = None
                return getattr(fake, name)(args[0])
            cb = proto(impl)
            md = MethodDef(name.encode(), cb, 0x0001 | 0x0002, None)      # METH_VARARGS | METH_KEYWORDS, as the package
            self.keep += [cb, md]
            return new(ctypes.byref(md), None, None)

        def last_error(self):
            return self.err if self.err is not None else fake.last_error()

        def __getattr__(self, name):
            return getattr(fake, name)

    return Strict()


def test_the_stand_in_refuses_as_the_real_package_does():
    fake.reset(password=PASSWORD)
    m = _strict_mt5()
    assert m.order_check({"action": 1}, **{}) is None and m.last_error() == (-2, "Unnamed arguments not allowed")
    assert m.calls[-1] == ("order_check", 1, True), "an EMPTY keywords dictionary is still a dictionary handed over"


def test_an_order_passes_the_check_of_a_metatrader_that_takes_the_request_unnamed_only(env):
    m = _strict_mt5()
    w = env.connected(mt5=m)
    (res,) = env.run(w, cmd(1, "open", symbol="XAUUSD", side="BUY", volume=0.10))
    assert "Unnamed arguments" not in str(res.get("comment")), res
    assert res["outcome"] == "done" and res.get("guard") is None, res
    assert ("order_check", 1, False) in m.calls and ("order_send", 1, False) in m.calls, m.calls


def test_a_read_by_name_still_gets_its_name(env):
    w = env.connected()
    got = []

    class M:
        def positions_get(self, *a, **k):
            got.append((a, k))
            return ()

    w.mt5 = M()
    w._safe("positions_get", ticket=5)
    w._safe("positions_get")
    assert got == [((), {"ticket": 5}), ((), {})]

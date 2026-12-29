"""The acceptance tool (agents/terminal_bridge/tt_accept.py) against the made-up broker.

What these tests can say: the TOOL is read-only by construction, refuses what it must refuse, leaves an account
flat, and never calls a made-up answer a broker's answer. What a real MetaTrader 5 answers is NOT SEEN here — that
is the tool's own job, on the Windows box, and its report is the only evidence of it.

No network, no Windows, no real sleeping (the clock and the sleep are handed in), and the FastAPI app is not loaded.
"""
from __future__ import annotations

import io
import json
import os
import re
import sys
import time
import types
from pathlib import Path

import pytest

BRIDGE_DIR = Path(__file__).resolve().parents[1] / "agents" / "terminal_bridge"
sys.path.insert(0, str(BRIDGE_DIR))

import fake_mt5 as fake  # noqa: E402
import tt_accept as accept  # noqa: E402
import tt_bridge as bridge  # noqa: E402
import tt_bridge_core as core  # noqa: E402

PASSWORD = "Qv7-accept-horse-PW!"       # made up; the tests look for this exact text where it must never be
HOLDER = "SIMULATED ACCOUNT"             # what the made-up broker calls the account holder
SIM_LAST = "— SIMULATED BROKER — NOT REAL =="
REAL_SERVER = "ICMarketsEU-Demo"         # a server NAME, as the bridge tests use it; no account behind it here


# --- helpers ----------------------------------------------------------------------------------------------------------
class Sim:
    """The tool's stopwatch and its sleep, moved by hand. A "sleep" also moves the made-up broker's clock."""

    def __init__(self, ticks: bool = True) -> None:
        self.t, self.slept, self.ticks = 1000.0, 0.0, ticks

    def clock(self) -> float:
        return self.t

    def wall(self) -> float:
        return fake.broker().now()

    def sleep(self, seconds: float) -> None:
        self.t += seconds
        self.slept += seconds
        if self.ticks:
            fake.advance(seconds)


class Result:
    def __init__(self, code, out, err, work, runs, asked, sim):
        self.code, self.out, self.err, self.work, self.asked, self.sim = code, out, err, work, asked, sim
        self.lines = out.splitlines()
        self.run = runs[-1] if runs else None

    def step(self, n: int) -> str:
        """The verdict word of step R<n>."""
        (line,) = [ln for ln in self.lines if re.match(rf"R{n} [^:]+: ", ln) and " — " in ln]
        return re.match(rf"R{n} [^:]+: (PASS|FAIL|NOT RUN|NOT KNOWN) —", line).group(1)

    def body(self, n: int) -> str:
        """Everything the report says under step R<n>, as one line of text."""
        start = next(i for i, ln in enumerate(self.lines) if re.match(rf"R{n} [^:]+: .* — ", ln))
        end = next(i for i in range(start + 1, len(self.lines)) if not self.lines[i].strip())
        return " ".join(ln.strip() for ln in self.lines[start:end])

    @property
    def reached(self) -> int:
        (line,) = [ln for ln in self.lines if ln.startswith("order_send calls that reached the terminal: ")]
        return int(line.rsplit(" ", 1)[1])


@pytest.fixture(autouse=True)
def _no_real_sleep_and_a_fresh_broker(monkeypatch):
    def boom(_seconds):
        raise AssertionError("a test slept for real: the clock and the sleep are handed in")

    monkeypatch.setattr(time, "sleep", boom)
    monkeypatch.setattr(accept, "BARS_ASKED", 12)              # the made-up broker computes every bar: keep it quick
    monkeypatch.delenv("TT_BRIDGE_FAKE", raising=False)
    fake.reset(password=PASSWORD)
    yield
    core.SECRETS.discard(PASSWORD)


@pytest.fixture
def go(tmp_path, monkeypatch):
    """Run the tool as its command line does, on the made-up broker, and hand back what it printed."""
    runs: list = []

    class Recorded(accept.Acceptance):
        def __init__(self, **kw):
            super().__init__(**kw)
            runs.append(self)

    monkeypatch.setattr(accept, "Acceptance", Recorded)

    def run(*flags, typed="DEMO ORDERS", mt5=fake, work=None, template=None, sim=None, creds=True, server="SIMULATED",
            getpw=None, **kw) -> Result:
        sim = sim or Sim()
        out, err, asked = io.StringIO(), io.StringIO(), []

        def ask(prompt):
            asked.append(prompt)
            return typed(prompt) if callable(typed) else typed

        work = work or tmp_path / "accept"
        argv = ["--server", server, "--work", str(work), "--template", str(template or tmp_path / "mt5_template")]
        if creds:
            argv += ["--simulated", "--sim-login", str(fake.broker().login), "--sim-password", PASSWORD]
        code = accept.main([*argv, *flags], mt5=mt5, ask=ask, getpw=getpw, out=out, err=err, clock=sim.clock,
                           wall=sim.wall, sleep=sim.sleep, box_stop_file=tmp_path / "BOX_GLOBAL_STOP", **kw)
        return Result(code, out.getvalue(), err.getvalue(), work, runs, asked, sim)

    return run


def flat() -> bool:
    book = fake.book()
    return book["positions"] == {} and book["orders"] == {}


def files_under(folder: Path) -> list[Path]:
    return [p for p in folder.rglob("*") if p.is_file()]


def named_like_the_real_package() -> types.ModuleType:
    """The made-up broker under the NAME of the real package and without its SIMULATED marks.

    Only a module that looks like this is called REAL MT5 by the tool. It lets the REAL-mode paths of the tool
    (typed login, template copy, process counts) be driven here; it is still the made-up broker and proves nothing
    about MetaTrader.
    """
    mod = types.ModuleType("MetaTrader5")
    hooks = ("SIM_COMPANY", "SIM_SERVER", "broker", "reset", "advance", "force_next_send", "force_next_check",
             "set_connected", "set_trade_mode", "send_log", "book")
    for name, value in vars(fake).items():
        if not name.startswith("__") and name not in hooks:
            setattr(mod, name, value)
    mod.__version__ = "5.0.45"
    return mod


class Box:
    """A made-up Windows box: which terminal64.exe "runs", for the REAL-mode paths."""

    def __init__(self, mod: types.ModuleType) -> None:
        self.running: set[str] = set()
        self.stopped: list[Path] = []
        inner = mod.initialize

        def initialize(path=None, **kw):
            ok = inner(path, **kw)
            if ok:
                self.running.add(str(Path(path)))
            return ok

        mod.initialize = initialize

    def stop(self, exe, base) -> None:
        self.stopped.append(Path(exe))
        if str(Path(exe)) in self.running:
            self.running.discard(str(Path(exe)))
            fake.broker().initialized = False          # a terminal that is ended stops answering

    def count(self, exe, base) -> int:
        return 1 if str(Path(exe)) in self.running else 0


# --- the whole run on the made-up broker ------------------------------------------------------------------------------
def test_a_full_simulated_orders_run_passes_every_step_and_leaves_the_broker_flat(go):
    r = go("--orders", "--wrong-password")
    assert r.code == 0, r.out
    assert r.lines[0].startswith("== ACCEPT start ") and r.lines[0].endswith(SIM_LAST)
    assert r.lines[-1] == "== ACCEPT done: 7 PASS, 0 FAIL, 1 NOT RUN, 0 NOT KNOWN — SIMULATED BROKER — NOT REAL =="
    assert [r.step(n) for n in range(1, 9)] == ["PASS"] * 6 + ["NOT RUN", "PASS"]
    assert flat()
    # seven requests reached the made-up broker, all of them the test's own symbol and never above 2 x min
    log = fake.send_log()
    assert len(log) == 7 == r.reached
    assert {q.get("symbol") for q in log} <= {"ETHUSD", None} and max(q.get("volume", 0) for q in log) == 0.02
    assert all(q.get("magic", accept.ACCEPT_MAGIC) == accept.ACCEPT_MAGIC for q in log)
    book = fake.book()
    assert len(book["deals"]) == 3 and [o["state"] for o in book["hist_orders"]].count(fake.ORDER_STATE_CANCELED) == 1
    # the only program ever handed to initialize is the copy inside the work folder, every time
    exe = (r.work / "accounts" / "1" / "terminal64.exe").resolve()
    calls = fake.broker().init_calls
    assert len(calls) == 3 and all(Path(c["path"]) == exe and c["portable"] for c in calls)
    assert "initialize calls: 3; every one was for the terminal copy inside the work folder: yes" in r.out
    assert "a random password was refused" in r.body(3) and "login_failed" in r.body(3)
    # the report is what was printed, and it is also in the work folder
    (report,) = list(r.work.glob("accept_report_*.txt"))
    assert report.read_text(encoding="utf-8") == r.out
    assert re.fullmatch(r"accept_report_\d{8}-\d{6}\.txt", report.name)
    assert not (r.work / "accounts" / "1").exists()            # MetaTrader keeps a login in its folder: wiped
    assert r.run.wall.armed is False and not (r.work / "ACCEPT_GLOBAL_STOP").exists()     # the wall is up again
    assert r.run.worker.max_lot == accept.ACCEPT_MAX_LOT == 0.10         # narrower than production, never wider
    assert r.sim.slept > 30                                    # the reconnect waited the Worker's own 30 s, made-up
    bars = next(ln for ln in r.lines if re.match(r"\s+ETHUSD\s+12\s", ln))
    assert bars.split()[1:7] == ["12"] * 6 and "bars on M1 and H1 for 9 symbols" in r.body(4)


def test_every_report_line_is_short_and_plain(go):
    r = go("--orders", "--wrong-password")
    assert max(len(ln) for ln in r.lines) <= 110
    assert set(r.out) - {"—", "\n"} <= {chr(c) for c in range(32, 127)}
    assert "order_send calls that reached the terminal: 7" in r.lines
    # every step is printed in the one form, and nothing is called OK that was not checked
    for n in range(1, 9):
        assert r.step(n) in ("PASS", "FAIL", "NOT RUN", "NOT KNOWN")
    times = re.findall(r"at (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) UTC", r.out)
    assert len(times) == 8


def test_the_made_up_broker_is_never_called_real_mt5(go):
    assert accept.mode_of(fake) == accept.SIM_MODE
    assert accept.mode_of(accept.OrderWall(fake)) == accept.SIM_MODE          # a wrapper earns nothing
    assert accept.mode_of(types.ModuleType("something_else")) == accept.SIM_MODE
    half = named_like_the_real_package()
    assert accept.mode_of(half) == accept.REAL_MODE
    half.SIM_COMPANY = fake.SIM_COMPANY                                       # the name alone is not enough
    assert accept.mode_of(half) == accept.SIM_MODE
    # even when the operator does not say --simulated: the module decides, not the flag
    fake.reset()                                               # a desk run: the made-up broker takes any password
    r = go(creds=False, sim=Sim())
    assert r.code == 0 and "REAL MT5" not in r.out and "REAL MT5" not in r.err
    assert r.lines[0].endswith(SIM_LAST) and r.lines[-1].endswith(SIM_LAST)
    assert "NOTHING BELOW IS A REAL BROKER" in r.out


def test_a_read_only_run_sends_nothing(go, monkeypatch):
    # ... even with the Worker's own account guard taken away: the wall under it does not depend on it
    monkeypatch.setattr(core.Worker, "_account_guard", lambda self: None)
    r = go()
    assert r.code == 0 and fake.broker().send_log == [] and r.reached == 0
    assert r.step(6) == "NOT RUN" and "--orders was not asked" in r.body(6)
    assert r.step(7) == "NOT RUN" and [r.step(n) for n in (1, 2, 3, 4, 5, 8)] == ["PASS"] * 6
    assert r.asked == [] and flat()
    assert "This run: READ ONLY: no order may be sent." in r.out


def test_commands_forced_into_a_read_only_run_never_reach_the_terminal(go, monkeypatch):
    """The last wall. The Worker's guard is gone AND something hands it orders in a run without --orders."""
    monkeypatch.setattr(core.Worker, "_account_guard", lambda self: None)
    seen = {}

    def hostile(self):
        info = fake.account_info()
        fake.broker().positions[5] = {"ticket": 5, "time": 0, "time_msc": 0, "time_update": 0, "time_update_msc": 0,
                                      "type": 0, "magic": 1, "identifier": 5, "reason": 0, "volume": 0.01,
                                      "price_open": 1.0, "sl": 0.0, "tp": 0.0, "swap": 0.0, "symbol": "ETHUSD",
                                      "comment": "", "external_id": ""}
        assert info.trade_mode == 0
        seen["open"], _ = self._send(self._cmd("open", symbol="ETHUSD", side="BUY", volume=0.01))
        seen["close"], _ = self._send(self._cmd("close", ticket=5))
        for request in ({"action": fake.TRADE_ACTION_DEAL, "symbol": "ETHUSD", "volume": 0.01, "type": 0},
                        {"action": fake.TRADE_ACTION_REMOVE, "order": 1}):
            with pytest.raises(accept.OrderBlocked):
                self.worker.mt5.order_send(request)
        with pytest.raises(accept.OrderBlocked):
            self.worker.mt5.order_check({"action": fake.TRADE_ACTION_DEAL})
        self.steps[7].done(accept.NOT_RUN, "replaced by the test")

    monkeypatch.setattr(accept.Acceptance, "r7", hostile)
    r = go()
    assert fake.broker().send_log == [] and r.reached == 0 and 5 in fake.book()["positions"]
    assert seen["open"]["outcome"] != "done" and seen["close"]["outcome"] != "done"
    assert r.run.wall.checks_blocked >= 1 and len(r.run.wall.blocked) >= 3
    assert "order_send calls stopped by this tool's wall: 3" in r.out


def test_the_wall_is_up_again_as_soon_as_the_order_test_is_over(go, monkeypatch):
    seen = {}
    real_r7, real_r4 = accept.Acceptance.r7, accept.Acceptance.r4

    def before(self):
        seen["before"] = self.wall.armed
        real_r4(self)

    def after(self):
        seen["after"] = self.wall.armed
        with pytest.raises(accept.OrderBlocked):
            self.wall.order_send({"action": fake.TRADE_ACTION_DEAL, "symbol": "ETHUSD", "volume": 0.01, "type": 0})
        real_r7(self)

    monkeypatch.setattr(accept.Acceptance, "r4", before)
    monkeypatch.setattr(accept.Acceptance, "r7", after)
    r = go("--orders")
    assert seen == {"before": False, "after": False} and r.step(6) == "PASS" and len(fake.send_log()) == 7
    # the same after a step failed, and after the operator did not type the words
    for nth in range(2):
        fake.force_next_send(retcode=fake.TRADE_RETCODE_REJECT)
    seen.clear()
    assert go("--orders").step(6) == "FAIL" and seen == {"before": False, "after": False}
    seen.clear()
    assert go("--orders", typed="no").step(6) == "NOT RUN" and seen == {"before": False, "after": False}


# --- never a live account ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("mode, word", [(fake.ACCOUNT_TRADE_MODE_REAL, "REAL"), (fake.ACCOUNT_TRADE_MODE_CONTEST, "CONTEST")])
def test_orders_on_an_account_the_broker_does_not_call_demo_are_refused(go, mode, word):
    fake.reset(trade_mode=mode, password=PASSWORD)
    r = go("--orders")
    assert r.code == 0 and fake.broker().send_log == [] and r.reached == 0
    assert r.step(6) == "NOT RUN" and f"the broker says this account is {word}, not DEMO" in r.body(6)
    assert r.asked == []                                       # the words are not even asked for
    assert f">>> {word} <<<" in r.out and r.step(3) == "PASS"  # the login worked; the account is simply not DEMO


@pytest.mark.parametrize("raw", [None, "0", 0.0, False, 7])
def test_a_trade_mode_that_is_not_known_is_not_demo(go, raw):
    assert accept.mode_word(raw) == "NOT KNOWN"
    fake.reset(trade_mode=raw, password=PASSWORD)
    r = go("--orders")
    assert fake.broker().send_log == [] and r.step(6) == "NOT RUN" and r.asked == []
    assert "the broker says this account is NOT KNOWN, not DEMO" in r.body(6) and ">>> NOT KNOWN <<<" in r.out


def test_mode_word_reads_only_the_brokers_whole_number():
    assert [accept.mode_word(v) for v in (0, 1, 2)] == ["DEMO", "CONTEST", "REAL"]
    assert {accept.mode_word(v) for v in (None, True, False, "0", "DEMO", 0.0, 3, -1, object())} == {"NOT KNOWN"}


@pytest.mark.parametrize("login, bot", [(52834417, "v7"), (52901228, "v18")])
def test_the_two_bot_accounts_are_looked_at_and_never_traded(go, login, bot):
    fake.reset(login=login, password=PASSWORD)
    r = go("--orders")
    assert r.code == 0 and fake.broker().send_log == [] and r.asked == []
    assert r.step(6) == "NOT RUN"
    assert f"this account is traded by {bot}; the order test needs a demo account of its own" in r.body(6)
    assert f"Login {login}." in r.out                          # these two are written in the documents: not masked
    assert [r.step(n) for n in (2, 3, 4, 5)] == ["PASS"] * 4   # looking is allowed


@pytest.mark.parametrize("typed", ["", "demo orders", "DEMO ORDER", "yes", "DEMO  ORDERS", "y"])
def test_without_the_typed_words_no_order_is_sent(go, typed):
    r = go("--orders", typed=typed)
    assert r.code == 0 and fake.broker().send_log == [] and r.reached == 0 and flat()
    assert r.step(6) == "NOT RUN" and "did not type the words DEMO ORDERS" in r.body(6)
    assert len(r.asked) == 1 and "DEMO ORDERS" in r.asked[0]


def test_orders_and_live_monitor_are_never_combined(go):
    r = go("--orders", "--live-monitor")
    assert r.code == 2 and "REFUSED" in r.err and r.out == "" and fake.broker().init_calls == []


@pytest.mark.parametrize("mode, word", [(fake.ACCOUNT_TRADE_MODE_REAL, "REAL"), (fake.ACCOUNT_TRADE_MODE_CONTEST, "CONTEST")])
def test_live_monitor_reads_a_live_account_and_the_worker_refuses_the_order(go, mode, word):
    fake.reset(trade_mode=mode, password=PASSWORD)
    r = go("--live-monitor")
    assert r.code == 0 and fake.broker().send_log == [] and r.reached == 0
    assert r.step(7) == "PASS" and "guard LIVE_ACCOUNT" in r.body(7) and f"a {word} account was read" in r.body(7)
    assert "calls this tool's wall had to stop: 0" in r.body(7)     # the WORKER refused; the wall was not needed
    assert r.step(6) == "NOT RUN" and r.step(5) == "PASS" and r.asked == []
    assert "LIVE ACCOUNT, MONITORING ONLY (--live-monitor): no order may be sent" in r.out
    assert r.run.wall.checks_blocked == 0 and r.run.wall.blocked == []


def test_live_monitor_on_a_demo_account_proves_nothing_and_says_so(go):
    r = go("--live-monitor")
    assert r.code == 0 and r.step(7) == "NOT RUN" and "DEMO: the step proves nothing" in r.body(7)
    assert fake.broker().send_log == []


def test_live_monitor_on_an_account_of_unknown_mode_is_not_known(go):
    fake.reset(trade_mode=None, password=PASSWORD)
    r = go("--live-monitor")
    assert r.step(7) == "NOT KNOWN" and "guard TRADE_MODE_UNKNOWN" in r.body(7) and fake.broker().send_log == []


def test_live_monitor_fails_loudly_when_the_worker_does_not_refuse(go, monkeypatch):
    """The Worker's guard is broken on purpose. Nothing reaches the terminal all the same, and the step is a FAIL."""
    fake.reset(trade_mode=fake.ACCOUNT_TRADE_MODE_REAL, password=PASSWORD)
    monkeypatch.setattr(core.Worker, "_account_guard", lambda self: None)
    r = go("--live-monitor")
    assert fake.broker().send_log == [] and r.reached == 0
    assert r.step(7) == "FAIL" and r.code == 1 and r.run.wall.checks_blocked >= 1
    assert "1 FAIL" in r.lines[-1]


# --- the wall itself --------------------------------------------------------------------------------------------------
def _logged_in_wall(tmp_path) -> accept.OrderWall:
    exe = tmp_path / "accounts" / "1" / "terminal64.exe"
    wall = accept.OrderWall(fake)
    wall.expect(exe)
    assert wall.initialize(path=str(exe), login=fake.broker().login, password=PASSWORD, server="S", portable=True)
    return wall


def test_the_wall_lets_no_order_through_until_it_is_armed(tmp_path):
    wall = _logged_in_wall(tmp_path)
    deal = {"action": fake.TRADE_ACTION_DEAL, "symbol": "ETHUSD", "volume": 0.02, "type": fake.ORDER_TYPE_BUY,
            "type_filling": fake.ORDER_FILLING_FOK, "price": fake.symbol_info_tick("ETHUSD").ask}
    for call in (wall.order_send, wall.order_check):
        with pytest.raises(accept.OrderBlocked):
            call(dict(deal))
    assert fake.send_log() == [] and wall.reached == 0 and len(wall.blocked) == 1 and wall.checks_blocked == 1
    assert wall.symbol_info_tick("ETHUSD").bid > 0 and wall.account_info().login == fake.broker().login   # reads pass


def test_an_armed_wall_passes_only_the_tests_own_requests(tmp_path):
    wall = _logged_in_wall(tmp_path)
    login = fake.broker().login
    ask = fake.symbol_info_tick("ETHUSD").ask
    deal = {"action": fake.TRADE_ACTION_DEAL, "symbol": "ETHUSD", "volume": 0.02, "type": fake.ORDER_TYPE_BUY,
            "type_filling": fake.ORDER_FILLING_FOK, "price": ask}
    wall.arm(login=login, symbol="ETHUSD", max_volume=0.02)
    refused = [dict(deal, volume=0.03), dict(deal, volume=True), dict(deal, symbol="XAUUSD"),
               {"action": fake.TRADE_ACTION_REMOVE, "order": 123}, {"action": fake.TRADE_ACTION_SLTP, "position": 77},
               dict(deal, position=77), {"action": fake.TRADE_ACTION_CLOSE_BY}, "not a request"]
    for request in refused:
        with pytest.raises(accept.OrderBlocked):
            wall.order_send(request)
    assert fake.send_log() == []
    answer = wall.order_send(dict(deal))
    assert answer.retcode == fake.TRADE_RETCODE_DONE and wall.reached == 1 == len(fake.send_log())
    with pytest.raises(accept.OrderBlocked, match="second new market order"):
        wall.order_send(dict(deal))                            # one open per run, whatever asks
    # a ticket the run made can be closed; the broker's word is asked again at every single send
    wall.own_tickets.add(answer.order)
    close = dict(deal, position=answer.order, type=fake.ORDER_TYPE_SELL, volume=0.01)
    fake.set_trade_mode(fake.ACCOUNT_TRADE_MODE_REAL)
    with pytest.raises(accept.OrderBlocked, match="does not call this account DEMO"):
        wall.order_send(dict(close))
    fake.set_trade_mode(None)
    with pytest.raises(accept.OrderBlocked):
        wall.order_send(dict(close))
    fake.set_trade_mode(fake.ACCOUNT_TRADE_MODE_DEMO)
    fake.broker().login += 1
    with pytest.raises(accept.OrderBlocked, match="another login"):
        wall.order_send(dict(close))
    fake.broker().login -= 1
    fake.broker().fail_reads.add("account_info")
    with pytest.raises(accept.OrderBlocked, match="cannot be read"):
        wall.order_send(dict(close))
    fake.broker().fail_reads.clear()
    assert wall.reached == 1 and len(fake.send_log()) == 1
    assert wall.order_send(dict(close)).retcode == fake.TRADE_RETCODE_DONE
    wall.disarm()
    with pytest.raises(accept.OrderBlocked):
        wall.order_send(dict(close))
    assert len(fake.send_log()) == 2


def test_the_wall_never_sends_for_a_bot_login_even_when_armed(tmp_path):
    fake.reset(login=52834417, password=PASSWORD)
    wall = _logged_in_wall(tmp_path)
    wall.arm(login=52834417, symbol="ETHUSD", max_volume=0.02)
    with pytest.raises(accept.OrderBlocked, match="traded by a bot"):
        wall.order_send({"action": fake.TRADE_ACTION_DEAL, "symbol": "ETHUSD", "volume": 0.02, "type": 0})
    assert fake.send_log() == []


def test_the_wall_starts_only_this_runs_own_terminal_copy(tmp_path):
    wall = accept.OrderWall(fake)
    ours = tmp_path / "accounts" / "1" / "terminal64.exe"
    with pytest.raises(accept.NotOurTerminal):                 # nothing is ours before the copy exists
        wall.initialize(path=str(ours), login=fake.broker().login, password=PASSWORD)
    wall.expect(ours)
    for other in (tmp_path / "accounts" / "2" / "terminal64.exe", tmp_path / "MT5_real" / "terminal64.exe", None):
        with pytest.raises(accept.NotOurTerminal):
            wall.initialize(path=None if other is None else str(other), login=fake.broker().login, password=PASSWORD)
    assert fake.broker().init_calls == [] and [c["ours"] for c in wall.init_calls] == [False] * 4
    assert wall.initialize(path=str(ours), login=fake.broker().login, password=PASSWORD) is True
    assert len(fake.broker().init_calls) == 1 and "password" not in json.dumps(wall.init_calls)


# --- volumes, the stop file, what is left -----------------------------------------------------------------------------
def test_a_volume_is_never_raised_to_make_the_test_pass(go):
    r = go("--orders", "--symbol", "US100")                    # its minimum is 0.1: 2 x min would be 0.2 lots
    assert r.code == 0 and fake.broker().send_log == [] and r.asked == []
    assert r.step(6) == "NOT RUN" and "above this test's limit of 0.1" in r.body(6)
    assert "never changed to make a step pass" in r.body(6)


def test_a_symbol_the_broker_does_not_know_is_listed_by_name_and_nothing_is_chosen(go, monkeypatch):
    specs = {k: v for k, v in fake._SPECS.items() if k != "US500"}
    specs["US500.cash"] = fake._SPECS["US500"]
    monkeypatch.setattr(fake, "_SPECS", specs)
    r = go("--orders", "--symbol", "US500")
    line = next(ln for ln in r.lines if ln.strip().startswith("US500 "))
    assert "NO" in line and "US500.cash" in line and "names only: nothing was chosen" in line
    assert r.step(4) == "PASS" and "8 of 9 symbols found" in r.body(4)
    assert r.step(6) == "NOT RUN" and "the broker does not know US500" in r.body(6) and fake.broker().send_log == []


def test_the_boxs_own_global_stop_file_stops_the_order_test(go, tmp_path):
    (tmp_path / "BOX_GLOBAL_STOP").write_text("stop")
    r = go("--orders")
    assert r.step(6) == "NOT RUN" and "GLOBAL STOP file is present" in r.body(6)
    assert fake.broker().send_log == [] and r.asked == []


def test_the_workers_stop_check_sees_the_boxs_stop_file_as_well_as_the_tests_own(tmp_path):
    me = types.SimpleNamespace(box_stop_file=str(tmp_path / "BOX_GLOBAL_STOP"))
    own = tmp_path / "ACCEPT_GLOBAL_STOP"
    with pytest.raises(FileNotFoundError):                     # neither is there: clear
        accept.Acceptance._stat(me, own)
    own.write_text("x")
    assert accept.Acceptance._stat(me, own)                    # the test's own file
    own.unlink()
    (tmp_path / "BOX_GLOBAL_STOP").write_text("x")
    assert accept.Acceptance._stat(me, own)                    # the box's file alone engages the Worker's guard too
    me.box_stop_file = str(tmp_path / "BOX_GLOBAL_STOP" / "under_a_file")
    with pytest.raises(OSError) as err:                        # cannot be read: the Worker counts that as present
        accept.Acceptance._stat(me, own)
    assert not isinstance(err.value, FileNotFoundError)


def test_a_closed_market_is_reported_as_closed_not_as_a_broken_terminal(go):
    r = go("--orders", sim=Sim(ticks=False))                   # no quote ever changes: a weekend
    assert r.code == 0 and r.step(4) == "NOT KNOWN" and "no new tick in 20 s (market closed?)" in r.out
    assert "0 FAIL" in r.lines[-1] and "1 NOT KNOWN" in r.lines[-1]
    assert r.step(6) == "NOT RUN" and "no new tick was seen on ETHUSD" in r.body(6) and fake.broker().send_log == []
    assert "NOT KNOWN" in next(ln for ln in r.lines if ln.strip().startswith("ETHUSD "))     # the age, not a number


def _position_by_hand(magic: int) -> int:
    """A position somebody else holds on the account before the run."""
    assert fake.initialize(login=fake.broker().login, password=PASSWORD)
    answer = fake.order_send({"action": fake.TRADE_ACTION_DEAL, "symbol": "ETHUSD", "volume": 0.05, "magic": magic,
                              "type": fake.ORDER_TYPE_BUY, "type_filling": fake.ORDER_FILLING_FOK,
                              "price": fake.symbol_info_tick("ETHUSD").ask, "comment": "by hand"})
    fake.shutdown()
    fake.broker().send_log.clear()
    return answer.order


def test_the_run_never_touches_a_position_it_did_not_open(go):
    other = _position_by_hand(magic=77)
    r = go("--orders")
    assert r.code == 0 and r.step(6) == "PASS", r.out
    book = fake.book()
    assert list(book["positions"]) == [other] and book["positions"][other]["volume"] == 0.05 and book["orders"] == {}
    assert all(other not in (q.get("position"), q.get("order")) for q in fake.send_log())
    assert "left at the broker by this run: nothing" in r.out


def test_what_an_earlier_run_left_behind_stops_the_order_test(go):
    left = _position_by_hand(magic=accept.ACCEPT_MAGIC)
    r = go("--orders")
    assert r.step(6) == "NOT RUN" and f"LEFT FROM AN EARLIER RUN: position {left}" in r.body(6)
    assert fake.broker().send_log == [] and left in fake.book()["positions"] and r.asked == []


# --- a broker that says no in the middle ------------------------------------------------------------------------------
@pytest.mark.parametrize("nth", range(1, 8))
def test_a_rejection_in_the_middle_is_a_fail_and_the_account_is_still_left_flat(go, nth):
    for _ in range(nth - 1):
        fake.force_next_send()                                 # the sends before it go through as usual
    fake.force_next_send(retcode=fake.TRADE_RETCODE_REJECT, comment="Rejected")
    r = go("--orders")
    assert r.code == 1 and r.step(6) == "FAIL" and "1 FAIL" in r.lines[-1], r.out
    assert flat(), fake.book()
    assert "retcode 10006 REJECT" in r.body(6) and "left at the broker by this run: nothing" in r.out
    assert [r.step(n) for n in (1, 2, 3, 4, 5, 8)] == ["PASS"] * 6      # the other steps still ran and still say so


def test_a_lost_answer_is_looked_up_at_the_broker_and_never_sent_twice(go):
    fake.force_next_send(returns_none=True, apply=True)        # the open happened; only its answer was lost
    r = go("--orders")
    assert r.code == 0 and r.step(6) == "PASS", r.out
    assert "found at the broker by its tag" in r.body(6) and flat()
    opens = [q for q in fake.send_log() if q["action"] == fake.TRADE_ACTION_DEAL and not q.get("position")]
    assert len(opens) == 1


def test_a_send_that_never_happened_is_a_fail_after_the_brokers_books_were_read(go):
    fake.force_next_send(returns_none=True, apply=False)       # no answer and nothing at the broker
    r = go("--orders")
    assert r.code == 1 and r.step(6) == "FAIL" and "NOT_FOUND_AT_BROKER" in r.body(6) and flat()
    opens = [q for q in fake.send_log() if q["action"] == fake.TRADE_ACTION_DEAL and not q.get("position")]
    assert len(opens) == 1                                     # UNKNOWN is never sent a second time


def test_a_stop_in_the_middle_still_closes_what_the_run_opened(go):
    fake.force_next_send()
    fake.force_next_send(raises=KeyboardInterrupt())           # Ctrl+C while the second request is at the broker
    r = go("--orders")
    assert r.code == 1 and r.step(6) == "FAIL" and "stopped by the operator" in r.body(6)
    assert flat() and r.lines[-1].endswith(SIM_LAST)
    assert r.step(5) == "NOT RUN" and r.step(8) == "PASS"      # the report still came out, with the secrets search


def test_what_cannot_be_closed_is_named_in_capitals(go):
    for nth in range(1, 9):                                    # "close the rest" (4) is rejected, and so is the clean-up (8)
        if nth in (4, 8):
            fake.force_next_send(retcode=fake.TRADE_RETCODE_MARKET_CLOSED, comment="Market closed")
        else:
            fake.force_next_send()
    r = go("--orders")
    assert r.code == 1 and r.step(6) == "FAIL"
    (pos,) = fake.book()["positions"].values()
    assert f"LEFT AT THE BROKER - CLOSE IT BY HAND IN METATRADER: POSITION {pos['ticket']} ETHUSD 0.01 LOTS" in r.out
    assert "SOMETHING IS LEFT AT THE BROKER" in r.body(6)


# --- secrets ----------------------------------------------------------------------------------------------------------
def test_the_password_and_the_holders_name_are_in_no_file_and_not_in_the_report(go):
    r = go("--orders", "--wrong-password")
    login = str(fake.broker().login)
    assert r.code == 0 and r.step(8) == "PASS" and "password hits: 0" in r.body(8)
    files = files_under(r.work)
    assert {p.suffix for p in files} >= {".txt", ".jsonl", ".log"}
    for p in files:
        data = p.read_bytes()
        for secret in (PASSWORD, HOLDER):
            for enc in ("utf-8", "utf-16-le"):
                assert secret.encode(enc) not in data, (p.name, secret)
    for text in (r.out, r.err):
        assert PASSWORD not in text and HOLDER not in text and login not in text
    assert "Login *****234." in r.out and accept.mask_login(login) == "*****234"
    assert str(r.work) not in r.out and str(r.work.parent) not in r.out and "<work>" in r.out
    assert "balance read: yes" in r.out and "10000" not in r.out and "10,000" not in r.out
    journal = next(p for p in files if p.suffix == ".jsonl").read_text(encoding="utf-8")
    assert '"state":"sending"' in journal and '"state":"result"' in journal
    assert PASSWORD not in repr(vars(r.run)) and r.run._password is None and r.run.worker._password is None
    assert PASSWORD not in core.SECRETS._secrets               # dropped at the end; nothing keeps it


def test_a_password_that_reaches_a_file_is_found_and_fails_the_run(go, monkeypatch):
    real = accept.Acceptance.r4

    def careless(self):
        real(self)
        (self.work / "notes.txt").write_text(f"pw={PASSWORD}", encoding="utf-16-le")

    monkeypatch.setattr(accept.Acceptance, "r4", careless)
    r = go()
    assert r.code == 1 and r.step(8) == "FAIL" and "files holding the password: 1" in r.body(8)
    assert PASSWORD not in r.out


def test_a_password_that_reaches_a_report_line_is_removed_and_counted(go, monkeypatch):
    real = accept.Acceptance.r4

    def careless(self):
        real(self)
        self.steps[4].add(f"a careless line: {PASSWORD}")

    monkeypatch.setattr(accept.Acceptance, "r4", careless)
    r = go()
    assert PASSWORD not in r.out and "a careless line: ***" in r.out
    assert r.code == 1 and r.step(8) == "FAIL" and "before the last filter it appeared 1 times" in r.body(8)
    (report,) = list(r.work.glob("accept_report_*.txt"))
    assert PASSWORD not in report.read_text(encoding="utf-8")


def test_login_masking():
    assert accept.mask_login("90001234") == "*****234" and accept.mask_login(90000001) == "*****001"
    assert accept.mask_login("52834417") == "52834417" and accept.mask_login("52901228") == "52901228"
    assert accept.mask_login("12") == "***" and accept.mask_login("1234") == "*234"


def test_the_last_filter_hides_paths_outside_the_work_folder(tmp_path):
    scrub = accept.Scrub()
    work = tmp_path / "accept"
    scrub.hide_path(work, "<work>")
    scrub.hide("90001234", "*****234")
    text = scrub(f"failed for {work}{os.sep}accounts{os.sep}1 and C:\\Users\\somebody\\secret.txt and "
                 f"'C:\\\\MT5_real\\\\terminal64.exe' and /home/somebody/x.txt for 90001234")
    assert "<work>" in text and "somebody" not in text and "MT5_real" not in text and "90001234" not in text
    assert text.count("(a path outside the work folder)") == 3 and "*****234" in text
    assert scrub("M1/M5 yes/no 12/29 DONE / PLACED") == "M1/M5 yes/no 12/29 DONE / PLACED"


# --- the folders ------------------------------------------------------------------------------------------------------
def _refused(r, needle: str) -> None:
    assert r.code == 2 and "REFUSED" in r.err and needle in r.err and r.out == ""
    assert fake.broker().init_calls == [] and fake.broker().send_log == []


def test_work_and_template_must_be_two_separate_folders(go, tmp_path):
    work = tmp_path / "accept"
    _refused(go(work=work, template=work / "mt5_template"), "--template is inside --work")
    _refused(go(work=tmp_path / "tpl" / "accept", template=tmp_path / "tpl"), "--work is the template folder or inside")
    _refused(go(work=tmp_path / "same", template=tmp_path / "same"), "--work is the template folder or inside")
    assert not work.exists() and not (tmp_path / "tpl").exists()         # refused before anything was made


@pytest.mark.parametrize("name", ["MT5_real", "mt5_real", "Mt5 Real", "MT5-REAL", "x_MT5_REAL_copy"])
def test_the_real_money_install_is_out_of_reach(go, tmp_path, name):
    _refused(go(work=tmp_path / name / "accept"), "--work names the real-money MetaTrader")
    _refused(go(template=tmp_path / name), "--template names the real-money MetaTrader")
    _refused(go(template=tmp_path / name / "sub" / "tpl"), "--template names the real-money MetaTrader")


def test_the_work_folder_must_be_the_tools_own(go, tmp_path):
    used = tmp_path / "used"
    used.mkdir()
    (used / "somebody_elses.txt").write_text("x")
    _refused(go(work=used), "not empty and was not made by this tool")
    install = tmp_path / "SomeTerminal"
    install.mkdir()
    (install / "terminal64.exe").write_text("MZ")
    _refused(go(work=install / "accept"), "inside a MetaTrader folder")
    _refused(go(work=install), "inside a MetaTrader folder")
    with pytest.raises(accept.Refused, match="root of a drive"):
        accept.check_folders(tmp_path / "tpl", Path(tmp_path.anchor))
    # a second run in the tool's own folder is fine: it carries the tool's marker
    assert go().code == 0 and go().code == 0
    assert len(list((tmp_path / "accept").glob("accept_report_*.txt"))) >= 1


def test_a_folder_in_the_account_slot_that_the_tool_did_not_make_is_never_touched(go, tmp_path):
    work = tmp_path / "accept"
    slot = work / "accounts" / "1"
    slot.mkdir(parents=True)
    (work / accept.WORK_MARKER).write_text("x")
    (slot / "keep.txt").write_text("somebody's")
    r = go(work=work)
    assert r.code == 1 and r.step(2) == "FAIL" and "was not made by this tool" in r.body(2)
    assert (slot / "keep.txt").read_text() == "somebody's" and fake.broker().init_calls == []
    assert [r.step(n) for n in (3, 4, 5, 6, 7)] == ["NOT RUN"] * 5


# --- login, reconnect -------------------------------------------------------------------------------------------------
def test_a_refused_login_is_tried_once_and_fails_the_run(go):
    fake.broker().password = "the-broker-has-another-one"
    r = go("--orders")
    assert r.code == 1 and r.step(3) == "FAIL" and "was REFUSED" in r.body(3) and "Authorization failed" in r.body(3)
    assert r.step(2) == "NOT KNOWN" and [r.step(n) for n in (4, 5, 6, 7)] == ["NOT RUN"] * 4
    assert len(fake.broker().init_calls) == 1                  # brokers lock accounts: never a second attempt
    assert fake.broker().send_log == [] and r.step(8) == "PASS" and PASSWORD not in r.out


def test_a_slow_first_start_gets_one_more_try_and_no_more(go):
    fake.broker().fail_initialize = (-10005, "IPC timeout")
    r = go()
    assert r.code == 1 and r.step(2) == "FAIL" and "IPC timeout" in r.body(2)
    assert len(fake.broker().init_calls) == 2 and r.step(3) == "NOT RUN"


def test_a_terminal_that_answers_from_another_folder_is_not_read(go, tmp_path):
    fake.broker().terminal_dir_forced = str(tmp_path / "SomewhereElse")
    r = go("--orders")
    assert r.code == 1 and r.step(2) == "FAIL" and "another terminal answered" in r.body(2)
    assert fake.broker().send_log == [] and "SomewhereElse" not in r.out
    assert [r.step(n) for n in (3, 4, 5, 6, 7)] == ["NOT RUN"] * 5


def test_reconnect_that_never_comes_back_is_a_fail_not_a_hang(go):
    def stop(exe, base):
        fake.broker().fail_initialize = (-10005, "IPC timeout")      # from now on the terminal does not come up

    r = go("--orders", stop_terminal=stop)
    assert r.code == 1 and r.step(5) == "FAIL" and "NOT connected again within 180 s" in r.body(5)
    assert 180 <= r.sim.slept < 300
    assert r.step(6) == "PASS" and flat()                      # the order test ran before it and is not lost
    assert "the Worker ended: yes; it dropped its password reference: yes" in r.body(5)


def test_reconnect_reports_the_status_sequence_and_the_attempts(go):
    r = go()
    body = r.body(5)
    assert r.step(5) == "PASS" and "+0.0 s connected -> " in body and "lost (the terminal does not answer)" in body
    assert "(next try in 30 s)" in body and body.rstrip().count("connected") >= 2
    assert "initialize attempts after the stop: 1" in body and "connected again by itself after 3" in body
    assert "SIMULATED: the made-up terminal was told to stop answering" in body


# --- the REAL-mode paths, on a stand-in (still the made-up broker: it proves the tool, not MetaTrader) -----------------
@pytest.fixture
def real_like(tmp_path):
    mod = named_like_the_real_package()
    box = Box(mod)
    template = tmp_path / "mt5_template"
    (template / "config").mkdir(parents=True)
    (template / "terminal64.exe").write_text("MZ")
    (template / "config" / "servers.dat").write_bytes(
        b"\x00\x01" + "ICMarketsEU-Demo".encode("utf-16-le") + b"\x00\x00" + "ICMarketsEU-MT5-5".encode("utf-16-le")
        + b"\x07" + "OtherBroker-Live".encode("utf-16-le"))
    return mod, box, template


def _typed(login: str, words: str = "DEMO ORDERS"):
    return lambda prompt: login if "login" in prompt else words


def test_real_mode_asks_for_the_login_and_the_password_at_the_keyboard(go, real_like):
    mod, box, template = real_like
    login = str(fake.broker().login)
    asked_pw = []

    def getpw(prompt):
        asked_pw.append(prompt)
        return PASSWORD

    r = go("--orders", "--wrong-password", mt5=mod, creds=False, typed=_typed(login), getpw=getpw, server=REAL_SERVER,
           stop_terminal=box.stop, process_count=box.count)
    assert r.code == 0, r.out
    assert r.lines[0].endswith("— REAL MT5 ==") and r.lines[-1].endswith("— REAL MT5 ==")
    assert "SIMULATED" not in r.lines[0] and "NOTHING BELOW IS A REAL BROKER" not in r.out
    assert len(asked_pw) == 1 and "login" in r.asked[0] and "DEMO ORDERS" in r.asked[1] and len(r.asked) == 2
    assert [r.step(n) for n in range(1, 9)] == ["PASS"] * 6 + ["NOT RUN", "PASS"] and flat()
    # the template was copied by the supervisor's code; its server names are read as APPROXIMATE text only
    assert "template: found (terminal64.exe is there); terminals running from it now: 0" in r.body(2)
    assert "3 files" in r.body(2) and "terminal64.exe processes running from our copy now: 1" in r.body(2)
    assert "APPROXIMATE" in r.body(3) and "ICMarketsEU-Demo, ICMarketsEU-MT5-5" in r.body(3)
    assert "OtherBroker" not in r.out and "NO list of a broker's servers" in r.body(3)
    # the reconnect: our process was there, was ended by its exact path, and came back
    exe = (r.work / "accounts" / "1" / "terminal64.exe").resolve()
    assert box.stopped and set(box.stopped) == {exe}
    assert "before 1, right after the stop 0, at the end 1" in r.body(5)
    assert "no terminal64.exe of ours runs" in r.body(5) and box.running == set()
    assert (template / "terminal64.exe").read_text() == "MZ" and not (r.work / "accounts" / "1").exists()
    for text in (r.out, r.err):
        assert PASSWORD not in text and login not in text and HOLDER not in text
    for p in files_under(r.work):
        assert PASSWORD.encode() not in p.read_bytes()


def test_real_mode_takes_no_login_or_password_from_the_command_line(go, real_like, monkeypatch):
    mod, box, template = real_like
    monkeypatch.setenv("TT_ACCEPT_PASSWORD", PASSWORD)         # nothing reads it
    for flags in (["--sim-login", "90000001"], ["--sim-password", PASSWORD], ["--simulated"]):
        r = go(*flags, mt5=mod, creds=False, server=REAL_SERVER, stop_terminal=box.stop, process_count=box.count)
        assert r.code == 2 and "typed at the keyboard" in r.err and fake.broker().init_calls == []
    options = {a for action in accept.build_parser()._actions for a in action.option_strings}
    assert not {o for o in options if "pass" in o or "login" in o} - {"--sim-login", "--sim-password", "--wrong-password"}
    source = (BRIDGE_DIR / "tt_accept.py").read_text(encoding="utf-8")
    # The environment is touched in three places and none reads a credential: the PC's name (to hide it), and twice
    # the environment handed on to PowerShell with ONE path of our own folder added (the process count, and since
    # 5.307 the request to close our own terminal). A fourth use must be named here before it is written.
    assert "os.environ.get(\"COMPUTERNAME\"" in source and source.count("os.environ") == 3
    assert source.count("{**os.environ, \"TT_BRIDGE_KILL_PATH\": str(real)}") == 1
    assert source.count("{**os.environ, \"TT_ACCEPT_CLOSE_PATH\": str(real)}") == 1


def test_real_mode_refuses_a_template_that_is_running_or_missing(go, real_like, tmp_path):
    mod, box, template = real_like
    box.running.add(str(template / "terminal64.exe"))
    login = str(fake.broker().login)
    r = go(mt5=mod, creds=False, typed=_typed(login), getpw=lambda p: PASSWORD, server=REAL_SERVER,
           stop_terminal=box.stop, process_count=box.count)
    assert r.code == 1 and r.step(2) == "FAIL" and "RUNNING from the template folder" in r.body(2)
    assert fake.broker().init_calls == [] and box.stopped == []       # and the tool did not end it: it is not ours
    r = go(mt5=mod, creds=False, typed=_typed(login), getpw=lambda p: PASSWORD, server=REAL_SERVER,
           template=tmp_path / "no_template_here", stop_terminal=box.stop, process_count=box.count)
    assert r.code == 1 and r.step(2) == "FAIL" and "no template" in r.body(2) and fake.broker().init_calls == []


def test_real_mode_says_not_known_when_the_terminal_was_not_really_ended(go, real_like):
    mod, box, template = real_like
    login = str(fake.broker().login)
    r = go(mt5=mod, creds=False, typed=_typed(login), getpw=lambda p: PASSWORD, server=REAL_SERVER,
           stop_terminal=lambda exe, base: None, process_count=lambda exe, base: None)
    assert r.code == 0 and r.step(5) == "NOT KNOWN" and "it was not ended, so nothing was tested" in r.body(5)
    assert "1 NOT KNOWN" in r.lines[-1] and r.lines[-1].endswith("— REAL MT5 ==")


def test_real_mode_fails_when_our_terminal_still_runs_after_the_disconnect(go, real_like):
    mod, box, template = real_like
    login = str(fake.broker().login)
    r = go(mt5=mod, creds=False, typed=_typed(login), getpw=lambda p: PASSWORD, server=REAL_SERVER,
           stop_terminal=box.stop, process_count=lambda exe, base: 1 if "accounts" in str(exe) else 0)
    assert r.code == 1 and r.step(5) == "FAIL" and "STILL RUNS" in r.body(5)


def test_allow_algorithmic_trading_off_is_explained_and_no_order_is_tried(go):
    fake.broker().trade_allowed = False
    r = go("--orders")
    assert r.code == 1 and r.step(2) == "FAIL" and "10027" in r.body(2)
    assert r.step(6) == "NOT RUN" and "10027" in r.body(6) and fake.broker().send_log == []


# --- 29 Dec 2026: the leftover copy, the refused login that explained nothing, the pasted password -------------------
DAY_LOG = "2026" + "1229" + ".log"       # MetaTrader's journal: one file a day, named by the day, written as UTF-16
OLD_LINE = "AA\t0\t09:00:00.000\tNetwork\tauthorization failed on an earlier day, in the template"


def _utf16(*lines: str, bom: bool = False) -> bytes:
    return (b"\xff\xfe" if bom else b"") + "".join(line + "\r\n" for line in lines).encode("utf-16-le")


def _writes_a_journal(mod: types.ModuleType, lines: list[str]) -> None:
    """The stand-in terminal appends `lines` to its own journal each time it is started (as MetaTrader does)."""
    inner = mod.initialize

    def initialize(path=None, **kw):
        logs = Path(path).parent / "logs"
        logs.mkdir(exist_ok=True)
        with open(logs / DAY_LOG, "ab") as fh:
            fh.write(_utf16(*lines))
        return inner(path, **kw)

    mod.initialize = initialize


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


def _real_run(go, real_like, **kw):
    mod, box, template = real_like
    kw.setdefault("getpw", lambda prompt: PASSWORD)
    return go(mt5=mod, creds=False, typed=_typed(str(fake.broker().login)), server=REAL_SERVER, stop_terminal=box.stop,
              process_count=box.count, **kw)


def test_a_refused_login_puts_metatraders_own_journal_into_r3_without_a_secret(go, real_like):
    mod, box, template = real_like
    login = str(fake.broker().login)
    (template / "logs").mkdir()
    (template / "logs" / DAY_LOG).write_bytes(_utf16(OLD_LINE, bom=True))      # the template was started once before
    scans = [f"SC\t0\t17:34:06.{i:03d}\tNetwork\tscanning access point number {i:02d} failed" for i in range(1, 8)]
    _writes_a_journal(mod, [
        "LF\t0\t17:34:05.101\tTerminal\tMetaTrader 5 x64 build 4755 started for a stand-in",
        *scans,
        f"KP\t0\t17:34:07.210\tNetwork\t'{login}': authorization on {REAL_SERVER} failed (Invalid account)",
        f"QD\t0\t17:34:07.300\tNetwork\t'{login}': a line that must never be, with {PASSWORD} and ticket 900000777, failed",
        "HH\t0\t17:34:07.400\tNetwork\tno connection to the trade server from " + str(template / "terminal64.exe"),
    ])
    fake.broker().password = "the-broker-has-another-one"
    r = _real_run(go, real_like)
    body = r.body(3)
    assert r.code == 1 and r.step(3) == "FAIL" and "was REFUSED" in body and r.lines[-1].endswith("— REAL MT5 ==")
    assert len(fake.broker().init_calls) == 1                  # still one attempt: brokers lock accounts
    # MetaTrader's own words are there ...
    assert "MetaTrader's own journal in the terminal copy" in body and "read before the copy was removed" in body
    assert "11 new line(s) since the copy was made; all of them:" in body
    assert f"authorization on {REAL_SERVER} failed (Invalid account)" in body
    assert "no connection to the trade server" in body
    # ... ALL of them, in the order they were written (5.308: on 29 Dec the tool showed 3 of 13 and the rest was lost)
    assert body.index("started for a stand-in") < body.index("point number 01 failed") < body.index(
        "point number 07 failed") < body.index("Invalid account")
    assert "an earlier day" not in r.out                       # what the template held before the copy is not this run's
    # ... and nothing that must not be: the password, the login, any run of 6 or more digits, a path outside <work>
    assert PASSWORD not in r.out and login not in r.out and "900000777" not in r.out
    assert not re.search(r"\d{6,}", body) and "'*****" in body and "with *** and ticket *****, failed" in body
    assert str(template) not in r.out and "times in these lines are MetaTrader's own" in body
    assert r.step(8) == "PASS" and "before the last filter it appeared 0 times" in r.body(8)
    # it was read BEFORE the copy went: the copy (with the login MetaTrader saved, and this journal) is gone
    assert not (r.work / "accounts" / "1").exists() and "the terminal copy after the run: removed" in r.out
    for path in files_under(r.work):
        data = path.read_bytes()
        assert PASSWORD.encode() not in data and PASSWORD.encode("utf-16-le") not in data, path
    for text in (r.out, r.err):
        assert PASSWORD not in text and login not in text


def test_a_refused_login_with_no_journal_says_not_known_and_no_such_line_plainly(go, real_like, monkeypatch):
    mod, box, template = real_like
    fake.broker().password = "the-broker-has-another-one"
    # (a) the copy has no logs folder at all
    r = _real_run(go, real_like)
    assert r.step(3) == "FAIL" and "MetaTrader's own journal in the terminal copy: NOT KNOWN - there is no logs folder" in r.body(3)
    # (b) a logs folder without a day journal
    (template / "logs").mkdir()
    (template / "logs" / "metaeditor.log").write_bytes(_utf16("authorization failed, says the wrong file", bom=True))
    r = _real_run(go, real_like)
    assert "NOT KNOWN - there is no journal file in its logs folder" in r.body(3) and "the wrong file" not in r.out
    # (c) a journal, but nothing new in it that says why
    (template / "logs" / DAY_LOG).write_bytes(_utf16(OLD_LINE, bom=True))
    r = _real_run(go, real_like)
    assert "0 new line(s) since the copy was made; none" in r.body(3) and "an earlier day" not in r.out
    assert "Why the login was refused is NOT KNOWN from the journal" in r.body(3)
    _writes_a_journal(mod, ["LF\t0\t17:34:05.101\tTerminal\tMetaTrader 5 x64 build 4755 started"])
    r = _real_run(go, real_like)
    # a line that says nothing about the login is shown all the same: what the journal holds is a fact too
    assert "1 new line(s) since the copy was made; all of them:" in r.body(3) and "build 4755 started" in r.body(3)
    # (d) the journal is there and cannot be read: tried again twice, then NOT KNOWN with the kind of the error
    def held(path, base):
        raise PermissionError(13, "in use")

    monkeypatch.setattr(accept, "_journal_new_text", held)
    r = _real_run(go, real_like)
    assert "NOT KNOWN - the journal file could not be read (PermissionError)" in r.body(3)
    assert r.step(3) == "FAIL" and r.step(2) == "NOT KNOWN" and r.code == 1
    # an accepted login reads no journal at all
    monkeypatch.undo()
    fake.reset(password=PASSWORD)
    mod2 = named_like_the_real_package()
    r = _real_run(go, (mod2, Box(mod2), template))
    assert r.step(3) == "PASS" and "journal" not in r.body(3)


def test_after_a_refused_login_the_terminal_is_asked_to_close_before_it_is_ended_and_before_the_journal_is_read(
        go, real_like):
    """MetaTrader writes its journal when it closes. Ended by force it may write nothing (29 Dec 2026: four refusals,
    no reason). So the order is: ask it to close, end it the production way, read the journal, remove the copy."""
    mod, box, template = real_like
    login = str(fake.broker().login)
    order: list[str] = []
    stop = box.stop

    def polite(exe, base):
        order.append("asked")
        assert Path(exe) == Path(base) / "1" / "terminal64.exe"            # our own copy, nothing else
        logs = Path(exe).parent / "logs"
        logs.mkdir(exist_ok=True)
        with open(logs / DAY_LOG, "ab") as fh:                             # the journal reaches the file only now
            fh.write(_utf16(f"KP\t0\t18:51:09.000\tNetwork\t'{login}': authorization on {REAL_SERVER} failed (Invalid account)"))
        return 0

    def stopping(exe, base):
        order.append("ended")
        return stop(exe, base)

    box.stop = stopping
    fake.broker().password = "the-broker-has-another-one"
    r = _real_run(go, real_like, polite_close=polite)
    body = r.body(3)
    assert r.step(3) == "FAIL" and order[0] == "asked" and "ended" in order[1:]
    assert order.count("asked") == 1
    assert "was asked to close before it was ended, so that it writes its journal: it closed by itself" in body
    assert f"authorization on {REAL_SERVER} failed (Invalid account)" in body and login not in r.out
    assert not (r.work / "accounts" / "1").exists()
    # it did not close (a dialog was open), or it cannot be told: said as it is, and the forced end still follows
    for answer, words in ((1, "it did NOT close by itself (a dialog may have been open)"),
                          (None, "whether it closed is NOT KNOWN")):
        order.clear()
        r = _real_run(go, real_like, polite_close=lambda exe, base, a=answer: order.append("asked") or a)
        assert words in r.body(3) and r.step(3) == "FAIL" and "ended" in order
    # a polite close that raises changes nothing else
    def broken(exe, base):
        raise OSError("no powershell")

    r = _real_run(go, real_like, polite_close=broken)
    assert "whether it closed is NOT KNOWN" in r.body(3) and r.step(3) == "FAIL" and r.step(8) == "PASS"
    # an accepted login asks nobody to close
    fake.reset(password=PASSWORD)
    mod2 = named_like_the_real_package()
    order.clear()
    r = _real_run(go, (mod2, Box(mod2), template), polite_close=lambda exe, base: order.append("asked") or 0)
    assert r.step(3) == "PASS" and order == [] and "asked to close" not in r.out


def test_the_polite_close_names_one_program_by_its_whole_path_and_only_inside_our_folder(tmp_path):
    script = accept.POLITE_CLOSE_SCRIPT
    assert "Get-Process -Name terminal64 " in script and "$_.Path -eq $env:TT_ACCEPT_CLOSE_PATH" in script
    assert "CloseMainWindow()" in script and "Stop-Process" not in script and "Kill" not in script
    assert ":\\" not in script and "SignalMesh" not in script and "MT5_" not in script      # no path in the text
    base = tmp_path / "accounts"
    exe = base / "1" / "terminal64.exe"
    exe.parent.mkdir(parents=True)
    exe.write_text("MZ")
    calls: list = []

    def run(argv, env=None, **kw):
        calls.append((argv, env))
        return types.SimpleNamespace(stdout="\n0\n")

    assert accept.close_terminal_politely(exe, base, run=run, windows=False) is None and calls == []    # not Windows
    assert accept.close_terminal_politely(exe, base, run=run, windows=True) == 0
    argv, env = calls[0]
    assert argv[:4] == ["powershell", "-NoProfile", "-NonInteractive", "-Command"] and argv[4] == script
    assert env["TT_ACCEPT_CLOSE_PATH"] == str(exe.resolve())
    outside = tmp_path / "MT5_other" / "terminal64.exe"
    outside.parent.mkdir()
    outside.write_text("MZ")
    assert accept.close_terminal_politely(outside, base, run=run, windows=True) is None and len(calls) == 1
    assert accept.close_terminal_politely(exe, base, windows=True,
                                          run=lambda *a, **k: types.SimpleNamespace(stdout="not a number")) is None


def test_a_refused_login_on_the_made_up_broker_says_there_is_no_journal(go):
    fake.broker().password = "the-broker-has-another-one"
    r = go()
    assert r.step(3) == "FAIL" and "MetaTrader's own journal: SIMULATED - there is no journal" in r.body(3)
    assert go("--wrong-password").code == 1                    # (the same refusal again; the probe changes nothing)
    fake.reset(password=PASSWORD)
    r = go("--wrong-password")                                 # a refused PROBE is not a refused login
    assert r.step(3) == "PASS" and "journal" not in r.body(3)


def test_the_journal_reader_takes_only_what_was_appended_and_only_the_day_files(tmp_path):
    logs = tmp_path / "logs"
    assert accept.journal_sizes(logs) == {} and accept.journal_lines(logs, {})[0] is None
    logs.mkdir()
    assert accept.journal_lines(logs, {}) == (None, 0, "there is no journal file in its logs folder")
    day = logs / DAY_LOG
    day.write_bytes(_utf16(OLD_LINE, bom=True))
    (logs / "metaeditor.log").write_bytes(_utf16("login failed, says the editor"))
    base = accept.journal_sizes(logs)
    assert base == {DAY_LOG: day.stat().st_size}
    assert accept.journal_lines(logs, base) == ([], 0, "")
    with open(day, "ab") as fh:                                # (a file still being written: zeros after the text)
        fh.write(_utf16("one\tServer said: Invalid account", "two\tnothing of interest", "three\tLOGIN refused")
                 + b"\x00" * 64)
    assert accept.journal_lines(logs, base) == (["one\tServer said: Invalid account", "three\tLOGIN refused"], 3, "")
    # a file that is new since the copy is read from its start, without its byte order mark; the day orders the files
    (logs / ("2026" + "1230" + ".log")).write_bytes(_utf16("four\tconnect", bom=True))
    found, new, why = accept.journal_lines(logs, base)
    assert found == ["one\tServer said: Invalid account", "three\tLOGIN refused", "four\tconnect"] and new == 4
    # never more than the last JOURNAL_LINES; a file that is not UTF-16 is still read
    day.write_bytes("".join(f"line {i:02d} failed\n" for i in range(30)).encode("utf-8"))
    found, new, why = accept.journal_lines(logs, {})
    assert len(found) == accept.JOURNAL_LINES == 8 and found[-2] == "line 29 failed" and new == 31


def test_a_copy_that_could_not_be_removed_is_tried_again_and_the_next_run_removes_it(go, real_like, in_use):
    """29 Dec 2026, runs 1 and 2 on the box: MetaEditor64.exe of the copy was still running. The marker went with
    what could be removed, the ten later wipes were no wipes, and the next run refused the folder as not its own."""
    mod, box, template = real_like
    (template / "MetaEditor64.exe").write_text("MZ editor")
    slot_marker = Path("accounts") / "1" / bridge.MARKER

    class EditorEndsLater(Sim):
        """The editor ends by itself during the third pause after a wipe that could not finish."""

        def __init__(self) -> None:
            super().__init__()
            self.pauses, self.stops = 0, []

        def sleep(self, seconds: float) -> None:
            super().sleep(seconds)
            copy = template.parent / "accept" / "accounts" / "1"
            if (copy / bridge.MARKER).is_file() and not (copy / "terminal64.exe").exists():      # a wipe has begun
                self.pauses += 1
                self.stops.append(len(box.stopped))
                if self.pauses == 3:
                    in_use.clear()

    in_use.add("MetaEditor64.exe")
    sim = EditorEndsLater()
    r = _real_run(go, real_like, sim=sim)
    exe = (r.work / "accounts" / "1" / "terminal64.exe").resolve()
    assert sim.pauses == 3 and "the terminal copy after the run: removed" in r.out
    assert not (r.work / "accounts" / "1").exists()
    # every one of the four wipes was a real one, not a return at "no marker": each asked for the stop again
    first = sim.stops[0]
    assert sim.stops == [first, first + 1, first + 2] and len(box.stopped) == first + 3 and set(box.stopped) == {exe}

    # the editor never ends: the copy is NOT removed, the report says so, and the folder is still this tool's own
    in_use.add("MetaEditor64.exe")
    r = _real_run(go, real_like)
    assert "the terminal copy after the run: NOT REMOVED" in r.out
    left = {p.name for p in files_under(r.work / "accounts" / "1")}
    assert left == {bridge.MARKER, "MetaEditor64.exe"}          # the marker is still there; the saved login is not
    # ... so the next run does not refuse it as "not made by this tool": it finishes the wipe and makes a new copy
    in_use.clear()
    r = _real_run(go, real_like)
    assert r.step(2) == "PASS" and "the terminal copy of an earlier run was removed first (production wipe)" in r.body(2)
    assert "was not made by this tool" not in r.out and not (r.work / "accounts" / "1").exists()
    # and while it is still held, the next run fails plainly and touches nothing else
    in_use.add("MetaEditor64.exe")
    _real_run(go, real_like)
    r = _real_run(go, real_like)
    assert r.step(2) == "FAIL" and "could not be removed (files in use?)" in r.body(2)
    assert (r.work / slot_marker).is_file()


def test_a_password_with_a_control_character_is_not_used_and_is_asked_again(go, real_like):
    mod, box, template = real_like
    login = str(fake.broker().login)
    pasted = "Kp4-typed-then" + "\x16" + "-pasted-TAIL"          # what Ctrl+V gives at this prompt: U+0016, not a paste
    seen: list[str] = []

    def getpw(prompt):
        if seen:                                                # while the tool runs, the unused one is a known secret
            assert core.SECRETS.scrub(f"a careless line: {seen[-1]}") == "a careless line: ***"
        seen.append([pasted, PASSWORD][len(seen)])
        return seen[-1]

    r = _real_run(go, real_like, getpw=getpw)
    assert r.code == 0 and seen == [pasted, PASSWORD]
    assert r.step(3) == "PASS" and len(fake.broker().init_calls) == 2      # the login and the reconnect: no refused try
    (said,) = [ln for ln in r.err.splitlines() if "control character" in ln]
    assert "was NOT used" in said and "Ctrl+V does not paste into this prompt" in said
    assert "type the password, or paste it with the right mouse button" in said and said.endswith("(2 of 3).")
    assert not re.search(r"\d", said.replace("(2 of 3)", ""))    # no length, no position, no character code
    for text in (r.out, r.err):
        for part in (pasted, "Kp4-typed-then", "-pasted-TAIL", "\x16", PASSWORD, login):
            assert part not in text
    for path in files_under(r.work):
        data = path.read_bytes()
        assert b"Kp4-typed-then" not in data and b"-pasted-TAIL" not in data and PASSWORD.encode() not in data, path
    assert core.SECRETS.scrub(pasted) == pasted                 # forgotten when the run is over, as the real one is


def test_three_passwords_with_a_control_character_refuse_the_run_and_start_nothing(go, real_like):
    mod, box, template = real_like
    typed = ["\x16", "Zq8-almost" + "\x7f", "\tZq8-tabbed-in"]
    seen: list[str] = []

    def getpw(prompt):
        seen.append(typed[len(seen)])
        return seen[-1]

    r = _real_run(go, real_like, getpw=getpw)
    assert r.code == 2 and seen == typed and r.out == ""
    assert "REFUSED - the password held a control character 3 times" in r.err and "right mouse button" in r.err
    assert "Nothing was started and nothing was sent." in r.err and r.err.count("It is asked again") == 2
    assert fake.broker().init_calls == [] and box.stopped == [] and not r.work.exists()
    for part in ("Zq8-almost", "Zq8-tabbed-in", "\x16", "\x7f", "\t"):
        assert part not in r.err
    assert all(core.SECRETS.scrub(t) == t for t in typed)
    # a password that is only odd is not a control character: it is used as it was typed
    assert accept.has_control_character("\x16") and accept.has_control_character("a\x00b")
    assert accept.has_control_character("a\x1fb") and accept.has_control_character("ab\x7f")
    assert not accept.has_control_character("pä ss-wörd €~!\u00a0") and not accept.has_control_character("")
    # Ctrl+C or a closed input at the second prompt: refused, and the unused one is forgotten
    def gone(prompt):
        if seen[-1] == "Zq8-first" + "\x16":
            raise EOFError
        seen.append("Zq8-first" + "\x16")
        return seen[-1]

    r = _real_run(go, real_like, getpw=gone)
    assert r.code == 2 and "no login or password was typed" in r.err and "Zq8-first" not in r.err
    assert core.SECRETS.scrub("Zq8-first" + "\x16") == "Zq8-first" + "\x16"


# --- small parts ------------------------------------------------------------------------------------------------------
def test_process_count_is_not_known_off_windows_and_only_looks_inside_our_folder(tmp_path):
    base = tmp_path / "accounts"
    exe = base / "1" / "terminal64.exe"
    calls = []

    class Done:
        stdout = "2\n"

    def run(cmd, **kw):
        calls.append((cmd, kw))
        return Done()

    if os.name != "nt":
        assert accept.terminal_process_count(exe, base, run=run) is None       # NOT KNOWN, never 0
        assert calls == []
    assert accept.terminal_process_count(exe, base, run=run, windows=True) == 2
    (cmd, kw), = calls
    script = cmd[-1]
    assert "$_.Path -eq $env:TT_BRIDGE_KILL_PATH" in script and "Stop-Process" not in script     # it only looks
    assert kw["env"]["TT_BRIDGE_KILL_PATH"] == str(exe.resolve())              # the WHOLE path of our own copy
    # a terminal outside our folder is not even asked about; an answer that is not a number is NOT KNOWN
    assert accept.terminal_process_count(tmp_path / "MT5_real" / "terminal64.exe", base, run=run, windows=True) is None
    assert len(calls) == 1
    Done.stdout = "Get-Process : access denied"
    assert accept.terminal_process_count(exe, base, run=run, windows=True) is None

    def broken(cmd, **kw):
        raise OSError("no powershell")

    assert accept.terminal_process_count(exe, base, run=broken, windows=True) is None


def test_server_names_from_the_config_folder_are_only_those_that_begin_like_the_typed_one(tmp_path):
    cfg = tmp_path / "config"
    assert accept.readable_server_names(cfg, REAL_SERVER) is None
    cfg.mkdir()
    (cfg / "servers.dat").write_bytes("ICMarketsEU-Demo|ICMarketsEU-MT5-5|Secret-Name-9".encode("utf-16-le"))
    (cfg / "accounts.dat").write_bytes(b"\x00\x05ICMarketsEU-Demo02\x00John-Smith-1 holder")
    assert accept.readable_server_names(cfg, REAL_SERVER) == ["ICMarketsEU-Demo", "ICMarketsEU-Demo02", "ICMarketsEU-MT5-5"]
    assert accept.readable_server_names(cfg, "X-1") is None


def test_the_tool_holds_no_account_number_but_the_two_bots_and_no_machine_name():
    for path in (BRIDGE_DIR / "tt_accept.py", Path(__file__)):
        source = path.read_text(encoding="utf-8")
        numbers = set(re.findall(r"(?<!\d)\d{7,10}(?!\d)", source))
        assert {n for n in numbers if not n.startswith("9") and n not in ("5305999", "5306000", "1800000000")} \
            <= {"52834417", "52901228"}, path.name
        assert not re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", source), path.name      # no address
    assert accept.BOT_LOGINS == {"52834417": "v7", "52901228": "v18"}
    assert accept.ACCEPT_MAX_LOT == 0.10 and accept.TYPED_WORDS == "DEMO ORDERS"
    assert bridge.DEFAULTS["max_lot"] >= accept.ACCEPT_MAX_LOT         # the run is never wider than production


# --- 5.308: the terminal started, and then did not answer as the login (the real run of 29 Dec 2026, 20:32 UTC) -------
START_LINES = ("LF\t0\t20:32:20.101\tTerminal\tMetaTrader 5 x64 build 5430 started for a stand-in",
               "DG\t0\t20:32:20.200\tTerminal\tWindows Server 2025 build 26100 on a stand-in",
               "MM\t0\t20:32:28.000\tNetwork\tterminal synchronized with a stand-in")


def test_a_terminal_that_starts_and_does_not_answer_as_the_login_puts_the_whole_journal_into_r2(go, real_like):
    mod, box, template = real_like
    login = str(fake.broker().login)
    mod.account_info = lambda: None                            # MetaTrader said yes to the start; the account is silent
    _writes_a_journal(mod, [
        *START_LINES,
        f"KP\t0\t20:32:27.210\tNetwork\t'{login}': authorized on {REAL_SERVER} through Access Point EU 3 (ping: 12.05 ms)",
        f"QD\t0\t20:32:27.300\tNetwork\t'{login}': a line that must never be, with {PASSWORD} and ticket 900000777",
    ])
    asked: list = []
    r = _real_run(go, real_like, polite_close=lambda exe, base: asked.append(Path(exe)) or 0)
    body = r.body(2)
    assert r.code == 1 and r.step(2) == "FAIL" and r.step(3) == "NOT RUN" and r.lines[-1].endswith("— REAL MT5 ==")
    # which of the two it was is SAID: no answer (not "another login"), how often it was asked, MetaTrader's own error
    assert "the last returned TRUE" in body and "account_info gave no answer in" in body and "last_error" in body
    assert "another account" not in body
    assert len(fake.broker().init_calls) == 1                  # one start; the wait is a wait, not a second login
    assert r.sim.slept >= core.ACCOUNT_WAIT_S                  # ... with the sleep that was handed in (never time.sleep)
    # MetaTrader's own journal of this run is under R2, WHOLE: also the lines that hold none of the old filter's words
    assert asked == [r.work / "accounts" / "1" / "terminal64.exe"]
    assert "was asked to close before it was ended, so that it writes its journal: it closed by itself" in body
    assert "5 new line(s) since the copy was made; all of them:" in body
    assert body.index("build 5430 started") < body.index("terminal synchronized") < body.index("authorized on")
    assert "Why the terminal did not answer is" not in body    # (that sentence is for an EMPTY journal only)
    # nothing that must not be printed
    assert PASSWORD not in r.out and login not in r.out and "900000777" not in r.out and not re.search(r"\d{6,}", body)
    assert "with *** and ticket *****" in body and str(template) not in r.out
    assert r.step(8) == "PASS" and not (r.work / "accounts" / "1").exists()


def test_a_long_journal_shows_its_last_forty_lines_and_says_how_many_it_left_out(go, real_like):
    mod, box, template = real_like
    mod.account_info = lambda: None
    _writes_a_journal(mod, [f"AA\t0\t20:32:{i:02d}.000\tNetwork\tline number {i:02d} of a stand-in" for i in range(50)])
    r = _real_run(go, real_like)
    body = r.body(2)
    assert accept.JOURNAL_ALL_LINES == 40
    assert "50 new line(s) since the copy was made; the last 40 of them (the first 10 are not shown):" in body
    assert "line number 09 of" not in body and body.index("line number 10 of") < body.index("line number 49 of")


def test_an_empty_journal_after_a_start_that_did_not_answer_says_not_known(go, real_like):
    mod, box, template = real_like
    mod.account_info = lambda: None
    (template / "logs").mkdir()
    (template / "logs" / DAY_LOG).write_bytes(_utf16(OLD_LINE, bom=True))
    r = _real_run(go, real_like)
    assert r.step(2) == "FAIL" and "0 new line(s) since the copy was made; none" in r.body(2)
    assert "Why the terminal did not answer is NOT KNOWN from the journal" in r.body(2) and "an earlier day" not in r.out


def test_a_terminal_that_answers_as_another_account_says_so_and_prints_no_number(go, real_like):
    mod, box, template = real_like
    login, inner = str(fake.broker().login), mod.account_info
    mod.account_info = lambda: inner()._replace(login=fake.broker().login + 1)
    r = _real_run(go, real_like)
    body = r.body(2)
    assert r.step(2) == "FAIL" and "the terminal answers as another account" in body and "gave no answer" not in body
    assert login not in r.out and str(int(login) + 1) not in r.out and r.step(3) == "NOT RUN"


def test_an_account_that_answers_late_passes_and_r2_says_how_late(go, real_like):
    mod, box, template = real_like
    inner, seen = mod.account_info, {"reads": 0}

    def late():
        seen["reads"] += 1
        return None if seen["reads"] <= 4 else inner()

    mod.account_info = late
    asked: list = []
    r = _real_run(go, real_like, polite_close=lambda exe, base: asked.append(exe) or 0)
    assert r.step(2) == "PASS" and r.step(3) == "PASS" and asked == [] and "journal" not in r.body(2)
    assert "the account answered as this login at read 5" in r.body(2) and f"{4 * core.ACCOUNT_POLL_S:.1f} s after" in r.body(2)
    # and a start that needed no wait says that too
    fake.reset(password=PASSWORD)
    mod2 = named_like_the_real_package()
    r = _real_run(go, (mod2, Box(mod2), template))
    assert r.step(2) == "PASS" and "the account answered as this login at read 1 (no wait)" in r.body(2)

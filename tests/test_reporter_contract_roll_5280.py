"""5.280 / reporter 1.13.0 - a dated contract that dies is followed forward, on proof, by the reporter itself.

Shyam, 2026-12-15: "this new name come everytime in mt5 vix, oil, dxy this should system auto solve ...
manually monitor make mistake." The two real cases of that week are replayed here against a faked terminal:
DXY_Z6 stayed listed with its last quote frozen on Friday while DXY_H7 traded (four days of Friday's bars
pushed, every log line clean), and VIX_Z6 was dropped by the terminal ("symbol_select failed", 0 bars).

What must hold: two witnesses (last tick AND newest 1m bar) compared between two contracts; a closed market
is never a roll; the same answer twice before anything moves; forward only; no proof = the old behaviour.
"""
import importlib.util
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPORTER_PATH = ROOT / "agents" / "mt5_reporter" / "mt5_reporter.py"
COMPARE_PATH = ROOT / "agents" / "mt5_reporter" / "mt5_compare.py"

FRI = 1_797_026_340          # a Friday 21:59 on the server clock (only differences matter)
TUE = FRI + 4 * 86400


class _Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class _Terminal:
    """A faked terminal: name -> {"tick": t, "bar": t}; a name not in `world` is refused by symbol_select."""

    def __init__(self, world, can_list=True):
        self.world, self.can_list, self.selected = dict(world), can_list, []

    def module(self):
        m = types.ModuleType("MetaTrader5")
        for name, val in (("TIMEFRAME_M1", 1), ("TIMEFRAME_M5", 5), ("TIMEFRAME_M15", 15), ("TIMEFRAME_M30", 30),
                          ("TIMEFRAME_H1", 60), ("TIMEFRAME_H4", 240), ("TIMEFRAME_D1", 1440)):
            setattr(m, name, val)
        m.last_error = lambda: (0, "ok")

        def symbols_get(group=None):
            if not self.can_list:
                return None
            prefix = (group or "").rstrip("*")
            return [_Obj(name=n) for n in self.world if n.startswith(prefix)]

        def symbol_select(name, on=True):
            self.selected.append(name)
            return name in self.world

        def symbol_info(name):
            return _Obj(name=name) if name in self.world else None

        def symbol_info_tick(name):
            t = self.world.get(name, {}).get("tick")
            return _Obj(time=t) if t else None

        def copy_rates_from_pos(name, tf, start, count):
            b = self.world.get(name, {}).get("bar")
            return [{"time": b}] if b else None

        m.symbols_get, m.symbol_select, m.symbol_info = symbols_get, symbol_select, symbol_info
        m.symbol_info_tick, m.copy_rates_from_pos = symbol_info_tick, copy_rates_from_pos
        return m


def _stub_requests():
    m = types.ModuleType("requests")

    class RequestException(Exception):
        pass

    class Session:
        def __init__(self):
            self.headers = {}

    m.RequestException, m.Session = RequestException, Session
    return m


def _load(monkeypatch, tmp_path, terminal, symbols="XAUUSD,DXY_Z6,VIX_Z6,NVDA.NAS-24", auto="1"):
    monkeypatch.setenv("BB_CANDLE_SYMBOLS", symbols)
    monkeypatch.setenv("BB_PUSH_CANDLES", "1")
    monkeypatch.setenv("BB_CANDLE_TFS", "1m,1h")
    monkeypatch.setenv("BB_ROLL_AUTO", auto)
    monkeypatch.setenv("BB_ROLL_LOG", str(tmp_path / "contract_rolls.log"))
    for name in ("BB_ROLL_LAG_S", "BB_BROKER_UTC_OFFSET", "BB_BROKER_TZ", "BB_BROKER_TZ_SHIFT_H"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setitem(sys.modules, "MetaTrader5", terminal.module())
    if "requests" not in sys.modules:
        monkeypatch.setitem(sys.modules, "requests", _stub_requests())
    spec = importlib.util.spec_from_file_location("mt5_reporter_roll_under_test", REPORTER_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    pushed = []
    monkeypatch.setattr(mod, "_push_rates", lambda symbol, tf, const, count, source="": pushed.append((symbol, tf)) or 0)
    mod.pushed = pushed
    return mod


@pytest.fixture
def rep(monkeypatch, tmp_path):
    return _load(monkeypatch, tmp_path, _Terminal({}))


# ── the name ──────────────────────────────────────────────────────────────────────────────────
def test_a_dated_name_is_read_and_ordered_and_anything_else_is_left_alone(rep):
    assert rep.contract_key("DXY_H7", 2026) == ("DXY", 2027, 2)
    assert rep.contract_key("VIX_Z6", 2026) == ("VIX", 2026, 11)
    assert rep.contract_key("VIX_F7", 2026)[1:] > rep.contract_key("VIX_Z6", 2026)[1:]
    assert rep.contract_key("UST10Y_U26", 2026) == ("UST10Y", 2026, 8)
    assert rep.contract_key("DXY_H0", 2029) == ("DXY", 2030, 2)          # one digit: the nearest such year
    for plain in ("XAUUSD", "XTIUSD", "US30", "NVDA.NAS-24", "BTCUSD", "DXY", ""):
        assert rep.contract_key(plain, 2026) is None


def test_the_platform_door_already_strips_every_contract_of_a_chain():
    from app.routers.webhooks import canonical_symbol
    assert canonical_symbol("DXY_Z6") == canonical_symbol("DXY_H7") == canonical_symbol("DXY_M7") == "DXY"
    assert canonical_symbol("VIX_Z6") == canonical_symbol("VIX_F7") == canonical_symbol("VIX_G7") == "VIX"


# ── the pure choice ───────────────────────────────────────────────────────────────────────────
def test_dxy_of_11_december_the_frozen_contract_is_left_for_the_one_that_trades(rep):
    status, name, why = rep.choose_contract(
        "DXY_Z6", ["DXY_Z6", "DXY_H7"], {"DXY_Z6": FRI, "DXY_H7": TUE}, {"DXY_Z6": FRI - 40, "DXY_H7": TUE - 30},
        now_year=2026)
    assert (status, name) == (rep.LIVE, "DXY_H7") and "DXY_Z6 is behind DXY_H7" in why


def test_vix_of_14_december_a_refused_name_is_left_only_for_a_contract_that_gives_a_price(rep):
    assert rep.choose_contract("VIX_Z6", ["VIX_F7"], {"VIX_F7": TUE}, {"VIX_F7": TUE - 20},
                               now_year=2026)[:2] == (rep.LIVE, "VIX_F7")
    # refused, and the next one silent: no answer, never a guess
    assert rep.choose_contract("VIX_Z6", ["VIX_F7"], {"VIX_F7": 0}, {"VIX_F7": 0},
                               now_year=2026)[:2] == (rep.UNDECIDED, None)
    assert rep.choose_contract("VIX_Z6", ["VIX_F7"], {"VIX_F7": TUE}, {"VIX_F7": 0},
                               now_year=2026)[:2] == (rep.UNDECIDED, None)


def test_two_contracts_that_both_trade_or_both_sleep_are_never_a_roll(rep):
    both = ["DXY_H7", "DXY_M7"]
    # both ticking now
    assert rep.choose_contract("DXY_H7", both, {"DXY_H7": TUE, "DXY_M7": TUE - 3},
                               {"DXY_H7": TUE - 10, "DXY_M7": TUE - 10}, now_year=2026)[:2] == (rep.LIVE, "DXY_H7")
    # weekend: both stopped at the same close
    assert rep.choose_contract("DXY_H7", both, {"DXY_H7": FRI, "DXY_M7": FRI - 1},
                               {"DXY_H7": FRI - 59, "DXY_M7": FRI - 59}, now_year=2026)[:2] == (rep.LIVE, "DXY_H7")
    # the back month quieter than the front for half an hour: still below the hour
    assert rep.choose_contract("DXY_H7", both, {"DXY_H7": TUE - 1800, "DXY_M7": TUE},
                               {"DXY_H7": TUE - 1800, "DXY_M7": TUE}, now_year=2026)[:2] == (rep.LIVE, "DXY_H7")
    # the front fresher than the back
    assert rep.choose_contract("DXY_H7", both, {"DXY_H7": TUE, "DXY_M7": TUE - 9000},
                               {"DXY_H7": TUE, "DXY_M7": TUE - 9000}, now_year=2026)[:2] == (rep.LIVE, "DXY_H7")


def test_one_witness_alone_decides_nothing(rep):
    both = ["DXY_H7", "DXY_M7"]
    # ticks say dead, the 1m bars say alive
    assert rep.choose_contract("DXY_H7", both, {"DXY_H7": FRI, "DXY_M7": TUE},
                               {"DXY_H7": TUE - 30, "DXY_M7": TUE - 30}, now_year=2026)[:2] == (rep.UNDECIDED, None)
    # bars say dead, ticks say alive
    assert rep.choose_contract("DXY_H7", both, {"DXY_H7": TUE, "DXY_M7": TUE},
                               {"DXY_H7": FRI, "DXY_M7": TUE - 30}, now_year=2026)[:2] == (rep.UNDECIDED, None)


def test_nothing_to_compare_with_means_the_configured_name_stands_and_says_assumed(rep):
    assert rep.choose_contract("DXY_H7", ["DXY_H7"], {"DXY_H7": TUE}, {"DXY_H7": TUE},
                               now_year=2026)[:2] == (rep.ASSUMED, "DXY_H7")
    assert rep.choose_contract("DXY_H7", [], {}, {}, now_year=2026)[:2] == (rep.ASSUMED, "DXY_H7")
    # a later contract is listed but does not quote yet
    assert rep.choose_contract("DXY_H7", ["DXY_H7", "DXY_M7"], {"DXY_H7": FRI, "DXY_M7": 0},
                               {"DXY_H7": FRI, "DXY_M7": 0}, now_year=2026)[:2] == (rep.ASSUMED, "DXY_H7")
    # an EARLIER contract that still ticks is never a destination
    assert rep.choose_contract("DXY_H7", ["DXY_H7", "DXY_Z6"], {"DXY_H7": FRI, "DXY_Z6": TUE},
                               {"DXY_H7": FRI, "DXY_Z6": TUE}, now_year=2026)[:2] == (rep.ASSUMED, "DXY_H7")
    assert rep.choose_contract("XAUUSD", ["XAUUSD"], {}, {}, now_year=2026)[:2] == (rep.LIVE, "XAUUSD")


def test_a_setting_several_months_old_walks_the_chain_to_the_one_that_trades(rep):
    # Z6 refused, F7 still listed but frozen, G7 trades, H7 trades too: the EARLIEST live one
    listed = ["VIX_F7", "VIX_G7", "VIX_H7"]
    ticks = {"VIX_F7": FRI, "VIX_G7": TUE, "VIX_H7": TUE - 2}
    bars = {"VIX_F7": FRI - 30, "VIX_G7": TUE - 30, "VIX_H7": TUE - 30}
    assert rep.choose_contract("VIX_Z6", listed, ticks, bars, now_year=2026)[:2] == (rep.LIVE, "VIX_G7")
    # a contract with no tick and no bar at all, beside one that has both, is dead
    assert rep.choose_contract("VIX_F7", ["VIX_F7", "VIX_G7"], {"VIX_F7": 0, "VIX_G7": TUE},
                               {"VIX_F7": 0, "VIX_G7": TUE}, now_year=2026)[:2] == (rep.LIVE, "VIX_G7")


# ── the cycle: twice in a row, held at start, forward only ────────────────────────────────────
WEEK = {"XAUUSD": {"tick": TUE, "bar": TUE}, "NVDA.NAS-24": {"tick": TUE, "bar": TUE},
        "DXY_Z6": {"tick": FRI, "bar": FRI - 40}, "DXY_H7": {"tick": TUE, "bar": TUE - 30},
        "VIX_F7": {"tick": TUE, "bar": TUE - 20}}          # VIX_Z6 is not in the terminal at all


def test_the_week_of_15_december_replayed_the_reporter_ends_on_h7_and_f7_without_a_hand(monkeypatch, tmp_path):
    term = _Terminal(WEEK)
    rep = _load(monkeypatch, tmp_path, term)
    rep.report_candles("mt5:1")
    # first cycle: the plain symbols are pushed, the dated ones are HELD (one answer is not two)
    assert {s for s, _tf in rep.pushed} == {"XAUUSD", "NVDA.NAS-24"}
    assert rep.live_contract("DXY_Z6") is None and rep.live_contract("VIX_Z6") is None
    rep.pushed.clear()
    rep.report_candles("mt5:1")
    assert {s for s, _tf in rep.pushed} == {"XAUUSD", "NVDA.NAS-24", "DXY_H7", "VIX_F7"}
    assert ("DXY_Z6", "1m") not in rep.pushed and ("VIX_Z6", "1m") not in rep.pushed
    rolls = (tmp_path / "contract_rolls.log").read_text().splitlines()
    assert len(rolls) == 2 and "\tDXY_Z6\tDXY_Z6\tDXY_H7\t" in rolls[0] and "\tVIX_Z6\tVIX_Z6\tVIX_F7\t" in rolls[1]
    # the setting itself is untouched, and a third cycle writes no third line
    assert rep.CANDLE_SYMBOLS == ["XAUUSD", "DXY_Z6", "VIX_Z6", "NVDA.NAS-24"]
    rep.report_candles("mt5:1")
    assert len((tmp_path / "contract_rolls.log").read_text().splitlines()) == 2


def test_a_live_contract_is_confirmed_as_itself_and_rolls_later_when_it_dies(monkeypatch, tmp_path):
    world = {"DXY_H7": {"tick": TUE, "bar": TUE - 30}, "DXY_M7": {"tick": TUE - 2, "bar": TUE - 30}}
    term = _Terminal(world)
    rep = _load(monkeypatch, tmp_path, term, symbols="DXY_H7")
    rep.report_candles("s"); rep.report_candles("s")
    assert rep.live_contract("DXY_H7") == "DXY_H7" and not (tmp_path / "contract_rolls.log").exists()
    # March: H7 freezes, M7 goes on. One cycle is not enough, two are.
    term.world["DXY_M7"] = {"tick": TUE + 7200, "bar": TUE + 7200 - 30}
    rep.report_candles("s")
    assert rep.live_contract("DXY_H7") == "DXY_H7"
    rep.pushed.clear()
    rep.report_candles("s")
    assert rep.live_contract("DXY_H7") == "DXY_M7" and {s for s, _ in rep.pushed} == {"DXY_M7"}
    line = (tmp_path / "contract_rolls.log").read_text().splitlines()
    assert len(line) == 1 and "\tDXY_H7\tDXY_H7\tDXY_M7\t" in line[0]
    # the terminal stops listing for a while (ASSUMED the configured name, three times): never back
    term.can_list = False
    term.world.pop("DXY_M7")
    for _ in range(4):
        rep.report_candles("s")
    assert rep.live_contract("DXY_H7") == "DXY_M7"


def test_an_interrupted_answer_starts_the_count_again(monkeypatch, tmp_path):
    term = _Terminal(dict(WEEK))
    rep = _load(monkeypatch, tmp_path, term, symbols="DXY_Z6")
    rep.report_candles("s")                                   # LIVE H7, once
    term.world["DXY_H7"] = {"tick": TUE, "bar": FRI - 40}     # the witnesses disagree for a cycle
    rep.report_candles("s")
    assert rep.live_contract("DXY_Z6") is None
    term.world["DXY_H7"] = {"tick": TUE, "bar": TUE - 30}
    rep.report_candles("s")
    assert rep.live_contract("DXY_Z6") is None                # once again is still once
    rep.report_candles("s")
    assert rep.live_contract("DXY_Z6") == "DXY_H7"


def test_with_no_proof_either_way_the_configured_name_is_pushed_again_as_before(monkeypatch, tmp_path):
    # VIX_Z6 refused and VIX_F7 listed without a price: undecided on every cycle
    term = _Terminal({"VIX_F7": {"tick": 0, "bar": 0}})
    rep = _load(monkeypatch, tmp_path, term, symbols="VIX_Z6")
    for _ in range(rep.ROLL_START_HOLD - 1):
        rep.report_candles("s")
    assert rep.pushed == []                                    # held while it may still be decided
    rep.report_candles("s")
    assert {s for s, _ in rep.pushed} == {"VIX_Z6"}            # then exactly the old behaviour
    assert not (tmp_path / "contract_rolls.log").exists()
    # alone in its chain: ASSUMED three times, then pushed as itself
    term2 = _Terminal({"DXY_H7": {"tick": TUE, "bar": TUE}})
    rep2 = _load(monkeypatch, tmp_path, term2, symbols="DXY_H7")
    rep2.report_candles("s"); rep2.report_candles("s")
    assert rep2.pushed == []
    rep2.report_candles("s")
    assert {s for s, _ in rep2.pushed} == {"DXY_H7"}


def test_the_log_speaks_when_the_answer_changes_not_every_minute(monkeypatch, tmp_path, caplog):
    world = {"DXY_H7": {"tick": TUE, "bar": TUE - 30}, "DXY_M7": {"tick": TUE - 2, "bar": TUE - 30}}
    term = _Terminal(world)
    rep = _load(monkeypatch, tmp_path, term, symbols="DXY_H7")
    with caplog.at_level("INFO", logger="mt5_reporter"):
        for i in range(40):
            term.world["DXY_H7"] = {"tick": TUE + 60 * i, "bar": TUE + 60 * i - 30}
            term.world["DXY_M7"] = {"tick": TUE + 60 * i - (i % 7), "bar": TUE + 60 * i - 30}
            rep.report_candles("s")
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("contract DXY")]
    assert 2 <= len(lines) <= 4, lines                         # held, confirmed; not forty
    assert "tick " in lines[0] and "1m bar " in lines[0]       # the witnesses are printed with the answer


def test_a_terminal_that_raises_never_stops_the_cycle(monkeypatch, tmp_path):
    term = _Terminal(dict(WEEK))
    rep = _load(monkeypatch, tmp_path, term, symbols="XAUUSD,DXY_Z6")

    def boom(name, on=True):
        raise RuntimeError("IPC timeout")

    monkeypatch.setattr(rep.mt5, "symbol_select", boom)
    rep.report_candles("s")
    assert {s for s, _ in rep.pushed} == {"XAUUSD"} and rep.live_contract("DXY_Z6") is None


def test_the_off_switch_restores_1_12_1_exactly(monkeypatch, tmp_path):
    term = _Terminal(dict(WEEK))
    rep = _load(monkeypatch, tmp_path, term, auto="0")
    rep.report_candles("s")
    assert {s for s, _ in rep.pushed} == {"XAUUSD", "DXY_Z6", "VIX_Z6", "NVDA.NAS-24"}
    assert term.selected == []                                 # the chain is not even asked


def test_without_a_listing_the_next_names_are_asked_one_by_one(monkeypatch, tmp_path):
    term = _Terminal(dict(WEEK), can_list=False)
    rep = _load(monkeypatch, tmp_path, term, symbols="DXY_Z6,VIX_Z6")
    listed, ticks, bars = rep.contract_witnesses("DXY_Z6")
    assert listed == ["DXY_Z6", "DXY_H7"] and ticks["DXY_H7"] == TUE and bars["DXY_Z6"] == FRI - 40
    assert rep.contract_witnesses("VIX_Z6")[0] == ["VIX_F7"]


def test_only_the_next_three_contracts_are_put_into_market_watch(monkeypatch, tmp_path):
    world = {f"VIX_{c}7": {"tick": TUE, "bar": TUE} for c in "FGHJKMNQ"}
    world["VIX_Z6"] = {"tick": TUE, "bar": TUE}
    term = _Terminal(world)
    rep = _load(monkeypatch, tmp_path, term, symbols="VIX_Z6")
    rep.contract_witnesses("VIX_Z6")
    assert term.selected == ["VIX_Z6", "VIX_F7", "VIX_G7", "VIX_H7"]


# ── the one-shot tools ────────────────────────────────────────────────────────────────────────
def test_backfill_and_the_comparison_take_the_proven_contract_or_the_configured_one(monkeypatch, tmp_path):
    term = _Terminal(dict(WEEK))
    rep = _load(monkeypatch, tmp_path, term)
    assert rep.live_symbols_now(wait_s=0) == ["XAUUSD", "DXY_H7", "VIX_F7", "NVDA.NAS-24"]
    assert rep.live_symbols_now(["DXY_H7", "EURUSD"], wait_s=0) == ["DXY_H7", "EURUSD"]
    term.world["VIX_F7"] = {"tick": 0, "bar": 0}               # undecided: the configured name, not a guess
    assert rep.live_symbols_now(["VIX_Z6"], wait_s=0) == ["VIX_Z6"]
    src = COMPARE_PATH.read_text(encoding="utf-8")
    assert 'COMPARE_VERSION = "1.1.3"' in src and "live_symbols_now" in src


def test_reads_only_the_reporter_still_sends_no_order_and_the_version_moved(rep):
    src = REPORTER_PATH.read_text(encoding="utf-8")
    assert rep.REPORTER_VERSION == "1.13.0"
    for word in ("order_send", "order_check", "positions_close", "TRADE_ACTION"):
        assert word not in src

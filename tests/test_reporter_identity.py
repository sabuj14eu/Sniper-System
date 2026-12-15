"""mt5_reporter 1.7.0 — the VPS heartbeat names what is running.

Platform 5.06 settled INC-0003 and found the live reporter was 1.1.0 with an
empty git_commit, so git_production_match sat UNKNOWN by construction. These
tests pin the identity fields and the one rule behind them: an absent commit
is reported as "" (UNKNOWN on the board), never guessed.
"""
import hashlib
import importlib.util
import logging
import sys
import types
from pathlib import Path

import pytest

REPORTER_PATH = (Path(__file__).resolve().parents[1] / "agents"
                 / "mt5_reporter" / "mt5_reporter.py")


class _Term:
    connected = True


def _stub_requests():
    m = types.ModuleType("requests")

    class RequestException(Exception):
        pass

    class Session:
        def __init__(self):
            self.headers = {}

        def post(self, *a, **k):                     # pragma: no cover
            raise RequestException("no network in tests")
    m.RequestException = RequestException
    m.Session = Session
    return m


def _stub_mt5(term):
    m = types.ModuleType("MetaTrader5")
    m.terminal_info = lambda: term
    m.version = lambda: (5, 4500, "01 Jan 2026")
    m.symbol_info_tick = lambda sym: None
    for name, val in (("TIMEFRAME_M1", 1), ("TIMEFRAME_M5", 5),
                      ("TIMEFRAME_M15", 15), ("TIMEFRAME_M30", 30),
                      ("TIMEFRAME_H1", 60), ("TIMEFRAME_H4", 240),
                      ("TIMEFRAME_D1", 1440)):
        setattr(m, name, val)
    m.last_error = lambda: (0, "ok")
    return m


def _load(monkeypatch, term):
    monkeypatch.delenv("BB_GIT_COMMIT", raising=False)
    monkeypatch.setitem(sys.modules, "MetaTrader5", _stub_mt5(term))
    if "requests" not in sys.modules:
        monkeypatch.setitem(sys.modules, "requests", _stub_requests())
    spec = importlib.util.spec_from_file_location("_bb_reporter_identity", REPORTER_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def reporter(monkeypatch):
    mod = _load(monkeypatch, _Term())
    yield mod
    sys.modules.pop("_bb_reporter_identity", None)


def test_absent_commit_is_empty_never_guessed(reporter, tmp_path):
    assert reporter.deployed_commit(str(tmp_path)) == ""


def test_sidecar_is_read_and_trimmed(reporter, tmp_path):
    (tmp_path / "DEPLOYED_COMMIT").write_text("4403854abcdef  v5.06 pulled 2026-09-02\n")
    assert reporter.deployed_commit(str(tmp_path)) == "4403854abcdef"
    (tmp_path / "DEPLOYED_COMMIT").write_text("   \n")
    assert reporter.deployed_commit(str(tmp_path)) == ""


def test_env_commit_wins_over_sidecar(reporter, tmp_path, monkeypatch):
    (tmp_path / "DEPLOYED_COMMIT").write_text("sidecar000000")
    monkeypatch.setenv("BB_GIT_COMMIT", " envcommit123 ")
    assert reporter.deployed_commit(str(tmp_path)) == "envcommit123"


def test_file_hash_is_the_running_file(reporter):
    expected = hashlib.sha256(REPORTER_PATH.read_bytes()).hexdigest()
    assert reporter.self_sha256() == expected
    assert reporter.self_sha256("/nonexistent/path.py") == ""


def test_vps_heartbeat_carries_identity(reporter, monkeypatch):
    sent = {}
    monkeypatch.setattr(reporter, "post", lambda path, payload: sent.update({path: payload}) or (True, 1.0, {}))
    reporter.report_vps(12.3)
    p = sent["/api/v1/heartbeat/vps"]
    assert p["service_version"] == p["ea_version"] == f"reporter-{reporter.REPORTER_VERSION}"
    assert reporter.REPORTER_VERSION == "1.13.0"         # v5.280: a dated contract is followed forward on proof; v5.214: a tick must advance; v5.213: the New York calendar; v5.200: the backfill log names the platform's stored count
    assert "git_commit" in p and p["git_commit"] == reporter.deployed_commit()
    assert len(p["file_sha256"]) == 64
    assert p["mt5_running"] is True and p["internet_ok"] is True


def test_detached_terminal_reports_false_and_says_why(monkeypatch, caplog):
    mod = _load(monkeypatch, None)
    try:
        sent = {}
        monkeypatch.setattr(mod, "post", lambda path, payload: sent.update({path: payload}) or (True, 1.0, {}))
        with caplog.at_level(logging.WARNING, logger="mt5_reporter"):
            mod.report_vps(5.0)
        p = sent["/api/v1/heartbeat/vps"]
        assert p["mt5_running"] is False and p["internet_ok"] is False
        assert any("terminal_info() is None" in r.getMessage() for r in caplog.records)
    finally:
        sys.modules.pop("_bb_reporter_identity", None)


def test_account_heartbeat_carries_server_and_specs(reporter, monkeypatch):
    """v5.98 / reporter 1.9.0 — the broker's own symbol specification rides
    on the account heartbeat, read from the terminal, never typed."""
    sent = {}
    monkeypatch.setattr(reporter, "post", lambda path, payload: sent.update({path: payload}) or (True, 1.0, {}))
    monkeypatch.setattr(reporter.mt5, "account_info",
                        lambda: types.SimpleNamespace(balance=1000.0, equity=1000.0, margin_free=900.0, profit=0.0,
                                                      server="ICMarketsEU-Demo"), raising=False)
    specs = {"XAGUSD": types.SimpleNamespace(trade_contract_size=1000.0, volume_min=0.01, volume_step=0.01,
                                             digits=3, currency_profit="USD"),
             "USTEC": types.SimpleNamespace(trade_contract_size=1.0, volume_min=0.1, volume_step=0.1,
                                            digits=1, currency_profit="USD")}
    monkeypatch.setattr(reporter.mt5, "symbol_info", lambda s: specs.get(s), raising=False)
    monkeypatch.setattr(reporter, "CANDLE_SYMBOLS", ["XAGUSD", "USTEC", "NOSUCH"])
    assert reporter.report_account("52834417") is True
    p = sent["/api/v1/heartbeat/account"]
    assert p["server"] == "ICMarketsEU-Demo" and p["balance"] == 1000.0
    assert [x["symbol"] for x in p["specs"]] == ["XAGUSD", "USTEC"]          # NOSUCH is skipped, not invented
    assert p["specs"][0] == {"symbol": "XAGUSD", "contract_size": 1000.0, "volume_min": 0.01, "volume_step": 0.01,
                             "digits": 3, "quote_ccy": "USD"}

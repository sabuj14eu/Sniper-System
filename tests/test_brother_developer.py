"""Brother Developer Agent — Phase 1 scaffold proofs: the ledger is
tamper-evident, the manifest is reproducible, memory records are
structured, verdicts never invent PASS, and the package is sealed off
from the trading code (no `app` import, no network client)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "tools" / "brother_developer"


def test_ledger_is_hash_chained_and_tamper_evident(tmp_path):
    from tools.brother_developer.ledger import Ledger

    lg = Ledger(tmp_path / "l.jsonl")
    lg.append("diagnosis", {"bug": "x"}); lg.append("patch", {"hash": "abc"})
    assert lg.verify()["ok"] and lg.verify()["rows"] == 2
    rows = (tmp_path / "l.jsonl").read_text().splitlines()
    r = json.loads(rows[0]); r["payload"]["bug"] = "y"
    (tmp_path / "l.jsonl").write_text(json.dumps(r) + "\n" + rows[1] + "\n")
    assert lg.verify() == {"ok": False, "broken_at": 1, "rows": 2}


def test_manifest_names_every_repo_and_fingerprints_the_environment():
    from tools.brother_developer.manifest import REPOS, build

    m = build(ROOT.parent, task="t")
    assert set(m["repos"]) == set(REPOS) and m["run_id"].startswith("BD-")
    assert m["repos"]["Sniper-System"]["state"] in ("OK", "NOT_A_CHECKOUT")
    assert len(m["config_fingerprint"]) == 16 and m["patch_hash"] is None


def test_memory_records_are_structured_and_seeded():
    from tools.brother_developer.memory import Memory, validate

    mem = Memory(PKG / "memory")
    assert len(mem.bugs()) >= 3 and len(mem.adrs()) == 10
    for b in mem.bugs():
        assert validate(b) == [], b["id"]
    assert any("session_state" in f for b in mem.touching("mgmt.py") for f in b["files"])
    assert validate({"id": "x"})


def test_verdicts_never_invent_pass():
    from tools.brother_developer.test_engine import classify

    assert classify(1, "ModuleNotFoundError: No module named 'fastapi'")["verdict"] == "NOT RUNNABLE"
    assert classify(None, "")["verdict"] == "UNKNOWN"
    assert classify(0, "12 passed in 1s")["verdict"] == "PASS"
    assert classify(1, "1 failed, 11 passed")["verdict"] == "FAIL"
    assert classify(0, "")["verdict"] == "UNKNOWN"


def test_repo_map_classifies_risk_and_finds_callers():
    from tools.brother_developer.repo_map import callers_of, risk_class, scan_repo

    assert risk_class("core/sl_engine.py") == "P0" and risk_class("docs/x.py") == "P4"
    m = scan_repo(ROOT / "app" / "services")
    assert m["files"] > 50 and "P1" in m["by_risk"]
    assert any("mgmt.py" in c for c in callers_of(ROOT / "app", "ny_state"))


def test_replay_compare_reports_behavior_change_not_improvement():
    from tools.brother_developer.replay import compare

    assert compare({"sl": 1}, {"sl": 1})["verdict"] == "UNCHANGED"
    assert compare({"sl": 1}, {"sl": 2})["verdict"] == "CHANGED"
    assert compare({}, {"sl": 2})["verdict"] == "UNKNOWN"


def test_the_agent_is_sealed_off_from_trading_code():
    for py in PKG.glob("*.py"):
        src = py.read_text()
        assert "from app" not in src and "import app" not in src, py.name
        for net in ("httpx", "requests", "MetaTrader5", "socket"):
            assert f"import {net}" not in src, (py.name, net)

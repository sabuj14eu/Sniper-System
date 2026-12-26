"""The ported detectors against the SignalMesh Terminal's OWN code, on seeded synthetic bars.
Skipped when the Terminal source is not on this machine (it is read-only reference material, never part of the harness).
The Terminal package's __init__ is NOT executed: its study modules are loaded under a stub package, no bytecode is written."""
import importlib
import os
import sys
import types

import numpy as np
import pytest

SRC = os.environ.get("P1_TERMINAL_SRC", "/tmp/claude-0/s/127639601762/scratchpad/terminal_src/adapter/signalmesh_terminal")
pytestmark = pytest.mark.skipif(not os.path.isdir(SRC), reason="Terminal source not present")


def _terminal():
    sys.dont_write_bytecode = True
    name = "signalmesh_terminal"
    if name not in sys.modules or not hasattr(sys.modules[name], "_p1_stub"):
        pkg = types.ModuleType(name)
        pkg.__path__ = [SRC]
        pkg._p1_stub = True
        sys.modules[name] = pkg
    return {m: importlib.import_module(f"{name}.{m}") for m in ("zigzag", "fibplan", "swingsetups", "studies", "smc")}


def _bars(seed, n=4000, vol=0.004):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, vol, n)))
    o = np.concatenate(([100.0], c[:-1])) * (1 + rng.normal(0, vol / 10, n))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, vol / 2, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, vol / 2, n)))
    return o, h, l, c


def _dicts(o, h, l, c):
    return [{"t": 1_600_000_000 + 900 * i, "o": float(o[i]), "h": float(h[i]), "l": float(l[i]), "c": float(c[i])} for i in range(len(c))]


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("zz", [2.0, 1.5, 2.5, 3.0])
def test_zigzag_matches_terminal(seed, zz, monkeypatch):
    from p1.detectors import zigzag_plans
    T = _terminal()
    o, h, l, c = _bars(seed)
    b = _dicts(o, h, l, c)
    monkeypatch.setattr(T["zigzag"], "ZZ_ATR", zz)
    piv, live, log = T["zigzag"].walk(b, with_log=True)
    ref = T["zigzag"].plans(b, log)
    mine = zigzag_plans(o, h, l, c, zz)
    assert [(p["kind"], p["i"], p["ci"], p["label"]) for p in log] == [("H" if p["kind"] else "L", p["i"], p["ci"], p["label"] if len(p["label"]) == 2 else ("H" if p["kind"] else "L")) for p in mine["log"]]
    assert len(log) > 30
    at = {x["t"]: i for i, x in enumerate(b)}
    assert len(ref) == len(mine["plans"])
    for r, m in zip(ref, mine["plans"]):
        assert at[r["made_bar"]] == m["j"]
        assert (r["side"] == "LONG") == (m["dir"] == 1)
        for k_ref, k_m in (("zone_low", "zone_low"), ("zone_high", "zone_high"), ("sl", "sl"), ("tp1", "tp1"), ("tp2", "tp2")):
            assert r[k_ref] == pytest.approx(m[k_m], rel=1e-12)
        assert r["skip"] == m["skip"] and r["recordable"] == m["recordable"] and r["lag_bars"] == m["lag"]
        # the harness's LIMIT is the zone's NEAR edge
        assert m["entry"] == pytest.approx(r["zone_high"] if m["dir"] == 1 else r["zone_low"], rel=1e-12)
    if live:
        assert mine["live"]["to_i"] == live["to_i"] and mine["live"]["status"].startswith("UNCONFIRMED")


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("L", [5, 3, 8])
def test_fib_plan_matches_terminal(seed, L, monkeypatch):
    from p1.detectors import fib_plans
    T = _terminal()
    o, h, l, c = _bars(seed)
    b = _dicts(o, h, l, c)
    monkeypatch.setattr(T["fibplan"], "FIB_L", L)
    ref = T["fibplan"].plans(b, 900)
    mine = fib_plans(o, h, l, c, L)["plans"]
    at = {x["t"]: i for i, x in enumerate(b)}
    assert len(ref) == len(mine) and len(ref) > 20
    for r, m in zip(ref, mine):
        assert at[r["made_bar"]] == m["j"]
        assert (r["side"] == "LONG") == (m["dir"] == 1)
        for k in ("entry", "sl", "tp1", "tp2"):
            assert r[k] == pytest.approx(m[k], rel=1e-12)
        assert r["passed"] == m["passed"] and r["settled"] == m["settled"] and r["recordable"] == m["recordable"]
        assert r["horizon_bars"] == m["horizon"] and r["word"].endswith("STOP") and m["etype"] == "STOP"


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_swing_setups_match_terminal(seed):
    from p1.detectors import swing_setups
    T = _terminal()
    o, h, l, c = _bars(seed)
    b = _dicts(o, h, l, c)
    ref_all = T["swingsetups"].setups(b, 900)
    ref = [s for s in ref_all if not s["skip"]]
    res = swing_setups(o, h, l, c)
    mine = res["plans"]
    at = {x["t"]: i for i, x in enumerate(b)}
    assert len(ref) == len(mine) and len(ref) > 20
    assert sum(1 for s in ref_all if s["skip"]) == res["skipped_risk"]
    for r, m in zip(ref, mine):
        assert at[r["made_bar"]] == m["j"]
        assert (r["side"] == "LONG") == (m["dir"] == 1)
        for k in ("entry", "sl", "tp1", "tp2"):
            assert r[k] == pytest.approx(m[k], rel=1e-12)
        assert r["pattern"] == m["pattern"] and r["swing"] == m["swing"] and r["with_structure"] == m["with_structure"]
        assert r["recordable"] == m["recordable"] and r["tp2_rule"] == m["tp2_rule"] and r["horizon_bars"] == m["horizon"]

"""Wolfe (plan 5.5) and Elliott (plan 5.6): the ports against the Terminal's own journal modules, and no look-ahead."""
import numpy as np
import pytest

import terminal_ref
from p1.waves import JOURNAL_WARMUP, elliott_plans, wolfe_plans

need_terminal = pytest.mark.skipif(not terminal_ref.present(), reason="Terminal source not present")


def _bars(seed, n, vol=0.004):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, vol, n)))
    o = np.concatenate(([100.0], c[:-1])) * (1 + rng.normal(0, vol / 4, n))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, vol / 1.5, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, vol / 1.5, n)))
    return o, h, l, c


def _dicts(o, h, l, c):
    return [{"t": 1_600_000_000 + 900 * i, "o": float(o[i]), "h": float(h[i]), "l": float(l[i]), "c": float(c[i])} for i in range(len(c))]


def _cmp(ref, mine):
    rec = [p for p in mine if p["recordable"]]
    assert len(ref) == len(rec), (len(ref), len(rec))
    for f, p in zip(ref, rec):
        assert f["made_bar"] == 1_600_000_000 + 900 * p["j"] and (f["direction"] == "LONG") == (p["dir"] == 1) and f["horizon_bars"] == p["horizon"]
        for a, b in (("sl", "sl"), ("tp1", "tp1"), ("tp2", "tp2"), ("made_price", "entry")):
            assert f[a] == pytest.approx(p[b], rel=1e-9)


@need_terminal
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_wolfe_matches_the_terminals_journal_module(seed):
    S = terminal_ref.terminal("studies")["studies"]
    assert (S.WW_L, S.WW_TOL_PCT, S.WW_SL_ATR, S.WW_MAX_APEX, S.JOURNAL_WARMUP) == (10, 15.0, 0.5, 1.0, JOURNAL_WARMUP)
    o, h, l, c = _bars(seed, 30000)
    ref = S.WolfeModule().forecasts("TEST", "15m", _dicts(o, h, l, c))
    mine = wolfe_plans(o, h, l, c, 10)["plans"]
    assert len(ref) >= 5, len(ref)
    _cmp(ref, mine)
    # every detection, in order or not, is in the Terminal's log
    log = S.wolfe(_dicts(o, h, l, c), S.atr_rma(_dicts(o, h, l, c)), 900)["log"]
    assert [1_600_000_000 + 900 * p["j"] for p in mine] == [p["made_bar"] for p in log]
    assert [not p["skip"] for p in mine] == [p["entry_in_order"] for p in log]


@need_terminal
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_elliott_matches_the_terminals_journal_module(seed):
    S = terminal_ref.terminal("studies")["studies"]
    assert (S.EW_L, S.EW_MIN_ATR, S.EW_MIN_W2, S.EW_HORIZON_X) == (8, 3.0, 23.6, 2)
    o, h, l, c = _bars(seed, 12000)
    ref = S.ElliottModule().forecasts("TEST", "15m", _dicts(o, h, l, c))
    res = elliott_plans(o, h, l, c)
    assert len(ref) >= 10, len(ref)
    _cmp(ref, res["plans"])
    assert {p["wave"] for p in res["plans"] if p["recordable"]} == {3, 6}             # both setups occur in the comparison
    log = S.elliott(_dicts(o, h, l, c), S.atr_rma(_dicts(o, h, l, c)), 900)["log"]
    for ev in ("FAILED", "ENDED", "UNCLEAR", "STAGE", "TRIGGER"):
        assert res["events_" + ev] == sum(1 for e in log if e["event"] == ev), ev


@pytest.mark.parametrize("fn,arg,n", [(wolfe_plans, 10, 30000), (wolfe_plans, 5, 12000), (wolfe_plans, 8, 20000), (elliott_plans, 8, 12000)])
def test_a_wave_plan_reads_nothing_after_its_own_bar(fn, arg, n):
    o, h, l, c = _bars(11, n)
    full = fn(o, h, l, c, arg)["plans"]
    assert len(full) >= 5
    for N in (n // 3, n // 2 + 11, n - 29):
        cut = fn(o[:N], h[:N], l[:N], c[:N], arg)["plans"]
        assert cut == [p for p in full if p["j"] <= N - 1]


def test_a_wolfe_plan_is_ordered_or_skipped_and_never_recorded_in_the_warm_up():
    o, h, l, c = _bars(5, 30000)
    for p in wolfe_plans(o, h, l, c, 5)["plans"]:
        ok = (p["sl"] < p["entry"] < p["tp1"] <= p["tp2"]) if p["dir"] > 0 else (p["sl"] > p["entry"] > p["tp1"] >= p["tp2"])
        assert p["skip"] == (not ok) and (not p["recordable"] or (ok and p["j"] >= JOURNAL_WARMUP)) and 1 <= p["horizon"] <= 2000

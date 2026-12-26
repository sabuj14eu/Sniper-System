"""Strategies (plan 5.11): each port against the Terminal's own function on seeded synthetic bars, and no look-ahead."""
import numpy as np
import pytest

import terminal_ref
from p1 import strategies as S
from p1.common import SEARCH_START
from p1.view import View

T0 = SEARCH_START                     # 2020-09-01 00:00 UTC, a Tuesday
need_terminal = pytest.mark.skipif(not terminal_ref.present(), reason="Terminal source not present")


def _series(seed, n, tf_min, vol=0.004, t0=T0):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, vol, n)))
    o = np.concatenate(([100.0], c[:-1])) * (1 + rng.normal(0, vol / 4, n))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, vol / 1.5, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, vol / 1.5, n)))
    v = rng.integers(1, 900, n).astype(float)
    t = t0 + 60 * tf_min * np.arange(n, dtype=np.int64)
    return t, o, h, l, c, v


def _daily(t, o, h, l, c, tf_min):
    k = 1440 // tf_min
    nd = len(t) // k
    R = lambda a: a[:nd * k].reshape(nd, k)          # noqa: E731
    return {"t": t[:nd * k:k].copy(), "o": R(o)[:, 0].copy(), "h": R(h).max(axis=1), "l": R(l).min(axis=1), "c": R(c)[:, -1].copy(), "has": np.ones(nd, dtype=bool)}


def _view(seed, n, tf_min, vol=0.004):
    t, o, h, l, c, v = _series(seed, n, tf_min, vol)
    return View(tf_min, t, o, h, l, c, np.ones(n, dtype=bool), v, None, _daily(t, o, h, l, c, tf_min), "TEST")


def _dicts(V, a=0, e=None):
    e = V.n if e is None else e
    return [{"t": int(V.t[i]), "o": float(V.o[i]), "h": float(V.h[i]), "l": float(V.l[i]), "c": float(V.c[i]), "v": float(V.v[i])} for i in range(a, e)]


def _daily_dicts(d):
    return [{"t": int(d["t"][i]), "o": float(d["o"][i]), "h": float(d["h"][i]), "l": float(d["l"][i]), "c": float(d["c"][i])} for i in range(len(d["t"]))]


def _same(ref, mine, V, at_close=False):
    assert len(ref) == len(mine), (len(ref), len(mine))
    for f, p in zip(ref, mine):
        assert f["made_bar"] == int(V.t[p["j"]])
        assert (f["side"] == "LONG") == (p["dir"] == 1) and f["horizon_bars"] == p["horizon"] and bool(f["recordable"]) == bool(p["recordable"])
        for a, b in (("sl", "sl"), ("tp1", "tp1"), ("tp2", "tp2")):
            assert f[a] == pytest.approx(p[b], rel=1e-9)
        if at_close:
            assert f["made_price"] == pytest.approx(p["entry"], rel=1e-12) and f["entry_mode"] == "at_close"
        else:
            assert f["zone_low"] == pytest.approx(p["zone_low"], rel=1e-9) and f["zone_high"] == pytest.approx(p["zone_high"], rel=1e-9)
            assert p["entry"] == (p["zone_high"] if p["dir"] == 1 else p["zone_low"]) and p["etype"] == "LIMIT"


@need_terminal
@pytest.mark.parametrize("seed", [1, 2])
def test_trend_pullback_matches_the_terminal(seed):
    ST = terminal_ref.terminal("strategies")["strategies"]
    V = _view(seed, 24 * 330, 60, 0.006)
    ref = ST.trend_pullback(_dicts(V), 3600, {"1d": _daily_dicts(V.daily)})
    mine = S.trend_pullback(V)["plans"]
    assert len(ref) >= 5
    _same(ref, mine, V)


@need_terminal
@pytest.mark.parametrize("seed,tf_min", [(1, 15), (2, 15), (3, 60)])
def test_asia_sweep_matches_the_terminal(seed, tf_min):
    ST = terminal_ref.terminal("strategies")["strategies"]
    V = _view(seed, (1440 // tf_min) * 150, tf_min, 0.0025 if tf_min == 15 else 0.005)
    ref = ST.asia_sweep(_dicts(V), 60 * tf_min, {"1d": _daily_dicts(V.daily)})
    mine = S.asia_sweep(V)["plans"]
    assert len(ref) >= 5
    _same(ref, mine, V)


@need_terminal
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_break_retest_matches_the_terminal(seed):
    ST = terminal_ref.terminal("strategies")["strategies"]
    V = _view(seed, 6000, 60, 0.005)
    ref = ST.break_retest(_dicts(V), 3600, {})
    mine = S.break_retest(V)["plans"]
    assert len(ref) >= 5
    _same(ref, mine, V)


@need_terminal
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_smc_ob_v1_matches_the_terminal(seed):
    ST = terminal_ref.terminal("strategies")["strategies"]
    V = _view(seed, 5000, 15, 0.004)
    ref = ST.smc_order_block(_dicts(V), 900, {})
    mine = S.smc_ob_v1(V)["plans"]
    assert len(ref) >= 5
    _same(ref, mine, V)


@need_terminal
@pytest.mark.parametrize("seed,tf_min", [(1, 15), (2, 15), (3, 60)])
def test_smc_ob_v2_matches_the_terminal(seed, tf_min):
    ST = terminal_ref.terminal("strategies")["strategies"]
    assert (ST.SMC2_WICK, ST.SMC2_CONFIRM_BARS, ST.SMC2_RR1, ST.SMC2_RR2) == (S.SMC2_WICK, S.SMC2_CONFIRM_BARS, S.SMC2_RR1, S.SMC2_RR2)
    V = _view(seed, 9000, tf_min, 0.004)
    ref = ST.smc_order_block_v2(_dicts(V), 60 * tf_min, {})
    mine = S.smc_ob_v2(V)["plans"]
    assert len(ref) >= 5, len(ref)
    _same(ref, mine, V, at_close=True)
    assert all(p["etype"] == "MARKET" for p in mine)


def _h4_of(V):
    k = 4
    nb = V.n // k
    R = lambda a: a[:nb * k].reshape(nb, k)          # noqa: E731
    return View(240, V.t[:nb * k:k].copy(), R(V.o)[:, 0].copy(), R(V.h).max(axis=1), R(V.l).min(axis=1), R(V.c)[:, -1].copy(), np.ones(nb, dtype=bool))


@need_terminal
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_range_revert_v2_is_v1_when_v1s_weekly_gap_ends_on_monday(seed):
    """v1 finds the week by a gap of 24 hours. Give v1 the same bars with one day inserted before every Monday 00:00 UTC:
    its anchor is then Monday's first bar, v2's anchor. Every other rule must give the same plans."""
    ST = terminal_ref.terminal("strategies")["strategies"]
    V = _view(seed, 24 * 150, 60, 0.012)
    H4 = _h4_of(V)
    shift = lambda t: t + 86400 * ((t - 345600) // 604800 - (T0 - 345600) // 604800)        # noqa: E731
    b = _dicts(V)
    for k in b:
        k["t"] = int(shift(k["t"]))
    h4 = [{"t": int(shift(int(H4.t[i]))), "o": float(H4.o[i]), "h": float(H4.h[i]), "l": float(H4.l[i]), "c": float(H4.c[i])} for i in range(H4.n)]
    ref = ST.range_revert(b, 3600, {"4h": h4})
    mine = S.range_revert_v2(V, H4)["plans"]
    assert len(ref) >= 3, len(ref)
    assert len(ref) == len(mine)
    for f, p in zip(ref, mine):
        assert f["made_bar"] == int(shift(int(V.t[p["j"]]))) and (f["side"] == "LONG") == (p["dir"] == 1) and p["etype"] == "MARKET" and f["horizon_bars"] == 24
        for a, k in (("sl", "sl"), ("tp1", "tp1"), ("tp2", "tp2"), ("made_price", "entry")):
            assert f[a] == pytest.approx(p[k], rel=1e-9)


def test_range_revert_v2_has_no_anchor_before_the_first_monday_and_ignores_volume_free_bars():
    V = _view(4, 24 * 150, 60, 0.012)
    H4 = _h4_of(V)
    plans = S.range_revert_v2(V, H4)["plans"]
    first_monday = T0 + 6 * 86400
    assert plans and all(V.t[p["j"]] >= first_monday + 10 * 3600 for p in plans)
    V.v[:] = 0.0
    assert S.range_revert_v2(V, H4)["plans"] == []          # no traded volume = no VWAP = no plan (v1 would have weighted every bar 1.0)


@pytest.mark.parametrize("name,n,tf_min,vol", [("trend_pullback", 24 * 330, 60, 0.006), ("asia_sweep", 96 * 150, 15, 0.0025), ("break_retest", 6000, 60, 0.005),
                                                ("smc_ob_v1", 5000, 15, 0.004), ("smc_ob_v2", 9000, 15, 0.004), ("range_revert_v2", 24 * 150, 60, 0.012)])
def test_a_strategy_plan_reads_nothing_after_its_own_bar(name, n, tf_min, vol):
    V = _view(9, n, tf_min, vol)
    args = (lambda X: (X, _h4_of(V))) if name == "range_revert_v2" else (lambda X: (X,))
    full = getattr(S, name)(*args(V))["plans"]
    assert len(full) >= 3
    for N in (n // 2 + 13, n - 37):
        cut = getattr(S, name)(*args(V.head(N)))["plans"]
        assert cut == [p for p in full if p["j"] <= N - 1], (name, N)
    # poisoned future: the daily rows of the plan's own day and later, the 4h bars not yet closed, every later bar
    p = full[len(full) // 2]
    j = p["j"]
    W = V.cut(0, V.n)
    for nm in ("o", "h", "l", "c", "v"):
        a = getattr(W, nm).copy()
        a[j + 1:] *= 1.7
        setattr(W, nm, a)
    day = (int(V.t[j]) - T0) // 86400
    W.daily = {k: v.copy() for k, v in V.daily.items()}
    for nm in ("o", "h", "l", "c"):
        W.daily[nm][day:] *= 2.5
    if name == "range_revert_v2":
        H4 = _h4_of(V)
        late = H4.t + 14400 > int(V.t[j]) + 3600
        for nm in ("h", "l", "c"):
            a = getattr(H4, nm).copy()
            a[late] *= 1.9
            setattr(H4, nm, a)
        got = S.range_revert_v2(W, H4)["plans"]
    else:
        got = getattr(S, name)(W)["plans"]
    assert [q for q in got if q["j"] <= j] == [q for q in full if q["j"] <= j]


def test_indicators_against_their_definitions():
    rng = np.random.default_rng(0)
    c = 100 + np.cumsum(rng.normal(0, 1, 80))
    h, l = c + rng.uniform(0.1, 1, 80), c - rng.uniform(0.1, 1, 80)
    r = S.rsi_cutler(c)
    i = 40
    d = np.diff(c)[i - 14:i]
    assert r[i] == pytest.approx(100 - 100 / (1 + d[d > 0].sum() / -d[d < 0].sum())) and np.isnan(r[13]) and np.isfinite(r[14])
    a = S.adx_simple(h, l, c)
    assert np.isnan(a[27]) and np.isfinite(a[28]) and 0 <= a[40] <= 100

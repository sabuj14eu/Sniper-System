"""Studies added on 2026-12-26: the forecast fade (plan 5.10), the perpetual pass (funding at its actual timestamps)."""
import importlib
import os
import sys
import types

import numpy as np
import pytest

from p1.bars import aggregate
from p1.common import SEARCH_START
from p1.data import M1
from p1.detectors2 import ADR_LEN, adr_by_day, forecast_fade
from p1.regime import daily_bars
from p1.view import view_of

SRC = os.environ.get("P1_TERMINAL_SRC", "/nonexistent")


def _m1(days=40, seed=3, vol=0.0009):
    rng = np.random.default_rng(seed)
    n = days * 1440
    c = 100 * np.exp(np.cumsum(rng.normal(0, vol, n)))
    o = np.concatenate(([100.0], c[:-1]))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, vol / 2, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, vol / 2, n)))
    return M1("TEST", "spot", SEARCH_START, o, h, l, c, np.ones(n), np.ones(n))


def _view(m1, tf="M15"):
    return view_of(aggregate(m1, tf), daily_bars(m1))


def test_adr_all_is_the_mean_of_the_14_days_before_and_never_reads_its_own_day():
    m1 = _m1()
    d = daily_bars(m1)
    a = adr_by_day(d, "all")
    assert np.isnan(a[:ADR_LEN]).all() and np.isfinite(a[ADR_LEN:]).all()
    for D in (14, 20, 39):
        assert a[D] == pytest.approx(float((d["h"] - d["l"])[D - 14:D].mean()), rel=1e-12)
    d2 = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in d.items()}
    d2["h"][25:] *= 9.0                                   # poison day 25 and everything after it
    b = adr_by_day(d2, "all")
    assert np.array_equal(a[:26], b[:26], equal_nan=True) and b[26] != a[26]          # day 25's own ADR is untouched; day 26 sees day 25


def test_adr_split_uses_days_of_the_same_kind_only_and_only_earlier_ones():
    m1 = _m1(days=80)
    d = daily_bars(m1)
    s = adr_by_day(d, "split")
    wd = (d["t"] // 86400 + 3) % 7 >= 5
    rng = d["h"] - d["l"]
    for D in range(80):
        same = [i for i in range(D) if wd[i] == wd[D]]
        if len(same) < ADR_LEN:
            assert np.isnan(s[D])
        else:
            assert s[D] == pytest.approx(float(rng[same[-ADR_LEN:]].mean()), rel=1e-12)
    assert np.isnan(s[np.nonzero(wd)[0][ADR_LEN - 1]]) and np.isfinite(s[np.nonzero(wd)[0][ADR_LEN]])     # the 15th weekend day is the first with a value


def test_a_missing_day_breaks_the_all_average_instead_of_shortening_it():
    m1 = _m1()
    for a in (m1.o, m1.h, m1.l, m1.c):
        a[20 * 1440:21 * 1440] = np.nan
    m1 = M1("TEST", "spot", SEARCH_START, m1.o, m1.h, m1.l, m1.c, m1.v, m1.qv)
    a = adr_by_day(daily_bars(m1), "all")
    assert np.isnan(a[21:35]).all() and np.isfinite(a[35])


@pytest.mark.parametrize("variant", ["all", "split"])
@pytest.mark.parametrize("tf", ["M5", "M15", "H1"])
def test_the_fade_reads_nothing_after_its_own_bar(variant, tf):
    m1 = _m1(days=70, seed=11, vol=0.0012)
    V = _view(m1, tf)
    full = forecast_fade(V, variant)["plans"]
    assert len(full) >= 10
    for N in (V.n // 3, V.n // 2 + 7, V.n - 5):
        short = forecast_fade(V.head(N), variant)["plans"]
        assert short == [p for p in full if p["j"] <= N - 1]
    # poisoned future: change every bar and every daily row AFTER a plan's bar; the plan must not move
    p = full[len(full) // 2]
    j = p["j"]
    V2 = V.cut(0, V.n)
    for name in ("o", "h", "l", "c"):
        a = getattr(V2, name).copy()
        a[j + 1:] *= 1.5
        setattr(V2, name, a)
    day = (int(V.t[j]) - int(V.daily["t"][0])) // 86400
    V2.daily = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in V.daily.items()}
    V2.daily["h"][day:] *= 3.0                           # the plan's own day and later days are not completed days for it
    assert [q for q in forecast_fade(V2, variant)["plans"] if q["j"] <= j] == [q for q in full if q["j"] <= j]


def test_a_plan_is_in_order_and_ends_with_the_utc_day():
    V = _view(_m1(days=70, seed=5, vol=0.0012))
    nb = 96
    for p in forecast_fade(V, "all")["plans"]:
        k = (int(V.t[p["j"]]) % 86400) // 900
        assert p["horizon"] == nb - (k + 1) >= 4 and p["bar_of_day"] == k
        assert (p["sl"] > p["entry"] > p["tp1"] > p["tp2"]) if p["dir"] < 0 else (p["sl"] < p["entry"] < p["tp1"] < p["tp2"])
        assert abs(p["tp2"] - p["entry"]) == pytest.approx(0.5 * p["adr"]) and abs(p["tp1"] - p["entry"]) == pytest.approx(0.25 * p["adr"])


@pytest.mark.skipif(not os.path.isdir(SRC), reason="Terminal source not present")
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_fade_matches_the_terminals_own_fade_scenarios(seed):
    from terminal_ref import terminal
    F = terminal("forecast")["forecast"]
    assert (F.ADR_LEN, F.FADE_STOP_ADR, F.FADE_TP1_ADR, F.FADE_TP2_ADR, F.FADE_MIN_BARS) == (14, 0.25, 0.25, 0.5, 4)
    m1 = _m1(days=90, seed=seed, vol=0.0012)
    V = _view(m1, "M15")
    d = V.daily
    daily = [{"t": int(d["t"][i]), "o": float(d["o"][i]), "h": float(d["h"][i]), "l": float(d["l"][i]), "c": float(d["c"][i])} for i in range(len(d["t"]))]
    mine = {p["j"]: p for p in forecast_fade(V, "all")["plans"]}
    ref = {}
    for D in range(14, 90):
        bars = [{"t": int(V.t[i]), "o": float(V.o[i]), "h": float(V.h[i]), "l": float(V.l[i]), "c": float(V.c[i])} for i in range(D * 96, (D + 1) * 96)]
        for f in F.fade_scenarios("TEST", daily[:D], bars, daily[D]["t"], 900):
            ref[(f["made_bar"] - int(V.t[0])) // 900] = f
    assert len(ref) >= 20 and sorted(ref) == sorted(mine)
    for j, f in ref.items():
        p = mine[j]
        assert (f["direction"] == "LONG") == (p["dir"] == 1) and f["horizon_bars"] == p["horizon"]
        for a, b in (("sl", "sl"), ("tp1", "tp1"), ("tp2", "tp2"), ("made_price", "entry")):
            assert f[a] == pytest.approx(p[b], rel=1e-12)


# ------------------------------------------------------------------------------------------------ perpetual: funding
def test_funding_is_paid_by_a_position_open_at_the_settlement_and_by_no_other():
    from p1.study import Ctx, funding_r
    n = 3000
    a = np.full(n, 100.0)
    m1 = M1("BTCUSDT", "um", SEARCH_START, a.copy(), a.copy(), a.copy(), a.copy(), np.ones(n), np.ones(n))
    fund = (np.array([480, 960, 1440], dtype=np.int64), np.array([0.0001, -0.0002, 0.0003]))
    ctx = Ctx("BTCUSDT", "M5", m1=m1, market="um", funding=fund)
    risk = 2.0
    assert funding_r(ctx, 1, 100, 479, risk) == (0.0, 0)                                   # left before the settlement minute
    assert funding_r(ctx, 1, 480, 500, risk) == (0.0, 0)                                   # filled IN the settlement minute: not charged
    r, k = funding_r(ctx, 1, 479, 480, risk)                                               # filled the minute before, left in it
    assert k == 1 and r == pytest.approx(0.0001 * 100 / risk)
    r, k = funding_r(ctx, -1, 479, 480, risk)                                              # a short RECEIVES a positive rate
    assert k == 1 and r == pytest.approx(-0.0001 * 100 / risk)
    r, k = funding_r(ctx, 1, 100, 1440, risk)
    assert k == 3 and r == pytest.approx((0.0001 - 0.0002 + 0.0003) * 100 / risk)
    spot = Ctx("BTCUSDT", "M5", m1=M1("BTCUSDT", "spot", SEARCH_START, a.copy(), a.copy(), a.copy(), a.copy(), np.ones(n), np.ones(n)))
    assert spot.funding is None and funding_r(spot, 1, 100, 1440, risk) == (0.0, 0)        # SPOT has no funding


def test_the_perpetual_uses_its_own_declared_fees_and_spot_keeps_its_own():
    from p1.common import load_config
    from p1.costs import cost_bps
    cfg = load_config()
    assert (cfg["maker_fee_bps"], cfg["taker_fee_bps"]) == (10, 10)
    perp = {**cfg, **cfg["perp_costs"]}
    assert (perp["maker_fee_bps"], perp["taker_fee_bps"]) == (2, 5)
    assert cost_bps("LIMIT", "TP2", "BTCUSDT", perp) == 2 + 2 + 5
    assert cost_bps("STOP", "SL", "BTCUSDT", perp) == 5 + 5 + 5 + 2 * 1
    assert cost_bps("LIMIT", "TP2", "BTCUSDT", cfg) == 10 + 10 + 5


def test_spot_seeds_are_unchanged_and_perp_seeds_differ():
    from p1.study import MARKET_SEED, STUDY_IDX
    assert MARKET_SEED["spot"] == 0 and (STUDY_IDX["zigzag"], STUDY_IDX["fib"], STUDY_IDX["swing"]) == (1, 2, 3)
    assert MARKET_SEED["um"] != 0


def test_bars_carry_exchange_volume_and_an_incomplete_bar_has_none():
    m1 = _m1(days=2)
    m1.v[:] = 2.0
    m1.qv[:] = 200.0
    m1.c[7] = np.nan
    m1 = M1("TEST", "spot", SEARCH_START, m1.o, m1.h, m1.l, m1.c, m1.v, m1.qv)
    b = aggregate(m1, "M5")
    assert np.isnan(b.v[1]) and np.isnan(b.qv[1]) and b.v[0] == 10.0 and b.qv[2] == 1000.0

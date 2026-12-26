"""Anchored VWAP and Volume Profile measurements: the ported arithmetic against hand cases and the Terminal's own code."""
import numpy as np
import pytest

import terminal_ref
from p1.volume_study import (VP_ROWS, _day_bounds, _periods, avwap_exact, avwap_terminal, exact_profile, profile_stats, spread_profile)


def _bars(seed, n=300):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.004, n)))
    o = np.concatenate(([100.0], c[:-1]))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.002, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.002, n)))
    v = rng.integers(0, 500, n).astype(float)
    return o, h, l, c, v


def test_exact_vwap_is_quote_over_base_and_sigma_is_zero_at_one_price():
    v = np.array([1.0, 2.0, 0.0, 1.0])
    qv = np.array([100.0, 204.0, 0.0, 104.0])
    vw, sd = avwap_exact(v, qv)
    assert vw[0] == 100.0 and vw[1] == pytest.approx(304 / 3) and vw[2] == vw[1] and vw[3] == pytest.approx(408 / 4)
    assert sd[0] == 0.0 and sd[3] == pytest.approx(np.sqrt((1 * 100**2 + 2 * 102**2 + 1 * 104**2) / 4 - 102**2))
    vw, _ = avwap_exact(np.array([0.0, 0.0, 1.0]), np.array([0.0, 0.0, 50.0]))
    assert np.isnan(vw[0]) and np.isnan(vw[1]) and vw[2] == 50.0          # no volume yet = no VWAP, never a made-up one


def test_a_trade_goes_to_the_row_of_its_price_and_the_top_price_to_the_top_row():
    ex = exact_profile(100.0, 140.0, np.array([100.0, 100.99, 101.0, 139.99, 140.0]), np.array([1.0, 2.0, 4.0, 8.0, 16.0]))
    assert ex[0] == 3.0 and ex[1] == 4.0 and ex[VP_ROWS - 1] == 24.0 and ex.sum() == 31.0


def test_a_bar_is_spread_evenly_over_its_range_and_volume_is_conserved():
    vol = spread_profile(100.0, 140.0, [100.0, 110.0, 120.0], [104.0, 110.0, 121.0], [8.0, 5.0, 3.0])
    assert vol[:4] == pytest.approx([2.0, 2.0, 2.0, 2.0]) and vol[10] == pytest.approx(5.0) and vol[20] == pytest.approx(3.0)
    assert vol.sum() == pytest.approx(16.0)


def test_periods_are_whole_utc_days_weeks_from_monday_and_calendar_months():
    t0 = 1598918400                                          # 2020-09-01 00:00 UTC, a Tuesday
    n = 70 * 1440
    assert _periods("day", t0, n)[0] == (0, 1440) and len(_periods("day", t0, n)) == 70
    w = _periods("week", t0, n)
    assert w[0][0] == 6 * 1440 and (t0 + 60 * w[0][0]) % 604800 == 345600          # 2020-09-07, a Monday
    m = _periods("month", t0, n)
    assert m == [(0, 30 * 1440), (30 * 1440, 61 * 1440)]


def test_a_sample_day_in_the_holdout_is_refused():
    _day_bounds("2025-08-31")
    for d in ("2025-09-01", "2026-01-15", "2020-08-31"):
        with pytest.raises(RuntimeError):
            _day_bounds(d)


@pytest.mark.skipif(not terminal_ref.present(), reason="Terminal source not present")
@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_profile_and_vwap_match_the_terminals_own(seed):
    S = terminal_ref.terminal("studies")["studies"]
    assert (S.VP_ROWS, S.VP_VALUE_AREA) == (40, 70)
    o, h, l, c, v = _bars(seed)
    b = [{"t": 1_600_000_000 + 900 * i, "o": float(o[i]), "h": float(h[i]), "l": float(l[i]), "c": float(c[i]), "v": float(v[i])} for i in range(len(c))]
    ref = S.volume_profile(b)
    lo, hi = float(l.min()), float(h.max())
    vol = spread_profile(lo, hi, l, h, v)
    st = profile_stats(vol)
    assert [r["volume"] for r in ref["rows"]] == pytest.approx([round(x, 2) for x in vol], abs=0.011)
    hrow = (hi - lo) / 40
    assert ref["poc"] == pytest.approx(lo + (st["poc"] + 0.5) * hrow) and ref["vah"] == pytest.approx(lo + (st["vah_row"] + 1) * hrow) and ref["val"] == pytest.approx(lo + st["val_row"] * hrow)
    assert sorted(ref["hvn"]) == pytest.approx(sorted(lo + (r + 0.5) * hrow for r in sorted(st["hvn"], key=lambda r: -vol[r])[:3]))
    assert sorted(ref["lvn"]) == pytest.approx(sorted(lo + (r + 0.5) * hrow for r in sorted(st["lvn"], key=lambda r: vol[r])[:3]))
    pts, _ = S._avwap(b, 40)
    mine = avwap_terminal(h[40:], l[40:], c[40:], v[40:])
    mine = mine[np.isfinite(mine)]
    assert [p["v"] for p in pts] == pytest.approx(list(mine), rel=1e-12)

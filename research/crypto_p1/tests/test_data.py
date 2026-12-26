import io
import json
import os

import numpy as np
import pytest

from p1.common import HOLDOUT_START, N_MINUTES, SEARCH_START, HoldoutError, guard_no_holdout, utc
from p1.data import check_series, find_holes, load_1m, normalise_ts, parse_kline_csv, to_grid
from p1.download import SEARCH_LAST, fetch_one, month_list

ROW = "{t},100.0,101.0,99.0,100.5,5.0,{t2},500.0,10,2.0,200.0,0\n"


def test_period_constants():
    assert SEARCH_START == 1598918400 and HOLDOUT_START == 1756684800      # 2020-09-01, 2025-09-01 00:00 UTC
    assert N_MINUTES == 1826 * 1440


def test_timestamps_ms_and_us_are_normalised():
    ms = np.array([1598918400000, 1598918460000], dtype=np.float64)
    us = np.array([1735689600000000, 1735689660000000], dtype=np.float64)
    assert normalise_ts(ms).tolist() == [1598918400, 1598918460]
    assert normalise_ts(us).tolist() == [1735689600, 1735689660]
    assert normalise_ts(np.concatenate([ms, us])).tolist() == [1598918400, 1598918460, 1735689600, 1735689660]
    with pytest.raises(ValueError):
        normalise_ts(np.array([1598918400500.0]))          # not on a whole second
    with pytest.raises(ValueError):
        normalise_ts(np.array([1598918400.0]))             # seconds are not an accepted unit


def test_header_row_is_detected():
    body = ROW.format(t=1598918400000, t2=1598918459999) + ROW.format(t=1598918460000, t2=1598918519999)
    a = parse_kline_csv(io.BytesIO(body.encode()))
    b = parse_kline_csv(io.BytesIO(("open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore\n" + body).encode()))
    assert a["t"].tolist() == b["t"].tolist() == [1598918400, 1598918460]
    assert a["h"].tolist() == [101.0, 101.0] and a["qv"].tolist() == [500.0, 500.0]


def test_loader_refuses_a_holdout_bar():
    last_ok = (HOLDOUT_START - 60) * 1_000_000
    first_bad = HOLDOUT_START * 1_000_000
    ok = ROW.format(t=last_ok, t2=last_ok + 59_999_999)
    bad = ok + ROW.format(t=first_bad, t2=first_bad + 59_999_999)
    assert parse_kline_csv(io.BytesIO(ok.encode()))["t"].tolist() == [HOLDOUT_START - 60]
    with pytest.raises(HoldoutError):
        parse_kline_csv(io.BytesIO(bad.encode()))
    # only the explicit flag lets it through (synthetic row; no holdout data exists on this machine)
    assert parse_kline_csv(io.BytesIO(bad.encode()), allow_holdout=True)["t"].tolist()[-1] == HOLDOUT_START
    with pytest.raises(HoldoutError):
        guard_no_holdout(np.array([HOLDOUT_START]))
    guard_no_holdout(np.array([HOLDOUT_START - 1]))


def test_load_1m_refuses_a_grid_that_reaches_the_holdout(tmp_path):
    n = N_MINUTES + 1
    for k in ("o", "h", "l", "c", "v", "qv"):
        np.save(tmp_path / f"{k}.npy", np.ones(4))
    (tmp_path / "meta.json").write_text(json.dumps({"t0": SEARCH_START, "n_grid": n}))
    with pytest.raises(HoldoutError):
        load_1m("X", npy_dir=str(tmp_path))


def test_month_list_stops_at_2025_08():
    ms = month_list()
    assert ms[0] == (2020, 9) and ms[-1] == (2025, 8) == SEARCH_LAST and len(ms) == 60
    with pytest.raises(RuntimeError):
        month_list((2020, 9), (2025, 9))
    with pytest.raises(RuntimeError):
        fetch_one("spot", "BTCUSDT", 2025, 9, None)        # raises before any network call


def test_holes_are_listed_exactly_and_never_filled():
    t = np.array([0, 60, 120, 360, 420, 600], dtype=np.int64) + SEARCH_START
    assert find_holes(t) == [(SEARCH_START + 180, 3), (SEARCH_START + 480, 2)]
    v = np.arange(6, dtype=np.float64) + 1
    s = {"t": t, **{k: v for k in ("o", "h", "l", "c", "v", "qv", "nt", "tbb", "tbq")}}
    g = to_grid(s, SEARCH_START, 12)
    assert np.isnan(g["c"]).tolist() == [False, False, False, True, True, True, False, False, True, True, False, True]
    assert g["c"][6] == 4.0 and g["c"][10] == 6.0


def test_check_series_asserts():
    t = np.array([0, 60, 120], dtype=np.int64)
    o = np.array([10.0, 10, 10]); h = o + 1; l = o - 1; c = o.copy()
    check_series(t, o, h, l, c)
    with pytest.raises(ValueError):
        check_series(np.array([0, 60, 60]), o, h, l, c)            # not strictly increasing
    with pytest.raises(ValueError):
        check_series(np.array([0, 61, 120]), o, h, l, c)           # off the grid
    with pytest.raises(ValueError):
        check_series(t, o, o - 0.5, l, c)                          # high below open

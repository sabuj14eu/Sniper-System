"""P1d (P1D_PROTOCOL.md): the scanner's own replay over five years, in pieces.

- candles for the engine follow the EXCHANGE's rule: a partly published candle exists, an unpublished one is a gap, nothing is filled;
- the pieces tile the owned days, the walked window is exactly 80 % of the range given to the function, nothing reaches 2025-09;
- the store refuses a row of the FINAL HOLDOUT; the runner never asks the function to spend its holdout flag;
- a RESOLVED plan, net = gross - cost, the labels, the liquidity groups, the week cluster and the drawdown are the protocol's;
- only the plans a piece OWNS are counted, and only the even-numbered pieces belong to this sample.
(The tests that call the engine itself need SQLAlchemy: tests_engine/test_p1d_engine.py, run with the application's interpreter.)
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from p1 import p1d_analyze as A
from p1 import p1d_bars as BARS
from p1 import p1d_replay as R
from p1.common import HOLDOUT_START, ROOT, SEARCH_START, TRAIN_END

UTC = timezone.utc


def grid(n, t0=SEARCH_START, price=100.0):
    c = np.full(n, float(price))
    return t0, {"o": c.copy(), "h": c + 1, "l": c - 1, "c": c.copy(), "v": np.ones(n), "qv": np.full(n, 100.0), "nt": np.full(n, 3.0),
                "tbb": np.full(n, 0.5), "tbq": np.full(n, 50.0)}


# ── candles ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_partly_published_candle_exists_and_an_unpublished_one_is_a_gap():
    t0, cols = grid(30)
    cols["o"][0], cols["c"][4], cols["h"][2], cols["l"][3] = 90.0, 110.0, 150.0, 50.0
    for k in cols:
        cols[k][5:10] = np.nan            # the whole second 5m candle: never published
        cols[k][10:12] = np.nan           # the first two minutes of the third
    cols["o"][12], cols["c"][14] = 95.0, 96.0
    b = BARS.aggregate(t0, cols, "5m")
    assert list(b["t"]) == [t0, t0 + 600, t0 + 900, t0 + 1200, t0 + 1500]          # t0 + 300 is absent: a gap, not a made-up candle
    assert (b["o"][0], b["h"][0], b["l"][0], b["c"][0], b["v"][0], b["qv"][0], b["minutes"][0]) == (90.0, 150.0, 50.0, 110.0, 5.0, 500.0, 5)
    assert (b["o"][1], b["c"][1], b["v"][1], b["tbq"][1], b["minutes"][1]) == (95.0, 96.0, 3.0, 150.0, 3)   # the published minutes only
    f = BARS.facts(b, "5m")
    assert f["missing_candles"] == 1 and f["gaps"] == [(t0 + 300, 1)] and f["partly_published"] == 1


def test_candles_sit_on_the_utc_grid_and_a_day_is_a_utc_day():
    t0, cols = grid(3 * 1440, t0=SEARCH_START + 3600)        # the grid starts at 01:00
    four = BARS.aggregate(t0, cols, "4h")
    day = BARS.aggregate(t0, cols, "1d")
    assert four["t"][0] % 14400 == 0 and four["t"][0] == SEARCH_START + 14400      # the first whole 4h bucket, never a shifted one
    assert day["t"][0] == SEARCH_START + 86400 and all(day["minutes"] == 1440) and day["qv"][0] == 144000.0


def test_nothing_of_the_holdout_can_be_written(tmp_path):
    t0, cols = grid(10, t0=HOLDOUT_START - 300)
    b = BARS.aggregate(t0, cols, "5m")
    with pytest.raises(Exception, match="HOLDOUT"):
        BARS.write_csv(str(tmp_path / "x.csv"), b)


def test_rolling_quote_volume_counts_published_minutes_and_says_how_many_were_missing(monkeypatch):
    t0, cols = grid(3000)
    cols["qv"][100:110] = np.nan
    monkeypatch.setattr(BARS, "load_grid", lambda s, market="spot": (t0, cols))
    got = BARS.rolling_quote_volume("X", [t0 + 60 * 1440, t0 + 60 * 1000, t0 + 60 * 3000])
    assert got[0] == (143000.0, 10)          # 1,440 minutes, ten of them never published
    assert got[1] == (None, None)            # the window begins before the data: unknown, never a smaller number
    assert got[2] == (144000.0, 0)


# ── the pieces ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_the_pieces_tile_the_owned_days_and_never_reach_the_holdout():
    ps = R.schedule()
    assert len(ps) == 362 and ps[0]["own_from"] == datetime(2020, 9, 12, tzinfo=UTC) and ps[-1]["own_to"] == datetime(2025, 8, 27, tzinfo=UTC)
    for a, b in zip(ps, ps[1:]):
        assert a["own_to"] == b["own_from"]                       # no day owned twice, none skipped
    for p in ps:
        assert p["data_from"] >= R.SEARCH_START and p["end"] <= R.HOLDOUT_START
        assert p["start"] == p["own_from"] - timedelta(days=1) and p["walk_to"] == p["own_to"] + timedelta(days=1)
        walked, rng = p["walk_to"] - p["start"], p["end"] - p["start"]
        assert walked == timedelta(days=7) and rng == timedelta(days=8, hours=18)
        assert p["start"] + rng * 0.8 == p["walk_to"]             # the function's own arithmetic lands exactly on the walked window
        assert p["data_from"] == p["start"] - timedelta(days=10)  # the function's own warm-up
    assert int(R.HOLDOUT_START.timestamp()) == HOLDOUT_START and int(R.SEARCH_START.timestamp()) == SEARCH_START


def test_only_even_pieces_are_this_sample_and_the_function_is_never_asked_to_spend_its_holdout():
    src = open(os.path.join(ROOT, "p1", "p1d_replay.py")).read()
    assert R.SAMPLE_STEP == 2 == A.SAMPLE_STEP
    assert 'p["i"] % SAMPLE_STEP == 0' in src
    assert not re.search(r"spend_holdout\s*=\s*True", src)
    assert src.count("rp.replay(") == 1          # ONE place calls the engine, and this is it:
    assert "rp.replay(db, group, piece[\"start\"], piece[\"end\"], cfg, urule, now, spend_holdout=False)" in src
    proto = open(os.path.join(ROOT, "P1D_PROTOCOL.md")).read()
    assert "EVEN-numbered pieces only" in proto and "FINAL HOLDOUT 2025-09 .. 2026-11: NOT READ" in proto


def test_the_store_refuses_a_holdout_row_and_an_unordered_row():
    s = R.Store()
    row = lambda t: (t, 1, 2, 0.5, 1.5, 10, 15, 3, 5, 7)  # noqa: E731
    with pytest.raises(RuntimeError, match="HOLDOUT"):
        s.add("X", "5m", [row(HOLDOUT_START - 300), row(HOLDOUT_START)])
    with pytest.raises(RuntimeError, match="increasing"):
        s.add("X", "5m", [row(SEARCH_START + 300), row(SEARCH_START)])


def test_made_up_candles_are_labelled_by_their_maker_and_are_whole():
    s = R.synthetic_store(days=2, seed=3)
    assert len(s.t[("BTCUSDT", "5m")]) == 576 and len(s.t[("BTCUSDT", "4h")]) == 12 and len(s.t[("SOLUSDT", "1d")]) == 2
    assert "MADE-UP" in R.synthetic_store.__doc__


# ── the arithmetic of the report ──────────────────────────────────────────────────────────────────────────────────────────────
def plan(created, result, cost=0.2, status="COMPLETED", state="TRIGGERED", owned=True, symbol="BTCUSDT", family="PULLBACK_LIMIT", direction="SELL",
         regime="TRENDING_DOWN", session="ASIA", group="500M and more"):
    return {"owned": owned, "symbol": symbol, "family": family, "direction": direction, "created": created, "result_r": result, "cost_r": cost,
            "status": status, "state": state, "regime": regime, "session": session, "group": group}


def test_what_a_resolved_plan_is():
    assert A.is_resolved(plan("2024-01-01T00:00:00+00:00", 1.0))
    assert A.is_resolved(plan("2024-01-01T00:00:00+00:00", -0.3, status="EXPIRED"))
    assert not A.is_resolved(plan("2024-01-01T00:00:00+00:00", None, status="AMBIGUOUS"))
    assert not A.is_resolved(plan("2024-01-01T00:00:00+00:00", None, status="UNFILLED", state="WAITING"))
    assert not A.is_resolved(plan("2024-01-01T00:00:00+00:00", None, status="ACTIVE"))


def test_weeks_start_on_monday_utc():
    mon = A.epoch("2024-01-01T00:00:00+00:00")           # a Monday
    assert A.week_of(mon - 1) + 1 == A.week_of(mon) == A.week_of(mon + 7 * 86400 - 1) == A.week_of(mon + 7 * 86400) - 1


def test_liquidity_groups_and_labels():
    assert [A.liquidity_group(x) for x in (0, 49.9e6, 50e6, 99e6, 100e6, 499e6, 500e6, 9e9, None)] == \
        ["under 50M", "under 50M", "50M-100M", "50M-100M", "100M-500M", "100M-500M", "500M and more", "500M and more", None]
    assert A.label(19, 0.5, 0.9) == "LUCK — not read"
    assert A.label(20, 0.1, 0.9) == "POSITIVE · THIN" and A.label(100, 0.1, 0.9) == "POSITIVE"
    assert A.label(150, -0.9, -0.1) == "NEGATIVE" and A.label(150, -0.1, 0.1) == "CANNOT SEPARATE" and A.label(150, 0.0, 0.4) == "CANNOT SEPARATE"
    assert A.label(150, None, None) == "CANNOT SEPARATE"


def test_max_drawdown_is_the_deepest_fall_from_an_earlier_high():
    assert A.max_drawdown([1, 1, -1, -1, -1, 2]) == -3.0
    assert A.max_drawdown([-1, -1]) == -2.0 and A.max_drawdown([1, 2]) == 0.0 and A.max_drawdown([]) == 0.0


def test_a_cell_is_net_of_cost_split_by_period_and_clustered_by_week():
    ps = [plan("2023-08-28T00:00:00+00:00", 2.5), plan("2023-08-29T00:00:00+00:00", -1.0), plan("2023-09-04T00:00:00+00:00", -1.0, cost=0.3),
          plan("2023-09-12T00:00:00+00:00", 0.02)]
    c = A.cell("x", A.rows_of(ps))
    assert c["n"] == 4 and c["weeks"] == 3
    assert c["mean_gross"] == pytest.approx(0.13) and c["mean_cost"] == pytest.approx(0.225) and c["mean_net"] == pytest.approx(0.13 - 0.225)
    assert c["train_n"] == 2 and c["train_net"] == pytest.approx(0.55) and c["validate_n"] == 2 and c["validate_net"] == pytest.approx((-1.3 - 0.18) / 2)
    assert c["win_share"] == 0.25                      # +0.02 gross is not a win by the engine's rule (> 0.05)
    assert c["total_net"] == pytest.approx(0.52 - 0.9) and c["label"] == "LUCK — not read"
    assert A.epoch("2023-09-01T00:00:00+00:00") == TRAIN_END
    one_week = A.cell("y", A.rows_of([plan("2024-01-01T00:00:00+00:00", 1.0)] * 30))
    assert one_week["net_lo"] is None and one_week["label"] == "CANNOT SEPARATE · THIN"       # one week is one draw: no interval


def test_the_interval_is_seeded_by_the_cell_name_and_reproducible():
    rng = np.random.default_rng(1)
    ps = [plan((datetime(2022, 1, 3, tzinfo=UTC) + timedelta(days=int(d))).isoformat(), float(r)) for d, r in zip(rng.integers(0, 700, 300), rng.normal(0.3, 1, 300))]
    a, b, c = A.cell("k", A.rows_of(ps)), A.cell("k", A.rows_of(ps)), A.cell("other", A.rows_of(ps))
    assert (a["net_lo"], a["net_hi"]) == (b["net_lo"], b["net_hi"]) != (c["net_lo"], c["net_hi"])
    assert a["net_lo"] < a["mean_net"] < a["net_hi"]


def test_only_owned_plans_are_counted_and_ambiguous_ones_stay_apart():
    t = "2024-03-05T10:00:00+00:00"
    ps = [plan(t, 2.5), plan(t, -1.0), plan(t, 2.5, owned=False), plan(t, None, status="AMBIGUOUS"), plan(t, None, status="UNFILLED", state="WAITING"),
          plan(t, None, status="ACTIVE"), plan(t, -1.0, direction="BUY", regime="TRENDING_UP", symbol="SOLUSDT", group="under 50M")]
    tb = A.tables(ps)
    assert tb["owned_plans"] == 6 and tb["not_owned_plans"] == 1 and tb["resolved"] == 3
    assert tb["by_status"] == {"RESOLVED": 3, "AMBIGUOUS": 1, "UNFILLED": 1, "OPEN AT THE END OF THE PIECE": 1}
    a1, a2, a3 = (tb["answers"][k] for k in ("A1", "A2", "A3"))
    assert a1["cell"]["cell"] == "BTC+ETH | PULLBACK_LIMIT | SELL" and a1["cell"]["n"] == 2 and a1["cell"]["mean_net"] == pytest.approx(0.55)
    assert a1["worst_case"]["n"] == 3 and a1["worst_case"]["ambiguous_added"] == 1 and a1["worst_case"]["mean_net"] == pytest.approx((2.3 - 1.2 - 1.2) / 3)
    assert a2["cell"]["cell"] == "BTC+ETH+SOL | PULLBACK_LIMIT | BUY | TRENDING_UP" and a2["cell"]["n"] == 1
    assert a3["cell"]["n"] == 3
    names = [c["cell"] for v in tb["tables"].values() for c in v]
    assert len(names) == len(set(names)) == tb["cells"]                    # every declared cell once
    by = {c["cell"]: c for v in tb["tables"].values() for c in v}
    assert by["500M and more | all"]["n"] == 2 and by["under 50M | all"]["n"] == 1 and by["SOLUSDT | all"]["n"] == 1
    assert by["BTC+ETH+SOL | PULLBACK_LIMIT | SELL | 2024"]["n"] == 2 and by["BTC+ETH | PULLBACK_LIMIT | SELL | ASIA"]["n"] == 2


def test_a_piece_file_outside_the_sample_is_refused(tmp_path):
    d = {"i": 3, "own_from": "x", "own_to": "y", "start": "s", "end": "e", "refused": {}, "coverage": {}, "seconds": 1, "calls": [], "plans": []}
    (tmp_path / "piece_0003.json").write_text(json.dumps(d))
    with pytest.raises(ValueError, match="not a piece of this sample"):
        A.load(str(tmp_path))


def test_the_accounting_names_what_the_engine_refused_to_run():
    split = {"search_from": "2021-01-01T00:00:00+00:00", "search_to": "2021-01-08T00:00:00+00:00", "holdout_to": "2021-01-09T18:00:00+00:00", "holdout_spent": False}
    loaded = {"pieces": [{"i": 0, "refused": {"SOLUSDT:5m": {"n": 2, "first": []}}, "seconds": 10}],
              "calls": [{"i": 0, "own_from": "2021-01-02T00:00:00+00:00", "symbols": ["BTCUSDT", "ETHUSDT"], "run_status": "COMPLETE", "reason": "", "watch_agrees": True,
                         "split": split, "assumptions": {"spread_bps": 5.0}},
                        {"i": 0, "own_from": "2021-01-02T00:00:00+00:00", "symbols": ["SOLUSDT"], "run_status": "NOT_RUNNABLE", "reason": "coverage not VALIDATED for SOLUSDT:5m GAPPED",
                         "watch_agrees": None, "split": {}, "assumptions": {}}],
              "plans": [{"owned": True, "n": {"4h": 70}, "ctx_at_step": True, "metrics_at_step": True}]}
    acc = A.accounting(loaded)
    assert acc["per_pair"]["BTCUSDT"]["owned_days"] == 5 and acc["per_pair"]["SOLUSDT"]["owned_days"] == 0
    assert acc["per_pair"]["SOLUSDT"]["not_runnable"] == [{"own_from": "2021-01-02", "reason": "coverage not VALIDATED for SOLUSDT:5m GAPPED"}]
    assert acc["watch_agrees_in_every_complete_call"] and not acc["holdout_flag_spent_in_any_call"] and acc["walk_is_80_percent_of_range_in_every_call"]
    assert acc["candles_refused_by_the_engine"] == {"SOLUSDT:5m": 2} and acc["as_of_4h_candles_at_owned_plans"] == [70, 70]


def test_no_market_file_after_2025_08_is_on_disk():
    raw = os.path.join(ROOT, "data", "raw")
    if not os.path.isdir(raw):
        pytest.skip("no market files here")
    late = [f for _, _, fs in os.walk(raw) for f in fs if re.search(r"-(2025-(09|1[0-2])|202[6-9]-\d\d)\.zip$", f)]
    assert late == []

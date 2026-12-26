"""End to end on a seeded random walk (no edge by construction): the pipeline is deterministic, counts add up, the matched
baseline is drawn K times per trade, and nothing is found where nothing exists."""
import numpy as np
import pytest

from p1 import fills
from p1.study import Ctx, detect, evaluate, run_combo

from conftest import random_walk_m1


@pytest.fixture(scope="module")
def ctx():
    m1 = random_walk_m1(450 * 1440, seed=42, vol=0.0007)
    return Ctx("BTCUSDT", "M15", m1=m1)


@pytest.mark.parametrize("study,value", [("swing", 5), ("zigzag", 2.0), ("fib", 5)])
def test_pipeline_is_deterministic_and_counts_add_up(ctx, cfg, study, value):
    plans, info = detect(ctx, study, value)
    a = evaluate(ctx, study, 0, plans, "TRAIN", cfg)
    b = evaluate(ctx, study, 0, plans, "TRAIN", cfg)
    a.pop("sim_seconds"), b.pop("sim_seconds")
    assert a == b                                                   # same seed -> the same numbers, to the last digit
    sc = a["status_counts"]
    assert a["n"] == sc["SL"] + sc["TP2"] + sc["EXPIRED"] and a["n"] > 50
    assert a["n_plans_judged"] == sum(sc.values())
    assert a["exits"] == {"SL": sc["SL"], "TP2": sc["TP2"], "EXPIRED": sc["EXPIRED"]}
    assert a["baseline"]["draws"] == cfg["baseline_k"] * a["n"]     # K draws for every resolved real trade
    assert sum(a["baseline"]["status_counts"].values()) == a["baseline"]["draws"]
    assert a["n_matched"] <= a["n"] and sum(c["n"] for c in a["cells"].values()) == a["n"]
    assert a["net1"][0] < a["gross"][0] and a["net2"][0] < a["net1"][0]          # costs only ever subtract; double cost subtracts more
    assert a["gross"][0] - a["net2"][0] == pytest.approx(2 * (a["gross"][0] - a["net1"][0]))
    assert abs(a["t_diff1"]) < 4.0                                  # a random walk: real plans do not beat matched random plans
    for c in a["cells"].values():
        assert (c["read"] == "CANNOT SEPARATE") == (c["n"] < 20)
    assert sc["CENSORED"] >= 0 and info["detected"] >= a["n_plans_judged"]


def test_other_segments_are_empty_on_a_grid_that_does_not_reach_them(ctx, cfg):
    plans, _ = detect(ctx, "swing", 5)
    for seg in ("VALIDATE", "HOLDOUT"):
        r = evaluate(ctx, "swing", 0, plans, seg, cfg)
        assert r["n"] == 0 and r["n_plans_judged"] == 0 and r["baseline"]["draws"] == 0


def test_a_plan_whose_horizon_passes_the_segment_end_is_censored(ctx, cfg):
    plans, _ = detect(ctx, "swing", 5)
    r = evaluate(ctx, "swing", 0, plans, "TRAIN", cfg)
    last = max(p["j"] for p in plans if p["recordable"])
    b = ctx.bars
    # the newest plans cannot finish inside the stored data: they must be CENSORED, not judged on a shorter horizon
    late = [p for p in plans if p["recordable"] and int(b.m1_index_of_close(p["j"])) + p["horizon"] * b.tf_min > ctx.m1.n]
    assert (last in [p["j"] for p in late]) == (len(late) > 0)
    assert r["status_counts"]["CENSORED"] == len(late)


def test_run_combo_shapes(cfg):
    m1 = random_walk_m1(450 * 1440, seed=43, vol=0.0007)
    out = run_combo("fib", "ETHUSDT", "H1", cfg, ctx=Ctx("ETHUSDT", "H1", m1=m1))
    assert [v["value"] for v in out["variants"]] == [5, 3, 8] and out["selected_index"] in (0, 1, 2)
    assert out["VALIDATE"]["n"] == 0 and out["verdict"]["verdict"] == "CANNOT SEPARATE"
    assert out["prefix_check_real_bars"]["plans_differ"] == 0

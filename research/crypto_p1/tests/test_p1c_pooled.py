"""P1c (P1C_PROTOCOL.md): the pooled reading over the replication assets.

- BTC / ETH / SOL can never enter a pool, and nothing undeclared can;
- the cluster is the UTC week ACROSS assets: twelve assets that move together are not twelve samples;
- the verdict is P1's rule on the pooled numbers, and a pool under 20 trades cannot be separated;
- the twelve assets and their order are the protocol's, and they do not move a P1 seed;
- an asset whose archive is not complete is dropped and named; none is added;
- only H1 and H4, only the study versions P1 gave a verdict, and nothing after 2025-08 can be asked for.
"""
import os

import numpy as np
import pytest

from p1.common import ALL_SYMBOLS, P1C_SYMBOLS, ROOT, SYMBOLS, load_config
from p1.costs import cost_bps
from p1.pooled import NEED, check_pool, pool
from p1.stats import boot_mean_ci, boot_mean_ci_cluster, verdict

CFG = {"bootstrap_resamples": 1000, "base_seed": 7, "min_n_verdict": 20, "judge_n": 100}


def trades(net1, weeks, cost=0.1, base=None):
    net1 = np.asarray(net1, dtype=np.float64)
    base = np.zeros_like(net1) if base is None else np.asarray(base, dtype=np.float64)
    return {"gross": net1 + cost, "net1": net1, "net2": net1 - cost, "base_net1": base, "base_net2": base - cost, "base_gross": base + cost,
            "base_n": np.full(net1.size, 20.0), "week": np.asarray(weeks, dtype=np.float64)}


def test_the_origin_assets_and_undeclared_assets_cannot_enter_a_pool():
    assert check_pool(P1C_SYMBOLS) == P1C_SYMBOLS
    for s in SYMBOLS:
        with pytest.raises(ValueError, match="cannot be pooled"):
            check_pool(("BNBUSDT", s))
        with pytest.raises(ValueError, match="cannot be pooled"):
            pool({"BNBUSDT": trades([0.1], [1]), s: trades([0.1], [1])}, 1, "H1", CFG)
    with pytest.raises(ValueError, match="not a declared P1c asset"):
        check_pool(("BNBUSDT", "PEPEUSDT"))
    with pytest.raises(ValueError, match="twice"):
        check_pool(("BNBUSDT", "BNBUSDT"))


def test_the_week_cluster_spans_assets():
    rng = np.random.default_rng(3)
    a, b = trades(rng.normal(0.1, 1, 60), np.repeat(np.arange(100, 130), 2)), trades(rng.normal(0.1, 1, 45), np.repeat(np.arange(115, 130), 3))
    p = pool({"BNBUSDT": a, "XRPUSDT": b}, 2, "H4", CFG)
    assert p["n"] == 105 and p["n_weeks"] == 30                       # 30 weeks, NOT 30 + 15: a week both assets traded in is ONE cluster
    x, wk = np.concatenate([a["net1"], b["net1"]]), np.concatenate([a["week"], b["week"]]).astype(np.int64)
    assert tuple(p["net1"]) == boot_mean_ci_cluster(x, wk, p["seed"] + [3], 1000)
    assert p["net1"][0] == pytest.approx(float(x.mean())) and p["cluster"].startswith("UTC week")
    assert p["seed"][2] == 900 and all(ALL_SYMBOLS.index(s) != 900 for s in ALL_SYMBOLS)      # no per-asset run shares the pool's random stream


def test_twelve_assets_that_move_together_are_not_twelve_samples():
    rng = np.random.default_rng(5)
    one = trades(rng.normal(0.15, 1.0, 104), np.arange(2800, 2904))    # one trade a week for two years
    alone = pool({"BNBUSDT": one}, 3, "H1", CFG)
    twelve = pool({s: {k: v.copy() for k, v in one.items()} for s in P1C_SYMBOLS}, 3, "H1", CFG)
    assert twelve["n"] == 12 * 104 and twelve["n_weeks"] == 104
    assert twelve["net1"] == pytest.approx(alone["net1"])              # twelve copies of the same weeks carry the evidence of ONE
    naive = boot_mean_ci(np.tile(one["net1"], 12), [1], 1000)          # what counting trades instead of weeks would claim
    assert (twelve["net1"][2] - twelve["net1"][1]) > 3 * (naive[2] - naive[1])


def test_the_verdict_is_p1s_rule_on_the_pooled_numbers_and_a_small_pool_cannot_be_separated():
    rng = np.random.default_rng(9)
    good = {s: trades(rng.normal(0.8, 0.5, 60), rng.integers(2800, 2904, 60), base=rng.normal(0.0, 0.5, 60)) for s in P1C_SYMBOLS[:4]}
    p = pool(good, 4, "H4", CFG)
    assert p["verdict"] == verdict(p["n"], p["gross"], p["net1"], p["net2"], p["diff1"], 20, 100)
    assert p["verdict"]["verdict"] == "ROBUST (provisional)" and p["candidate_for_holdout"] is True
    assert p["assets_net1_positive"] == 4 and p["assets_with_a_trade"] == 4 and p["n_matched"] == 240
    flat = pool({s: trades(rng.normal(0.0, 1.0, 80), rng.integers(2800, 2904, 80)) for s in P1C_SYMBOLS[:4]}, 4, "H4", CFG)
    assert flat["verdict"]["verdict"] == "NOT ROBUST" and flat["candidate_for_holdout"] is False
    small = pool({"BNBUSDT": trades([1.0] * 9, range(9)), "XRPUSDT": trades([1.0] * 10, range(10))}, 4, "H4", CFG)
    assert small["n"] == 19 and small["verdict"]["verdict"] == "CANNOT SEPARATE" and small["candidate_for_holdout"] is False
    none = pool({"BNBUSDT": trades([], []), "XRPUSDT": trades([], [])}, 4, "H4", CFG)
    assert none["n"] == 0 and none["net1"] == [None, None, None] and none["verdict"]["verdict"] == "CANNOT SEPARATE" and none["assets_with_a_trade"] == 0
    mixed = pool({"BNBUSDT": trades([0.5] * 30, range(30)), "XRPUSDT": trades([-0.5] * 30, range(30)), "ADAUSDT": trades([], [])}, 4, "H1", CFG)
    assert (mixed["assets_net1_positive"], mixed["assets_with_a_trade"], mixed["assets_n20"], mixed["assets_n20_net1_positive"]) == (1, 2, 2, 1)
    assert set(NEED) <= set(trades([0.1], [1]))


def test_the_twelve_assets_are_the_protocols_in_its_order_and_move_no_p1_seed():
    assert ALL_SYMBOLS[:3] == SYMBOLS == ("BTCUSDT", "ETHUSDT", "SOLUSDT") and ALL_SYMBOLS[3:] == P1C_SYMBOLS
    assert len(P1C_SYMBOLS) == 12 == len(set(P1C_SYMBOLS)) and not set(P1C_SYMBOLS) & set(SYMBOLS)
    text = open(os.path.join(ROOT, "P1C_PROTOCOL.md")).read()
    flat = " ".join(text.split())
    assert ", ".join(P1C_SYMBOLS) in flat                               # the code's list IS the declared list, in the declared order
    assert "BEFORE any P1c file was downloaded" in text and "NOT pooled in" in text and "UTC week across all assets" in text


def test_an_asset_with_an_incomplete_archive_is_dropped_and_named_and_none_is_added():
    from p1.p1c import complete_assets
    months = ["2020-09", "2020-10", "2020-11"]
    files = [{"symbol": s, "month": m, "status": "OK"} for s in P1C_SYMBOLS for m in months]
    files = [f for f in files if not (f["symbol"] == "XRPUSDT" and f["month"] == "2020-10")]            # a month that is not there
    for f in files:
        if f["symbol"] == "TRXUSDT" and f["month"] == "2020-11":
            f["status"] = "CHECKSUM_MISMATCH"
    files.append({"symbol": "PEPEUSDT", "month": "2020-09", "status": "OK"})                             # a receipt line for an undeclared pair
    kept, dropped = complete_assets({"files": files}, months)
    assert kept == [s for s in P1C_SYMBOLS if s not in ("XRPUSDT", "TRXUSDT")] and "PEPEUSDT" not in kept
    assert "NOT IN THE RECEIPT" in dropped["XRPUSDT"] and "CHECKSUM_MISMATCH" in dropped["TRXUSDT"] and set(dropped) == {"XRPUSDT", "TRXUSDT"}


def test_p1c_runs_h1_and_h4_only_the_studies_p1_judged_and_the_p1_costs():
    from p1.detectors2 import STUDY_TFS
    from p1.p1c import P1C_TFS, SPREAD_BPS, STUDIES, cells, p1c_config
    from p1.study import STUDY_IDX
    assert P1C_TFS == ("H1", "H4") and set(STUDIES) == set(STUDY_IDX) and len(STUDIES) == 12
    cs = cells()
    assert len(cs) == 20 and all(tf in ("H1", "H4") for _, tf in cs) and all(tf in STUDY_TFS.get(s, ("H1", "H4")) for s, tf in cs)
    base, cfg = load_config(), p1c_config()
    assert base["spread_bps"] == {"BTCUSDT": 1, "ETHUSDT": 1, "SOLUSDT": 2}                              # P1's file is not touched
    assert {k: v for k, v in cfg.items() if k != "spread_bps"} == {k: v for k, v in base.items() if k != "spread_bps"}
    assert SPREAD_BPS == {s: 2 for s in P1C_SYMBOLS} and cfg["spread_bps"] == {**base["spread_bps"], **SPREAD_BPS}
    assert cost_bps("STOP", "SL", "DOGEUSDT", cfg) == cost_bps("STOP", "SL", "SOLUSDT", base) == 29
    with pytest.raises(ValueError):
        cost_bps("STOP", "SL", "DOGEUSDT", base)                                                         # without the declared assumption nothing is assumed


def test_the_p1c_downloader_cannot_ask_for_a_holdout_month_and_keeps_the_p1_receipt():
    from p1 import download
    assert download.month_list()[-1] == (2025, 8) and download.month_list()[0] == (2020, 9) and len(download.month_list()) == 60
    with pytest.raises(RuntimeError, match="HOLDOUT GUARD"):
        download.fetch_one("spot", "BNBUSDT", 2025, 9, None)             # raises before any network call
    with pytest.raises(SystemExit, match="verify-name"):
        download.main(["download.py", "spot", "--symbols", "BNBUSDT"])   # the receipt of BTC / ETH / SOL is never overwritten


def test_the_written_summary_agrees_with_itself_and_with_the_per_asset_reports():
    """Reads the committed P1c reports (no market file is needed)."""
    import json
    from p1.common import REPORTS
    from p1.p1c import STUDIES, cells
    path = os.path.join(REPORTS, "p1c_summary.json")
    if not os.path.exists(path):
        pytest.skip("P1c was not run")
    s = json.load(open(path))
    assert s["holdout"] == "FINAL HOLDOUT 2025-09..2026-11 NOT READ" and s["protocol_written_utc"] < s["generated_utc"]
    assert not set(s["assets_run"]) & set(SYMBOLS) and s["assets_run"] == [a for a in P1C_SYMBOLS if a in s["assets_run"]]
    assert [(c["study"], c["tf"]) for c in s["cells"]] == [x for x in cells() if x[0] not in s["studies_not_run"]] and s["pooled_cells_read"] == len(s["cells"])
    assert s["candidates_for_holdout"] == [f"{c['study']} {c['tf']}" for c in s["cells"] if c["verdict"]["verdict"].startswith("ROBUST")]
    counts, differ = {}, 0
    for study in STUDIES:
        if study in s["studies_not_run"]:
            continue
        rep = json.load(open(os.path.join(REPORTS, f"p1c_{study}.json")))
        assert rep["symbols"] == s["assets_run"] and rep["holdout"] == s["holdout"] and set(rep["timeframes"]) <= {"H1", "H4"}
        assert rep["config"]["spread_bps"]["BNBUSDT"] == 2 and rep["config"]["variants"][study] == load_config()["variants"][study]      # the family P1 declared, nothing added
        for tf in rep["timeframes"]:
            ok = [c for c in rep["combos"] if c["tf"] == tf and not c.get("error")]
            cell = [c for c in s["cells"] if c["study"] == study and c["tf"] == tf][0]
            assert cell["n"] == sum(c["VALIDATE"]["n"] for c in ok) and cell["assets"] == [c["symbol"] for c in ok]
            assert cell["per_asset"] == {c["symbol"]: {"n": c["VALIDATE"]["n"], "mean_net1": pytest.approx(c["VALIDATE"]["net1"][0]), "mean_gross": pytest.approx(c["VALIDATE"]["gross"][0])} for c in ok}
            for c in ok:
                counts[c["verdict"]["verdict"]] = counts.get(c["verdict"]["verdict"], 0) + 1
                differ += (c.get("prefix_check_real_bars") or {}).get("plans_differ", 0)
                assert c["VALIDATE"]["segment"] == "VALIDATE" and c["selected_value"] in rep["config"]["variants"][study]["values"]
    assert counts == s["per_asset_verdict_counts"] and differ == 0          # and no detection changed when later bars were added
    md = open(os.path.join(REPORTS, "p1c_summary.md")).read()
    assert "NOT READ" in md and ("CANDIDATES for the one-time holdout read: " + (", ".join(s["candidates_for_holdout"]) or "NONE")) in md

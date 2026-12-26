"""P1d — the tests that call the Crypto Hunter engine itself (they need SQLAlchemy, which the research interpreter does not have).

Run from research/crypto_p1 with the APPLICATION's interpreter, never as part of the repository's suite:
    BB_DATABASE_URL=sqlite:// PYTHONDONTWRITEBYTECODE=1 /home/user/.venv-app/bin/python -m pytest -q -p no:cacheprovider tests_engine

All candles here are MADE UP (a seeded random walk). They show that
- WATCHING the engine's replay changes nothing: the same call without the watch returns the same summary and the same trades;
- every plan the function built is seen, with the market context and metrics of its own step;
- one call for three pairs and separate calls per pair give the same plans (the function treats pairs independently);
- a gap, and a zero-volume 5m candle (which the engine's ingest refuses), make the engine itself answer NOT_RUNNABLE for that pair
  only — nothing is patched and the other pairs still run;
- the function's own holdout flag is never spent and the walked window is the first 80 % of the range.
"""
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

pytest.importorskip("sqlalchemy")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))                                    # research/crypto_p1
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(HERE))))  # the repository (for the engine)
os.environ.setdefault("BB_DATABASE_URL", "sqlite://")

from p1 import p1d_replay as R  # noqa: E402

UTC = timezone.utc
NOW = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)
FIRST = R.SEARCH_START


@pytest.fixture(scope="module")
def world():
    cfg, urule = R.load_engine_config()
    store = R.synthetic_store(days=13, seed=7, vol=0.003)
    piece = R.schedule(FIRST, FIRST + timedelta(days=13), own_days=2, lead_days=0, runout_days=0)[0]
    return cfg, urule, store, piece


def key(p):
    return (p["symbol"], p["family"], p["direction"], p["created"], p["entry"], p["sl"], p["tp2"], p["status"], p["exit_kind"], p["result_r"], p["cost_r"])


@pytest.fixture(scope="module")
def joint(world):
    cfg, urule, store, piece = world
    return R.run_piece(piece, store, cfg, urule, NOW)


def test_watching_changes_nothing_and_misses_nothing(world, joint):
    from sqlalchemy.orm import Session

    import cryptohunter.replay as rp

    cfg, urule, store, piece = world
    eng = R.new_db()
    with Session(eng) as db:                                     # the same piece, the engine called bare: no watch at all
        R.fill_db(db, piece, store, NOW)
        bare = rp.replay(db, list(R.SYMBOLS), piece["start"], piece["end"], cfg, urule, NOW, spend_holdout=False)
        bare_search, bare_trades, bare_split = bare.results["search"], list(bare.trades), dict(bare.split)
    call = joint["calls"][0]
    assert len(joint["calls"]) == 1 and call["run_status"] == "COMPLETE" and call["watch_agrees"] is True
    assert call["function_search"] == bare_search and bare_search["plans"] >= 10 and bare_search["resolved"] >= 5      # the made-up market does produce plans
    assert len(joint["plans"]) == bare_search["plans"] == len(bare_trades)
    for mine, theirs in zip(joint["plans"], bare_trades):       # the function's own trade list, row for row
        assert (mine["symbol"], mine["family"], mine["direction"], mine["created"], mine["entry"], mine["sl"], mine["tp2"], mine["status"], mine["exit_kind"],
                mine["result_r"]) == (theirs["symbol"], theirs["family"], theirs["direction"], theirs["created"], theirs["entry"], theirs["sl"], theirs["tp2"],
                                      theirs["status"], theirs["exit"], theirs["result_r"])
    assert bare_split["holdout_spent"] is False and call["split"] == bare_split
    assert rp.Plan.__name__ == "Plan" and rp.compute_metrics.__module__ == "cryptohunter.families" and rp.market_context.__module__ == "cryptohunter.market"   # the watch is gone after the call


def test_every_plan_carries_the_context_and_metrics_of_its_own_step(joint):
    assert joint["plans"]
    for p in joint["plans"]:
        assert p["ctx_at_step"] is True and p["metrics_at_step"] is True
        assert p["regime"] in ("TRENDING_UP", "TRENDING_DOWN", "RANGE") and p["cost_r"] is not None and p["cost_r"] <= 0.35
        assert not (p["direction"] == "BUY" and p["regime"] == "TRENDING_DOWN") and not (p["direction"] == "SELL" and p["regime"] == "TRENDING_UP")
        assert p["owned"] is True and p["window"] == "search" and p["n"]["4h"] >= 60


def test_the_walked_window_is_the_first_80_percent_and_no_holdout_is_spent(world, joint):
    _, _, _, piece = world
    s = joint["calls"][0]["split"]
    assert s["holdout_spent"] is False and s["holdout_refused"] == ""
    assert datetime.fromisoformat(s["search_from"]) == piece["start"] and datetime.fromisoformat(s["search_to"]) == piece["walk_to"]
    assert datetime.fromisoformat(s["holdout_to"]) == piece["end"]
    assert max(p["created"] for p in joint["plans"]) < piece["walk_to"].isoformat()


def test_separate_calls_per_pair_give_the_same_plans(world, joint):
    cfg, urule, store, piece = world
    split = R.run_piece(piece, store, cfg, urule, NOW, split_calls=True)
    assert [c["symbols"] for c in split["calls"]] == [["BTCUSDT", "ETHUSDT"], ["SOLUSDT"]] and all(c["run_status"] == "COMPLETE" for c in split["calls"])
    assert sorted(key(p) for p in split["plans"]) == sorted(key(p) for p in joint["plans"])


def _without(store, symbol, tf, index, zero_volume=False):
    """A copy of the made-up store with one candle removed, or with its volume set to zero."""
    out = R.Store()
    for (sym, t), ts in store.t.items():
        c, nt = store.cols[(sym, t)], store.nt[(sym, t)]
        rows = []
        for k in range(len(ts)):
            hit = (sym, t) == (symbol, tf) and k == index
            if hit and not zero_volume:
                continue
            v = 0.0 if hit else c["v"][k]
            rows.append((ts[k], c["o"][k], c["h"][k], c["l"][k], c["c"][k], v, c["qv"][k], nt[k], c["tbb"][k], c["tbq"][k]))
        out.add(sym, t, rows)
    return out


@pytest.mark.parametrize("zero_volume", [False, True])
def test_a_gap_or_a_refused_candle_stops_that_pair_only_by_the_engines_own_rule(world, zero_volume):
    cfg, urule, store, piece = world
    hurt = _without(store, "SOLUSDT", "5m", 288 * 11 + 7, zero_volume)          # one 5m candle inside the walked days
    res = R.run_piece(piece, hurt, cfg, urule, NOW)
    assert res["coverage"]["SOLUSDT:5m"]["status"] == "GAPPED" and res["coverage"]["BTCUSDT:5m"]["status"] == "VALIDATED"
    assert bool(res["refused"]) is zero_volume                                   # the zero-volume candle was REFUSED by the engine's ingest
    if zero_volume:
        assert "zero volume" in res["refused"]["SOLUSDT:5m"]["first"][0]
    by = {tuple(c["symbols"]): c for c in res["calls"]}
    assert by[("BTCUSDT", "ETHUSDT")]["run_status"] == "COMPLETE" and by[("SOLUSDT",)]["run_status"] == "NOT_RUNNABLE"
    assert "coverage not VALIDATED" in by[("SOLUSDT",)]["reason"] and "SOLUSDT:5m GAPPED" in by[("SOLUSDT",)]["reason"]
    assert all(p["symbol"] != "SOLUSDT" for p in res["plans"])


def test_a_gap_in_a_witness_stops_everything(world):
    cfg, urule, store, piece = world
    res = R.run_piece(piece, _without(store, "BTCUSDT", "1h", 24 * 5), cfg, urule, NOW)
    assert [c["run_status"] for c in res["calls"]] == ["NOT_RUNNABLE", "NOT_RUNNABLE"] and res["plans"] == []

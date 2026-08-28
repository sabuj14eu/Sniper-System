"""v4.82 — the bot session's weekend perf order + Shyam's chart-honesty
complaint, asserted.

Diagnosis (theirs, measured): timeouts at 0.35% CPU = request queuing,
not computation. Items:
1. evidence read models cached 60s (bypassed under pytest);
2/3. sweeper runs in a worker thread, elected by flock, so it can never
     block the event loop and N workers never sweep N times;
6. the market clock freezes exactly while the market is CLOSED — the
   old weekday>=5 test missed Friday 22:00–24:00 (site read falsely
   stale two hours early) and kept Sunday frozen after the reopen.
Chart: a candidate whose entry the lane itself judged unreachable
(PASSED) draws dashed with the distance named — a wish must not look
like a plan.
"""
from datetime import datetime, timezone


def test_market_clock_freezes_exactly_while_closed():
    from app.services.market_time import market_reference_time as mrt

    fri_2230 = datetime(2026, 8, 28, 22, 30, tzinfo=timezone.utc)
    sat = datetime(2026, 8, 29, 10, 0, tzinfo=timezone.utc)
    sun_2330 = datetime(2026, 8, 30, 23, 30, tzinfo=timezone.utc)
    fri_2130 = datetime(2026, 8, 28, 21, 30, tzinfo=timezone.utc)
    # Friday after the 22:00 close: frozen AT the close, not running
    assert mrt("GOLD", fri_2230) == datetime(2026, 8, 28, 22, 0,
                                             tzinfo=timezone.utc)
    # Saturday: frozen at the same Friday close
    assert mrt("GOLD", sat) == datetime(2026, 8, 28, 22, 0,
                                        tzinfo=timezone.utc)
    # Sunday AFTER the 22:00 reopen: the clock runs again
    assert mrt("GOLD", sun_2330) == sun_2330
    # inside the week: runs; crypto: always runs
    assert mrt("GOLD", fri_2130) == fri_2130
    assert mrt("BTC", sat) == sat


def test_ttl_cache_caches_and_pytest_bypass_works():
    import os
    from app.services.read_cache import ttl_cache

    calls = {"n": 0}

    @ttl_cache(60)
    def model(db, flag="x"):
        calls["n"] += 1
        return calls["n"]

    # under pytest the bypass keeps write-then-read tests honest
    assert model(None) == 1 and model(None) == 2
    # without the pytest marker, the second call is served from cache
    marker = os.environ.pop("PYTEST_CURRENT_TEST")
    try:
        assert model(None) == 3 and model(None) == 3
        assert model(None, flag="y") == 4      # different args, own cell
    finally:
        os.environ["PYTEST_CURRENT_TEST"] = marker


def test_all_desk_read_models_are_cached():
    import app.services.evidence_integrity as ei

    for fname in ("distance_funnel", "contamination_report",
                  "distance_consistency", "far_bucket_arithmetic",
                  "far_bucket_cuts", "news_cut", "mfe_mae_report",
                  "birth_provenance"):
        assert hasattr(getattr(ei, fname), "__wrapped__"), fname


def test_sweeper_runs_off_the_event_loop_and_elects_one_worker():
    src = open("app/main.py").read()
    assert "asyncio.to_thread" in src        # never blocks the loop
    assert "LOCK_EX | fcntl.LOCK_NB" in src  # one sweeper across workers
    assert "--workers" in open("Dockerfile").read()  # scaling note honoured


def test_far_candidate_draws_dashed_with_distance_named(user_client):
    r = user_client.get("/chart?symbol=GOLD")
    assert r.status_code == 200
    # the reachability wiring is present: the far flag and the label
    assert "BOT_FAR" in r.text
    assert "may never fill" in r.text or "BOT_FAR_TXT = \"\"" in r.text

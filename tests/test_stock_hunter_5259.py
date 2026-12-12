"""v5.259 — R2: regime H, the Group D standalone daily plans over the daily history, beside the control H0;
Group D as pre-filters on B0 (regime L). RESEARCH ONLY: no signal, alert or order is ever written.
"""
from __future__ import annotations

import copy
import random
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import pytest

from stockhunter.clock import ET, is_trading_day


def _sessions(n: int, end: date = date(2026, 6, 30)) -> list[date]:
    out, d = [], end
    while len(out) < n:
        if is_trading_day(d):
            out.append(d)
        d -= timedelta(days=1)
    return list(reversed(out))


def _bar(d, o, h, l, c, v=1_000_000):
    from stockhunter.research.daily import DBar
    return DBar(d, o, h, l, c, v)


# ── indicators are causal and equal the production ones ─────────────────────────────────────────────

def test_series_indicators_match_production_and_brute_force():
    from stockhunter.indicators import ema
    from stockhunter.research.daily import _ema, _prior_avg, _rolling_ext, _sma

    rng = random.Random(7)
    vals = [100 + rng.uniform(-5, 5) for _ in range(400)]
    e = _ema(vals, 20)
    s = _sma(vals, 50)
    hi = _rolling_ext(vals, 252, True)
    lo = _rolling_ext(vals, 252, False)
    pa = _prior_avg(vals, 20)
    for i in (19, 49, 120, 251, 252, 399):
        assert e[i] == pytest.approx(ema(vals[:i + 1], 20))
        if i >= 49:
            assert s[i] == pytest.approx(sum(vals[i - 49:i + 1]) / 50)
        assert hi[i] == max(vals[max(0, i - 251):i + 1]) and lo[i] == min(vals[max(0, i - 251):i + 1])
        if i >= 20:
            assert pa[i] == pytest.approx(sum(vals[i - 20:i]) / 20)       # the n BEFORE i, never i itself
    assert e[18] is None and s[48] is None and pa[19] is None


def test_the_faster_bootstrap_draws_the_same_interval():
    from stockhunter.research.stats import block_bootstrap

    rng = random.Random(3)
    days = [date(2026, 1, 1) + timedelta(days=i) for i in range(40)]
    vals, blocks = [], []
    for d in days:
        for _ in range(rng.randint(1, 6)):
            vals.append(rng.gauss(0.05, 1.0))
            blocks.append(d)

    def pooled(values, blks, resamples, seed):                 # the 5.192 implementation, verbatim in effect
        by = {}
        for v, b in zip(values, blks):
            by.setdefault(b, []).append(v)
        keys = sorted(by)
        if len(keys) < 2:
            return None, None, None                                # the 5.192 guard: one session gives no interval
        r = random.Random(seed)
        means = []
        for _ in range(resamples):
            picked = [keys[r.randrange(len(keys))] for _ in keys]
            pool = [v for k in picked for v in by[k]]
            m = sum(pool) / len(pool)
            means.append(0.0 if abs(m) < 1e-9 else m)             # the 5.259 zero tolerance, applied to the old pooling
        means.sort()
        return (round(means[int(0.025 * (len(means) - 1))], 3), round(means[int(0.975 * (len(means) - 1))], 3),
                round(max(sum(1 for m in means if m <= 0) / len(means), 1.0 / (len(means) + 1)), 4))

    assert block_bootstrap(vals, blocks, 500, 11) == pooled(vals, blocks, 500, 11)
    # the review's case: R values at 3 decimals (as net_r is) where a resample mean is exactly 0 in arithmetic
    v4, b4 = [0.2, 0.2, -0.3, -0.1], [date(2026, 1, 2), date(2026, 1, 2), date(2026, 1, 3), date(2026, 1, 1)]
    assert block_bootstrap(v4, b4, 200, 0) == pooled(v4, b4, 200, 0)
    for case in range(400):
        r = random.Random(case)
        ds = [date(2026, 1, 1) + timedelta(days=i) for i in range(r.randint(2, 6))]
        vv = [round(r.choice([-1.0, -0.5, 0.0, 0.5, 1.0, 2.0, r.uniform(-1, 2)]), 3) for _ in range(r.randint(2, 12))]
        bb = [r.choice(ds) for _ in vv]
        assert block_bootstrap(vv, bb, 200, case) == pooled(vv, bb, 200, case), case


# ── the standalone plan on daily bars ────────────────────────────────────────────────────────────────

def _series(rows):
    from stockhunter.research.daily import build_series
    from stockhunter.research.registry import load_registry

    fixed = load_registry()["groups"]["D"]["fixed"]
    return build_series([_bar(*r) for r in rows], fixed)


def _replay(rows, i=0):
    from stockhunter.research.daily import replay
    from stockhunter.research.registry import load_registry

    plan = load_registry()["groups"]["D"]["fixed"]["standalone_plan"]
    s = _series(rows)
    cal = [r[0] for r in rows]
    return replay("X", s, i, plan, {d: k for k, d in enumerate(cal)}, cal)


def test_replay_fills_next_session_only_and_reads_exits_conservatively():
    d = _sessions(10)
    # scan day: high 101, low 99 -> R 2, TP1 103, TP2 105
    t = _replay([(d[0], 100, 101, 99, 100.5), (d[1], 100, 100.9, 99.5, 100)])
    assert not t.entered and t.exit_kind == "UNFILLED"                  # never reached the entry on the next session
    t = _replay([(d[0], 100, 101, 99, 100.5), (d[1], 100.5, 102, 100, 101.8), (d[2], 102, 105.5, 101.5, 105)])
    assert t.entered and t.fill == 101 and t.exit_kind == "TP2" and t.gross_r == 2.0 and t.tp1_reached
    t = _replay([(d[0], 100, 101, 99, 100.5), (d[1], 100.5, 106, 98.5, 99)])
    assert t.exit_kind == "SL" and t.gross_r == -1.0 and t.stop_and_target_same_bar   # stop first inside a bar, counted
    t = _replay([(d[0], 100, 101, 99, 100.5), (d[1], 101.5, 102, 101.2, 101.8), (d[2], 97, 98, 96, 97.5)])
    assert t.gap and t.fill == 101.5 and t.exit_kind == "SL" and t.exit_price == 97 and t.gross_r == -2.25  # gap through the stop: the open
    rows = [(d[0], 100, 101, 99, 100.5)] + [(d[k], 101, 101.5, 100.2, 101.2) for k in range(1, 7)]
    t = _replay(rows)
    assert t.exit_kind == "EXPIRED_MTM" and t.exit_date == d[5] and t.gross_r == 0.1   # 5 sessions from the fill, marked to the close
    t = _replay(rows[:4])
    assert t.exit_kind == "OPEN" and not t.resolved                     # the data ends before the time stop: excluded


def test_the_scans_read_closed_bars_only_and_unknown_is_never_a_pass():
    from stockhunter.research.daily import scans_at
    from stockhunter.research.registry import load_registry

    fixed = load_registry()["groups"]["D"]["fixed"]
    d = _sessions(300)
    up = [(x, 50 + k * 0.1, 50.6 + k * 0.1, 49.6 + k * 0.1, 50.3 + k * 0.1) for k, x in enumerate(d)]
    s = _series(up)
    hits = scans_at(s, 299, fixed, None)
    assert hits[1] and hits[7]                       # a steady rise: Uptrend Filter and Surfers
    assert not hits[5]                               # no benchmark -> RS is UNKNOWN -> False, never a pass
    down = [(x, 80 - k * 0.1, 80.6 - k * 0.1, 79.6 - k * 0.1, 80.3 - k * 0.1) for k, x in enumerate(d)]
    hd = scans_at(_series(down), 299, fixed, None)
    assert not hd[1] and not hd[7] and not hd[2]
    short = _series(up[:100])
    assert not scans_at(short, 99, fixed, None)[1]   # no 200-day average yet: not a pass


# ── the run: plans, control, splits, verdicts, holdout; nothing production is written ────────────────

def _seed_history(db, symbols: dict[str, str], bench: str, n: int = 420):
    from stockhunter.models import ShBar

    days = _sessions(n)
    rng = random.Random(5)
    for sym, kind in list(symbols.items()) + [(bench, "up")]:
        p = 50.0
        for k, d in enumerate(days):
            drift = 0.12 if kind == "up" else 0.0
            o = p + rng.uniform(-0.3, 0.3)
            c = o + drift + rng.uniform(-0.6, 0.6)
            h, l = max(o, c) + rng.uniform(0.1, 0.8), min(o, c) - rng.uniform(0.1, 0.8)
            ts = datetime.combine(d, time(0, 0), tzinfo=ET).astimezone(timezone.utc)
            db.add(ShBar(symbol=sym, tf="1d", ts=ts, open=o, high=h, low=l, close=c, volume=1_000_000 + rng.randint(0, 900_000),
                         source="test-r2"))
            p = c
    db.commit()
    return days


def test_regime_h_runs_d_standalone_beside_the_control_and_writes_research_rows_only(client):
    from stockhunter.models import ShResearchHoldoutSpend, ShResearchRun, ShSignal
    from stockhunter.research.daily import collect, run_h
    from stockhunter.research.registry import load_registry
    from tests.test_stock_hunter_5162 import _db

    db = _db()
    reg = copy.deepcopy(load_registry())
    reg["groups"]["D"]["fixed"]["relative_strength"]["benchmark"] = "R2BENCH"     # a benchmark no other test writes
    syms = {"R2UPA": "up", "R2UPB": "up", "R2FLAT": "flat"}
    days = _seed_history(db, syms, "R2BENCH")
    signals_before = db.query(ShSignal).count()
    vids = ["D1_UPTREND_STANDALONE", "D7_SURFERS_STANDALONE", "D5_RS_STANDALONE"]
    col = collect(db, reg, vids, symbols=list(syms))
    assert col.symbols_with_history == 3 and col.calendar == days
    assert col.trades["D7_SURFERS_STANDALONE"], "a steady rise must give Surfers plans"
    assert all(t.scan_date >= days[259] for ts in col.trades.values() for t in ts)    # the 260-session warm-up
    for ts in col.trades.values():                                                     # one plan per symbol at a time
        by = {}
        for t in ts:
            by.setdefault(t.symbol, []).append(t)
        for lst in by.values():
            for a, b in zip(lst, lst[1:]):
                assert b.session_date > (a.exit_date or a.session_date)
    res = run_h(db, reg, vids, "s5_c0", collected=col, note="test R2")
    assert res["regime"] == "H" and set(res["variants"]) == set(vids)
    assert res["H0"]["train"]["ALL"]["plans"] > 0 and "survivorship" in res["survivorship"]
    for v in res["variants"].values():
        assert v["verdict"]["ALL"]["word"] in ("INCONCLUSIVE", "NO EDGE", "CANDIDATE")
        assert v["cells"]["train"]["SELL"]["n"] == 0                                    # the plan is long-only
    rows = db.query(ShResearchRun).filter(ShResearchRun.run_id.like(f"{res['run_id']}%")).all()
    assert {r.variant for r in rows} == set(vids) | {"H0"} and all(r.regime == "H" for r in rows)
    assert db.query(ShSignal).count() == signals_before                               # nothing production is written
    # the holdout stays sealed unless the validation verdict is CANDIDATE
    res2 = run_h(db, reg, ["D7_SURFERS_STANDALONE"], "s5_c0", collected=col, spend_holdout=True)
    h = res2["variants"]["D7_SURFERS_STANDALONE"]["holdout"]
    if res2["variants"]["D7_SURFERS_STANDALONE"]["verdict"]["ALL"]["word"] != "CANDIDATE":
        assert h["spent"] is False and "sealed" in h["refused"]
        assert db.query(ShResearchHoldoutSpend).filter_by(experiment_id="D7_SURFERS_STANDALONE|H|s5_c0|resolved").count() == 0
    db.close()


def test_the_harness_routes_regime_h_and_refuses_what_it_cannot_run(client):
    from stockhunter.research import harness
    from stockhunter.research.registry import load_registry
    from tests.test_stock_hunter_5162 import _db

    db = _db()
    reg = load_registry()
    now = datetime.now(timezone.utc)
    with pytest.raises(NotImplementedError):
        harness.run(db, reg, ["E3_WITH_TREND"], "s5_c0", now, regime="H")          # only D standalone runs in H
    with pytest.raises(NotImplementedError):
        harness.run(db, reg, ["D1_UPTREND_STANDALONE"], "s5_c0", now, regime="L")  # a standalone plan is not a pre-filter
    db.close()


def test_the_prefilter_reads_the_last_completed_day_before_the_session(client):
    from stockhunter.research.daily import PrefilterCache
    from stockhunter.research.registry import load_registry
    from tests.test_stock_hunter_5162 import _db

    db = _db()
    reg = copy.deepcopy(load_registry())
    reg["groups"]["D"]["fixed"]["relative_strength"]["benchmark"] = "R2BENCH"
    days = _sessions(420)
    pc = PrefilterCache(db, reg)
    assert pc.passes("R2UPA", days[100], 1) == (False, "UNAVAILABLE — 100 completed days, need 260")   # bars on/after the session never count
    ok, why = pc.passes("R2NOBARS", days[300], 7)
    assert not ok and why.startswith("UNAVAILABLE")
    db.close()


def test_r2_has_no_path_to_a_signal_an_alert_or_an_order():
    src = Path(__file__).resolve().parents[1].joinpath("stockhunter/research/daily.py").read_text()
    for banned in ("stockhunter.alerts", "stockhunter.signals", "ShSignal", "ShAlert", "executor", "requests.", "httpx", "telegram"):
        assert banned not in src.split('"""', 2)[2], banned          # code only; the docstring may name what it never does


# ── honesty fixes found in review before the merge ───────────────────────────────────────────────────

def test_a_symbol_without_a_bar_on_its_time_stop_session_is_open_never_marked_to_an_earlier_close():
    from stockhunter.research.daily import replay
    from stockhunter.research.registry import load_registry

    plan = load_registry()["groups"]["D"]["fixed"]["standalone_plan"]
    d = _sessions(10)
    rows = [(d[0], 100, 101, 99, 100.5)] + [(d[k], 101, 101.5, 100.2, 101.2) for k in range(1, 4)]   # data ends at d[3]
    s = _series(rows)
    cal = d                                                   # the calendar goes on to d[9]
    t = replay("X", s, 0, plan, {x: k for k, x in enumerate(cal)}, cal)
    assert t.entered and t.exit_kind == "OPEN" and not t.resolved


def test_todays_unfinished_daily_bar_is_never_read(client):
    from stockhunter.models import ShBar
    from stockhunter.research.daily import load_daily
    from tests.test_stock_hunter_5162 import _db

    db = _db()
    d = date(2026, 3, 10)
    for k, day in enumerate((date(2026, 3, 9), d)):
        db.add(ShBar(symbol="R2PART", tf="1d", ts=datetime.combine(day, time(9, 30), tzinfo=ET).astimezone(timezone.utc),
                     open=10, high=11, low=9, close=10.5, volume=1e6, source="test"))
    db.commit()
    during = datetime.combine(d, time(12, 0), tzinfo=ET).astimezone(timezone.utc)
    after = datetime.combine(d, time(16, 5), tzinfo=ET).astimezone(timezone.utc)
    assert [b.d for b in load_daily(db, "R2PART", now=during)] == [date(2026, 3, 9)]
    assert [b.d for b in load_daily(db, "R2PART", now=after)] == [date(2026, 3, 9), d]
    db.close()


def test_regime_h_stops_before_the_23x5_start_unless_told_and_says_so(client):
    from stockhunter.research.daily import LAST_SESSION_BEFORE_23X5, PrefilterCache, collect
    from stockhunter.research.registry import load_registry
    from tests.test_stock_hunter_5162 import _db

    db = _db()
    reg = copy.deepcopy(load_registry())
    reg["groups"]["D"]["fixed"]["relative_strength"]["benchmark"] = "R2BENCH"
    col = collect(db, reg, ["D7_SURFERS_STANDALONE"], d_to=date(2026, 12, 31), symbols=["R2UPA"], with_control=False)
    assert col.capped_at_23x5 and col.d_to == LAST_SESSION_BEFORE_23X5
    col2 = collect(db, reg, ["D7_SURFERS_STANDALONE"], d_to=date(2026, 12, 31), symbols=["R2UPA"], with_control=False, allow_after_23x5=True)
    assert not col2.capped_at_23x5
    ok, why = PrefilterCache(db, reg).passes("R2UPA", date(2026, 12, 8), 7)
    assert not ok and "23/5" in why
    db.close()


def test_a_missing_time_stop_bar_blocks_the_symbol_only_until_that_session():
    """Review finding 1: an OPEN plan caused by ONE missing bar used to block the symbol to the end of the history."""
    from stockhunter.research.daily import replay
    from stockhunter.research.registry import load_registry

    plan = load_registry()["groups"]["D"]["fixed"]["standalone_plan"]
    d = _sessions(20)
    rows = [(d[0], 100, 101, 99, 100.5)] + [(d[k], 101, 101.5, 100.2, 101.2) for k in range(1, 20) if k != 5]   # d[5] missing
    s = _series(rows)
    t = replay("X", s, 0, plan, {x: k for k, x in enumerate(d)}, d)
    assert t.exit_kind == "OPEN" and t.exit_date is None and t.hold_end == d[5]
    assert (t.exit_date or t.hold_end or d[-1]) == d[5]                      # the busy rule collect() applies


def test_a_benchmark_calendar_hole_inside_the_window_is_never_admitted():
    """Review finding 3: with a benchmark hole, a 20-session window spans 21 exchange days; UNKNOWN is not admitted."""
    from stockhunter.research.daily import admitted_at, universe_rule

    d = _sessions(30)
    cal = [x for k, x in enumerate(d) if k != 15]                            # the benchmark has no bar on d[15]
    rows = [(x, 50, 51, 49, 50.5, 2_000_000) for k, x in enumerate(d) if k != 20]   # the stock misses d[20] instead
    s = _series(rows)
    idx = {x: k for k, x in enumerate(cal)}
    i = len(s.bars) - 1
    assert admitted_at(s, i, universe_rule(), idx, cal) in (True, False)     # without the hole rule it could pass
    assert admitted_at(s, i, universe_rule(), idx, cal, frozenset({d[15]})) is False


# ── 5.260: the backfill that the kernel killed on the box ────────────────────────────────────────────

def test_the_backfill_stops_cleanly_at_its_memory_ceiling(client, monkeypatch):
    """2026-12-07: the whole-batch loop reached 3.0 GB and the kernel killed it and a live uvicorn. Now the
    process stops itself, records INCOMPLETE with the reason, and keeps what it stored."""
    import scripts.stock_hunter_backfill_daily as bf
    from sqlalchemy import func

    from stockhunter.clock import ET, to_et, trading_days_back
    from stockhunter.models import ShDataManifest, ShUniverse
    from stockhunter.provider.base import Bar
    from tests.test_stock_hunter_5162 import _db

    db = _db()
    today = datetime.now(timezone.utc).astimezone(ET).date()
    days = trading_days_back(today, 4)
    newest = db.query(func.max(ShUniverse.session_date)).scalar()
    sd = max(days[-1], newest + timedelta(days=1)) if newest else days[-1]
    db.add(ShUniverse(session_date=sd, symbol="MEMA", admitted=True, name="A"))
    db.commit()

    class P:
        name, feed = "fake", "sip"

        def aggregates_many(self, symbols, tf, start, end):
            return {s: [Bar(s, "1d", datetime.combine(d, time(0, 0), tzinfo=ET).astimezone(timezone.utc), 10, 11, 9, 10.5, 1e6, None, None)
                        for d in days if to_et(start).date() <= d <= to_et(end).date()] for s in symbols}

    monkeypatch.setattr("stockhunter.provider.make_provider", lambda s: P())
    monkeypatch.setattr(bf, "_rss_mb", lambda: 99_999)
    assert bf.main(["--days", "4", "--extra", "", "--chunk-days", "2", "--max-rss-mb", "500"]) == 1
    m = db.query(ShDataManifest).order_by(ShDataManifest.id.desc()).first()
    assert m.status == "INCOMPLETE" and any(f["kind"] == "MEMORY_CEILING" for f in m.received["failed_batches"])
    assert m.received["per_symbol"]["MEMA"]["incomplete_fetch"] is True
    db.query(ShUniverse).filter(ShUniverse.symbol == "MEMA").delete(synchronize_session=False)
    db.commit()
    db.close()


def test_regime_h_stops_itself_at_its_memory_ceiling(client, monkeypatch):
    import stockhunter.research.daily as daily
    from stockhunter.research.registry import load_registry
    from tests.test_stock_hunter_5162 import _db

    db = _db()
    reg = copy.deepcopy(load_registry())
    reg["groups"]["D"]["fixed"]["relative_strength"]["benchmark"] = "R2BENCH"
    monkeypatch.setattr(daily, "rss_mb", lambda: 5000)
    with pytest.raises(daily.MemoryCeiling):
        daily.collect(db, reg, ["D7_SURFERS_STANDALONE"], symbols=["R2UPA"], max_rss_mb=1200)
    db.close()


def test_a_download_that_returns_the_impossible_is_refused_while_small_and_the_scanner_path_is_unchanged():
    """5.260: the backfill call that grew to 3.0 GB. With max_bars the Alpaca download stops on a repeated page token
    or on more bars than the request can hold; without it (the scanner) the loop is as before."""
    import httpx

    from stockhunter.provider.alpaca import AlpacaProvider
    from stockhunter.provider.base import ProviderError

    calls = {"n": 0}

    def looping(request):
        calls["n"] += 1
        bar = {"t": "2026-12-01T05:00:00Z", "o": 1, "h": 2, "l": 0.5, "c": 1.5, "v": 10}
        return httpx.Response(200, json={"bars": {"LOOP": [bar] * 100}, "next_page_token": "same-token"})

    p = AlpacaProvider("k", "s", client=httpx.Client(transport=httpx.MockTransport(looping)), sleep=lambda s_: None)
    start, end = datetime(2026, 12, 1, tzinfo=timezone.utc), datetime(2026, 12, 2, tzinfo=timezone.utc)
    with pytest.raises(ProviderError) as e:
        p.aggregates_many(["LOOP"], "1d", start, end, max_bars=10_000)
    assert e.value.kind == "PAGE_LOOP" and calls["n"] == 2                       # refused on the second page
    calls["n"] = 0
    with pytest.raises(ProviderError) as e:
        p.aggregates_many(["LOOP"], "1d", start, end, max_bars=150)
    assert e.value.kind == "TOO_MANY_BARS" and "LOOP" in e.value.detail
    calls["n"] = 0
    out = p.aggregates_many(["LOOP"], "1d", start, end)                         # the scanner's call: no guard, as before
    assert calls["n"] == 200 and len(out["LOOP"]) == 20_000


def test_the_backfill_isolates_an_anomalous_symbol_and_keeps_the_rest(client, monkeypatch):
    import scripts.stock_hunter_backfill_daily as bf
    from sqlalchemy import func

    from stockhunter.clock import ET, to_et, trading_days_back
    from stockhunter.models import ShBar, ShDataManifest, ShUniverse
    from stockhunter.provider.base import Bar, ProviderError
    from tests.test_stock_hunter_5162 import _db

    db = _db()
    today = datetime.now(timezone.utc).astimezone(ET).date()
    days = trading_days_back(today, 4)
    newest = db.query(func.max(ShUniverse.session_date)).scalar()
    sd = max(days[-1], newest + timedelta(days=1)) if newest else days[-1]
    for sym in ("ANOK", "ANBAD"):
        db.add(ShUniverse(session_date=sd, symbol=sym, admitted=True, name=sym))
    db.query(ShBar).filter(ShBar.symbol.in_(("ANOK", "ANBAD"))).delete(synchronize_session=False)
    db.commit()

    class P:
        name, feed = "fake", "sip"

        def aggregates_many(self, symbols, tf, start, end, max_bars=None):
            if "ANBAD" in symbols:
                raise ProviderError("TOO_MANY_BARS", "ANBAD 99999", "/v2/stocks/bars")
            return {s: [Bar(s, "1d", datetime.combine(d, time(0, 0), tzinfo=ET).astimezone(timezone.utc), 10, 11, 9, 10.5, 1e6, None, None)
                        for d in days if to_et(start).date() <= d <= to_et(end).date()] for s in symbols}

    monkeypatch.setattr("stockhunter.provider.make_provider", lambda s: P())
    assert bf.main(["--days", "4", "--extra", ""]) == 1
    m = db.query(ShDataManifest).order_by(ShDataManifest.id.desc()).first()
    assert m.status == "INCOMPLETE" and [x["symbol"] for x in m.received["anomalous_symbols"]] == ["ANBAD"]
    assert db.query(ShBar).filter(ShBar.symbol == "ANOK", ShBar.tf == "1d").count() == 4     # the honest symbol is stored
    assert db.query(ShBar).filter(ShBar.symbol == "ANBAD").count() == 0
    db.query(ShUniverse).filter(ShUniverse.symbol.in_(("ANOK", "ANBAD"))).delete(synchronize_session=False)
    db.commit()
    db.close()

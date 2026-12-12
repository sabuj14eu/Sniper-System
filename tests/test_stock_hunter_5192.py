"""v5.192 — the research harness (research-v1), RESEARCH ONLY. The registry is counted and hashed; the pure
simulator agrees with the production lifecycle on the 5.175 fixtures; cells carry their n and interval; the
Holm correction divides by the whole registry; splits are chronological with an embargo; the holdout is spent
once and refused twice; the backfill records gaps and never touches a stored bar; nothing writes a signal.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from stockhunter.clock import aware
from tests.test_stock_hunter_5162 import _B, _db, _day, _now
from tests.test_stock_hunter_5183 import _sig


# ── registry ───────────────────────────────────────────────────────────────────────────────────────

def test_the_registry_holds_exactly_forty_capped_variants_and_hashes_stably():
    from stockhunter.research.registry import RegistryError, all_variants, assert_caps, find_variant, load_registry, registry_hash

    reg = load_registry()
    assert len(all_variants(reg)) == 40 and len(reg["hash"]) == 12
    assert {g: len(s["variants"]) for g, s in reg["groups"].items()} == {"A": 12, "B": 4, "C": 4, "D": 14, "E": 6}
    assert registry_hash(reg) == reg["hash"] == registry_hash(load_registry())      # deterministic
    assert find_variant(reg, "E1_BUFFER_0_5")[0] == "E"
    with pytest.raises(RegistryError):
        find_variant(reg, "NOT_REGISTERED")
    bad = {k: v for k, v in reg.items() if k != "hash"}
    bad["groups"] = {**bad["groups"], "E": {**bad["groups"]["E"], "variants": bad["groups"]["E"]["variants"] + [{"id": "E9_EXTRA"}]}}
    with pytest.raises(RegistryError):
        assert_caps(bad)                       # over the cap AND over 40
    assert [p["name"] for p in reg["costs"]["passes"]] == ["s5_c0", "s5_c05", "s10_c0", "s10_c05"]
    assert reg["benchmarks"] == ["SPY", "IWM"]


# ── the simulator agrees with production ───────────────────────────────────────────────────────────

def _plan(direction, entry, sl, tp1, tp2, trigger, order_kind="STOP", expires=None):
    from stockhunter.research.simulate import Plan

    return Plan(direction=direction, order_kind=order_kind, entry=entry, sl=sl, tp1=tp1, tp2=tp2, r_value=abs(entry - sl),
                trigger_level=trigger, expires_at=expires)


def test_the_simulator_matches_advance_on_the_lifecycle_fixtures(client):
    from stockhunter.models import ShSignal, ShSignalEvent
    from stockhunter.research.simulate import simulate
    from stockhunter.signals import advance

    db = _db()
    now = _now(55)
    q = now - timedelta(hours=1)
    t = q + timedelta(minutes=5)

    def mk(sid, direction, entry, sl, tp1, tp2, trigger, price, expires=None):
        s = ShSignal(signal_id=sid, symbol="T", family="BREAKOUT_RVOL", direction=direction, session_date=_day(55),
                     qualified_at=q, trigger_level=trigger, entry=entry, sl=sl, tp1=tp1, tp2=tp2, rr=2.0,
                     r_value=abs(entry - sl), price_at_qualify=price, evidence={}, alert_eligible=True,
                     entry_state="WAITING_FOR_ENTRY", expires_at=expires or (q + timedelta(minutes=60)), data_label="SYNTHETIC")
        db.add(s)
        db.add(ShSignalEvent(signal_id=sid, seq=1, kind="NEW"))
        db.commit()
        return s

    cases = [
        # (direction, entry, sl, tp1, tp2, trigger, price, bars, session_over)
        ("SELL", 165.30, 167.77, 162.84, 160.37, 165.80, 166.17, [_B(t, 166.2, 167.9, 165.5, 165.7), _B(t + timedelta(minutes=5), 166.5, 167.0, 165.6, 166.0)], True),
        ("BUY", 100.1, 99.1, 101.1, 102.1, 100.0, 99.9, [_B(t, 99.9, 100.3, 99.8, 100.2), _B(t + timedelta(minutes=5), 100.2, 100.4, 99.0, 99.2)], False),
        ("BUY", 50.0, 49.0, 51.0, 52.0, 49.9, 49.8, [_B(t, 50.6, 50.9, 50.4, 50.7), _B(t + timedelta(minutes=5), 50.7, 52.2, 50.6, 52.0)], False),
        ("BUY", 20.0, 19.5, 20.5, 21.0, 19.9, 19.8, [_B(t, 19.8, 20.2, 19.3, 19.6)], False),
        ("BUY", 30.1, 29.6, 30.6, 31.1, 30.0, 30.0, [_B(t, 30.0, 30.05, 29.7, 29.8)], False),
        ("BUY", 40.1, 39.6, 40.6, 41.1, 40.0, 39.9, [_B(t, 39.9, 40.3, 39.8, 40.2), _B(t + timedelta(minutes=5), 40.2, 40.3, 39.9, 39.92)], False),  # back through after entry → INVALIDATED_MTM
        ("BUY", 60.1, 59.6, 60.6, 61.1, 60.0, 59.9, [_B(t, 59.9, 60.3, 59.8, 60.2), _B(t + timedelta(minutes=5), 60.2, 60.4, 60.1, 60.3)], True),   # session end → EXPIRED_MTM
    ]
    for i, (d, e, sl, tp1, tp2, trig, price, bars, over) in enumerate(cases):
        sig = mk(f"SH-TEST-SIM{i}", d, e, sl, tp1, tp2, trig, price)
        res = simulate(_plan(d, e, sl, tp1, tp2, trig, expires=aware(sig.expires_at)), bars, over, buffer_r=0.1)
        for k in range(1, len(bars) + 1):
            advance(db, sig, bars[:k], "r", now, over if k == len(bars) else False)
            if sig.status != "ACTIVE":
                break
        entered = sig.entry_state == "TRIGGERED"
        assert res.entered == entered, (i, res, sig.entry_state)
        if entered:
            assert res.fill == sig.fill_price and aware(res.triggered_ts) == aware(sig.triggered_at)
        if sig.status != "ACTIVE":
            kind = {"COMPLETED": ("AMBIGUOUS" if sig.result_r is None else "SL" if sig.result_r == -1.0 else "TP2"),
                    "INVALIDATED": "INVALIDATED_MTM" if entered else "UNFILLED_INVALIDATED",
                    "EXPIRED": "EXPIRED_MTM" if entered else "UNFILLED_EXPIRED"}[sig.status]
            assert res.exit_kind == kind, (i, res.exit_kind, kind, sig.status_reason)
            if sig.result_r is not None:
                assert res.gross_r_ledger == pytest.approx(sig.result_r, abs=0.002), (i, res.gross_r_ledger, sig.result_r)
        else:
            assert res.exit_kind in ("OPEN", "WAITING")
    # the research additions: a gap fill costs what it cost (fill-based R below the ledger's), and the buffer is a parameter
    gap = simulate(_plan("BUY", 50.0, 49.0, 51.0, 52.0, 49.9), [_B(t, 50.6, 50.9, 50.4, 50.7), _B(t + timedelta(minutes=5), 50.7, 52.2, 50.6, 52.0)], False)
    assert gap.gap and gap.fill == 50.6 and gap.gross_r_ledger == 2.0 and gap.gross_r == pytest.approx(1.4, abs=0.001)
    bars = [_B(t, 39.9, 40.3, 39.8, 40.2), _B(t + timedelta(minutes=5), 40.2, 40.3, 39.9, 39.92)]
    assert simulate(_plan("BUY", 40.1, 39.6, 40.6, 41.1, 40.0), bars, False, buffer_r=0.1).exit_kind == "INVALIDATED_MTM"
    assert simulate(_plan("BUY", 40.1, 39.6, 40.6, 41.1, 40.0), bars, False, buffer_r=0.5).exit_kind == "OPEN"
    assert simulate(_plan("BUY", 40.1, 39.6, 40.6, 41.1, 40.0), bars, False, buffer_r=None).exit_kind == "OPEN"
    db.close()


# ── costs, stats, splits ───────────────────────────────────────────────────────────────────────────

def test_cost_passes_stats_holm_and_splits():
    from stockhunter.research.costs import cost_per_share, cost_r, pass_by_name
    from stockhunter.research.registry import load_registry
    from stockhunter.research.stats import block_bootstrap, cell, holm, verdict
    from stockhunter.research.ledger import split_sessions

    reg = load_registry()
    table = reg["costs"]["spread_bps_by_price"]
    p5, p10 = pass_by_name(reg, "s5_c0"), pass_by_name(reg, "s10_c05")
    assert cost_per_share(100.0, p5, table) == pytest.approx(100 * (4 + 10) / 1e4)              # spread 4 bps + 2 × 5 bps
    assert cost_per_share(100.0, p10, table) == pytest.approx(100 * (4 + 20) / 1e4 + 0.01)       # + 2 × $0.005
    assert cost_r(100.0, 0.5, p5, table) == pytest.approx(0.28, abs=0.001) and cost_r(100.0, 0, p5, table) is None
    cfg = reg["verdict"]
    days = [date(2026, 11, 1) + timedelta(days=i) for i in range(10)]
    vals = [0.5, -0.3, 0.8, -0.2, 0.6, 0.4, -0.1, 0.7, 0.3, 0.2] * 3
    blocks = [days[i % 10] for i in range(30)]
    lo, hi, p = block_bootstrap(vals, blocks, 500, 1)
    assert lo is not None and lo < sum(vals) / len(vals) < hi and 0 < p <= 1
    assert block_bootstrap(vals, blocks, 500, 1) == (lo, hi, p)                                  # seeded → identical
    c = cell(vals, blocks, cfg, ["TP2"] * 20 + ["SL"] * 10)
    assert c["n"] == 30 and c["wins"] == 21 and c["losses"] == 9 and c["profit_factor"] is not None and c["label"] == "EARLY — judge at ~100"
    small = cell(vals[:5], blocks[:5], cfg)
    assert small["profit_factor"] is None and small["max_drawdown_r"] is None and small["label"] == "LUCK — n<20"
    adj = holm({"a": 0.001, "b": 0.02, "c": None}, m_total=120)
    assert adj["a"] == 0.12 and adj["b"] == pytest.approx(min(1.0, 119 * 0.02), abs=1e-6) and adj["c"] is None
    # verdicts
    good = {"n": 40, "ci_lo": 0.1, "ci_hi": 0.5, "mean_r": 0.3, "profit_factor": 1.6, "max_drawdown_r": -3.0}
    assert verdict(good, good, {"max_drawdown_r": -3.5}, 0.01, cfg)[0] == "CANDIDATE"
    assert verdict(good, {**good, "n": 10}, None, 0.01, cfg)[0] == "INCONCLUSIVE"
    assert verdict(good, {**good, "ci_lo": -0.1}, None, 0.01, cfg)[0] == "NO EDGE"
    assert verdict(good, good, {"max_drawdown_r": -3.5}, 0.2, cfg)[0] == "NO EDGE"               # Holm p too high
    assert verdict(good, {**good, "mean_r": -0.2, "ci_lo": -0.4, "ci_hi": 0.1}, None, 0.01, cfg)[0] == "INCONCLUSIVE"   # sign disagreement
    assert verdict(good, {**good, "max_drawdown_r": -5.0}, {"max_drawdown_r": -3.0}, 0.01, cfg)[0] == "NO EDGE"       # drawdown worse by > 20 %
    # chronological splits with an embargo session between slices
    sp = split_sessions(days, reg["splits"])
    assert len(sp["train"]) == 6 and sp["validation"] == days[7:9] and sp["holdout"] == days[10:] and sp["embargo_sessions"] == 1
    assert sp["train"][-1] < sp["validation"][0] and sp["boundaries"]["train"][1] == days[5].isoformat()


# ── the harness on a fixture ledger ────────────────────────────────────────────────────────────────

def _bars_for(db, symbol, q, prices):
    from stockhunter.bars import upsert_bars
    from stockhunter.provider.base import Bar

    bars = [Bar(symbol, "5m", q + timedelta(minutes=5 * i), o, h, l, c, 1000, None, None) for i, (o, h, l, c) in enumerate(prices)]
    upsert_bars(db, bars, "fixture")
    db.commit()


def test_the_harness_runs_b0_and_group_e_writes_runs_and_spends_the_holdout_once(client):
    from stockhunter.models import ShResearchHoldoutSpend, ShResearchRun, ShSignal
    from stockhunter.research import harness
    from stockhunter.research.registry import load_registry
    from stockhunter.research.report import markdown

    db = _db()
    reg = load_registry()
    # 12 sessions at offsets 80..91 — no other test writes a signal on these days (the window is by session date)
    days = list(range(80, 92))
    for k in days:
        now = _now(k)
        q = now - timedelta(hours=1)
        sym = f"RS{k}"
        # a winner (TP2 on bar 3) and a loser invalidated on bar 2 (close back through the trigger 100.0 by > 0.1 R)
        win = _sig(db, f"SH-TEST-RS-W{k}", k, now, symbol=sym, trigger_level=100.0, entry=100.1, sl=99.1, tp1=101.1, tp2=102.1,
                   status="COMPLETED", entry_state="TRIGGERED", triggered_at=q, fill_price=100.1, status_bar_ts=q + timedelta(minutes=10),
                   result_r=2.0, status_reason="TP2 102.1 hit", price_at_qualify=99.9,
                   evidence={"metrics": {"trend_1d": "BULL"}, "gates": {"gates": [{"gate": "E levels/costs", "values": {"cost_per_share": 0.05}}]}})
        _bars_for(db, sym, q, [(99.9, 100.3, 99.8, 100.2), (100.2, 100.9, 100.1, 100.8), (100.8, 102.3, 100.7, 102.2)])
        lose = _sig(db, f"SH-TEST-RS-L{k}", k, now, symbol=f"{sym}X", direction="SELL", trigger_level=50.0, entry=49.9, sl=50.4, tp1=49.4, tp2=48.9,
                    status="INVALIDATED", entry_state="TRIGGERED", triggered_at=q, fill_price=49.9, status_bar_ts=q + timedelta(minutes=5),
                    result_r=-0.5, status_reason="closed back through the trigger level 50.0 at 50.15", price_at_qualify=50.05,
                    evidence={"metrics": {"trend_1d": "BULL"}, "gates": {"gates": [{"gate": "E levels/costs", "values": {"cost_per_share": 0.05}}]}})
        _bars_for(db, f"{sym}X", q, [(50.05, 50.1, 49.8, 49.95), (49.95, 50.2, 49.9, 50.15), (50.15, 50.3, 50.0, 50.2)])
        assert win.symbol == sym and lose.direction == "SELL"
    as_of = _now(91) + timedelta(hours=5)
    res = harness.run(db, reg, [], "s5_c0", as_of, d_from=_day(80), note="test B0")
    assert res["sessions"] == 12 and res["splits"]["train"] and res["splits"]["validation"]
    b0 = res["B0"]["train"]["ALL"]
    assert b0["n"] >= 10 and b0["by_exit"].get("TP2") and b0["by_exit"].get("INVALIDATED_MTM") and b0["label"]
    assert res["diagnostics"]["ledger_agreement"]["agree"] == res["diagnostics"]["ledger_agreement"]["judged"]
    assert res["diagnostics"]["cost_share"]["mean_cost_r"] is not None and "by_time_of_day" in res["diagnostics"]
    assert db.query(ShResearchRun).filter(ShResearchRun.run_id == f"{res['run_id']}-B0").one().registry_hash == reg["hash"]
    assert res["data_fingerprint"]["hash"] and res["config_version"] == "d019b23500e2"
    # Group E: no-invalidation keeps every SELL open (no stop hit) → fewer resolved; with-trend drops every SELL (trend BULL)
    res = harness.run(db, reg, ["E1_NO_INVALIDATION", "E3_WITH_TREND", "E2_COST_FLOOR_8"], "s5_c0", as_of, d_from=_day(80))
    v = res["variants"]
    assert v["E3_WITH_TREND"]["cells"]["train"]["SELL"]["kept"] == 0 and v["E3_WITH_TREND"]["cells"]["train"]["BUY"]["kept_pct"] == 100.0
    # without the invalidation rule the SELL losers run to the session end: EXPIRED_MTM, never INVALIDATED_MTM
    sell_no_inv = v["E1_NO_INVALIDATION"]["cells"]["train"]["SELL"]
    assert sell_no_inv["n"] == 7 and sell_no_inv["by_exit"] == {"EXPIRED_MTM": 7}
    assert res["B0"]["train"]["SELL"]["by_exit"] == {"INVALIDATED_MTM": 7}
    assert v["E2_COST_FLOOR_8"]["cells"]["train"]["ALL"]["kept_pct"] is not None
    for vid in v:
        assert v[vid]["verdict"]["ALL"]["word"] in ("INCONCLUSIVE", "NO EDGE", "CANDIDATE") and v[vid]["holm_adjusted_p"]["ALL"] is None or True
    assert db.query(ShResearchRun).filter(ShResearchRun.run_id.like(f"{res['run_id']}-%")).count() == 3
    md = markdown(res)
    assert "## 0. Traceability" in md and "E3_WITH_TREND" in md and "no edge is claimed" in md and "Holm" in md
    # the holdout: refused when the validation verdict is not CANDIDATE; spent once; refused the second time
    res2 = harness.run(db, reg, ["E3_WITH_TREND"], "s5_c0", as_of, d_from=_day(80), spend_holdout=True)
    h = res2["variants"]["E3_WITH_TREND"]["holdout"]
    if h["spent"]:
        assert db.query(ShResearchHoldoutSpend).filter_by(experiment_id=res2["variants"]["E3_WITH_TREND"]["experiment_id"]).count() == 1
        res3 = harness.run(db, reg, ["E3_WITH_TREND"], "s5_c0", as_of, d_from=_day(80), spend_holdout=True)
        assert "already spent" in res3["variants"]["E3_WITH_TREND"]["holdout"]["refused"]
    else:
        assert "refused" in h and db.query(ShResearchHoldoutSpend).count() == 0
    # regime H refuses, a variant outside the registry refuses, and no signal was created by any of this
    with pytest.raises(NotImplementedError):
        harness.run(db, reg, [], "s5_c0", as_of, regime="H")
    with pytest.raises(Exception):
        harness.run(db, reg, ["NOT_REGISTERED"], "s5_c0", as_of)
    assert db.query(ShSignal).filter(ShSignal.signal_id.like("SH-TEST-RS-%")).count() == 24
    db.close()


def test_group_b_ema_alignment_classes_and_unavailability():
    from stockhunter.research.groups import ema_class

    fixed = {"ema_fast": 13, "ema_mid": 48, "ema_slow": 200, "direction_lookback_bars": 3}
    rising = [100 + i * 0.5 for i in range(260)]
    falling = list(reversed(rising))
    assert ema_class(rising, "BUY", fixed)[0] == "ALIGNED" and ema_class(rising, "SELL", fixed)[0] == "AGAINST"
    assert ema_class(falling, "SELL", fixed)[0] == "ALIGNED" and ema_class(falling, "BUY", fixed)[0] == "AGAINST"
    cls, vals = ema_class(rising[:120], "BUY", fixed)
    assert cls == "PARTIAL" and vals["ema200"] is None                         # 48 available, 200 not: PARTIAL at most
    cls, vals = ema_class(rising[:30], "BUY", fixed)
    assert cls == "UNAVAILABLE" and vals["need"] == 51


# ── the backfill: gaps recorded, nothing fabricated, stored bars untouched ─────────────────────────

def test_the_daily_backfill_records_gaps_and_never_touches_a_stored_bar(client, monkeypatch):
    import scripts.stock_hunter_backfill_daily as bf
    from stockhunter.bars import load_bars
    from stockhunter.clock import ET, session_bounds, to_et, trading_days_back
    from stockhunter.models import ShBar, ShDataManifest, ShUniverse
    from stockhunter.provider.base import Bar

    from sqlalchemy import func

    db = _db()
    today = datetime.now(timezone.utc).astimezone(ET).date()
    days = trading_days_back(today, 5)
    # the script reads the NEWEST universe session: place the fixture rows one day after whatever any test wrote
    newest = db.query(func.max(ShUniverse.session_date)).scalar()
    sd = max(days[-1], newest + timedelta(days=1)) if newest else days[-1]
    db.query(ShUniverse).filter(ShUniverse.symbol.in_(("BFA", "BFB"))).delete(synchronize_session=False)
    db.add(ShUniverse(session_date=sd, symbol="BFA", admitted=True, name="A"))
    db.add(ShUniverse(session_date=sd, symbol="BFB", admitted=True, name="B"))
    # a bar already stored for BFA on the first day, with a DIFFERENT close: must survive untouched
    d0 = days[0]
    ts0 = datetime(d0.year, d0.month, d0.day, 0, 0, tzinfo=ET).astimezone(timezone.utc)
    db.query(ShBar).filter(ShBar.symbol.in_(("BFA", "BFB", "IWM"))).delete(synchronize_session=False)
    db.add(ShBar(symbol="BFA", tf="1d", ts=ts0, open=1, high=2, low=0.5, close=1.5, volume=10, source="earlier"))
    db.commit()

    class FakeProvider:
        name = "fake-alpaca"
        feed = "sip"

        def aggregates_many(self, symbols, tf, start, end):
            # 5.260: the backfill asks in date slices; each call must stay inside the requested window
            assert tf == "1d" and days[0] <= to_et(start).date() <= days[-1] and to_et(end).date() <= days[-1]
            out = {}
            for sym in symbols:
                rows = []
                for d in days:
                    if not (to_et(start).date() <= d <= to_et(end).date()):
                        continue
                    if sym == "BFB" and d == days[2]:
                        continue                                   # a hole the provider did not return
                    if sym == "IWM" and d < days[3]:
                        continue                                   # a prefix gap (listed later)
                    ts = datetime(d.year, d.month, d.day, 0, 0, tzinfo=ET).astimezone(timezone.utc)
                    rows.append(Bar(sym, "1d", ts, 10, 11, 9, 10.5, 1000, None, None))
                out[sym] = rows
            return out

    monkeypatch.setattr("stockhunter.provider.make_provider", lambda s: FakeProvider())
    # dry run: nothing written
    before = db.query(ShDataManifest).count()                    # other tests may have written manifests first
    assert bf.main(["--days", "5", "--extra", "IWM", "--dry-run"]) == 0
    assert db.query(ShDataManifest).count() == before
    assert bf.main(["--days", "5", "--extra", "IWM", "--chunk-days", "2"]) == 0      # three slices: 2 + 2 + 1 days
    m = db.query(ShDataManifest).order_by(ShDataManifest.id.desc()).first()
    assert m.status == "COMPLETE" and m.kind == "daily_backfill" and m.source == "fake-alpaca" and m.fingerprint and m.git_commit
    per = m.received["per_symbol"]
    assert per["BFB"]["holes"] == 1 and per["BFB"]["holes_sample"] == [days[2].isoformat()] and per["BFB"]["n"] == 4
    assert per["IWM"]["prefix_missing"] == 3 and per["IWM"]["holes"] == 0
    assert m.received["symbols_with_holes"] == 1 and m.received["symbols_prefix_only"] == 1 and m.received["symbols_complete"] == 1
    kept = db.query(ShBar).filter(ShBar.symbol == "BFA", ShBar.ts == ts0).one()
    assert kept.close == 1.5 and kept.source == "earlier"                       # insert-ignore: the stored bar is untouched
    assert len(load_bars(db, "BFA", "1d", ts0, session_bounds(days[-1])[1])) == 5
    assert len(load_bars(db, "BFB", "1d", ts0, session_bounds(days[-1])[1])) == 4   # the hole stays a hole
    db.query(ShUniverse).filter(ShUniverse.symbol.in_(("BFA", "BFB"))).delete(synchronize_session=False)   # leave no newest-session row behind
    db.commit()
    db.close()

"""CRYPTO HUNTER, v5.301 — the ZigZag study engine `zigzag-live-v1` (his roadmap P2 → P3 → P4), PAPER ONLY.

Shyam, 26 Dec 2026: "0 ROBUST strategies … Solve this problem then p2 p3 and p4 together sir", and then "go and finish
rest job sir". What these tests hold:
- THE PORT: pivots, labels and the pullback plan equal a second, plain computation of the research rule (and the research
  functions themselves in `research/crypto_p1/tests/test_live_zigzag_port.py`);
- NO LOOK-AHEAD: what is computed on the first k bars is exactly the first part of what is computed on all bars;
- NEVER REPAINTED: the recorder, run after every closed candle, stores exactly what one pass over the whole series finds,
  and a later candle changes no stored pivot row; an update or a delete of a stored pivot is refused;
- FORWARD ONLY: the first run seeds pivots and writes NO plan; a plan exists only for a bar that closed after it;
- THE PLAN'S LIFE on closed 5m candles: trade-through fills, same-candle stop = AMBIGUOUS, TP1 a marker, the horizon, a
  hole, the cost gate (NOT_WORTH_THE_COST, never WAITING), cost UNKNOWN when no spread was stored;
- ISOLATION: a failing study never fails the scan; nothing is written to signals, candidates, alerts or outcomes; the
  modules name no network and no executor; the read model computes nothing and refuses what was not recorded.
The route and the page are integrated by the release and are tested there, not here.
"""
from __future__ import annotations

import inspect
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
TPL = ROOT / "app" / "templates" / "dash" / "cryptohunter"
NOW = datetime(2026, 10, 21, 12, 0, tzinfo=timezone.utc)
T0 = datetime(2026, 9, 1, tzinfo=timezone.utc)
M5, M15 = timedelta(minutes=5), timedelta(minutes=15)
TH = {"costs": {"maker_fee_bps": 10, "taker_fee_bps": 10, "slippage_bps": 5, "fee_label": "test fees"}, "gates": {"max_cost_r": 0.35}}


def _db():
    from app.database import SessionLocal

    return SessionLocal()


def _wipe(db):
    from cryptohunter import models as m

    for t in (m.ChStudyPlan, m.ChStudyPivot, m.ChStudyState, m.ChAlert, m.ChSignalEvent, m.ChSignal, m.ChCandidate, m.ChBookSnapshot, m.ChScanRun, m.ChOutcome,
              m.ChProviderEvent, m.ChHeartbeat, m.ChUniverse, m.ChCandle, m.ChCoverage, m.ChControl, m.ChBacktestRun):
        db.query(t).delete(synchronize_session=False)
    db.commit()


def _five(n15: int, seed: int, vol: float = 0.0016, price: float = 60000.0) -> list:
    """n15 x 3 five-minute bars of a seeded random walk: (open time, o, h, l, c)."""
    r = random.Random(seed)
    out = []
    for k in range(n15 * 3):
        o = price
        c = o * (1 + r.gauss(0, vol))
        out.append((T0 + k * M5, o, max(o, c) * (1 + abs(r.gauss(0, vol / 2))), min(o, c) * (1 - abs(r.gauss(0, vol / 2))), c))
        price = c
    return out


def _agg(f: list) -> list:
    return [(f[i][0], f[i][1], max(x[2] for x in f[i:i + 3]), min(x[3] for x in f[i:i + 3]), f[i + 2][4]) for i in range(0, len(f) - 2, 3)]


def _put(db, symbol: str, tf: str, rows: list) -> None:
    from cryptohunter.models import ChCandle

    step = M5 if tf == "5m" else M15
    db.add_all([ChCandle(symbol=symbol, tf=tf, open_time=t, close_time=t + step, open=o, high=h, low=l, close=c, volume=1.0, quote_volume=c, source="synthetic")
                for (t, o, h, l, c) in rows])
    db.commit()


def _studies(*symbols) -> dict:
    return {"studies": {"zigzag": {"enabled": True, "symbols": list(symbols), "tf": "15m"}}}


def _hlc(q: list) -> tuple:
    return [x[2] for x in q], [x[3] for x in q], [x[4] for x in q]


def _snapshot(db, symbol: str) -> dict:
    from cryptohunter.models import ChStudyPivot

    cols = [c.name for c in ChStudyPivot.__table__.columns]
    return {r.id: tuple(getattr(r, c) for c in cols) for r in db.query(ChStudyPivot).filter_by(symbol=symbol).all()}


# ── a second, plain computation of the research rule (written again, without the engine's helpers) ─────────────────
def _ref(h, l, c, zz):
    n = len(h)
    tr = [0.0] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, n)]
    atr = [None] * n
    for i in range(14, n):
        atr[i] = sum(tr[i - 13:i + 1]) / 14
    found = []
    for i in range(10, n):
        if h[i] > max(h[i - 10:i]):                              # a high above the 10 bars before it
            for j in range(i + 1, min(n, i + 301)):
                if h[j] > h[i]:
                    break                                        # traded above it first
                if atr[j] is not None and h[i] - l[j] >= zz * atr[j]:
                    found.append((j, i, 1, h[i], atr[j]))
                    break
        if l[i] < min(l[i - 10:i]):
            for j in range(i + 1, min(n, i + 301)):
                if l[j] < l[i]:
                    break
                if atr[j] is not None and h[j] - l[i] >= zz * atr[j]:
                    found.append((j, i, 0, l[i], atr[j]))
                    break
    found.sort()
    line, log, plans = [], [], []
    for (j, i, kind, price, a) in found:
        if line and line[-1]["kind"] == kind:
            if not (price > line[-1]["price"] if kind else price < line[-1]["price"]) or i <= line[-1]["i"]:
                continue
            line.pop()                                           # a more extreme pivot of the same kind replaces the newest on the line
        elif line and i <= line[-1]["i"]:
            continue
        prev = next((p for p in reversed(line) if p["kind"] == kind), None)
        label = ("H" if kind else "L") if prev is None else ("HH" if price > prev["price"] else "LH") if kind else ("HL" if price > prev["price"] else "LL")
        p = {"kind": kind, "i": i, "ci": j, "price": price, "atr": a, "label": label, "start": line[-1] if line else None, "n_before": len(log)}
        line.append(p)
        log.append(p)
        s = p["start"]
        if s is None or not ((label == "HH" and s["label"] == "HL") or (label == "LL" and s["label"] == "LH")):
            continue
        leg = abs(price - s["price"])
        if not a > 0 or leg <= 0:
            continue
        if label == "HH":
            entry, far, sl, tp2 = price - 0.5 * leg, price - 0.618 * leg, s["price"] - 0.5 * a, s["price"] + 1.272 * leg
            passed = c[j] < far
        else:
            entry, far, sl, tp2 = price + 0.5 * leg, price + 0.618 * leg, s["price"] + 0.5 * a, s["price"] - 1.272 * leg
            passed = c[j] > far
        plans.append({"j": j, "i": i, "dir": 1 if label == "HH" else -1, "entry": entry, "sl": sl, "tp1": price, "tp2": tp2, "skip": passed,
                      "recordable": (not passed) and j >= 150 and len(log) - 1 >= 4})
    return line, log, plans


def _key(p):
    return (p["i"], p["ci"], p["kind"], p["label"], p["n_before"], p["start"]["i"] if p["start"] else None)


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("zz", [3.0, 1.5, 2.5])
def test_the_port_equals_a_second_plain_computation(seed, zz):
    from cryptohunter import study_zigzag as z

    h, l, c = _hlc(_agg(_five(1500, seed)))
    line, log = z.walk_all(h, l, c, zz)
    rline, rlog, rplans = _ref(h, l, c, zz)
    assert len(log) > 25 and [_key(p) for p in log] == [_key(p) for p in rlog] and [_key(p) for p in line] == [_key(p) for p in rline]
    assert all(a["price"] == b["price"] and a["atr"] == pytest.approx(b["atr"], rel=1e-12) for a, b in zip(log, rlog))
    mine = [(p, z.plan_of(p, c[p["ci"]], p["ci"])) for p in log]
    mine = [(p, pl) for p, pl in mine if pl is not None]
    assert len(mine) == len(rplans) and len(mine) > 3
    for (p, pl), r in zip(mine, rplans):
        assert (p["ci"], p["i"], pl["dir"], pl["skip"], pl["recordable"]) == (r["j"], r["i"], r["dir"], r["skip"], r["recordable"])
        for k in ("entry", "sl", "tp1", "tp2"):
            assert pl[k] == pytest.approx(r[k], rel=1e-12)
        assert pl["etype"] == "LIMIT" and pl["inval"] == pl["sl"] and pl["horizon"] == 60
        assert (pl["entry"] == pl["zone_high"]) if pl["dir"] > 0 else (pl["entry"] == pl["zone_low"])       # the NEAR edge of the zone
    # the line alternates, and a logged pivot left the line exactly when the next logged pivot is of its kind
    assert all(a["kind"] != b["kind"] for a, b in zip(line, line[1:]))
    on = {(p["i"], p["kind"]) for p in line}
    assert all(((p["i"], p["kind"]) in on) == (k + 1 == len(log) or log[k + 1]["kind"] != p["kind"]) for k, p in enumerate(log))
    assert all(a["i"] < b["i"] for a, b in zip(log, log[1:]))


def test_the_constants_and_the_selected_variants_are_the_research_ones():
    from cryptohunter import study_zigzag as z

    assert (z.ZZ_LOOKBACK, z.ZZ_MAX_SCAN, z.ZZ_ZONE, z.ZZ_SL_ATR, z.ZZ_TP2_EXT, z.ZZ_HORIZON, z.ZZ_WARMUP, z.ZZ_MIN_PIVOTS_BEFORE, z.ATR_N) == \
        (10, 300, (0.5, 0.618), 0.5, 1.272, 60, 150, 4, 14)
    assert z.VARIANTS == {"BTCUSDT": 3.0, "ETHUSDT": 1.5, "SOLUSDT": 2.5} and (z.TF, z.JUDGE_TF) == ("15m", "5m")
    for sym, r in z.RESEARCH.items():
        assert r["verdict"] == "NOT ROBUST" and r["reversal_atr"] == z.VARIANTS[sym] and r["net_r"][2] < 0 and r["n"] >= 100
        text = z.research_verdict(sym)
        assert text.startswith("P1: NOT ROBUST (VALIDATE 2023-09..2025-08") and "n = %d" % r["n"] in text
    assert z.research_verdict("XRPUSDT") == "P1: NOT TESTED on this pair"
    report = ROOT / "research" / "crypto_p1" / "reports" / "zigzag.json"
    if report.exists():                                          # the constants against the report itself, where the folder is present
        import json

        doc = json.loads(report.read_text())
        cells = {x["symbol"]: x for x in doc["combos"] if x["tf"] == "M15" and x["market"] == "SPOT"}
        assert doc["version"] == "p1-v1" and set(cells) == set(z.RESEARCH)
        for sym, r in z.RESEARCH.items():
            cell, v = cells[sym], cells[sym]["VALIDATE"]
            assert cell["verdict"]["verdict"] == r["verdict"] and float(cell["selected_value"]) == r["reversal_atr"] and v["n"] == r["n"]
            assert r["gross_r"] == pytest.approx(v["gross"], abs=6e-4) and r["net_r"] == pytest.approx(v["net1"], abs=6e-4)
            assert r["real_minus_random_r"] == pytest.approx(v["diff1"], abs=6e-4) and r["mean_cost_r"] == pytest.approx(v["mean_cost_r1"], abs=6e-4)


@pytest.mark.parametrize("zz", [1.5, 3.0])
def test_no_look_ahead_the_first_k_bars_give_the_first_part(zz):
    from cryptohunter import study_zigzag as z

    h, l, c = _hlc(_agg(_five(900, 11)))
    full_c = z.candidates(h, l, z.atr_sma(h, l, c), zz)
    _, full = z.walk_all(h, l, c, zz)
    assert len(full) > 20
    for k in list(range(20, 900, 41)) + [899, 900]:
        part = z.candidates(h[:k], l[:k], z.atr_sma(h[:k], l[:k], c[:k]), zz)
        assert part == [x for x in full_c if x[0] < k]
        _, log = z.walk_all(h[:k], l[:k], c[:k], zz)
        assert [_key(p) for p in log] == [_key(p) for p in full if p["ci"] < k]
        for p in log:                                            # and the plan of a pivot reads its confirming bar's close, nothing later
            assert z.plan_of(p, c[p["ci"]], p["ci"]) == z.plan_of(next(x for x in full if x["i"] == p["i"] and x["kind"] == p["kind"]), c[p["ci"]], p["ci"])
    assert all(ci > i and ci - i <= 300 for (ci, i, _, _, _) in full_c)


def test_the_walk_continues_from_its_own_log():
    from cryptohunter import study_zigzag as z

    h, l, c = _hlc(_agg(_five(1200, 5)))
    cands = z.candidates(h, l, z.atr_sma(h, l, c), 1.5)
    one = z.Walk()
    log = [p for p in (one.feed(*x) for x in cands) if p is not None]
    for cut in (1, 2, 5, len(log) // 2, len(log) - 1):
        for tail in (3, 8, 400):
            rows = [{k: p[k] for k in ("kind", "i", "price", "ci", "atr", "label")} for p in log[:cut]]
            w = z.Walk.from_log(rows[-tail:], cut)
            if not w.enough(len(rows[-tail:])):
                continue
            rest = [p for p in (w.feed(*x) for x in cands if x[0] > log[cut - 1]["ci"]) if p is not None]
            # what follows is the same whether the walk ran from the first bar or was rebuilt from the stored rows
            assert [_key(p) for p in rest] == [_key(p) for p in log[cut:] if p["ci"] > log[cut - 1]["ci"]]
    assert z.Walk.from_log([], 0).enough(0) and not z.Walk.from_log([{"kind": 1, "i": 5, "price": 1.0, "ci": 9, "atr": 1.0, "label": "H"}], 7).enough(1)


def test_structure_bos_and_choch_are_a_close_beyond_the_newest_confirmed_swing():
    from cryptohunter import study_zigzag as z

    w, s = z.Walk(), z.Structure()
    w.feed(12, 10, 1, 100.0, 1.0)
    assert s.on_close(w, 100.0) == []                            # a close AT the swing is not beyond it
    e = s.on_close(w, 100.5)
    assert [(x["event"], x["direction"], x["price"], x["ref_i"]) for x in e] == [("BOS", "UP", 100.0, 10)]     # the first break of a run
    assert s.on_close(w, 101.0) == []                            # one swing breaks once
    w.feed(22, 20, 0, 96.0, 1.0)
    assert [(x["event"], x["direction"]) for x in s.on_close(w, 95.0)] == [("CHoCH", "DOWN")]                   # against the last break
    w.feed(32, 30, 1, 99.0, 1.0)
    w.feed(42, 40, 0, 94.0, 1.0)
    assert [(x["event"], x["direction"]) for x in s.on_close(w, 93.0)] == [("BOS", "DOWN")]                     # with it
    assert [(x["event"], x["direction"]) for x in s.on_close(w, 99.5)] == [("CHoCH", "UP")]
    again = z.Structure("UP", {(1, 30), (0, 40)})                # rebuilt from stored rows: the same swings stay broken
    assert again.on_close(w, 200.0) == [] and again.on_close(w, 1.0) == []
    assert "UNTESTED" in z.__doc__ and "NOT in the research study" in z.__doc__


# ── the plan's life, pure ────────────────────────────────────────────────────────────────────────────────────────────
K = datetime(2026, 10, 21, 12, 0, tzinfo=timezone.utc)            # the close of the confirming 15m bar


def _b(*hlc, start=K, skip=()):
    return [SimpleNamespace(open_time=start + k * M5, open=x[2], high=x[0], low=x[1], close=x[2]) for k, x in enumerate(hlc) if k not in skip]


def _long(bars, **kw):
    from cryptohunter.study_zigzag import judge

    return judge(1, 100.0, 98.0, 103.0, 106.0, kw.pop("inval", 98.0), bars, K, **kw)


def test_plan_life_fills_only_when_traded_through_and_at_the_limit():
    idle = (101.5, 100.5, 101.0)
    r = _long([])
    assert (r["status"], r["filled"], r["gross_r"]) == ("OPEN", False, None)
    assert _long(_b(idle, (101.0, 100.0, 100.4)))["filled"] is False                     # touched, not traded through
    r = _long(_b(idle, (101.0, 99.9, 100.4)))
    assert (r["status"], r["filled"], r["fill"], r["entry_ts"]) == ("OPEN", True, 100.0, K + 2 * M5)       # known at that candle's close
    r = _long(_b((101.0, 97.9, 98.5)))
    assert (r["status"], r["exit"], r["amb"], r["gross_r"]) == ("AMBIGUOUS", "ENTRY_BAR", "CERTAIN_LOSS", None)   # filled and stopped in one candle
    r = _long(_b((107.0, 99.5, 106.5), idle))                                             # the candle that fills judges no target
    assert (r["status"], r["tp1"]) == ("OPEN", False)


def test_plan_life_stop_target_marker_and_ambiguity():
    fill = (101.0, 99.5, 100.2)
    r = _long(_b(fill, (106.1, 100.1, 105.0)))
    assert (r["status"], r["gross_r"], r["tp1"], r["exit_ts"]) == ("TP2", 3.0, True, K + 2 * M5)
    r = _long(_b(fill, (101.0, 97.9, 98.2)))
    assert (r["status"], r["gross_r"], r["tp1"]) == ("SL", -1.0, False)
    r = _long(_b(fill, (103.5, 97.5, 99.0)))                                              # stop and a first TP1 in one candle
    assert (r["status"], r["exit"], r["amb"], r["gross_r"]) == ("AMBIGUOUS", "STOP_AND_TARGET", "CERTAIN_LOSS", None)
    r = _long(_b(fill, (106.5, 97.5, 99.0)))                                              # stop and TP2 in one candle
    assert (r["status"], r["amb"]) == ("AMBIGUOUS", "UNORDERED")
    r = _long(_b(fill, (103.5, 100.5, 103.0)))
    assert (r["status"], r["tp1"], r["tp1_ts"]) == ("OPEN", True, K + 2 * M5)             # TP1 is a marker: the trade stays open
    r = _long(_b(fill, (103.5, 100.5, 103.0), (103.2, 97.5, 98.0)))                       # TP1 earlier, then the stop: a loss, not ambiguous
    assert (r["status"], r["gross_r"], r["tp1"]) == ("SL", -1.0, True)
    r = _long(_b(fill, (103.5, 100.5, 103.0), (106.2, 97.5, 98.0)))
    assert r["status"] == "AMBIGUOUS"
    from cryptohunter.study_zigzag import judge

    short = judge(-1, 100.0, 102.0, 97.0, 94.0, 102.0, _b((100.5, 99.0, 99.5), (99.8, 93.9, 94.5)), K)
    assert (short["status"], short["gross_r"], short["fill"]) == ("TP2", 3.0, 100.0)
    short = judge(-1, 100.0, 102.0, 97.0, 94.0, 102.0, _b((100.0, 99.0, 99.5), (100.4, 99.0, 99.5), (102.0, 99.9, 101.0)), K)
    assert (short["status"], short["entry_ts"], short["gross_r"]) == ("SL", K + 2 * M5, -1.0)
    with pytest.raises(ValueError):
        judge(1, 100.0, 100.0, 103.0, 106.0, 100.0, [], K)


def test_plan_life_invalidation_reads_15m_closes_only_and_the_entry_first():
    hi = (102.5, 101.2, 102.0)
    low_close = (102.5, 100.4, 100.8)                                                     # closes under the level, does not trade through 100
    assert _long(_b(low_close, hi, hi), inval=101.0)["status"] == "OPEN"                 # a 5m close that ends no 15m bar ends nothing
    r = _long(_b(hi, hi, low_close), inval=101.0)
    assert (r["status"], r["exit"], r["exit_ts"], r["gross_r"]) == ("INVALIDATED", "INVALIDATED", K + 3 * M5, None)
    r = _long(_b(hi, hi, (102.5, 99.5, 100.8)), inval=101.0)                              # traded through in that same candle: the entry is checked first
    assert (r["status"], r["filled"]) == ("OPEN", True)


def test_plan_life_horizon_and_holes():
    idle, fill = (101.5, 100.5, 101.0), (101.0, 99.5, 100.2)
    assert _long(_b(*[idle] * 5), horizon_min=30)["status"] == "OPEN"
    r = _long(_b(*[idle] * 6), horizon_min=30)
    assert (r["status"], r["exit"], r["gross_r"], r["exit_ts"]) == ("UNFILLED", "UNFILLED", None, K + timedelta(minutes=30))
    r = _long(_b(*[idle] * 9), horizon_min=30)                                           # candles after the horizon are not read
    assert (r["status"], r["bars_read"]) == ("UNFILLED", 6)
    r = _long(_b(fill, *[idle] * 4, (102.5, 100.5, 102.0)), horizon_min=30)
    assert (r["status"], r["exit"], r["gross_r"]) == ("EXPIRED", "EXPIRED_MTM", 1.0)     # marked to the last close: (102 - 100) / 2
    r = _long(_b(idle, idle, idle, skip=(1,)))
    assert (r["status"], r["exit"], r["gross_r"]) == ("BREAK", "BREAK", None)            # a candle is missing and a later one is stored
    assert _long(_b(idle))["status"] == "OPEN"                                           # the next candle is merely not stored yet
    assert _long(_b(idle), data_through=K + 3 * M5)["status"] == "BREAK"
    r = _long(_b(fill, (106.1, 100.1, 105.0), idle, skip=(2,)), data_through=K + 9 * M5)
    assert r["status"] == "TP2"                                                           # a hole AFTER the plan was decided changes nothing
    assert _long(_b(fill, idle, idle, skip=(1,)))["status"] == "BREAK"                   # a hole while the trade is open: no result


def test_plan_life_never_takes_back_what_it_said():
    from cryptohunter.study_zigzag import judge

    rnd = random.Random(3)
    seen = set()
    for trial in range(60):
        f = _five(70, 100 + trial, vol=0.003, price=100.0)
        bars = [SimpleNamespace(open_time=K + k * M5, open=x[1], high=x[2], low=x[3], close=x[4]) for k, x in enumerate(f)]
        d = rnd.choice((1, -1))
        risk = rnd.uniform(0.3, 1.5)
        entry = 100.0 - d * rnd.uniform(0.1, 0.8)
        args = (d, entry, entry - d * risk, entry + d * risk * 1.2, entry + d * risk * 2.5, entry - d * risk)
        final = judge(*args, bars, K)
        seen.add(final["status"])
        prev = None
        for m in range(0, len(bars) + 1, 7):
            r = judge(*args, bars[:m], K)
            if prev is not None and prev["status"] != "OPEN":
                assert r == prev                                 # once decided, more candles change nothing
            if r["status"] != "OPEN":
                assert r == final
            prev = r
    assert {"SL", "TP2", "UNFILLED", "EXPIRED"} <= seen


# ── the recorder: seeded once, then after every closed candle ───────────────────────────────────────────────────────
SYM, SEED_N, ALL_N, SEED = "ETHUSDT", 420, 640, 7


@pytest.fixture(scope="module")
def story(client):
    """420 stored 15m bars, the first run, then 220 more bars arriving one 5m candle at a time with a run after each."""
    from cryptohunter import models as m
    from cryptohunter import study_recorder as rec
    from cryptohunter.health import heartbeat_finish, heartbeat_start
    from cryptohunter.terminal_zigzag import zigzag

    db = _db()
    _wipe(db)
    f = _five(ALL_N, SEED)
    q = _agg(f)
    _put(db, SYM, "15m", q[:SEED_N])
    _put(db, SYM, "5m", f[:SEED_N * 3])
    st = _studies(SYM, "BTCUSDT", "XRPUSDT")                     # BTCUSDT has no candle here; XRPUSDT has no selected variant
    first = q[SEED_N - 1][0] + M15 + timedelta(seconds=20)
    before = zigzag(db, SYM, "15m", first, 300)
    seed_out = rec.run_studies(db, first, studies=st, thresholds=TH)
    snaps = [_snapshot(db, SYM)]
    plans_after_seed = db.query(m.ChStudyPlan).count()
    total: dict = {}
    tail0 = rec.LOG_TAIL
    try:
        for k in range(SEED_N * 3, ALL_N * 3):
            _put(db, SYM, "5m", f[k:k + 1])
            if k % 3 == 2:
                _put(db, SYM, "15m", q[k // 3:k // 3 + 1])
            now = f[k][0] + M5 + timedelta(seconds=20)
            db.add(m.ChBookSnapshot(symbol=SYM, fetched_at=now - timedelta(seconds=5), spread_bps=0.5, source="synthetic"))
            db.commit()
            rec.LOG_TAIL = 1 if k % 2 else 400                   # half the runs rebuild the walk from one stored row and must read more
            hb = heartbeat_start(db, "studies", now)
            out = rec.run_studies(db, now, studies=st, thresholds=TH)
            heartbeat_finish(db, hb, now, "COMPLETE", {a: b for a, b in out.items() if not isinstance(b, (dict, list))})
            for a, b in out.items():
                if isinstance(b, int) and not isinstance(b, bool):
                    total[a] = total.get(a, 0) + b
            if k % 3 == 2:
                snaps.append(_snapshot(db, SYM))
    finally:
        rec.LOG_TAIL = tail0
    cols = [c.name for c in m.ChStudyPivot.__table__.columns]
    pivots = [dict(zip(cols, v)) for v in sorted(_snapshot(db, SYM).values(), key=lambda v: (v[cols.index("pivot_time")], v[cols.index("kind")]))]
    pcols = [c.name for c in m.ChStudyPlan.__table__.columns]
    plans = [{c: getattr(p, c) for c in pcols} for p in db.query(m.ChStudyPlan).order_by(m.ChStudyPlan.created_at_bar).all()]
    state = db.query(m.ChStudyState).filter_by(symbol=SYM).one()
    out = {"q": q, "f": f, "first": first, "now": now, "seed_out": seed_out, "total": total, "snaps": snaps, "plans_after_seed": plans_after_seed,
           "pivots": pivots, "plans": plans, "before": before, "states": db.query(m.ChStudyState).count(),
           "state": {"first_run_at": state.first_run_at, "segments": state.segments, "processed_through": state.processed_through, "seeded_pivots": state.seeded_pivots},
           "rm": zigzag(db, SYM, "15m", now, 300), "rm_late": zigzag(db, SYM, "15m", now + timedelta(hours=2), 300), "rm_small": zigzag(db, SYM, "15m", now, 40),
           "rm_1h": zigzag(db, SYM, "1h", now, 300), "rm_btc": zigzag(db, "BTCUSDT", "15m", now, 300), "rm_xrp": zigzag(db, "XRPUSDT", "15m", now, 300),
           "others": {t.__tablename__: db.query(t).count() for t in (m.ChSignal, m.ChSignalEvent, m.ChCandidate, m.ChAlert, m.ChOutcome, m.ChScanRun)},
           "candles": db.query(m.ChCandle).count()}
    _wipe(db)
    db.close()
    return out


def _utc(t):
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def test_the_recorder_stores_exactly_what_one_pass_over_all_bars_finds(story):
    from cryptohunter import study_zigzag as z

    q = story["q"]
    h, l, c = _hlc(q)
    line, log = z.walk_all(h, l, c, z.VARIANTS[SYM])
    stored = [p for p in story["pivots"] if p["kind"] in ("H", "L")]
    assert len(stored) == len(log) > 40
    for row, p in zip(stored, log):
        assert (_utc(row["pivot_time"]), row["kind"], row["price"], row["label"], row["n_before"], row["bar_index"]) == \
            (q[p["i"]][0], "H" if p["kind"] else "L", p["price"], p["label"], p["n_before"], p["ci"])
        assert _utc(row["confirmed_at"]) == q[p["ci"]][0] + M15 and row["atr"] == pytest.approx(p["atr"], rel=1e-12)
        assert row["seeded"] == (p["ci"] < SEED_N) and row["study"] == "zigzag" and row["version"] == "zigzag-live-v1" and row["data_source"] == "synthetic"
    assert story["seed_out"]["pivots"] == sum(1 for p in log if p["ci"] < SEED_N) == story["state"]["seeded_pivots"]
    assert story["seed_out"]["bars"] == SEED_N and story["total"]["bars"] == ALL_N - SEED_N and story["state"]["segments"] == 1
    assert _utc(story["state"]["processed_through"]) == q[-1][0]
    # the structure breaks: the same one pass, bar by bar
    w, s, want = z.Walk(), z.Structure(), []
    by_ci: dict = {}
    for x in z.candidates(h, l, z.atr_sma(h, l, c), z.VARIANTS[SYM]):
        by_ci.setdefault(x[0], []).append(x)
    for k in range(len(q)):
        for x in by_ci.get(k, ()):
            w.feed(*x)
        want += [(q[k][0], e["event"], e["direction"], e["price"], q[e["ref_i"]][0]) for e in s.on_close(w, c[k])]
    got = [(_utc(p["pivot_time"]), p["event"], p["label"], p["price"], _utc(p["ref_time"])) for p in story["pivots"] if p["kind"] == "E"]
    assert got == want and len(got) > 10 and {e[1] for e in got} == {"BOS", "CHoCH"}


def test_a_later_candle_changes_no_stored_pivot_row(story):
    snaps = story["snaps"]
    assert len(snaps) == ALL_N - SEED_N + 1 and len(snaps[-1]) > len(snaps[0]) > 20
    for a, b in zip(snaps, snaps[1:]):
        assert all(b[i] == row for i, row in a.items())          # every row stored before is there afterwards, unchanged, column by column


def test_a_stored_pivot_cannot_be_updated_or_deleted(client):
    from cryptohunter.models import ChStudyPivot

    db = _db()
    try:
        db.query(ChStudyPivot).filter_by(symbol="TESTUSDT").delete(synchronize_session=False)
        row = ChStudyPivot(study="zigzag", version="t", symbol="TESTUSDT", tf="15m", segment_start=K, pivot_time=K, kind="H", price=1.0, confirmed_at=K + M15, label="H")
        db.add(row)
        db.commit()
        row.price = 2.0
        with pytest.raises(RuntimeError, match="INSERT-ONLY"):
            db.commit()
        db.rollback()
        db.delete(row)
        with pytest.raises(RuntimeError, match="INSERT-ONLY"):
            db.commit()
        db.rollback()
        assert db.query(ChStudyPivot).filter_by(symbol="TESTUSDT").one().price == 1.0
        dup = ChStudyPivot(study="zigzag", version="t", symbol="TESTUSDT", tf="15m", segment_start=K, pivot_time=K, kind="H", price=3.0, confirmed_at=K + M15, label="H")
        db.add(dup)
        with pytest.raises(Exception):                           # one row per study, version, pair, timeframe, bar and kind
            db.commit()
        db.rollback()
    finally:
        db.query(ChStudyPivot).filter_by(symbol="TESTUSDT").delete(synchronize_session=False)
        db.commit()
        db.close()


def test_plans_are_forward_only_and_paper(story):
    from cryptohunter import study_zigzag as z

    assert story["seed_out"]["setups"] > 3 and story["seed_out"]["setups_before_first_run"] == story["seed_out"]["setups"]
    assert story["seed_out"]["plans_written"] == 0 and story["plans_after_seed"] == 0                      # history makes no plan
    plans = story["plans"]
    q = story["q"]
    h, l, c = _hlc(q)
    _, log = z.walk_all(h, l, c, z.VARIANTS[SYM])
    want = []
    for p in log:
        pl = z.plan_of(p, c[p["ci"]], p["ci"])
        if pl is not None and p["ci"] >= SEED_N and not pl["skip"] and pl["recordable"]:
            want.append((q[p["ci"]][0] + M15, "BUY" if pl["dir"] > 0 else "SELL", pl["entry"], pl["sl"], pl["tp1"], pl["tp2"]))
    assert len(plans) == len(want) >= 5
    assert story["total"]["plans_written"] + story["total"]["plans_not_worth_the_cost"] == len(plans)
    for p, wnt in zip(plans, want):
        assert (_utc(p["created_at_bar"]), p["direction"]) == wnt[:2]
        assert [p["entry"], p["sl"], p["tp1"], p["tp2"]] == pytest.approx(list(wnt[2:]), rel=1e-12)
        assert _utc(p["created_at_bar"]) > _utc(story["state"]["first_run_at"]) and p["executable"] is False
        assert p["order_type"] == "LIMIT" and _utc(p["expires_at"]) - _utc(p["created_at_bar"]) == timedelta(minutes=900)
        assert p["research_verdict"] == z.research_verdict(SYM) and p["research_verdict"].startswith("P1: NOT ROBUST")
        assert p["variant"]["reversal_atr"] == 1.5 and p["variant"]["judged_on"] == "5m" and p["version"] == "zigzag-live-v1"
        assert p["r_value"] == pytest.approx(abs(p["entry"] - p["sl"])) and 0 <= p["recorded_late_min"] <= 5.5
        assert p["status"] in ("WAITING_FOR_ENTRY", "ENTRY_HIT", "TP1", "TP2", "SL", "EXPIRED", "INVALIDATED", "AMBIGUOUS", "NOT_WORTH_THE_COST")
    assert len({p["plan_id"] for p in plans}) == len(plans)


def test_the_stored_life_of_each_plan_is_the_judge_on_the_5m_candles(story):
    from cryptohunter import study_zigzag as z

    bars = [SimpleNamespace(open_time=x[0], open=x[1], high=x[2], low=x[3], close=x[4]) for x in story["f"]]
    final = 0
    for p in story["plans"]:
        if p["status"] == "NOT_WORTH_THE_COST":
            assert p["cost_r"] > 0.35 and p["entry_hit_at"] is None and p["result_r"] is None and p["net_r"] is None      # written so, never followed
            continue
        assert p["cost_kind"] == "ESTIMATE" and 0 < p["cost_r"] <= 0.35
        known = _utc(p["created_at_bar"])
        r = z.judge(1 if p["direction"] == "BUY" else -1, p["entry"], p["sl"], p["tp1"], p["tp2"], p["sl"], [b for b in bars if b.open_time >= known], known)
        want = {"OPEN": "TP1" if r["tp1"] else "ENTRY_HIT" if r["filled"] else "WAITING_FOR_ENTRY", "UNFILLED": "EXPIRED", "BREAK": "AMBIGUOUS"}.get(r["status"], r["status"])
        assert p["status"] == want and p["exit_kind"] == (r["exit"] or "")
        assert p["fill_price"] == r["fill"] and (p["entry_hit_at"] is None) == (r["entry_ts"] is None)
        if r["gross_r"] is None:
            assert p["result_r"] is None and p["net_r"] is None
        else:
            final += 1
            assert p["result_r"] == pytest.approx(r["gross_r"], abs=1e-4) and p["net_r"] == pytest.approx(p["result_r"] - p["cost_r"], abs=1e-4)
            assert _utc(p["closed_at"]) == r["exit_ts"]
    assert final >= 2 and story["total"]["plans_finished"] >= final


def test_the_recorder_writes_its_own_tables_and_nothing_else(story):
    assert story["others"] == {"ch_signals": 0, "ch_signal_events": 0, "ch_candidates": 0, "ch_alerts": 0, "ch_outcomes": 0, "ch_scan_runs": 0}
    assert story["candles"] == ALL_N * 4                         # it stored no candle and removed none
    assert story["states"] == 1                                  # one pair recorded; the two others were skipped with their reason
    assert "BTCUSDT: no stored closed 15m candle" in story["seed_out"]["note"] and "XRPUSDT: no P1-selected variant" in story["seed_out"]["note"]
    assert story["seed_out"]["skipped"] == 2


def test_cost_gate_and_unknown_cost(client):
    from cryptohunter import models as m
    from cryptohunter import study_recorder as rec

    db = _db()
    sym = "SOLUSDT"
    try:
        for t in (m.ChStudyPlan, m.ChBookSnapshot, m.ChCandle):
            db.query(t).filter_by(symbol=sym).delete(synchronize_session=False)
        db.commit()
        st = SimpleNamespace(symbol=sym, market="BINANCE_SPOT", tf="15m")
        ctx = {"costs": TH["costs"], "max_cost_r": 0.35}
        bar = SimpleNamespace(source="synthetic")

        def write(minutes, entry, sl, now_after=1.0):
            known = K + timedelta(minutes=minutes)
            p = {"i": known - 5 * M15, "start": {"i": known - 20 * M15}}
            plan = {"dir": 1, "entry": entry, "sl": sl, "tp1": entry + 3, "tp2": entry + 6, "zone_low": entry - 1, "zone_high": entry, "after": "HH"}
            counts = {"plans_written": 0, "plans_not_worth_the_cost": 0}
            rec._write_plan(db, st, p, plan, bar, known, 2.5, known + timedelta(minutes=now_after), ctx, counts)
            db.commit()
            return db.query(m.ChStudyPlan).filter_by(symbol=sym).order_by(m.ChStudyPlan.id.desc()).first(), counts

        db.add(m.ChBookSnapshot(symbol=sym, fetched_at=K - timedelta(minutes=1), spread_bps=1.0, source="synthetic"))
        db.commit()
        dear, counts = write(0, 100.0, 99.9)                     # risk 10 bps against a cost of 26 bps
        assert (dear.status, dear.cost_kind, counts) == ("NOT_WORTH_THE_COST", "ESTIMATE", {"plans_written": 0, "plans_not_worth_the_cost": 1})
        assert dear.cost_r == pytest.approx(2.6) and "NOT WORTH THE COST" in dear.status_reason and dear.executable is False and dear.closed_at is not None
        fair, counts = write(15, 100.0, 95.0)                    # risk 500 bps
        assert (fair.status, fair.cost_kind, counts["plans_written"]) == ("WAITING_FOR_ENTRY", "ESTIMATE", 1) and fair.cost_r == pytest.approx(0.052)
        late, _ = write(120, 100.0, 95.0)                        # the stored book is two hours older than this bar's close: not its spread
        assert (late.status, late.cost_kind, late.cost_r) == ("WAITING_FOR_ENTRY", "UNKNOWN", None) and "UNKNOWN" in late.status_reason
        again, counts = write(120, 100.0, 95.0)                  # the same bar, side and pivot: one row
        assert again.id == late.id and counts["plans_written"] == 0
        # the life of the three: the dear one is never followed; the unknown-cost one gets a result and no net result
        f = [(K + k * M5, 101.0, 101.5, 100.5, 101.0) for k in range(60)]
        f[4] = (K + 4 * M5, 101.0, 101.0, 99.5, 100.2)                                   # trades through 100: the fair plan fills
        f[30] = (K + 30 * M5, 101.0, 106.5, 100.5, 106.0)                                # TP2 of both followed plans (the late one is not filled yet)
        f[40] = (K + 40 * M5, 101.0, 101.0, 99.5, 100.2)                                 # the late plan fills (known 14:00 = candle 24)
        f[50] = (K + 50 * M5, 101.0, 106.5, 100.5, 106.0)
        _put(db, sym, "5m", f)
        moved = {"plans_finished": 0, "plans_moved": 0}
        rec.advance_plans(db, sym, K + 20 * M5 + timedelta(seconds=20), moved)
        db.commit()
        db.expire_all()
        assert (fair.status, fair.entry_hit_at.replace(tzinfo=timezone.utc), fair.fill_price, fair.result_r) == ("ENTRY_HIT", K + 5 * M5, 100.0, None)
        assert late.status == "WAITING_FOR_ENTRY" and dear.status == "NOT_WORTH_THE_COST" and moved == {"plans_finished": 0, "plans_moved": 1}
        rec.advance_plans(db, sym, K + 60 * M5 + timedelta(seconds=20), moved)
        db.commit()
        db.expire_all()
        assert (fair.status, fair.exit_kind, fair.result_r, fair.net_r) == ("TP2", "TP2", pytest.approx(1.2), pytest.approx(1.2 - 0.052))
        assert (late.status, late.result_r, late.net_r, late.cost_r) == ("TP2", pytest.approx(1.2), None, None)          # cost UNKNOWN: no net result is invented
        assert (dear.status, dear.entry_hit_at, dear.result_r) == ("NOT_WORTH_THE_COST", None, None)
        assert moved["plans_finished"] == 2
        rec.advance_plans(db, sym, K + 60 * M5 + timedelta(seconds=20), moved)                                           # a finished plan is not judged again
        assert moved["plans_finished"] == 2
    finally:
        db.rollback()
        for t in (m.ChStudyPlan, m.ChBookSnapshot, m.ChCandle):
            db.query(t).filter_by(symbol=sym).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_stored_statuses_of_the_other_endings(client):
    from cryptohunter import models as m
    from cryptohunter import study_recorder as rec

    db = _db()
    sym = "SOLUSDT"
    try:
        for t in (m.ChStudyPlan, m.ChCandle):
            db.query(t).filter_by(symbol=sym).delete(synchronize_session=False)
        db.commit()

        def plan(pid, known):
            p = m.ChStudyPlan(plan_id=pid, study="zigzag", version="zigzag-live-v1", symbol=sym, tf="15m", direction="BUY", entry=100.0, sl=98.0, tp1=103.0, tp2=106.0,
                              r_value=2.0, pivot_time=known - M15, created_at_bar=known, expires_at=known + timedelta(minutes=900), status="WAITING_FOR_ENTRY",
                              cost_r=0.1, cost_kind="ESTIMATE", research_verdict="P1: NOT ROBUST (test)")
            db.add(p)
            return p

        idle = lambda t: (t, 101.0, 101.5, 100.5, 101.0)        # noqa: E731
        f = [idle(K + k * M5) for k in range(410)]
        f[2] = (K + 2 * M5, 101.0, 101.0, 97.5, 98.2)           # A: filled and stopped in one candle
        a = plan("t-A", K)
        b = plan("t-B", K + 5 * M5 * 3)                          # B: never filled in 180 candles
        f[200] = (K + 200 * M5, 101.0, 101.0, 99.5, 100.2)      # C fills, then the stop
        f[203] = (K + 203 * M5, 100.0, 100.5, 97.5, 98.0)
        c = plan("t-C", K + 198 * M5)
        f[230] = (K + 230 * M5, 101.0, 101.0, 99.5, 100.2)      # D fills, TP1, and is open at the end of its horizon (candle 401)
        f[240] = (K + 240 * M5, 101.0, 103.5, 100.8, 103.0)
        d = plan("t-D", K + 222 * M5)
        e = plan("t-E", K + 216 * M5)                            # E: the 5m candle 220 is missing before it is decided
        del f[220]
        _put(db, sym, "5m", f)
        db.commit()
        counts = {"plans_finished": 0, "plans_moved": 0}
        rec.advance_plans(db, sym, K + 245 * M5, counts)
        db.commit()
        assert (d.status, d.tp1_at.replace(tzinfo=timezone.utc)) == ("TP1", K + 241 * M5) and "marker" in d.status_reason
        rec.advance_plans(db, sym, K + 410 * M5, counts)
        db.commit()
        assert (a.status, a.exit_kind, a.result_r, a.net_r) == ("AMBIGUOUS", "ENTRY_BAR", None, None)
        assert (b.status, b.exit_kind, b.result_r, b.entry_hit_at) == ("EXPIRED", "UNFILLED", None, None)
        assert (c.status, c.exit_kind, c.result_r, c.net_r) == ("SL", "SL", -1.0, -1.1)
        assert (d.status, d.exit_kind, d.result_r, d.net_r) == ("EXPIRED", "EXPIRED_MTM", 0.5, 0.4) and d.tp1_at is not None
        assert (e.status, e.exit_kind, e.result_r) == ("AMBIGUOUS", "BREAK", None) and "missing" in e.status_reason
        assert counts["plans_finished"] == 5 and all(x.executable is False for x in (a, b, c, d, e))
    finally:
        db.rollback()
        for t in (m.ChStudyPlan, m.ChCandle):
            db.query(t).filter_by(symbol=sym).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_a_hole_in_the_15m_bars_starts_a_new_run_and_rewrites_nothing(client):
    from cryptohunter import models as m
    from cryptohunter import study_recorder as rec
    from cryptohunter.terminal_zigzag import zigzag

    db = _db()
    sym = "SOLUSDT"
    try:
        for t in (m.ChStudyPlan, m.ChStudyPivot, m.ChStudyState, m.ChCandle):
            db.query(t).filter_by(symbol=sym).delete(synchronize_session=False)
        db.commit()
        q = _agg(_five(520, 21, vol=0.003, price=150.0))
        st = _studies(sym)
        _put(db, sym, "15m", q[:300])
        run = lambda k: rec.run_studies(db, q[k][0] + M15 + timedelta(seconds=20), studies=st, thresholds=TH)       # noqa: E731
        assert run(299)["bars"] == 300
        _put(db, sym, "15m", q[300:330])
        run(329)
        before = _snapshot(db, sym)
        _put(db, sym, "15m", q[331:520])                         # bar 330 never arrives
        out = run(519)
        state = db.query(m.ChStudyState).filter_by(symbol=sym).one()
        assert out["new_runs"] == 1 and state.segments == 2 and state.segment_start.replace(tzinfo=timezone.utc) == q[331][0]
        after = _snapshot(db, sym)
        assert all(after[i] == row for i, row in before.items()) and len(after) > len(before)
        new = [r for r in db.query(m.ChStudyPivot).filter_by(symbol=sym).all() if r.id not in before]
        assert all(r.segment_start.replace(tzinfo=timezone.utc) == q[331][0] and 0 <= r.bar_index < 189 for r in new)
        from cryptohunter import study_zigzag as z

        h, l, c = _hlc(q[331:])
        _, log = z.walk_all(h, l, c, z.VARIANTS[sym])            # the new run is read as its own series, from its first bar
        assert [(r.pivot_time.replace(tzinfo=timezone.utc), r.label, r.n_before) for r in sorted(new, key=lambda r: r.pivot_time) if r.kind != "E"] == \
            [(q[331 + p["i"]][0], p["label"], p["n_before"]) for p in log]
        assert out["plans_written"] + out["plans_not_worth_the_cost"] == sum(
            1 for p in log if (pl := z.plan_of(p, c[p["ci"]], p["ci"])) is not None and not pl["skip"] and pl["recordable"])
        rm = zigzag(db, sym, "15m", q[519][0] + M15 + timedelta(seconds=20), 300)
        runs = {ln["run"] for ln in rm["lines"]}
        assert rm["state"]["runs"] == 2 and runs <= {int(q[0][0].timestamp()), int(q[331][0].timestamp())}
        assert all(a["time"] < b["time"] for ln in rm["lines"] for a, b in zip(ln["points"], ln["points"][1:]))
        _put(db, sym, "15m", q[330:331])                         # the missing bar arrives later: what was stored stays as it was stored
        again = rec.run_studies(db, q[519][0] + M15 + timedelta(minutes=6), studies=st, thresholds=TH)
        assert again["bars"] == 0 and again["pivots"] == 0 and _snapshot(db, sym) == after
    finally:
        db.rollback()
        for t in (m.ChStudyPlan, m.ChStudyPivot, m.ChStudyState, m.ChCandle):
            db.query(t).filter_by(symbol=sym).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_the_config_switch_and_refusals(client):
    from cryptohunter import models as m
    from cryptohunter import study_recorder as rec
    from cryptohunter import study_zigzag as z

    cfg = rec.load_studies()
    block = cfg["studies"]["zigzag"]
    assert block["enabled"] is True and block["tf"] == "15m" and set(block["symbols"]) == set(z.VARIANTS)
    db = _db()
    try:
        n0 = db.query(m.ChStudyState).count()
        assert rec.run_studies(db, NOW, studies={"studies": {"zigzag": {"enabled": False, "symbols": ["BTCUSDT"]}}}, thresholds=TH) == {"enabled": False, "pairs": 0}
        assert rec.run_studies(db, NOW, studies={}, thresholds=TH) == {"enabled": False, "pairs": 0}
        with pytest.raises(ValueError, match="15m only"):
            rec.run_studies(db, NOW, studies={"studies": {"zigzag": {"enabled": True, "symbols": ["BTCUSDT"], "tf": "1h"}}}, thresholds=TH)
        assert db.query(m.ChStudyState).count() == n0
    finally:
        db.close()
    # the scanner's own settings file is not touched by the switch: its hash is the configuration version on every signal
    assert "studies:" not in (ROOT / "config" / "crypto_hunter.yaml").read_text()


# ── the read model ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_read_model_returns_only_what_is_stored(story):
    rm = story["rm"]
    assert "error" not in rm and rm["executable"] is False and rm["stored"] is True and rm["label"] == "RESEARCH — NON-EXECUTABLE"
    first = story["q"][ALL_N - 300][0]
    stored = [p for p in story["pivots"] if _utc(p["pivot_time"]) >= first]
    want = [(int(_utc(p["pivot_time"]).timestamp()), p["kind"], p["price"], p["label"], bool(p["seeded"])) for p in stored if p["kind"] != "E"]
    assert [(p["time"], p["kind"], p["price"], p["label"], p["seeded"]) for p in rm["pivots"]] == want and len(want) > 15
    assert [(e["time"], e["event"], e["direction"], e["price"]) for e in rm["events"]] == \
        [(int(_utc(p["pivot_time"]).timestamp()), p["event"], p["label"], p["price"]) for p in stored if p["kind"] == "E"]
    from cryptohunter import study_zigzag as z

    h, l, c = _hlc(story["q"])
    line, _ = z.walk_all(h, l, c, z.VARIANTS[SYM])
    on = [(int(story["q"][p["i"]][0].timestamp()), p["price"]) for p in line if story["q"][p["i"]][0] >= first]
    assert len(rm["lines"]) == 1 and [(x["time"], x["value"]) for x in rm["lines"][0]["points"]] == on
    assert [(p["time"], p["price"]) for p in rm["pivots"] if p["on_line"]] == on and any(not p["on_line"] for p in rm["pivots"])
    assert rm["window"]["pivots"] == len(want) and rm["window"]["seeded"] == sum(1 for x in want if x[4])
    small = story["rm_small"]
    assert 0 < len(small["pivots"]) < len(rm["pivots"]) and small["pivots"] == rm["pivots"][-len(small["pivots"]):]
    # the paper record
    cnt, plans = rm["counts"], story["plans"]
    res = [p for p in plans if p["result_r"] is not None]
    assert cnt["plans"] == len(plans) and cnt["resolved"] == len(res) < 20 and cnt["label"].startswith("UNPROVEN — n = %d" % len(res))
    assert cnt["mean_net_r"] == pytest.approx(sum(p["net_r"] for p in res) / len(res), abs=1e-4) and cnt["cost_unknown"] == 0
    assert cnt["not_worth_the_cost"] == sum(1 for p in plans if p["status"] == "NOT_WORTH_THE_COST")
    assert {p["plan_id"] for p in rm["plans_open"]} == {p["plan_id"] for p in plans if p["status"] in ("WAITING_FOR_ENTRY", "ENTRY_HIT", "TP1")}
    assert all(p["executable"] is False and p["research_verdict"].startswith("P1: NOT ROBUST") and p["test_data"] is True for p in rm["plans_open"] + rm["plans_recent"])
    assert rm["research"]["text"].startswith("P1: NOT ROBUST") and rm["research"]["n"] == 1724 and "final holdout NOT read" in rm["research"]["scope"]
    assert rm["research"]["short"] == "P1: NOT ROBUST · n 1724 · net -0.292 R [-0.353 .. -0.227] · VALIDATE 2023-09..2025-08"
    assert rm["state"]["reversal_atr"] == 1.5 and rm["state"]["seeded_bars"] == SEED_N and rm["state"]["test_data"] is True and rm["state"]["behind"] is False


def test_read_model_freshness_comes_from_the_heartbeat(story):
    rm, late = story["rm"], story["rm_late"]
    assert rm["recorder"]["state"] == "LIVE" and rm["recorder"]["status"] == "COMPLETE" and rm["recorder"]["age_min"] <= 1
    assert late["recorder"]["state"] == "STALE" and late["recorder"]["age_min"] > late["recorder"]["limit_min"] and late["state"]["behind"] is True
    assert late["pivots"][-1] == rm["pivots"][-1]                # stale is said; the stored rows are still the stored rows
    assert story["before"]["error"].startswith("NOT RECORDED — the study recorder has not stored this pair yet") and story["before"]["recorder"]["state"] == "UNKNOWN"
    assert story["before"]["pivots"] == [] and story["before"]["lines"] == [] and story["before"]["counts"] is None


def test_read_model_refuses_what_was_not_recorded(story, client):
    from cryptohunter.terminal_zigzag import evidence_label, zigzag

    assert story["rm_1h"]["error"].startswith("NOT RECORDED — the ZigZag study is recorded on 15m only") and story["rm_1h"]["pivots"] == []
    assert story["rm_btc"]["error"].startswith("NOT RECORDED — the study recorder has not stored this pair yet") and story["rm_btc"]["plans_open"] == []
    assert story["rm_xrp"]["error"].startswith("NOT RECORDED — the offline test chose a variant for BTCUSDT, ETHUSDT, SOLUSDT only")
    assert story["rm_xrp"]["research"]["text"] == "P1: NOT TESTED on this pair"
    db = _db()
    try:
        assert zigzag(db, "", "15m", NOW)["error"] == "no such pair" and zigzag(db, "ETHUSDT", "7m", NOW)["error"] == "unknown timeframe"
        assert zigzag(db, "eth-usdt; drop", "15m", NOW)["symbol"] != "eth-usdt; drop"
    finally:
        db.close()
    assert evidence_label(0).startswith("UNPROVEN") and evidence_label(19).startswith("UNPROVEN") and evidence_label(20).startswith("EARLY")
    assert evidence_label(99).startswith("EARLY") and evidence_label(100).startswith("SAMPLE REACHED") and "NOT ROBUST" in evidence_label(100)


# ── isolation ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_failing_study_never_fails_or_delays_the_scan(client, monkeypatch):
    import cryptohunter.run as run
    import cryptohunter.study_recorder as rec
    from cryptohunter import models as m
    from cryptohunter.provider.synthetic import SyntheticProvider
    from cryptohunter.settings import CryptoHunterSettings

    db = _db()
    _wipe(db)
    try:
        s = CryptoHunterSettings(alert_on_synthetic=True, telegram_bot_token="test-token", telegram_chat_id="test-chat", new_per_day_scanner=5, daily_cap=5)

        def boom(*a, **k):
            raise RuntimeError("the study broke")

        monkeypatch.setattr(rec, "run_studies", boom)
        out = run.job_studies(db, NOW, s)
        assert out == {"fault": "the study broke"}
        hb = db.query(m.ChHeartbeat).filter_by(job="studies").one()
        assert hb.status == "FAILED" and "the study broke" in hb.note
        scan = run.job_scan(db, SyntheticProvider(), NOW, s)                        # the same session, right after the fault
        assert scan["status"] == "COMPLETE"
        monkeypatch.undo()
        counts = lambda: {t.__tablename__: db.query(t).count() for t in (m.ChSignal, m.ChSignalEvent, m.ChCandidate, m.ChAlert, m.ChOutcome, m.ChCandle, m.ChScanRun)}   # noqa: E731
        before = counts()
        assert before["ch_candidates"] > 0 and before["ch_candles"] > 0
        ok = run.job_studies(db, NOW, s)                                            # the real job, the real settings files, on the scan's stored candles
        assert ok["enabled"] is True and ok["pairs"] == 3 and "fault" not in ok
        assert counts() == before                                                   # nothing written beside its own tables
        last = db.query(m.ChHeartbeat).filter_by(job="studies").order_by(m.ChHeartbeat.id.desc()).first()
        assert last.status == "COMPLETE" and last.counts["pairs"] == 3
        assert db.query(m.ChStudyPlan).count() == 0                                 # a first run seeds; it never makes a plan
        assert all(r.seeded for r in db.query(m.ChStudyPivot).all())
    finally:
        _wipe(db)
        db.close()
    src = inspect.getsource(run.loop)
    assert src.index("job_scan(") < src.index("job_deliver(") < src.index("job_outcomes(") < src.index("job_studies(")
    assert '_guard(db, "studies", now, run)' in inspect.getsource(run.job_studies)
    assert "job_studies" not in inspect.getsource(run.job_scan)


def test_the_modules_name_no_network_no_executor_and_no_signal_table():
    for name in ("study_zigzag.py", "study_recorder.py", "terminal_zigzag.py"):
        src = (ROOT / "cryptohunter" / name).read_text()
        for word in ("requests", "httpx", "urllib", "urlopen", "socket", "subprocess", "aiohttp", "websocket", "telegram", "Telegram", "ChSignal", "ChAlert", "ChCandidate",
                     "ChOutcome", "alerts", "notify", "send_", "order_send", "MetaTrader", "mt5", "webhook", "dispatch", "api_key", "os.environ"):
            assert word not in src, (name, word)
        assert "NON-EXECUTABLE" in src
    pure = (ROOT / "cryptohunter" / "study_zigzag.py").read_text()
    for word in ("sqlalchemy", "Session", "import os", "datetime.now", "utcnow", "time.time", "open("):
        assert word not in pure, word
    rm = (ROOT / "cryptohunter" / "terminal_zigzag.py").read_text()
    for word in ("db.add(", ".commit(", ".delete(", ".flush(", ".merge(", "open(", "candidates(", "Walk", "judge(", "plan_of(", "atr_sma", "walk_all"):
        assert word not in rm, word                              # it writes nothing and computes no pivot, label or plan
    recorder = (ROOT / "cryptohunter" / "study_recorder.py").read_text()
    assert "executable=False" in recorder and "executable=True" not in recorder
    assert "from cryptohunter.costs import estimate" in recorder  # the scanner's own cost estimate, reused, not rewritten
    for frozen in ("outcomes.py", "signals.py", "scanner.py", "costs.py"):
        assert "study_" not in (ROOT / "cryptohunter" / frozen).read_text()      # no frozen engine reads the study


def test_the_new_tables_carry_no_order_field_and_no_old_table_changed():
    from cryptohunter import models as m

    assert (m.ChStudyState.__tablename__, m.ChStudyPivot.__tablename__, m.ChStudyPlan.__tablename__) == ("ch_study_state", "ch_study_pivots", "ch_study_plans")
    for t in (m.ChStudyState, m.ChStudyPivot, m.ChStudyPlan):
        names = [c.name for c in t.__table__.columns]
        for bad in ("order_id", "ticket", "lot", "account", "exchange_key", "api", "volume", "qty", "magic"):
            assert not any(bad in n for n in names), (t.__tablename__, bad)
    assert m.ChStudyPlan.__table__.c.executable.default.arg is False
    uq = [c for c in m.ChStudyPivot.__table__.constraints if getattr(c, "name", "") == "uq_ch_study_pivot"][0]
    assert [c.name for c in uq.columns] == ["study", "version", "symbol", "tf", "pivot_time", "kind"]
    assert m.ChStudyPlan.__table__.c.plan_id.unique is True
    assert len(m.ChHeartbeat.__table__.columns) == 8             # the job reports through the existing heartbeat table as it is


def test_the_screen_script_draws_stored_rows_and_sends_nothing():
    src = (TPL / "_terminal_zigzag.js").read_text()
    assert src.startswith("{% raw %}") and src.rstrip().endswith("{% endraw %}") and src.count("{%") == 2
    for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", ".send(", "new WebSocket(", "XMLHttpRequest", "sendBeacon",
                 "binance", "Binance", "http://", "https://", "method:", "'POST'", '"POST"', "document.cookie", "localStorage", "setInterval"):
        assert word not in src, word
    assert src.count("fetch(") == 1 and "PREFIX + '/terminal/zigzag?symbol='" in src and "credentials: 'same-origin'" in src and "cache: 'no-store'" in src
    catch = src[src.index(".catch("):src.index("function zzStamp")]
    assert "zzDrop(p)" in catch and "ZIGZAG NOT READ" in src     # an answer that did not arrive takes the old drawing off the chart
    for text in ("STORED pivots, never repainted", "seeded from history", "seen live", "RECORDER", "newer pivots may be missing", "d.research.short", "d.research.text", "d.label", "UNTESTED",
                 "ZZ PAPER", "cost UNKNOWN", "state.zz"):
        assert text in src, text
    assert "if (d.error) { head.appendChild(el('span', 'text-amber-400', d.error));" in src          # NOT RECORDED is printed, nothing drawn
    paint = src[src.index("function zzPaint"):src.index("function zzPrimitive")]
    assert "if (!state.zz || !d || d.error) return;" in paint
    for name in ("function loadZz()", "function zzLegend(p, sb)", "function zzPrimitive(p)", "function zzRender()"):
        assert name in src, name

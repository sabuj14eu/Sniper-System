"""CRYPTO HUNTER TERMINAL, v5.301 — the market overview: every pair of the scanner's newest list, three layers,
and Early Movers as MEASUREMENTS.

Shyam, 26 Dec 2026: "Core Markets — BTC, ETH and other highly liquid markets · Active Markets — SOL, XRP and
qualifying altcoins · Early Movers — detect unusual volume, volatility and price acceleration" and "can get full
market overview then you select what you want". What these tests hold:
- ONE layer rule in one place; the 500M line is a label and never changes what is admitted;
- the scanner's own reason reaches the screen word for word, and a name rule is read from it once;
- a list older than twice its rebuild time says STALE; no list says NO LIST;
- "vol ×", the range ratio and the trade ratio are the pair's number over the MEDIAN of its own earlier lists of the
  last 30 days, checked against a second plain computation; fewer than 8 earlier lists = no ratio, with the reason;
- the price change is against the stored list nearest to 24 hours earlier, or NOT AVAILABLE with the reason;
- the overview's header, share and six lists against a second plain computation; a tokenized stock, a stablecoin
  base, a pair on BREAK and a dust pair enter no list, a liquid pair that is NOT SCANNED does;
- four queries whatever the number of pairs; nothing is written; no engine module reads it; the script sends nothing.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

import pytest

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 26, 16, 0, tzinfo=timezone.utc)
TPL = ROOT / "app" / "templates" / "dash" / "cryptohunter"
R_VOL = "24h quote volume {m:.1f}M below 20M"
R_STABLE = "base USD1 excluded (stablecoin / fiat / wrapped twin)"
R_STOCK = "base NVDAB excluded (tokenized stock — an equity tracker, not a crypto asset)"
R_BREAK = "status BREAK — not TRADING"
R_LEV = "leveraged token (UP/DOWN/BULL/BEAR) — excluded"


def _db():
    from app.database import SessionLocal

    return SessionLocal()


def _wipe(db):
    from cryptohunter.models import ChUniverse

    db.query(ChUniverse).delete(synchronize_session=False)
    db.commit()


@pytest.fixture()
def db(client):
    s = _db()
    _wipe(s)
    yield s
    s.rollback()
    _wipe(s)
    s.close()


def _row(symbol, qv=None, last=None, rng=None, trades=None, spread=None, admitted=False, reason="", status="TRADING"):
    return {"symbol": symbol, "base": symbol[:-4], "quote": "USDT", "status": status, "last_price": last, "quote_volume_24h": qv, "volatility_24h_pct": rng,
            "n_trades_24h": trades, "spread_bps": spread, "admitted": admitted, "reason": reason or ("admitted" if admitted else ""), "rule": "crypto-universe-v1@test@r1",
            "rule_version": "r1", "data_quality": "OK", "market": "BINANCE_SPOT", "witness": False}


def _snap(db, when, rows):
    from cryptohunter.models import ChUniverse

    sid = f"uni-{when:%Y%m%d-%H%M%S}"
    db.bulk_insert_mappings(ChUniverse, [{**r, "snapshot_id": sid, "built_at": when} for r in rows])
    db.commit()
    return sid


def _pairs(k: int = 0, newest: bool = False):
    """One list. `k` = how many lists back (0 = the newest); the numbers move with it so that medians are not trivial."""
    wob = 1 + 0.03 * ((k * 7) % 5)                                       # 1.00 … 1.12, repeating
    rows = [
        _row("BTCUSDT", 900e6 * wob, 100000.0 - 500 * k, 2.0 + 0.1 * k, 4_000_000 + 1000 * k, 0.1, True),
        _row("ETHUSDT", 400e6 * wob, 4000.0 + 10 * k, 3.0, 2_000_000, 0.2, True),
        _row("SOLUSDT", 120e6 * wob, 200.0, 4.0, 900_000, 0.5, True),
        _row("MOVEUSDT", 9e6 if newest else 2e6 * wob, 1.30 if newest else 1.00, 22.0 if newest else 6.0, 90_000 if newest else 20_000, 4.0, False, R_VOL.format(m=9.0 if newest else 2.0 * wob)),
        _row("DROPUSDT", 6e6 * wob, 0.80 if newest else 1.00, 9.0, 30_000, 5.0, False, R_VOL.format(m=6.0 * wob)),
        _row("FLATUSDT", 3e6 * wob, 5.0, 1.0, 10_000, 6.0, False, R_VOL.format(m=3.0 * wob)),
        _row("DUSTUSDT", 0.4e6 if newest else 0.05e6, 0.002 if newest else 0.001, 40.0, 900 if newest else 100, 80.0, False, R_VOL.format(m=0.4 if newest else 0.1)),
        _row("USD1USDT", 300e6 if newest else 30e6, 1.0, 0.1, 500_000 if newest else 50_000, 0.1, False, R_STABLE),
        _row("NVDABUSDT", 80e6 if newest else 8e6, 190.0 if newest else 100.0, 30.0, 400_000 if newest else 40_000, 2.0, False, R_STOCK),
        _row("HALTUSDT", 70e6 if newest else 7e6, 9.0 if newest else 3.0, 35.0, 300_000 if newest else 30_000, 3.0, False, R_BREAK, status="BREAK"),
        _row("BTCUPUSDT", 60e6 if newest else 6e6, 20.0, 25.0, 200_000 if newest else 20_000, 5.0, False, R_LEV),
    ]
    return rows


def _store(db, earlier: int = 10, step_h: float = 6.0):
    """The newest list at NOW − 1 h and `earlier` lists before it, `step_h` apart (so one lies exactly 24 h before)."""
    built = NOW - timedelta(hours=1)
    for k in range(earlier, 0, -1):
        _snap(db, built - timedelta(hours=step_h * k), _pairs(k))
    return _snap(db, built, _pairs(0, newest=True)), built


def _by(out):
    return {r["symbol"]: r for r in out["rows"]}


# ── the layer rule ──────────────────────────────────────────────────────

def test_the_layer_rule_is_written_once_and_never_changes_what_is_admitted(db):
    from cryptohunter import terminal_market as tm
    from cryptohunter.models import ChUniverse

    assert tm.CORE_MIN_QUOTE_VOLUME_24H == 500_000_000.0
    assert tm.layer_of(True, 500_000_000.0) == "CORE" and tm.layer_of(True, 499_999_999.0) == "ACTIVE" and tm.layer_of(True, None) == "ACTIVE"
    # a huge volume does not make a pair the rule did not admit CORE, and a name rule is not "not scanned yet"
    assert tm.layer_of(False, 9e9, "TRADING", R_VOL.format(m=3.0)) == "NOT SCANNED"
    assert tm.layer_of(False, 9e9, "TRADING", R_STABLE) == "EXCLUDED" and tm.layer_of(False, 9e9, "TRADING", R_STOCK) == "EXCLUDED"
    assert tm.layer_of(False, 9e9, "BREAK", R_BREAK) == "EXCLUDED" and tm.layer_of(False, 9e9, "HALT", "") == "EXCLUDED" and tm.layer_of(False, None, "TRADING", R_LEV) == "EXCLUDED"
    src = (ROOT / "cryptohunter" / "terminal_market.py").read_text()
    assert src.count("500_000_000") == 1 and src.count("= 3.0 ") == 1 and src.count("1_000_000.0") == 1          # each number is written once
    sid, _ = _store(db)
    stored = {u.symbol: (u.admitted, u.reason, u.quote_volume_24h) for u in db.query(ChUniverse).filter_by(snapshot_id=sid).all()}
    out = tm.market(db, NOW)
    rows = _by(out)
    assert set(rows) == set(stored) and out["counts"]["total"] == len(stored) == out["total"] == out["shown"]
    for sym, r in rows.items():
        assert r["admitted"] is stored[sym][0] and r["reason"] == stored[sym][1] and r["quote_volume_24h"] == stored[sym][2], sym     # word for word, flag as stored
    assert rows["BTCUSDT"]["layer"] == "CORE" and rows["ETHUSDT"]["layer"] == "ACTIVE" and rows["SOLUSDT"]["layer"] == "ACTIVE"      # ETH at 400M: admitted, below the line
    assert rows["MOVEUSDT"]["layer"] == "NOT SCANNED" and rows["DUSTUSDT"]["layer"] == "NOT SCANNED"
    assert [rows[s]["layer"] for s in ("USD1USDT", "NVDABUSDT", "HALTUSDT", "BTCUPUSDT")] == ["EXCLUDED"] * 4
    assert [rows[s]["excluded_by"] for s in ("USD1USDT", "NVDABUSDT", "HALTUSDT", "BTCUPUSDT")] == ["stablecoin / fiat / wrapped twin", "tokenized stock", "status not TRADING", "leveraged token"]
    assert out["counts"] == {"CORE": 1, "ACTIVE": 2, "NOT SCANNED": 4, "EXCLUDED": 4, "UNUSUAL": 1, "total": 11}
    assert "not a gate" in out["layer_note"] and "LABEL" in out["layer_note"] and "500M" in out["layer_note"] and out["executable"] is False
    assert out["snapshot"]["test_data"] is False
    # the order: layer first, then stored volume
    assert [r["symbol"] for r in out["rows"]][:4] == ["BTCUSDT", "ETHUSDT", "SOLUSDT", "MOVEUSDT"]
    # the small answer for Market Watch's tags names admitted pairs only
    tags = tm.layers(db, NOW)
    assert tags["layers"] == {"BTCUSDT": "CORE", "ETHUSDT": "ACTIVE", "SOLUSDT": "ACTIVE"} and tags["snapshot"]["snapshot_id"] == sid
    # filters cut the answer, never the counts
    assert [r["symbol"] for r in tm.market(db, NOW, layer="core")["rows"]] == ["BTCUSDT"]
    assert [r["symbol"] for r in tm.market(db, NOW, layer="UNUSUAL")["rows"]] == ["MOVEUSDT"]
    assert {r["symbol"] for r in tm.market(db, NOW, layer="scanned")["rows"]} == {"BTCUSDT", "ETHUSDT", "SOLUSDT"}
    one = tm.market(db, NOW, q="btc", limit=1)
    assert one["total"] == 2 and one["shown"] == 1 and len(one["rows"]) == 1 and one["counts"]["total"] == 11


def test_the_scanners_own_reasons_are_read_once_and_passed_word_for_word(client):
    """The reasons are the ones universe.py really writes: a list built by the scanner's own rule on the synthetic exchange."""
    from cryptohunter import terminal_market as tm
    from cryptohunter.config import load_universe_rule
    from cryptohunter.models import ChCandle, ChCoverage, ChProviderEvent, ChUniverse
    from cryptohunter.provider.synthetic import SyntheticProvider
    from cryptohunter.universe import build_universe

    db = _db()
    _wipe(db)
    try:
        at = datetime(2026, 10, 21, 12, 0, tzinfo=timezone.utc)
        info = build_universe(db, SyntheticProvider(), at, load_universe_rule(), force=True)
        stored = {u.symbol: u for u in db.query(ChUniverse).filter_by(snapshot_id=info["snapshot_id"]).all()}
        out = tm.market(db, at + timedelta(minutes=5))
        rows = _by(out)
        assert set(rows) == set(stored) and len(rows) >= 15
        assert out["snapshot"]["test_data"] is True and out["snapshot"]["built_by"].startswith("crypto-universe-v1@synthetic@")      # a synthetic list says so
        for sym, u in stored.items():
            assert rows[sym]["reason"] == u.reason and rows[sym]["admitted"] is u.admitted, sym
        assert rows["USD1USDT"]["layer"] == "EXCLUDED" and rows["USD1USDT"]["excluded_by"] == "stablecoin / fiat / wrapped twin"
        assert rows["SPCXBUSDT"]["layer"] == "EXCLUDED" and rows["SPCXBUSDT"]["excluded_by"] == "tokenized stock"
        assert rows["BTCUPUSDT"]["layer"] == "EXCLUDED" and rows["BTCUPUSDT"]["excluded_by"] == "leveraged token"
        assert rows["HALTUSDT"]["layer"] == "EXCLUDED" and rows["HALTUSDT"]["excluded_by"] == "status not TRADING"
        assert rows["THINUSDT"]["layer"] == "NOT SCANNED" and "below 20M" in rows["THINUSDT"]["reason"]              # a threshold of the rule is not a name rule
        assert rows["WIDEUSDT"]["layer"] == "NOT SCANNED" and rows["NEWUSDT"]["layer"] == "NOT SCANNED"
        assert rows["BTCUSDT"]["layer"] == "CORE" and rows["SOLUSDT"]["layer"] == "ACTIVE" and rows["SOLUSDT"]["reason"] == "admitted"
        # one list only: no ratio from nothing, no change against nothing
        assert rows["BTCUSDT"]["vol_x"] is None and "at least 8" in rows["BTCUSDT"]["why"]["vol_x"] and rows["BTCUSDT"]["chg_24h_pct"] is None
        assert rows["BTCUSDT"]["why"]["chg_24h_pct"] == "NOT AVAILABLE — no earlier list is stored"
    finally:
        db.rollback()
        for t in (ChCandle, ChCoverage, ChProviderEvent):
            db.query(t).delete(synchronize_session=False)
        _wipe(db)
        db.close()


# ── never shown as current ──────────────────────────────────────────────

def test_a_list_older_than_twice_its_rebuild_time_is_stale_and_no_list_says_so(db):
    from cryptohunter import terminal_market as tm

    empty = tm.market(db, NOW)
    assert empty["snapshot"]["state"] == "NO LIST" and empty["rows"] == [] and empty["overview"] is None and empty["counts"]["total"] == 0
    assert tm.layers(db, NOW)["layers"] == {}
    _, built = _store(db, earlier=1)
    fresh = tm.market(db, built + timedelta(hours=12))["snapshot"]
    assert fresh["state"] == "LIST" and fresh["age_h"] == 12.0 and fresh["stale_after_h"] == 12.0 and "not live" in fresh["note"] and "rebuilt every 6 hours" in fresh["note"]
    old = tm.market(db, built + timedelta(hours=12, minutes=6))
    assert old["snapshot"]["state"] == "STALE" and old["snapshot"]["note"].startswith("STALE — the newest list is 12.1 h old") and "not the market now" in old["snapshot"]["note"]
    assert old["overview"]["at"]["state"] == "STALE" and all(v["state"] == "STALE" for v in old["overview"]["lists"].values())       # every card carries it
    assert tm.layers(db, built + timedelta(hours=13))["snapshot"]["state"] == "STALE"
    # the rebuild time is the scanner's setting, not a number of this module
    assert tm.market(db, built + timedelta(hours=7), rebuilt_every_h=3.0)["snapshot"]["state"] == "STALE"
    assert tm.market(db, built + timedelta(hours=7), rebuilt_every_h=6.0)["snapshot"]["state"] == "LIST"


# ── the measurements ────────────────────────────────────────────────────

def test_vol_x_is_the_number_over_the_median_of_the_pairs_own_earlier_lists(db):
    from cryptohunter import terminal_market as tm
    from cryptohunter.models import ChUniverse

    sid, built = _store(db, earlier=10)
    # a list of 31 days ago with wild numbers: outside the 30 days, it must not move a median
    _snap(db, built - timedelta(days=31), [_row("BTCUSDT", 9e12, 1.0, 99.0, 9, 0.1, True), _row("MOVEUSDT", 9e12, 1.0, 99.0, 9, 4.0, False, R_VOL.format(m=1.0))])
    out = tm.market(db, NOW)
    rows = _by(out)
    assert out["history"]["earlier_lists"] == 10 and out["history"]["cut"] == [] and out["history"]["earlier_rows"] == 110

    def plain(sym, col):                                   # the second computation: straight from the table, sorted by hand
        vals = sorted(getattr(u, col) for u in db.query(ChUniverse).filter(ChUniverse.symbol == sym, ChUniverse.snapshot_id != sid,
                                                                         ChUniverse.built_at >= built - timedelta(days=30)).all())
        assert len(vals) == 10
        return (vals[4] + vals[5]) / 2

    for sym in ("BTCUSDT", "MOVEUSDT", "DUSTUSDT", "NVDABUSDT"):
        cur = db.query(ChUniverse).filter_by(snapshot_id=sid, symbol=sym).one()
        assert rows[sym]["vol_x"] == pytest.approx(cur.quote_volume_24h / plain(sym, "quote_volume_24h"), abs=1e-3), sym
        assert rows[sym]["range_x"] == pytest.approx(cur.volatility_24h_pct / plain(sym, "volatility_24h_pct"), abs=1e-3), sym
        assert rows[sym]["trades_x"] == pytest.approx(cur.n_trades_24h / plain(sym, "n_trades_24h"), abs=1e-3), sym
        assert rows[sym]["vol_n"] == 10 and rows[sym]["vol_median"] == pytest.approx(plain(sym, "quote_volume_24h"))
    assert rows["MOVEUSDT"]["vol_x"] > 3 and rows["MOVEUSDT"]["unusual"] is True
    assert rows["BTCUSDT"]["vol_x"] < 1.1 and rows["BTCUSDT"]["unusual"] is False
    # a dust pair, a stablecoin base, a tokenized stock: the ratio is printed, the flag is not theirs
    assert rows["DUSTUSDT"]["vol_x"] == 8.0 and rows["DUSTUSDT"]["unusual"] is False and rows["DUSTUSDT"]["listable"] is False
    assert rows["NVDABUSDT"]["vol_x"] == 10.0 and rows["NVDABUSDT"]["unusual"] is False and rows["USD1USDT"]["unusual"] is False
    assert "UNTESTED" in out["unusual_note"] and "not a signal" in out["unusual_note"] and out["numbers"]["unusual_x"] == 3.0 and out["numbers"]["min_history"] == 8


def test_fewer_than_eight_earlier_lists_give_no_ratio_and_a_capped_read_says_what_was_cut(db, monkeypatch):
    from cryptohunter import terminal_market as tm

    _, built = _store(db, earlier=7)
    rows = _by(tm.market(db, NOW))
    assert rows["MOVEUSDT"]["vol_x"] is None and rows["MOVEUSDT"]["unusual"] is False and rows["MOVEUSDT"]["vol_n"] == 7
    assert rows["MOVEUSDT"]["why"]["vol_x"] == "only 7 earlier lists hold a number for this pair (at least 8 are needed)"
    assert rows["MOVEUSDT"]["range_x"] is None and rows["MOVEUSDT"]["trades_x"] is None
    _snap(db, built - timedelta(hours=48), _pairs(8))                    # the eighth
    rows = _by(tm.market(db, NOW))
    assert rows["MOVEUSDT"]["vol_x"] is not None and rows["MOVEUSDT"]["vol_n"] == 8 and "vol_x" not in rows["MOVEUSDT"]["why"]
    # a pair that is new in the list: counted on its own lists, not on the other pairs'
    _snap(db, built + timedelta(minutes=30), _pairs(0, newest=True) + [_row("FRESHUSDT", 50e6, 2.0, 5.0, 100_000, 3.0, False, "only 2.0 days of history (min 60)")])
    rows = _by(tm.market(db, NOW))
    assert rows["FRESHUSDT"]["vol_x"] is None and rows["FRESHUSDT"]["vol_n"] == 0 and rows["FRESHUSDT"]["layer"] == "NOT SCANNED"
    assert "no stored price for this pair in the list of" in rows["FRESHUSDT"]["why"]["chg_24h_pct"]
    # a median of 0 is not divided by
    assert tm.ratio_to_own_median(5.0, [0.0] * 9) == (None, 0.0, "the pair's own median is 0") and tm.ratio_to_own_median(None, [1.0] * 9)[2] == "no number stored in this list"
    # the read is capped in whole lists, newest first, and the answer says what was left out
    monkeypatch.setattr(tm, "MAX_SNAPSHOTS", 5)
    cut = tm.market(db, NOW)
    assert cut["history"]["earlier_lists"] == 5 and "only the newest 5 were read" in cut["history"]["cut"][0]
    assert _by(cut)["MOVEUSDT"]["vol_x"] is None and "only 5 earlier lists" in _by(cut)["MOVEUSDT"]["why"]["vol_x"]
    monkeypatch.setattr(tm, "MAX_SNAPSHOTS", 150)
    monkeypatch.setattr(tm, "MAX_HISTORY_ROWS", 40)                      # three whole lists of 11 fit, a fourth does not
    cut = tm.market(db, NOW)
    assert cut["history"]["earlier_lists"] == 3 and cut["history"]["earlier_rows"] == 33 and "were not read" in cut["history"]["cut"][0]


def test_the_price_change_is_against_the_list_nearest_to_24_hours_earlier_or_not_available(db):
    from cryptohunter import terminal_market as tm

    _, built = _store(db, earlier=10)                                    # lists every 6 h: one exactly 24 h before (k = 4)
    out = tm.market(db, NOW)
    cmp_ = out["compare"]
    assert cmp_["available"] is True and cmp_["hours"] == 24.0 and cmp_["built_at"] == (built - timedelta(hours=24)).isoformat()
    rows = _by(out)
    assert rows["BTCUSDT"]["chg_24h_pct"] == pytest.approx((100000.0 - (100000.0 - 500 * 4)) / (100000.0 - 500 * 4) * 100, abs=1e-3)
    assert rows["MOVEUSDT"]["chg_24h_pct"] == pytest.approx(30.0) and rows["DROPUSDT"]["chg_24h_pct"] == pytest.approx(-20.0) and rows["FLATUSDT"]["chg_24h_pct"] == 0.0
    assert out["overview"]["at"]["compared_with"] == cmp_["built_at"] and out["overview"]["at"]["list"] == built.isoformat()
    # lists only 10 h and 40 h before: nothing within 20 to 28 hours — no change is invented from the nearer one
    _wipe(db)
    _snap(db, built - timedelta(hours=40), _pairs(4))
    _snap(db, built - timedelta(hours=10), _pairs(1))
    _snap(db, built, _pairs(0, newest=True))
    out = tm.market(db, NOW)
    assert out["compare"]["available"] is False and out["compare"]["why"] == "NOT AVAILABLE — no stored list lies 20 to 28 hours before this one"
    rows = _by(out)
    assert all(r["chg_24h_pct"] is None and r["why"]["chg_24h_pct"] == out["compare"]["why"] for r in rows.values())
    o = out["overview"]
    assert o["btc"]["last"] == 100000.0 and o["btc"]["chg_24h_pct"] is None and o["btc"]["why"] == out["compare"]["why"]
    assert o["volume"]["chg_pct"] is None and o["volume"]["then"] is None and o["volume"]["why"] == out["compare"]["why"] and o["volume"]["total_quote_volume_24h"] > 0
    assert o["breadth"]["compared"] == 0 and o["breadth"]["average_pct"] is None and o["breadth"]["why"] == out["compare"]["why"]
    assert o["lists"]["gainers"]["rows"] == [] and o["lists"]["gainers"]["why"] == out["compare"]["why"] and o["lists"]["losers"]["rows"] == []
    assert o["lists"]["volume"]["rows"] and o["at"]["compared_with"] is None                # what needs no comparison is still shown
    # 28 h is inside, 28.5 h is not
    _wipe(db)
    _snap(db, built - timedelta(hours=28), _pairs(4))
    _snap(db, built, _pairs(0, newest=True))
    assert tm.market(db, NOW)["compare"]["hours"] == 28.0
    _wipe(db)
    _snap(db, built - timedelta(hours=28, minutes=30), _pairs(4))
    _snap(db, built, _pairs(0, newest=True))
    assert tm.market(db, NOW)["compare"]["available"] is False


# ── the overview cards ──────────────────────────────────────────────────

def test_the_header_and_the_share_of_volume_against_a_second_plain_computation(db):
    from cryptohunter import terminal_market as tm
    from cryptohunter.models import ChUniverse

    sid, built = _store(db, earlier=10)
    then_sid = f"uni-{built - timedelta(hours=24):%Y%m%d-%H%M%S}"
    now_rows = db.query(ChUniverse).filter_by(snapshot_id=sid).all()
    then_rows = {u.symbol: u for u in db.query(ChUniverse).filter_by(snapshot_id=then_sid).all()}
    out = tm.market(db, NOW)
    o = out["overview"]
    assert o["btc"] == {"symbol": "BTCUSDT", "last": 100000.0, "chg_24h_pct": pytest.approx((100000.0 - 98000.0) / 98000.0 * 100, abs=1e-3), "why": ""}
    # the total: status TRADING and a stored volume (HALT is on BREAK and is not in it)
    tot_now = sum(u.quote_volume_24h for u in now_rows if u.status == "TRADING" and u.quote_volume_24h is not None)
    tot_then = sum(u.quote_volume_24h for u in then_rows.values() if u.status == "TRADING" and u.quote_volume_24h is not None)
    v = o["volume"]
    assert v["total_quote_volume_24h"] == pytest.approx(tot_now) and v["pairs"] == 10 and v["then"] == pytest.approx(tot_then) and v["pairs_then"] == 10
    assert v["chg_pct"] == pytest.approx((tot_now - tot_then) / tot_then * 100, abs=1e-3) and v["why"] == ""
    # breadth over the pairs that pass the list rule: BTC, ETH, SOL, MOVE, DROP, FLAT
    want = {}
    for u in now_rows:
        if u.symbol in ("BTCUSDT", "ETHUSDT", "SOLUSDT", "MOVEUSDT", "DROPUSDT", "FLATUSDT"):
            want[u.symbol] = (u.last_price - then_rows[u.symbol].last_price) / then_rows[u.symbol].last_price * 100
    b = o["breadth"]
    assert (b["up"], b["down"], b["unchanged"], b["compared"], b["not_compared"]) == (2, 2, 2, 6, 0) and o["listable"] == 6
    assert sum(1 for x in want.values() if x > 0) == 2 and sum(1 for x in want.values() if x < 0) == 2                 # ETH is 40 lower than a day before in this store
    assert b["average_pct"] == pytest.approx(sum(want.values()) / 6, abs=1e-3) and b["median_pct"] == pytest.approx(median(want.values()), abs=1e-3)
    s = o["share"]
    btc = next(u.quote_volume_24h for u in now_rows if u.symbol == "BTCUSDT")
    eth = next(u.quote_volume_24h for u in now_rows if u.symbol == "ETHUSDT")
    assert s["btc_pct"] == pytest.approx(btc / tot_now * 100, abs=0.01) and s["eth_pct"] == pytest.approx(eth / tot_now * 100, abs=0.01)
    assert s["others_pct"] == pytest.approx(100 - s["btc_pct"] - s["eth_pct"], abs=0.01) and s["of"] == pytest.approx(tot_now)
    # what this store cannot say is named, not approximated
    text = " ".join(out["not_built"])
    for word in ("funding", "open interest", "long/short", "liquidations", "taker flow", "fear-and-greed", "price acceleration: NOT AVAILABLE"):
        assert word in text, word
    assert "not live" in o["at"]["not_live"] and "not a signal" in o["note"]


def test_the_six_lists_take_only_pairs_that_pass_the_list_rule(db):
    from cryptohunter import terminal_market as tm

    _store(db, earlier=10)
    out = tm.market(db, NOW)
    lists = out["overview"]["lists"]
    assert list(lists) == ["gainers", "losers", "volume", "volatile", "unusual", "trades"]
    names = {k: [r["symbol"] for r in v["rows"]] for k, v in lists.items()}
    banned = {"NVDABUSDT", "USD1USDT", "HALTUSDT", "BTCUPUSDT", "DUSTUSDT"}          # tokenized stock, stablecoin base, BREAK, leveraged token, dust
    for k, syms in names.items():
        assert not banned & set(syms), k
    # …although each of them would top a list by its numbers alone
    rows = _by(out)
    assert rows["HALTUSDT"]["chg_24h_pct"] == 200.0 and rows["DUSTUSDT"]["range_24h_pct"] == 40.0 and rows["NVDABUSDT"]["vol_x"] == 10.0 and rows["USD1USDT"]["trades_x"] == 10.0
    assert names["gainers"] == ["MOVEUSDT", "BTCUSDT"] and names["losers"] == ["DROPUSDT", "ETHUSDT"]                 # only risers, only fallers, largest first
    assert names["volume"] == ["BTCUSDT", "ETHUSDT", "SOLUSDT", "MOVEUSDT", "DROPUSDT", "FLATUSDT"]
    assert names["volatile"][:2] == ["MOVEUSDT", "DROPUSDT"] and "not a 5-minute measure" in lists["volatile"]["basis"]
    assert names["unusual"] == ["MOVEUSDT"] and names["trades"][0] == "MOVEUSDT" and all(r["trades_x"] > 1 for r in lists["trades"]["rows"])
    # a liquid pair that is NOT SCANNED is in the lists, with its tag and the rule's own reason
    mv = lists["unusual"]["rows"][0]
    assert mv["layer"] == "NOT SCANNED" and mv["admitted"] is False and mv["reason"] == R_VOL.format(m=9.0) and mv["vol_x"] == pytest.approx(rows["MOVEUSDT"]["vol_x"]) and mv["vol_n"] == 10
    assert lists["volume"]["rows"][0]["layer"] == "CORE" and lists["volume"]["rows"][0]["reason"] == "" and lists["volume"]["rows"][1]["layer"] == "ACTIVE"
    for v in lists.values():
        assert v["list"] == out["overview"]["at"]["list"] and v["compared_with"] == out["overview"]["at"]["compared_with"] and "not live" in v["not_live"]
    rule = out["list_rule"]
    assert rule == tm.LIST_RULE == out["overview"]["list_rule"] and "1M USDT" in rule and "DISPLAY floor" in rule and "not a gate" in rule and "tokenized stock" in rule
    assert tm.listable("TRADING", R_VOL.format(m=1.0), 1_000_000.0) is True and tm.listable("TRADING", R_VOL.format(m=0.9), 999_999.0) is False
    assert tm.listable("TRADING", "admitted", None) is False and tm.listable("BREAK", "", 9e9) is False and tm.listable("TRADING", R_STOCK, 9e9) is False
    # rows in a list: 5, 10 or 15 — anything else is brought to the nearest, never refused
    assert out["overview"]["rows"] == 10 and out["overview"]["rows_choices"] == [5, 10, 15]
    assert [tm.market(db, NOW, rows=n)["overview"]["rows"] for n in (5, 15, 0, 7, 12, 999, "x", None)] == [5, 15, 5, 5, 10, 15, 10, 10]
    assert len(tm.market(db, NOW, rows=5)["overview"]["lists"]["volume"]["rows"]) == 5


# ── bounded, read-only ──────────────────────────────────────────────────

def test_four_queries_whatever_the_number_of_pairs_and_nothing_is_written(db):
    from sqlalchemy import event, text

    from cryptohunter import terminal_market as tm

    built = NOW - timedelta(hours=1)

    def fill(n_pairs):
        _wipe(db)
        for k in range(40, -1, -1):
            _snap(db, built - timedelta(hours=6 * k), [_row(f"P{i:03d}USDT", 2e6 + 1e5 * i + 1e3 * k, 1.0 + 0.001 * i + 0.01 * k, 3.0 + 0.01 * i, 1000 + i + k, 2.0, i < 20, "" if i < 20 else R_VOL.format(m=2.0))
                                                         for i in range(n_pairs)])

    seen: list[str] = []
    engine = db.get_bind()

    def count(conn, cursor, statement, parameters, context, executemany):
        seen.append(statement)

    counts = {}
    for n in (30, 300):
        fill(n)
        tables = [r[0] for r in db.execute(text("select name from sqlite_master where type='table' and name like 'ch_%'")).all()]
        before = {t: db.execute(text(f"select count(*) from {t}")).scalar() for t in tables}
        audit_before = db.execute(text("select count(*) from audit_logs")).scalar()
        event.listen(engine, "before_cursor_execute", count)
        try:
            seen.clear()
            out = tm.market(db, NOW)
            counts[n] = len(seen)
            assert all(s.lstrip().upper().startswith("SELECT") for s in seen), seen
            seen.clear()
            tm.layers(db, NOW)
            assert len(seen) == 2 and all(s.lstrip().upper().startswith("SELECT") for s in seen)
        finally:
            event.remove(engine, "before_cursor_execute", count)
        assert out["counts"]["total"] == n and out["history"]["earlier_lists"] == 40 and out["history"]["earlier_rows"] == 40 * n and out["counts"]["CORE"] == 0 and out["counts"]["ACTIVE"] == 20
        assert not db.new and not db.dirty and not db.deleted
        db.expire_all()
        assert {t: db.execute(text(f"select count(*) from {t}")).scalar() for t in tables} == before
        assert db.execute(text("select count(*) from audit_logs")).scalar() == audit_before
    assert counts == {30: 4, 300: 4}


def test_the_read_model_only_reads_and_no_engine_module_reads_it():
    src = (ROOT / "cryptohunter" / "terminal_market.py").read_text()
    for word in ("db.add(", ".commit(", ".delete(", ".flush(", ".merge(", "bulk_", "requests.", "httpx", "urlopen", "socket", "subprocess", "open(", "provider",
                 "ChSignal", "ChAlert", "ChCandidate", "telegram", "executor", "dispatch"):
        assert word not in src, word
    users = sorted(str(p.relative_to(ROOT)) for base in ("cryptohunter", "app", "agents", "scripts") for p in (ROOT / base).rglob("*.py")
                   if "terminal_market" in p.read_text() and p.name != "terminal_market.py")
    assert set(users) <= {"app/routers/crypto_hunter.py"}, users          # the route, and nothing that scans, plans, alerts or records
    # the layer line is not known to the rule that admits a pair, nor to the scanner
    for name in ("universe.py", "scanner.py", "run.py", "replay.py", "alerts.py"):
        other = (ROOT / "cryptohunter" / name).read_text()
        assert "terminal_market" not in other and "CORE_MIN" not in other, name
    # every answer says what it is
    assert "LABEL" in src and "not a gate" in src and "UNTESTED" in src


# ── the page ────────────────────────────────────────────────────────────

def test_the_script_asks_one_address_of_this_server_and_sends_nothing():
    src = (TPL / "_terminal_market.js").read_text()
    assert src.lstrip().startswith("{% raw %}") and src.rstrip().endswith("{% endraw %}") and src.count("{%") == 2
    for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", ".send(", "new WebSocket(", "XMLHttpRequest", "sendBeacon",
                 "binance", "http://", "https://", "method:", "'POST'", '"POST"', "document.cookie", "localStorage", "fetch("):
        assert word not in src, word
    # one address, through the page's own reader (same-origin, no-store, an answer that is not JSON is an error)
    assert re.findall(r"jsonGet\(([^)]+)\)", src) == ["MK_PATH + '?view=tags'", "MK_PATH + '?rows=' + mk.rows"] and "var MK_PATH = '/terminal/market';" in src
    panels = (TPL / "_terminal_panels.js").read_text()
    assert "function jsonGet(path)" in panels and "credentials: 'same-origin'" in panels and "cache: 'no-store'" in panels
    # an answer that did not arrive: NOT READ, and neither the earlier table nor an earlier tag stays
    assert "mk.data = null; mk.err =" in src and "MARKET OVERVIEW NOT READ (" in src and "nothing is shown" in src and "mk.tags = null; renderWl();" in src
    # a pair that is not scanned opens no chart and says why; an admitted pair is opened the way Market Watch opens one
    assert "if (r.admitted) { mkClose(); if (mq.matches) setMview('chart'); pickSymbol(r.symbol); return; }" in src and "so no chart is opened" in src
    # Market Watch: one letter per admitted pair and a legend; a stale list dims the tag and says so
    assert "function mkTag(host, symbol)" in src and "function mkLegend()" in src and "' · C core · A active'" in src and "' (STALE list)'" in src and "'TEST DATA — SYNTHETIC · '" in src
    # stale is said on the note, on a banner and on every card; the layer and the lists say what they are
    assert "d.snapshot.state !== 'LIST'" in src and "'STALE · '" in src and "at.not_live" in src and "d.layer_note" in src and "d.unusual_note" in src and "d.overview.list_rule" in src
    assert "'Not built: ' + d.not_built.join(' · ')" in src and "'NOT AVAILABLE'" in src
    for word in ("BUY", "SELL", "entry", "score", "verdict"):                  # a measurement: the script has no word of a plan
        assert word not in src, word

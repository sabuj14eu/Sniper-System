"""v5.209 — MARKET OUTLOOK (`/market-outlook`): three questions per asset, from closed daily candles.

Shyam, 2026-11-20: "where is the market probably heading, at which price level does the opportunity become
interesting, what evidence would prove the analysis wrong". Pinned here: the answers are built only from closed
daily bars through the existing structure rule; a downtrend names resistance as the with-trend level and the last
swing high as what proves it wrong (the mirror for an uptrend); a mixed structure is NOT a direction and has
nothing to break; a series with two daily bars on one date is WITHHELD; a stale or thin series is UNKNOWN; the
page prints no probability and no confidence word; nothing is written and nothing that can reach an executor
reads it.
"""
from __future__ import annotations

import ast
import pathlib
import re
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOWN_SYM, UP_SYM, MIX_SYM, TWIN_SYM, THIN_SYM, OLD_SYM = "MODOWN", "MOUP", "MOMIX", "MOTWIN", "MOTHIN", "MOOLD"
ALL = (DOWN_SYM, UP_SYM, MIX_SYM, TWIN_SYM, THIN_SYM, OLD_SYM)


def _day0(n, now):
    """Open time of the oldest of n consecutive daily bars, the newest of which closed at the last 22:00 UTC."""
    last_close = now.replace(hour=22, minute=0, second=0, microsecond=0)
    if last_close > now:
        last_close -= timedelta(days=1)
    return last_close - timedelta(days=n)


def _zigzag(n, start, step, leg=10):
    """Daily closes that zig-zag with a drift: `step` per bar net of the swings. step<0 → lower highs and lows."""
    out, c = [], start
    for i in range(n):
        up = (i // leg) % 2 == 0
        c += (3.0 if up else -3.0) + step
        out.append(c)
    return out


def _seed(db, symbol, closes, now, shift_days=0, twin_every=0):
    from app.models.trading import Candle

    db.query(Candle).filter(Candle.symbol == symbol).delete(synchronize_session=False)
    t0 = _day0(len(closes), now) - timedelta(days=shift_days)
    prev = closes[0]
    for i, c in enumerate(closes):
        ts = t0 + timedelta(days=i)
        # the bar after a peak must not repeat the peak's high (two equal highs are two 'swings' to the classifier)
        hi, lo = max(prev, c) + (1.0 if c >= prev else 0.5), min(prev, c) - (1.0 if c <= prev else 0.5)
        db.add(Candle(symbol=symbol, tf="1d", ts=ts, open=prev, high=hi, low=lo, close=c, volume=1.0, source="test"))
        if twin_every and i % twin_every == 0:      # the same day stamped an hour early: the US100 shape
            db.add(Candle(symbol=symbol, tf="1d", ts=ts - timedelta(hours=1), open=prev, high=hi, low=lo, close=c,
                          volume=1.0, source="test"))
        prev = c
    db.commit()


def _clean(db):
    from app.models.trading import Candle

    db.query(Candle).filter(Candle.symbol.in_(ALL)).delete(synchronize_session=False)
    db.commit()


def test_a_downtrend_names_resistance_the_break_below_and_the_swing_high_that_proves_it_wrong(client):
    from app.database import SessionLocal
    from app.services import market_scenarios as ms

    db = SessionLocal()
    now = datetime.now(timezone.utc)
    try:
        _seed(db, DOWN_SYM, _zigzag(120, 5000.0, -1.5), now)
        r = ms.daily_read(db, DOWN_SYM, now)
        assert r["state"] == ms.DOWN and r["structure"] == "LH/LL" and r["structure_rule"] == "structure-v1"
        assert r["bars"] == 120 and r["series_fault"] == "" and r["atr"] > 0
        assert r["heading"]["word"] == "DOWN so far" and "lower highs and lower lows" in r["heading"]["why"]
        assert all(l["value"] > r["close"] for l in r["above"]) and all(l["value"] < r["close"] for l in r["below"])
        assert r["above"] == sorted(r["above"], key=lambda l: l["value"])                   # nearest first
        assert r["below"] == sorted(r["below"], key=lambda l: -l["value"])
        kinds = [i["kind"] for i in r["interesting"]]
        assert kinds[0] == "WITH THE TREND" and r["interesting"][0]["level"] == r["above"][0]
        assert "seller of rallies" in r["interesting"][0]["text"]
        if r["below"]:
            assert kinds[1] == "CONTINUATION" and r["interesting"][1]["level"] == r["below"][0]
        # what proves it wrong is the classifier's own last swing high, and it is above price
        assert r["wrong"]["side"] == "above" and r["wrong"]["value"] == r["swing_highs"][-1] > r["close"]
        assert "CLOSE above the last confirmed swing high" in r["wrong"]["text"]
        # every level is a closed daily bar's own high or low, dated
        from datetime import date
        assert all(type(l["date"]) is date and l["dist_atr"] is not None for l in r["above"] + r["below"])
        # a bar is named by the day it TRADES: the 22:00 UTC open belongs to the next calendar day
        assert r["bar_day"] == (r["bar_ts"] + timedelta(hours=3)).date() and r["bar_day"] > r["bar_ts"].date()
        names = " ".join(l["name"] for l in r["above"] + r["below"])
        assert "swing" in names and ("prior week" in names or "20-day" in names)
    finally:
        _clean(db)
        db.close()


def test_an_uptrend_is_the_mirror_and_a_mixed_structure_is_not_a_direction(client):
    from app.database import SessionLocal
    from app.services import market_scenarios as ms

    db = SessionLocal()
    now = datetime.now(timezone.utc)
    try:
        _seed(db, UP_SYM, _zigzag(120, 1000.0, +1.5), now)
        u = ms.daily_read(db, UP_SYM, now)
        assert u["state"] == ms.UP and u["structure"] == "HH/HL" and u["heading"]["word"] == "UP so far"
        assert u["wrong"]["side"] == "below" and u["wrong"]["value"] == u["swing_lows"][-1] < u["close"]
        assert u["interesting"][0]["kind"] == "WITH THE TREND" and "buyer of dips" in u["interesting"][0]["text"]
        # widening swings: higher highs AND lower lows — measured, and not a direction
        widen, c = [], 1000.0
        for i in range(120):
            amp = 3.0 + (i // 10) * 0.9
            c += amp if (i // 10) % 2 == 0 else -amp
            widen.append(c)
        _seed(db, MIX_SYM, widen, now)
        m = ms.daily_read(db, MIX_SYM, now)
        assert m["structure"] == "MIXED" and m["state"] == ms.NO_TREND and m["wrong"] is None
        assert m["heading"]["word"] == "NO CLEAR TREND" and "not a direction" in m["heading"]["why"]
        assert all(i["kind"].startswith("NEAREST") for i in m["interesting"])
    finally:
        _clean(db)
        db.close()


def test_two_bars_on_one_date_a_thin_series_and_a_stale_one_are_withheld_never_a_direction(client):
    from app.database import SessionLocal
    from app.services import market_scenarios as ms

    db = SessionLocal()
    now = datetime.now(timezone.utc)
    try:
        _seed(db, TWIN_SYM, _zigzag(120, 5000.0, -1.5), now, twin_every=3)
        t = ms.daily_read(db, TWIN_SYM, now)
        assert t["state"] == ms.UNKNOWN and "TWO daily bars" in t["series_fault"] and t["heading"] is None
        assert t["above"] == [] and t["wrong"] is None and "withheld" in t["reason"]
        _seed(db, THIN_SYM, _zigzag(40, 5000.0, -1.5), now)
        th = ms.daily_read(db, THIN_SYM, now)
        assert th["state"] == ms.UNKNOWN and "60 needed" in th["reason"] and th["heading"] is None
        _seed(db, OLD_SYM, _zigzag(120, 5000.0, -1.5), now, shift_days=12)
        o = ms.daily_read(db, OLD_SYM, now)
        assert o["state"] == ms.UNKNOWN and "STALE" in o["reason"] and o["heading"] is None and o["close"] is not None
        rows = ms.overview(db, [TWIN_SYM, THIN_SYM, OLD_SYM], now)
        assert [x["state"] for x in rows] == [ms.UNKNOWN] * 3 and all(x["reason"] and x["wrong"] is None for x in rows)
    finally:
        _clean(db)
        db.close()


def test_page_answers_the_three_questions_and_prints_no_probability(user_client):
    from app.database import SessionLocal
    from tests.conftest import page_content

    db = SessionLocal()
    now = datetime.now(timezone.utc)
    try:
        _seed(db, DOWN_SYM, _zigzag(120, 5000.0, -1.5), now)
        r = user_client.get(f"/market-outlook?symbol={DOWN_SYM}")
        assert r.status_code == 200
        t = page_content(r.text)
        for q in ("1 · WHERE HAS PRICE BEEN HEADING?", "2 · AT WHICH LEVEL DOES IT GET INTERESTING?",
                  "3 · WHAT WOULD PROVE THIS WRONG?"):
            assert q in t
        assert f'data-symbol="{DOWN_SYM}"' in t and "DOWN so far" in t and "seller of rallies" in t
        assert "a state to trade around, not a forecast" in t and "never added into one word" in t
        # the page's OWN three answers carry no confidence word and no probability (the brain's bias card below
        # them describes the brain's number in the brain's words — that is its label, not this page's claim)
        body = t.split('id="outlook-asset"')[1].split('id="outlook-context"')[0]
        assert not re.search(r"\bconfidence\b", body, re.I) and "probab" not in body.lower() and "%" in body
        assert f'data-row="{DOWN_SYM}"' in t and 'data-row="GOLD"' in t           # the overview lists the core universe too
        assert "Market Outlook" in t                                              # the EVIDENCE menu entry
        # a series fault renders as a fault, with no answers under it
        _seed(db, TWIN_SYM, _zigzag(120, 5000.0, -1.5), now, twin_every=3)
        f = page_content(user_client.get(f"/market-outlook?symbol={TWIN_SYM}").text)
        assert 'id="outlook-fault"' in f and "SERIES FAULT" in f and 'id="q1"' not in f
        assert user_client.get("/market-outlook").status_code == 200              # no symbol: the first core asset
    finally:
        _clean(db)
        db.close()


def test_read_only_login_gated_and_the_context_law_holds(client):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.routers import market_outlook as r

    assert [(rt.path, rt.methods) for rt in r.router.routes] == [("/market-outlook", {"GET"})]
    svc = ROOT / "app/services/market_scenarios.py"
    forbidden = ("bridge", "executor", "dispatch", "lane", "mt5", "order", "notify", "telegram", "desk", "trend_context")
    for node in ast.walk(ast.parse(svc.read_text())):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ""] if isinstance(node, ast.ImportFrom) else []
        for n in names:
            assert not any(x in n.lower() for x in forbidden), f"market_scenarios imports {n}"
    src = svc.read_text()
    assert "db.add(" not in src and "db.commit(" not in src and ".delete(" not in src
    readers = [f.name for f in ROOT.glob("app/**/*.py") if "market_scenarios" in f.read_text()
               and f.name not in ("market_scenarios.py", "market_outlook.py", "analyst_ledger.py", "api_outlook.py",
                                  "asset_reading.py")]   # 5.210: the ledger records the reading as a call
    # v5.325 — ONE more reader, by name: `asset_reading`, the quick view's boxes 7 to 10 and the per-asset
    # reading. Shyam, 2 Jan 2027, naming this page among ten: "all come to Quick view". It prints the word as
    # CONTEXT that gives no point, and what IT may import and who may read IT is pinned in
    # tests/test_asset_reading_5325.py (no plan, gate, lane, engine or order code).
    assert readers == [], f"only the page, the ledger's own recorder and the asset reading may read the daily scenarios: {readers}"
    assert TestClient(app).get("/market-outlook", follow_redirects=False).status_code in (302, 303, 307, 401)


def test_release_is_documented_with_no_schema_change():
    from app.version import VERSION

    text = (ROOT / "docs" / "CHANGELOG.md").read_text()
    # 5.210 moved the version on; this pins what the 5.209 ENTRY says, wherever it now sits in the log.
    assert VERSION >= "5.209" and "## 5.209 — " in text
    head = "## 5.209 — " + text.split("## 5.209 — ")[1].split("## 5.208")[0]
    assert "No schema change" in head and "/market-outlook" in head and "market-scenarios-v1" in head
    assert "2026-11-20 — MARKET OUTLOOK" in (ROOT / "docs" / "OPEN_ITEMS.md").read_text()

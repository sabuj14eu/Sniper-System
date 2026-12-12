"""v5.233 — the long-term position card (`position-card-v1`): context, NOT a forecast.

Shyam asked for a forecast card on the desk page, on the Evidence Board and for the Terminal's indicator tab. The
platform's own tests of calling tops and bottoms ended NO ROBUST EDGE, so the card measures and does not predict.
Each test is one thing it must do or must refuse.
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.database import SessionLocal

ROOT = Path(__file__).resolve().parents[1]
UTC = timezone.utc
SECRET = {"X-Brain-Secret": "test-brain-secret"}
NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


def _days(n, price=lambda i: 100.0, end=NOW):
    """n closed daily bars ending yesterday: (ts, high, low, close)."""
    first = (end - timedelta(days=n)).replace(hour=0, minute=0, second=0, microsecond=0)
    return [(first + timedelta(days=i), price(i) * 1.01, price(i) * 0.99, price(i)) for i in range(n)]


def test_a_flat_series_reads_one_and_every_line_says_what_it_is():
    from app.services import position_card as PC

    c = PC.build("FLAT", _days(1600), NOW)
    rows = {r["key"]: r for r in c["rows"]}
    assert c["state"] == "OK" and c["bars"] == 1600 and set(rows) == {"mayer", "w200", "rsi_w", "range52", "drawdown", "days_since_high"}
    assert rows["mayer"]["value"] == 1.0 and rows["mayer"]["text"] == "1.00×" and rows["w200"]["value"] == 1.0
    assert rows["rsi_w"]["value"] == 50.0                       # no gain and no loss: neither side
    assert all(r["what"] for r in c["rows"]) and "not claimed as an all-time high" in rows["drawdown"]["what"]
    assert c["not_a_forecast"].startswith("NOT A FORECAST") and "not independent" in c["one_witness"]


def test_a_rising_series_and_a_fall_from_its_high_are_measured_not_judged():
    from app.services import position_card as PC

    days = _days(900, price=lambda i: 100.0 + i if i < 800 else 900.0 - (i - 800) * 4)      # up to 900 at bar 800, then down to 504
    c = PC.build("RISE", days, NOW)
    rows = {r["key"]: r for r in c["rows"]}
    assert rows["drawdown"]["value"] < -40 and rows["days_since_high"]["value"] == 99
    assert rows["mayer"]["value"] < 1.0 and 0 <= rows["mayer"]["lower_share"] <= 100 and "stood lower than now" in rows["mayer"]["history"]
    assert rows["w200"]["value"] is None and "needs 200 weekly closes" in rows["w200"]["what"]       # 900 days are 129 weeks
    assert 0 <= rows["range52"]["value"] <= 100 and rows["rsi_w"]["value"] < 50
    text = json.dumps(c).lower()
    for word in ("buy", "sell", "score", "confluence", "bullish", "bearish", "signal\"", "verdict", "undervalued", "cheap"):
        assert word not in text, word                           # it measures; it never says what to do


def test_too_little_history_is_unknown_and_an_old_series_is_stale_with_no_reading():
    from app.services import position_card as PC

    short = {r["key"]: r for r in PC.build("SHORT", _days(150), NOW)["rows"]}
    assert short["mayer"]["value"] is None and short["mayer"]["text"] == "UNKNOWN" and "needs 200 closed daily bars; 150" in short["mayer"]["what"]
    stale = PC.build("OLD", _days(900, end=NOW - timedelta(days=90)), NOW)
    assert stale["state"] == "STALE" and stale["rows"] == [] and "no reading is given from a stale series" in stale["note"]
    assert PC.build("NONE", [], NOW)["state"] == "UNKNOWN"
    assert PC.FLOOR == 200                                      # the 200-candle floor never lowers


def test_weekly_closes_take_the_weeks_last_close_and_rsi_is_wilders():
    from app.services import position_card as PC

    mon = datetime(2026, 11, 2, tzinfo=UTC)                     # a Monday
    days = [(mon + timedelta(days=i), 0, 0, float(i)) for i in range(14)]
    assert PC.weekly_closes(days) == [6.0, 13.0]
    assert PC.rsi([float(i) for i in range(30)]) == 100.0 and PC.rsi([float(-i) for i in range(30)]) == 0.0
    assert PC.rsi([1.0] * 10) is None


@pytest.fixture()
def daily_rows(client):
    from app.models.trading import Candle
    from app.services import position_card as PC

    db = SessionLocal()
    now = datetime.now(UTC)
    first = (now - timedelta(days=420)).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = [Candle(symbol="PCTEST", tf="1d", ts=first + timedelta(days=i), open=50 + i * 0.1, high=51 + i * 0.1,
                   low=49 + i * 0.1, close=50 + i * 0.1, volume=1) for i in range(419)]
    db.add_all(rows)
    db.commit()
    PC._CACHE.clear()
    yield db
    db.query(Candle).filter(Candle.symbol == "PCTEST").delete()
    db.commit()
    db.close()
    PC._CACHE.clear()


def test_the_read_routes_hand_out_the_card_and_the_sender_cards(daily_rows, client):
    r = client.get("/api/v1/market/position?symbol=pctest", headers=SECRET)
    assert r.status_code == 200, r.text[:200]
    body = r.json()
    assert body["position"]["state"] == "OK" and body["position"]["symbol"] == "PCTEST" and "retired" in body
    assert {x["key"] for x in body["position"]["rows"]} >= {"mayer", "rsi_w", "drawdown"}
    every = client.get("/api/v1/market/positions", headers=SECRET).json()
    assert every["rule"] == "position-card-v1" and every["not_a_forecast"].startswith("NOT A FORECAST")
    assert "PCTEST" in [c["symbol"] for c in every["cards"]] and "US10Y" not in [c["symbol"] for c in every["cards"]]
    assert client.get("/api/v1/market/position?symbol=PCTEST").status_code in (401, 403)          # not public
    s = client.get("/api/v1/sources/senders", headers=SECRET)
    assert s.status_code == 200 and s.json()["rule"] == "signal-senders-v1" and s.json()["read_only"] is True
    assert set(s.json()) >= {"loaded", "fault", "cards", "evidence_law", "reading"} and "no headline win rate" in s.json()["reading"]
    assert "win_rate" not in s.json()                            # there is no pooled figure to quote


def test_the_desk_page_and_the_evidence_board_draw_the_card_with_no_control(daily_rows, user_client):
    desk = user_client.get("/desk/context?symbol=PCTEST")
    assert desk.status_code == 200 and 'id="desk-position"' in desk.text and 'data-symbol="PCTEST"' in desk.text
    board = user_client.get("/evidence-board")
    assert board.status_code == 200 and 'id="positions"' in board.text and 'data-symbol="PCTEST"' in board.text
    for html, section in ((desk.text, 'id="desk-position"'), (board.text, 'id="positions"')):
        block = html[html.index(section):]
        assert "NOT A FORECAST" in block and "Price ÷ 200-day average" in block and "one fact seen several ways" in block
    card = re.search(r'<div class="pc-card.*?one fact seen several ways.*?</div>', board.text, re.S).group(0)
    for control in ("<form", "<button", "<input", "<select"):
        assert control not in card.lower()


def test_nothing_that_decides_reads_the_card():
    allowed = {"position_card.py", "api_v1.py", "intel.py", "evidence_board.py"}
    for path in (ROOT / "app").rglob("*.py"):
        if path.name in allowed:
            continue
        text = path.read_text()
        assert "services.position_card" not in text and "import position_card" not in text, f"{path} reads the position card"
    src = (ROOT / "app/services/position_card.py").read_text()
    for verb in ("db.add(", "db.delete(", "db.commit(", ".update(", "db.execute("):
        assert verb not in src.replace("card.update(", "").replace("out.update(", ""), verb

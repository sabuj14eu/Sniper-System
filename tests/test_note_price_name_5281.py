"""5.281 — the 10-year NOTE's price has its own name (Shyam, 15 Dec 2026: "Build us10Y").

`US10Y` means the Treasury YIELD, in percent (series-identity-v1). Until here the door folded the broker's
`UST10Y_*` contract (the T-note PRICE, ~108) onto that same name: two instruments that move inversely under one
symbol, which is why the feed was left retired on 27 Aug. Now the note's price lands under `UST10Y` and nowhere
else, the yield's name stays the yield's, nothing stored is renamed or moved, and the macro readings show the
note's own bars under the note's own name, said to be a price and never read as the yield.
"""
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import sessionmaker

from tests.test_news_macro_card_5271 import _bar, _bias, _engine

H = {"X-Brain-Secret": "test-brain-secret"}
ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 15, 14, 4, tzinfo=timezone.utc)         # a Tuesday


class TestTheDoor:
    def test_the_note_price_keeps_its_own_name_through_every_roll(self):
        from app.routers.webhooks import canonical_symbol

        for raw in ("UST10Y_H7", "UST10Y_M7", "UST10Y_U6", "UST10Y", "ust10y_h7", "UST10YR", "USTNOTE10Y"):
            assert canonical_symbol(raw) == "UST10Y", raw

    def test_the_yields_names_still_mean_the_yield(self):
        from app.routers.webhooks import canonical_symbol

        for raw in ("US10Y", "TNX", "US10YR", "US10", "USB10YUSD", "US10Y.I"):
            assert canonical_symbol(raw) == "US10Y", raw
        assert canonical_symbol("UST30Y_H7") == "US30Y" and canonical_symbol("US30") == "US30"   # untouched

    def test_the_compare_tool_reads_the_same_door(self):
        import importlib.util
        from app.routers import webhooks

        spec = importlib.util.spec_from_file_location("mc5281", ROOT / "agents/mt5_reporter/mt5_compare.py")
        mc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mc)
        assert mc.SYMBOL_ALIASES == webhooks.SYMBOL_ALIASES and mc.COMPARE_VERSION == "1.1.3"
        assert mc.canonical_symbol("UST10Y_H7") == "UST10Y"

    def test_a_pushed_note_contract_lands_under_the_note_and_never_under_the_yield(self, client):
        from app.database import SessionLocal
        from app.models.trading import Candle

        db = SessionLocal()
        for s in ("UST10Y", "US10Y", "UST10Y_H7"):
            db.query(Candle).filter(Candle.symbol == s).delete()
        db.commit()
        base = int(datetime.now(timezone.utc).timestamp()) // 900 * 900 - 900 * 6
        bars = [{"ts": base + i * 900, "o": 108.8, "h": 108.9, "l": 108.7, "c": 108.8, "v": 10} for i in range(4)]
        r = client.post("/webhooks/brain/candles", headers=H, json={"symbol": "UST10Y_H7", "tf": "15m", "candles": bars})
        assert r.status_code == 200, r.text
        try:
            assert db.query(Candle).filter_by(symbol="UST10Y", tf="15m").count() == 4
            assert db.query(Candle).filter_by(symbol="US10Y").count() == 0
            assert db.query(Candle).filter_by(symbol="UST10Y_H7").count() == 0
        finally:
            db.query(Candle).filter(Candle.symbol == "UST10Y").delete()
            db.commit()
            db.close()


class TestTheReadings:
    def _rows(self, fill):
        from app.services.macro_readings import macro_readings

        eng, path = _engine()
        try:
            db = sessionmaker(bind=eng)()
            fill(db)
            db.commit()
            m = macro_readings(db, NOW)
            db.close()
            return {r["symbol"]: r for r in m["rows"]}
        finally:
            eng.dispose()
            os.remove(path)

    def test_the_us10y_row_carries_the_notes_own_bars_under_the_notes_own_name(self):
        rows = self._rows(lambda db: _bar(db, "UST10Y", NOW - timedelta(minutes=20), close=108.8))
        n = rows["US10Y"]["note_price"]
        assert n["symbol"] == "UST10Y" and n["bars"]["state"] == "LIVE" and n["bars"]["newest_bar"] == NOW - timedelta(minutes=20)
        assert "PRICE" in n["meaning"] and "OPPOSITE" in n["meaning"] and "never converted" in n["meaning"]
        assert "trend" not in n and "trend" not in n["bars"]                 # no direction is derived from it
        assert "note_price" not in rows["DXY"] and "note_price" not in rows["VIX"]

    def test_no_note_bars_is_said_aloud_and_stopped_note_bars_are_stale(self):
        n = self._rows(lambda db: None)["US10Y"]["note_price"]
        assert n["bars"]["state"] == "NONE" and "holds no closed 15m bar of UST10Y" in n["bars"]["why"]
        n = self._rows(lambda db: _bar(db, "UST10Y", NOW - timedelta(hours=9), close=108.8))["US10Y"]["note_price"]
        assert n["bars"]["state"] == "STALE" and n["bars"]["age_min"] == 540

    def test_an_old_note_price_bar_under_the_yields_name_is_not_shown_as_the_yield(self):
        old = datetime(2026, 8, 27, 20, 45, tzinfo=timezone.utc)
        b = self._rows(lambda db: _bar(db, "US10Y", old, close=108.834))["US10Y"]["own_bars"]
        assert b["state"] == "NONE" and b["newest_bar"] is None and b["age_min"] is None
        assert "note-price" in b["why"] and "27 Aug 2026 20:45 UTC" in b["why"] and "series-identity-v1" in b["why"]
        # a bar that IS a yield by its level is still shown (the rule excludes by kind, not by name)
        b = self._rows(lambda db: _bar(db, "US10Y", NOW - timedelta(minutes=20), close=4.88))["US10Y"]["own_bars"]
        assert b["state"] == "LIVE"

    def test_live_note_bars_are_not_a_witness_of_the_yields_bias(self):
        def fill(db):
            _bias(db, "US10Y", "bullish", NOW - timedelta(minutes=5))
            _bar(db, "UST10Y", NOW - timedelta(minutes=20), close=108.8)
        us = self._rows(fill)["US10Y"]
        assert us["bias"]["state"] == "LIVE" and us["note_price"]["bars"]["state"] == "LIVE"
        assert us["witness"]["word"] == "NOT_COMPARED"                        # the note's bars agree with nothing
        assert us["own_bars"]["state"] == "NONE"

    def test_other_rows_are_what_they_were(self):
        rows = self._rows(lambda db: _bar(db, "DXY", NOW - timedelta(minutes=20)))
        assert rows["DXY"]["own_bars"]["state"] == "LIVE" and sorted(rows) == ["DXY", "US10Y", "VIX"]
        assert sorted(rows["DXY"]) == ["bias", "official", "own_bars", "symbol", "witness"]


class TestThePageAndTheRecord:
    def test_the_desk_page_draws_the_note_line(self, user_client):
        from app.database import SessionLocal
        from app.models.trading import Candle

        db = SessionLocal()
        db.query(Candle).filter(Candle.symbol == "UST10Y").delete()
        ts = datetime.now(timezone.utc).replace(second=0, microsecond=0) - timedelta(minutes=30)
        db.add(Candle(symbol="UST10Y", tf="15m", ts=ts, open=108.8, high=108.8, low=108.8, close=108.8, volume=1, source="mt5:1"))
        db.commit()
        try:
            r = user_client.get("/desk/news-state")
            assert r.status_code == 200
            assert "UST10Y" in r.text and "OPPOSITE to the yield" in r.text
            j = user_client.get("/api/v1/macro/readings", headers=H).json()
            us = [x for x in j["rows"] if x["symbol"] == "US10Y"][0]
            assert us["note_price"]["symbol"] == "UST10Y" and us["note_price"]["bars"]["state"] in ("LIVE", "STALE")
        finally:
            db.query(Candle).filter(Candle.symbol == "UST10Y").delete()
            db.commit()
            db.close()

    def test_the_retirement_record_says_where_the_note_went(self):
        from app.services import engineering as eng

        when, why = eng.is_retired("US10Y")
        assert when == "2026-08-27 20:58 UTC" and "UST10Y" in why and "5.281" in why and "never under US10Y" in why
        assert eng.is_retired("UST10Y") is None

    def test_nothing_here_can_trade_and_the_reporter_did_not_change(self):
        import hashlib

        rep = (ROOT / "agents/mt5_reporter/mt5_reporter.py").read_bytes()
        assert hashlib.sha256(rep).hexdigest() == "0cbc25e14d0dd4f721c07ab87de66f5e5801e376ec7db270f8a2f7dfc40b0ed1"
        src = (ROOT / "app/services/macro_readings.py").read_text()
        assert "order_send" not in src and "dispatch" not in src

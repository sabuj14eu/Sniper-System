"""5.271 — the News · macro card (Shyam, 9 Dec 2026: "our news and macro not good maybe … and fix please").

On the day of the Fed's decision the card read `LOW · calendar CLEAR` with `in 297 min` beside `in 296m`,
`US10Y UNKNOWN · STALE`, and no line for VIX. Fixed here WITHOUT moving a rule:

- `news-state-v1` keeps its three states, its windows and its rounding. Its CLEAR sentence now names the HIGH
  events ahead with their clock times and the block window; its BLOCK sentence says until when. New keys only.
- `macro-readings-v1` is a new, display-only description: per macro symbol the bias row's state (NO_ROW said
  aloud), the official daily series the platform already stores (FRED DGS10, VIXCLS), and the platform's own
  bars as a second witness beside a fresh bias stamp. It decides nothing.
- The snapshot's `macro` and `news` are byte for byte what they were: they are journaled as evidence.
"""
import os
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import sessionmaker

H = {"X-Brain-Secret": "test-brain-secret"}
ROOT = Path(__file__).resolve().parent.parent
FED = datetime(2026, 12, 9, 19, 0, tzinfo=timezone.utc)          # a Wednesday; the statement
NOW = datetime(2026, 12, 9, 14, 4, tzinfo=timezone.utc)


def _engine():
    from tests.test_schema_guard_526 import _fresh_engine
    return _fresh_engine()


def _fed_day(db, now=NOW):
    from app.models.platform import WebhookLog
    from app.models.trading import EconomicEvent
    from app.services.news_state import NEWS_ENDPOINT

    for title, ccy, syms, at in (
            ("Federal Funds Rate", "USD", ["GOLD", "SILVER"], FED),
            ("FOMC Statement", "USD", ["GOLD", "SILVER"], FED),
            ("FOMC Economic Projections", "USD", ["GOLD", "SILVER"], FED),
            ("FOMC Press Conference", "USD", ["GOLD", "SILVER"], FED + timedelta(minutes=30)),
            ("BOC Rate Statement", "CAD", ["USDCAD"], datetime(2026, 12, 9, 14, 45, tzinfo=timezone.utc)),
            ("Unemployment Rate", "AUD", ["AUDUSD"], datetime(2026, 12, 10, 0, 30, tzinfo=timezone.utc))):
        db.add(EconomicEvent(title=title, impact="high", currency=ccy, affected_symbols=syms, event_time=at))
    db.add(EconomicEvent(title="Crude Oil Inventories", impact="low", currency="USD", affected_symbols=["SILVER"],
                         event_time=datetime(2026, 12, 9, 15, 30, tzinfo=timezone.utc)))
    db.add(WebhookLog(source="brain", endpoint=NEWS_ENDPOINT, payload={"stored": 7}, created_at=now - timedelta(minutes=40)))
    db.commit()


class TestTheCalendarSentenceSaysTheDay:
    def test_clear_names_the_high_events_ahead_with_clock_times_and_the_block_window(self):
        from app.services.news_state import news_state

        eng, path = _engine()
        try:
            db = sessionmaker(bind=eng)()
            _fed_day(db)
            s = news_state(db, "SILVER", NOW)
            assert s["rule"] == "news-state-v1" and s["state"] == "CLEAR"
            assert s["next_high"]["title"] in ("Federal Funds Rate", "FOMC Statement", "FOMC Economic Projections")
            r = s["reason"]
            assert "19:00 UTC" in r and "19:30 UTC" in r and "Federal Funds Rate" in r and "FOMC Press Conference" in r
            assert "18:15" in r and "20:15" in r                  # 45 min before the first, 45 after the last
            assert not re.search(r"\bin \d+ min\b", r)            # no second minute count beside the list's
            assert "BOC" not in r and "Crude" not in r            # not mapped to silver; not HIGH
            assert len(r) <= 240
            db.close()
        finally:
            eng.dispose()
            os.remove(path)

    def test_block_windows_are_merged_and_say_what_the_states_say(self):
        from app.services.news_state import news_state

        eng, path = _engine()
        try:
            db = sessionmaker(bind=eng)()
            _fed_day(db)
            s = news_state(db, "SILVER", NOW)
            w = s["block_windows"]
            assert len(w) == 1 and w[0]["events"] == 4
            assert w[0]["from"] == FED - timedelta(minutes=45) and w[0]["to"] == FED + timedelta(minutes=75)
            assert [e["title"] for e in s["high_events"]][-1] == "FOMC Press Conference" and len(s["high_events"]) == 4
            # the description and the old rule agree, two minutes either side of each edge
            for at, want in ((w[0]["from"] - timedelta(minutes=2), "CLEAR"), (w[0]["from"] + timedelta(minutes=2), "BLOCK"),
                             (w[0]["to"] - timedelta(minutes=2), "BLOCK"), (w[0]["to"] + timedelta(minutes=2), "CLEAR")):
                from app.models.platform import WebhookLog
                from app.services.news_state import NEWS_ENDPOINT
                db.add(WebhookLog(source="brain", endpoint=NEWS_ENDPOINT, payload={}, created_at=at - timedelta(minutes=5)))
                db.commit()
                assert news_state(db, "SILVER", at)["state"] == want, at
            usdcad = news_state(db, "USDCAD", NOW)                 # CAD is not a major here: 30 minutes
            assert usdcad["state"] == "CLEAR" and usdcad["block_windows"][0]["from"] == datetime(2026, 12, 9, 14, 15, tzinfo=timezone.utc)
            db.close()
        finally:
            eng.dispose()
            os.remove(path)

    def test_block_says_until_when_and_keeps_its_old_words(self):
        from app.models.platform import WebhookLog
        from app.services.news_state import NEWS_ENDPOINT, news_state

        eng, path = _engine()
        try:
            db = sessionmaker(bind=eng)()
            _fed_day(db)
            at = FED - timedelta(minutes=12)
            db.add(WebhookLog(source="brain", endpoint=NEWS_ENDPOINT, payload={}, created_at=at - timedelta(minutes=5)))
            db.commit()
            s = news_state(db, "GOLD", at)
            assert s["state"] == "BLOCK" and "in 12 min — inside the 45 min window" in s["reason"]
            assert s["reason"].endswith("BLOCK until 20:15 UTC")
            after = news_state(db, "GOLD", FED + timedelta(minutes=20))
            db.close()
            assert after["state"] in ("BLOCK", "UNKNOWN")           # the post may have aged; never CLEAR
        finally:
            eng.dispose()
            os.remove(path)

    def test_a_window_on_another_day_carries_its_date_and_every_branch_has_the_keys(self):
        from app.services.news_state import news_state

        eng, path = _engine()
        try:
            db = sessionmaker(bind=eng)()
            assert news_state(db, "GOLD", NOW)["block_windows"] == [] and news_state(db, "GOLD", NOW)["high_events"] == []
            _fed_day(db)
            aud = news_state(db, "AUDUSD", NOW)
            assert aud["state"] == "CLEAR" and "10 Dec 00:30 UTC" in aud["reason"] and "10 Dec 00:00" in aud["reason"]
            btc = news_state(db, "BTC", NOW)
            assert btc["state"] == "CLEAR" and btc["block_windows"] == [] and "no HIGH event mapped to BTC" in btc["reason"]
            db.close()
        finally:
            eng.dispose()
            os.remove(path)

    def test_the_wire_form_carries_the_new_keys_as_text(self):
        from app.services.news_state import as_json, news_state

        eng, path = _engine()
        try:
            db = sessionmaker(bind=eng)()
            _fed_day(db)
            j = as_json(news_state(db, "SILVER", NOW))
            assert j["block_windows"][0]["from"] == "2026-12-09T18:15:00+00:00" and j["block_windows"][0]["to"] == "2026-12-09T20:15:00+00:00"
            db.close()
        finally:
            eng.dispose()
            os.remove(path)


def _bias(db, symbol, trend, updated_at):
    from app.models.trading import MarketBias
    db.add(MarketBias(symbol=symbol, trend=trend, updated_at=updated_at, source="market_engine"))


def _obs(db, series, rows):
    from app.models.trading import MacroObservation
    for period, value in rows:
        db.add(MacroObservation(series=series, period=period, value=value))


def _bar(db, symbol, ts, close=100.0):
    from app.models.trading import Candle
    db.add(Candle(symbol=symbol, tf="15m", ts=ts, open=close, high=close, low=close, close=close, volume=1, source="mt5:1"))


class TestMacroReadingsDescribeAndDecideNothing:
    def _box_of_9_dec(self, db):
        _bias(db, "DXY", "neutral", NOW - timedelta(minutes=4))
        _bias(db, "US10Y", "bullish", datetime(2026, 12, 7, 22, 0, 9, tzinfo=timezone.utc))
        _obs(db, "DGS10", [(date(2026, 12, 4), 4.10), (date(2026, 12, 7), 4.14), (date(2026, 12, 8), 4.19)])
        _obs(db, "VIXCLS", [(date(2026, 12, 7), 16.2), (date(2026, 12, 8), 17.0)])
        _bar(db, "DXY", NOW - timedelta(minutes=19))
        db.commit()

    def test_the_three_rows_as_the_box_stood_on_9_dec(self):
        from app.services.macro_readings import macro_readings

        eng, path = _engine()
        try:
            db = sessionmaker(bind=eng)()
            self._box_of_9_dec(db)
            m = macro_readings(db, NOW)
            assert m["rule"] == "macro-readings-v1" and "display only" in m["authority"]
            rows = {r["symbol"]: r for r in m["rows"]}
            assert sorted(rows) == ["DXY", "US10Y", "VIX"]
            assert rows["DXY"]["bias"]["state"] == "LIVE" and rows["DXY"]["bias"]["trend"] == "neutral"
            us = rows["US10Y"]
            assert us["bias"]["state"] == "STALE" and us["bias"]["trend"] is None        # a stale trend is not shown
            assert us["bias"]["stamp"] == datetime(2026, 12, 7, 22, 0, 9, tzinfo=timezone.utc)
            o = us["official"]
            assert (o["series"], o["value"], o["as_of"], o["previous"], o["previous_as_of"]) == ("DGS10", 4.19, "2026-12-08", 4.14, "2026-12-07")
            assert o["change"] == 0.05 and o["age_days"] == 1 and o["freshness"] == "FRESH" and o["state"] == "MEASURED"
            assert "trend" not in o and "not a live quote" in o["meaning"]
            vix = rows["VIX"]
            assert vix["bias"]["state"] == "NO_ROW" and vix["bias"]["trend"] is None and "no bias row" in vix["bias"]["why"]
            assert vix["official"]["value"] == 17.0 and vix["official"]["series"] == "VIXCLS"
            assert rows["DXY"]["official"] is None
            assert m["bias_live"] == 1 and m["bias_of"] == 3
            db.close()
        finally:
            eng.dispose()
            os.remove(path)

    def test_an_old_official_observation_is_stale_and_a_missing_one_is_no_data(self):
        from app.services.macro_readings import macro_readings

        eng, path = _engine()
        try:
            db = sessionmaker(bind=eng)()
            _obs(db, "DGS10", [(date(2026, 11, 20), 4.0)])
            db.commit()
            rows = {r["symbol"]: r for r in macro_readings(db, NOW)["rows"]}
            assert rows["US10Y"]["official"]["state"] == "STALE" and rows["US10Y"]["official"]["freshness"] == "STALE"
            assert rows["US10Y"]["official"]["previous"] is None and rows["US10Y"]["official"]["change"] is None
            assert rows["VIX"]["official"]["state"] == "NO_DATA" and rows["VIX"]["official"]["value"] is None
            assert all(r["bias"]["state"] == "NO_ROW" for r in rows.values())
            db.close()
        finally:
            eng.dispose()
            os.remove(path)

    def test_the_freshness_limits_are_the_stress_monitors_own(self):
        from app.services import macro_readings as mr
        from app.services import stress_monitor as sm

        by_series = {s: i["fresh_days"] for mod in sm.MODULES.values() for i in mod["indicators"] for s in (i.get("series") or [])}
        assert mr.limit_days("DGS10") == by_series["DGS10"] and mr.limit_days("VIXCLS") == by_series["VIXCLS"]
        assert (mr.FRESH, mr.AGING, mr.STALE, mr.FRESH_AGE_DAYS) == (sm.FRESH, sm.AGING, sm.STALE, sm.FRESH_AGE_DAYS)
        assert mr.limit_days("NOSUCH") is None
        assert "stress_monitor" not in (ROOT / "app/services/macro_readings.py").read_text()   # its guards stay whole

    def test_a_fresh_stamp_over_stopped_bars_is_named_a_disagreement(self):
        from app.services.macro_readings import macro_readings

        eng, path = _engine()
        try:
            db = sessionmaker(bind=eng)()
            _bias(db, "DXY", "bullish", NOW - timedelta(minutes=4))
            _bar(db, "DXY", NOW - timedelta(hours=7))
            db.commit()
            dxy = {r["symbol"]: r for r in macro_readings(db, NOW)["rows"]}["DXY"]
            assert dxy["bias"]["state"] == "LIVE" and dxy["own_bars"]["state"] == "STALE"
            assert dxy["witness"]["word"] == "DISAGREE" and "stopped" in dxy["witness"]["why"]
            _bar(db, "DXY", NOW - timedelta(minutes=20))
            _bar(db, "DXY", NOW - timedelta(minutes=5))             # still forming: never read
            db.commit()
            dxy = {r["symbol"]: r for r in macro_readings(db, NOW)["rows"]}["DXY"]
            assert dxy["own_bars"]["state"] == "LIVE" and dxy["own_bars"]["newest_bar"] == NOW - timedelta(minutes=20)
            assert dxy["witness"]["word"] == "AGREE"
            db.close()
        finally:
            eng.dispose()
            os.remove(path)

    def test_the_bias_gate_here_and_the_freshness_laws_own_gate_give_one_answer(self):
        """`_bias` repeats `scanner.bias_freshness` with the clock passed in; at the real clock they must agree."""
        from app.models.trading import MarketBias
        from app.services.macro_readings import _bias as reading
        from app.services.scanner import bias_freshness

        eng, path = _engine()
        try:
            db = sessionmaker(bind=eng)()
            real = datetime.now(timezone.utc)
            for sym, hours in (("DXY", 1), ("US10Y", 23), ("VIX", 25), ("GOLD", 100)):
                _bias(db, sym, "bullish", real - timedelta(hours=hours))
            db.commit()
            for row in db.query(MarketBias).all():
                valid, _ = bias_freshness(row, row.symbol)
                got = reading(db, row.symbol, datetime.now(timezone.utc))
                assert (got["state"] == "LIVE") == (valid is not None), row.symbol
                assert (got["trend"] is not None) == (valid is not None), row.symbol
            db.close()
        finally:
            eng.dispose()
            os.remove(path)

    def test_no_bars_or_no_live_stamp_is_not_compared(self):
        from app.services.macro_readings import macro_readings

        eng, path = _engine()
        try:
            db = sessionmaker(bind=eng)()
            _bias(db, "DXY", "bullish", NOW - timedelta(minutes=4))
            _bias(db, "VIX", "bearish", NOW - timedelta(days=3))
            _bar(db, "VIX", NOW - timedelta(minutes=20))
            db.commit()
            rows = {r["symbol"]: r for r in macro_readings(db, NOW)["rows"]}
            assert rows["DXY"]["own_bars"]["state"] == "NONE" and rows["DXY"]["witness"]["word"] == "NOT_COMPARED"
            assert rows["VIX"]["bias"]["state"] == "STALE" and rows["VIX"]["witness"]["word"] == "NOT_COMPARED"
            db.close()
        finally:
            eng.dispose()
            os.remove(path)


class TestTheRouteAndThePage:
    def test_the_route_answers_with_a_key_and_refuses_without(self, client):
        r = client.get("/api/v1/macro/readings", headers=H)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["rule"] == "macro-readings-v1" and [x["symbol"] for x in j["rows"]] == ["DXY", "US10Y", "VIX"]
        assert client.get("/api/v1/macro/readings").status_code in (401, 403)
        assert client.post("/api/v1/macro/readings", headers=H).status_code == 405

    def test_the_desk_page_shows_the_readings_table(self, user_client):
        r = user_client.get("/desk/news-state")
        assert r.status_code == 200
        assert 'id="macro-readings"' in r.text and "macro-readings-v1" in r.text and "VIX" in r.text


class TestNothingElseMoved:
    def test_the_snapshot_keys_that_are_journaled_are_untouched(self):
        src = (ROOT / "app/services/decision_snapshot.py").read_text()
        assert '"news": {"risk": risk, "events_next_12h": sym_events},' in src and '"macro": macro,' in src
        assert "macro_readings" not in src

    def test_no_engine_gate_or_sender_reads_the_readings(self):
        allowed = {"app/services/macro_readings.py", "app/routers/api_v1.py", "app/routers/intel.py",
                   "app/templates/dash/news_state.html",
                   "app/services/yield_history.py"}      # 5.282: a display read that borrows the limit and its words
        hits = []
        for p in (ROOT / "app").rglob("*"):
            if p.suffix in (".py", ".html") and "__pycache__" not in p.parts:
                rel = p.relative_to(ROOT).as_posix()
                if rel not in allowed and re.search(r"macro_readings|macro-readings-v1", p.read_text(errors="ignore")):
                    hits.append(rel)
        assert hits == []

    def test_the_rule_names_and_thresholds_did_not_move(self):
        from app.routers import workspace
        from app.services import news_state as ns
        from app.services import scanner

        assert (ns.RULE, ns.WINDOW_MIN, ns.MAJOR_WINDOW_MIN, ns.FEED_MAX_AGE_H, ns.EXPIRES_MIN) == ("news-state-v1", 30, 45, 3, 5)
        assert scanner.BIAS_MAX_AGE_H == 24 and scanner.STALE_BARS == 3 and workspace.NEWS_FEED_MAX_AGE_H == 72
        src = (ROOT / "app/routers/workspace.py").read_text()
        assert "if minutes <= 60:" in src and "if minutes <= 240:" in src

    def test_the_readings_only_read(self):
        src = (ROOT / "app/services/macro_readings.py").read_text()
        assert not re.search(r"\.add\(|\.commit\(|\.delete\(|\.execute\(|\.merge\(|requests\.|httpx\.", src)

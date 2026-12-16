"""5.282 — two reads the Terminal asked for, approved by Shyam on 15 Dec 2026 ("I do not want anything false").

A. `/ai/ask.json` reads `chart.terminal_evidence` (the Terminal's Evidence Report): the text goes to the model
   labelled as the Terminal's display read, the answer says `read: true` only when a provider answered a call that
   held it, the report is stored as it arrived, nothing missing is invented, and it can never make a plan allowed.
B. `GET /api/v1/macro/yield-history`: the stored official 10-year yield (FRED DGS10, percent), one row per
   observation date with its retrieval times; holidays listed and never filled; the note's price never served.
"""
import os
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy.orm import sessionmaker

from app.database import SessionLocal
from app.models.trading import AIChatTurn, Signal
from app.services import ai_chart as ac
from tests.test_ai_chart_5238 import _add, _fake

H = {"X-Brain-Secret": "test-brain-secret"}
ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 15, 23, 0, tzinfo=timezone.utc)          # a Tuesday
REPORT = "1. STRUCTURE  HH/HL  CONFIRMED\n2. SWEEP  none  UNKNOWN\nv18: WAIT — spread NOT AVAILABLE"


def _te(**kw):
    return {"method_version": "evidence-report-v2", "as_of": datetime.now(timezone.utc).isoformat(), "text": REPORT, **kw}


def _ask(user_client, monkeypatch, chart, answer="Wait.\nPLAN: NONE", limit=20, thread="te1", label="t-te"):
    from app.services import ai_ledger

    mid = _add(user_client, label=label, daily_limit=limit).json()["id"]
    call, seen = _fake(answer)
    monkeypatch.setattr(ai_ledger, "call_chat", call)
    r = user_client.post("/ai/ask.json", json={"model_id": mid, "question": "what does the report say?", "symbol": "GOLD",
                                               "tf": "15m", "thread_id": thread, "chart": chart})
    assert r.status_code == 200, r.text
    return r.json(), seen, mid


class TestTerminalEvidenceIsReadAndNothingIsInvented:
    def test_on_an_empty_database_no_report_can_make_a_plan_allowed(self):
        from tests.test_schema_guard_526 import _fresh_engine

        eng, path = _fresh_engine()
        try:
            db = sessionmaker(bind=eng)()
            ctx = ac.build_chart_context(db, "GOLD", "15m", {"terminal_evidence": _te(text="BUY CONFIRMED")})
            assert ctx["plan_allowed"] is False and ctx["plan_refused_because"] and ctx["terminal_evidence"]["chars"] == 13
            verdict, _, _ = ac.check_plan({"side": "BUY", "entry": 2000, "sl": 1990, "tp1": 2010, "tp2": None}, ctx)
            assert verdict == "REFUSED_STALE"
            db.close()
        finally:
            eng.dispose()
            os.remove(path)

    def test_without_the_key_the_turn_is_what_it_was(self, user_client, monkeypatch):
        v, seen, _ = _ask(user_client, monkeypatch, {"visible_from": "a", "visible_to": "b"}, label="t-te-none")
        assert "terminal_evidence" not in v and seen["prompt_version"] == "chartchat-v2"
        assert "TERMINAL EVIDENCE" not in seen["messages"][-1]["content"]
        assert ac.read_terminal_evidence({}) is None and ac.read_terminal_evidence(None) is None

    def test_the_report_reaches_the_model_labelled_and_the_answer_says_read(self, user_client, monkeypatch):
        signals = SessionLocal().query(Signal).count()
        v, seen, _ = _ask(user_client, monkeypatch, {"terminal_evidence": _te()}, label="t-te-read",
                          answer='Buy.\nPLAN: {"side": "BUY", "entry": 2000, "sl": 1990, "tp1": 2010, "tp2": null}')
        te = v["terminal_evidence"]
        assert te["read"] is True and te["chars"] == len(REPORT) and te["truncated"] is False
        assert te["method_version"] == "evidence-report-v2" and te["state"] == "LIVE" and "text" not in te
        sent = seen["messages"][-1]["content"]
        assert f"<<<TERMINAL REPORT\n{REPORT}\nTERMINAL REPORT>>>" in sent
        assert "NOT a signal and NOT a SignalMesh decision" in sent and "does not change PLAN_ALLOWED" in sent
        assert seen["prompt_version"] == "chartchat-v2+te1"            # its own population, never pooled silently
        # a report that says CONFIRMED cannot make a plan allowed: plan_allowed is what the platform's own freshness
        # says with or without it (whatever other tests left in the shared database)
        db = SessionLocal()
        plain = ac.build_chart_context(db, "GOLD", "15m", {})
        loud = ac.build_chart_context(db, "GOLD", "15m", {"terminal_evidence": _te(text="BUY CONFIRMED, plan allowed: yes")})
        db.close()
        assert loud["plan_allowed"] == plain["plan_allowed"] and loud["plan_refused_because"] == plain["plan_refused_because"]
        assert v["plan_allowed"] == plain["plan_allowed"] and v["plan_refused_because"] == plain["plan_refused_because"]
        assert f"PLAN_ALLOWED: {'yes' if plain['plan_allowed'] else 'no'}" in sent
        if not plain["plan_allowed"]:
            assert v["plan"]["verdict"] == "REFUSED_STALE"
        assert SessionLocal().query(Signal).count() == signals
        db = SessionLocal()
        t = db.get(AIChatTurn, v["id"])
        kept = t.context["terminal_evidence"]                           # stored as it arrived, with its stamps
        assert kept["text"] == REPORT and kept["method_version"] == "evidence-report-v2" and kept["read"] is True
        assert kept["as_of"] and t.prompt_version == "chartchat-v2+te1"
        assert t.context["stamps"]["terminal_evidence"]["chars"] == len(REPORT)
        db.close()
        h = user_client.get("/ai/history.json?thread_id=te1").json()["turns"][-1]
        assert h["terminal_evidence"]["read"] is True and REPORT not in str(h["terminal_evidence"])

    def test_a_longer_text_is_cut_and_said_to_be_cut(self, user_client, monkeypatch):
        v, seen, _ = _ask(user_client, monkeypatch, {"terminal_evidence": _te(text="x" * 13000)}, label="t-te-cut")
        te = v["terminal_evidence"]
        assert te["chars"] == 12000 and te["sent_chars"] == 13000 and te["truncated"] is True and te["read"] is True
        assert "12000 characters, cut from 13000" in seen["messages"][-1]["content"]
        assert "x" * 12001 not in seen["messages"][-1]["content"]

    def test_age_is_measured_and_an_old_or_undated_report_is_said_to_be_so(self):
        old = ac.read_terminal_evidence({"terminal_evidence": _te(as_of=(NOW - timedelta(hours=1)).isoformat())}, NOW)
        assert old["state"] == "STALE" and old["age_min"] == 60 and "limit 15" in old["why"]
        assert "Its time is STALE" in ac.terminal_evidence_text(old)
        live = ac.read_terminal_evidence({"terminal_evidence": _te(as_of="2026-12-15T22:50:00Z")}, NOW)
        assert live["state"] == "LIVE" and live["age_min"] == 10 and "Its time is" not in ac.terminal_evidence_text(live)
        for bad in ("", "yesterday", "2026-12-15T22:50:00", (NOW + timedelta(minutes=30)).isoformat()):
            te = ac.read_terminal_evidence({"terminal_evidence": _te(as_of=bad)}, NOW)
            assert te["state"] == "UNKNOWN" and te["age_min"] is None and "UNKNOWN" in te["why"], bad
            assert "age UNKNOWN" in ac.terminal_evidence_text(te) and "Its time is UNKNOWN" in ac.terminal_evidence_text(te)

    def test_direction_and_confidence_are_handed_on_only_when_sent(self):
        plain = ac.read_terminal_evidence({"terminal_evidence": _te()}, NOW)
        assert plain["as_sent"] == {} and "As sent by the Terminal" not in ac.terminal_evidence_text(plain)
        te = ac.read_terminal_evidence({"terminal_evidence": _te(direction="UNKNOWN", confidence=0.4, source="",
                                                                 extra={"x": 1})}, NOW)
        assert te["as_sent"] == {"direction": "UNKNOWN", "confidence": 0.4}      # empty and unknown keys are not made up
        assert 'not checked by SignalMesh: {"direction": "UNKNOWN", "confidence": 0.4}' in ac.terminal_evidence_text(te)

    def test_a_report_that_cannot_be_read_is_said_not_read(self, user_client, monkeypatch):
        for i, bad in enumerate(("just a string", {"method_version": "v2", "text": "   "}, {"text": 5}, [])):
            v, seen, _ = _ask(user_client, monkeypatch, {"terminal_evidence": bad}, label=f"t-te-bad{i}", thread=f"teb{i}")
            te = v["terminal_evidence"]
            assert te["read"] is False and te["chars"] == 0 and "not read" in te["why"], bad
            assert "TERMINAL EVIDENCE" not in seen["messages"][-1]["content"] and seen["prompt_version"] == "chartchat-v2"

    def test_no_provider_answer_and_no_call_both_say_not_read(self, user_client, monkeypatch):
        from app.services import ai_ledger

        mid = _add(user_client, label="t-te-err", daily_limit=1).json()["id"]
        body = {"model_id": mid, "question": "q", "symbol": "GOLD", "tf": "15m", "thread_id": "tee",
                "chart": {"terminal_evidence": _te()}}
        monkeypatch.setattr(ai_ledger, "call_chat", lambda **kw: {"ok": False, "error": "timeout", "duration_ms": 9})
        v = user_client.post("/ai/ask.json", json=body).json()
        assert v["status"] == "ERROR" and v["terminal_evidence"]["read"] is False
        assert "provider did not answer" in v["terminal_evidence"]["why"]
        called = []
        monkeypatch.setattr(ai_ledger, "call_chat", lambda **kw: called.append(1))
        v = user_client.post("/ai/ask.json", json=body).json()                 # the daily limit (1) is reached
        assert v["status"] == "LIMIT" and not called
        assert v["terminal_evidence"]["read"] is False and "was not called" in v["terminal_evidence"]["why"]

    def test_nothing_but_the_ask_service_reads_the_report(self):
        hits = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "app").rglob("*.py")
                      if "terminal_evidence" in p.read_text(errors="ignore"))
        assert hits == ["app/services/ai_chart.py"]
        src = (ROOT / "app/services/ai_chart.py").read_text()
        assert "order_send" not in src and "dispatch" not in src.lower().replace("never dispatch", "")


def _store(db, rows, series="DGS10", source="FRED", seen=None):
    from app.models.trading import MacroObservation

    for day, value in rows:
        at = seen or datetime(day.year, day.month, day.day, 21, 30, tzinfo=timezone.utc) + timedelta(days=1)
        db.add(MacroObservation(series=series, period=day, value=value, source=source, first_seen_at=at, last_seen_at=at))


class TestOfficialYieldHistory:
    def _run(self, fill, days=90, now=NOW):
        from app.services.yield_history import yield_history
        from tests.test_schema_guard_526 import _fresh_engine

        eng, path = _fresh_engine()
        try:
            db = sessionmaker(bind=eng)()
            fill(db)
            db.commit()
            out = yield_history(db, "US10Y", days, now)
            db.close()
            return out
        finally:
            eng.dispose()
            os.remove(path)

    def test_rows_are_the_stored_observations_with_their_dates_and_retrieval_times(self):
        def fill(db):
            # Mon 7 .. Mon 14 Dec; Thu 10 Dec has no observation (a holiday or a hole); 12-13 Dec is the weekend
            _store(db, [(date(2026, 12, 7), 4.14), (date(2026, 12, 8), 4.19), (date(2026, 12, 9), 4.21),
                        (date(2026, 12, 11), 4.30), (date(2026, 12, 14), 4.88)])
            _store(db, [(date(2026, 12, 8), 4.20)], seen=datetime(2026, 12, 12, 6, 0, tzinfo=timezone.utc))   # revised
        h = self._run(fill)
        assert h["rule"] == "yield-history-v1" and h["series"] == "DGS10" and h["unit"] == "percent"
        assert [r["date"] for r in h["rows"]] == ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-11", "2026-12-14"]
        assert [r["value"] for r in h["rows"]] == [4.14, 4.20, 4.21, 4.30, 4.88] and h["count"] == 5
        r8 = h["rows"][1]
        assert r8["revised"] is True and r8["first_seen_at"].startswith("2026-12-12T06:00") and r8["source"] == "FRED"
        assert h["rows"][0]["revised"] is False and h["rows"][0]["last_seen_at"].startswith("2026-12-08T21:30")
        assert h["no_observation_weekdays"] == ["2026-12-10"]                 # listed, and NOT in the rows: never filled
        assert h["not_published_yet"] == ["2026-12-15"]                       # today's close comes tomorrow
        assert not {"2026-12-12", "2026-12-13"} & set(h["no_observation_weekdays"] + [r["date"] for r in h["rows"]])
        assert h["newest"] == {"date": "2026-12-14", "value": 4.88, "age_days": 1, "freshness": "FRESH"}
        assert h["state"] == "MEASURED" and "trend" not in h and "direction" not in h

    def test_the_notes_price_is_never_served_as_the_yield(self):
        def fill(db):
            from tests.test_news_macro_card_5271 import _bar
            _store(db, [(date(2026, 12, 11), 4.30), (date(2026, 12, 14), 4.88)])
            _store(db, [(date(2026, 12, 9), 108.83)])                          # a price under the yield's series: refused
            _bar(db, "UST10Y", NOW - timedelta(minutes=20), close=108.8)       # the note, under its own name
            _bar(db, "US10Y", datetime(2026, 8, 27, 20, 45, tzinfo=timezone.utc), close=108.8)
        h = self._run(fill)
        assert [r["value"] for r in h["rows"]] == [4.30, 4.88] and h["refused_not_a_yield"] == 1
        assert all(r["value"] < 20 for r in h["rows"]) and "UST10Y" in h["not_this"] and "PRICE" in h["not_this"]

    def test_empty_and_old_are_said(self):
        h = self._run(lambda db: None)
        assert h["state"] == "NO_DATA" and h["rows"] == [] and h["newest"] is None and "no observation" in h["why"]
        h = self._run(lambda db: _store(db, [(date(2026, 12, 1), 4.0)]))
        assert h["state"] == "STALE" and h["newest"]["age_days"] == 14 and "14 days old (limit 7)" in h["why"]

    def test_forty_values_and_more_come_in_the_default_window(self):
        days = [date(2026, 12, 14) - timedelta(days=i) for i in range(89)]
        h = self._run(lambda db: _store(db, [(d, 4.0 + i / 1000) for i, d in enumerate(days) if d.weekday() < 5]))
        assert h["count"] >= 60 and h["no_observation_weekdays"] == []
        assert self._run(lambda db: _store(db, [(d, 4.0) for d in days if d.weekday() < 5]), days=7)["count"] <= 6

    def test_the_route(self, client):
        r = client.get("/api/v1/macro/yield-history", headers=H)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["rule"] == "yield-history-v1" and j["symbol"] == "US10Y" and isinstance(j["rows"], list)
        assert client.get("/api/v1/macro/yield-history").status_code in (401, 403)
        assert client.post("/api/v1/macro/yield-history", headers=H).status_code == 405
        for q in ("symbol=UST10Y", "symbol=GOLD", "days=0", "days=401"):
            assert client.get(f"/api/v1/macro/yield-history?{q}", headers=H).status_code == 400, q

    def test_no_engine_reads_it_and_the_limit_is_the_readings_own(self):
        from app.services import macro_readings as mr, yield_history as yh

        assert mr.limit_days("DGS10") == 7 and yh.SERIES["US10Y"]["series"] == mr.OFFICIAL["US10Y"]["series"]
        hits = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "app").rglob("*.py")
                      if re.search(r"yield_history|yield-history-v1", p.read_text(errors="ignore")))
        assert hits == ["app/routers/api_v1.py", "app/services/yield_history.py"]

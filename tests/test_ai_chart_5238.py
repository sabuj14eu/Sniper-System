"""v5.238 — the AI chart window: the Terminal's Ask-AI doors. The laws it must keep, each as a test:
the key is never shown or logged; a plan on stale or UNKNOWN data is refused; a plan's levels are written once;
the scoring rules; nothing reaches the signal mirror; the daily limit; a custom address must be public https."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.models.trading import AIChatTurn, AIModelKey, AIPlan, AIPlanImmutable, Candle, Signal
from app.models.user import AuditLog
from app.services import ai_chart as ac
from app.services import ai_providers as ap

KEY = "sk-test-SECRET-abcdef123456"


def _add(user_client, **kw):
    body = {"provider": "anthropic", "model": "claude-sonnet-5-5", "api_key": KEY, "daily_limit": 3, **kw}
    return user_client.post("/ai/models.json", json=body)


def test_add_model_stores_the_key_encrypted_and_never_shows_it(user_client):
    r = _add(user_client, label="t-add")
    assert r.status_code == 200, r.text
    assert KEY not in r.text and "abcdef" not in r.text and r.json()["key_stored"] is True
    lst = user_client.get("/ai/models.json")
    assert lst.status_code == 200 and KEY not in lst.text and "123456" not in lst.text
    assert "never trades" in lst.json()["rule"] and lst.json()["leaves_box"]
    db = SessionLocal()
    m = db.get(AIModelKey, r.json()["id"])
    assert m.key_enc and KEY not in m.key_enc
    logs = db.query(AuditLog).filter(AuditLog.action.like("ai_model.%")).all()
    assert logs and all(KEY not in (a.detail or "") for a in logs)
    db.close()


def test_the_routes_need_a_login(client):
    assert client.get("/ai/models.json", follow_redirects=False).status_code in (302, 303, 401)
    assert client.post("/ai/ask.json", json={}, follow_redirects=False).status_code in (302, 303, 401)


def test_bad_inputs_are_refused(user_client):
    assert _add(user_client, provider="nope").status_code == 400
    assert _add(user_client, api_key="short").status_code == 400
    assert _add(user_client, model="bad name with spaces").status_code == 400
    assert _add(user_client, daily_limit=0).status_code == 400
    assert user_client.post("/ai/models.json", data={"x": 1}).status_code == 415


def test_custom_base_url_must_be_public_https():
    pub = lambda h, p: [(0, 0, 0, "", ("93.184.216.34", 443))]
    priv = lambda h, p: [(0, 0, 0, "", ("10.0.0.5", 443))]
    meta = lambda h, p: [(0, 0, 0, "", ("169.254.169.254", 443))]
    assert ap.check_custom_base_url("https://llm.example.com/v1/", resolve=pub) == "https://llm.example.com/v1"
    for url, res in (("http://llm.example.com", pub), ("https://db", priv), ("https://x.example", meta)):
        with pytest.raises(ap.BadBaseUrl):
            ap.check_custom_base_url(url, resolve=res)


def test_provider_shapes_put_the_key_in_a_header_never_the_url():
    for p in ap.PROVIDERS:
        url, headers, body = ap.build_request(p, ap.base_url_for(p, "https://x.example/v1"), "m", KEY, "sys",
                                              [{"role": "user", "content": "hi"}])
        assert KEY not in url and KEY in " ".join(headers.values())
    assert ap.parse_response("anthropic", {"content": [{"text": "a"}], "usage": {"input_tokens": 3}})[0] == "a"
    assert ap.parse_response("openai", {"choices": [{"message": {"content": "b"}}]})[0] == "b"
    assert ap.parse_response("gemini", {"candidates": [{"content": {"parts": [{"text": "c"}]}}]})[0] == "c"
    with pytest.raises(ValueError):
        ap.parse_response("openai", {"choices": []})


def test_split_plan_reads_the_last_plan_line():
    body, plan, seen = ac.split_plan('Gold looks heavy.\nPLAN: {"side": "SELL", "entry": 10, "sl": 11, "tp1": 8, "tp2": null}')
    assert body == "Gold looks heavy." and plan["side"] == "SELL" and seen
    assert ac.split_plan("Nothing to do.\nPLAN: NONE") == ("Nothing to do.", None, True)
    assert ac.split_plan("no line at all")[1] is None
    assert "_unreadable" in ac.split_plan("x\nPLAN: {broken")[1]


def _ctx(allowed=True, last=100.0, atr=2.0):
    return {"plan_allowed": allowed, "plan_refused_because": [] if allowed else ["bias STALE"],
            "market": {"last_close": last, "atr": atr}}


def test_check_plan_refuses_stale_data_first_then_bad_levels():
    good = {"side": "BUY", "entry": 99, "sl": 97, "tp1": 103}
    assert ac.check_plan(good, _ctx(allowed=False))[0] == "REFUSED_STALE"
    assert ac.check_plan(good, _ctx())[0] == "ACCEPTED"
    assert ac.check_plan({**good, "sl": 100}, _ctx())[0] == "INVALID"              # stop above a buy entry
    assert ac.check_plan({**good, "tp2": 101}, _ctx())[0] == "INVALID"             # tp2 before tp1
    assert ac.check_plan({**good, "entry": 110, "sl": 108, "tp1": 115}, _ctx())[0] == "INVALID"   # 5 ATR away
    assert ac.check_plan({"side": "HOLD"}, _ctx())[0] == "INVALID"


def _bars(t0, rows, step=900):
    return [{"t": t0 + (i + 1) * step, "h": h, "l": l, "c": c} for i, (h, l, c) in enumerate(rows)]


def test_score_rules():
    t0 = 1_700_000_000
    p = {"side": "BUY", "entry": 100, "sl": 98, "tp1": 104, "t": t0}
    assert ac.score_plan(p, _bars(t0, [(101, 99.5, 100), (105, 100, 104)]))["outcome"] == "TP1"
    assert ac.score_plan(p, _bars(t0, [(101, 99.5, 100), (105, 100, 104)]))["r"] == 2.0
    assert ac.score_plan(p, _bars(t0, [(101, 99.5, 100), (105, 97, 99)]))["outcome"] == "SL"   # both touched: stop
    assert ac.score_plan(p, _bars(t0, [(105, 97.9, 100)]))["outcome"] == "SL"     # fill bar reads the stop only
    assert ac.score_plan(p, _bars(t0, [(103, 101, 102)] * ac.FILL_BARS + [(103, 101, 102)]))["outcome"] == "NO_FILL"
    assert ac.score_plan(p, _bars(t0, [(101, 99, 100)] * (ac.HOLD_BARS + 1)))["outcome"] == "EXPIRED"
    assert ac.score_plan(p, _bars(t0, [(101, 99.5, 100)]))["outcome"] == "OPEN"
    holed = [{"t": t0 + 900, "h": 101, "l": 99.5, "c": 100}, {"t": t0 + 900 + 5 * 3600, "h": 105, "l": 100, "c": 104}]
    assert ac.score_plan(p, holed)["outcome"] == "DATA_HOLE"
    s = {"side": "SELL", "entry": 100, "sl": 102, "tp1": 97, "t": t0}
    assert ac.score_plan(s, _bars(t0, [(100.5, 99, 100), (100, 96, 97)]))["outcome"] == "TP1"


def test_plan_levels_are_written_once():
    db = SessionLocal()
    p = AIPlan(turn_id=1, user_id=1, model_key_id=1, provider="anthropic", model="m", symbol="X", side="BUY",
               entry=1.0, sl=0.5, tp1=2.0, verdict="ACCEPTED", stamps={})
    db.add(p)
    db.commit()
    p.outcome = "OPEN"
    db.commit()                                   # the outcome may fill in
    p.entry = 1.1
    with pytest.raises(AIPlanImmutable):
        db.commit()
    db.rollback()
    with pytest.raises(AIPlanImmutable):
        db.delete(db.get(AIPlan, p.id))
        db.commit()
    db.rollback()
    db.close()


@pytest.fixture()
def model_id(user_client):
    return _add(user_client, label="t-ask", daily_limit=2).json()["id"]


def _fake(text):
    seen = {}

    def call(**kw):
        seen.update(kw)
        return {"ok": True, "text": text, "duration_ms": 5}
    return call, seen


def test_ask_stores_turn_and_plan_and_never_touches_the_signal_mirror(user_client, model_id, monkeypatch):
    from app.services import ai_ledger

    signals_before = SessionLocal().query(Signal).count()
    call, seen = _fake('Sell the rally.\nPLAN: {"side": "SELL", "entry": 2000, "sl": 2010, "tp1": 1990, "tp2": null}')
    monkeypatch.setattr(ai_ledger, "call_chat", call)
    body = {"model_id": model_id, "question": "entry sl tp for gold?", "symbol": "GOLD", "tf": "15m",
            "thread_id": "t1", "chart": {"visible_from": "a", "visible_to": "b", "levels": [{"name": "SL", "price": 1}]}}
    r = user_client.post("/ai/ask.json", json=body)
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["status"] == "OK" and v["answer"] == "Sell the rally." and v["label"] == ac.LABEL
    assert v["plan"]["label"] == ac.PLAN_LABEL and v["plan"]["side"] == "SELL"
    # the test database has no live GOLD candles / bias: the plan must be REFUSED, never accepted on stale data
    assert v["plan_allowed"] is False and v["plan"]["verdict"] == "REFUSED_STALE" and v["plan"]["outcome"] == "NOT SCORED"
    assert seen["api_key"] == KEY and "PLAN_ALLOWED: no" in seen["messages"][-1]["content"]
    assert SessionLocal().query(Signal).count() == signals_before
    # memory: the second question carries the first turn back
    call2, seen2 = _fake("Still heavy.\nPLAN: NONE")
    monkeypatch.setattr(ai_ledger, "call_chat", call2)
    body["question"] = "and now?"
    v2 = user_client.post("/ai/ask.json", json=body).json()
    assert v2["plan"] is None and seen2["messages"][0]["content"].endswith("entry sl tp for gold?")
    # the daily limit (2): the third call is refused without calling the provider
    called = []
    monkeypatch.setattr(ai_ledger, "call_chat", lambda **kw: called.append(1))
    v3 = user_client.post("/ai/ask.json", json=body).json()
    assert v3["status"] == "LIMIT" and not called
    h = user_client.get("/ai/history.json?thread_id=t1").json()
    assert [t["question"] for t in h["turns"]][:2] == ["entry sl tp for gold?", "and now?"]


def test_accepted_plan_is_scored_on_stored_candles(user_client, monkeypatch):
    db = SessionLocal()
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    t0 = now - timedelta(hours=3)
    for i in range(8):
        ts = t0 + timedelta(minutes=15 * i)
        h, l = (101, 99.5) if i < 4 else (105, 100)
        db.add(Candle(symbol="AIPLANSYM", tf="15m", ts=ts, open=100, high=h, low=l, close=100, source="test"))
    me = db.query(AIModelKey).filter(AIModelKey.label == "t-add").first()
    p = AIPlan(turn_id=0, user_id=me.user_id, model_key_id=me.id, provider="anthropic", model="score-m",
               symbol="AIPLANSYM", side="BUY", entry=100, sl=98, tp1=104, verdict="ACCEPTED",
               bias_at_plan="bullish", stamps={}, created_at=t0 - timedelta(minutes=1))
    db.add(p)
    db.commit()
    pid = p.id
    db.close()
    card = user_client.get("/ai/plans.json").json()
    row = next(x for x in card["recent"] if x["id"] == pid)
    assert row["outcome"] == "TP1" and row["r"] == 2.0
    m = next(x for x in card["models"] if x["model"] == "anthropic:score-m")
    cells = {c["cell"]: c for c in m["cells"]}
    assert cells["ALL"]["n"] == 1 and cells["ALL"]["word"].startswith("LUCK")
    assert "BUY · WITH BIAS" in cells
    assert "CANNOT SEPARATE" in card["law"]


def test_disable_and_delete_wipe_the_key_and_are_audited(user_client, model_id):
    assert user_client.post(f"/ai/models/{model_id}/update", json={"enabled": False}).json()["enabled"] is False
    assert user_client.post(f"/ai/models/{model_id}/delete").status_code == 200
    db = SessionLocal()
    m = db.get(AIModelKey, model_id)
    assert m.key_enc == "" and m.deleted_at is not None
    acts = [a.action for a in db.query(AuditLog).filter(AuditLog.detail.like(f"model #{model_id} %")).all()]
    assert {"ai_model.add", "ai_model.update", "ai_model.delete"} <= set(acts)
    db.close()
    assert user_client.post(f"/ai/models/{model_id}/update", json={"enabled": True}).status_code == 404


def test_provider_error_body_is_never_stored(monkeypatch):
    import httpx

    from app.models.trading import AICall
    from app.services import ai_ledger

    class R:
        status_code = 401
        def json(self):
            return {"error": {"message": f"Incorrect API key provided: {KEY}"}}
    monkeypatch.setattr(httpx, "post", lambda *a, **k: R())
    res = ai_ledger.call_chat(provider="openai", base_url="https://api.openai.com/v1", model="m", api_key=KEY,
                              system="s", messages=[{"role": "user", "content": "x"}], symbol="AIERRTEST")
    assert res["ok"] is False and KEY not in str(res)
    db = SessionLocal()
    row = db.query(AICall).filter(AICall.symbol == "AIERRTEST").order_by(AICall.id.desc()).first()
    assert row.status == "ERROR" and row.error == "HTTP 401" and KEY not in row.error
    db.close()


def test_nothing_in_the_decision_path_imports_the_ai_chart():
    """Iron Rule 1: no lane, gate, desk, scanner, webhook, sweeper or notifier reads an AI answer."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "app"
    users = [p for p in root.rglob("*.py")
             if ("ai_chart" in p.read_text() or "AIPlan" in p.read_text() or "AIChatTurn" in p.read_text())]
    allowed = {"routers/ai_chart.py", "services/ai_chart.py", "models/trading.py", "main.py",
               "services/ai_ledger.py",            # the ledger names its caller in a docstring; it reads no answer
               "services/plan_compare.py"}         # v5.285: a read-only table; its only reader is routers/ai_chart.py
    assert {str(p.relative_to(root)) for p in users} <= allowed

"""v5.286 — the AI analysis layer says what is solid and what is not. Display only.

Pinned: the provider call says when the answer limit cut it (and a model that thinks first no longer reads as
"the call failed (ValueError)"); Ask AI sends the larger limit; the prompt is a NEW version that carries the
review rules; every plan carries arithmetic the model did not write (R:R, distances, entry touched, bars closed
since); what cannot be computed is UNKNOWN, never a number; nothing here decides, trades or changes a rule.
"""
from __future__ import annotations

import pathlib
from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.models.trading import AIChatTurn, AIPlan, Candle
from app.services import ai_chart as ac
from app.services import ai_ledger

ROOT = pathlib.Path(__file__).resolve().parents[1]
KEY = "sk-test-SECRET-5286-abcdef"
SYM = "AIR5286"


def _post(monkeypatch, body, status=200):
    import httpx

    class R:
        status_code = status

        def json(self):
            return body
    seen = {}

    def post(url, headers=None, json=None, timeout=None):
        seen.update(json=json, timeout=timeout)
        return R()
    monkeypatch.setattr(httpx, "post", post)
    return seen


def _call(provider="anthropic", **kw):
    return ai_ledger.call_chat(provider=provider, base_url="https://x.example/v1", model="m", api_key=KEY,
                               system="s", messages=[{"role": "user", "content": "x"}], symbol=SYM, **kw)


def test_stop_word_reads_one_field_per_format():
    assert ai_ledger.stop_word("anthropic", {"stop_reason": "max_tokens"}) == "CUT_BY_LIMIT"
    assert ai_ledger.stop_word("anthropic", {"stop_reason": "refusal"}) == "DECLINED"
    assert ai_ledger.stop_word("anthropic", {"stop_reason": "end_turn"}) == ""
    assert ai_ledger.stop_word("openai", {"choices": [{"finish_reason": "length"}]}) == "CUT_BY_LIMIT"
    assert ai_ledger.stop_word("gemini", {"candidates": [{"finishReason": "MAX_TOKENS"}]}) == "CUT_BY_LIMIT"
    for junk in ({}, {"choices": []}, {"candidates": [None]}, {"stop_reason": None}):
        for prov in ("anthropic", "openai", "gemini"):
            assert ai_ledger.stop_word(prov, junk) == ""


def test_a_model_that_thinks_the_limit_away_is_named_not_a_value_error(client, monkeypatch):
    from app.models.trading import AICall

    _post(monkeypatch, {"content": [{"type": "thinking", "thinking": ""}], "stop_reason": "max_tokens",
                        "usage": {"input_tokens": 9, "output_tokens": 1200}})
    res = _call(max_tokens=1200)
    assert res["ok"] is False and "answer limit (1200 tokens) was used up before any text" in res["error"]
    assert "ValueError" not in res["error"] and res["stop"] == "CUT_BY_LIMIT" and KEY not in str(res)
    db = SessionLocal()
    row = db.query(AICall).filter(AICall.symbol == SYM).order_by(AICall.id.desc()).first()
    assert row.status == "ERROR" and row.error == "CUT_BY_LIMIT"
    db.close()
    # no text and no stated reason stays what it was: an honest failure with the class name
    _post(monkeypatch, {"content": []})
    assert _call()["error"] == "the call failed (ValueError)"
    _post(monkeypatch, {"content": [], "stop_reason": "refusal"})
    assert _call()["error"] == "the model declined to answer"


def test_a_cut_answer_with_text_is_ok_and_flagged(client, monkeypatch):
    seen = _post(monkeypatch, {"content": [{"type": "text", "text": "half an ans"}], "stop_reason": "max_tokens"})
    res = _call(max_tokens=50, timeout_s=7)
    assert res["ok"] is True and res["cut"] is True and res["text"] == "half an ans"
    assert seen["json"]["max_tokens"] == 50 and seen["timeout"] == 7 and "thinking" not in seen["json"]
    _post(monkeypatch, {"content": [{"type": "text", "text": "whole"}], "stop_reason": "end_turn"})
    assert _call()["cut"] is False


def test_the_prompt_is_a_new_version_and_carries_the_review_rules():
    assert ac.PROMPT_VERSION == "chartchat-v2" and ac.PROMPT_VERSION_TE == "chartchat-v2+te1"
    s = ac.SYSTEM
    for part in ("CONFIRMED", "CONFLICTING", "UNKNOWN OR STALE", "THE MATH", "WRONG IF", "WHAT THIS IS"):
        assert part in s, part
    for rule in ("Never write that \\\nall timeframes are aligned unless every one of them is".replace("\\\n", ""),
                 "top is the higher price", "INSIDE a zone of a higher timeframe", "TICK volume",
                 "NOT several confirmations", "already touched", "confirms nothing",
                 "Never repeat an old plan as if nothing had changed"):
        assert rule in s, rule
    assert s.rstrip().endswith("the PLAN line is the last line.") and 'PLAN: NONE' in s      # rule 4 is untouched
    assert "PLAN_ALLOWED is \"no\": do NOT give levels" in s                                 # the stale-data refusal too


class _P:
    """A plan as plan_math reads it (no database)."""
    def __init__(self, **kw):
        self.__dict__.update(dict(side="SELL", entry=54.470, sl=55.090, tp1=53.182, tp2=52.852, tf="15m",
                                  verdict="ACCEPTED", verdict_reason="", outcome="WAITING", entered_at=None,
                                  created_at=datetime(2026, 12, 16, 22, 3, tzinfo=timezone.utc),
                                  stamps={"last_closed_bar": {"15m": "2026-12-16T21:45:00+00:00"}}), **kw)


def test_the_math_of_his_sol_case():
    now = datetime(2026, 12, 16, 22, 48, tzinfo=timezone.utc)
    bar = {"t": int(datetime(2026, 12, 16, 22, 30, tzinfo=timezone.utc).timestamp()), "c": 54.312}
    m = ac.plan_math(_P(), {"last_close": 54.07, "atr": 0.40}, bar, 3, now)
    assert m["rule"] == "ai-plan-math-v1" and "no model wrote these numbers" in m["source"]
    assert m["levels_in_order"] is True and m["risk"] == 0.62
    assert m["rr_tp1"] == 2.08 and m["rr_tp2"] == 2.61                    # 1.288 / 0.62 and 1.618 / 0.62
    assert "price meets tp1 (53.182) first, then tp2 (52.852)" in m["first_target"] and m["targets_in_order"] is True
    b = m["at_birth"]
    assert b["entry_dist_atr"] == 1.0 and b["risk_atr"] == 1.55 and b["entry_side"] == "above the last close"
    assert b["last_closed_bar"] == "2026-12-16T21:45:00+00:00"
    n = m["now"]
    assert n["last_close"] == 54.312 and n["entry_dist"] == 0.158 and n["entry_dist_atr"] == 0.4
    assert n["last_closed_bar"].startswith("2026-12-16T22:30") and n["bars_closed_since_plan"] == 3
    assert n["live_quote"].startswith("UNKNOWN") and n["atr_used"] == "the ATR stored at birth"
    assert m["status"].startswith("WAITING") and m["entry_touched"].startswith("NO — not in the 3 closed")
    assert m["plan_age_min"] == 45.0 and "3 bar(s) have closed since" in m["reassess"]


def test_what_cannot_be_computed_is_unknown_never_a_number():
    m = ac.plan_math(_P(), None, None, None)
    assert m["rr_tp1"] == 2.08                                            # the plan's own levels need nothing else
    assert "UNKNOWN" in m["at_birth"]["why"] and "entry_dist_atr" not in m["at_birth"]
    assert "UNKNOWN" in m["now"]["why"] and "last_close" not in m["now"]
    assert m["entry_touched"].startswith("UNKNOWN") and "reassess" not in m
    bad = ac.plan_math(_P(sl=54.0), {"last_close": 54.1, "atr": 0.4})    # a SELL with its stop below the entry
    assert bad["levels_in_order"] is False and "rr_tp1" not in bad and "nothing is computed" in bad["why"]
    odd = ac.plan_math(_P(tp2=53.5), {"last_close": 54.1, "atr": 0.4})
    assert odd["targets_in_order"] is False and "is NOT beyond tp1" in odd["first_target"]
    inv = ac.plan_math(_P(verdict="INVALID", verdict_reason="entry 4.0 ATR from the last close (limit 3)"), {})
    assert inv["status"].startswith("NOT SCORED — INVALID") and "now" not in inv and "entry_touched" not in inv
    done = ac.plan_math(_P(outcome="TP1", entered_at=datetime(2026, 12, 16, 22, 30, tzinfo=timezone.utc)), {})
    assert done["status"].startswith("FINISHED") and done["entry_touched"].startswith("YES") and "now" not in done
    assert ac.plan_math(_P(outcome="NO_FILL"), {})["entry_touched"].startswith("NO — never")


@pytest.fixture()
def model_id(user_client):
    r = user_client.post("/ai/models.json", json={"provider": "anthropic", "model": "claude-sonnet-5-5",
                                                  "api_key": KEY, "daily_limit": 5, "label": "t-5286"})
    return r.json()["id"]


def test_ask_sends_the_limit_and_the_answer_carries_the_math_and_the_cut(user_client, model_id, monkeypatch):
    seen = {}
    ctx = {"as_of": "t", "symbol": SYM, "tf": "15m", "plan_allowed": True, "plan_refused_because": [],
           "market": {"last_close": 100.0, "atr": 2.0, "validated_bias": "bearish"}, "candles": {},
           "terminal_view": {"visible_from": "", "visible_to": "", "levels_drawn": []},
           "stamps": {"last_closed_bar": {"15m": "2026-12-16T22:30:00+00:00"}}}
    monkeypatch.setattr(ac, "build_chart_context", lambda *a, **k: dict(ctx))

    def call(**kw):
        seen.update(kw)
        return {"ok": True, "cut": True, "duration_ms": 5,
                "text": 'sell the pullback\nPLAN: {"side": "SELL", "entry": 101, "sl": 103, "tp1": 97, "tp2": null}'}
    monkeypatch.setattr(ai_ledger, "call_chat", call)
    v = user_client.post("/ai/ask.json", json={"question": "plan?", "symbol": SYM, "tf": "15m", "thread_id": "t5286",
                                               "model_id": model_id}).json()
    assert seen["max_tokens"] == ac.ANSWER_LIMIT == 8000 and seen["timeout_s"] == 120
    assert seen["prompt_version"] == "chartchat-v2" and v["prompt_version"] == "chartchat-v2"
    assert "cut by the answer limit (8000 tokens)" in v["answer_cut"]
    m = v["plan"]["math"]
    assert v["plan"]["verdict"] == "ACCEPTED" and m["rr_tp1"] == 2.0 and m["rr_tp2"] is None
    assert m["at_birth"]["entry_dist_atr"] == 0.5 and m["status"].startswith("WAITING")
    assert m["now"]["bars_closed_since_plan"] == 0 and "UNKNOWN" in m["now"]["why"]   # no candle stored for it

    # two closed bars later, the second trades through the entry: history shows the plan against them
    db = SessionLocal()
    p = db.query(AIPlan).filter(AIPlan.id == v["plan"]["id"]).first()
    t0 = (datetime.now(timezone.utc) - timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    db.query(AIPlan).filter(AIPlan.id == p.id).update({"created_at": t0 - timedelta(minutes=1)})
    for i, (h, l, c) in enumerate(((100.5, 99.5, 100.2), (101.5, 100.1, 101.2))):
        db.add(Candle(symbol=SYM, tf="15m", ts=t0 + timedelta(minutes=15 * i), open=100, high=h, low=l, close=c,
                      source="test"))
    db.commit()
    db.close()
    h = user_client.get("/ai/history.json?thread_id=t5286").json()
    m2 = h["turns"][-1]["plan"]["math"]
    assert h["turns"][-1]["plan"]["outcome"] == "OPEN" and m2["status"].startswith("ENTERED")
    assert m2["entry_touched"].startswith("YES") and m2["now"]["last_close"] == 101.2
    assert m2["now"]["bars_closed_since_plan"] == 2 and m2["now"]["entry_dist"] == 0.2 and "reassess" not in m2
    rec = next(x for x in user_client.get("/ai/plans.json").json()["recent"] if x["id"] == v["plan"]["id"])
    assert rec["math"]["rr_tp1"] == 2.0


def test_the_key_test_leaves_room_to_think(user_client, model_id, monkeypatch):
    seen = {}
    monkeypatch.setattr(ai_ledger, "call_chat", lambda **kw: seen.update(kw) or {"ok": True, "duration_ms": 1})
    assert user_client.post(f"/ai/models/{model_id}/test").json()["ok"] is True
    assert seen["max_tokens"] == ac.KEY_TEST_LIMIT == 1024


def test_display_only():
    """The math and the prompt are read by the AI door alone; no lane, desk, gate, sweeper or notifier names them."""
    app = ROOT / "app"
    for name in ("plan_math", "plan_maths", "MATH_RULE", "ANSWER_LIMIT"):
        users = {str(p.relative_to(app)) for p in app.rglob("*.py") if name in p.read_text()}
        assert users <= {"services/ai_chart.py", "routers/ai_chart.py"}, (name, users)
    src = (app / "services/ai_chart.py").read_text()
    a, b = src.index("def plan_math("), src.index("# --------------------------------------------------------------------- ask")
    for word in ("db.add(", "db.commit(", ".delete(", ".update({"):
        assert word not in src[a:b], word

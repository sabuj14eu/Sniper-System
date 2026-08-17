"""v4.5 — every cent this platform spends leaves a row, and $10/week is a
HARD cap (user decision: "10 dollar week ok because this is demo").

Born from a real investigation: an unexplained bill took four rounds of
source-reading to attribute, because the paying paths recorded nothing.
Proofs here: one metered door, refusals cost nothing and are recorded,
the cap actually stops the call, and a stopped budget degrades to the
deterministic output instead of breaking anything.
"""
import pytest


def _clear(db):
    from app.models.trading import AICall

    db.query(AICall).delete()
    db.commit()


# Every way a Python file can reach a model API. The v4.10 lesson: the
# first version of this guard only banned the HOSTNAME, so a bypass using
# the official SDK — `from anthropic import Anthropic; client.messages
# .create(...)` — passed it cleanly. Verified by planting exactly that
# file and watching the test stay green. A guard that would not have
# caught the real bug is theatre (standard set by the bot-box session).
FORBIDDEN_CALL_PATTERNS = (
    "api.anthropic.com",        # raw HTTP to the messages endpoint
    "import anthropic",         # the official SDK, either import form
    "from anthropic",
    "messages.create",          # the SDK call itself, however imported
    "api.openai.com", "generativelanguage.googleapis.com",   # any provider
)


def _executable_source(path) -> str:
    """Source with docstrings and comments removed — the guard must fire on
    CODE, not on a file that merely documents the rule."""
    text = path.read_text()
    no_comments = "\n".join(ln for ln in text.splitlines()
                             if not ln.strip().startswith("#"))
    return "".join(no_comments.split('"""')[::2])


def test_there_is_exactly_one_door_to_the_model_api():
    """Any new lane must go through the ledger, whichever client it uses.
    An unmetered path is how a budget cap becomes a suggestion and an
    unexplained bill becomes unattributable."""
    from pathlib import Path

    offenders = {}
    for path in Path("app").rglob("*.py"):
        if path.name == "ai_ledger.py":
            continue
        src = _executable_source(path)
        hit = [pat for pat in FORBIDDEN_CALL_PATTERNS if pat in src]
        if hit:
            offenders[str(path)] = hit
    assert not offenders, (
        f"unmetered model call outside services/ai_ledger.py: {offenders}. "
        f"Route it through ai_ledger.call_messages so it is budgeted and "
        f"recorded.")


def test_the_one_door_guard_actually_catches_a_bypass(tmp_path):
    """Proof the guard is not theatre: the SDK-style bypass that slipped
    past its first version is detected now."""
    bypass = tmp_path / "sneaky.py"
    bypass.write_text(
        "from anthropic import Anthropic\n"
        "def lane(p):\n"
        "    return Anthropic().messages.create(model='m', max_tokens=1,\n"
        "                                       messages=[]).content[0].text\n")
    src = _executable_source(bypass)
    assert [pat for pat in FORBIDDEN_CALL_PATTERNS if pat in src]

    # …and a file that only DOCUMENTS the rule is not an offender
    innocent = tmp_path / "doc.py"
    innocent.write_text('"""Never call messages.create outside the ledger."""\n'
                        "# api.anthropic.com is reached only by ai_ledger\n"
                        "VALUE = 1\n")
    assert not [pat for pat in FORBIDDEN_CALL_PATTERNS
                if pat in _executable_source(innocent)]


def test_a_successful_call_is_metered_with_tokens_and_cost(client, monkeypatch):
    from app.database import SessionLocal
    from app.models.trading import AICall
    from app.services import ai_ledger

    class Resp:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"content": [{"text": "hello"}],
                    "usage": {"input_tokens": 1000, "output_tokens": 500}}

    monkeypatch.setattr(ai_ledger, "get_settings", lambda: _settings(key="k", cap=10.0))
    import httpx

    monkeypatch.setattr(httpx, "post", lambda *a, **k: Resp())

    db = SessionLocal()
    _clear(db)
    out = ai_ledger.call_messages("hi", lane="BRIEF", symbol="GOLD")
    assert out == "hello"
    row = db.query(AICall).one()
    assert row.lane == "BRIEF" and row.symbol == "GOLD" and row.status == "OK"
    assert row.tokens_in == 1000 and row.tokens_out == 500
    # 1000 in @ $3/Mtok + 500 out @ $15/Mtok = 0.003 + 0.0075
    assert row.est_cost_usd == pytest.approx(0.0105)
    assert row.price_note
    _clear(db)
    db.close()


def _settings(key="", cap=10.0):
    class S:
        ai_api_key = key
        ai_model = "claude-sonnet-5"
        ai_prompt_version = "sessioncall-v2"
        ai_weekly_budget_usd = cap
        ai_price_in_per_mtok = 3.0
        ai_price_out_per_mtok = 15.0

    return S()


def test_the_weekly_cap_refuses_the_call_before_spending(client, monkeypatch):
    """Over budget = no HTTP request at all. The refusal is recorded, and
    a refused call costs nothing."""
    from app.database import SessionLocal
    from app.models.trading import AICall
    from app.models.user import utcnow
    from app.services import ai_ledger

    db = SessionLocal()
    _clear(db)
    db.add(AICall(lane="BRIEF", model="m", status="OK", tokens_in=1,
                  tokens_out=1, est_cost_usd=10.5, created_at=utcnow()))
    db.commit()

    monkeypatch.setattr(ai_ledger, "get_settings", lambda: _settings(key="k", cap=10.0))
    import httpx

    def explode(*a, **k):
        raise AssertionError("the cap must stop the call BEFORE the network")

    monkeypatch.setattr(httpx, "post", explode)

    with pytest.raises(ai_ledger.BudgetExceeded):
        ai_ledger.call_messages("hi", lane="BRIEF", symbol="GOLD")

    stopped = db.query(AICall).filter_by(status="BUDGET_STOPPED").one()
    assert stopped.est_cost_usd == 0.0 and "cap reached" in stopped.error
    state = ai_ledger.budget_state(db)
    assert state["over"] is True and state["blocked_calls"] == 1
    assert state["usd"] == 10.5 and state["cap"] == 10.0
    _clear(db)
    db.close()


def test_failed_and_refused_calls_never_count_as_spend(client, monkeypatch):
    from app.database import SessionLocal
    from app.models.trading import AICall
    from app.services import ai_ledger

    db = SessionLocal()
    _clear(db)
    db.add(AICall(lane="BRIEF", model="m", status="ERROR", est_cost_usd=0.0))
    db.add(AICall(lane="BRIEF", model="m", status="BUDGET_STOPPED", est_cost_usd=0.0))
    db.add(AICall(lane="SESSION_ROUND", model="m", status="OK",
                  tokens_in=100, tokens_out=100, est_cost_usd=0.0018))
    db.commit()
    s = ai_ledger.spend_since(db)
    assert s["calls"] == 1 and [l["lane"] for l in s["lanes"]] == ["SESSION_ROUND"]
    assert s["usd"] == 0.0018
    _clear(db)
    db.close()


def test_a_spent_budget_falls_back_to_the_template_brief(client, monkeypatch):
    """The point of the cap: money runs out, the DETERMINISTIC output does
    not. Same prices, same structure, plainer words, named reason."""
    from app.database import SessionLocal
    from app.services import brief as brief_svc
    from app.services.ai_ledger import BudgetExceeded

    def broke(*a, **k):
        raise BudgetExceeded("AI weekly budget reached ($10.50 / $10.00)")

    monkeypatch.setattr(brief_svc, "_call_model", broke)
    monkeypatch.setattr(brief_svc, "get_settings", _settings_with_key)

    db = SessionLocal()
    facts = {"symbol": "GOLD", "price": 100.0, "levels": []}
    nar = brief_svc.narrate(facts)
    assert nar["source"] == "TEMPLATE" and nar["text"] == ""
    assert nar["grounding"]["verdict"] == "BUDGET_STOPPED"
    assert "budget" in nar["grounding"]["error"].lower()
    db.close()


def _settings_with_key():
    return _settings(key="k", cap=10.0)


def test_the_model_mix_is_disclosed_like_the_prompt_version():
    """A cheaper model is a DIFFERENT competitor, not more samples of the
    old one. Switching to save money must never silently pool two arms."""
    from types import SimpleNamespace

    from app.services.ai_analyst import head_to_head

    def rec(model, ver="sessioncall-v2"):
        return SimpleNamespace(ai_model=model, ai_prompt_version=ver,
                               evaluated_at=None, symbol="X",
                               bot_outcome="WAIT", ai_outcome="WAIT",
                               auto_outcome="WAIT", bot_r=None, ai_r=None,
                               auto_r=None, ai_call={"decision": "WAIT"},
                               bot_call={"decision": "WAIT"},
                               auto_call={"decision": "WAIT"})

    same = head_to_head([rec("claude-sonnet-5") for _ in range(3)])
    assert same["ai_models"] == {"claude-sonnet-5": 3}
    assert same["ai_model_mixed"] is False and same["ai_protocol_mixed"] is False

    mixed = head_to_head([rec("claude-sonnet-5"), rec("claude-haiku-4-5-20251001")])
    assert mixed["ai_model_mixed"] is True
    assert mixed["ai_protocol_mixed"] is True          # pooling is flagged
    assert mixed["ai_models"]["claude-haiku-4-5-20251001"] == 1


def test_the_spend_panel_renders_with_the_cap(user_client):
    body = user_client.get("/three-lane").text
    assert "AI spend — last 7 days" in body
    assert "weekly cap" in body or "No weekly cap set" in body

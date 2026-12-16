"""🤖 AI CHART WINDOW routes (v5.238) — the doors the SignalMesh Terminal's "Ask AI" panel calls.

Session login (the user's own `bb_session`): the Terminal is served under this site at /terminal/, so its page calls
these routes on the same origin and the browser sends the login cookie itself. They are NOT under /api/, so the
CSRF origin check in main.py applies to every POST. A standard-access account is refused by `current_user` (the
access allow-list holds no button that spends) — this spends the user's own money, so it is opened deliberately,
not by default.

NOTHING here is a signal (Iron Rule 1): no route reads an answer into a lane, gate, desk, executor or Telegram.
The key is accepted once, encrypted, and never returned — not even its last characters (audit RC-10).
"""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.trading import AIChatTurn, AIModelKey, AIPlan
from app.models.user import User, utcnow
from app.security import encrypt_secret
from app.services import ai_chart as ac
from app.services import ai_providers as ap
from app.services.audit import audit

router = APIRouter(tags=["ai-chart"])
_THREAD = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
_SYMBOL = re.compile(r"^[A-Za-z0-9._!-]{1,32}$")


async def _body(request: Request) -> dict:
    if "application/json" not in request.headers.get("content-type", ""):
        raise HTTPException(415, "send JSON")
    try:
        b = await request.json()
    except ValueError:
        raise HTTPException(400, "the body is not JSON")
    if not isinstance(b, dict):
        raise HTTPException(400, "the body must be a JSON object")
    return b


def _own(db: Session, user: User, model_id: int) -> AIModelKey:
    m = db.get(AIModelKey, model_id)
    if m is None or m.user_id != user.id or m.deleted_at is not None:
        raise HTTPException(404, "no such model")
    return m


def _limit(v, default: int = 50) -> int:
    try:
        n = int(v)
    except (TypeError, ValueError):
        return default
    if not 1 <= n <= 1000:
        raise HTTPException(400, "the daily limit must be between 1 and 1000 calls")
    return n


@router.get("/ai/models.json")
def list_models(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return {"providers": ap.catalogue(),
            "models": [ac.model_view(m, ac.calls_today(db, m.id)) for m in ac.user_models(db, user.id)],
            "leaves_box": ac.LEAVES_BOX, "label": ac.LABEL, "plan_label": ac.PLAN_LABEL,
            "rule": "The AI reads and explains. It never trades: no answer reaches v7, the brain or an executor."}


@router.post("/ai/models.json")
async def add_model(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    b = await _body(request)
    provider = str(b.get("provider", "")).strip().lower()
    model = str(b.get("model", "")).strip()
    key = str(b.get("api_key", "")).strip()
    if provider not in ap.PROVIDERS:
        raise HTTPException(400, f"unknown provider — one of {', '.join(ap.PROVIDERS)}")
    if not re.fullmatch(r"[A-Za-z0-9._:/@-]{1,96}", model):
        raise HTTPException(400, "the model name is empty or has characters a model name does not have")
    if not 8 <= len(key) <= 400 or any(c.isspace() for c in key):
        raise HTTPException(400, "the API key looks wrong (empty, too short, or with spaces)")
    base_url = ""
    if provider == "custom":
        try:
            base_url = ap.check_custom_base_url(str(b.get("base_url", "")))
        except ap.BadBaseUrl as exc:
            raise HTTPException(400, str(exc))
    m = AIModelKey(user_id=user.id, provider=provider, model=model, label=str(b.get("label", ""))[:64].strip(),
                   base_url=base_url, key_enc=encrypt_secret(key), enabled=True,
                   daily_limit=_limit(b.get("daily_limit", 50)))
    db.add(m)
    db.flush()
    audit(db, "ai_model.add", f"model #{m.id} {provider}:{model} daily_limit={m.daily_limit} (key stored encrypted)",
          user_id=user.id, actor=f"user:{user.id}", request=request)
    return ac.model_view(m)


@router.post("/ai/models/{model_id}/update")
async def update_model(model_id: int, request: Request, db: Session = Depends(get_db),
                       user: User = Depends(current_user)):
    b = await _body(request)
    m = _own(db, user, model_id)
    changes = []
    if "enabled" in b:
        m.enabled = bool(b["enabled"])
        changes.append(f"enabled={m.enabled}")
    if "daily_limit" in b:
        m.daily_limit = _limit(b["daily_limit"])
        changes.append(f"daily_limit={m.daily_limit}")
    if "label" in b:
        m.label = str(b["label"])[:64].strip()
        changes.append("label")
    if b.get("api_key"):
        key = str(b["api_key"]).strip()
        if not 8 <= len(key) <= 400 or any(c.isspace() for c in key):
            raise HTTPException(400, "the API key looks wrong (empty, too short, or with spaces)")
        m.key_enc = encrypt_secret(key)
        m.last_test = ""
        changes.append("key replaced")
    if not changes:
        raise HTTPException(400, "nothing to change")
    audit(db, "ai_model.update", f"model #{m.id} {m.provider}:{m.model}: {', '.join(changes)}",
          user_id=user.id, actor=f"user:{user.id}", request=request)
    return ac.model_view(m, ac.calls_today(db, m.id))


@router.post("/ai/models/{model_id}/delete")
def delete_model(model_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    m = _own(db, user, model_id)
    m.key_enc, m.enabled, m.deleted_at = "", False, utcnow()
    audit(db, "ai_model.delete", f"model #{m.id} {m.provider}:{m.model}: key wiped; its plans keep their author",
          user_id=user.id, actor=f"user:{user.id}", request=request)
    return {"deleted": m.id}


@router.post("/ai/models/{model_id}/test")
def test_model(model_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from app.security import decrypt_secret
    from app.services import ai_ledger

    m = _own(db, user, model_id)
    if not m.key_enc:
        raise HTTPException(400, "no key stored")
    res = ai_ledger.call_chat(provider=m.provider, base_url=ap.base_url_for(m.provider, m.base_url), model=m.model,
                              api_key=decrypt_secret(m.key_enc), system="Answer with the single word OK.",
                              messages=[{"role": "user", "content": "Say OK."}], lane="CHART_TEST",
                              max_tokens=ac.KEY_TEST_LIMIT, prompt_version="test")
    when = utcnow().strftime("%H:%M UTC")
    m.last_test = (f"OK {when} · {res['duration_ms']} ms" if res.get("ok") else f"{res.get('error', 'failed')} · {when}")[:120]
    db.commit()
    return {"ok": bool(res.get("ok")), "last_test": m.last_test}


@router.post("/ai/ask.json")
async def ask(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    b = await _body(request)
    question = str(b.get("question", "")).strip()
    symbol = str(b.get("symbol", "")).strip().upper()
    tf = str(b.get("tf", "15m")).strip()
    thread = str(b.get("thread_id", "")).strip()
    if not question:
        raise HTTPException(400, "type a question")
    if len(question) > ac.MAX_QUESTION:
        raise HTTPException(400, f"the question is longer than {ac.MAX_QUESTION} characters")
    if not _SYMBOL.fullmatch(symbol):
        raise HTTPException(400, "no symbol")
    if tf not in ac.CHAT_TFS:
        raise HTTPException(400, f"timeframe must be one of {', '.join(ac.CHAT_TFS)}")
    if not _THREAD.fullmatch(thread):
        raise HTTPException(400, "thread_id must be 1-40 letters, digits, - or _")
    try:
        m = _own(db, user, int(b.get("model_id", 0)))
    except (TypeError, ValueError):
        raise HTTPException(400, "model_id must be a number")
    chart = b.get("chart") if isinstance(b.get("chart"), dict) else {}
    return ac.ask(db, user, m, question, symbol, tf, thread, chart)


@router.get("/ai/history.json")
def history(thread_id: str = "", limit: int = 50, db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = db.query(AIChatTurn).filter(AIChatTurn.user_id == user.id)
    if thread_id:
        if not _THREAD.fullmatch(thread_id):
            raise HTTPException(400, "bad thread_id")
        q = q.filter(AIChatTurn.thread_id == thread_id)
    turns = q.order_by(AIChatTurn.id.desc()).limit(max(1, min(int(limit), 200))).all()
    ac.score_open_plans(db, user_id=user.id)       # 5.286: a WAITING plan is read against the bars closed since
    plans = {p.turn_id: p for p in db.query(AIPlan).filter(AIPlan.turn_id.in_([t.id for t in turns])).all()} if turns else {}
    maths = ac.plan_maths(db, list(plans.values()))
    return {"turns": [ac.turn_view(t, plans.get(t.id), maths.get(plans[t.id].id) if t.id in plans else None)
                      for t in reversed(turns)], "label": ac.LABEL}


@router.get("/ai/plans.json")
def plans(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return ac.scorecard(db, user.id)


@router.get("/ai/plan-compare.json")
def plan_compare(symbol: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    """v5.285 — AI plans beside lane plans, one cell shape (services.plan_compare). Read-only."""
    from app.services import plan_compare as pc

    return pc.compare(db, user.id, symbol[:32])

"""🧾 AI SPEND LEDGER + BUDGET GUARD (v4.5, user decision).

THE ONLY PLACE IN THIS REPO THAT MAY CALL THE MODEL API. Every lane goes
through `call_messages`, so every cent this platform spends leaves a row
in `ai_calls` — lane, model, tokens, duration, estimated cost — and every
REFUSED or FAILED attempt leaves one too. A money path with no audit trail
is exactly how an unexplained bill takes four days to attribute.

BUDGET GUARD (user: "10 dollar week ok because this is demo"): before each
call the rolling 7-day estimate is compared with `BB_AI_WEEKLY_BUDGET_USD`.
Over the cap, the call is NOT made, a BUDGET_STOPPED row is written, and
the caller receives an exception it already knows how to handle — so the
brief falls back to its template and the research round records an honest
error. Running out of budget must never take a *trading* feature down;
nothing here touches the deterministic pipeline.

Costs are ESTIMATES from configured prices (`BB_AI_PRICE_IN_PER_MTOK` /
`BB_AI_PRICE_OUT_PER_MTOK`). The provider's console is the authority; this
ledger measures OUR share, which is the question it exists to answer.
"""
from __future__ import annotations

import ipaddress
import socket
import time
from datetime import timedelta
from urllib.parse import urlparse

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal
from app.models.trading import AICall
from app.models.user import utcnow

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"
WINDOW_DAYS = 7


class BudgetExceeded(RuntimeError):
    """Raised INSTEAD of spending. Callers treat it like any AI failure."""


def estimate_cost(tokens_in: int, tokens_out: int) -> float:
    s = get_settings()
    return round(tokens_in / 1e6 * s.ai_price_in_per_mtok
                 + tokens_out / 1e6 * s.ai_price_out_per_mtok, 6)


def _record(lane: str, symbol: str, model: str, prompt_version: str,
            status: str, price_note: str | None = None, **kw) -> None:
    """Ledger writes use their OWN session: the caller's transaction may be
    rolled back by the failure we are recording, and losing the evidence of
    a failed spend is how this whole investigation started."""
    db = SessionLocal()
    try:
        db.add(AICall(lane=lane, symbol=symbol or "", model=model,
                      prompt_version=prompt_version, status=status,
                      price_note=price_note if price_note is not None else
                                 f"in {get_settings().ai_price_in_per_mtok}"
                                 f"/out {get_settings().ai_price_out_per_mtok} per Mtok",
                      **kw))
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


def _window_start(db: Session, days: int):
    """v4.60 — the accounting window opens at (now − days) OR at the
    newest BUDGET_RESET marker, whichever is later. A reset is an
    explicit, audited human decision recorded as its own ledger row —
    the history is never deleted, the window just stops counting it."""
    since = utcnow() - timedelta(days=days)
    last_reset = (db.query(func.max(AICall.created_at))
                  .filter(AICall.status == "BUDGET_RESET").scalar())
    if last_reset is not None:
        from app.services.market_time import aware
        if aware(last_reset) > since:
            since = aware(last_reset)
    return since


def reset_budget(db: Session, actor: str) -> dict:
    """Explicit human reset of the budget ACCOUNTING WINDOW (v4.60,
    Shyam's ask: 'if AI cap limit then I can reset'). The cap itself
    does not change and no history is deleted — a BUDGET_RESET row is
    appended with its actor, and spend counting restarts from it. Iron
    Rule 3: an explicit decision, written down with who made it."""
    db.add(AICall(lane="budget", status="BUDGET_RESET",
                  error=f"budget window reset by {actor}"[:300]))
    db.commit()
    return budget_state(db)


def spend_since(db: Session, days: int = WINDOW_DAYS) -> dict:
    """What THIS platform has spent, by lane, since the accounting
    window opened (7 days back, or the newest human BUDGET_RESET).
    Counts successful calls only — a refused or failed call costs
    nothing."""
    since = _window_start(db, days)
    rows = (db.query(AICall.lane, func.count(AICall.id),
                     func.coalesce(func.sum(AICall.tokens_in), 0),
                     func.coalesce(func.sum(AICall.tokens_out), 0),
                     func.coalesce(func.sum(AICall.est_cost_usd), 0.0))
            .filter(AICall.created_at >= since, AICall.status == "OK")
            .group_by(AICall.lane).all())
    lanes = [{"lane": r[0], "calls": r[1], "tokens_in": int(r[2]),
              "tokens_out": int(r[3]), "usd": round(float(r[4]), 4)}
             for r in rows]
    return {"days": days, "lanes": sorted(lanes, key=lambda x: -x["usd"]),
            "usd": round(sum(x["usd"] for x in lanes), 4),
            "calls": sum(x["calls"] for x in lanes)}


def budget_state(db: Session) -> dict:
    """Read model for the page: spent, cap, what remains, and what happens
    when it runs out (which is never 'a trading feature stops')."""
    s = get_settings()
    spent = spend_since(db)
    cap = s.ai_weekly_budget_usd or 0.0
    since = _window_start(db, WINDOW_DAYS)
    blocked = (db.query(func.count(AICall.id))
               .filter(AICall.created_at >= since,
                       AICall.status == "BUDGET_STOPPED").scalar() or 0)
    failed = (db.query(func.count(AICall.id))
              .filter(AICall.created_at >= since,
                      AICall.status == "ERROR").scalar() or 0)
    return {**spent, "cap": cap, "capped": bool(cap),
            "remaining": round(cap - spent["usd"], 4) if cap else None,
            "pct": min(100, round(spent["usd"] / cap * 100)) if cap else None,
            "over": bool(cap and spent["usd"] >= cap),
            "blocked_calls": blocked, "failed_calls": failed,
            "model": s.ai_model, "configured": bool(s.ai_api_key),
            "note": "estimated from configured prices — the provider console "
                    "is the authority; failed and refused calls cost nothing"}


def _over_budget() -> tuple[bool, float, float]:
    s = get_settings()
    cap = s.ai_weekly_budget_usd or 0.0
    if not cap:
        return False, 0.0, 0.0
    db = SessionLocal()
    try:
        spent = spend_since(db)["usd"]
    finally:
        db.close()
    return spent >= cap, spent, cap


def call_messages(prompt: str, *, lane: str, symbol: str = "",
                  max_tokens: int = 800, prompt_version: str = "") -> str:
    """Make one metered model call. Raises on refusal or failure — every
    caller already isolates AI errors, so a dead key, a dead network and a
    spent budget all degrade the same honest way."""
    import httpx

    s = get_settings()
    model = s.ai_model
    if not s.ai_api_key:
        _record(lane, symbol, model, prompt_version, "NOT_CONFIGURED")
        raise RuntimeError("no API key configured")

    over, spent, cap = _over_budget()
    if over:
        _record(lane, symbol, model, prompt_version, "BUDGET_STOPPED",
                error=f"weekly cap reached: ${spent:.2f} of ${cap:.2f} "
                      f"in {WINDOW_DAYS} days")
        raise BudgetExceeded(
            f"AI weekly budget reached (${spent:.2f} / ${cap:.2f}) — no call "
            f"made. Deterministic output is unaffected.")

    t0 = time.time()
    try:
        resp = httpx.post(
            API_URL,
            headers={"x-api-key": s.ai_api_key, "anthropic-version": API_VERSION,
                     "content-type": "application/json"},
            json={"model": model, "max_tokens": max_tokens,
                  "messages": [{"role": "user", "content": prompt}]},
            timeout=45)
        ms = int((time.time() - t0) * 1000)
        resp.raise_for_status()
    except Exception as exc:
        code = getattr(getattr(exc, "response", None), "status_code", None)
        _record(lane, symbol, model, prompt_version, "ERROR",
                http_status=code, error=str(exc)[:300],
                duration_ms=int((time.time() - t0) * 1000))
        raise
    body = resp.json()
    u = body.get("usage") or {}
    tin = int(u.get("input_tokens") or 0)
    tout = int(u.get("output_tokens") or 0)
    _record(lane, symbol, model, prompt_version, "OK", http_status=200,
            tokens_in=tin, tokens_out=tout,
            cache_read=int(u.get("cache_read_input_tokens") or 0),
            duration_ms=ms, est_cost_usd=estimate_cost(tin, tout))
    return "".join(b.get("text", "") for b in body.get("content", []))


USER_KEY_NOTE = "user key - cost not estimated; provider console decides"   # fits price_note String(64)


def call_chat(*, provider: str, base_url: str, model: str, api_key: str, system: str,
              messages: list[dict], lane: str = "CHART_CHAT", symbol: str = "",
              max_tokens: int = 1200, prompt_version: str = "", timeout_s: float = 60) -> dict:
    """v5.238 — one metered call with a USER's own key to any provider in `ai_providers.PROVIDERS` (the AI chart
    window). Every attempt leaves an `ai_calls` row, as every call here does. Not counted against the platform's
    weekly budget (it is not the platform's money; the cost is left 0 and the row says so) — the user's own daily
    limit per model is enforced by the caller (services.ai_chart).

    NEVER stores or returns the provider's error BODY: some providers echo part of the key back in a 401 message.
    Only the HTTP status and the exception's class name are kept."""
    import httpx

    url, headers, payload = build_request(provider, base_url, model, api_key, system, messages,
                                                       max_tokens=max_tokens)
    tag = f"{provider}:{model}"[:64]
    t0 = time.time()
    try:
        resp = httpx.post(url, headers=headers, json=payload, timeout=timeout_s)
        ms = int((time.time() - t0) * 1000)
        if resp.status_code >= 400:
            _record(lane, symbol, tag, prompt_version, "ERROR", price_note=USER_KEY_NOTE,
                    http_status=resp.status_code, error=f"HTTP {resp.status_code}", duration_ms=ms)
            return {"ok": False, "error": f"the provider answered HTTP {resp.status_code}", "duration_ms": ms,
                    "http_status": resp.status_code}
        body = resp.json()
        why = stop_word(provider, body)            # v5.286: read WHY the provider stopped, never its error text
        try:
            text, tin, tout = parse_response(provider, body)
        except ValueError:
            if not why:
                raise
            # a model that thinks first can spend the whole answer limit before one word of text (5.286)
            _record(lane, symbol, tag, prompt_version, "ERROR", price_note=USER_KEY_NOTE, http_status=200,
                    error=why, duration_ms=ms)
            said = (f"the answer limit ({max_tokens} tokens) was used up before any text was written"
                    if why == CUT_BY_LIMIT else "the model declined to answer")
            return {"ok": False, "error": said, "duration_ms": ms, "stop": why}
    except Exception as exc:  # noqa: BLE001 — every failure is one honest row, never a crash
        ms = int((time.time() - t0) * 1000)
        _record(lane, symbol, tag, prompt_version, "ERROR", price_note=USER_KEY_NOTE,
                error=type(exc).__name__, duration_ms=ms)
        return {"ok": False, "error": f"the call failed ({type(exc).__name__})", "duration_ms": ms}
    _record(lane, symbol, tag, prompt_version, "OK", price_note=USER_KEY_NOTE, http_status=200,
            tokens_in=tin, tokens_out=tout, duration_ms=ms, est_cost_usd=0.0)
    return {"ok": True, "text": text, "tokens_in": tin, "tokens_out": tout, "duration_ms": ms,
            "cut": why == CUT_BY_LIMIT, "max_tokens": max_tokens}


# ===================================================================== v5.238 PROVIDERS
# "Any model" as one table. It lives IN the ledger on purpose: the one-door guard (tests/test_ai_ledger.py) allows
# provider addresses in this file only, so the table that names them sits beside the one function that calls them.
# `services/ai_providers.py` re-exports these names for the routes. Pure shaping and reading below; no network.
#   anthropic — POST {base}/v1/messages, header x-api-key
#   openai    — POST {base}/chat/completions, Authorization: Bearer (OpenAI, DeepSeek, Groq, OpenRouter, xAI,
#               Mistral and any "custom" OpenAI-compatible server)
#   gemini    — POST {base}/v1beta/models/{model}:generateContent, header x-goog-api-key
# A key travels in a HEADER, never in a URL (a URL lands in proxy logs).



# provider -> (wire format, base url, a model name to show as an example)
PROVIDERS: dict[str, tuple[str, str, str]] = {
    "anthropic": ("anthropic", "https://api.anthropic.com", "claude-sonnet-5-5"),
    "openai": ("openai", "https://api.openai.com/v1", "gpt-5"),
    "gemini": ("gemini", "https://generativelanguage.googleapis.com", "gemini-2.5-pro"),
    "deepseek": ("openai", "https://api.deepseek.com/v1", "deepseek-chat"),
    "xai": ("openai", "https://api.x.ai/v1", "grok-4"),
    "groq": ("openai", "https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
    "mistral": ("openai", "https://api.mistral.ai/v1", "mistral-large-latest"),
    "openrouter": ("openai", "https://openrouter.ai/api/v1", "anthropic/claude-sonnet-4"),
    "custom": ("openai", "", "your-model-name"),
}


def catalogue() -> list[dict]:
    return [{"provider": p, "format": f, "base_url": b or "(you give it — https only)", "example_model": m}
            for p, (f, b, m) in PROVIDERS.items()]


class BadBaseUrl(ValueError):
    pass


def check_custom_base_url(url: str, resolve=socket.getaddrinfo) -> str:
    """A "custom" provider's address must be https and a PUBLIC host: this server must not be talked into
    calling its own database, the Docker network or the cloud metadata address with a user's request."""
    u = urlparse((url or "").strip())
    if u.scheme != "https" or not u.hostname:
        raise BadBaseUrl("the address must start with https:// and name a host")
    try:
        infos = resolve(u.hostname, 443)
    except OSError as exc:
        raise BadBaseUrl(f"the host {u.hostname} does not resolve") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise BadBaseUrl(f"the host {u.hostname} is not a public address")
    return url.strip().rstrip("/")


def base_url_for(provider: str, custom: str = "") -> str:
    if provider not in PROVIDERS:
        raise ValueError(f"unknown provider {provider!r}")
    return (custom if provider == "custom" else PROVIDERS[provider][1]).rstrip("/")


def build_request(provider: str, base_url: str, model: str, api_key: str, system: str,
                  messages: list[dict], max_tokens: int = 1200) -> tuple[str, dict, dict]:
    """-> (url, headers, json body). messages: [{"role": "user"|"assistant", "content": str}]."""
    fmt = PROVIDERS[provider][0]
    if fmt == "anthropic":
        return (f"{base_url}/v1/messages",
                {"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                {"model": model, "max_tokens": max_tokens, "system": system, "messages": messages})
    if fmt == "gemini":
        contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                    for m in messages]
        return (f"{base_url}/v1beta/models/{model}:generateContent",
                {"x-goog-api-key": api_key, "content-type": "application/json"},
                {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                 "generationConfig": {"maxOutputTokens": max_tokens}})
    return (f"{base_url}/chat/completions",
            {"Authorization": f"Bearer {api_key}", "content-type": "application/json"},
            {"model": model, "max_tokens": max_tokens,
             "messages": [{"role": "system", "content": system}, *messages]})


CUT_BY_LIMIT, DECLINED = "CUT_BY_LIMIT", "DECLINED"


def stop_word(provider: str, body: dict) -> str:
    """v5.286 — why the provider stopped: CUT_BY_LIMIT, DECLINED or "" (an ordinary end, or not stated).
    Reads one enum field per format and nothing else of the body."""
    fmt = PROVIDERS[provider][0]
    try:
        if fmt == "anthropic":
            r = str(body.get("stop_reason") or "")
            return CUT_BY_LIMIT if r == "max_tokens" else DECLINED if r == "refusal" else ""
        if fmt == "gemini":
            r = str(((body.get("candidates") or [{}])[0] or {}).get("finishReason") or "")
            return CUT_BY_LIMIT if r == "MAX_TOKENS" else DECLINED if r in ("SAFETY", "PROHIBITED_CONTENT") else ""
        r = str(((body.get("choices") or [{}])[0] or {}).get("finish_reason") or "")
        return CUT_BY_LIMIT if r == "length" else DECLINED if r == "content_filter" else ""
    except (AttributeError, IndexError, TypeError):
        return ""


def parse_response(provider: str, body: dict) -> tuple[str, int, int]:
    """-> (text, tokens_in, tokens_out). Raises ValueError when the body holds no text."""
    fmt = PROVIDERS[provider][0]
    if fmt == "anthropic":
        text = "".join(b.get("text", "") for b in body.get("content") or [] if isinstance(b, dict))
        u = body.get("usage") or {}
        tin, tout = u.get("input_tokens"), u.get("output_tokens")
    elif fmt == "gemini":
        parts = ((body.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
        u = body.get("usageMetadata") or {}
        tin, tout = u.get("promptTokenCount"), u.get("candidatesTokenCount")
    else:
        choice = (body.get("choices") or [{}])[0]
        text = ((choice.get("message") or {}).get("content")) or ""
        u = body.get("usage") or {}
        tin, tout = u.get("prompt_tokens"), u.get("completion_tokens")
    if not text.strip():
        raise ValueError("the provider answered without text")
    return text, int(tin or 0), int(tout or 0)

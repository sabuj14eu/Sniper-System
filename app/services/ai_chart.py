"""🤖 AI CHART WINDOW (v5.238) — the server side of "Ask AI about this chart" in the SignalMesh Terminal.

Shyam, 2026-12-01: "I will not send picture — AI should read the chart from the terminal; if I write anything it
answers like you do; when I ask entry, SL, TP for gold it analyses and gives entry, so I do not need another place."
Agreed the same day with the bot window (docs/OPEN_ITEMS.md, 1 Dec 17:10 UTC):

  THE AI READS AND EXPLAINS. IT NEVER TRADES. Its answer is never a signal; nothing of v7, the brain, an executor,
  a lane, a gate, the desk or Telegram reads these tables; no button turns an answer into an order.

What one question does:
  1. The Terminal sends the chart as it stands — symbol, timeframe, visible range, the levels drawn — never a picture.
  2. THIS server builds the numbers from its own store (the same blind market context the research lane uses:
     closed candles, ATR, structure, validated bias, news, each with its FreshnessStatus) and stamps them.
  3. The model answers with the user's OWN key (services.ai_ledger.call_chat — metered, the key never leaves here).
  4. An entry / SL / TP is an "AI plan - not validated, not a signal". It is REFUSED when the candles, the bias or the
     news are not LIVE (Freshness Law: stale or UNKNOWN data never becomes a valid positive answer), checked for
     sane levels, stored with the stamps of its data, and scored later on stored CLOSED candles by fixed rules.
  5. The scored plans are the "teacher's" record: a paper population PER MODEL. It may PROPOSE a rule; only filled
     trades may justify one. n<20 is luck, ~100 to judge, never pooled across models, "CANNOT SEPARATE" is a result.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import AIChatTurn, AIModelKey, AIPlan, Candle
from app.models.user import utcnow
from app.services.market_time import TF_SECONDS, aware

PROMPT_VERSION = "chartchat-v2"      # 5.286: the report form and the review rules; v1 turns keep their own stamp
LABEL = "AI opinion - not a signal"
PLAN_LABEL = "AI plan - not validated, not a signal"
LEAVES_BOX = ("The chart data you ask about (candles, levels, bias, news) and your question are sent to the provider "
              "you chose, with your key. Nothing else leaves this server.")
MAX_QUESTION = 4000
# 5.282 — the Terminal's Evidence Report, sent as chart.terminal_evidence (Shyam, 15 Dec 2026: approved to build).
# A turn that carries it is its own population: it is stamped with its own prompt version, never pooled silently.
PROMPT_VERSION_TE = "chartchat-v2+te1"
TE_MAX_CHARS = 12000             # the Terminal's own cap; a longer text is cut and said to be cut
TE_MAX_AGE_MIN = 15              # one 15m bar: an older report is STALE and the model is told so
TE_SKEW_MIN = 2                  # a stamp this far ahead of our clock is still "now"; further ahead is UNKNOWN
TE_AS_SENT = ("source", "direction", "confidence")   # optional keys, handed on only when the Terminal sent them
MEMORY_TURNS = 8                 # earlier turns of the same thread sent back as the chat's memory
BARS = {"15m": 64, "1h": 48, "4h": 30, "1d": 20}
CHAT_TFS = ("5m", "15m", "1h", "4h", "1d")

# Scoring rules (fixed; changing one is a NEW rule version, never an edit): stored CLOSED 15m bars after the plan.
SCORE_RULE = "ai-plan-score-v1"
SCORE_TF = "15m"
FILL_BARS = 48                   # 12 h to be filled (a STALE PLAN is not ready after 12 h — Freshness Law)
HOLD_BARS = 96                   # 24 h after the fill, then EXPIRED
MAX_ENTRY_ATR = 3.0              # an entry further than this from the last close is not a plan for this chart
LUCK_BELOW, JUDGE_FROM = 20, 100
# 5.286 — the provider's answer limit. 1,200 was used up by a model that thinks first before it wrote one word, and
# the v2 report form does not fit in it either. It is a cap on the USER's own key, not a target.
ANSWER_LIMIT = 8000
KEY_TEST_LIMIT = 1024            # "Say OK." — room for a model that thinks before it answers
ASK_TIMEOUT_S = 120
MATH_RULE = "ai-plan-math-v1"
MATH_SOURCE = ("computed by the platform from the plan's own levels and its stored CLOSED candles; "
               "no model wrote these numbers")
FINAL = ("TP1", "SL", "NO_FILL", "EXPIRED", "DATA_HOLE")

SYSTEM = """You are the chart analyst inside the SignalMesh Terminal. A trader is looking at a live chart and talks to \
you as he would to a senior trader sitting beside him. Answer in the language he writes in, plainly and directly.

RULES YOU MUST KEEP
1. You are given DATA with its source, time and freshness. Use ONLY those numbers. Never invent a price, a level or \
a news event. If something is STALE or UNKNOWN, say so in plain words — STALE is not neutral and missing news is not \
calm news.
2. You never trade and nothing you write is executed. Your answer is an opinion that the trader reads.
3. When he asks for an entry, stop loss or take profit (a trade plan):
   - If PLAN_ALLOWED is "yes": give side, entry, stop loss, take profit 1 (and 2 if useful), why, and what would \
prove you wrong. The stop must be beyond a real level from the DATA; the entry must be near the current price.
   - If PLAN_ALLOWED is "no": do NOT give levels. Explain which data is stale or unknown and that no plan can be \
made on it now.
4. The LAST line of EVERY answer is exactly one of:
   PLAN: {"side": "BUY" or "SELL", "entry": number, "sl": number, "tp1": number, "tp2": number or null}
   PLAN: NONE
   Write the PLAN line with levels only when you gave a trade plan in the answer.

HOW TO REPORT (the trader was misled before by answers that sounded more certain than the data; these rules exist \
so that he can see what is solid and what is not)
5. When you analyse the chart or give a plan, write these parts in this order, each under its own short heading, \
and write "none" where a part is empty. A short follow-up that is not an analysis may be answered briefly.
   CONFIRMED - what the fresh DATA shows.
   CONFLICTING - everything that speaks against your view. Any timeframe whose structure points the other way \
belongs here.
   UNKNOWN OR STALE - everything marked STALE, UNKNOWN, DISAGREE, DISPUTED, NOT AVAILABLE, NO SOURCE or older than \
its stated limit. Nothing in this part may be used as support.
   PLAN - side, entry, stop, targets (only when rule 3 allows it), and the reason for the stop.
   THE MATH - risk = |entry - stop|; reward = |target - entry| for each target; R:R = reward / risk. Write the \
numbers. Also the distance from the last closed bar's close to your entry.
   WRONG IF - the price or the event that invalidates the idea.
   WHAT THIS IS - one line: an AI opinion on the data above, not a validated strategy signal.
6. Timeframes. Give each timeframe's structure on its own, with the time of its latest change when the DATA has \
it. If one timeframe disagrees, or the DATA says CONFLICT, say that they disagree and name which. Never write that \
all timeframes are aligned unless every one of them is.
7. Zones and levels. Name a gap (FVG) or an order block with BOTH edges: top is the higher price, bottom the \
lower. The first target of a SELL is the first level price meets on the way DOWN; of a BUY, on the way UP. For the \
stop, say which zone it is beyond. If it sits INSIDE a zone of a higher timeframe, say so in those words. The stop \
you would execute with and the level that would invalidate the structure can be two different prices: name both.
8. The current price. The DATA holds CLOSED candles; give the time of the last closed bar you used. A live quote \
counts only with its own time; without one its time is UNKNOWN and you say so. If price has already traded through \
your entry, say that the entry is already touched.
9. Macro and volume. A macro reading (dollar index, yields, VIX) that is stale, or whose witnesses disagree, \
confirms nothing: it goes under UNKNOWN OR STALE. With a volume number, name the candle (its time) it belongs to, \
and never set two different candles side by side as if they were one moment. MT5 volume is TICK volume, a count of \
price changes, not traded volume.
10. Other plans in the DATA (strategy studies, lane or session plans, hypothetical plans in the Terminal report) \
are separate studies, each with its own rules and its own record. Report them one by one. Several of them pointing \
the same way are NOT several confirmations of one trade, and your own plan is not one of them: it has no \
validation record.
11. If you gave a plan earlier in this conversation, check it against the new DATA before anything else: has the \
entry been touched, has structure changed since (a new CHoCH or BOS, with its time), is the plan still valid? Say \
which. Never repeat an old plan as if nothing had changed.
Rule 4 still holds: the PLAN line is the last line."""


# --------------------------------------------------------------------- models (keys)
def model_view(m: AIModelKey, calls_today: int = 0) -> dict:
    """What a page may show about a stored model: NEVER the key, not even part of it (audit RC-10)."""
    return {"id": m.id, "provider": m.provider, "model": m.model, "label": m.label or m.model,
            "base_url": m.base_url if m.provider == "custom" else "", "enabled": bool(m.enabled),
            "key_stored": bool(m.key_enc), "daily_limit": m.daily_limit, "calls_today": calls_today,
            "added": m.created_at.isoformat() if m.created_at else None,
            "last_used": m.last_used_at.isoformat() if m.last_used_at else None, "last_test": m.last_test}


def _day_start(now: datetime) -> datetime:
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def calls_today(db: Session, model_key_id: int, now: datetime | None = None) -> int:
    now = now or utcnow()
    return (db.query(AIChatTurn).filter(AIChatTurn.model_key_id == model_key_id,
                                        AIChatTurn.created_at >= _day_start(now),
                                        AIChatTurn.status.in_(("OK", "ERROR"))).count())


def user_models(db: Session, user_id: int) -> list[AIModelKey]:
    return (db.query(AIModelKey).filter(AIModelKey.user_id == user_id, AIModelKey.deleted_at.is_(None))
            .order_by(AIModelKey.id).all())


# --------------------------------------------------------------------- context
def _iso(dt) -> str | None:
    return aware(dt).isoformat() if dt else None


def candles_block(db: Session, symbol: str, tf: str, n: int, now: datetime | None = None) -> dict:
    """The last n CLOSED stored bars of (symbol, tf), oldest first, with the newest bar's time and age."""
    now = now or datetime.now(timezone.utc)
    step = TF_SECONDS.get(tf, 900)
    rows = (db.query(Candle.ts, Candle.open, Candle.high, Candle.low, Candle.close)
            .filter(Candle.symbol == symbol, Candle.tf == tf).order_by(Candle.ts.desc()).limit(n + 2).all())
    closed = [r for r in rows if aware(r[0]) + timedelta(seconds=step) <= now][:n]
    closed.reverse()
    if not closed:
        return {"tf": tf, "source": "platform candles (stored, closed only)", "state": "UNKNOWN", "bars": [],
                "last_closed_bar": None, "age_min": None}
    last = aware(closed[-1][0])
    age = round((now - (last + timedelta(seconds=step))).total_seconds() / 60, 1)
    return {"tf": tf, "source": "platform candles (stored, closed only)", "last_closed_bar": last.isoformat(),
            "age_min": age,
            "columns": "time_utc,open,high,low,close",
            "bars": [f"{aware(t).strftime('%m-%d %H:%M')},{o:g},{h:g},{l:g},{c:g}" for t, o, h, l, c in closed]}


def read_terminal_evidence(chart: dict | None, now: datetime | None = None) -> dict | None:
    """The Terminal's Evidence Report as it arrived, or None when the request carries no such key (the answer is
    then byte for byte what it was). Nothing is invented: a missing or unreadable field is said, never filled.
    `read` stays False here; only a model call that returned OK sets it."""
    if not isinstance(chart, dict) or "terminal_evidence" not in chart:
        return None
    now = now or datetime.now(timezone.utc)
    raw = chart.get("terminal_evidence")
    out = {"read": False, "chars": 0, "sent_chars": 0, "truncated": False, "method_version": "", "as_of": "",
           "age_min": None, "state": "UNKNOWN", "why": "", "source": "the SignalMesh Terminal (its Evidence Report)",
           "as_sent": {}, "text": ""}
    if not isinstance(raw, dict):
        out["why"] = "terminal_evidence is not an object: not read"
        return out
    text = raw.get("text")
    if not isinstance(text, str) or not text.strip():
        out["why"] = "terminal_evidence carries no text: not read"
        return out
    out["sent_chars"] = len(text)
    out["text"] = text[:TE_MAX_CHARS]
    out["chars"] = len(out["text"])
    out["truncated"] = len(text) > TE_MAX_CHARS
    out["method_version"] = str(raw.get("method_version") or "")[:40]
    out["as_of"] = str(raw.get("as_of") or "")[:40]
    try:
        stamp = datetime.fromisoformat(out["as_of"].replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            raise ValueError("no zone")
        age = (now - stamp).total_seconds() / 60.0
        if age < -TE_SKEW_MIN:
            out["why"] = "its as_of is ahead of the platform's clock: age UNKNOWN"
        else:
            out["age_min"] = max(0, int(age))
            out["state"] = "LIVE" if age <= TE_MAX_AGE_MIN else "STALE"
            if out["state"] == "STALE":
                out["why"] = f"the report is {out['age_min']} min old (limit {TE_MAX_AGE_MIN})"
    except (TypeError, ValueError):
        out["why"] = "its as_of is missing or not a UTC ISO time: age UNKNOWN"
    for k in TE_AS_SENT:                           # handed on only when sent; never derived from the text
        v = raw.get(k)
        if isinstance(v, str) and v.strip():
            out["as_sent"][k] = v.strip()[:80]
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            out["as_sent"][k] = v
    return out


def te_view(te: dict | None) -> dict | None:
    """What the answer says about the report: never the text itself, and `read` only when the model got it."""
    if not te:
        return None
    return {k: te.get(k) for k in ("read", "chars", "sent_chars", "truncated", "method_version", "as_of", "age_min",
                                   "state", "why")}


def terminal_evidence_text(te: dict) -> str:
    time_line = (f"age {te['age_min']} min, {te['state']}" if te["age_min"] is not None else "age UNKNOWN")
    lines = [f"TERMINAL EVIDENCE REPORT (source: {te['source']}, method {te['method_version'] or 'not named'}; "
             f"as of {te['as_of'] or 'not stated'}, {time_line}; {te['chars']} characters"
             + (f", cut from {te['sent_chars']}" if te["truncated"] else "") + ").",
             "This is the Terminal's own display read of the chart: what the trader sees on his screen. It is NOT a "
             "signal and NOT a SignalMesh decision. Its state words (CONFIRMED, POTENTIAL, MEASURED, AS SENT, "
             "HYPOTHETICAL, STALE, UNKNOWN, NOT AVAILABLE, NO SOURCE) are the Terminal's own; UNKNOWN, STALE, NOT "
             "AVAILABLE and NO SOURCE are not a direction. It does not change PLAN_ALLOWED."]
    if te["state"] != "LIVE":
        lines.append(f"Its time is {te['state']} ({te['why']}): say so, and do not lean on it as the current chart.")
    if te["as_sent"]:
        lines.append("As sent by the Terminal beside the text, not checked by SignalMesh: "
                     + json.dumps(te["as_sent"], default=str))
    lines += ["<<<TERMINAL REPORT", te["text"], "TERMINAL REPORT>>>"]
    return "\n".join(lines)


def build_chart_context(db: Session, symbol: str, tf: str, chart: dict | None = None) -> dict:
    """Everything one question sends, each part with source -> time -> freshness. Uses the research lane's BLIND
    projection (no bot decision, no council, no grade), so a plan here is the model's own, never an echo."""
    from app.services.ai_analyst import build_context

    now = datetime.now(timezone.utc)
    try:
        market = build_context(db, symbol)
        market_err = ""
    except Exception as exc:  # noqa: BLE001 — a symbol the snapshot cannot build is UNKNOWN, never a crash
        market, market_err = {}, f"{type(exc).__name__}"
    tfs = [tf] + [t for t in ("1h", "4h") if t != tf and TF_SECONDS.get(t, 0) > TF_SECONDS.get(tf, 0)]
    candles = {t: candles_block(db, symbol, t, BARS.get(t, 64), now) for t in tfs}
    fresh = (market.get("freshness") or {})
    state = {k: (fresh.get(k) or {}).get("state", "UNKNOWN") for k in ("candles", "bias", "news")}
    not_live = [f"{k} {v}" for k, v in state.items() if v != "LIVE"]
    if market_err:
        not_live.append(f"market context could not be built ({market_err})")
    if not candles[tf]["bars"]:
        not_live.append(f"no closed {tf} candles stored")
    chart = chart or {}
    drawn = [{"name": str(x.get("name", ""))[:40], "price": float(x["price"])}
             for x in (chart.get("levels") or [])[:40]
             if isinstance(x, dict) and isinstance(x.get("price"), (int, float))]
    te = read_terminal_evidence(chart, now)
    ctx = {
        "as_of": now.isoformat(), "symbol": symbol, "tf": tf,
        "plan_allowed": not not_live,
        "plan_refused_because": not_live,
        "market": market,
        "candles": candles,
        "terminal_view": {"source": "the Terminal's screen (what the trader sees)",
                          "visible_from": str(chart.get("visible_from", ""))[:40],
                          "visible_to": str(chart.get("visible_to", ""))[:40],
                          "levels_drawn": drawn},
        "stamps": {"as_of": now.isoformat(),
                   "last_closed_bar": {t: c.get("last_closed_bar") for t, c in candles.items()},
                   "candles": fresh.get("candles"), "bias": fresh.get("bias"), "news": fresh.get("news"),
                   "validated_bias": market.get("validated_bias"), "news_risk": market.get("news_risk"),
                   "snapshot_fingerprint": market.get("snapshot_fingerprint")},
    }
    if te is not None:                             # a NEW key, present only when the Terminal sent the report
        ctx["terminal_evidence"] = te
        if te["text"]:
            ctx["stamps"]["terminal_evidence"] = {k: te[k] for k in ("method_version", "as_of", "state", "chars")}
    return ctx


def context_text(ctx: dict) -> str:
    m = ctx["market"]
    lines = [f"DATA for {ctx['symbol']} ({ctx['tf']} chart) as of {ctx['as_of']} UTC",
             f"PLAN_ALLOWED: {'yes' if ctx['plan_allowed'] else 'no'}"
             + ("" if ctx["plan_allowed"] else f" — because: {'; '.join(ctx['plan_refused_because'])}"),
             "MARKET (source: SignalMesh decision snapshot, blind research view; no bot decision):",
             json.dumps({k: m.get(k) for k in ("session", "last_close", "atr", "structure", "vwap_dist_atr",
                                                "session_change_pct", "validated_bias", "tradeability",
                                                "allowed_levels", "news_risk", "events_next_12h", "freshness")},
                        default=str)]
    for t, c in ctx["candles"].items():
        lines.append(f"CANDLES {t} (source: {c['source']}; last closed bar {c.get('last_closed_bar')} UTC, "
                     f"age {c.get('age_min')} min) {c.get('columns', '')}:")
        lines.extend(c["bars"] or ["(none stored — UNKNOWN)"])
    tv = ctx["terminal_view"]
    lines.append(f"TERMINAL SCREEN: visible {tv['visible_from']} .. {tv['visible_to']}; levels drawn: "
                 + (json.dumps(tv["levels_drawn"]) if tv["levels_drawn"] else "none"))
    te = ctx.get("terminal_evidence")
    if te and te["text"]:
        lines.append(terminal_evidence_text(te))
    return "\n".join(lines)


# --------------------------------------------------------------------- the plan
_PLAN_RE = re.compile(r"^\s*PLAN:\s*(.+?)\s*$", re.M)


def split_plan(text: str) -> tuple[str, dict | None, bool]:
    """-> (answer without the PLAN line, plan dict or None, plan line present). The LAST PLAN line counts."""
    found = list(_PLAN_RE.finditer(text or ""))
    if not found:
        return (text or "").strip(), None, False
    last = found[-1]
    body = (text[:last.start()] + text[last.end():]).strip()
    raw = last.group(1).strip().strip("`")
    if raw.upper().startswith("NONE"):
        return body, None, True
    try:
        plan = json.loads(raw)
        return body, plan if isinstance(plan, dict) else None, True
    except ValueError:
        return body, {"_unreadable": raw[:120]}, True


def _num(v):
    try:
        f = float(v)
        return f if f == f and f not in (float("inf"), float("-inf")) else None
    except (TypeError, ValueError):
        return None


def check_plan(plan: dict, ctx: dict) -> tuple[str, str, dict]:
    """-> (verdict, reason, clean levels). REFUSED_STALE before anything else: stale data never becomes a plan."""
    side = str(plan.get("side", "")).upper()
    lv = {"side": side, "entry": _num(plan.get("entry")), "sl": _num(plan.get("sl")),
          "tp1": _num(plan.get("tp1")), "tp2": _num(plan.get("tp2"))}
    if not ctx["plan_allowed"]:
        return "REFUSED_STALE", ("data not LIVE: " + "; ".join(ctx["plan_refused_because"]))[:200], lv
    if "_unreadable" in plan:
        return "INVALID", "the PLAN line could not be read", lv
    e, sl, t1, t2 = lv["entry"], lv["sl"], lv["tp1"], lv["tp2"]
    if side not in ("BUY", "SELL") or None in (e, sl, t1):
        return "INVALID", "side, entry, sl and tp1 are required", lv
    long = side == "BUY"
    if not ((sl < e < t1) if long else (sl > e > t1)):
        return "INVALID", "levels on the wrong side of the entry", lv
    if t2 is not None and not ((t2 >= t1) if long else (t2 <= t1)):
        return "INVALID", "tp2 is not beyond tp1", lv
    last, atr = _num(ctx["market"].get("last_close")), _num(ctx["market"].get("atr"))
    if last is None or not atr:
        return "INVALID", "no last close / ATR to check the entry against", lv
    if abs(e - last) > MAX_ENTRY_ATR * atr:
        return "INVALID", f"entry {abs(e - last) / atr:.1f} ATR from the last close (limit {MAX_ENTRY_ATR:g})", lv
    return "ACCEPTED", "", lv


# --------------------------------------------------------------------- the math (5.286): arithmetic, no model
def _r(v, nd: int = 4):
    return None if v is None else round(v, nd)


def plan_math(p: AIPlan, market: dict | None, now_bar: dict | None = None, bars_since: int | None = None,
              now: datetime | None = None) -> dict:
    """What can be said about a plan by arithmetic alone. `market` = the snapshot stored with the question (last
    close and ATR AT BIRTH); `now_bar` = the newest stored CLOSED bar {t, c}. Anything that cannot be computed is
    None with its reason, never a guessed number."""
    now = now or datetime.now(timezone.utc)
    e, sl, t1, t2 = p.entry, p.sl, p.tp1, p.tp2
    out: dict = {"rule": MATH_RULE, "source": MATH_SOURCE}
    risk = abs(e - sl) if None not in (e, sl) else None
    ok = bool(risk) and t1 is not None and p.side in ("BUY", "SELL") and (
        (sl < e < t1) if p.side == "BUY" else (sl > e > t1))
    out["levels_in_order"] = ok
    if not ok:
        out["why"] = "side, entry, stop and target 1 are not a readable plan: nothing is computed on them"
        return out
    out.update(risk=_r(risk), reward_tp1=_r(abs(t1 - e)), rr_tp1=_r(abs(t1 - e) / risk, 2),
               reward_tp2=_r(abs(t2 - e)) if t2 is not None else None,
               rr_tp2=_r(abs(t2 - e) / risk, 2) if t2 is not None else None,
               targets_in_order=(None if t2 is None else (t2 >= t1) if p.side == "BUY" else (t2 <= t1)),
               first_target=f"on the way {'up' if p.side == 'BUY' else 'down'} from the entry, price meets tp1 "
                            f"({t1:g}) first" + ("" if t2 is None else f", then tp2 ({t2:g})"
                                                 if ((t2 >= t1) if p.side == "BUY" else (t2 <= t1))
                                                 else f"; tp2 ({t2:g}) is NOT beyond tp1"))
    last = _num((market or {}).get("last_close"))
    atr = _num((market or {}).get("atr"))
    birth = {"last_close": last, "atr": atr,
             "last_closed_bar": ((p.stamps or {}).get("last_closed_bar") or {}).get(p.tf) if p.tf else None}
    if last is None or not atr:
        birth["why"] = "the last close / ATR stored with the question is missing: distances in ATR are UNKNOWN"
    else:
        birth.update(entry_dist=_r(abs(e - last)), entry_dist_atr=_r(abs(e - last) / atr, 2),
                     risk_atr=_r(risk / atr, 2),
                     entry_side=("above" if e > last else "below" if e < last else "at") + " the last close")
    out["at_birth"] = birth
    if p.verdict != "ACCEPTED":
        out["status"] = f"NOT SCORED — {p.verdict}: {p.verdict_reason}".rstrip(": ")
        return out
    age_min = round((now - aware(p.created_at)).total_seconds() / 60, 1) if p.created_at else None
    touched = (f"YES — a closed {SCORE_TF} bar traded through the entry at {_iso(p.entered_at)}" if p.entered_at else
               "NO — never inside the fill window" if p.outcome == "NO_FILL" else
               "UNKNOWN — a hole in the stored candles" if p.outcome == "DATA_HOLE" else
               f"NO — not in the {bars_since} closed {SCORE_TF} bar(s) since the plan" if bars_since is not None else
               "UNKNOWN — the bars since the plan were not read")
    out["status"] = {
        "WAITING": f"WAITING — entry not touched yet; after {FILL_BARS} closed bars (12 h) it is NO_FILL",
        "OPEN": f"ENTERED — neither stop nor target 1 yet; {HOLD_BARS} bars (24 h) after the fill it is EXPIRED",
        "TP1": "FINISHED — target 1 was reached", "SL": "FINISHED — the stop was reached",
        "NO_FILL": "FINISHED — the entry was never touched in 12 h: the plan is over",
        "EXPIRED": "FINISHED — entered, then 24 h without stop or target 1: the plan is over",
        "DATA_HOLE": "NOT SCORED — a hole in the stored candles; no result is claimed",
    }.get(p.outcome, p.outcome)
    out["entry_touched"] = touched
    out["plan_age_min"] = age_min
    if p.outcome in ("WAITING", "OPEN"):
        nw: dict = {"bars_closed_since_plan": bars_since,
                    "live_quote": "UNKNOWN — the platform holds closed candles only; a quote on the screen is the "
                                  "Terminal's, with its own time"}
        if now_bar:
            c = now_bar["c"]
            nw.update(last_closed_bar=datetime.fromtimestamp(now_bar["t"], timezone.utc).isoformat(), last_close=c,
                      entry_dist=_r(abs(e - c)),
                      entry_dist_atr=_r(abs(e - c) / atr, 2) if atr else None,
                      atr_used="the ATR stored at birth" if atr else None,
                      entry_side=("above" if e > c else "below" if e < c else "at") + " the last close")
        else:
            nw["why"] = f"no closed {SCORE_TF} bar is stored for this symbol: the distance now is UNKNOWN"
        out["now"] = nw
        if p.outcome == "WAITING" and bars_since:
            out["reassess"] = (f"{bars_since} bar(s) have closed since this plan was written. Its reasons were true "
                               "for the data of its own time; ask again before acting on it.")
    return out


def plan_maths(db: Session, plans: list[AIPlan]) -> dict[int, dict]:
    """plan id -> plan_math, for a handful of plans: one query for their questions' stored context, and for the
    unfinished ones one newest-bar query per symbol and one count per plan."""
    plans = [p for p in plans if p is not None]
    if not plans:
        return {}
    now = datetime.now(timezone.utc)
    step = TF_SECONDS[SCORE_TF]
    ids = sorted({p.turn_id for p in plans if p.turn_id})
    market = {tid: (ctx or {}).get("market") if isinstance(ctx, dict) else None
              for tid, ctx in (db.query(AIChatTurn.id, AIChatTurn.context).filter(AIChatTurn.id.in_(ids)) if ids else [])}
    live = [p for p in plans if p.verdict == "ACCEPTED" and p.outcome in ("WAITING", "OPEN")]
    newest: dict[str, dict | None] = {}
    for sym in {p.symbol for p in live}:
        rows = (db.query(Candle.ts, Candle.close).filter(Candle.symbol == sym, Candle.tf == SCORE_TF)
                .order_by(Candle.ts.desc()).limit(3).all())
        closed = [(ts, c) for ts, c in rows if aware(ts) + timedelta(seconds=step) <= now]
        newest[sym] = {"t": int(aware(closed[0][0]).timestamp()), "c": closed[0][1]} if closed else None
    out = {}
    for p in plans:
        since = None
        if p in live:
            since = (db.query(Candle.id).filter(Candle.symbol == p.symbol, Candle.tf == SCORE_TF,
                                                Candle.ts >= aware(p.created_at) - timedelta(seconds=1),
                                                Candle.ts <= now - timedelta(seconds=step)).count())
        out[p.id] = plan_math(p, market.get(p.turn_id), newest.get(p.symbol), since, now)
    return out


# --------------------------------------------------------------------- ask
def history_messages(db: Session, user_id: int, thread_id: str) -> list[dict]:
    turns = (db.query(AIChatTurn).filter(AIChatTurn.user_id == user_id, AIChatTurn.thread_id == thread_id,
                                         AIChatTurn.status == "OK")
             .order_by(AIChatTurn.id.desc()).limit(MEMORY_TURNS).all())
    out: list[dict] = []
    for t in reversed(turns):
        out += [{"role": "user", "content": f"[{t.symbol} {t.tf}] {t.question}"},
                {"role": "assistant", "content": t.answer}]
    return out


def turn_view(t: AIChatTurn, plan: AIPlan | None = None, math: dict | None = None) -> dict:
    return {"id": t.id, "created_at": _iso(t.created_at), "thread_id": t.thread_id, "provider": t.provider,
            "model": t.model, "symbol": t.symbol, "tf": t.tf, "question": t.question, "answer": t.answer,
            "status": t.status, "error": t.error, "label": LABEL,
            "data_as_of": (t.context or {}).get("as_of"),
            "plan_allowed": (t.context or {}).get("plan_allowed"),
            "plan_refused_because": (t.context or {}).get("plan_refused_because") or [],
            "plan": plan_view(plan, math) if plan else None,
            "prompt_version": t.prompt_version,
            **({"answer_cut": (t.context or {})["answer_cut"]} if (t.context or {}).get("answer_cut") else {}),
            **({"terminal_evidence": te_view((t.context or {}).get("terminal_evidence"))}
               if (t.context or {}).get("terminal_evidence") else {})}


def plan_view(p: AIPlan, math: dict | None = None) -> dict:
    return {**({"math": math} if math is not None else {}), "id": p.id, "label": PLAN_LABEL, "created_at": _iso(p.created_at), "provider": p.provider,
            "model": p.model, "symbol": p.symbol, "tf": p.tf, "side": p.side, "entry": p.entry, "sl": p.sl,
            "tp1": p.tp1, "tp2": p.tp2, "verdict": p.verdict, "verdict_reason": p.verdict_reason,
            "bias_at_plan": p.bias_at_plan, "outcome": p.outcome, "r": p.r, "entered_at": _iso(p.entered_at),
            "finished_at": _iso(p.finished_at), "stamps": p.stamps, "score_rule": SCORE_RULE}


def ask(db: Session, user, model_key: AIModelKey, question: str, symbol: str, tf: str, thread_id: str,
        chart: dict | None = None, call_fn=None) -> dict:
    from app.security import decrypt_secret
    from app.services import ai_ledger, ai_providers

    call_fn = call_fn or ai_ledger.call_chat
    now = utcnow()
    base = dict(user_id=user.id, thread_id=thread_id, model_key_id=model_key.id, provider=model_key.provider,
                model=model_key.model, symbol=symbol, tf=tf, question=question, prompt_version=PROMPT_VERSION)
    def not_called(view: dict) -> dict:            # the report came but no model was asked: say it was NOT read
        te0 = read_terminal_evidence(chart, now)
        if te0 is not None:
            te0["why"] = "the model was not called on this turn, so the report was not read"
            view["terminal_evidence"] = te_view(te0)
        return view

    if not model_key.enabled or not model_key.key_enc:
        t = AIChatTurn(**base, status="DISABLED", error="this model is switched off or has no key")
        db.add(t)
        db.commit()
        return not_called(turn_view(t))
    if calls_today(db, model_key.id, now) >= model_key.daily_limit:
        t = AIChatTurn(**base, status="LIMIT", error=f"daily limit {model_key.daily_limit} calls reached (UTC day)")
        db.add(t)
        db.commit()
        return not_called(turn_view(t))
    ctx = build_chart_context(db, symbol, tf, chart)
    te = ctx.get("terminal_evidence")
    version = PROMPT_VERSION_TE if te and te["text"] else PROMPT_VERSION
    base["prompt_version"] = version
    messages = history_messages(db, user.id, thread_id)
    messages.append({"role": "user", "content": f"{context_text(ctx)}\n\nQUESTION: {question}"})
    res = call_fn(provider=model_key.provider,
                  base_url=ai_providers.base_url_for(model_key.provider, model_key.base_url),
                  model=model_key.model, api_key=decrypt_secret(model_key.key_enc), system=SYSTEM,
                  messages=messages, symbol=symbol, prompt_version=version,
                  max_tokens=ANSWER_LIMIT, timeout_s=ASK_TIMEOUT_S)
    stored_ctx = {k: ctx[k] for k in ("as_of", "symbol", "tf", "plan_allowed", "plan_refused_because", "market",
                                      "candles", "terminal_view", "stamps")}
    if te is not None:
        # the report is kept as it arrived, with its stamps (provenance); `read` is true only when the text was
        # in a call that the provider answered
        te["read"] = bool(te["text"]) and bool(res.get("ok"))
        if te["text"] and not te["read"]:
            te["why"] = "the provider did not answer, so the report was not read"
        stored_ctx["terminal_evidence"] = te
    model_key.last_used_at = now
    if not res.get("ok"):
        t = AIChatTurn(**base, context=stored_ctx, status="ERROR", error=str(res.get("error", ""))[:200],
                       duration_ms=res.get("duration_ms"))
        db.add(t)
        db.commit()
        return turn_view(t)
    if res.get("cut"):                             # 5.286: the text stops where the limit fell, and the turn says so
        stored_ctx["answer_cut"] = f"the answer was cut by the answer limit ({ANSWER_LIMIT} tokens); it is not complete"
    answer, plan, _ = split_plan(res["text"])
    t = AIChatTurn(**base, context=stored_ctx, answer=answer, status="OK", duration_ms=res.get("duration_ms"))
    db.add(t)
    db.flush()
    p = None
    if plan is not None:
        verdict, reason, lv = check_plan(plan, ctx)
        p = AIPlan(turn_id=t.id, user_id=user.id, model_key_id=model_key.id, provider=model_key.provider,
                   model=model_key.model, symbol=symbol, tf=tf, side=lv["side"][:8] or "?", entry=lv["entry"],
                   sl=lv["sl"], tp1=lv["tp1"], tp2=lv["tp2"], verdict=verdict, verdict_reason=reason,
                   bias_at_plan=str(ctx["market"].get("validated_bias") or "")[:24], stamps=ctx["stamps"],
                   outcome="WAITING" if verdict == "ACCEPTED" else "NOT SCORED")
        db.add(p)
    db.commit()
    return turn_view(t, p, plan_maths(db, [p]).get(p.id) if p is not None else None)


# --------------------------------------------------------------------- scoring
def score_plan(p: dict, bars: list[dict], step: int = 900) -> dict:
    """p: side, entry, sl, tp1, t (epoch of the plan). bars: stored CLOSED SCORE_TF bars after it, ascending
    [{t, h, l, c}]. Entry = the first bar that trades through the entry within FILL_BARS; then SL before TP1 when
    one bar touches both (and on the fill bar only the stop is read); HOLD_BARS after the fill = EXPIRED.
    A hole in the stored series = DATA_HOLE, never a result (Freshness Law)."""
    from app.services.terminal_v18 import _gap_ok

    long = p["side"] == "BUY"
    e, sl, t1 = p["entry"], p["sl"], p["tp1"]
    prev, n, filled_at, held = p["t"], 0, None, 0
    for b in bars:
        if b["t"] <= p["t"]:
            continue
        if not _gap_ok(prev, b["t"], step):
            return {"outcome": "DATA_HOLE", "r": None, "entered_t": filled_at, "finished_t": b["t"]}
        prev = b["t"]
        n += 1
        fill_bar = False
        if filled_at is None:
            if n > FILL_BARS:
                return {"outcome": "NO_FILL", "r": None, "entered_t": None, "finished_t": b["t"]}
            if b["l"] <= e <= b["h"]:
                filled_at, fill_bar = b["t"], True
            else:
                continue
        held += 1
        if (b["l"] <= sl) if long else (b["h"] >= sl):
            return {"outcome": "SL", "r": -1.0, "entered_t": filled_at, "finished_t": b["t"]}
        if not fill_bar and ((b["h"] >= t1) if long else (b["l"] <= t1)):
            return {"outcome": "TP1", "r": round(abs(t1 - e) / abs(e - sl), 3), "entered_t": filled_at,
                    "finished_t": b["t"]}
        if held >= HOLD_BARS:
            return {"outcome": "EXPIRED", "r": None, "entered_t": filled_at, "finished_t": b["t"]}
    return {"outcome": "OPEN" if filled_at else "WAITING", "r": None, "entered_t": filled_at, "finished_t": None}


def score_open_plans(db: Session, user_id: int | None = None, limit: int = 200) -> int:
    """Fill the outcome of ACCEPTED plans not yet finished. Run when the scorecard is read (cheap: only unfinished
    plans, one candle query per symbol) — NOT in the sweeper, whose memory is still under watch (Y3)."""
    q = db.query(AIPlan).filter(AIPlan.verdict == "ACCEPTED", AIPlan.outcome.in_(("WAITING", "OPEN")))
    if user_id is not None:
        q = q.filter(AIPlan.user_id == user_id)
    plans = q.order_by(AIPlan.id).limit(limit).all()
    if not plans:
        return 0
    step = TF_SECONDS[SCORE_TF]
    now = datetime.now(timezone.utc)
    series: dict[str, list[dict]] = {}
    for sym in {p.symbol for p in plans}:
        start = min(aware(p.created_at) for p in plans if p.symbol == sym) - timedelta(seconds=step)
        rows = (db.query(Candle.ts, Candle.high, Candle.low, Candle.close)
                .filter(Candle.symbol == sym, Candle.tf == SCORE_TF, Candle.ts > start).order_by(Candle.ts).all())
        series[sym] = [{"t": int(aware(ts).timestamp()), "h": h, "l": l, "c": c} for ts, h, l, c in rows
                       if aware(ts) + timedelta(seconds=step) <= now]
    changed = 0
    for p in plans:
        # a bar is "after the plan" when it OPENED at or after the plan's time
        t0 = int(aware(p.created_at).timestamp()) - 1
        sc = score_plan({"side": p.side, "entry": p.entry, "sl": p.sl, "tp1": p.tp1, "t": t0}, series[p.symbol], step)
        if sc["outcome"] != p.outcome or sc["entered_t"] and p.entered_at is None:
            p.outcome = sc["outcome"]
            p.r = sc["r"]
            if sc["entered_t"]:
                p.entered_at = datetime.fromtimestamp(sc["entered_t"], timezone.utc)
            if sc["finished_t"]:
                p.finished_at = datetime.fromtimestamp(sc["finished_t"], timezone.utc)
            changed += 1
        p.scored_at = utcnow()
    db.commit()
    return changed


def sample_word(n: int) -> str:
    if n == 0:
        return "NO FINISHED PLAN"
    return (f"LUCK — n={n}, under {LUCK_BELOW}" if n < LUCK_BELOW else
            f"SMALL SAMPLE — n={n}" if n < JUDGE_FROM else f"JUDGEABLE — n={n}")


def trend_cell(side: str, bias: str) -> str:
    b = (bias or "").lower()
    if b not in ("bullish", "bearish"):
        return "NO VALID BIAS"
    return "WITH BIAS" if (side == "BUY") == (b == "bullish") else "AGAINST BIAS"


def scorecard(db: Session, user_id: int) -> dict:
    """Per model, never pooled; each model cut by side x with/against the validated bias, with n in every cell."""
    score_open_plans(db, user_id=user_id)
    plans = db.query(AIPlan).filter(AIPlan.user_id == user_id).order_by(AIPlan.id.desc()).limit(2000).all()
    models: dict[str, dict] = {}
    for p in plans:
        key = f"{p.provider}:{p.model}"
        m = models.setdefault(key, {"model": key, "plans": 0, "refused_stale": 0, "invalid": 0, "waiting": 0,
                                    "open": 0, "no_fill": 0, "expired": 0, "data_hole": 0, "cells": {}})
        m["plans"] += 1
        if p.verdict == "REFUSED_STALE":
            m["refused_stale"] += 1
            continue
        if p.verdict == "INVALID":
            m["invalid"] += 1
            continue
        o = p.outcome
        for k, name in (("WAITING", "waiting"), ("OPEN", "open"), ("NO_FILL", "no_fill"), ("EXPIRED", "expired"),
                        ("DATA_HOLE", "data_hole")):
            if o == k:
                m[name] += 1
        if o in ("TP1", "SL"):
            for ck in ("ALL", f"{p.side} · {trend_cell(p.side, p.bias_at_plan)}"):
                c = m["cells"].setdefault(ck, {"cell": ck, "n": 0, "wins": 0, "losses": 0, "r_sum": 0.0})
                c["n"] += 1
                c["wins" if o == "TP1" else "losses"] += 1
                c["r_sum"] += p.r or 0.0
    out = []
    for m in models.values():
        cells = []
        for c in sorted(m.pop("cells").values(), key=lambda c: (c["cell"] != "ALL", c["cell"])):
            cells.append({**c, "win_rate": round(c["wins"] / c["n"] * 100, 1), "avg_r": round(c["r_sum"] / c["n"], 3),
                          "word": sample_word(c["n"])})
        out.append({**m, "cells": cells})
    maths = plan_maths(db, plans[:50])             # 5.286: arithmetic beside each recent plan
    return {"rule": SCORE_RULE, "label": PLAN_LABEL,
            "how_scored": (f"stored CLOSED {SCORE_TF} candles after the plan: filled when a bar trades through the "
                           f"entry within {FILL_BARS} bars (12 h) else NO_FILL; then the stop first when one bar "
                           f"touches both; TP1 = a win at its R; {HOLD_BARS} bars (24 h) after the fill = EXPIRED; a "
                           "hole in the stored candles = DATA_HOLE, never a result. No costs, no spread."),
            "law": ("A paper population per model: it may PROPOSE a rule, only filled trades may justify one. Under 20 "
                    "finished plans is luck, about 100 to judge, models are never pooled, and when the deciding cell "
                    "is small the honest verdict is CANNOT SEPARATE."),
            "models": sorted(out, key=lambda m: -m["plans"]),
            "recent": [plan_view(p, maths.get(p.id)) for p in plans[:50]]}

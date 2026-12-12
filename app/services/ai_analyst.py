"""P2 AI Research layer — blind Session Call experiment (v2.6).

THE QUESTION this machinery answers with evidence, not belief:
"Can AI improve Brother Bot's validated decision process?"

Protocol (constitutional):
- Snapshot A = verified market context only. Built from the SAME truth
  layer as Session Command/Planner (gated snapshot, computed levels,
  live calendar, unified FreshnessStatus). It contains NO bot decision.
- Snapshot C = the AI's independent call, produced from A alone (blind).
  The AI picks levels BY NAME from context's allowed_levels — it is
  structurally unable to invent a price: names resolve to stored values
  platform-side, and an unknown name is a grounding failure that forces
  WAIT.
- Snapshot B = the production Bot call at the same instant.
- All three are stored IMMUTABLY in DecisionRecord. Outcomes fill in
  later from fixed deterministic rules over stored closed candles —
  identical horizon and assumptions for both lanes, no retrospective
  editing, ever.
- AI failure of any kind (no key, timeout, bad JSON) is isolated to the
  AI lane; the bot lane and the rest of the platform never notice.

NOTHING here executes, gates, or creates a plan. Paper research only.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import timedelta

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.trading import Candle, DecisionRecord, EconomicEvent
from app.models.user import utcnow
from app.services.market_time import aware, closed_only, current_session

EVAL_HORIZON_H = 24          # fixed evaluation horizon, both lanes
MIN_COMPARABLE_N = 100       # below this the UI must not declare a winner
GIVE_UP_AFTER = timedelta(days=5)  # dead feed -> NO_DATA, visible censoring
AI_TIMEOUT_S = 45


# --------------------------------------------------- Snapshot A (context)

def build_context(db: Session, symbol: str) -> dict:
    """Verified market context — the ONLY thing the AI sees. Contains no
    bot decision, entry, direction, grade or council field. Since v2.7
    this is a blind PROJECTION of the unified DecisionSnapshot, so the
    research lane and the production lane read the same instant of truth."""
    from app.services.decision_snapshot import build_decision_snapshot, research_view

    return research_view(build_decision_snapshot(db, symbol))


FORBIDDEN_CONTEXT_KEYS = {"signal", "lifecycle", "council", "grade", "entry",
                          "sl", "tp1", "tp2", "order_type", "plan", "status",
                          "direction", "council_approve", "council_total"}


# ---------------------------------------------------- Snapshot B (bot)

def bot_snapshot(db: Session, symbol: str, ds: dict | None = None) -> dict:
    """The production Bot Session Call for one asset, verbatim from the
    planner decision inside the unified DecisionSnapshot — stored, never
    recomputed later. Pass ds to share ONE snapshot with the AI context."""
    from app.services.decision_snapshot import build_decision_snapshot

    if ds is None:
        ds = build_decision_snapshot(db, symbol)
    # v5.240 (audit SE-01): the planner now withdraws READY from a plan
    # whose stop has traded and fixes its order type at birth. This
    # recorder is NOT moved by that display fix — it keeps storing the
    # plan as computed before the standing check (planner._standing).
    d = (ds.get("_plan") or {}).get("_as_recorded") or ds["decision"]
    out = {"symbol": symbol, **{k: d.get(k) for k in
           ("status", "order_type", "entry", "sl", "tp1", "tp2",
            "rr1", "rr2", "grade", "score", "reason", "why", "lifecycle",
            "distance_atr")}}
    out["direction"] = ("BUY" if "BUY" in (d.get("order_type") or "")
                        else "SELL" if "SELL" in (d.get("order_type") or "")
                        else "WAIT")
    out["snapshot_fingerprint"] = ds.get("fingerprint")
    out["ts"] = ds["meta"]["ts"]
    return out


# ---------------------------------------------------- Snapshot C (AI, blind)

PROMPT_RULES = """You are a trading research analyst in a BLIND experiment.
You receive ONE verified market context (JSON). Rules, absolute:
- Use ONLY facts in the context. Missing information is UNKNOWN — say so.
- CANDLE freshness is the ONLY automatic block: if freshness.candles.state
  is not LIVE you MUST answer WAIT.
- Every other stream is an INPUT you weigh, not a block. A validated_bias
  that is neutral, null, STALE or UNKNOWN means only "no validated
  directional bias is available": never claim a direction it does not
  support, and never treat its absence as an automatic WAIT. Structure,
  levels, VWAP distance and news can support or deny a setup on their own.
- STALE or UNKNOWN input is never read as neutral-positive: it is missing
  evidence, and you must say which evidence is missing.
- Your entry/SL/TP may ONLY be chosen from allowed_levels, BY NAME.
  If no sensible level exists, the correct answer is WAIT.
- WAIT is a first-class professional answer and is never penalised. Never
  invent a trade, and never trade merely to be active — but do not decline
  a setup the context genuinely supports.
Respond with ONLY a JSON object, no prose around it:
{"decision": "BUY"|"SELL"|"WAIT", "setup_type": str, "entry_level": name|null,
 "sl_level": name|null, "tp1_level": name|null, "confidence_pct": 0-100,
 "rationale": str (max 60 words),
 "facts": [{"claim": str, "value": number|str, "source_key": str}]}
Each fact's source_key must be a context key (dot-path allowed) and value
must match the context. Unverifiable claims lower your grounding score."""


def _call_model(context: dict) -> str:
    """Raw model call — isolated so tests can stub it and so any failure
    stays inside the AI lane. v4.5: goes through the metered ledger, which
    is the only path in this repo allowed to spend money."""
    from app.services.ai_ledger import call_messages

    s = get_settings()
    return call_messages(
        PROMPT_RULES + "\n\nCONTEXT:\n" + json.dumps(context, default=str),
        lane="SESSION_ROUND", symbol=context.get("symbol", ""),
        max_tokens=1024, prompt_version=s.ai_prompt_version)


def ai_session_call(context: dict, call_fn=None) -> dict:
    """Blind AI call from Snapshot A only. Level names are resolved to
    stored values here — a name outside allowed_levels forces WAIT with a
    recorded fabricated-level failure. Any error returns an inert lane."""
    s = get_settings()
    if call_fn is None:
        if not s.ai_api_key:
            return {"status": "NOT_CONFIGURED",
                    "note": "set BB_AI_API_KEY to enable the AI lane — nothing else is affected"}
        call_fn = _call_model
    try:
        raw = call_fn(context)
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        call = json.loads(m.group(0) if m else raw)
    except Exception as exc:  # AI failure never leaves this lane
        return {"status": "ERROR", "error": str(exc)[:300]}

    levels = {lv["name"]: lv["value"] for lv in context.get("allowed_levels", [])}
    out = {"status": "OK", "decision": str(call.get("decision", "WAIT")).upper(),
           "setup_type": call.get("setup_type"), "rationale": call.get("rationale"),
           "confidence_pct": call.get("confidence_pct"),
           "facts": call.get("facts") or [], "level_names": {},
           "ts": utcnow().isoformat(),
           "model": s.ai_model, "prompt_version": s.ai_prompt_version,
           "context_fingerprint": context.get("context_fingerprint")}
    if out["decision"] not in ("BUY", "SELL", "WAIT"):
        out["decision"] = "WAIT"
    if out["decision"] != "WAIT":
        fabricated = []
        for field in ("entry_level", "sl_level", "tp1_level"):
            name = call.get(field)
            if name in levels:
                out["level_names"][field] = name
                out[field.replace("_level", "")] = levels[name]
            else:
                fabricated.append(f"{field}={name!r} is not an allowed level")
        if fabricated:
            # Constitutional: an invented level can never become a trade.
            out.update({"decision": "WAIT", "entry": None, "sl": None,
                        "tp1": None, "level_violation": fabricated})
    # Freshness Law is enforced on the platform side too, not just prompted:
    if context.get("freshness", {}).get("candles", {}).get("state") != "LIVE" \
            and out["decision"] != "WAIT":
        out.update({"decision": "WAIT", "entry": None, "sl": None, "tp1": None,
                    "freshness_override": "stale/unknown candles ⇒ WAIT (platform-enforced)"})
    return out


def analyst_narrative(bundle: dict) -> str:
    """Research Analyst call: summarize a verified evidence bundle. Same
    isolation as the session call; used only when an API key exists."""
    prompt = ("Summarize this verified trading-research evidence for the "
              "operator. Use ONLY these facts. Respect LOW SAMPLE / "
              "INSUFFICIENT DATA labels — never turn a small sample into "
              "confidence; missing data is UNKNOWN, not calm. Max 150 words, "
              "then on a new line a JSON object "
              '{"facts": [{"claim": str, "value": num|str, "source_key": str}]} '
              "listing every factual claim you made.\n\nEVIDENCE:\n"
              + json.dumps(bundle, default=str))
    from app.services.ai_ledger import call_messages

    return call_messages(prompt, lane="ANALYST", max_tokens=800,
                         prompt_version="analyst-v1")


# ------------------------------------------------------- grounding checker

def _flatten(d, prefix=""):
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            out.update(_flatten(v, f"{prefix}{k}."))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            out.update(_flatten(v, f"{prefix}{i}."))
    else:
        out[prefix[:-1]] = d
    return out


def _num_close(a, b, tol=0.015) -> bool:
    try:
        a, b = float(a), float(b)
    except (TypeError, ValueError):
        return False
    return abs(a - b) <= max(abs(b) * tol, 1e-9)


def ground_check(context: dict, ai_call: dict) -> dict:
    """Deterministic claim validation: every AI fact must trace to a
    context key with a matching value. Numbers in the rationale must
    exist in the context. Not a trading score — it measures whether the
    AI stayed inside verified truth."""
    if ai_call.get("status") != "OK":
        return {"checked": False, "note": ai_call.get("status")}
    flat = _flatten(context)
    ctx_numbers = [v for v in flat.values() if isinstance(v, (int, float))]
    supported = unsupported = fabricated = 0
    details = []
    for f in ai_call.get("facts", []):
        key, val = str(f.get("source_key", "")), f.get("value")
        hit = next((v for k, v in flat.items() if k == key or k.endswith("." + key)
                    or key in k), None) if key else None
        if hit is None:
            unsupported += 1
            details.append({"claim": f.get("claim"), "verdict": "UNSUPPORTED",
                            "why": f"source_key '{key}' not in context"})
        elif isinstance(val, (int, float)) and not _num_close(val, hit):
            fabricated += 1
            details.append({"claim": f.get("claim"), "verdict": "FABRICATED",
                            "why": f"value {val} ≠ context {hit}"})
        elif not isinstance(val, (int, float)) and str(val).lower() not in str(hit).lower():
            unsupported += 1
            details.append({"claim": f.get("claim"), "verdict": "UNSUPPORTED",
                            "why": f"'{val}' does not match context '{hit}'"})
        else:
            supported += 1
            details.append({"claim": f.get("claim"), "verdict": "GROUNDED"})
    loose_numbers = 0
    for tok in re.findall(r"-?\d+\.?\d*", ai_call.get("rationale") or ""):
        v = float(tok)
        if abs(v) > 3 and not any(_num_close(v, c) for c in ctx_numbers):
            loose_numbers += 1
    violations = int(bool(ai_call.get("level_violation"))) \
        + int(bool(ai_call.get("freshness_override")))
    total = supported + unsupported + fabricated
    pct = round(supported / total * 100) if total else None
    verdict = ("GROUNDED" if pct == 100 and not loose_numbers and not violations
               else "FAILED" if fabricated or violations or (pct or 0) < 50
               else "PARTIAL") if total or loose_numbers or violations else "NO CLAIMS"
    return {"checked": True, "claims": total, "supported": supported,
            "unsupported": unsupported, "fabricated": fabricated,
            "loose_numbers": loose_numbers, "violations": violations,
            "pct": pct, "verdict": verdict, "details": details}


# ---------------------------------------------------------- run + evaluate

def run_round(db: Session, symbol: str, call_fn=None) -> DecisionRecord:
    """One blind round from ONE unified DecisionSnapshot: the same instant
    of truth is projected two ways — research_view (blind) for the AI,
    the decision section for the bot lane — so A and B can never disagree
    about the market. The AI still receives ONLY the blind projection."""
    from app.services.decision_snapshot import build_decision_snapshot, research_view

    from app.services.autonomous import autonomous_candidate

    ds = build_decision_snapshot(db, symbol)
    ctx = research_view(ds)
    ai = ai_session_call(ctx, call_fn=call_fn)
    bot = bot_snapshot(db, symbol, ds=ds)
    auto = autonomous_candidate(ds)      # third lane, SAME snapshot
    rec = DecisionRecord(
        symbol=symbol, session=ctx["session"], context=ctx,
        context_fingerprint=ctx["context_fingerprint"], bot_call=bot,
        ai_call=ai, auto_call=auto, ai_model=ai.get("model", ""),
        ai_prompt_version=ai.get("prompt_version", ""),
        grounding=ground_check(ctx, ai))
    db.add(rec)
    db.commit()
    return rec


def _resolve(call: dict, candles: list) -> tuple[str, float | None]:
    """Fixed outcome rules, identical for both lanes: pending-order
    trigger, then conservative same-bar SL-first; R units; no costs
    (symmetric by construction). No retrospective edits — ever."""
    direction = call.get("direction") or ("WAIT" if call.get("status") != "OK" else "WAIT")
    entry, sl, tp1 = call.get("entry"), call.get("sl"), call.get("tp1")
    if direction not in ("BUY", "SELL") or not entry or not sl or not tp1:
        return "WAIT", None
    risk = abs(entry - sl)
    if risk <= 0:
        return "INVALIDATED", None
    reward_r = abs(tp1 - entry) / risk
    triggered = False
    for c in candles:
        if not triggered:
            hit = c.low <= entry if direction == "BUY" else c.high >= entry
            if not hit:
                continue
            triggered = True
        if direction == "BUY":
            if c.low <= sl:
                return "SL", -1.0
            if c.high >= tp1:
                return "TP1", round(reward_r, 3)
        else:
            if c.high >= sl:
                return "SL", -1.0
            if c.low <= tp1:
                return "TP1", round(reward_r, 3)
    if not triggered:
        return "NO-FILL", None
    last = candles[-1].close
    mtm = (last - entry) / risk if direction == "BUY" else (entry - last) / risk
    return "TIMEOUT", round(mtm, 3)


def evaluate_records(db: Session) -> int:
    """Score every un-evaluated record whose fixed horizon has fully
    passed. Runs idempotently; evaluated records are never touched again."""
    now = utcnow()
    due = (db.query(DecisionRecord)
           .filter(DecisionRecord.evaluated_at.is_(None),
                   DecisionRecord.created_at <= now - timedelta(hours=EVAL_HORIZON_H))
           .all())
    done = 0
    for rec in due:
        start = aware(rec.created_at)
        candles = (db.query(Candle)
                   .filter(Candle.symbol == rec.symbol, Candle.tf == "15m",
                           Candle.ts >= start,
                           Candle.ts <= start + timedelta(hours=EVAL_HORIZON_H))
                   .order_by(Candle.ts.asc()).all())
        candles = closed_only(candles, "15m")
        if not candles:
            # v3.2 (audit PLAT-P2-1): same give-up rule as outcomes.py —
            # a dead feed becomes visible NO_DATA, never silent censoring.
            if now - start > GIVE_UP_AFTER:
                rec.bot_outcome = rec.ai_outcome = rec.auto_outcome = "NO_DATA"
                rec.evaluated_at = now
                done += 1
            continue  # no data yet — stays PENDING, never guessed
        rec.bot_outcome, rec.bot_r = _resolve(rec.bot_call, candles)
        rec.ai_outcome, rec.ai_r = _resolve(rec.ai_call, candles)
        auto = dict(rec.auto_call or {})
        auto["status"], auto["direction"] = "OK", auto.get("decision")
        rec.auto_outcome, rec.auto_r = _resolve(auto, candles)
        rec.evaluated_at = now
        done += 1
    if done:
        db.commit()
    return done


# ------------------------------------------------------------ head-to-head

def _lane_call(rec, lane: str) -> str:
    """The lane's GENERATED decision for one round (independent of any
    later outcome — 'decision generated' and 'outcome status' are two
    different concepts, per v3.1 correction)."""
    if lane == "bot":
        return (rec.bot_call or {}).get("direction") or "WAIT"
    if lane == "auto":
        return (rec.auto_call or {}).get("decision") or "WAIT"
    return (rec.ai_call or {}).get("decision") or "WAIT"


def _lane_stats(records: list, outcome_attr: str, r_attr: str) -> dict:
    from app.services.stats import sample_verdict, wilson_ci

    outs = [(getattr(r, outcome_attr), getattr(r, r_attr)) for r in records]
    traded = [(o, r) for o, r in outs if o in ("TP1", "SL", "TIMEOUT") and r is not None]
    rs = [r for _, r in traded]
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r < 0]
    n = len(traded)
    equity = peak = dd = 0.0
    for r in rs:
        equity += r
        peak = max(peak, equity)
        dd = max(dd, peak - equity)
    return {
        "decisions": len(outs), "traded": n,
        "waits": sum(1 for o, _ in outs if o == "WAIT"),
        "no_fill": sum(1 for o, _ in outs if o == "NO-FILL"),
        "no_data": sum(1 for o, _ in outs if o == "NO_DATA"),
        "wins": len(wins), "losses": len(losses),
        "wr": round(len(wins) / n * 100, 1) if n else None,
        "wr_ci": wilson_ci(len(wins), n),
        "pf": round(sum(wins) / -sum(losses), 2) if losses else (None if not wins else float("inf")),
        "expectancy_r": round(sum(rs) / n, 3) if n else None,
        "net_r": round(sum(rs), 2) if rs else None,
        "max_dd_r": round(dd, 2),
        "verdict": sample_verdict(n),
    }


def head_to_head(records: list) -> dict:
    """Aggregate comparison with sample protection: below MIN_COMPARABLE_N
    evaluated rounds the UI must show 'EARLY EVIDENCE', never a winner."""
    from app.services.stats import evidence_status

    ev = [r for r in records if r.evaluated_at is not None]
    bot = _lane_stats(ev, "bot_outcome", "bot_r")
    ai = _lane_stats(ev, "ai_outcome", "ai_r")
    auto = _lane_stats(ev, "auto_outcome", "auto_r")
    # v3.1: 'decision generated' is a separate concept from 'outcome
    # status' — generated counts cover ALL rounds, outcomes only mature.
    for lane_key, stats_ in (("bot", bot), ("auto", auto), ("ai", ai)):
        calls = [_lane_call(r, lane_key) for r in records]
        stats_["rounds"] = len(calls)
        stats_["trade_calls"] = sum(1 for c in calls if c in ("BUY", "SELL"))
        stats_["wait_calls"] = sum(1 for c in calls if c == "WAIT")
        stats_["evidence"] = evidence_status(stats_["traded"],
                                             stats_["expectancy_r"],
                                             stats_["wr_ci"], stats_["pf"])
    agree_dir = agree_wait = disagree = 0
    quad = {"both_right": 0, "both_wrong": 0, "bot_right_ai_wrong": 0,
            "ai_right_bot_wrong": 0, "bot_traded_ai_wait": 0, "ai_traded_bot_wait": 0}
    for r in ev:
        b_dir = r.bot_call.get("direction", "WAIT")
        a_dir = r.ai_call.get("decision", "WAIT")
        if b_dir == a_dir == "WAIT":
            agree_wait += 1
        elif b_dir == a_dir:
            agree_dir += 1
        else:
            disagree += 1
        b_ok = r.bot_r is not None and r.bot_r > 0
        a_ok = r.ai_r is not None and r.ai_r > 0
        b_tr = r.bot_outcome in ("TP1", "SL", "TIMEOUT")
        a_tr = r.ai_outcome in ("TP1", "SL", "TIMEOUT")
        if b_tr and a_tr:
            quad["both_right" if b_ok and a_ok else
                 "both_wrong" if not b_ok and not a_ok else
                 "bot_right_ai_wrong" if b_ok else "ai_right_bot_wrong"] += 1
        elif b_tr and r.ai_outcome == "WAIT":
            quad["bot_traded_ai_wait"] += 1
        elif a_tr and r.bot_outcome == "WAIT":
            quad["ai_traded_bot_wait"] += 1
    # v3.8 research integrity: the AI lane's protocol is versioned, and two
    # prompt versions must NEVER be pooled silently — the mix is disclosed.
    versions: dict[str, int] = {}
    models: dict[str, int] = {}
    for r in records:
        v = getattr(r, "ai_prompt_version", "") or "unversioned"
        versions[v] = versions.get(v, 0) + 1
        # v4.5: the MODEL is half the protocol. Switching it to save money
        # creates a new competitor, not more samples of the old one — so
        # the mix is disclosed exactly like the prompt version.
        m = getattr(r, "ai_model", "") or "unrecorded"
        models[m] = models.get(m, 0) + 1
    n = len(ev)
    return {"n_evaluated": n, "n_pending": len(records) - n, "bot": bot, "ai": ai,
            "auto": auto, "ai_prompt_versions": versions,
            "ai_models": models, "ai_model_mixed": len(models) > 1,
            "ai_protocol_mixed": len(versions) > 1 or len(models) > 1,
            "agree_dir": agree_dir, "agree_wait": agree_wait, "disagree": disagree,
            "quad": quad,
            "comparable": n >= MIN_COMPARABLE_N,
            "phase": ("SERIOUS EVALUATION possible" if n >= MIN_COMPARABLE_N
                      else "MEANINGFUL COMPARISON forming" if n >= 30
                      else "EARLY EVIDENCE — insufficient sample")}


# ------------------------------------------------- automatic session rounds

MAX_AUTO_SYMBOLS = 3


def _session_start(now) -> "datetime":
    """UTC start of the current session window today (weekend → None)."""
    from app.services.market_time import session_start

    return session_start(now)          # v5.101 — exchange clock, never a fixed UTC hour


def maybe_auto_rounds(db: Session) -> int:
    """Once per session, automatically record blind rounds for the most
    relevant assets (READY plans first, then top tradeability) so the
    SESSION CALL card always carries a comparable AI opinion and the
    experiment samples regularly instead of when someone remembers.
    Bounded: MAX_AUTO_SYMBOLS rounds, max once per session window.
    Runs even without an AI key — the bot lane + context still record;
    the AI lane stays honestly NOT_CONFIGURED."""
    now = utcnow()
    start = _session_start(now)
    if start is None:
        return 0
    if db.query(DecisionRecord).filter(DecisionRecord.created_at >= start).count():
        return 0
    from app.routers.planner import GRADE_ORDER, build_plan
    from app.routers.scanner_page import CORE_UNIVERSE
    from app.routers.session_center import build_session_view

    # v5.240: sampled by the plan as recorded (see bot_snapshot) — the
    # SE-01 display fix does not change which symbols get a round.
    plans = [p.get("_as_recorded") or p
             for p in (build_plan(db, s, now) for s in CORE_UNIVERSE)]
    ready = sorted([p for p in plans if p["status"] == "READY"],
                   key=lambda p: (GRADE_ORDER.get(p.get("grade") or "", 9),
                                  -(p.get("score") or 0)))
    symbols = [p["symbol"] for p in ready[:2]]
    if len(symbols) < MAX_AUTO_SYMBOLS:
        views = sorted((build_session_view(db, s) for s in CORE_UNIVERSE
                        if s not in symbols),
                       key=lambda v: -(v["tradeability"] or 0))
        symbols += [v["symbol"] for v in views if v["tradeability"] is not None
                    ][:MAX_AUTO_SYMBOLS - len(symbols)]
    done = 0
    for sym in symbols[:MAX_AUTO_SYMBOLS]:
        try:
            run_round(db, sym)
            done += 1
        except Exception:   # one bad symbol never blocks the rest
            db.rollback()
    return done


def latest_round_view(db: Session) -> dict | None:
    """The newest recorded round of the CURRENT session, shaped for the
    SESSION CALL card's AI line. None outside a session or before the
    first round — the card then says so instead of inventing an opinion."""
    now = utcnow()
    start = _session_start(now)
    if start is None:
        return None
    rec = (db.query(DecisionRecord)
           .filter(DecisionRecord.created_at >= start)
           .order_by(DecisionRecord.created_at.desc()).first())
    if rec is None:
        return None
    ai = rec.ai_call or {}
    age_min = int((now - aware(rec.created_at)).total_seconds() // 60)
    return {"symbol": rec.symbol, "status": ai.get("status"),
            "decision": ai.get("decision"), "entry": ai.get("entry"),
            "sl": ai.get("sl"), "tp1": ai.get("tp1"),
            "rationale": (ai.get("rationale") or "")[:140],
            "grounding": (rec.grounding or {}).get("verdict"),
            # v4.4: a lane that failed must say WHY on the page, not just
            # "errored" — silent failure is what hid this for six days.
            "error": (ai.get("error") or ai.get("note") or "")[:200],
            "age_min": age_min, "record_id": rec.id,
            # v3.18: the rationale is FROZEN text ("UoM in 59min") that was
            # true when recorded. Showing only a relative age made it read
            # as a statement about now — the absolute stamp removes that.
            "ts": aware(rec.created_at)}

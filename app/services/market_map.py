"""🧠 MARKET MAP — the context-synthesis layer (v4.73, Shyam's 17-section
order: "the difference between a signal bot and a decision-support system").

THE PROBLEM. The platform already had candles, structure, bias, news,
macro rows, the adaptive profile and the desk candidate — as SEPARATE
boxes. The user had to combine them in his head. On PCE day the honest
output should have been "don't trade the first PCE candle; event →
initial move → 15m structure → retest → trade" — an EVENT PLAYBOOK from
known facts and deterministic rules, not an AI trade call.

WHAT THIS IS AND IS NOT.
- Everything here is DERIVED CONTEXT, never a decision. The TRADE
  DECISION stays single-sourced from the desk candidate's stage machine
  (chart._bot_state); this module never gates, sizes, or dispatches
  (Iron Rule 1) and never bypasses freshness, risk, or evidence rules
  (order §16).
- §10 "AI role" is satisfied with ZERO LLM: the fact pack is rendered
  into language by fixed templates below. Invention is not banned — it
  is impossible. Any missing fact renders as UNKNOWN, never guessed.
- Every level named here is engine-derived: the desk candidate's
  entry/SL/TP, or a reference range computed from CLOSED 15m candles.
  Nothing is typed in by hand and nothing is a forecast.

FAULT-not-raise: the router wraps market_map(); a broken input names
itself on the page instead of deleting the card.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import Candle, EconomicEvent, MarketBias
from app.models.user import utcnow
from app.services.market_time import aware
from app.services.precision import px

# ══ §13 EVENT PLAYBOOKS AS DATA ═══════════════════════════════════════
# One shape, configurable windows. The playbook decides which evidence
# the phase machine demands; nothing here is prose for an AI to improvise
# around. Matching is by title keyword against the brain's posted events.
PLAYBOOKS = {
    "MACRO_RELEASE": {
        "match": ("PCE", "CPI", "PPI", "NFP", "NONFARM", "PAYROLL", "FOMC",
                  "RATE DECISION", "INTEREST RATE", "GDP", "PMI", "ISM",
                  "RETAIL SALES", "JOBLESS", "UNEMPLOYMENT", "CONFIDENCE"),
        "pre_min": 60,        # PRE_EVENT window before release
        "initial_bars": 2,    # closed 15m bars that ARE the initial move
        "regime_max_h": 6,    # after this, the event regime is over
    },
    "MAJOR_EARNINGS": {
        "match": ("EARNINGS", "NVIDIA", "NVDA", "APPLE", "AAPL", "MICROSOFT",
                  "MSFT", "AMAZON", "AMZN", "GOOGLE", "GOOGL", "META", "TSLA",
                  "TESLA"),
        "pre_min": 240,       # §9: don't chase a pre-event breakout
        "initial_bars": 2,
        "regime_max_h": 8,
    },
}
_DEFAULT_PLAYBOOK = "MACRO_RELEASE"   # any other HIGH-impact event

PHASES = ("PRE_EVENT", "EVENT", "INITIAL_MOVE", "WAIT_15M_STRUCTURE",
          "WAIT_RETEST", "BREAK_INVALIDATED", "NORMAL_EVALUATION")


def _playbook_for(title: str) -> str:
    t = (title or "").upper()
    for name, pb in PLAYBOOKS.items():
        if any(k in t for k in pb["match"]):
            return name
    return _DEFAULT_PLAYBOOK


def _closed_15m(db: Session, symbol: str, since=None, limit: int = 96):
    q = (db.query(Candle).filter_by(symbol=symbol, tf="15m")
         .order_by(Candle.ts.desc()).limit(limit))
    rows = list(reversed(q.all()))
    # closed = its full 15 minutes have elapsed (research uses CLOSED only)
    now = utcnow()
    rows = [c for c in rows if aware(c.ts) + timedelta(minutes=15) <= now]
    if since is not None:
        rows = [c for c in rows if aware(c.ts) >= since]
    return rows


# ══ §2 EVENT STATE MACHINE ════════════════════════════════════════════
def event_phase(db: Session, symbol: str, now=None) -> dict:
    """PRE_EVENT → EVENT → INITIAL_MOVE → WAIT_15M_STRUCTURE →
    WAIT_RETEST → NORMAL_EVALUATION, from posted events + CLOSED 15m
    bars only. An event is a REGIME, not a permanent block (§2, §16).

    Returns {phase, event, playbook, detail, next_condition, ref, break}
    — ref is the pre-event reference range {hi, lo} (engine-derived, the
    only levels an event scenario may name), break is {side, level} once
    a closed bar has closed outside it.
    """
    now = now or utcnow()
    evs = (db.query(EconomicEvent)
           .filter(EconomicEvent.impact == "high",
                   EconomicEvent.event_time >= now - timedelta(hours=12),
                   EconomicEvent.event_time <= now + timedelta(hours=8))
           .order_by(EconomicEvent.event_time.asc()).all())
    evs = [e for e in evs if symbol in (e.affected_symbols or [])]
    if not evs:
        return {"phase": "NORMAL_EVALUATION", "event": None,
                "detail": "no high-impact event in window — normal rules",
                "next_condition": None, "ref": None, "break": None}
    # a LIVE regime (event already fired, still inside regime_max_h)
    # outranks an upcoming one: you are living it.
    live = [e for e in evs if aware(e.event_time) <= now]
    ev = live[-1] if live else evs[0]
    pb_name = _playbook_for(ev.title)
    pb = PLAYBOOKS[pb_name]
    et = aware(ev.event_time)
    base = {"event": {"title": ev.title, "time": et.isoformat(),
                      "currency": ev.currency},
            "playbook": pb_name, "ref": None, "break": None}

    if et > now:
        mins = int((et - now).total_seconds() // 60)
        if mins <= pb["pre_min"]:
            return {**base, "phase": "PRE_EVENT",
                    "detail": (f"{ev.title} in {mins}m — do not chase a "
                               f"pre-event breakout; volatility regime "
                               f"changes at release"),
                    "next_condition": f"the release at {et.strftime('%H:%M')} UTC"}
        return {"phase": "NORMAL_EVALUATION", "event": base["event"],
                "playbook": pb_name,
                "detail": f"{ev.title} at {et.strftime('%H:%M')} UTC is "
                          f"outside the {pb['pre_min']}m pre-window",
                "next_condition": None, "ref": None, "break": None}

    if (now - et).total_seconds() > pb["regime_max_h"] * 3600:
        return {"phase": "NORMAL_EVALUATION", "event": base["event"],
                "playbook": pb_name,
                "detail": f"{ev.title} regime expired "
                          f"({pb['regime_max_h']}h) — normal rules",
                "next_condition": None, "ref": None, "break": None}

    # reference range = last closed 15m bar wholly BEFORE the event
    pre = [c for c in _closed_15m(db, symbol, since=et - timedelta(hours=8))
           if aware(c.ts) + timedelta(minutes=15) <= et]
    post = [c for c in _closed_15m(db, symbol, since=et)]
    # v4.86 — Shyam's PCE lesson (SELL 5618, first TP 5550, real move
    # 4445): an event move's SIZE changes what the playbook honestly
    # promises. Measured in ATR beyond the reference range, tiered with
    # a FIXED vocabulary; the teach-line states the mechanic, never a
    # probability.
    if pre and post:
        rng = [abs(c.high - c.low) for c in (pre + post)[-14:]]
        _atr = sum(rng) / len(rng) if rng else None
        ref_hi = max(c.high for c in pre[-2:])
        ref_lo = min(c.low for c in pre[-2:])
        up_ex = max((c.high - ref_hi) for c in post)
        dn_ex = max((ref_lo - c.low) for c in post)
        beyond = max(up_ex, dn_ex, 0.0)
        if _atr and _atr > 0:
            x = beyond / _atr
            tier = ("CONTAINED" if x < 2 else
                    "EXPANSION" if x < 4 else "TREND MOVE")
            teach = {
                "CONTAINED": "the move is inside normal range — the "
                             "break→retest→go ladder applies as usual",
                "EXPANSION": "price is running beyond the normal ladder — "
                             "a retest may be shallow or late; chasing "
                             "mid-run is the documented loss driver",
                "TREND MOVE": "this size of move breaks the normal TP "
                              "ladder: first-level targets are far behind "
                              "price and retests may never come. Entries "
                              "only exist at structure price RETURNS to; "
                              "exits on a runner are a management question "
                              "(see the shadow trail rule), never a feeling",
            }[tier]
            base["move"] = {"atr_beyond": round(x, 1), "tier": tier,
                            "direction": "UP" if up_ex >= dn_ex else "DOWN",
                            "teach": teach}
    if not pre:
        return {**base, "phase": "EVENT",
                "detail": f"{ev.title} fired — no pre-event closed 15m bar "
                          f"stored, reference range UNKNOWN (never guessed)",
                "next_condition": "stored closed 15m bars around the event"}
    ref = {"hi": max(c.high for c in pre[-2:]), "lo": min(c.low for c in pre[-2:])}
    base["ref"] = ref

    if len(post) < pb["initial_bars"]:
        return {**base, "phase": "INITIAL_MOVE" if post else "EVENT",
                "detail": (f"{ev.title} fired — the first "
                           f"{pb['initial_bars']} post-event 15m candles ARE "
                           f"the initial move; it is not traded"),
                "next_condition": (f"{pb['initial_bars'] - len(post)} more "
                                   f"closed 15m bar(s), then a structure "
                                   f"break of {px(ref['lo'], symbol)}–"
                                   f"{px(ref['hi'], symbol)}")}

    # v4.74 — a REAL state machine walk, bar by bar. The first version
    # stopped at the FIRST break and, after a reclaim, froze on
    # BREAK_INVALIDATED until the regime expired — Shyam's live GOLD page
    # showed exactly that: "scenario cancelled" with no way back into
    # WAIT_RETEST when price broke again. A reclaim resumes the scan.
    state, brk, invalidated = "WAIT_15M_STRUCTURE", None, None
    for c in post[pb["initial_bars"]:]:
        if state == "WAIT_15M_STRUCTURE":
            if c.close > ref["hi"]:
                brk, state = {"side": "UP", "level": ref["hi"]}, "WAIT_RETEST"
            elif c.close < ref["lo"]:
                brk, state = {"side": "DOWN", "level": ref["lo"]}, "WAIT_RETEST"
            continue
        if state == "WAIT_RETEST":
            lvl, side = brk["level"], brk["side"]
            touched = c.high >= lvl if side == "DOWN" else c.low <= lvl
            if not touched:
                continue
            held = c.close < lvl if side == "DOWN" else c.close > lvl
            if held:
                state = "NORMAL_EVALUATION"
                break
            # reclaimed on the close: THIS scenario is dead — remember
            # it, drop the break, resume scanning from the next bar
            invalidated, brk = {**brk}, None
            state = "WAIT_15M_STRUCTURE"
    if state == "WAIT_15M_STRUCTURE":
        if invalidated:
            return {**base, "phase": "BREAK_INVALIDATED",
                    "detail": (f"price reclaimed the broken level "
                               f"{px(invalidated['level'], symbol)} on a "
                               f"closed 15m candle — the "
                               f"{'bearish' if invalidated['side'] == 'DOWN' else 'bullish'} "
                               f"scenario is cancelled, back to watching "
                               f"the range"),
                    "next_condition": (f"a fresh closed 15m break of "
                                       f"{px(ref['lo'], symbol)}–"
                                       f"{px(ref['hi'], symbol)}")}
        return {**base, "phase": "WAIT_15M_STRUCTURE",
                "detail": (f"initial move done — no closed 15m bar has "
                           f"broken the pre-{ev.title} range yet"),
                "next_condition": (f"a closed 15m candle beyond "
                                   f"{px(ref['lo'], symbol)} (down) or "
                                   f"{px(ref['hi'], symbol)} (up)")}
    base["break"] = dict(brk)
    lvl, side = brk["level"], brk["side"]
    if state == "NORMAL_EVALUATION":
        return {**base, "phase": "NORMAL_EVALUATION",
                "detail": (f"{ev.title} playbook complete: "
                           f"{side.lower()}side break of "
                           f"{px(lvl, symbol)} retested and the retest "
                           f"FAILED (closed on the break side) — normal "
                           f"setup rules + adaptive profile now apply"),
                "next_condition": None}
    return {**base, "phase": "WAIT_RETEST",
            "detail": (f"closed 15m {side.lower()}side break of "
                       f"{px(lvl, symbol)} — first post-{ev.title} impulse "
                       f"is not trusted; waiting for the retest"),
            "next_condition": f"a retest of {px(lvl, symbol)}"}


# ══ §4/§5 CROSS-ASSET CONTEXT ═════════════════════════════════════════
# sign −1: the input rising PRESSURES the asset; +1: it SUPPORTS it.
# Relationships are exposed as evidence — never a trade (§4).
CROSS_INPUTS = {
    "GOLD":   (("DXY", -1), ("US10Y", -1)),
    "SILVER": (("DXY", -1), ("US10Y", -1)),
    "EURUSD": (("DXY", -1),),
    "USDJPY": (("DXY", +1), ("US10Y", +1)),
    "US100":  (("US10Y", -1), ("DXY", -1)),
    "US30":   (("US10Y", -1), ("DXY", -1)),
    "USA500": (("US10Y", -1), ("DXY", -1)),
    "BTC":    (("DXY", -1),),
    "ETH":    (("DXY", -1),),
    "USOIL":  (("DXY", -1),),
    # v5.09/A4 — NVDA. US100 FIRST and deliberately: Nvidia is already
    # the MAJOR_EARNINGS driver behind the index, so the index is the
    # nearest thing to a second witness on the stock. Order matters here
    # because a reader takes the first row as the primary context.
    # (They are still counted as TWO exposures anywhere risk is summed,
    # until PLAT-EXPOSURE-1 ships as a logged human decision.)
    "NVDA":   (("US100", +1), ("DXY", -1)),
}


def cross_asset(db: Session, symbol: str) -> dict:
    """Macro inputs as labelled evidence with per-input freshness.
    Stale or missing input = UNKNOWN, shown as such (never guessed) and
    the pooled verdict degrades honestly."""
    from app.services.scanner import bias_freshness

    inputs, score, known = [], 0, 0
    for src, sign in CROSS_INPUTS.get(symbol, ()):
        row = db.query(MarketBias).filter_by(symbol=src).first()
        fresh, stale_h = bias_freshness(row, src)
        if fresh is None:
            inputs.append({"symbol": src, "state": "UNKNOWN",
                           "why": (f"stale {round(stale_h / 24, 1)}d"
                                   if stale_h else "no data")})
            continue
        if fresh.trend == "neutral":
            inputs.append({"symbol": src, "state": "NEUTRAL", "why": "fresh"})
            known += 1
            continue
        direction = 1 if fresh.trend == "bullish" else -1
        score += direction * sign
        known += 1
        inputs.append({"symbol": src, "state": fresh.trend.upper(),
                       "effect": "SUPPORTS" if direction * sign > 0
                       else "PRESSURES", "why": "fresh"})
    if not inputs:
        verdict = "N/A"
    elif known == 0:
        verdict = "UNKNOWN"
    elif score > 0:
        verdict = "SUPPORTIVE"
    elif score < 0:
        verdict = "PRESSURING"
    else:
        verdict = "MIXED"
    unknown = sum(1 for i in inputs if i["state"] == "UNKNOWN")
    return {"inputs": inputs, "verdict": verdict,
            "note": (f"{unknown} input(s) UNKNOWN — verdict from the "
                     f"{known} fresh one(s) only" if unknown and known
                     else "all inputs fresh" if inputs and not unknown
                     else "no fresh macro input — UNKNOWN, not neutral"
                     if inputs else "no macro inputs mapped for this asset")}


# ══ §11 MARKET VIEW (derived context, never a decision) ═══════════════
_VIEW_WORDS = {2: "BULLISH CONTEXT", 1: "CAUTIOUS BULLISH", 0: "MIXED",
               -1: "CAUTIOUS BEARISH", -2: "BEARISH CONTEXT"}


def _market_view(bias: str, structure: str, pressure: str) -> dict:
    """Fixed vocabulary from three measured inputs. Two known inputs
    minimum, else UNKNOWN — a view needs witnesses."""
    votes, known = 0, 0
    for val, up, down in ((bias, "BULLISH", "BEARISH"),
                          (structure, "HH/HL", "LH/LL"),
                          (pressure, "SUPPORTIVE", "PRESSURING")):
        v = (val or "").upper()
        if v == up:
            votes += 1; known += 1
        elif v == down:
            votes -= 1; known += 1
        elif v in ("MIXED", "NEUTRAL"):
            known += 1
    if known < 2:
        return {"view": "UNKNOWN",
                "why": "fewer than two fresh inputs — a view needs witnesses"}
    step = max(-2, min(2, votes))
    return {"view": _VIEW_WORDS[step],
            "why": f"bias {bias or 'UNKNOWN'} · structure "
                   f"{structure or 'UNKNOWN'} · cross-asset {pressure}"}


# ══ §14 REQUIREMENTS — which one is preventing the trade ══════════════
def _requirements(bot: dict, phase: dict, adaptive: dict) -> list[dict]:
    """Ordered hard requirements, each ✓/✗/?. The FIRST failing one is
    the why-not-now (§3). Nothing is averaged into a score (§14)."""
    reqs = []
    fr = (bot.get("freshness") or {})
    # "plan" is the mirrored signal's age — an EXPIRED plan is history
    # (the levels panel already says so) and must not read as stale DATA.
    feeds_stale = any(str(v).upper() == "STALE"
                      for k, v in fr.items() if k != "plan")
    stale = bot.get("blocked") or feeds_stale
    # v4.96 — name the REAL cause: Shyam's live BTC page said "waiting
    # on: DATA FRESH — stale data builds nothing" while every feed read
    # LIVE. The failing input was reference DRIFT (bot.blocked), wearing
    # staleness's words. A requirement that misnames its cause sends the
    # reader hunting the wrong feed.
    why = ("reference drift — the desk reference moved since the plan; "
           "the engine rebuilds before trusting levels" if bot.get("blocked")
           and not feeds_stale else
           "stale data builds nothing" if stale else "fresh")
    reqs.append({"name": "DATA FRESH", "ok": not stale, "why": why})
    ph = phase.get("phase")
    ph_ok = ph in ("NORMAL_EVALUATION", "PRE_EVENT")
    reqs.append({"name": "EVENT PHASE", "ok": ph_ok,
                 "why": (phase.get("detail") if not ph_ok else
                         ("pre-event caution — no chasing" if ph == "PRE_EVENT"
                          else "no event regime active"))})
    st = (bot.get("structure") or "UNKNOWN")
    # v4.97 — UNKNOWN is NOT MIXED. The live GOLD page read "15m
    # structure UNKNOWN — mixed builds nothing", describing an
    # UNMEASURED structure with the words of a MEASURED one. Same law as
    # the bias: UNKNOWN means nothing was established, and a reader who
    # thinks the market was measured and found mixed will wait for the
    # wrong thing.
    if st in ("HH/HL", "LH/LL"):
        why = f"15m {st} confirmed"
    elif st == "MIXED":
        why = ("15m structure MEASURED and MIXED — neither HH/HL nor "
               "LH/LL; mixed builds nothing")
    else:
        why = ("15m structure UNKNOWN — not enough confirmed swing points "
               "to measure yet (this is NOT 'mixed': nothing was measured)")
    reqs.append({"name": "STRUCTURE", "ok": st in ("HH/HL", "LH/LL"),
                 "why": why})
    has_setup = bool(bot.get("candidate"))
    reqs.append({"name": "SETUP", "ok": has_setup,
                 "why": "the engine holds a candidate" if has_setup
                 else "no candidate — nothing to confirm"})
    conf = (bot.get("confirmation") or {})
    reqs.append({"name": "ENTRY CONDITION",
                 "ok": conf.get("status") == "CONFIRMED",
                 "why": conf.get("text") or "no confirmation computed"})
    cell = ((adaptive or {}).get("verdict") or {}).get("cell", "UNKNOWN")
    reqs.append({"name": "ADAPTIVE CELL (evidence)",
                 "ok": cell != "NEGATIVE CELL",
                 "why": f"measured cell {cell} — shadow evidence, "
                        f"shown never gating"})
    return reqs


# ══ §12 NEXT THING TO WATCH ═══════════════════════════════════════════
def _next_watch(bot: dict, phase: dict, sym: str) -> str:
    if phase.get("next_condition"):
        return phase["next_condition"]
    conf = bot.get("confirmation") or {}
    if conf.get("status") == "WAITING" and conf.get("trigger_price"):
        return f"return to entry {px(conf['trigger_price'], sym)}"
    if bot.get("stage") == "ACTIVE" and bot.get("next"):
        return f"next level {bot['next']}"
    st = bot.get("structure") or "UNKNOWN"
    if st == "MIXED":
        return "a confirmed 15m swing — structure is MIXED, no single level"
    return "the next closed 15m bar"


# ══ THE MAP ═══════════════════════════════════════════════════════════
def market_map(db: Session, sym: str, bot: dict, adaptive: dict) -> dict:
    """Assemble the fact pack into one card. MARKET VIEW and TRADE
    DECISION are two layers and never merged (§11): the view may read
    CAUTIOUS BEARISH while the decision honestly says WAIT."""
    phase = event_phase(db, sym)
    pressure = cross_asset(db, sym)
    view = _market_view(bot.get("bias"), bot.get("structure"),
                        pressure["verdict"])
    reqs = _requirements(bot, phase, adaptive)
    blocking = next((r for r in reqs if not r["ok"]), None)
    # v4.96 — a POSITION OPEN closes the entry question (v4.67 doctrine),
    # so the map must not show a management action beside an ENTRY
    # blocker ("TRAIL_STRUCTURE · waiting on: DATA FRESH" — two answers
    # to two different questions on one line). The checklist stays
    # visible as context for the NEXT entry; the why-not-now goes quiet.
    # v5.19 — "any position" is the right question HERE (the entry is
    # closed for the whole asset), read from the normalized state with
    # the old boolean as fallback for callers that predate it.
    position_open = bool((bot.get("position_state") or {}).get(
        "entry_closed", bot.get("stage") == "ACTIVE"))
    if position_open:
        blocking = None

    # §6/§7 scenarios — engine-derived levels ONLY. The desk candidate
    # is a full scenario (entry/SL, invalidation rule); an event break
    # is a conditional scenario (level + retest, no invented TP).
    scenarios = []
    c = bot.get("candidate") or {}
    if c.get("decision") in ("BUY", "SELL"):
        conf = bot.get("confirmation") or {}
        scenarios.append({
            "side": c["decision"], "source": "desk candidate (auto-v1)",
            "condition": conf.get("text", ""),
            "invalidation": (f"a 15m close "
                             f"{'below' if c['decision'] == 'BUY' else 'above'} "
                             f"{px(c['sl'], sym)} kills the setup, it does "
                             f"not wait") if c.get("sl") else "engine SL",
            "levels": {k: c.get(k) for k in ("entry", "sl", "tp") if c.get(k)}})
    brk, ref = phase.get("break"), phase.get("ref")
    if brk and phase["phase"] == "WAIT_RETEST":
        side = "SELL" if brk["side"] == "DOWN" else "BUY"
        scenarios.append({
            "side": side, "source": f"event playbook ({phase['playbook']})",
            "condition": (f"retest of {px(brk['level'], sym)} fails on a "
                          f"closed 15m candle → continuation scenario"),
            "invalidation": (f"a closed 15m reclaim of {px(brk['level'], sym)} "
                             f"cancels the scenario"),
            "levels": {"break": brk["level"]}})
    elif ref and phase["phase"] in ("INITIAL_MOVE", "WAIT_15M_STRUCTURE",
                                    "BREAK_INVALIDATED"):
        scenarios.append({
            "side": "EITHER", "source": f"event playbook ({phase['playbook']})",
            "condition": (f"a closed 15m candle beyond "
                          f"{px(ref['lo'], sym)} (SELL side) or "
                          f"{px(ref['hi'], sym)} (BUY side), then its retest"),
            "invalidation": "a reclaim of the broken level cancels that side",
            "levels": dict(ref)})

    # v5.25 — item 14: the canonical ±30m EVENT window rides beside the
    # playbook's own pre-window (60m macro / 240m earnings). They are
    # intentionally different windows and both are named, so LOW here and
    # HIGH there can never read as a contradiction.
    try:
        from app.services.event_window import event_window

        canonical = event_window(db, sym)
    except Exception as exc:                     # noqa: BLE001
        canonical = {"phase": "UNKNOWN", "fault": f"{type(exc).__name__}"}
    pb = PLAYBOOKS.get(phase.get("playbook") or _DEFAULT_PLAYBOOK, {})
    return {"rule": "market-map-v1",
            "event_window": canonical,
            "event_window_note": (f"two windows, both named: the playbook "
                                  f"pre-window is {pb.get('pre_min', '?')}m "
                                  f"before release (regime ≤{pb.get('regime_max_h', '?')}h) "
                                  f"— intentionally wider than the desk's "
                                  f"±{canonical.get('windows', {}).get('event_min', 30)}m "
                                  f"EVENT window ({canonical.get('rule', 'event-window-v1')}: "
                                  f"phase {canonical.get('phase', 'UNKNOWN')})"),
            "view": view,                       # §11 layer 1
            "decision": {"action": bot.get("action"),
                         "stage": bot.get("stage"),
                         "note": ("position open — the entry question is "
                                  "closed; this is a MANAGEMENT action and "
                                  "the checklist below is context for the "
                                  "NEXT entry" if position_open else None)},
            "event": phase,                     # §2/§13
            "pressure": pressure,               # §4/§5
            "requirements": reqs,               # §14
            "blocking": blocking,               # §3 why-not-now
            "scenarios": scenarios,             # §6/§7
            "next_watch": _next_watch(bot, phase, sym),  # §12
            "note": ("derived context — the map explains, the desk decides; "
                     "nothing here gates, sizes or dispatches")}


# ══ v4.77 — THE URGENT VIEW (Shyam's two-card ask) ════════════════════
# "When have time then all study; when need urgent then I see this 2
# card." One card per side, big-font on /chart, ALWAYS derived fresh
# from the same facts as everything below it — a card can never be an
# old opinion wearing today's date. States, fixed vocabulary:
#   VALID NOW        — the engine's candidate for this side is READY:
#                      its entry/SL/TP render big, with the life rule.
#   FORMING          — a candidate exists but price is not at the zone:
#                      the remaining conditions render as the checklist.
#   BECOMES VALID IF — no candidate: the measured path to one, each
#                      condition ✓/✗ from live facts. No levels: entry/
#                      SL/TP appear ONLY when the engine prints them.
#   POSITION OPEN    — the entry question is closed; management rules.
#   DATA STALE       — the card refuses (Freshness Law), never guesses.
def side_cards(db: Session, sym: str, bot: dict, mmap: dict) -> dict:
    """Both sides, always — the BUY card and the SELL card never
    disappear, they change state. Deterministic; levels engine-only."""
    out = {}
    # v5.19 — THE LINE THAT LOST THE DIRECTION. This was
    #     pos = bot.get("stage") == "ACTIVE"
    # a boolean applied to BOTH sides of the loop below, so one real
    # SELL position rendered "BUY — POSITION OPEN" beside "SELL —
    # POSITION OPEN". The card now asks the normalized broker state
    # which side is open; the other side says ENTRY CLOSED and why.
    from app.services.position_state import card_for_side, position_state

    ps = bot.get("position_state")
    if ps is None:
        # A caller that predates position_state. stage=="ACTIVE" still
        # means a position exists (entry closed on both sides); its
        # side is UNKNOWN here and is never guessed.
        ps = (position_state([{"position": {"side": "?"}}])
              if bot.get("stage") == "ACTIVE" else position_state(None))
    pos = bool(ps.get("entry_closed"))
    # v4.80 (US100 live page): the card said DATA STALE while candles
    # were LIVE — the 7-day-silent BIAS tripped the blanket check, and
    # the note named nothing. Only stale CANDLES (or reference drift)
    # refuse the whole card; a stale/missing bias becomes an unmet
    # CONDITION on the path, named with what is actually wrong.
    fresh_map = {k: str(v).upper()
                 for k, v in (bot.get("freshness") or {}).items()}
    stale_feeds = [k for k, v in fresh_map.items()
                   if v == "STALE" and k != "plan"]
    stale = bot.get("blocked") or fresh_map.get("candles") == "STALE"
    c = bot.get("candidate") or {}
    conf = bot.get("confirmation") or {}
    structure = (bot.get("structure") or "UNKNOWN").upper()
    bias = (bot.get("bias") or "UNKNOWN").upper()
    news = (bot.get("news") or "UNKNOWN").upper()
    scen_by_side = {s.get("side"): s for s in (mmap.get("scenarios") or [])}

    for side in ("BUY", "SELL"):
        need_struct = "HH/HL" if side == "BUY" else "LH/LL"
        against = "BEARISH" if side == "BUY" else "BULLISH"
        if pos:
            card = dict(card_for_side(side, ps) or {})
            card.setdefault("state", "POSITION OPEN")
            # v4.96 — Shyam: "sell active … this card not shown". With a
            # position open the entry question stays closed, but a FRESH
            # approved brain plan on this side is still a fact worth one
            # line — as CONTEXT (for a BUY position, a fresh SELL plan is
            # exit-side information), never as an entry.
            try:
                from datetime import timedelta

                from app.models.trading import Signal
                from app.models.user import utcnow
                from app.services.market_time import aware

                sig = (db.query(Signal)
                       .filter(Signal.symbol == sym,
                               Signal.direction == side,
                               Signal.status.in_(("pending", "approved",
                                                  "executed")))
                       .order_by(Signal.created_at.desc()).first())
                if sig is not None and sig.created_at is not None:
                    age_h = (utcnow() - aware(sig.created_at)).total_seconds() / 3600
                    if age_h <= 12:              # the signal lifecycle law
                        card["brain_plan"] = (
                            f"the brain holds an APPROVED {side} plan "
                            f"({sig.signal_id}, {age_h:.0f}h ago) — drawn on "
                            f"the chart; with a position open it is context, "
                            f"not an entry")
            except Exception:                    # a note must never break a card
                pass
            out[side] = card
            continue
        if stale:
            broken = ("reference drift" if bot.get("blocked")
                      else "candles STALE")
            out[side] = {"state": "DATA STALE",
                         "note": f"{broken} — stale data builds nothing; "
                                 f"this card refuses rather than guesses"}
            continue
        if c.get("decision") == side and c.get("entry"):
            levels = {"entry": c.get("entry"), "sl": c.get("sl"),
                      "tp1": c.get("tp1") or c.get("tp"), "tp2": c.get("tp2")}
            if conf.get("status") == "CONFIRMED":
                out[side] = {"state": "VALID NOW", "levels": levels,
                             "life_rule": conf.get("text", ""),
                             "source": "engine candidate (auto-v1) — paper; "
                                       "you place every order"}
            else:
                out[side] = {"state": "FORMING", "levels": levels,
                             "conditions": [
                                 {"met": False,
                                  "text": f"price returns to entry "
                                          f"{px(c['entry'], sym)}"},
                                 {"met": True,
                                  "text": f"no 15m close beyond SL "
                                          f"{px(c.get('sl'), sym)} before the "
                                          f"fill (still true)"}],
                             "source": "engine candidate (auto-v1)"}
            continue
        # no candidate for this side — the measured path to one
        conds = [
            {"met": structure == need_struct,
             "text": f"15m structure prints {need_struct} "
                     f"(now: {structure})"},
            {"met": bias not in (against, "UNKNOWN"),
             "text": (f"validated bias not against {side} (now: {bias}"
                      + (" — CONFLICT, the engine will not build this side "
                         "until the bias flips or goes neutral)"
                         if bias == against
                         else (" — no VALID bias: bias feed STALE, brain "
                               "silent; a stale bias is INVALID, not "
                               "neutral)" if "bias" in stale_feeds
                               else " — no VALID bias recorded; the engine "
                                    "builds nothing without it)")
                         if bias == "UNKNOWN" else ")"))},
            {"met": news not in ("HIGH",),
             "text": f"news window acceptable (now: {news})"},
        ]
        ev_sc = scen_by_side.get(side) or scen_by_side.get("EITHER")
        if ev_sc:
            conds.append({"met": False,
                          "text": f"event playbook: {ev_sc['condition']}"})
        out[side] = {"state": "BECOMES VALID IF", "conditions": conds,
                     "then": "then the engine prints entry / SL / TP here — "
                             "levels come from the engine, never invented"}
    return out

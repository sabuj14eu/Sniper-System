"""⚠️ EVIDENCE ALIGNMENT — who agrees, who disagrees, who cannot say (v5.75).

Build order 1 of Shyam's evidence work order (2026-09-22). A READ MODEL
over sources that already exist. Not a vote, not a weight, not a planner,
not an AI. It EXPLAINS; `planner.build_plan` DECIDES; nothing here edits
an entry, a stop, a target or a status, and a test over the import graph
keeps it that way.

THE RULE, in full (the work order's, verbatim in spirit):
  counted  = a source whose direction is BULLISH or BEARISH AND whose own
             freshness/validity says it may count right now
  ALIGNED  = every counted source agrees, and at least two count
  MIXED    = counted sources disagree — both sides NAMED
  UNKNOWN  = fewer than two sources count
  UNKNOWN is neither agreement nor disagreement. A source that cannot
  count is SHOWN as UNKNOWN with its reason, never dropped.

THREE WORDS, NEVER ONE (build order 2): the platform had four things
called "bias". From here:
  MEASURED BIAS   the v18 council's bias push, valid on the market clock
  NEWS DIRECTION  validated news evidence only (the card formerly titled
                  CURRENT BIAS); the publisher's convention is ASSERTED
                  and shown as such, never as a direction
  CURRENT PLAN    the planner's production plan — the only executable one
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import DecisionEvent, Signal
from app.services.market_time import aware

RULE = "alignment-v1"
ALIGNED, MIXED, UNKNOWN = "ALIGNED", "MIXED", "UNKNOWN"
BULLISH, BEARISH, NEUTRAL = "BULLISH", "BEARISH", "NEUTRAL"
DIRECTIONAL = (BULLISH, BEARISH)
AUTHORITY = ("explains, never decides — the planner's production plan is the only executable "
             "one, and nothing here edits a level or a status")
LANE_TF = {"scalp": "15m", "intraday": "1h", "session": "1h", "swing": "4h"}
HORIZON_LANE = {"SCALP": "scalp", "15M": "scalp", "INTRADAY": "intraday", "1H": "intraday",
                "4H": "session", "SESSION": "session", "DAILY": "swing", "SWING": "swing",
                "WEEKLY": "swing", "MONTHLY": "swing"}
NEWS_EVIDENCE_MAX_AGE_H = 12       # a v7 news_evidence row older than this is context, not a count


def source(name: str, kind: str, direction: str, counted: bool, state: str,
           detail: str = "", as_of=None, why_not: str = "") -> dict:
    direction = direction if direction in (BULLISH, BEARISH, NEUTRAL) else UNKNOWN
    counted = bool(counted and direction in DIRECTIONAL)
    return {"name": name, "kind": kind, "direction": direction, "counted": counted,
            "state": state, "detail": detail, "as_of": as_of,
            "why_not": "" if counted else (why_not or ("direction " + direction if direction not in DIRECTIONAL else "not fresh"))}


def combine(sources: list[dict]) -> dict:
    """The pure rule. Every input stays in the output."""
    counted = [s for s in sources if s["counted"]]
    bull = [s["name"] for s in counted if s["direction"] == BULLISH]
    bear = [s["name"] for s in counted if s["direction"] == BEARISH]
    shown_unknown = [s["name"] for s in sources if not s["counted"]]
    if len(counted) < 2:
        return {"state": UNKNOWN, "direction": UNKNOWN, "agree": [s["name"] for s in counted],
                "bullish": bull, "bearish": bear, "not_counted": shown_unknown,
                "reason": (f"only {len(counted)} source(s) can count right now "
                           f"({', '.join(s['name'] for s in counted) or 'none'}) — two are needed; "
                           f"UNKNOWN is neither agreement nor disagreement")}
    if bull and bear:
        return {"state": MIXED, "direction": UNKNOWN, "agree": [], "bullish": bull, "bearish": bear,
                "not_counted": shown_unknown,
                "reason": f"bullish: {', '.join(bull)} · bearish: {', '.join(bear)} — named, not resolved"}
    direction = BULLISH if bull else BEARISH
    names = bull or bear
    return {"state": ALIGNED, "direction": direction, "agree": names, "bullish": bull, "bearish": bear,
            "not_counted": shown_unknown,
            "reason": f"{len(names)} counted sources agree {direction}: {', '.join(names)}"}


def _struct_dir(state: str | None) -> str:
    return {"HH/HL": BULLISH, "LH/LL": BEARISH, "MIXED": NEUTRAL}.get(str(state or ""), UNKNOWN)


def _bias_dir(trend) -> str:
    return {"bullish": BULLISH, "bearish": BEARISH, "neutral": NEUTRAL}.get(str(trend or "").lower(), UNKNOWN)


def _news_evidence_row(db: Session, symbol: str) -> dict | None:
    return _news_evidence_scan(db, symbol)["row"]


def _news_evidence_scan(db: Session, symbol: str) -> dict:
    """v5.108 — the newest v7 row carrying `news_evidence`, plus what was
    scanned, so ABSENT can say WHICH absence: no v7 rows for the symbol
    at all, or rows that predate / lack the organ."""
    rows = (db.query(DecisionEvent).filter(DecisionEvent.symbol == symbol, DecisionEvent.system == "v7")
            .order_by(DecisionEvent.id.desc()).limit(60).all())
    out = {"row": None, "scanned": len(rows), "newest_at": None, "siblings": 0}
    siblings = 0
    for r in rows:
        if out["newest_at"] is None:
            out["newest_at"] = aware(r.event_time) if getattr(r, "event_time", None) else None
        p = r.raw_payload or {}
        if p.get("route") or p.get("sensor_system"):
            siblings += 1
        ne = p.get("news_evidence")
        if isinstance(ne, dict):
            out["row"] = ne
            break
    out["siblings"] = siblings
    return out


def evidence_alignment(db: Session, symbol: str, now: datetime | None = None,
                       lane: str = "intraday", fp: dict | None = None) -> dict:
    """Never raises. Every source appears, counted or not, with its reason."""
    now = aware(now) if now else datetime.now(timezone.utc)
    symbol = (symbol or "").upper()
    lane = lane if lane in LANE_TF else "intraday"
    tf = LANE_TF[lane]
    sources: list[dict] = []
    words = {"measured_bias": UNKNOWN, "news_direction": UNKNOWN, "current_plan": "UNKNOWN"}

    # 1 · the validated plan (the planner's own freshness rule, read not re-decided)
    try:
        from app.routers.planner import SIGNAL_FRESH_H

        sig = (db.query(Signal).filter(Signal.symbol == symbol, Signal.status == "approved")
               .order_by(Signal.created_at.desc()).first())
        if sig is None:
            sources.append(source("validated plan", "plan", UNKNOWN, False, "ABSENT",
                                  "no approved signal for this symbol", why_not="no approved plan"))
        else:
            # a fire time ahead of the platform clock is a clock fault: age from receipt (signal_integrity.birth)
            from app.services.signal_integrity import birth

            _born, age_h, _ahead = birth(sig, now)
            fresh = age_h <= SIGNAL_FRESH_H
            d = BULLISH if sig.direction == "BUY" else BEARISH if sig.direction == "SELL" else UNKNOWN
            sources.append(source("validated plan", "plan", d, fresh,
                                  f"{'VALID' if fresh else 'EXPIRED'} · approved {age_h:.1f}h ago",
                                  f"{sig.signal_id} {sig.direction} (planner rule: fresh ≤ {SIGNAL_FRESH_H}h)",
                                  _born,
                                  why_not="" if fresh else f"approved plan is {age_h:.0f}h old — EXPIRED"))
            words["current_plan"] = f"{sig.direction} {'VALID' if fresh else 'EXPIRED'}"
    except Exception as exc:                     # noqa: BLE001 — a row, never a crash
        sources.append(source("validated plan", "plan", UNKNOWN, False, "FAULT", str(exc)[:120]))

    # 2 · the measured bias (the brain's push_bias row — EMA stack on bridge
    #     candles, or the last alert's trend — valid on the market clock)
    try:
        from app.services.market_facts import bias_fact

        b = bias_fact(db, symbol, now)
        d = _bias_dir(b.get("trend"))
        valid = b.get("gate_input") == "VALID"
        sources.append(source("measured bias", "bias", d if valid else UNKNOWN, valid,
                              b.get("label", b.get("state", "UNKNOWN")),
                              b.get("source", "brain push_bias"), b.get("as_of"),
                              why_not="" if valid else f"bias {b.get('state', 'UNKNOWN')} — invalid on the market clock"))
        words["measured_bias"] = d if valid else UNKNOWN
    except Exception as exc:                     # noqa: BLE001
        sources.append(source("measured bias", "bias", UNKNOWN, False, "FAULT", str(exc)[:120]))

    # the fact pack: the desk's own read, passed in by the router; built here
    # only when nobody passed one (tests, scripts)
    if fp is None:
        try:
            from app.services.market_facts import fact_pack

            fp = fact_pack(db, symbol, now=now)
        except Exception as exc:                 # noqa: BLE001
            fp = {"fault": str(exc)[:120]}

    # 3 · structure on the lane's timeframe (measured on closed bars)
    try:
        st = ((fp.get("structure") or {}).get(tf) or {})
        state = st.get("state")
        d = _struct_dir(state)
        # v5.157 — FRESHNESS LAW: a directional structure measured on STALE
        # bars described the market then, not now. US10Y's 1h LH/LL was
        # counted as a fact on bars 49 days old. The fact pack now states
        # each read's bar freshness; only LIVE counts, and an unstated
        # freshness is not inferred to be fresh.
        fresh_word = str(st.get("freshness") or "").upper()
        live = fresh_word == "LIVE"
        if d not in DIRECTIONAL:
            why = f"structure {state or UNKNOWN} points nowhere"
        elif not fresh_word:
            why = "bar freshness not stated — not counted (never inferred from silence)"
        elif not live:
            age = st.get("age_min")
            why = (f"measured on {fresh_word} bars{f' ({int(age // 60)}h old)' if isinstance(age, (int, float)) and age >= 60 else ''}"
                   f" — this described the market then, not now (Freshness Law)")
        else:
            why = ""
        sources.append(source(f"structure {tf}", "structure", d, d in DIRECTIONAL and live,
                              str(state or UNKNOWN) + (f" · bars {fresh_word}" if fresh_word else ""),
                              (st.get("note") or st.get("reason") or "closed-bar swing structure")[:120],
                              why_not=why))
    except Exception as exc:                     # noqa: BLE001
        sources.append(source(f"structure {tf}", "structure", UNKNOWN, False, "FAULT", str(exc)[:120]))

    # 4 · EMA200 trend on the lane's timeframe — CONTEXT, router-supplied in
    # the fact pack (no service may import trend_context: a context must
    # never quietly become a gate, and this module is no exception)
    try:
        e = ((fp.get("ema200") or {}).get(tf) or {})
        label = str(e.get("label") or UNKNOWN)
        ok = e.get("label_state") == "TREND" and label in ("UP", "DOWN")
        d = BULLISH if label == "UP" else BEARISH if label == "DOWN" else NEUTRAL if label == "MIXED" else UNKNOWN
        sources.append(source(f"EMA200 {tf}", "ema", d, ok, f"{label} · {e.get('label_state')}",
                              (e.get("label_reason") or e.get("reason") or f"slope {e.get('slope')}")[:120],
                              why_not="" if ok else (
                                  ("EMA MIXED — not directional (price vs a flat EMA200)" if label == "MIXED" else
                                   f"trend {label} · label {e.get('label_state')}") if e else
                                  "no EMA context in this read (router-supplied)")))
    except Exception as exc:                     # noqa: BLE001
        sources.append(source(f"EMA200 {tf}", "ema", UNKNOWN, False, "FAULT", str(exc)[:120]))

    # 5 · news direction — validated evidence only; the convention is asserted, never counted
    try:
        from app.services.bias_card import current_bias

        nb = current_bias(db, symbol, now)
        validated = bool(nb.get("validated")) and nb.get("state") in DIRECTIONAL
        # v5.108 — the measured population behind the (still empty) registry, as numbers
        try:
            from app.services.direction_evidence import ledger as _ledger

            led = _ledger(db, symbol, now)
            measured = f" · measured n={led['n']} (floor {led['floor']})"
            led_line = led["line"]
        except Exception as exc:                 # noqa: BLE001
            measured, led_line = " · ledger FAULT", f"ledger fault: {type(exc).__name__}"
        sources.append(source("news direction (validated)", "news",
                              nb.get("state") if validated else UNKNOWN, validated,
                              f"{'VALIDATED' if validated else 'NOT VALIDATED'} · n={nb.get('evidence_n', 0)}{measured}",
                              (f"convention {nb.get('convention')} — asserted, not counted; "
                               if nb.get("convention") else "") + str(nb.get("reason") or "")[:140],
                              why_not="" if validated else f"no validated out-of-sample direction — {led_line}"))
        words["news_direction"] = nb.get("state") if validated else UNKNOWN
    except Exception as exc:                     # noqa: BLE001
        sources.append(source("news direction (validated)", "news", UNKNOWN, False, "FAULT", str(exc)[:120]))

    # 6 · macro pressure — v7's news-evidence-v1 row, as sent (build order 6, read side)
    try:
        scan = _news_evidence_scan(db, symbol)
        ne = scan["row"]
        if ne is None:
            if scan["scanned"] == 0:
                absent_why = f"no v7 decision rows for {symbol} at all — the bot has not spoken on this symbol"
            else:
                age = ((now - scan["newest_at"]).total_seconds() / 3600) if scan["newest_at"] else None
                if age is None:
                    absent_why = f"{scan['scanned']} v7 rows scanned, none carries news_evidence"
                elif age < -0.25:
                    # a wrong clock is corrupted data (A CLOCK NEEDS TWO WITNESSES): said, never corrected
                    absent_why = (f"{scan['scanned']} v7 rows scanned, newest stamped {-age:.1f}h IN THE FUTURE — a clock fault "
                                  "on the sender's stamp, not a reading; none carries news_evidence")
                else:
                    # v5.139 — READ FROM v7's OWN CODE (bot.py, 2026-10-14): the
                    # evidence record is attached AFTER the news gate, so a
                    # decision rejected earlier (grade, v4_rr, trust, structure,
                    # the news block itself) never carries it. Rows that carry
                    # the organ's siblings (`route`, `sensor_system`, written by
                    # the same v7 main) prove the running v7 HAS the organ; the
                    # absence is then the gate order, not a missing deploy.
                    sib = scan.get("siblings", 0)
                    if sib:
                        absent_why = (f"{scan['scanned']} v7 rows scanned, newest {age:.1f}h ago, none carries "
                                      f"news_evidence; {sib} carry route/sensor_system, so the running v7 has the "
                                      "organ — every one of these decisions was rejected BEFORE the news-evidence "
                                      "line (v7 attaches it only after the news gate); the organ speaks on the "
                                      "first decision that reaches that line")
                    else:
                        absent_why = (f"{scan['scanned']} v7 rows scanned, newest {age:.1f}h ago, none carries "
                                      "news_evidence and none carries route/sensor_system — the bot box runs a v7 "
                                      "without the organ, or its decisions predate it")
            sources.append(source("macro pressure (v7 news-evidence-v1)", "macro", UNKNOWN, False, "ABSENT",
                                  "no v7 row carries news_evidence yet", why_not=absent_why))
        else:
            try:
                as_of = aware(datetime.fromisoformat(str(ne.get("as_of")).replace("Z", "+00:00")))
                age_h = (now - as_of).total_seconds() / 3600
            except (TypeError, ValueError):
                as_of, age_h = None, None
            fresh = age_h is not None and 0 <= age_h <= NEWS_EVIDENCE_MAX_AGE_H
            counts = bool(ne.get("counts_for_alignment")) and fresh
            gate = ne.get("gate") or {}
            mode = gate.get("mode") if isinstance(gate, dict) else None
            macro = ne.get("macro") or {}
            sources.append(source("macro pressure (v7 news-evidence-v1)", "macro",
                                  str(ne.get("direction") or UNKNOWN), counts,
                                  f"{ne.get('engine', '?')} · gate mode {mode or '?'} · "
                                  f"{'fresh' if fresh else 'stale'}{'' if age_h is None else f' {age_h:.1f}h'}",
                                  (f"{macro.get('event', '')} {macro.get('event_class', '')} surprise "
                                   f"{macro.get('surprise', '?')} stance {macro.get('stance', '?')} "
                                   f"pressure {macro.get('symbol_pressure', '?')}").strip()[:140], as_of,
                                  why_not=("counts_for_alignment=false — shown as UNKNOWN, never dropped"
                                           if not ne.get("counts_for_alignment") else
                                           "" if fresh else "row older than 12h")))
    except Exception as exc:                     # noqa: BLE001
        sources.append(source("macro pressure (v7 news-evidence-v1)", "macro", UNKNOWN, False, "FAULT", str(exc)[:120]))

    # 7 · (retired) KOG external view — Shyam, 2026-10-03: "remove/disable KOG coverage rather than
    # trying to ingest an unclear external opinion source." The row is gone from the card; the
    # external table and its door remain as a record and count for nothing (v5.110).

    # v5.78 — TWO LAYERS, never one word. `current` says what is happening
    # (collected evidence: the news state, the KOG view as stated);
    # `sources[*].counted` says what has earned a count (validated,
    # fresh, for this lane). UNKNOWN in the count means "not proven";
    # it never means "nothing is known".
    current = {"news": None, "cot": None}
    try:
        from app.services.news_now import current_news_state

        current["news"] = current_news_state(db, symbol, now)
    except Exception as exc:                     # noqa: BLE001
        current["news"] = {"line": f"NEWS STATE: UNKNOWN — {str(exc)[:80]}", "state": UNKNOWN}
    # v5.109/v5.110 — CFTC positioning: numbers on the CURRENT layer, never a counted source, and
    # BACKGROUND evidence only: weekly data belongs to the swing lane, not to 5M/15M entry timing
    # (Shyam, 2026-10-03). On the faster lanes the absence is said, never left to silence.
    try:
        from app.services.cot import INSTRUMENTS as _COT_INSTRUMENTS, line as _cot_line

        if symbol in _COT_INSTRUMENTS:
            current["cot"] = ({"line": _cot_line(db, symbol, now), "lane": "swing"} if lane == "swing" else
                              {"line": "COT positioning: weekly background evidence — read on the swing lane, not an entry-timing input",
                               "lane": lane})
    except Exception as exc:                     # noqa: BLE001
        current["cot"] = {"line": f"COT: FAULT — {str(exc)[:80]}", "lane": lane}
    result = combine(sources)
    return {"rule": RULE, "symbol": symbol, "as_of": now, "lane": lane, "tf": tf,
            "sources": sources, "words": words, "current": current, "authority": AUTHORITY, **result}

#!/usr/bin/env python3
"""THE NRTR EAs' CLOSED PLANS, CUT BY WHAT THE EA ITSELF SAID WHEN IT ARMED THEM — read-only (25 Nov 2026).

Shyam's request, in his words: "For NQ-EA plans with an outcome, per plan kind, give wins / closed and win rate,
split by: direction with / against / neutral to h1_ctx; to h4_ctx; session; vol_regime; symbol; RADAR only:
radar_score in buckets; ea_version before 1.11.0 and from 1.11.0, from 1.11.0 also placed vs not placed. Show n in
every cell and mark cells under 100 as too small. Find on the first 80% of dates, confirm on the last 20%."

WHAT IT READS. `signals` (system NQ-EA: one row a plan, its payload the plan's LAST event) and `webhook_logs`
(every event the EA ever posted). Nothing is written.

THE ONE TRAP, AND HOW IT IS AVOIDED. A plan's row holds the context of its LAST event — the moment it closed. A
BUY that lost usually closes under a context that has turned BEARISH, so "against h1" read there would "explain"
the loss it was caused by. So h1 / h4 / volatility / session / radar score are taken from the plan's FIRST logged
event, and only when that event comes BEFORE the outcome (armed, placed, filled, scalp_open …). A plan whose first
logged event is already its ending has no pre-outcome context and is left out of those cuts — and counted.

WHAT A "WIN" IS HERE. The EA's own word: the price reached TP1 (a scalp: its TP) before the stop, on the EA's bar
record. It is a record of LEVELS, not of money (the order's target is TP2, the stop moves at +0.7R).

FIND / CONFIRM. Days are sorted; the first 80 % of them are FIND, the last 20 % CONFIRM. A cell is FOUND when, on
FIND, its 95 % interval lies wholly on one side of its plan kind's own win rate. It is CONFIRMED when, on CONFIRM,
the same holds on the same side. Many cells are tested: the report says how many, and how many FOUND would be
expected by chance alone. Nothing here is a rule, a gate or advice; a CONFIRMED cell is a proposal to its owner.

    docker compose exec -T app nice -n 19 python -m scripts.ea_context_cut
"""
from __future__ import annotations

import sys
from collections import defaultdict
from math import sqrt

SMALL = 100
ENDINGS = {"tp1", "sl", "false_break", "expired", "cancelled", "replaced", "closed_by_ea", "status"}
PLACED_EVENTS = {"placed", "scalp_open"}
WIN = {"reached TP1", "reached TP"}
LOSS = {"hit SL", "FALSE BREAK"}
DIMS = ("1 · direction with / against / neutral to the H1 context", "2 · direction with / against / neutral to the H4 context", "3 · session",
        "4 · volatility regime", "5 · symbol", "6 · radar score (RADAR only)", "7 · EA version, and placed or not")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def kind_of(plan_kind, grade, tf) -> str:
    kind = str(plan_kind or grade or "").upper()
    if kind == "QML" and str(tf or "") == "15":
        return "SWING QML"
    if kind == "PULLBACK" and str(tf or "") == "15":
        return "SWING PB"
    return kind or "UNKNOWN"


def side_word(direction, ctx) -> str:
    d, c = str(direction or "").upper(), str(ctx or "").upper()
    if c == "NEUTRAL":
        return "neutral"
    if c not in ("BULLISH", "BEARISH") or d not in ("BUY", "SELL"):
        return "not stated"
    return "with" if (d == "BUY") == (c == "BULLISH") else "against"


def version_tuple(v) -> tuple:
    out = []
    for part in str(v or "").split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        out.append(int(digits) if digits else 0)
    return tuple(out + [0, 0, 0])[:3]


def radar_bucket(score) -> str:
    try:
        s = int(float(score))
    except (TypeError, ValueError):
        return "not stated"
    return "6 or less" if s <= 6 else "7" if s == 7 else "8" if s == 8 else "9-10"


def build(plans: list[dict], first_events: dict, placed: set) -> dict:
    """Pure. `plans`: closed plans (keys signal_id, day, kind, win, direction, symbol, ea_version, magic).
    `first_events`: signal_id -> the plan's first logged event (keys event, h1_ctx, h4_ctx, session, vol_regime,
    radar_score). `placed`: signal_ids with a broker `placed` / `scalp_open` event."""
    days = sorted({p["day"] for p in plans})
    cut_i = max(1, int(len(days) * 0.8)) if days else 0
    find_days = set(days[:cut_i])
    cells: dict = defaultdict(lambda: {"F": [0, 0], "C": [0, 0]})     # (kind, dim, bucket) -> half -> [wins, closed]
    base: dict = defaultdict(lambda: {"F": [0, 0], "C": [0, 0]})
    cover = {"plans": len(plans), "with_pre_outcome_context": 0, "first_event_is_the_ending": 0, "no_logged_event": 0}

    def add(kind, dim, bucket, half, win):
        c = cells[(kind, dim, str(bucket))][half]
        c[0] += win
        c[1] += 1

    for p in plans:
        half = "F" if p["day"] in find_days else "C"
        kind, win = p["kind"], 1 if p["win"] else 0
        b = base[kind][half]
        b[0] += win
        b[1] += 1
        ev = first_events.get(p["signal_id"])
        pre = ev is not None and str(ev.get("event") or "") not in ENDINGS
        if ev is None:
            cover["no_logged_event"] += 1
        elif not pre:
            cover["first_event_is_the_ending"] += 1
        else:
            cover["with_pre_outcome_context"] += 1
            add(kind, DIMS[0], side_word(p["direction"], ev.get("h1_ctx")), half, win)
            add(kind, DIMS[1], side_word(p["direction"], ev.get("h4_ctx")), half, win)
            add(kind, DIMS[2], str(ev.get("session") or "not stated").upper(), half, win)
            add(kind, DIMS[3], str(ev.get("vol_regime") or "not stated").upper(), half, win)
            if kind == "RADAR":
                add(kind, DIMS[5], radar_bucket(ev.get("radar_score")), half, win)
        add(kind, DIMS[4], p["symbol"] or "not stated", half, win)
        new = version_tuple(p["ea_version"]) >= (1, 11, 0)
        magic = str(p.get("magic") or "not stated").split(".")[0]
        word = f"magic {magic} · " + ("before 1.11.0" if not new else
                                      "from 1.11.0 · " + ("placed" if p["signal_id"] in placed else "NOT placed"))
        add(kind, DIMS[6], word, half, win)
    return {"days": days, "find_until": days[cut_i - 1] if days else None, "confirm_from": days[cut_i] if cut_i < len(days) else None,
            "cells": dict(cells), "base": dict(base), "cover": cover}


def _rate(k: int, n: int) -> str:
    if n == 0:
        return "      -       n    0 too small"
    lo, hi = wilson(k, n)
    return f"{k:>5}/{n:<5} {100 * k / n:5.1f} % ({100 * lo:4.1f}-{100 * hi:4.1f})" + (" too small" if n < SMALL else "          ")


def verdict(cell: dict, base: dict) -> str:
    (fk, fn), (ck, cn) = cell["F"], cell["C"]
    (bfk, bfn), (bck, bcn) = base["F"], base["C"]
    if fn < SMALL:
        return "TOO SMALL"
    bf = bfk / bfn if bfn else 0.0
    lo, hi = wilson(fk, fn)
    side = 1 if lo > bf else -1 if hi < bf else 0
    if side == 0:
        return "no difference found"
    word = "FOUND " + ("ABOVE" if side > 0 else "BELOW") + " its kind"
    if cn < SMALL:
        return word + " · confirm half TOO SMALL"
    bc = bck / bcn if bcn else 0.0
    lo, hi = wilson(ck, cn)
    same = (lo > bc) if side > 0 else (hi < bc)
    return word + (" · CONFIRMED" if same else " · NOT CONFIRMED")


def render(r: dict) -> str:
    out = []
    c = r["cover"]
    out.append(f"NQ-EA plans with an outcome: {c['plans']} · days {len(r['days'])} · FIND = first 80 % of days, to {r['find_until']} "
               f"· CONFIRM = from {r['confirm_from']}")
    out.append(f"context taken BEFORE the outcome (the plan's first logged event): {c['with_pre_outcome_context']} · first logged "
               f"event is already the ending (left out of cuts 1-4 and 6): {c['first_event_is_the_ending']} · no logged event: "
               f"{c['no_logged_event']}")
    out.append("a WIN is the EA's own word: the price reached TP1 before the stop on its bar record — levels, not money")
    tested = found = confirmed = 0
    for kind in sorted(r["base"], key=lambda k: -(r["base"][k]["F"][1] + r["base"][k]["C"][1])):
        b = r["base"][kind]
        out.append("")
        out.append(f"=== {kind} · the kind's own rate — FIND {_rate(*b['F']).strip()} · CONFIRM {_rate(*b['C']).strip()}")
        for dim in DIMS:
            rows = sorted(((k[2], v) for k, v in r["cells"].items() if k[0] == kind and k[1] == dim),
                          key=lambda kv: -(kv[1]["F"][1] + kv[1]["C"][1]))
            if not rows:
                continue
            out.append(f"  -- {dim}")
            for bucket, cell in rows:
                word = verdict(cell, b)
                tested += 1 if cell["F"][1] >= SMALL else 0
                found += 1 if word.startswith("FOUND") else 0
                confirmed += 1 if word.endswith("· CONFIRMED") else 0
                out.append(f"     {bucket[:44]:<44} FIND {_rate(*cell['F'])} | CONFIRM {_rate(*cell['C'])} | {word}")
    out.append("")
    out.append(f"SELECTION, DISCLOSED: {tested} cells had 100 or more closed plans on FIND and were tested; about "
               f"{tested * 0.05:.0f} would be FOUND by chance alone at this interval; FOUND {found}; CONFIRMED {confirmed}. "
               f"A CONFIRMED cell is a proposal to the EA's owner, never a rule here.")
    return "\n".join(out)


def read(db) -> tuple[list[dict], dict, set]:
    from sqlalchemy import func

    from app.models.platform import WebhookLog
    from app.models.trading import Signal

    j = Signal.raw_payload
    keys = [j[k].as_string() for k in ("plan_kind", "tf", "plan_status", "symbol", "ea_version", "magic")]
    plans = []
    q = (db.query(Signal.signal_id, func.date(Signal.created_at), Signal.direction, Signal.symbol, Signal.grade, *keys)
         .filter(Signal.system == "NQ-EA").yield_per(5000))
    for sid, day, direction, symbol, grade, plan_kind, tf, plan_status, p_symbol, ea_version, magic in q:
        st = str(plan_status or "")
        if st not in WIN and st not in LOSS:
            continue
        plans.append({"signal_id": sid, "day": str(day)[:10], "kind": kind_of(plan_kind, grade, tf), "win": st in WIN,
                      "direction": direction, "symbol": str(p_symbol or symbol or ""), "ea_version": ea_version, "magic": magic})
    wanted = {p["signal_id"] for p in plans}
    w = WebhookLog.payload
    cols = [w[k].as_string() for k in ("signal_id", "event", "h1_ctx", "h4_ctx", "session", "vol_regime", "radar_score")]
    first, placed = {}, set()
    q = (db.query(WebhookLog.id, *cols)
         .filter(WebhookLog.endpoint == "/webhooks/brain/signal", w["system"].as_string() == "NQ-EA")
         .order_by(WebhookLog.id).yield_per(5000))
    for _id, sid, event, h1, h4, session, vol, score in q:
        if sid not in wanted:
            continue
        if sid not in first:
            first[sid] = {"event": event, "h1_ctx": h1, "h4_ctx": h4, "session": session, "vol_regime": vol, "radar_score": score}
        if str(event or "") in PLACED_EVENTS:
            placed.add(sid)
    return plans, first, placed


def main() -> int:
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        plans, first, placed = read(db)
    finally:
        db.close()
    print(render(build(plans, first, placed)))
    try:
        import app
        print(f"== read-only · platform {app.__version__} · end ==")
    except Exception:                                   # noqa: BLE001
        print("== read-only · end ==")
    return 0


if __name__ == "__main__":
    sys.exit(main())

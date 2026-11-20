"""🔮 TURNING POINT — THE TEST RECORD (v5.204): what the stored `tp_calls` rows say, and nothing newer.

Shyam, 2026-11-19: "I tried to make a forecast card, it stored some data — can you finish this."
The card was not left unfinished by accident. Its spec (brother-developer
`docs/TURNING_POINT_CARD_SPEC_2026-11-05.md`) put an offline skill test BEFORE any card, and that
test ended the project on 2026-11-06: NO ROBUST EDGE on GOLD 1h and SILVER 1h. By the Quant Lab Law
that is a successful end, and a forecast card built on a model that lost to the base rate would be a
stale-or-worse number dressed as a signal (Freshness Law).

So what CAN be finished is the record: the rows that were stored, read back by the SAME pure functions
the harness printed its report with (`skill_test.cell_report`), on a page. Every word here is
recomputed from rows on each load — no verdict is typed into this file — so a NEW population run later
under the same laws shows up here by itself, and an EDGE CANDIDATE would read as one.

What this is NOT: a forecast, a current reading, a card for today's market. Every row is a REPLAYED
historical bar (`kind=skill`); the page says so and shows no direction for now. Read-only: no write,
no commit, nothing dispatches, nothing reads this module but its router (Iron Rule 1).
"""
from __future__ import annotations

from datetime import datetime

from app.services.market_time import aware
from turning_point.config import FROZEN_HASH, QUESTION
from turning_point.models import TpCall
from turning_point.question import BOTTOM, DOWN, TOP, UP, hit
from turning_point.skill_test import HOLDOUT, SEARCH, cell_report, independent_rows

NO_RECORD, NO_EDGE, CANDIDATE, UNPROVEN = "NO RECORD", "NO ROBUST EDGE", "EDGE CANDIDATE", "UNPROVEN"
# 5.207: the holdout's answer is part of the cell's word. Before it, a candidate whose holdout had been spent and
# had said NO still read "EDGE CANDIDATE … the holdout decides" — one word carrying two facts (BTC 1h, 2026-11-20).
FAILED, HELD = "CANDIDATE FAILED ITS HOLDOUT", "CANDIDATE HELD ON ITS HOLDOUT"
SHADOW_DAYS = 14          # spec §6, P2: shadow calls for 14 days before any card
ROW_CAP = 400             # rows listed per cell; the count above the list is always the full count

AUTHORITY = ("research record — replayed history, scored by the frozen rule. A hypothesis generator at most "
             "(Evidence Authority); no gate, lane, engine, v7 or brain reads it")


def _segment(rows, tf: str) -> dict | None:
    """One segment of one cell through the harness's own report, plus the reference each Brier is read
    against: always answering the base rate scores base·(1−base) — computed, never the typed 0.25."""
    if not rows:
        return None
    rep = cell_report(rows, tf)
    base = rep.get("base") or {}
    kept = {r.id for r in independent_rows(rows, tf)}
    rep["points"] = len(rows)
    rep["brier_ref_down"] = base[DOWN] * (1 - base[DOWN]) if base else None
    rep["brier_ref_up"] = base[UP] * (1 - base[UP]) if base else None
    rep["first_as_of"], rep["last_as_of"] = aware(rows[0].as_of), aware(rows[-1].as_of)
    # v5.210 — what "one ATR" was in money on the newest replayed bar, from the row itself, so the page can say
    # which prices the question was about ("I do not understand what price they are talking about")
    rep["example"] = {"as_of": aware(rows[-1].as_of), "price": rows[-1].now_close, "atr": rows[-1].atr,
                      "down_at": rows[-1].now_close - rows[-1].atr, "up_at": rows[-1].now_close + rows[-1].atr}
    rep["rows"] = [{"as_of": aware(r.as_of), "p_down": r.p_down, "p_up": r.p_up, "p_range": r.p_range,
                    "word": r.word, "outcome": r.outcome, "hit": hit(r.word, r.outcome or ""),
                    "counted": r.id in kept, "note": r.note or ""} for r in rows[-ROW_CAP:]]
    rep["rows_hidden"] = max(0, len(rows) - ROW_CAP)
    return rep


def cell_word(report: dict | None) -> str:
    """One word for a segment, from its two word-cells. A candidate anywhere is named (it is the claim
    that needs the holdout); otherwise NO ROBUST EDGE needs at least one JUDGED word (n ≥ 20) — two thin
    words are UNPROVEN, never a clean bill and never a failure."""
    if not report or not report.get("words"):
        return NO_RECORD
    verdicts = [d["verdict"] for d in report["words"].values()]
    if any(v.startswith(CANDIDATE) for v in verdicts):
        return CANDIDATE
    if any(v.startswith(NO_EDGE) for v in verdicts):
        return NO_EDGE
    return UNPROVEN


def candidate_words(report: dict | None) -> list[str]:
    """Which words (TOP / BOTTOM) read EDGE CANDIDATE in one segment."""
    return [w for w, d in ((report or {}).get("words") or {}).items() if d["verdict"].startswith(CANDIDATE)]


def settle(search: dict | None, holdout: dict | None) -> tuple[str, list[str], list[str]]:
    """The cell's word once the holdout is counted: (word, candidates on search, of those confirmed).
    Confirmation is the SAME word clearing its floor on the holdout — a different word turning up there
    is a new claim on spent data, not a confirmation."""
    word = cell_word(search)
    cands = candidate_words(search)
    if word != CANDIDATE or holdout is None:
        return word, cands, []
    held = [w for w in cands if w in candidate_words(holdout)]
    return (HELD if held else FAILED), cands, held


def overall(cells: list[dict]) -> dict:
    """The page's headline, from the cells of THIS build's question only. Selection bias is disclosed
    with the count: any 'best' cell is the best of that many."""
    read = [c for c in cells if c["readable"]]
    n = len(read)
    if n == 0:
        return {"word": NO_RECORD, "why": "no stored row answers this build's question — nothing was tested, "
                                          "so nothing is known in either direction", "cells": 0}
    words = [c["word"] for c in read]
    held = [c for c in read if c["word"] == HELD]
    if held:
        names = ", ".join(f"{c['symbol']} {c['tf']}" for c in held)
        return {"word": f"{HELD} — SHADOW CALLS NEXT", "cells": n,
                "why": f"{names}: the same word cleared its noise floor on the search segment and again on the "
                       f"holdout. That opens {SHADOW_DAYS} days of stored shadow calls, not a card (best of {n} "
                       f"cell(s) examined)"}
    cand = [c for c in read if c["word"] == CANDIDATE]
    if cand:
        names = ", ".join(f"{c['symbol']} {c['tf']}" for c in cand)
        return {"word": f"{CANDIDATE} — NOT CONFIRMED", "cells": n,
                "why": f"{names}: the search segment clears its noise floor. A candidate is a claim to test, "
                       f"not a result: the holdout decides, once (best of {n} cell(s) examined)"}
    if NO_EDGE in words or FAILED in words:
        judged = sum(1 for w in words if w in (NO_EDGE, FAILED))
        failed = [c for c in read if c["word"] == FAILED]
        tail = ""
        if failed:
            names = ", ".join(f"{c['symbol']} {c['tf']}" for c in failed)
            tail = (f" {len(failed)} candidate(s) on search did not hold on the holdout ({names}) — with {n} "
                    f"cell(s) examined, about that many are expected from noise alone.")
        return {"word": NO_EDGE, "cells": n,
                "why": f"{judged} of {n} cell(s) examined carry a judged word (n ≥ 20) and none beats its base "
                       f"rate by more than sampling noise on data it had not seen.{tail} By the Quant Lab Law "
                       f"this is a successful end, not a failure to finish"}
    return {"word": UNPROVEN, "cells": n,
            "why": f"{n} cell(s) examined, no word has 20 independent points — n<20 is luck (Evidence Law)"}


def card_gate(cells: list[dict], shadow_n: int) -> dict:
    """Why there is, or is not, a forecast card — the spec's own gates read from rows."""
    confirmed = [c for c in cells if c["readable"] and c["word"] == HELD]
    steps = [
        {"name": "P1 search — a word beats its base rate by more than noise",
         "passed": any(c["readable"] and c.get("candidate_words") for c in cells)},
        {"name": "P1 holdout — the same word holds on the newest 20%, spent once", "passed": bool(confirmed)},
        {"name": f"P2 shadow — live calls stored for {SHADOW_DAYS} days, outcomes filled", "passed": False,
         "note": f"{shadow_n} shadow call(s) stored" if shadow_n else "never armed: no shadow call was ever stored"},
    ]
    failed = next((s for s in steps if not s["passed"]), None)
    return {"open": False, "steps": steps,
            "why": f"NO FORECAST CARD — stopped at: {failed['name']}" if failed else "gates passed"}


def record(db, now: datetime) -> dict:
    """Everything the page shows. One read of tp_calls; no write."""
    rows = db.query(TpCall).order_by(TpCall.as_of.asc()).all()
    real = [r for r in rows if r.sampler != "fake"]
    groups: dict[tuple, list] = {}
    for r in real:
        if r.kind == "skill":
            groups.setdefault((r.symbol, r.tf, r.model_repo, r.model_revision, r.config_hash), []).append(r)
    cells = []
    for (sym, tf, repo, rev, chash), rs in sorted(groups.items()):
        readable = chash == FROZEN_HASH      # another hash is another question: counted, never re-read
        search = _segment([r for r in rs if r.segment == SEARCH], tf) if readable else None
        holdout = _segment([r for r in rs if r.segment == HOLDOUT], tf) if readable else None
        word, cands, held = settle(search, holdout) if readable else ("OTHER QUESTION", [], [])
        cells.append({"symbol": sym, "tf": tf, "model_repo": repo, "model_revision": rev, "config_hash": chash,
                      "readable": readable, "rows": len(rs), "search": search, "holdout": holdout,
                      "word": word, "candidate_words": cands, "held_words": held,
                      "holdout_word": cell_word(holdout) if holdout else None,
                      "holdout_state": (f"SPENT ({holdout['points']} point(s))" if holdout else
                                        "NOT SPENT" if readable else "—"),
                      "computed_from": min(aware(r.created_at) for r in rs),
                      "computed_to": max(aware(r.created_at) for r in rs)})
    shadow = [r for r in real if r.kind in ("shadow", "live")]
    return {"as_of": now, "authority": AUTHORITY, "question": dict(QUESTION), "config_hash": FROZEN_HASH,
            "total_rows": len(rows), "real_rows": len(real), "fake_rows": len(rows) - len(real),
            "skill_rows": sum(c["rows"] for c in cells), "shadow_rows": len(shadow),
            "cells": cells, "overall": overall(cells), "gate": card_gate(cells, len(shadow)),
            "words": {"top": TOP, "bottom": BOTTOM}}

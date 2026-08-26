"""⚖️ DECISION LOG read models (v4.79).

Separate from v7_view on purpose: that module is the READ-ONLY MIRROR
of v7's own verdicts and is guarded against computing any statistic of
its own (a second calculation is a second, quietly different truth
about the same trades). THIS module computes — but only over the
platform's own observed population: mirrored signals and broker-
reported trades. It never touches a number v7 reported about itself;
v7's journal is the other population and the Friday review reads both.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.trading import Signal, Trade

def rejected_vs_traded(db: Session, symbol: str = "GOLD",
                       start=None, end=None) -> dict:
    """v4.79 — the DECISION LOG comparison (V7_AUTONOMY_PLAN.md, GOLD
    demo collection week 2026-08-24 → 2026-08-29): GOLD's REJECTED
    candidates beside GOLD's ACTUALLY-TRADED ones, cut by the log's
    dimensions, so Friday's RE-GATE / KEEP ENABLED decision reads from
    a table, never from P/L feelings.

    Populations, platform-side mirror only (v7's own journal is the
    OTHER population and this page never mixes them):
    - candidates: every mirrored v7 signal for the symbol in-window;
    - rejected:   status == rejected, with v7's own stated reason;
    - traded:     signals a broker Trade row joined by signal_id.
    Money is ACCOUNT MONEY (profit+commission+swap); R multiples live
    in v7's journal, not here — the column says so instead of faking
    one. MAE/MFE are not mirrored: UNKNOWN, never invented.
    Evidence Law on every cut: n under the floor decides nothing.
    """
    from datetime import datetime, timezone

    start = start or datetime(2026, 8, 24, tzinfo=timezone.utc)
    end = end or datetime(2026, 8, 30, tzinfo=timezone.utc)
    sigs = (db.query(Signal)
            .filter(Signal.system == "v7", Signal.symbol == symbol,
                    Signal.created_at >= start, Signal.created_at < end)
            .all())
    trades = {t.signal_id: t for t in
              (db.query(Trade)
               .filter(Trade.signal_id.in_([s.id for s in sigs] or [0]))
               .all())}

    def _dist_bucket(v):
        if not isinstance(v, (int, float)):
            return "UNKNOWN"
        return ("<=1 ATR" if v <= 1 else "1-2 ATR" if v <= 2
                else "2-3 ATR" if v <= 3 else ">3 ATR")

    def _ctx(s: Signal) -> dict:
        rp = s.raw_payload or {}
        t = trades.get(s.id)
        return {
            "grade": (s.grade or rp.get("grade") or "UNKNOWN") or "UNKNOWN",
            "session": ((t.session if t else None) or rp.get("session")
                        or "UNKNOWN").upper(),
            "dist": _dist_bucket(rp.get("entry_dist_atr")),
            "structure": (rp.get("structure") or rp.get("market_structure")
                          or "UNKNOWN"),
            "reason": ((s.reason or rp.get("rejection_reason") or "UNSTATED")
                       .strip()[:60] if s.status == "rejected" else None),
        }

    rejected = [s for s in sigs if s.status == "rejected"]
    traded = [s for s in sigs if s.id in trades]
    closed = [s for s in traded if trades[s.id].status == "closed"]

    def _money(s):
        t = trades[s.id]
        return (t.profit or 0.0) + (t.commission or 0.0) + (t.swap or 0.0)

    wins = sum(1 for s in closed if _money(s) > 0)
    summary = {
        "symbol": symbol, "window": {"start": start.isoformat(),
                                     "end": end.isoformat()},
        "candidates": len(sigs), "rejected": len(rejected),
        "traded": len(traded), "closed": len(closed), "wins": wins,
        "win_rate": round(wins / len(closed) * 100) if closed else None,
        "net_money": round(sum(_money(s) for s in closed), 2),
        "avg_rr": (round(sum(s.rr for s in sigs if s.rr) /
                         max(1, sum(1 for s in sigs if s.rr)), 2)
                   if any(s.rr for s in sigs) else None),
        "mae_mfe": "UNKNOWN — not mirrored; lives in v7's own journal",
        "floor_note": (None if len(closed) >= 20 else
                       f"{len(closed)} closed — under the n>=20 floor, "
                       f"this comparison DECIDES NOTHING yet (Evidence "
                       f"Law); it accrues toward Friday's review"),
    }

    cuts: dict[str, list] = {}
    for dim in ("grade", "session", "dist", "structure"):
        cells: dict[str, dict] = {}
        for s in sigs:
            key = _ctx(s)[dim]
            c = cells.setdefault(key, {"rejected": 0, "traded": 0,
                                       "closed": 0, "wins": 0, "money": 0.0})
            if s.status == "rejected":
                c["rejected"] += 1
            if s.id in trades:
                c["traded"] += 1
                if trades[s.id].status == "closed":
                    c["closed"] += 1
                    m = _money(s)
                    c["money"] = round(c["money"] + m, 2)
                    if m > 0:
                        c["wins"] += 1
        cuts[dim] = [{"value": k, **v} for k, v in
                     sorted(cells.items(), key=lambda kv: -kv[1]["traded"])]
    reasons: dict[str, int] = {}
    for s in rejected:
        r = _ctx(s)["reason"] or "UNSTATED"
        reasons[r] = reasons.get(r, 0) + 1
    return {"rule": "rejected-vs-traded-v1", "summary": summary,
            "cuts": cuts,
            "reject_reasons": sorted(reasons.items(), key=lambda kv: -kv[1]),
            "note": ("the Friday decision is RE-GATE or KEEP ENABLED, from "
                     "this table plus v7's own journal (two populations) — "
                     "never from P/L feelings")}

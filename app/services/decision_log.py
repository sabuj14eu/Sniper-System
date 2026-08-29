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


def runner_replay(db: Session, days: int = 30) -> dict:
    """v4.89 — RUNNER EVIDENCE COLLECTION (bot-session order, verbatim
    contract): for every eligible real position, replay the closed bars
    and compare A) the existing fixed-TP ladder against B) the
    structure-trailing runner. Everything here is COUNTERFACTUAL — a
    replayed exit is not an exit — and the report REFUSES to call the
    trail "better": it prints the numbers and the ceremony decides.

    Eligibility: a mirrored broker trade, CLOSED, with entry+SL+TP1,
    whose bars show TP1 traded AND >=2R favorable excursion. The replay
    walks the SAME classifier the live shadow uses (_runner_state), one
    closed bar at a time, no future information at any step.
    """
    from datetime import timedelta

    from app.models.trading import Candle
    from app.services.market_time import aware
    from app.models.user import utcnow
    from app.services.mgmt import _runner_state, shadow_trail_candidate

    since = utcnow() - timedelta(days=days)
    trades = (db.query(Trade)
              .filter(Trade.status == "closed",
                      Trade.open_time >= since)
              .order_by(Trade.open_time.asc()).all())
    rows, skipped = [], {"no_levels": 0, "no_bars": 0, "not_eligible": 0}
    for t in trades:
        entry, sl, tp1 = t.entry_price, t.sl, t.tp
        if not entry or not sl or not tp1 or t.open_time is None:
            skipped["no_levels"] += 1
            continue
        risk = abs(entry - sl)
        if not risk:
            skipped["no_levels"] += 1
            continue
        buy = t.direction == "BUY"
        end = aware(t.close_time) if t.close_time else utcnow()
        bars = (db.query(Candle.ts, Candle.high, Candle.low, Candle.close)
                .filter(Candle.symbol == t.symbol, Candle.tf == "15m",
                        Candle.ts >= aware(t.open_time), Candle.ts <= end)
                .order_by(Candle.ts.asc()).all())
        if len(bars) < 3:
            skipped["no_bars"] += 1
            continue

        def _r(px):
            return ((px - entry) if buy else (entry - px)) / risk

        # walk to eligibility: TP1 traded AND >=2R seen, closed bars only
        tp1_i, max_r = None, 0.0
        for i, b in enumerate(bars):
            fav = b.high if buy else b.low
            max_r = max(max_r, _r(fav))
            if tp1_i is None and ((b.high >= tp1) if buy else (b.low <= tp1)):
                tp1_i = i
            if tp1_i is not None and max_r >= 2.0:
                elig_i = i
                break
        else:
            skipped["not_eligible"] += 1
            continue

        # replay AFTER eligibility: classifier per bar, ratcheting trail,
        # hypothetical exit = trail touched, or reversal bar's close
        durations = {"TREND_CONTINUING": 0, "TREND_WEAKENING": 0,
                     "TREND_REVERSAL": 0}
        eff_stop, exit_px, exit_why = None, None, None
        post = bars[elig_i + 1:]
        mfe_after = max_r
        mae_after = _r(bars[elig_i].close)
        ev = {"TP1_REACHED": aware(bars[tp1_i].ts), "max_r": max_r}
        trail_path = []
        for b in post:
            step_now = aware(b.ts) + timedelta(minutes=15)
            # stop touched first (intra-bar), using the ratcheted trail
            if eff_stop is not None and (
                    (b.low <= eff_stop) if buy else (b.high >= eff_stop)):
                exit_px, exit_why = eff_stop, "TRAIL_TOUCHED"
                break
            st = _runner_state(db, t, t.direction, ev, step_now)
            state = st["state"] if st else "TREND_CONTINUING"
            durations[state] = durations.get(state, 0) + 1
            if state == "TREND_REVERSAL":
                exit_px, exit_why = b.close, "REVERSAL_CLOSE"
                break
            cand = shadow_trail_candidate(
                db, t, t.direction, entry, sl, ev, step_now,
                bars_n=3 if state == "TREND_WEAKENING" else 6)
            if cand:
                c = cand["candidate_sl"]
                eff_stop = (max(eff_stop, c) if buy else min(eff_stop, c)) \
                    if eff_stop is not None else c   # ratchet, never widen
                trail_path.append(c)
            fav = b.high if buy else b.low
            adv = b.low if buy else b.high
            mfe_after = max(mfe_after, _r(fav))
            mae_after = min(mae_after, _r(adv))
            ev = {"TP1_REACHED": ev["TP1_REACHED"],
                  "max_r": max(ev["max_r"], _r(fav))}
        if exit_px is None:                     # ran to the trade's close
            exit_px, exit_why = (t.exit_price or post[-1].close
                                 if post else bars[elig_i].close), "TRADE_CLOSED"
        runner_r = round(_r(exit_px), 2)
        fixed_r = round(_r(tp1), 2)
        rows.append({
            "ticket": t.ticket or str(t.id), "symbol": t.symbol,
            "direction": t.direction,
            "tp1_at": aware(bars[tp1_i].ts).isoformat(),
            "mfe_after_tp1_r": round(mfe_after, 2),
            "mae_after_tp1_r": round(mae_after, 2),
            "dur_continuing": durations["TREND_CONTINUING"],
            "dur_weakening": durations["TREND_WEAKENING"],
            "reversal_seen": durations["TREND_REVERSAL"] > 0
                             or exit_why == "REVERSAL_CLOSE",
            "trail_candidates": len(trail_path),
            "hyp_exit_px": exit_px, "hyp_exit_why": exit_why,
            "runner_r": runner_r, "fixed_r": fixed_r,
            "delta_r": round(runner_r - fixed_r, 2),
        })

    n = len(rows)
    def _med(xs):
        xs = sorted(xs)
        return xs[len(xs) // 2] if xs else None
    ext = [r["mfe_after_tp1_r"] - r["fixed_r"] for r in rows]
    report = {
        "n": n, "skipped": skipped,
        "additional_r": round(sum(r["delta_r"] for r in rows if r["delta_r"] > 0), 2),
        "r_given_back": round(sum(r["mfe_after_tp1_r"] - r["runner_r"]
                                  for r in rows), 2),
        "winners_protected": sum(1 for r in rows if r["delta_r"] >= 0),
        "winners_killed": sum(1 for r in rows if r["delta_r"] < 0),
        "net_delta_r": round(sum(r["delta_r"] for r in rows), 2),
        "avg_extension_r": round(sum(ext) / n, 2) if n else None,
        "median_extension_r": round(_med(ext), 2) if n else None,
        "max_extension_r": round(max(ext), 2) if n else None,
        "worst_drawdown_after_tp1_r": round(min((r["mae_after_tp1_r"]
                                                 for r in rows), default=0), 2),
        "profit_left_on_table_r": round(sum(r["mfe_after_tp1_r"] - r["runner_r"]
                                            for r in rows) / n, 2) if n else None,
    }
    verdict = ("CANNOT SEPARATE — n under the Evidence Law floor; this "
               "table decides NOTHING yet" if n < 20 else
               f"numbers only: net Δ {report['net_delta_r']}R over n={n} — "
               f"'better' is the ceremony's word, not this table's")
    return {"rule": "runner-replay-v1", "label": "COUNTERFACTUAL",
            "report": report, "rows": rows[:50], "verdict": verdict,
            "note": ("a replayed exit is not an exit: same classifier, same "
                     "closed bars, no future information at any step — and "
                     "no conclusion until replay + shadow sample + human "
                     "approval, per the final gate")}

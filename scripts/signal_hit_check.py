"""v5.39 — did the levels Pine PRINTED really get hit? Two witnesses, side
by side, never one inferred from the other.

WHY. Shyam asked "check bot print signal really hit". The platform had no
answer: `Signal.outcome` fills only when the brain posts it (the bot box's
P0 — journal outcomes never filled), and the frozen candle resolver
(`collector.resolve_detailed`) served lane observations only. This script
replays every signal's printed entry / SL / TP1 over the platform's own
CLOSED 15m candles (the reporter's feed, broker witness) and prints that
next to the EXECUTOR's word from the mirror (ticket, executor_status,
outcome, exit_reason). The two are compared, never merged:

  AGREE          both witnesses name the same end (TP1↔TP/win, SL↔SL/loss)
  DISAGREE       both spoke and named different ends — a FINDING to read
  ONE WITNESS    the candles spoke; the executor has not (no outcome yet,
                 or no reporter on that account — 52901228)
  NOT MEASURED   no closed 15m candles after the print, so the platform
                 cannot say — never "no fill"
  OPEN           inside the horizon, neither level touched yet

Candle verdicts are the lab's frozen rules: the entry must be TOUCHED
(limit semantics — a MARKET fill that ran away from the printed entry
reads NO-FILL here and the executor's ticket beside it says so; that pair
is exactly the disagreement worth reading), same-bar SL-first, R units,
no costs. Research evidence only: nothing here reaches an order.

Linux box: cd /srv/brotherbot && docker compose exec app python -m scripts.signal_hit_check
          … --days 14 --horizon-h 48 --all  (rejected prints too — the sensor fired either way)
"""
from __future__ import annotations

import sys
from collections import Counter
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.trading import Candle, Signal
from app.services.collector import resolve_detailed
from app.services.market_time import aware, closed_only
from app.services.soak import _executor_word, _is_backfill, soak_window

FEED_TF = "15m"
DEFAULT_HORIZON_H = 48
LOW_SAMPLE_N = 20            # Evidence Law: n<20 is luck, say so
AGREE, DISAGREE, ONE_WITNESS, NOT_MEASURED = "AGREE", "DISAGREE", "ONE WITNESS", "NOT MEASURED"
_TP_WORDS = ("tp", "take_profit", "takeprofit", "win", "tp1", "tp2", "profit")
_SL_WORDS = ("sl", "stop_loss", "stoploss", "loss", "stopped")


def _now():
    return datetime.now(timezone.utc)


def executor_end(word: dict) -> str:
    """The executor's own end, folded to TP / SL / '' — never guessed."""
    for key in ("outcome", "exit_reason"):
        v = str(word.get(key) or "").strip().lower()
        if not v:
            continue
        if v in _TP_WORDS or v.startswith("tp"):
            return "TP"
        if v in _SL_WORDS or v.startswith("sl"):
            return "SL"
    return ""


def compare(candle_outcome: str, exec_end: str, exec_ticket: str) -> str:
    if candle_outcome in ("NO_DATA", "INVALIDATED"):
        return NOT_MEASURED
    if not exec_end:
        return ONE_WITNESS
    if (candle_outcome, exec_end) in (("TP1", "TP"), ("SL", "SL")):
        return AGREE
    return DISAGREE


def check_signal(db, sig: Signal, now: datetime, horizon_h: int) -> dict:
    start = aware(sig.fired_at or sig.created_at)
    end = start + timedelta(hours=horizon_h)
    rows = closed_only(
        db.query(Candle).filter(Candle.symbol == sig.symbol, Candle.tf == FEED_TF,
                                Candle.ts > start, Candle.ts <= end)
        .order_by(Candle.ts.asc()).all(), FEED_TF, now)
    sources = sorted({r.source or "?" for r in rows})
    word = _executor_word(db, sig)
    out = {"signal_id": sig.signal_id, "system": sig.system, "symbol": sig.symbol,
           "direction": sig.direction, "status": sig.status, "printed_at": start,
           "entry": sig.entry, "sl": sig.sl, "tp1": sig.tp1, "bars": len(rows),
           "sources": sources, "backfill": _is_backfill(sig),
           "exec_ticket": word["ticket"], "exec_account": word["account"],
           "exec_status": word["status"], "exec_end": executor_end(word),
           "brain_outcome": sig.outcome or ""}
    if not (sig.direction in ("BUY", "SELL") and sig.entry and sig.sl and sig.tp1):
        out.update(candle_outcome="NO_LEVELS", r=None, verdict=NOT_MEASURED,
                   note="the print carries no entry/SL/TP1 — nothing to replay")
        return out
    if not rows:
        out.update(candle_outcome="NO_DATA", r=None, verdict=NOT_MEASURED,
                   note=f"no closed {FEED_TF} candles for {sig.symbol} after the print")
        return out
    res = resolve_detailed(sig.direction, sig.entry, sig.sl, sig.tp1, rows)
    outcome = res["outcome"]
    if outcome == "TIMEOUT" and now < end:
        outcome = "OPEN"                       # horizon still running — not a timeout
    out.update(candle_outcome=outcome, r=res["r"], mae_r=res["mae_r"], mfe_r=res["mfe_r"],
               time_to_fill_min=res["time_to_fill_min"],
               verdict=(compare(outcome, out["exec_end"], out["exec_ticket"])
                        if outcome not in ("OPEN", "NO-FILL") or out["exec_end"]
                        else ONE_WITNESS))
    if outcome == "NO-FILL" and out["exec_ticket"]:
        out["verdict"] = DISAGREE
        out["note"] = ("printed entry never touched on closed bars, yet the executor holds a "
                       "ticket — a market fill away from the printed level, or a level the "
                       "candles do not carry; read the ticket")
    else:
        out["note"] = ""
    return out


def run(db, now: datetime | None = None, days: int | None = None,
        horizon_h: int = DEFAULT_HORIZON_H, include_all: bool = False) -> dict:
    now = now or _now()
    if days:
        since, until, period = now - timedelta(days=days), now, f"trailing {days} days"
    else:
        w = soak_window(db, now)
        since, until, period = w["since"], w["until"], f"soak window ({w['state']})"
    q = (db.query(Signal)
         .filter(Signal.created_at >= since, Signal.created_at <= until)
         .order_by(Signal.created_at.asc()))
    sigs = q.all()
    if not include_all:
        sigs = [s for s in sigs if s.status in ("approved", "executed", "closed")]
    rows = [check_signal(db, s, now, horizon_h) for s in sigs]
    by_outcome = Counter(r["candle_outcome"] for r in rows)
    by_verdict = Counter(r["verdict"] for r in rows)
    fam = Counter()
    for r in rows:
        fam[(r["signal_id"].split("-")[0] if "-" in r["signal_id"] else r["system"],
             r["candle_outcome"])] += 1
    return {"now": now, "since": since, "until": until, "period": period, "horizon_h": horizon_h,
            "feed_tf": FEED_TF, "include_all": include_all, "rows": rows,
            "by_outcome": dict(by_outcome), "by_verdict": dict(by_verdict),
            "by_family": {f"{k[0]}:{k[1]}": v for k, v in sorted(fam.items())},
            "n": len(rows), "evidence": ("n<20 is luck" if len(rows) < LOW_SAMPLE_N else
                                         "n≥20 — judge nothing before ~100")}


def as_text(rep: dict) -> str:
    L = [f"SIGNAL HIT CHECK — {rep['period']} · {rep['since']:%Y-%m-%d %H:%M}Z → "
         f"{rep['until']:%Y-%m-%d %H:%M}Z · feed {rep['feed_tf']} closed bars · horizon "
         f"{rep['horizon_h']}h · {'all prints' if rep['include_all'] else 'approved/executed prints only'}",
         "two witnesses: candles (broker feed via reporter) | executor (mirror). Compared, never merged.",
         ""]
    hdr = (f"{'signal_id':<28} {'sym':<8} {'dir':<4} {'status':<9} {'entry':>10} {'sl':>10} "
           f"{'tp1':>10} {'bars':>4} {'candles':<9} {'r':>6} {'exec':<5} {'ticket':<11} {'verdict':<12}")
    L.append(hdr)
    for r in rep["rows"]:
        r_txt = "" if r["r"] is None else f"{r['r']:+.2f}"
        L.append(f"{r['signal_id'][:28]:<28} {r['symbol'][:8]:<8} {r['direction'] or '':<4} "
                 f"{r['status'][:9]:<9} {r['entry'] or 0:>10.5g} {r['sl'] or 0:>10.5g} "
                 f"{r['tp1'] or 0:>10.5g} {r['bars']:>4} {r['candle_outcome']:<9} "
                 f"{r_txt:>6} {r['exec_end'] or '·':<5} "
                 f"{r['exec_ticket'][:11] or '·':<11} {r['verdict']:<12}"
                 + (" backfill" if r["backfill"] else "") + (f"  ← {r['note']}" if r["note"] else ""))
    L += ["", f"n={rep['n']} ({rep['evidence']})",
          "candles: " + " · ".join(f"{k} {v}" for k, v in sorted(rep["by_outcome"].items())),
          "verdict: " + " · ".join(f"{k} {v}" for k, v in sorted(rep["by_verdict"].items())),
          "family : " + " · ".join(f"{k} {v}" for k, v in rep["by_family"].items()),
          "", "NO-FILL = printed entry never touched on closed bars (limit semantics); OPEN = horizon "
          "still running; NOT MEASURED = no candles, and absence is never a fill. This is research "
          "evidence — it gates nothing."]
    return "\n".join(L)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    days = int(argv[argv.index("--days") + 1]) if "--days" in argv else None
    horizon = int(argv[argv.index("--horizon-h") + 1]) if "--horizon-h" in argv else DEFAULT_HORIZON_H
    db = SessionLocal()
    try:
        print(as_text(run(db, days=days, horizon_h=horizon, include_all="--all" in argv)))
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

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
  CANNOT SEPARATE  SL and TP1 were both inside ONE 15m bar — this feed
                 cannot say which came first (v5.40)

v5.40, after the first run on the box: the horizon is counted in CLOSED
BARS (192 × 15m = 48 trading hours), not wall-clock — a Friday-evening
print used to "time out" with two bars on a closed market. And a THIRD
witness: the reporter's own trade row, joined by attribution-v1 (ticket
or comment, never symbol/direction), so a v7 close row without printed
levels is still measured by what the broker closed.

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
from app.models.trading import Candle, Signal, Trade
from app.services.collector import resolve_detailed
from app.services.market_time import aware, closed_only, session_of
from app.services.soak import _executor_word, _is_backfill, soak_window

FEED_TF = "15m"
DEFAULT_HORIZON_H = 48
BARS_PER_H = 4                                   # 15m bars
CANNOT_SEPARATE = "CANNOT SEPARATE"
LOW_SAMPLE_N = 20            # Evidence Law: n<20 is luck, say so
AGREE, DISAGREE, ONE_WITNESS, NOT_MEASURED = "AGREE", "DISAGREE", "ONE WITNESS", "NOT MEASURED"
_TP_WORDS = ("tp", "take_profit", "takeprofit", "win", "tp1", "tp2", "profit")
_SL_WORDS = ("sl", "stop_loss", "stoploss", "loss", "stopped")
_END_WORD = {"TP": "TP", "SL": "SL", "WIN": "TP", "LOSS": "SL"}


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


def broker_word(db, sig: Signal) -> dict:
    """The reporter's trade row joined to this print by attribution-v1
    (`Trade.signal_id` is SET only by ticket or comment, never by symbol).
    WIN / LOSS by the broker's own net (profit+commission+swap) on a CLOSED
    row; OPEN while open; '' when no row is joined. A joined row on ANOTHER
    symbol is a conflict (a stale FK after a deletion, or a wrong mapping)
    — refused as a witness and named in the note. Never inferred."""
    none = {"ticket": "", "login": "", "state": "", "net": None}
    conflicts = []
    for t in db.query(Trade).filter(Trade.signal_id == sig.id).order_by(Trade.id.asc()).all():
        if t.symbol and sig.symbol and t.symbol != sig.symbol:
            conflicts.append(f"trade {t.ticket} joined to this print is on {t.symbol}, not {sig.symbol}")
            continue
        login = t.account.login if t.account else ""
        if t.status != "closed":
            return {"ticket": t.ticket, "login": login, "state": "OPEN", "net": None}
        net = round((t.profit or 0.0) + (t.commission or 0.0) + (t.swap or 0.0), 2)
        return {"ticket": t.ticket, "login": login,
                "state": "WIN" if net > 0 else "LOSS" if net < 0 else "FLAT", "net": net}
    if conflicts:
        return {**none, "conflict": "; ".join(conflicts)}
    return none


def same_bar(direction: str, entry: float, sl: float, tp1: float, rows: list) -> bool:
    """True when the FIRST bar after the fill that touched a level touched
    BOTH. 15m bars carry no order inside them; the lab's SL-first rule is
    a convention, not an observation, and the verdict must say so."""
    filled = False
    for c in rows:
        if not filled:
            filled = c.low <= entry if direction == "BUY" else c.high >= entry
            if not filled:
                continue
        hit_sl = c.low <= sl if direction == "BUY" else c.high >= sl
        hit_tp = c.high >= tp1 if direction == "BUY" else c.low <= tp1
        if hit_sl or hit_tp:
            return hit_sl and hit_tp
    return False


def _num(v):
    try:
        return float(v) if v not in ("", None) else None
    except (TypeError, ValueError):
        return None


def close_placement(direction: str, entry, sl, tp1, close) -> str:
    """Where the executor's close_price sits against the PRINTED levels:
    AT_TP1 / AT_SL (within 10% of the risk), BETWEEN, BEYOND_TP, BEYOND_SL,
    '' when any number is missing. A reading, never a verdict."""
    if close is None or not (direction in ("BUY", "SELL") and entry and sl and tp1):
        return ""
    risk = abs(float(entry) - float(sl))
    if risk <= 0:
        return ""
    tol = 0.1 * risk
    if abs(close - float(tp1)) <= tol:
        return "AT_TP1"
    if abs(close - float(sl)) <= tol:
        return "AT_SL"
    beyond_tp = close > float(tp1) if direction == "BUY" else close < float(tp1)
    beyond_sl = close < float(sl) if direction == "BUY" else close > float(sl)
    return "BEYOND_TP" if beyond_tp else "BEYOND_SL" if beyond_sl else "BETWEEN"


def compare(candle_outcome: str, exec_end: str, exec_ticket: str) -> str:
    if candle_outcome in ("NO_DATA", "INVALIDATED"):
        return NOT_MEASURED
    if not exec_end:
        return ONE_WITNESS
    if (candle_outcome, exec_end) in (("TP1", "TP"), ("SL", "SL")):
        return AGREE
    return DISAGREE


def check_signal(db, sig: Signal, now: datetime, horizon_h: int, loaded=None) -> dict:
    start = aware(sig.fired_at or sig.created_at)
    max_bars = horizon_h * BARS_PER_H
    # v5.257 — `loaded` is the symbol's bars already read once for the state-at-print cut (`_SymbolBars`): the
    # first `max_bars` bars after the print are cut from it instead of being read again for every signal. Used
    # only where that list is known to hold them (`run` decides); the read below is the rule and stays.
    after = loaded.after(start, max_bars) if loaded is not None else None
    if after is None:
        after = (db.query(Candle).filter(Candle.symbol == sig.symbol, Candle.tf == FEED_TF,
                                         Candle.ts > start)
                 .order_by(Candle.ts.asc()).limit(max_bars).all())
    rows = closed_only(after, FEED_TF, now)
    exhausted = len(rows) >= max_bars
    sources = sorted({r.source or "?" for r in rows})
    word = _executor_word(db, sig)
    broker = broker_word(db, sig)
    exec_end = executor_end(word)
    xsl, xtp, xclose = _num(word["exec_sl"]), _num(word["exec_tp"]), _num(word["close_price"])
    # the second witness: the executor's word first; the broker's closed
    # row when the executor has not spoken (each named for what it is)
    witness2 = exec_end or _END_WORD.get(broker["state"], "")
    witness2_who = "executor" if exec_end else ("broker" if witness2 else "")
    from app.services.brain_door import is_shadow as _is_shadow

    out = {"signal_id": sig.signal_id, "system": sig.system, "symbol": sig.symbol,
           "shadow": _is_shadow(sig.raw_payload),      # v5.256 — witnessed by the brain, not refused on merit
           "direction": sig.direction, "status": sig.status, "printed_at": start,
           "session": session_of(start), "entry_touched": None, "tp2_hit": None, "tp2": sig.tp2,
           "entry": sig.entry, "sl": sig.sl, "tp1": sig.tp1, "bars": len(rows),
           "max_bars": max_bars, "sources": sources, "backfill": _is_backfill(sig),
           "exec_ticket": word["ticket"], "exec_account": word["account"],
           "exec_status": word["status"], "exec_end": exec_end,
           "exec_sl": xsl, "exec_tp": xtp, "close_price": xclose,
           "close_at": close_placement(sig.direction, sig.entry, sig.sl, sig.tp1, xclose),
           "exec_candle_outcome": "",
           "broker_ticket": broker["ticket"], "broker_login": broker["login"],
           "broker_state": broker["state"], "broker_net": broker["net"],
           "witness2": witness2, "witness2_who": witness2_who,
           "brain_outcome": sig.outcome or "", "r": None,
           "note": broker.get("conflict", "")}
    if not (sig.direction in ("BUY", "SELL") and sig.entry and sig.sl and sig.tp1):
        out.update(candle_outcome="NO_LEVELS", verdict=NOT_MEASURED,
                   note=("no entry/SL/TP1 on the print — nothing to replay; the broker column "
                         "is this row's only witness" if broker["state"] else
                         "no entry/SL/TP1 on the print — nothing to replay"))
        return out
    if not rows:
        if now < start + timedelta(hours=horizon_h):
            out.update(candle_outcome="OPEN", verdict="OPEN",
                       note="no closed bar yet (fresh print, or the market is closed)")
        else:
            out.update(candle_outcome="NO_DATA", verdict=NOT_MEASURED,
                       note=f"no closed {FEED_TF} candles for {sig.symbol} in {horizon_h}h after the print")
        return out
    res = resolve_detailed(sig.direction, sig.entry, sig.sl, sig.tp1, rows)
    outcome = res["outcome"]
    out["entry_touched"] = res["time_to_fill_min"] is not None          # v5.78 — the fill is a fact of its own
    if sig.tp2:                                                          # v5.78 — TP2 replayed on its own (SL-first)
        t2 = resolve_detailed(sig.direction, sig.entry, sig.sl, sig.tp2, rows)
        out["tp2_hit"] = t2["outcome"] == "TP1"
    if xsl and xtp:
        # v5.42 — like with like: the executor's PLACED levels replayed too,
        # so a DISAGREE can be read as ladder-vs-print rather than a fault.
        xres = resolve_detailed(sig.direction, sig.entry, xsl, xtp, rows)
        out["exec_candle_outcome"] = xres["outcome"]
    if outcome == "TIMEOUT" and not exhausted:
        outcome = "OPEN"                       # horizon counted in bars, still running
    if outcome == "NO-FILL" and not exhausted and not out["exec_ticket"]:
        outcome = "OPEN"                       # the entry may still be touched
    out.update(candle_outcome=outcome, r=res["r"], mae_r=res["mae_r"], mfe_r=res["mfe_r"],
               time_to_fill_min=res["time_to_fill_min"])
    if outcome in ("TP1", "SL") and same_bar(sig.direction, sig.entry, sig.sl, sig.tp1, rows):
        out.update(candle_outcome=outcome, verdict=CANNOT_SEPARATE,
                   note=(f"SL and TP1 both inside one {FEED_TF} bar — the feed cannot order them; "
                         f"the lab's SL-first convention says {outcome}"
                         + (f", the {witness2_who} says {witness2}" if witness2 else "")))
        return out
    if outcome == "OPEN":
        out["verdict"] = "OPEN"
    elif outcome == "NO-FILL" and (out["exec_ticket"] or broker["ticket"]):
        out["verdict"] = DISAGREE
        out["note"] = ("printed entry never touched on closed bars, yet a ticket exists — a market "
                       "fill away from the printed level, or a level the candles do not carry; "
                       "read the ticket")
    elif outcome in ("NO-FILL", "TIMEOUT") and not witness2:
        out["verdict"] = ONE_WITNESS
    else:
        out["verdict"] = compare(outcome, witness2, out["exec_ticket"])
        if (out["verdict"] == DISAGREE and out["exec_candle_outcome"]
                and compare(out["exec_candle_outcome"], witness2, out["exec_ticket"]) == AGREE):
            out["verdict"] = AGREE
            out["note"] = (f"printed levels say {outcome}, the executor's placed levels "
                           f"(exec_sl {xsl}, exec_tp {xtp}) replay to {out['exec_candle_outcome']} "
                           f"and the {witness2_who} says {witness2}: ladder vs print, not a fault")
    return out


def _cell(rows: list) -> dict:
    tp = [r["r"] for r in rows if r["candle_outcome"] == "TP1" and r["r"] is not None]
    sl = [r for r in rows if r["candle_outcome"] == "SL"]
    decided = len(tp) + len(sl)
    return {"n": len(rows), "decided": decided, "tp1": len(tp), "sl": len(sl),
            "touched": sum(1 for r in rows if r.get("entry_touched")),
            "never_touched": sum(1 for r in rows if r["candle_outcome"] == "NO-FILL"),
            "tp2": sum(1 for r in rows if r.get("tp2_hit")),
            "tp2_printed": sum(1 for r in rows if r.get("tp2")),
            "late": sum(1 for r in rows if r.get("late")),
            "open": sum(1 for r in rows if r["candle_outcome"] == "OPEN"),
            "not_measured": sum(1 for r in rows if r["candle_outcome"] in ("NO_DATA", "NO_LEVELS")),
            "win_pct": round(100 * len(tp) / decided) if decided else None,
            "net_r": round(sum(tp) - len(sl), 2),
            "law": "n<20 is luck" if decided < LOW_SAMPLE_N else "n≥20; judge ~100"}


def family_of(r: dict) -> str:
    sid = r["signal_id"]
    if sid.startswith("v7-"):
        return "v7"
    return sid.split("-")[0] if "-" in sid else r["system"]


def _state_at(bars_sym: list, start: datetime, entry) -> tuple[str, dict, dict]:
    """v5.81 — the market state on the closed bars BEFORE the print, and
    whether the print was LATE (entry within 1 ATR of an impulse extreme
    ≤ 8 bars old). A measurement on the print, so the evidence can be cut
    by it; never a refusal."""
    from app.services.market_state import BASELINE_BARS, compute, late_for_entry

    before = [b for b in bars_sym if aware(b.ts) + timedelta(minutes=15) <= start][-BASELINE_BARS:]
    st = compute(before, start, "15m")
    return st["state"], st, late_for_entry(st, entry)


class _SymbolBars:
    """v5.257 — one symbol's 15m bars for the state-at-print cut, with its numbers worked out ONCE.

    `_state_at` asked `market_state.compute` for every signal; on 6 Dec 2026 `hits-14` took 4,741 s on the box
    for 8,446 signals and a profile of this file put 97 % of the time there. The answer for a print depends only
    on which bars had closed before it, so (a) prints inside one bar share one answer and (b) each answer is read
    from plain numbers (`market_state.Series`) instead of 53,000 calls through the candle objects.

    NOT A NEW RULE: `state_at` returns what `_state_at` returns for the same print (held by
    tests/test_hit_check_speed_5257.py). If the numbers cannot be built (a bar with no price), `series` is None
    and the caller uses `_state_at` as before."""

    def __init__(self, bars: list, loaded_from: datetime | None = None):
        from app.services.market_state import Series

        self.bars = bars
        self.loaded_from = loaded_from                   # the list holds every bar from here on (None = not said)
        self.opened_at = [aware(b.ts) for b in bars]
        self.closed_at = [t + timedelta(minutes=15) for t in self.opened_at]
        self.memo: dict = {}
        try:
            self.series = Series(bars)
        except (TypeError, ValueError):
            self.series = None

    def after(self, start: datetime, max_bars: int) -> list | None:
        """The first `max_bars` bars that OPEN after `start` (the hit check's own read: `ts > start`, oldest
        first), or None when this list cannot answer — the print is older than the first bar it holds."""
        from bisect import bisect_right

        if self.loaded_from is None or start < self.loaded_from:
            return None
        i = bisect_right(self.opened_at, start)
        return self.bars[i:i + max_bars]

    def state_at(self, start: datetime, entry) -> tuple[str, dict, dict]:
        from bisect import bisect_right

        from app.services.market_state import BASELINE_BARS, compute_series, late_for_entry

        if self.series is None:
            return _state_at(self.bars, start, entry)
        hi = bisect_right(self.closed_at, start)             # the bars whose close is at or before the print
        st = self.memo.get(hi)
        if st is None:
            st = self.memo[hi] = compute_series(self.series, max(0, hi - BASELINE_BARS), hi, start, "15m")
        return st["state"], st, late_for_entry(st, entry)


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
    # v5.81 — one candle read per symbol for the state-at-print cut
    # v5.257 — and that one read also serves each signal's own replay bars, where it holds them: the list stops
    # at `until`, so it is complete for the replay only when nothing later can be a CLOSED bar (`until` is now).
    # In a finished soak window bars after `until` exist and are read per signal, exactly as before.
    bars_by_sym: dict[str, _SymbolBars] = {}
    replay_from_list = aware(until) >= aware(now)
    rows = []
    for s in sigs:
        sym = s.symbol
        if sym not in bars_by_sym:
            first = since - timedelta(days=60)
            bars_by_sym[sym] = _SymbolBars(db.query(Candle)
                                           .filter(Candle.symbol == sym, Candle.tf == "15m",
                                                   Candle.ts >= first, Candle.ts <= until)
                                           .order_by(Candle.ts.asc()).all(), aware(first))
        r = check_signal(db, s, now, horizon_h, bars_by_sym[sym] if replay_from_list else None)
        rows.append(r)
        state, st, late = bars_by_sym[sym].state_at(r["printed_at"], s.entry)
        r["market_state"] = state
        r["late"] = late.get("late")
        r["late_why"] = late.get("why", "")
        r["state_reason"] = st.get("reason", "")[:140]
    by_outcome = Counter(r["candle_outcome"] for r in rows)
    by_verdict = Counter(r["verdict"] for r in rows)
    fams = sorted({family_of(r) for r in rows})
    cells = {}
    for f in fams:
        fr = [r for r in rows if family_of(r) == f]
        cells[f] = {"all": _cell(fr),
                    "approved": _cell([r for r in fr if r["status"] in ("approved", "executed", "closed")]),
                    "rejected": _cell([r for r in fr if r["status"] == "rejected" and not r.get("shadow")]),
                    "shadow witness": _cell([r for r in fr if r.get("shadow")]),
                    "BUY": _cell([r for r in fr if r["direction"] == "BUY"]),
                    "SELL": _cell([r for r in fr if r["direction"] == "SELL"]),
                    **{ses: _cell([r for r in fr if r["session"] == ses]) for ses in ("LONDON", "NEW YORK", "ASIA")},
                    **{f"state {st}": _cell([r for r in fr if r.get("market_state") == st]) for st in ("NORMAL", "HIGH", "EXTREME", "UNKNOWN")},
                    "LATE": _cell([r for r in fr if r.get("late")])}
    cells["ALL"] = {"all": _cell(rows),
                    **{f"state {st}": _cell([r for r in rows if r.get("market_state") == st]) for st in ("NORMAL", "HIGH", "EXTREME", "UNKNOWN")},
                    "LATE": _cell([r for r in rows if r.get("late")]),
                    **{ses: _cell([r for r in rows if r["session"] == ses]) for ses in ("LONDON", "NEW YORK", "ASIA")},
                    "approved": _cell([r for r in rows if r["status"] in ("approved", "executed", "closed")]),
                    "rejected": _cell([r for r in rows if r["status"] == "rejected" and not r.get("shadow")]),
                    "shadow witness": _cell([r for r in rows if r.get("shadow")]),
                    "BUY": _cell([r for r in rows if r["direction"] == "BUY"]),
                    "SELL": _cell([r for r in rows if r["direction"] == "SELL"])}
    tot = _cell(rows)
    population = (f"{'every print heard' if include_all else 'approved/executed prints heard'} by the "
                  f"platform {since:%d %b %H:%M}–{until:%d %b %H:%M} UTC (Signal.created_at), replayed over "
                  f"closed {FEED_TF} candles from the print time, {horizon_h}h in bars, lab rules "
                  f"(entry touched = fill, same-bar SL-first, no costs); TP2 replayed on its own; "
                  f"session = the print's UTC session (Asia 21–07, London 07–13, New York 13–21)")
    return {"now": now, "since": since, "until": until, "period": period, "horizon_h": horizon_h,
            # v5.128 — the page is a JSON snapshot; the span is formatted here (append-only)
            "since_label": since.strftime("%d %b %H:%M"), "until_label": until.strftime("%d %b %H:%M"),
            "feed_tf": FEED_TF, "include_all": include_all, "rows": rows,
            "totals": {"printed": tot["n"], "entry_touched": tot["touched"], "never_touched": tot["never_touched"],
                       "sl": tot["sl"], "tp1": tot["tp1"], "tp2": tot["tp2"], "tp2_printed": tot["tp2_printed"],
                       "open": tot["open"], "not_measured": tot["not_measured"]},
            "population": population,
            "by_outcome": dict(by_outcome), "by_verdict": dict(by_verdict), "cells": cells,
            "n": len(rows), "evidence": ("n<20 is luck" if len(rows) < LOW_SAMPLE_N else
                                         "n≥20 — judge nothing before ~100")}


def _n9(v) -> str:
    return "·" if v is None else f"{v:.5g}"


def _broker_txt(r: dict) -> str:
    if not r["broker_state"]:
        return "·"
    net = "" if r["broker_net"] is None else f" {r['broker_net']:+.2f}"
    return f"{r['broker_state']}{net}"[:14]


def _cells_txt(cells: dict) -> list[str]:
    L = [f"{'family':<8} {'cut':<14} {'n':>3} {'touch':>5} {'nofill':>6} {'dec':>4} {'TP1':>4} {'TP2':>4} {'SL':>4} {'late':>4} {'win%':>5} {'netR':>7}  law"]
    for fam, cuts in cells.items():
        for cut, c in cuts.items():
            if c["n"] == 0:
                continue
            L.append(f"{fam:<8} {cut:<14} {c['n']:>3} {c['touched']:>5} {c['never_touched']:>6} {c['decided']:>4} "
                     f"{c['tp1']:>4} {c['tp2']:>4} {c['sl']:>4} {c.get('late', 0):>4} "
                     f"{'' if c['win_pct'] is None else c['win_pct']:>5} {c['net_r']:>+7.2f}  {c['law']}")
    return L


def as_text(rep: dict) -> str:
    L = [f"SIGNAL HIT CHECK — {rep['period']} · {rep['since']:%Y-%m-%d %H:%M}Z → "
         f"{rep['until']:%Y-%m-%d %H:%M}Z · feed {rep['feed_tf']} closed bars · horizon "
         f"{rep['horizon_h']}h · {'all prints' if rep['include_all'] else 'approved/executed prints only'}",
         "witnesses: candles (reporter feed, printed levels replayed) | executor (mirror) | broker "
         "(reporter trade row joined by attribution-v1). Compared, never merged.",
         ""]
    hdr = (f"{'signal_id':<28} {'sym':<8} {'dir':<4} {'status':<9} {'entry':>10} {'sl':>10} "
           f"{'tp1':>10} {'bars':>4} {'candles':<9} {'r':>6} {'exec':<5} {'ticket':<11} "
           f"{'xsl':>9} {'xtp':>9} {'close@':<9} {'broker':<14} {'verdict':<15}")
    L.append(hdr)
    for r in rep["rows"]:
        r_txt = "" if r["r"] is None else f"{r['r']:+.2f}"
        L.append(f"{r['signal_id'][:28]:<28} {r['symbol'][:8]:<8} {r['direction'] or '':<4} "
                 f"{r['status'][:9]:<9} {r['entry'] or 0:>10.5g} {r['sl'] or 0:>10.5g} "
                 f"{r['tp1'] or 0:>10.5g} {r['bars']:>4} {r['candle_outcome']:<9} "
                 f"{r_txt:>6} {r['exec_end'] or '·':<5} "
                 f"{r['exec_ticket'][:11] or '·':<11} "
                 f"{_n9(r['exec_sl']):>9} {_n9(r['exec_tp']):>9} {r['close_at'] or '·':<9} "
                 f"{_broker_txt(r):<14} {r['verdict']:<15} {r.get('market_state', '·'):<8}{' LATE' if r.get('late') else ''}"
                 + (" backfill" if r["backfill"] else "") + (f"  ← {r['note']}" if r["note"] else ""))
    t = rep["totals"]
    L += ["", f"TOTALS — printed levels {t['printed']} · entries touched {t['entry_touched']} · never touched "
              f"{t['never_touched']} · SL hit {t['sl']} · TP1 hit {t['tp1']} · TP2 hit {t['tp2']} (of "
              f"{t['tp2_printed']} prints with a TP2) · still open {t['open']} · not measured {t['not_measured']}",
          f"POPULATION — {rep['population']}",
          "", f"n={rep['n']} ({rep['evidence']})",
          "candles: " + " · ".join(f"{k} {v}" for k, v in sorted(rep["by_outcome"].items())),
          "verdict: " + " · ".join(f"{k} {v}" for k, v in sorted(rep["by_verdict"].items())),
          "", "BY FAMILY × CUT (candle witness; win% over decided TP1+SL rows; netR = ΣTP1 R − SL count):",
          *_cells_txt(rep["cells"]),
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

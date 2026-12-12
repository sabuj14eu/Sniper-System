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
from app.services.market_time import TF_SECONDS, aware, closed_only, session_of
from app.services.soak import _executor_word, _is_backfill, soak_window

FEED_TF = "15m"
DEFAULT_HORIZON_H = 48
BARS_PER_H = 4                                   # 15m bars
CANNOT_SEPARATE = "CANNOT SEPARATE"
RULE, OLD_RULE = "hit-replay-v2", "hit-replay-v1"
FINE_TFS = (("1m", 1), ("5m", 5))                # tried in this order; 15m is the floor
# a fine feed is THERE for a 15m bar's quarter of an hour when it holds at least this many closed bars in it
FINE_NEED = {"1m": 12, "5m": 3}
# v5.258 — a cut of its own for prints whose sender says the order never filled. "approved" on this report is the
# row's status approved / executed / closed; for the EA arms that means THE EA SAYS IT FILLED. A pending or
# cancelled plan is in neither that cut nor "rejected", yet the candles can still "fill" it — a trade that never
# existed. On 6 Dec 2026 that hidden group read 43.7 % against 35.5 % and looked like a finding.
# Two honest clocks differ by a moment; a stamp is called wrong only when it is later than the hearing by more than
# this. The EA's stamps are whole hours out; the platform's and TradingView's clocks agree to within seconds.
CLOCK_JITTER_S = 60
NOT_FILLED = ("pending", "cancelled")
NOT_FILLED_CUT = "never filled (pending / cancelled)"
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


def broker_word(db, sig: Signal, trades=None) -> dict:
    """The reporter's trade row joined to this print by attribution-v1
    (`Trade.signal_id` is SET only by ticket or comment, never by symbol).
    WIN / LOSS by the broker's own net (profit+commission+swap) on a CLOSED
    row; OPEN while open; '' when no row is joined. A joined row on ANOTHER
    symbol is a conflict (a stale FK after a deletion, or a wrong mapping)
    — refused as a witness and named in the note. Never inferred."""
    none = {"ticket": "", "login": "", "state": "", "net": None}
    conflicts = []
    if trades is None:                 # v5.258 — `trades`: this print's rows already read with everyone else's
        trades = db.query(Trade).filter(Trade.signal_id == sig.id).order_by(Trade.id.asc()).all()
    for t in trades:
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


def replay_clock(sig) -> tuple[datetime, str, str, float | None]:
    """hit-replay-v2 — WHEN the replay starts: (start, clock word, note, seconds the fire time is ahead).

    The sender's own fire time, unless it is LATER than the time the platform heard the print (by more than
    CLOCK_JITTER_S: two honest clocks differ by a moment). A print cannot
    fire after it was heard, so such a stamp is wrong whatever the cause, and the heard time (the platform's own
    clock, never before the truth by more than the delivery) is used instead. NO OFFSET IS GUESSED: nothing is
    subtracted from the sender's stamp. Measured on the box, 6 Dec 2026: 8,134 of 8,150 NQ-EA prints carried a
    fire time exactly 2 h after they were heard (broker server time sent as UTC — audit EA-03 / DB-16), and the
    old rule replayed every one of them from two hours after the print."""
    heard = aware(sig.created_at) if sig.created_at else None
    fired = aware(sig.fired_at) if sig.fired_at else None
    if fired is None:
        return heard, "HEARD", "no fire time on the print: replayed from the time the platform heard it", None
    if heard is not None and (fired - heard).total_seconds() > CLOCK_JITTER_S:
        ahead = (fired - heard).total_seconds()
        gap = f"{ahead / 3600:.1f} h" if ahead >= 3600 else f"{ahead:.0f} s"
        return heard, "HEARD", (f"the sender's fire time ({fired:%d %b %H:%M:%S} UTC) is {gap} AFTER the platform heard the "
                                f"print ({heard:%d %b %H:%M:%S} UTC) — impossible, so the heard time is used"), ahead
    return fired, "FIRED", "", None


class _Lite:
    """One closed 1m / 5m bar, made only when the replay reaches it."""
    __slots__ = ("e", "high", "low", "close")

    def __init__(self, e, high, low, close):
        self.e, self.high, self.low, self.close = e, high, low, close

    @property
    def ts(self) -> datetime:
        return datetime.fromtimestamp(self.e, timezone.utc)


class _Slice:
    """The bars of one fine feed after one print, as the frozen replay wants them (iterable, [0], [-1], len) —
    read from plain numbers bar by bar, and it remembers how far the last reader got (`read`)."""

    def __init__(self, feed, i: int, j: int):
        self.f, self.i, self.j, self.read = feed, i, j, 0

    def __len__(self):
        return self.j - self.i

    def __getitem__(self, k: int):
        k = self.j + k if k < 0 else self.i + k
        if not self.i <= k < self.j:
            raise IndexError(k)
        f = self.f
        return _Lite(f.t[k], f.h[k], f.lo[k], f.c[k])

    def __iter__(self):
        f = self.f
        self.read = 0
        for k in range(self.i, self.j):
            self.read += 1
            yield _Lite(f.t[k], f.h[k], f.lo[k], f.c[k])

    def sources(self) -> list:
        return sorted({self.f.names[x] or "?" for x in set(self.f.src[self.i:self.j])})


class _FineBars:
    """One symbol's CLOSED 1m or 5m bars as plain numbers (a fortnight of 1m bars is ~20,000 rows a symbol; as
    candle objects for every symbol that is more memory than the sweeper has to spare)."""

    def __init__(self, tf: str, rows, loaded_from: datetime, now: datetime):
        from array import array

        self.tf, self.loaded_from = tf, aware(loaded_from)
        dur, now_e = TF_SECONDS[tf], aware(now).timestamp()
        self.t, self.h, self.lo, self.c = array("d"), array("d"), array("d"), array("d")
        self.src, self.names, code = array("H"), [], {}
        for ts, high, low, close, source in rows:
            e = aware(ts).timestamp()
            if e + dur > now_e or high is None or low is None or close is None:
                continue                                   # closed bars only; a bar with no price is no bar
            self.t.append(e), self.h.append(high), self.lo.append(low), self.c.append(close)
            if source not in code:
                code[source] = len(self.names)
                self.names.append(source or "")
            self.src.append(code[source])

    def after(self, start: datetime, max_bars: int):
        """The first `max_bars` closed bars that OPEN after `start` (the same read as the 15m rule: `ts > start`),
        or None when this feed was not loaded that far back."""
        from bisect import bisect_right

        if start < self.loaded_from:
            return None
        i = bisect_right(self.t, start.timestamp())
        return _Slice(self, i, min(len(self.t), i + max_bars))


def _judge(sig: Signal, rows, tf: str, max_bars: int, now: datetime, start: datetime, horizon_h: int, w: dict) -> dict:
    """One replay of the printed levels over `rows` (closed bars of `tf`, oldest first) and its verdict against the
    second witness. The lab's frozen rules, whichever feed and clock the caller chose. `_end` is the open time
    (epoch) of the bar that decided it, None when nothing did."""
    exhausted = len(rows) >= max_bars
    out = {"bars": len(rows), "max_bars": max_bars, "entry_touched": None, "tp2_hit": None, "exec_candle_outcome": "",
           "r": None, "_end": None,
           "sources": rows.sources() if isinstance(rows, _Slice) else sorted({r.source or "?" for r in rows})}
    if not rows:
        if now < start + timedelta(hours=horizon_h):
            out.update(candle_outcome="OPEN", verdict="OPEN",
                       note="no closed bar yet (fresh print, or the market is closed)")
        else:
            out.update(candle_outcome="NO_DATA", verdict=NOT_MEASURED,
                       note=f"no closed {tf} candles for {sig.symbol} in {horizon_h}h after the print")
        return out
    witness2, witness2_who, xsl, xtp = w["witness2"], w["witness2_who"], w["xsl"], w["xtp"]
    res = resolve_detailed(sig.direction, sig.entry, sig.sl, sig.tp1, rows)
    outcome = res["outcome"]
    if outcome in ("TP1", "SL"):
        last = rows[rows.read - 1] if isinstance(rows, _Slice) else None
        out["_end"] = last.e if last is not None else None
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
    if outcome == "NO-FILL" and not exhausted and not w["exec_ticket"]:
        outcome = "OPEN"                       # the entry may still be touched
    out.update(candle_outcome=outcome, r=res["r"], mae_r=res["mae_r"], mfe_r=res["mfe_r"],
               time_to_fill_min=res["time_to_fill_min"])
    if outcome in ("TP1", "SL") and same_bar(sig.direction, sig.entry, sig.sl, sig.tp1, rows):
        out.update(candle_outcome=outcome, verdict=CANNOT_SEPARATE,
                   note=(f"SL and TP1 both inside one {tf} bar — the feed cannot order them; "
                         f"the lab's SL-first convention says {outcome}"
                         + (f", the {witness2_who} says {witness2}" if witness2 else "")))
        return out
    if outcome == "OPEN":
        out["verdict"] = "OPEN"
    elif outcome == "NO-FILL" and (w["exec_ticket"] or w["broker_ticket"]):
        out["verdict"] = DISAGREE
        out["note"] = ("printed entry never touched on closed bars, yet a ticket exists — a market "
                       "fill away from the printed level, or a level the candles do not carry; "
                       "read the ticket")
    elif outcome in ("NO-FILL", "TIMEOUT") and not witness2:
        out["verdict"] = ONE_WITNESS
    else:
        out["verdict"] = compare(outcome, witness2, w["exec_ticket"])
        if (out["verdict"] == DISAGREE and out["exec_candle_outcome"]
                and compare(out["exec_candle_outcome"], witness2, w["exec_ticket"]) == AGREE):
            out["verdict"] = AGREE
            out["note"] = (f"printed levels say {outcome}, the executor's placed levels "
                           f"(exec_sl {xsl}, exec_tp {xtp}) replay to {out['exec_candle_outcome']} "
                           f"and the {witness2_who} says {witness2}: ladder vs print, not a fault")
    return out


def _rows15(db, sig: Signal, start: datetime, max_bars: int, now: datetime, loaded) -> list:
    # v5.257 — `loaded` is the symbol's bars already read once for the state-at-print cut (`_SymbolBars`): the
    # first `max_bars` bars after the print are cut from it instead of being read again for every signal. Used
    # only where that list is known to hold them (`run` decides); the read below is the rule and stays.
    after = loaded.after(start, max_bars) if loaded is not None else None
    if after is None:
        after = (db.query(Candle).filter(Candle.symbol == sig.symbol, Candle.tf == FEED_TF,
                                         Candle.ts > start)
                 .order_by(Candle.ts.asc()).limit(max_bars).all())
    return closed_only(after, FEED_TF, now)


class _Words:
    """v5.258 — the second witness's rows for MANY prints in two reads instead of two reads per print: the newest
    decision row per signal id, and the trades joined to each signal. The answers are the ones `_executor_word`
    and `broker_word` read one by one (tests/test_hit_replay_v2_5258.py holds the whole report equal)."""

    CHUNK = 2000

    def __init__(self, db, sigs: list):
        from sqlalchemy import func
        from sqlalchemy.orm import joinedload

        from app.models.trading import DecisionEvent

        self.newest: dict = {}
        self.trades: dict = {}
        refs = sorted({s.signal_id for s in sigs if s.signal_id})
        ids = sorted({s.id for s in sigs})
        for i in range(0, len(refs), self.CHUNK):
            top = [m for (m,) in db.query(func.max(DecisionEvent.id)).filter(
                DecisionEvent.signal_ref.in_(refs[i:i + self.CHUNK])).group_by(DecisionEvent.signal_ref).all()]
            for j in range(0, len(top), self.CHUNK):
                for ref, payload in db.query(DecisionEvent.signal_ref, DecisionEvent.raw_payload).filter(
                        DecisionEvent.id.in_(top[j:j + self.CHUNK])).all():
                    self.newest[ref] = payload or {}
        for i in range(0, len(ids), self.CHUNK):
            for t in (db.query(Trade).options(joinedload(Trade.account)).filter(Trade.signal_id.in_(ids[i:i + self.CHUNK]))
                      .order_by(Trade.id.asc()).all()):
                self.trades.setdefault(t.signal_id, []).append(t)


def check_signal(db, sig: Signal, now: datetime, horizon_h: int, loaded=None, words: "_Words | None" = None) -> dict:
    """One print, replayed and compared (hit-replay-v2, v5.258).

    TWO things changed against hit-replay-v1, and v1's own answer rides beside the new one in `old`:
      1. THE CLOCK — `replay_clock`: the sender's fire time unless it is later than the time the platform heard
         the print; then the heard time.
      2. THE BARS — the finest feed that is THERE for the whole stretch the print needs: 1m, else 5m, else 15m
         (`_SymbolBars.covered`). A 15m bar hides the first quarter of an hour after a print and cannot order two
         levels inside itself; most M1 / M5 plans are over inside that bar.
    The replay itself is the lab's frozen `resolve_detailed`, unchanged, as is every verdict rule."""
    fired_start = aware(sig.fired_at or sig.created_at)                  # hit-replay-v1's clock, kept for `old`
    start, clock, clock_note, ahead = replay_clock(sig)
    start = start or fired_start
    max_bars = horizon_h * BARS_PER_H
    if words is None:
        word, broker = _executor_word(db, sig), broker_word(db, sig)
    else:
        word = _executor_word(db, sig, words.newest.get(sig.signal_id))
        broker = broker_word(db, sig, words.trades.get(sig.id, []))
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
           "entry": sig.entry, "sl": sig.sl, "tp1": sig.tp1, "bars": 0,
           "max_bars": max_bars, "sources": [], "backfill": _is_backfill(sig),
           "exec_ticket": word["ticket"], "exec_account": word["account"],
           "exec_status": word["status"], "exec_end": exec_end,
           "exec_sl": xsl, "exec_tp": xtp, "close_price": xclose,
           "close_at": close_placement(sig.direction, sig.entry, sig.sl, sig.tp1, xclose),
           "exec_candle_outcome": "",
           "broker_ticket": broker["ticket"], "broker_login": broker["login"],
           "broker_state": broker["state"], "broker_net": broker["net"],
           "witness2": witness2, "witness2_who": witness2_who,
           "brain_outcome": sig.outcome or "", "r": None,
           "note": broker.get("conflict", ""),
           # v5.258 — hit-replay-v2: which clock and which bars this row was replayed on, and v1's answer beside it
           "rule": RULE, "clock": clock, "clock_note": clock_note, "clock_ahead_s": ahead,
           "fired_at": aware(sig.fired_at) if sig.fired_at else None,
           "heard_at": aware(sig.created_at) if sig.created_at else None, "replay_tf": FEED_TF, "old": None}
    if not (sig.direction in ("BUY", "SELL") and sig.entry and sig.sl and sig.tp1):
        rows = _rows15(db, sig, start, max_bars, now, loaded)
        out.update(bars=len(rows), sources=sorted({r.source or "?" for r in rows}))
        out.update(candle_outcome="NO_LEVELS", verdict=NOT_MEASURED,
                   note=("no entry/SL/TP1 on the print — nothing to replay; the broker column "
                         "is this row's only witness" if broker["state"] else
                         "no entry/SL/TP1 on the print — nothing to replay"))
        return out
    w = {"witness2": witness2, "witness2_who": witness2_who, "xsl": xsl, "xtp": xtp,
         "exec_ticket": out["exec_ticket"], "broker_ticket": broker["ticket"]}
    old = _judge(sig, _rows15(db, sig, fired_start, max_bars, now, loaded), FEED_TF, max_bars, now, fired_start, horizon_h, w)
    new, tf_used = None, FEED_TF
    for tf, mins in (FINE_TFS if getattr(loaded, "fine", None) else ()):
        feed = loaded.fine.get(tf)
        rows = feed.after(start, horizon_h * 60 // mins) if feed is not None else None
        if not rows:
            continue
        j = _judge(sig, rows, tf, horizon_h * 60 // mins, now, start, horizon_h, w)
        if loaded.covered(tf, start, j["_end"], horizon_h):
            new, tf_used = j, tf
            break
    if new is None:
        new = old if start == fired_start else _judge(sig, _rows15(db, sig, start, max_bars, now, loaded), FEED_TF,
                                                      max_bars, now, start, horizon_h, w)
    note = new.pop("note", None)
    out.update({k: v for k, v in new.items() if k != "_end"})
    if note is not None:
        out["note"] = note
    out["replay_tf"] = tf_used
    out["old"] = {"rule": OLD_RULE, "printed_at": fired_start, "feed_tf": FEED_TF, "candle_outcome": old["candle_outcome"],
                  "verdict": old["verdict"], "r": old["r"], "bars": old["bars"], "entry_touched": old["entry_touched"]}
    return out


def _old_cell(rows: list) -> dict:
    """The same rows under hit-replay-v1 (15m bars from the sender's fire time) — kept beside, never instead."""
    old = [r["old"] for r in rows if r.get("old")]
    tp = [o["r"] for o in old if o["candle_outcome"] == "TP1" and o["r"] is not None]
    sl = sum(1 for o in old if o["candle_outcome"] == "SL")
    decided = len(tp) + sl
    return {"decided": decided, "tp1": len(tp), "sl": sl,
            "win_pct": round(100 * len(tp) / decided) if decided else None, "net_r": round(sum(tp) - sl, 2)}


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
            "law": "n<20 is luck" if decided < LOW_SAMPLE_N else "n≥20; judge ~100",
            "old": _old_cell(rows)}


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
        self.fine: dict = {}                             # v5.258 — {"1m": _FineBars, "5m": _FineBars} when loaded
        self._holes: dict = {}
        try:
            self.series = Series(bars)
        except (TypeError, ValueError):
            self.series = None

    def attach_fine(self, tf: str, feed: "_FineBars", now: datetime) -> None:
        """v5.258 — hold one fine feed and work out, once, which of this symbol's CLOSED 15m bars it does not
        cover (fewer than FINE_NEED closed fine bars inside that quarter of an hour)."""
        from collections import Counter as _C

        if "15" not in self._holes:
            self._holes["15"] = [t.timestamp() for t, c in zip(self.opened_at, self.closed_at) if c <= aware(now)]
        per = _C(int(e) // 900 for e in feed.t)
        holes, acc = [0], 0
        for e in self._holes["15"]:
            acc += 0 if per.get(int(e) // 900, 0) >= FINE_NEED[tf] else 1
            holes.append(acc)
        self.fine[tf], self._holes[tf] = feed, holes

    def covered(self, tf: str, start: datetime, end_e: float | None, horizon_h: int) -> bool:
        """Is the fine feed THERE for the whole stretch this print needs? Every closed 15m bar of this symbol from
        the one the print fell in to the one that decided it (or, when nothing decided it, for the whole horizon)
        must be covered. A hole anywhere in that stretch and the row is replayed on the next coarser feed instead:
        a replay over a feed with a hole in it would read the hole as "nothing happened"."""
        from bisect import bisect_right

        o, holes, s_e = self._holes["15"], self._holes[tf], start.timestamp()
        i0 = bisect_right(o, s_e)
        nxt = i0
        if i0 and o[i0 - 1] + 900 > s_e:
            i0 -= 1                                      # the 15m bar the print fell in
        i1 = min(len(o), nxt + horizon_h * BARS_PER_H) if end_e is None else bisect_right(o, end_e)
        return i1 > i0 and holes[i1] == holes[i0]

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
    # v5.258 — the fine feeds (1m, 5m) are read once per symbol too, as plain numbers, from an hour before the
    # window on a 15m line. Only in the rolling-days mode, where the lists reach `now` (same reason as above).
    fine_from = aware(since - timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    import time as _time

    took = {"bars_s": 0.0, "replay_s": 0.0, "state_s": 0.0, "words_s": 0.0}
    t0 = _time.monotonic()
    words = _Words(db, sigs)
    took["words_s"] = _time.monotonic() - t0
    rows = []
    for s in sigs:
        sym = s.symbol
        if sym not in bars_by_sym:
            t0 = _time.monotonic()
            first = since - timedelta(days=60)
            bars_by_sym[sym] = _SymbolBars(db.query(Candle)
                                           .filter(Candle.symbol == sym, Candle.tf == "15m",
                                                   Candle.ts >= first, Candle.ts <= until)
                                           .order_by(Candle.ts.asc()).all(), aware(first))
            for tf, _mins in (FINE_TFS if replay_from_list else ()):
                bars_by_sym[sym].attach_fine(tf, _FineBars(tf, db.query(
                    Candle.ts, Candle.high, Candle.low, Candle.close, Candle.source).filter(
                    Candle.symbol == sym, Candle.tf == tf, Candle.ts >= fine_from, Candle.ts <= until)
                    .order_by(Candle.ts.asc()).all(), fine_from, now), now)
            took["bars_s"] += _time.monotonic() - t0
        t0 = _time.monotonic()
        r = check_signal(db, s, now, horizon_h, bars_by_sym[sym] if replay_from_list else None, words)
        took["replay_s"] += _time.monotonic() - t0
        rows.append(r)
        t0 = _time.monotonic()
        state, st, late = bars_by_sym[sym].state_at(r["printed_at"], s.entry)
        took["state_s"] += _time.monotonic() - t0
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
                    NOT_FILLED_CUT: _cell([r for r in fr if r["status"] in NOT_FILLED]),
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
                    NOT_FILLED_CUT: _cell([r for r in rows if r["status"] in NOT_FILLED]),
                    "BUY": _cell([r for r in rows if r["direction"] == "BUY"]),
                    "SELL": _cell([r for r in rows if r["direction"] == "SELL"])}
    tot = _cell(rows)
    population = (f"{'every print heard' if include_all else 'approved/executed prints heard'} by the "
                  f"platform {since:%d %b %H:%M}–{until:%d %b %H:%M} UTC (Signal.created_at), replayed over "
                  f"closed candles from the print time — the finest feed that is there for the whole stretch "
                  f"(1m, else 5m, else {FEED_TF}); the print time is the sender's fire time unless that is later "
                  f"than the time the platform heard it, then the heard time — {horizon_h}h in bars, lab rules "
                  f"(entry touched = fill, same-bar SL-first, no costs); TP2 replayed on its own; "
                  f"session = the print's UTC session (Asia 21–07, London 07–13, New York 13–21)")
    # v5.258 — where the seconds went, in the service's own log (not in the report: the same rows must give the
    # same report). PROFILE BEFORE NAMING A FIX: on 6 Dec the box took 586 s where this container takes 20 s.
    import logging

    logging.getLogger("brotherbot.hits").info(
        "hit check stages: %d signals | second witness %.1fs | bars %.1fs | replay %.1fs | state %.1fs", len(rows),
        took["words_s"], took["bars_s"], took["replay_s"], took["state_s"])
    ahead = [r for r in rows if r.get("clock_ahead_s")]
    olds = [r["old"] for r in rows if r.get("old")]
    changed = sum(1 for r in rows if r.get("old") and r["old"]["candle_outcome"] != r["candle_outcome"])
    return {"now": now, "since": since, "until": until, "period": period, "horizon_h": horizon_h,
            # v5.128 — the page is a JSON snapshot; the span is formatted here (append-only)
            "since_label": since.strftime("%d %b %H:%M"), "until_label": until.strftime("%d %b %H:%M"),
            "feed_tf": FEED_TF, "include_all": include_all, "rows": rows,
            "totals": {"printed": tot["n"], "entry_touched": tot["touched"], "never_touched": tot["never_touched"],
                       "sl": tot["sl"], "tp1": tot["tp1"], "tp2": tot["tp2"], "tp2_printed": tot["tp2_printed"],
                       "open": tot["open"], "not_measured": tot["not_measured"]},
            "population": population,
            "by_outcome": dict(by_outcome), "by_verdict": dict(by_verdict), "cells": cells,
            # v5.258 — hit-replay-v2 (append-only): the rule, what it changed, and v1's totals beside it
            "rule": RULE, "old_rule": OLD_RULE,
            "clock": {"FIRED": sum(1 for r in rows if r.get("clock") == "FIRED"),
                      "HEARD": sum(1 for r in rows if r.get("clock") == "HEARD"), "fire_time_after_heard": len(ahead),
                      "ahead_by_h": dict(Counter(f"{round(r['clock_ahead_s'] / 3600):+d} h" for r in ahead))},
            "replay_tfs": dict(Counter(r.get("replay_tf", FEED_TF) for r in rows if r["candle_outcome"] != "NO_LEVELS")),
            "fine_feeds": replay_from_list,
            "old": {"rule": OLD_RULE, "by_outcome": dict(Counter(o["candle_outcome"] for o in olds)),
                    "by_verdict": dict(Counter(o["verdict"] for o in olds)), "all": _old_cell(rows),
                    "rows_whose_candle_outcome_changed": changed},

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
    L = [f"{'family':<8} {'cut':<14} {'n':>3} {'touch':>5} {'nofill':>6} {'dec':>4} {'TP1':>4} {'TP2':>4} {'SL':>4} {'late':>4} {'win%':>5} {'netR':>7} {'old%':>5} {'oldR':>7}  law"]
    for fam, cuts in cells.items():
        for cut, c in cuts.items():
            if c["n"] == 0:
                continue
            L.append(f"{fam:<8} {cut:<14} {c['n']:>3} {c['touched']:>5} {c['never_touched']:>6} {c['decided']:>4} "
                     f"{c['tp1']:>4} {c['tp2']:>4} {c['sl']:>4} {c.get('late', 0):>4} "
                     f"{'' if c['win_pct'] is None else c['win_pct']:>5} {c['net_r']:>+7.2f} "
                     f"{'' if c['old']['win_pct'] is None else c['old']['win_pct']:>5} {c['old']['net_r']:>+7.2f}  {c['law']}")
    return L


def as_text(rep: dict) -> str:
    L = [f"SIGNAL HIT CHECK — {rep['period']} · {rep['since']:%Y-%m-%d %H:%M}Z → "
         f"{rep['until']:%Y-%m-%d %H:%M}Z · feed 1m / 5m / {rep['feed_tf']} closed bars ({rep['rule']}) · horizon "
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
                 f" {r.get('replay_tf', '')}{' HEARD-CLOCK' if r.get('clock_ahead_s') else ''}"
                 + (f" (old rule: {r['old']['candle_outcome']})" if r.get("old") and r["old"]["candle_outcome"] != r["candle_outcome"] else "")
                 + (" backfill" if r["backfill"] else "") + (f"  ← {r['note']}" if r["note"] else ""))
    t = rep["totals"]
    L += ["", f"TOTALS — printed levels {t['printed']} · entries touched {t['entry_touched']} · never touched "
              f"{t['never_touched']} · SL hit {t['sl']} · TP1 hit {t['tp1']} · TP2 hit {t['tp2']} (of "
              f"{t['tp2_printed']} prints with a TP2) · still open {t['open']} · not measured {t['not_measured']}",
          f"POPULATION — {rep['population']}",
          "", f"n={rep['n']} ({rep['evidence']})",
          "candles: " + " · ".join(f"{k} {v}" for k, v in sorted(rep["by_outcome"].items())),
          "verdict: " + " · ".join(f"{k} {v}" for k, v in sorted(rep["by_verdict"].items())),
          f"RULE {rep['rule']} — bars used: " + " · ".join(f"{k} {v}" for k, v in sorted(rep["replay_tfs"].items()))
          + f" · clock: fire time {rep['clock']['FIRED']}, heard time {rep['clock']['HEARD']} "
            f"(fire time AFTER the platform heard it: {rep['clock']['fire_time_after_heard']}"
          + "".join(f", {k} {v}" for k, v in sorted(rep["clock"]["ahead_by_h"].items())) + ")",
          f"OLD RULE {rep['old_rule']} ({FEED_TF} bars from the sender's fire time), same prints — candles: "
          + " · ".join(f"{k} {v}" for k, v in sorted(rep["old"]["by_outcome"].items())) + " | verdict: "
          + " · ".join(f"{k} {v}" for k, v in sorted(rep["old"]["by_verdict"].items()))
          + f" | rows whose candle outcome changed: {rep['old']['rows_whose_candle_outcome_changed']}",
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

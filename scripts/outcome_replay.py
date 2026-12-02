"""v5.247 -- READ-ONLY: replay every candle-scored outcome on the candles held TODAY.

WHY THIS EXISTS. Two questions were open on 3 Dec 2026 and neither could be
answered from the stored rows alone:

  A. THE SHIFTED WEEKS. In the weeks where the US and the EU clocks disagree,
     every 1m..30m bar was stored one hour late (CHANGELOG 5.244) and has now
     been repaired. Outcomes scored on the late bars were written once and
     never re-scored. How many of them would read differently on the repaired
     candles? Counting the rows "born in the window" (19,976) is the size of
     the population, not the size of the damage.
  B. THE FILL BAR. The frozen resolver (`collector.resolve_detailed`,
     `ai_analyst._resolve`) may credit a take-profit on the very bar that
     fills the limit. One bar's open/high/low/close cannot say whether its
     high came before or after its low, so that win is NOT KNOWN to be a win
     (docs/FIVE_CHECKS_2026-12-02.md, section 3+4, finding 1). How often?

WHAT IT DOES. For each scored row of `lane_observations`,
`session_candidates` and `decision_records` (three lanes each) it reads the
same candle window the scorer read and runs the SAME frozen function again:

  SAME / CHANGED   the stored outcome against today's replay. CHANGED means
                   the candles under that row are not the candles it was
                   scored on (the repair, or bars that arrived later).
  FILL-BAR TP      the replay ends in TP1 on the bar that filled the entry.
                   Each one is then put to the 1m candles inside that bar:
                     TARGET AFTER FILL   a later 1m bar reached the target
                     TARGET NOT AFTER    no 1m bar at or after the fill did;
                                         the stored win is not supported
                     CANNOT SEPARATE     fill and target share one 1m bar,
                                         or the stop is in it too
                     NO 1m CANDLES       nothing stored to look inside with
  CONSERVATIVE     what the same row reads if the fill bar may fill and may
                   stop, and may NOT take profit (the target counts from the
                   next bar on). This is a MEASUREMENT of a possible rule,
                   not a rule: no engine is changed by this file.

IT WRITES NOTHING. The session is rolled back at the end, no row is updated,
no frozen engine is edited. `--csv` writes a file inside the container only.

WHAT IT CANNOT SEE, said here so the output is not over-read:
  * a row whose replay is CHANGED outside the shifted weeks is not explained
    by this tool (later-arriving bars, or the sweep-time window of finding 4);
  * `--days` cuts the population by the row's own start time; the default
    reaches back before the oldest repaired period only if you ask for it;
  * rows the scorer left PENDING / NO_DATA / WAIT are counted, not replayed.

Linux box: cd /srv/brotherbot && docker compose exec -T app python -m scripts.outcome_replay --days 400
"""
from __future__ import annotations

import argparse
import bisect
import csv
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from app.services.market_time import TF_SECONDS, aware

# The four periods the repair was applied to (agents/mt5_reporter/README.md), first and last UTC day.
PERIODS = (("2025-03", "2025-03-09", "2025-03-30"), ("2025-10", "2025-10-26", "2025-11-02"),
           ("2026-03", "2026-03-08", "2026-03-29"), ("2026-10", "2026-10-25", "2026-11-01"))
SHIFTED_TFS = ("1m", "5m", "15m", "30m")      # one hour late in place
STRAY_TFS = ("1h",)                           # right, plus a stray bar a day
SCORED = ("TP1", "SL", "TIMEOUT", "NO-FILL")
LOW_SAMPLE_N = 20                             # Evidence Law
TARGET_AFTER, TARGET_NOT_AFTER = "TARGET AFTER FILL", "TARGET NOT AFTER"
CANNOT, NO_1M = "CANNOT SEPARATE", "NO 1m CANDLES"


class Bar:
    __slots__ = ("ts", "open", "high", "low", "close")

    def __init__(self, ts, o, h, l, c):
        self.ts, self.open, self.high, self.low, self.close = ts, o, h, l, c


def _periods():
    out = []
    for name, a, b in PERIODS:
        lo = datetime.strptime(a, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        hi = datetime.strptime(b, "%Y-%m-%d").replace(tzinfo=timezone.utc) + timedelta(days=1)
        out.append((name, lo, hi))
    return out


def window_class(tf: str, start: datetime, end: datetime) -> str:
    """Which population a scoring window belongs to. The window, not the birth bar: a row born
    on the Friday before a period is scored on that period's bars."""
    for name, lo, hi in _periods():
        if start < hi and end > lo:
            if tf in SHIFTED_TFS:
                return "SHIFTED " + name
            if tf in STRAY_TFS:
                return "STRAY-1h " + name
            return "in period, coarse tf " + name
    return "outside"


def probe(direction: str, entry, sl, tp1, bars: list) -> dict:
    """The frozen rules walked once more, keeping what they throw away: WHICH bar filled and
    WHICH bar ended it. Returns the frozen outcome and, beside it, the conservative reading.
    `tests/test_outcome_replay_5247.py` pins `frozen` to `collector.resolve_detailed` on random
    series, so this walk cannot drift from the engine it describes."""
    res = {"frozen": "WAIT", "frozen_r": None, "fill_i": None, "exit_i": None,
           "cons": "WAIT", "cons_r": None}
    if direction not in ("BUY", "SELL") or not entry or not sl or not tp1:
        return res
    risk = abs(entry - sl)
    if risk <= 0:
        res["frozen"] = res["cons"] = "INVALIDATED"
        return res
    reward = round(abs(tp1 - entry) / risk, 3)
    buy = direction == "BUY"
    for key, tp_on_fill_bar in (("frozen", True), ("cons", False)):
        fill = None
        for i, c in enumerate(bars):
            if fill is None:
                if not (c.low <= entry if buy else c.high >= entry):
                    continue
                fill = i
            stop = c.low <= sl if buy else c.high >= sl
            target = c.high >= tp1 if buy else c.low <= tp1
            if stop:
                res[key], res[key + "_r"] = "SL", -1.0
            elif target and (tp_on_fill_bar or i > fill):
                res[key], res[key + "_r"] = "TP1", reward
            else:
                continue
            if key == "frozen":
                res["exit_i"] = i
            break
        if key == "frozen":
            res["fill_i"] = fill
        if fill is None:
            res[key] = "NO-FILL"
        elif res[key] == "WAIT":
            last = bars[-1].close
            res[key] = "TIMEOUT"
            res[key + "_r"] = round(((last - entry) if buy else (entry - last)) / risk, 3)
    return res


def inside_bar(direction: str, entry, sl, tp1, minutes: list) -> str:
    """Put one fill-bar TP to the 1m bars inside that bar."""
    if not minutes:
        return NO_1M
    buy = direction == "BUY"
    filled = False
    for m in minutes:
        touch = m.low <= entry if buy else m.high >= entry
        stop = m.low <= sl if buy else m.high >= sl
        target = m.high >= tp1 if buy else m.low <= tp1
        if not filled:
            if not touch:
                continue
            filled = True
            if target or stop:
                return CANNOT            # the same minute fills and ends: order not knowable
            continue
        if stop:
            return CANNOT if target else TARGET_NOT_AFTER
        if target:
            return TARGET_AFTER
    return TARGET_NOT_AFTER if filled else CANNOT


class Candles:
    """Candles of one (symbol, tf), read once, as plain tuples."""

    def __init__(self, db):
        self.db, self._cache = db, {}

    def series(self, symbol: str, tf: str):
        key = (symbol, tf)
        if key not in self._cache:
            from app.models.trading import Candle

            rows = (self.db.query(Candle.ts, Candle.open, Candle.high, Candle.low, Candle.close)
                    .filter(Candle.symbol == symbol, Candle.tf == tf).order_by(Candle.ts.asc()).all())
            bars = [Bar(aware(r[0]), r[1], r[2], r[3], r[4]) for r in rows]
            self._cache[key] = ([b.ts for b in bars], bars)
        return self._cache[key]

    def minutes(self, symbol, start, end, now):
        """The 1m bars inside one bar, asked for directly: a whole 1m series is too large to hold."""
        from app.models.trading import Candle

        rows = (self.db.query(Candle.ts, Candle.open, Candle.high, Candle.low, Candle.close)
                .filter(Candle.symbol == symbol, Candle.tf == "1m", Candle.ts >= start, Candle.ts <= end)
                .order_by(Candle.ts.asc()).all())
        return [b for b in (Bar(aware(r[0]), r[1], r[2], r[3], r[4]) for r in rows)
                if b.ts + timedelta(seconds=60) <= now]

    def window(self, symbol, tf, start, end, now, include_start: bool):
        """Closed bars with start (<|<=) ts <= end -- the scorers' own filters."""
        keys, bars = self.series(symbol, tf)
        lo = bisect.bisect_left(keys, start) if include_start else bisect.bisect_right(keys, start)
        hi = bisect.bisect_right(keys, end)
        dur = timedelta(seconds=TF_SECONDS.get(tf, 0))
        return [b for b in bars[lo:hi] if b.ts + dur <= now]


def population(db, since: datetime):
    """Every scored proposal as one flat record. Each scorer's own window rule is kept:
    lanes read ts > bar_ts on the lane's timeframe; candidates and decision records read
    ts >= created_at on 15m."""
    from app.models.trading import DecisionRecord, LaneObservation, SessionCandidate
    from app.services.ai_analyst import EVAL_HORIZON_H as REC_H
    from app.services.candidates import EVAL_HORIZON_H as CAND_H
    from app.services.collector import HORIZON_H

    for o in (db.query(LaneObservation)
              .filter(LaneObservation.bar_ts >= since, LaneObservation.decision.in_(("BUY", "SELL")))
              .yield_per(2000)):
        yield {"table": "lane_observations", "id": o.id, "group": o.engine, "symbol": o.symbol,
               "tf": o.tf, "start": aware(o.bar_ts), "hours": HORIZON_H.get(o.engine, 24),
               "include_start": False, "direction": o.decision, "entry": o.entry, "sl": o.sl,
               "tp1": o.tp1, "stored": o.outcome, "stored_r": o.outcome_r}
    for c in db.query(SessionCandidate).filter(SessionCandidate.created_at >= since).yield_per(2000):
        yield {"table": "session_candidates", "id": c.id, "group": c.source or "candidate",
               "symbol": c.symbol, "tf": "15m", "start": aware(c.created_at), "hours": CAND_H,
               "include_start": True, "direction": c.direction, "entry": c.entry, "sl": c.sl,
               "tp1": c.tp1, "stored": c.outcome, "stored_r": c.outcome_r}
    for r in db.query(DecisionRecord).filter(DecisionRecord.created_at >= since).yield_per(500):
        for lane in ("bot", "ai", "auto"):
            call = dict(getattr(r, lane + "_call") or {})
            direction = call.get("decision") if lane == "auto" else call.get("direction")
            yield {"table": "decision_records", "id": r.id, "group": lane, "symbol": r.symbol,
                   "tf": "15m", "start": aware(r.created_at), "hours": REC_H, "include_start": True,
                   "direction": direction, "entry": call.get("entry"), "sl": call.get("sl"),
                   "tp1": call.get("tp1"), "stored": getattr(r, lane + "_outcome"),
                   "stored_r": getattr(r, lane + "_r")}


def measure(db, days: int, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    candles = Candles(db)
    cells = defaultdict(Counter)          # (table, group, window class) -> counts
    sums = defaultdict(lambda: defaultdict(float))
    detail = []
    for p in population(db, now - timedelta(days=days)):
        end = p["start"] + timedelta(hours=p["hours"])
        key = (p["table"], p["group"], window_class(p["tf"], p["start"], end))
        cell = cells[key]
        cell["rows"] += 1
        if p["stored"] not in SCORED:
            cell["not replayed: stored " + str(p["stored"])] += 1
            continue
        bars = candles.window(p["symbol"], p["tf"], p["start"], end, now, p["include_start"])
        if not bars:
            cell["not replayed: no candles today"] += 1
            continue
        cell["replayed"] += 1
        res = probe(p["direction"], p["entry"], p["sl"], p["tp1"], bars)
        same = (res["frozen"] == p["stored"]
                and (res["frozen_r"] is None) == (p["stored_r"] is None)
                and (res["frozen_r"] is None or abs(res["frozen_r"] - p["stored_r"]) < 0.0015))
        cell["SAME" if same else "CHANGED"] += 1
        if not same:
            cell["changed %s -> %s" % (p["stored"], res["frozen"])] += 1
        sums[key]["stored_r"] += p["stored_r"] or 0.0
        sums[key]["replay_r"] += res["frozen_r"] or 0.0
        sums[key]["cons_r"] += res["cons_r"] or 0.0
        for word, k in ((p["stored"], "stored"), (res["frozen"], "replay"), (res["cons"], "cons")):
            cell["%s %s" % (k, word)] += 1
        verdict = ""
        if res["frozen"] == "TP1" and res["exit_i"] == res["fill_i"]:
            bar = bars[res["fill_i"]]
            minutes = [] if p["tf"] == "1m" else candles.minutes(
                p["symbol"], bar.ts, bar.ts + timedelta(seconds=TF_SECONDS[p["tf"]] - 60), now)
            verdict = inside_bar(p["direction"], p["entry"], p["sl"], p["tp1"], minutes)
            cell["FILL-BAR TP"] += 1
            cell["fill-bar: " + verdict] += 1
            cell["fill-bar, conservative reads " + res["cons"]] += 1
        if not same or verdict:
            detail.append({**{k: p[k] for k in ("table", "id", "group", "symbol", "tf", "direction",
                                                 "stored", "stored_r")},
                           "start": p["start"].isoformat(), "window": key[2], "replay": res["frozen"],
                           "replay_r": res["frozen_r"], "fill_bar_tp": verdict,
                           "conservative": res["cons"], "conservative_r": res["cons_r"]})
    return {"cells": cells, "sums": sums, "detail": detail, "now": now, "days": days}


def _wr(cell, k):
    wins, losses = cell[k + " TP1"], cell[k + " SL"]
    n = wins + losses
    return "%5.1f%% of %d" % (wins / n * 100, n) if n else "  n/a"


def report(m: dict, out=print) -> None:
    out("OUTCOME REPLAY -- read-only; nothing is written. now %s UTC, rows started in the last %d days"
        % (m["now"].strftime("%Y-%m-%d %H:%M"), m["days"]))
    out("SHIFTED = the scoring window touches a repaired period on 1m..30m; STRAY-1h = same, on 1h.")
    out("")
    total = Counter()
    for key in sorted(m["cells"]):
        cell, s = m["cells"][key], m["sums"][key]
        out("%s | %s | %s" % key)
        out("  rows %d . replayed %d . SAME %d . CHANGED %d"
            % (cell["rows"], cell["replayed"], cell["SAME"], cell["CHANGED"]))
        for k in sorted(k for k in cell if k.startswith(("not replayed", "changed "))):
            out("    %s: %d" % (k, cell[k]))
        if cell["replayed"]:
            out("  win rate (TP1 of TP1+SL): stored %s . replay %s . conservative %s"
                % (_wr(cell, "stored"), _wr(cell, "replay"), _wr(cell, "cons")))
            out("  sum of R: stored %+.1f . replay %+.1f . conservative %+.1f%s"
                % (s["stored_r"], s["replay_r"], s["cons_r"],
                   "   (n < %d: luck, not a finding)" % LOW_SAMPLE_N if cell["replayed"] < LOW_SAMPLE_N else ""))
            out("  FILL-BAR TP %d of %d replayed TP1" % (cell["FILL-BAR TP"], cell["replay TP1"]))
            for k in sorted(k for k in cell if k.startswith("fill-bar")):
                out("    %s: %d" % (k, cell[k]))
        out("")
        for k in ("rows", "replayed", "SAME", "CHANGED", "FILL-BAR TP", "replay TP1",
                  "fill-bar: " + TARGET_AFTER, "fill-bar: " + TARGET_NOT_AFTER,
                  "fill-bar: " + CANNOT, "fill-bar: " + NO_1M):
            total[k] += cell[k]
            if key[2].startswith("SHIFTED"):
                total["shifted " + k] += cell[k]
            elif key[2] == "outside":
                total["outside " + k] += cell[k]
    out("== TOTAL ==")
    out("rows %d . replayed %d . SAME %d . CHANGED %d"
        % (total["rows"], total["replayed"], total["SAME"], total["CHANGED"]))
    out("A. shifted weeks (1m..30m): replayed %d . CHANGED %d      control, outside every period: replayed %d . CHANGED %d"
        % (total["shifted replayed"], total["shifted CHANGED"], total["outside replayed"],
           total["outside CHANGED"]))
    out("B. fill-bar TP: %d of %d replayed TP1 . %s %d . %s %d . %s %d . %s %d"
        % (total["FILL-BAR TP"], total["replay TP1"], TARGET_AFTER, total["fill-bar: " + TARGET_AFTER],
           TARGET_NOT_AFTER, total["fill-bar: " + TARGET_NOT_AFTER], CANNOT, total["fill-bar: " + CANNOT],
           NO_1M, total["fill-bar: " + NO_1M]))
    out("NOTHING WAS WRITTEN. A re-score, or a new resolver version, is the owner's decision.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--days", type=int, default=120, help="rows started in the last N days")
    ap.add_argument("--csv", default="", help="also write every CHANGED and FILL-BAR row to this file")
    args = ap.parse_args(argv)
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        m = measure(db, args.days)
    finally:
        db.rollback()
        db.close()
    report(m)
    if args.csv and m["detail"]:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(m["detail"][0]))
            w.writeheader()
            w.writerows(m["detail"])
        print("(%d detail rows written to %s)" % (len(m["detail"]), args.csv))
    return 0


if __name__ == "__main__":
    sys.exit(main())

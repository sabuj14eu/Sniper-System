"""The study recorder — writes what the ZigZag study SAW, after each closed candle, and never rewrites it (v5.301).

RESEARCH — NON-EXECUTABLE, PAPER ONLY. It writes three tables and nothing else: `ch_study_state`, `ch_study_pivots`
(insert-only) and `ch_study_plans`. It never writes a signal, a candidate, an alert or a message, and has no path to an
exchange or an executor. It reads stored CLOSED candles only; it fetches nothing.

How it keeps its word that nothing is repainted:
- the FIRST run on a pair SEEDS the log from the newest continuous run of stored closed 15m bars (`seeded = true`) and
  writes NO plan: a plan made in hindsight is not a forward observation. That moment is `first_run_at`.
- every later run continues from the stored log. The state of the walk is rebuilt from the stored pivots
  (`study_zigzag.Walk.from_log`), then only the bars after `processed_through` are read. A pivot's confirmation reads the
  bars up to its confirming bar and nothing later, so a closed bar never changes what is already stored.
- a PLAN is written only when its confirming bar closed after `first_run_at`. Its life is judged on stored closed 5m bars
  by `study_zigzag.judge`; a finished plan is never judged again.
- a hole in the stored 15m bars ends the continuous run: the walk starts again at the first bar after it, exactly as the
  research treats a break (150 bars and 4 pivots before a plan is recorded again). What was stored stays.

Costs: `cryptohunter.costs.estimate` with the scanner's own fee and slippage assumptions (config `costs`) and the book
spread the scanner stored nearest the bar's close. No spread stored in that window = cost UNKNOWN (never assumed zero):
the plan is still followed, its net result stays empty, and it is counted apart. A cost above the scanner's own gate
(`gates.max_cost_r`, 0.35 R) = NOT_WORTH_THE_COST, written so and never WAITING.
"""
from __future__ import annotations

from collections import namedtuple
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from cryptohunter import study_zigzag as zz
from cryptohunter.clock import TF_MINUTES, aware, candle_close
from cryptohunter.costs import estimate
from cryptohunter.models import ChBookSnapshot, ChCandle, ChStudyPivot, ChStudyPlan, ChStudyState

ROOT = Path(__file__).resolve().parents[1]
STUDIES_PATH = ROOT / "config" / "crypto_studies.yaml"
SEED_MAX_BARS = 4000                 # 15m bars read at the first run (about 41 days); the run used is the newest continuous one
BACK_BARS = zz.ZZ_MAX_SCAN + zz.ZZ_LOOKBACK + zz.ATR_N + 6      # bars before the watermark a new confirmation can still read
SPREAD_MAX_AGE_MIN = 30              # a book older than this before the bar's close is not this plan's spread
SPREAD_AFTER_MIN = 10                # the scan that follows the bar's close measures the book a few minutes after it
LOG_TAIL = 400                       # stored pivots read to continue a run (more are read when these leave fewer than three on the line)
OPEN_STATUSES = ("WAITING_FOR_ENTRY", "ENTRY_HIT", "TP1")
KIND = {1: "H", 0: "L"}
KIND_N = {"H": 1, "L": 0}
STEP = timedelta(minutes=zz.TF_MIN)


def load_studies(path: str | Path | None = None) -> dict:
    """`config/crypto_studies.yaml`. Its own file on purpose: the scanner's thresholds file is hashed into the configuration
    version of every signal, and a study switch must not change that version."""
    from cryptohunter.config import load_yaml

    return load_yaml(path or STUDIES_PATH)


Bar = namedtuple("Bar", "open_time open high low close source")


def _bars(db: Session, symbol: str, tf: str, now: datetime, start: datetime | None = None, end: datetime | None = None, limit: int | None = None) -> list:
    """Stored bars of one pair that are CLOSED at `now`, oldest first — read as plain values (no stored candle is touched).
    With `limit`, the newest `limit` of them."""
    q = (db.query(ChCandle.open_time, ChCandle.open, ChCandle.high, ChCandle.low, ChCandle.close, ChCandle.source)
         .filter(ChCandle.symbol == symbol, ChCandle.tf == tf, ChCandle.open_time <= now - timedelta(minutes=TF_MINUTES[tf])))
    if start is not None:
        q = q.filter(ChCandle.open_time >= start)
    if end is not None:
        q = q.filter(ChCandle.open_time <= end)
    rows = q.order_by(ChCandle.open_time.desc()).limit(limit).all() if limit else q.order_by(ChCandle.open_time).all()
    if limit:
        rows.reverse()
    return [Bar(aware(r[0]), r[1], r[2], r[3], r[4], r[5]) for r in rows]


def _p(x: float) -> str:
    return f"{x:.8g}"


def _runs(bars: list) -> list[list]:
    """Split closed bars into continuous runs (a hole = the next bar does not open one step after this one)."""
    out, cur = [], []
    for b in bars:
        if cur and b.open_time - cur[-1].open_time != STEP:
            out.append(cur)
            cur = []
        cur.append(b)
    if cur:
        out.append(cur)
    return out


def _spread(db: Session, symbol: str, at: datetime) -> tuple[float | None, str]:
    """The spread the scanner measured on the book nearest BEFORE the plan was known (never the spread of another hour)."""
    row = (db.query(ChBookSnapshot.spread_bps, ChBookSnapshot.fetched_at)
           .filter(ChBookSnapshot.symbol == symbol, ChBookSnapshot.spread_bps.isnot(None),
                   ChBookSnapshot.fetched_at >= at - timedelta(minutes=SPREAD_MAX_AGE_MIN), ChBookSnapshot.fetched_at <= at + timedelta(minutes=SPREAD_AFTER_MIN))
           .order_by(ChBookSnapshot.fetched_at.desc()).first())
    if row is None:
        return None, f"no book spread stored for this pair between {SPREAD_MAX_AGE_MIN} min before and {SPREAD_AFTER_MIN} min after the bar's close"
    return float(row[0]), f"book spread {row[0]} bps measured {aware(row[1]):%H:%M}Z"


def _pivot_dict(r: ChStudyPivot) -> dict:
    return {"kind": KIND_N[r.kind], "i": aware(r.pivot_time), "price": r.price, "ci": aware(r.confirmed_at) - STEP, "atr": r.atr, "label": r.label}


def _rebuild(db: Session, st: ChStudyState, tail: int | None = None) -> tuple[zz.Walk, zz.Structure]:
    """The walk and the structure state of the CURRENT continuous run, from stored rows only (`Walk.from_log`)."""
    tail = max(1, int(tail or LOG_TAIL))
    q = db.query(ChStudyPivot).filter_by(study=zz.STUDY, version=zz.ENGINE, symbol=st.symbol, tf=st.tf).filter(ChStudyPivot.segment_start == st.segment_start)
    n_log = q.filter(ChStudyPivot.kind.in_(("H", "L"))).count()
    while True:
        rows = q.filter(ChStudyPivot.kind.in_(("H", "L"))).order_by(ChStudyPivot.pivot_time.desc()).limit(tail).all()
        rows.reverse()
        walk = zz.Walk.from_log([_pivot_dict(r) for r in rows], n_log)
        if walk.enough(len(rows)):
            break
        tail *= 4
    last = q.filter(ChStudyPivot.kind == "E").order_by(ChStudyPivot.pivot_time.desc()).first()
    broken = set()
    for kind in (0, 1):
        p = walk.newest(kind)
        if p is not None and q.filter(ChStudyPivot.kind == "E", ChStudyPivot.ref_kind == KIND[kind], ChStudyPivot.ref_time == p["i"]).first() is not None:
            broken.add((kind, p["i"]))
    return walk, zz.Structure(last.label if last else None, broken)


def _process_run(db: Session, st: ChStudyState, run: list, walk: zz.Walk, struct: zz.Structure, after: datetime | None, reversal: float,
                 seeded: bool, now: datetime, ctx: dict, counts: dict) -> None:
    """Feed one continuous stretch of bars of the CURRENT run. `run` may begin before the bars still to process (it carries
    the bars a new confirmation can read); only bars that open after `after` are processed."""
    h, l, c = [b.high for b in run], [b.low for b in run], [b.close for b in run]
    cands: dict = {}
    for (ci, i, kind, price, a) in zz.candidates(h, l, zz.atr_sma(h, l, c), reversal):
        if after is None or run[ci].open_time > after:
            cands.setdefault(ci, []).append((i, kind, price, a))
    seg = aware(st.segment_start)
    for k, b in enumerate(run):
        if after is not None and b.open_time <= after:
            continue
        confirmed_at = candle_close(b.open_time, zz.TF)
        bar_index = int((b.open_time - seg) / STEP)
        for (i, kind, price, a) in cands.get(k, ()):
            p = walk.feed(b.open_time, run[i].open_time, kind, price, a)
            if p is None:
                continue
            db.add(ChStudyPivot(study=zz.STUDY, version=zz.ENGINE, symbol=st.symbol, market=st.market, tf=st.tf, segment_start=seg,
                                pivot_time=run[i].open_time, kind=KIND[kind], price=price, confirmed_at=confirmed_at, label=p["label"], event="",
                                atr=a, n_before=p["n_before"], bar_index=bar_index, seeded=seeded, data_source=b.source or "", created_at=now))
            counts["pivots"] += 1
            plan = zz.plan_of(p, b.close, bar_index)
            if plan is None:
                continue
            counts["setups"] += 1
            if seeded or confirmed_at <= aware(st.first_run_at):
                counts["setups_before_first_run"] += 1        # hindsight: never a plan
            elif plan["skip"]:
                counts["setups_price_passed"] += 1
            elif not plan["recordable"]:
                counts["setups_in_warmup"] += 1
            else:
                _write_plan(db, st, p, plan, b, confirmed_at, reversal, now, ctx, counts)
        for e in struct.on_close(walk, b.close):
            db.add(ChStudyPivot(study=zz.STUDY, version=zz.ENGINE, symbol=st.symbol, market=st.market, tf=st.tf, segment_start=seg,
                                pivot_time=b.open_time, kind="E", price=e["price"], confirmed_at=confirmed_at, label=e["direction"], event=e["event"],
                                ref_time=e["ref_i"], ref_kind=KIND[e["ref_kind"]], bar_index=bar_index, seeded=seeded, data_source=b.source or "",
                                created_at=now))
            counts["breaks"] += 1
        st.processed_through = b.open_time
        counts["bars"] += 1


def _write_plan(db: Session, st: ChStudyState, p: dict, plan: dict, bar, confirmed_at: datetime, reversal: float, now: datetime, ctx: dict,
                counts: dict) -> None:
    side = "BUY" if plan["dir"] > 0 else "SELL"
    plan_id = f"zz-{st.symbol}-{st.tf}-{confirmed_at:%Y%m%d%H%M}-{side[0]}-{p['i']:%d%H%M}"      # the bar that confirmed it, the side, the pivot's bar
    if db.query(ChStudyPlan.id).filter_by(plan_id=plan_id).first() is not None:
        counts["plans_already_stored"] = counts.get("plans_already_stored", 0) + 1
        return
    spread, spread_note = _spread(db, st.symbol, confirmed_at)
    cost = estimate(side, "LIMIT", plan["entry"], plan["sl"], plan["tp1"], plan["tp2"], spread, None, None, ctx["costs"])
    cost_ok = cost.status == "OK" and cost.cost_r is not None
    too_dear = cost_ok and cost.cost_r > ctx["max_cost_r"]
    row = ChStudyPlan(
        plan_id=plan_id, study=zz.STUDY, version=zz.ENGINE, symbol=st.symbol, market=st.market, tf=st.tf, direction=side, order_type="LIMIT",
        variant={"reversal_atr": reversal, "method": zz.METHOD, "judged_on": zz.JUDGE_TF, "horizon_bars": zz.ZZ_HORIZON, "after": plan["after"]},
        entry=plan["entry"], sl=plan["sl"], tp1=plan["tp1"], tp2=plan["tp2"], zone_low=plan["zone_low"], zone_high=plan["zone_high"],
        r_value=abs(plan["entry"] - plan["sl"]), pivot_time=p["i"], start_time=p["start"]["i"] if p["start"] else None,
        created_at_bar=confirmed_at, expires_at=confirmed_at + timedelta(minutes=zz.ZZ_HORIZON * zz.TF_MIN),
        status="NOT_WORTH_THE_COST" if too_dear else "WAITING_FOR_ENTRY",
        status_reason=((f"estimated round-trip cost {cost.cost_r} R is above {ctx['max_cost_r']} R — NOT WORTH THE COST, not followed" if too_dear else
                        f"waiting for the limit {_p(plan['entry'])} to be traded through; cost {'estimate ' + str(cost.cost_r) + ' R' if cost_ok else 'UNKNOWN — ' + (cost.reason or spread_note)}")[:240]),
        exit_kind="", cost_r=cost.cost_r if cost_ok else None, cost_kind="ESTIMATE" if cost_ok else "UNKNOWN",
        cost={"total_bps": cost.total_bps, "spread_bps": spread, "spread_note": spread_note, "fee_label": cost.fee_label, "reason": cost.reason},
        research_verdict=zz.research_verdict(st.symbol), executable=False, data_source=bar.source or "",
        recorded_late_min=round((now - confirmed_at).total_seconds() / 60, 1), closed_at=confirmed_at if too_dear else None, created_at=now, updated_at=now)
    db.add(row)
    counts["plans_not_worth_the_cost" if too_dear else "plans_written"] += 1


def advance_plans(db: Session, symbol: str, now: datetime, counts: dict) -> None:
    """Judge every open plan of the pair again from its first bar; the answer only ever moves forward."""
    plans = db.query(ChStudyPlan).filter(ChStudyPlan.study == zz.STUDY, ChStudyPlan.symbol == symbol, ChStudyPlan.status.in_(OPEN_STATUSES)).all()
    last = _bars(db, symbol, zz.JUDGE_TF, now, limit=1) if plans else []
    newest = last[0].open_time if last else None              # the newest CLOSED 5m bar stored: a missing bar before it is a hole
    for pl in plans:
        known = aware(pl.created_at_bar)
        bars = _bars(db, symbol, zz.JUDGE_TF, now, known, aware(pl.expires_at))
        r = zz.judge(1 if pl.direction == "BUY" else -1, pl.entry, pl.sl, pl.tp1, pl.tp2, pl.sl, bars, known, data_through=newest)
        before = (pl.status, pl.exit_kind)
        if r["filled"]:
            pl.entry_hit_at, pl.fill_price = r["entry_ts"], r["fill"]
        if r["tp1"]:
            pl.tp1_at = r["tp1_ts"]
        if r["status"] == zz.OPEN:
            pl.status = "TP1" if r["tp1"] else "ENTRY_HIT" if r["filled"] else "WAITING_FOR_ENTRY"
            if pl.status != before[0]:
                pl.status_reason = {"ENTRY_HIT": f"the limit {_p(pl.entry)} was traded through in the 5m candle that closed {r['entry_ts']:%Y-%m-%d %H:%M}Z — simulated fill at the limit",
                                    "TP1": f"TP1 {_p(pl.tp1)} reached (a marker: nothing is taken off, the stop is not moved)"}.get(pl.status, pl.status_reason)[:240]
        else:
            pl.exit_kind, pl.closed_at = r["exit"], r["exit_ts"]
            pl.status = {zz.TP2: "TP2", zz.SL: "SL", zz.EXPIRED: "EXPIRED", zz.UNFILLED: "EXPIRED", zz.INVALIDATED: "INVALIDATED",
                         zz.AMBIGUOUS: "AMBIGUOUS", zz.BREAK: "AMBIGUOUS"}[r["status"]]
            pl.result_r = round(r["gross_r"], 4) if r["gross_r"] is not None else None
            pl.net_r = round(pl.result_r - pl.cost_r, 4) if (pl.result_r is not None and pl.cost_r is not None) else None
            pl.status_reason = {
                "TP2": f"TP2 {_p(pl.tp2)} hit", "SL": f"SL {_p(pl.sl)} hit",
                "EXPIRED_MTM": "the horizon ended with the trade open — EXPIRED, marked to the last close (an administrative exit)",
                "UNFILLED": f"the horizon ended without the limit {_p(pl.entry)} being traded through — EXPIRED unfilled, no win, no loss",
                "INVALIDATED": f"a 15m candle CLOSED beyond the stop {_p(pl.sl)} before the entry — INVALIDATED, no win, no loss",
                "ENTRY_BAR": "AMBIGUOUS — the 5m candle that filled the limit also reached the stop; no result claimed",
                "STOP_AND_TARGET": "AMBIGUOUS — stop and a target inside one 5m candle; no result claimed",
                "BREAK": "AMBIGUOUS — a stored 5m candle is missing before the plan was decided; no result claimed"}[r["exit"]][:240]
            counts["plans_finished"] += 1
        if (pl.status, pl.exit_kind) != before:
            pl.updated_at = now
            counts["plans_moved"] += 1


def _run_pair(db: Session, symbol: str, now: datetime, ctx: dict) -> dict:
    counts = {"bars": 0, "pivots": 0, "breaks": 0, "setups": 0, "setups_before_first_run": 0, "setups_price_passed": 0, "setups_in_warmup": 0,
              "plans_written": 0, "plans_not_worth_the_cost": 0, "plans_moved": 0, "plans_finished": 0, "new_runs": 0}
    reversal = zz.VARIANTS.get(symbol)
    if reversal is None:
        return {**counts, "skipped": "no P1-selected variant for this pair: nothing is tuned here"}
    st = db.query(ChStudyState).filter_by(study=zz.STUDY, version=zz.ENGINE, symbol=symbol, tf=zz.TF).first()
    if st is None:
        bars = _bars(db, symbol, zz.TF, now, limit=SEED_MAX_BARS)
        if not bars:
            return {**counts, "skipped": "no stored closed 15m candle"}
        run = _runs(bars)[-1]
        st = ChStudyState(study=zz.STUDY, version=zz.ENGINE, symbol=symbol, market="BINANCE_SPOT", tf=zz.TF, first_run_at=now, segment_start=run[0].open_time,
                          processed_through=run[0].open_time, seeded_bars=len(run), data_source=run[-1].source or "", updated_at=now,
                          note=f"seeded from {len(run)} stored closed 15m bars, {run[0].open_time:%Y-%m-%d %H:%M}Z to {run[-1].open_time:%Y-%m-%d %H:%M}Z")
        db.add(st)
        _process_run(db, st, run, zz.Walk(), zz.Structure(), None, reversal, True, now, ctx, counts)
        st.seeded_pivots = counts["pivots"]
        return {**counts, "seeded": True}
    after = aware(st.processed_through)
    seg = aware(st.segment_start)
    start = max(seg, after - BACK_BARS * STEP)
    bars = _bars(db, symbol, zz.TF, now, start)
    new = [b for b in bars if b.open_time > after]
    if new:
        runs = _runs(bars)
        first = runs[0]
        if first[0].open_time != start or first[-1].open_time < after:
            # the bars this engine already read are no longer all stored: it does not guess across that
            raise RuntimeError(f"stored 15m bars of {symbol} before {after:%Y-%m-%d %H:%M}Z changed under the engine (expected a bar at {start:%Y-%m-%d %H:%M}Z)")
        walk, struct = _rebuild(db, st)
        if first[-1].open_time > after:
            _process_run(db, st, first, walk, struct, after, reversal, False, now, ctx, counts)
        for run in runs[1:]:                                   # a hole: the continuous run ended, the walk starts again after it
            st.segment_start, st.segments = run[0].open_time, (st.segments or 1) + 1
            counts["new_runs"] += 1
            _process_run(db, st, run, zz.Walk(), zz.Structure(), None, reversal, False, now, ctx, counts)
        st.data_source = new[-1].source or st.data_source
    advance_plans(db, symbol, now, counts)
    st.updated_at = now
    return counts


def run_studies(db: Session, now: datetime, settings=None, studies: dict | None = None, thresholds: dict | None = None) -> dict:
    """One pass: every configured pair, each in its own transaction. Returns plain counts for the heartbeat."""
    from cryptohunter.config import load_thresholds
    from cryptohunter.settings import get_ch_settings

    now = aware(now).astimezone(timezone.utc)
    cfg = ((studies if studies is not None else load_studies()).get("studies") or {}).get("zigzag") or {}
    if not cfg.get("enabled"):
        return {"enabled": False, "pairs": 0}
    if (cfg.get("tf") or zz.TF) != zz.TF:
        raise ValueError(f"the ZigZag study is recorded on {zz.TF} only (the timeframe the roadmap names); the config says {cfg.get('tf')}")
    th = thresholds if thresholds is not None else load_thresholds((settings or get_ch_settings()).config_path)
    ctx = {"costs": th.get("costs") or {}, "max_cost_r": float((th.get("gates") or {}).get("max_cost_r", 0.35))}
    total: dict = {"enabled": True, "pairs": 0, "skipped": 0}
    notes = []
    for symbol in [str(s).upper() for s in (cfg.get("symbols") or [])]:
        out = _run_pair(db, symbol, now, ctx)
        db.commit()
        total["pairs"] += 1
        if out.get("skipped"):
            total["skipped"] += 1
            notes.append(f"{symbol}: {out['skipped']}")
        for k, v in out.items():
            if isinstance(v, int) and not isinstance(v, bool):
                total[k] = total.get(k, 0) + v
    total["note"] = "; ".join(notes)[:200]
    return total



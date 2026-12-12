"""🩺 Engines and database health — READ-ONLY, from the production tables themselves (v5.225).

WHY THIS EXISTS. On 2026-11-24 Shyam asked that every existing engine be shown operational after the security
releases — signal generation, approval, entry / SL / TP, signal history, trade outcome tracking, performance
statistics, the v7 Desk, strategies and historical records — and the database and API healthy, with a PASS / FAIL /
NOT TESTED line for each and nothing marked PASS from reading code.

WHAT IT IS. A reader. It runs SELECT statements and the platform's own recorded watcher verdicts, and prints what
the rows say. It writes nothing, changes no setting, calls no engine, sends nothing. The session is rolled back at
the end as a matter of form; there is nothing in it to roll back.

    docker compose exec -T app python -m scripts.health_report

WHAT A LINE MEANS.
  PASS        the rows show the thing happening, inside the window the line names
  FAIL        the rows show it broken (the line says which rows)
  WARN        working, with something a person should look at
  NOT TESTED  this tool cannot see it from the database — the line says what can
  INFO        a number for the record, no verdict

A QUIET MARKET IS NOT A BROKEN ENGINE, and this tool does not pretend to tell them apart by itself: where the
platform already has a watcher that judges a feed on its own market clock (`services/engineering.py`, recorded
every sweep), that watcher's last verdict is printed and used, not a second opinion invented here.

NOT A GATE. Nothing reads this report but a person.
"""
from __future__ import annotations

import os
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone

os.environ.setdefault("BB_SWEEPER_ENABLED", "false")

SWEEP_FRESH_MIN = 5            # the loop is 60 s of sleep plus the sweep; inside this it is plainly alive
SWEEP_DEAD_MIN = 30            # no sweep takes this long; silence past it is a stopped loop, not a slow one

RESULTS: Counter = Counter()
FAILS: list[str] = []


def say(verdict: str, text: str) -> None:
    if verdict != "INFO":
        RESULTS[verdict] += 1
    if verdict == "FAIL":
        FAILS.append(text)
    print(f"  {verdict:<10} {text}")


def head(title: str) -> None:
    print(f"\n== {title}")


def _aware(ts):
    """Whatever a table hands back as "newest" — a datetime with or without a zone, a plain date, an epoch number,
    or text (SQLite) — as an aware UTC datetime; None when it is none of those. A column this tool cannot read as
    a time prints "never", it does not take the section down."""
    from datetime import date

    if ts is None:
        return None
    if isinstance(ts, datetime):
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    if isinstance(ts, date):
        return datetime(ts.year, ts.month, ts.day, tzinfo=timezone.utc)
    if isinstance(ts, (int, float)):
        return datetime.fromtimestamp(ts, timezone.utc) if ts > 1e9 else None
    if isinstance(ts, str):
        try:
            return _aware(datetime.fromisoformat(ts.replace("Z", "+00:00")))
        except ValueError:
            return None
    return None


def _age(ts, now) -> str:
    ts = _aware(ts)
    if ts is None:
        return "never"
    m = int((now - ts).total_seconds() // 60)
    return f"{m} min ago" if m < 120 else f"{m // 60} h ago" if m < 2880 else f"{m // 1440} d ago"


def main(argv=None) -> int:
    from sqlalchemy import func, inspect, text

    import app as app_pkg
    from app import models  # noqa: F401 — the metadata must be complete
    from app.database import Base, SessionLocal, engine
    from app.models.platform import EngineeringCheck, Incident, WebhookLog
    from app.models.trading import DecisionEvent, MT5Account, Signal, Trade

    now = datetime.now(timezone.utc)
    db = SessionLocal()
    pg = engine.dialect.name == "postgresql"
    print(f"ENGINES AND DATABASE HEALTH — version {app_pkg.__version__} · {now:%Y-%m-%d %H:%M} UTC · "
          f"{now:%A} · read-only")
    checks: dict = {}
    word = {"GREEN": "PASS", "AMBER": "WARN", "RED": "FAIL", "UNKNOWN": "NOT TESTED"}

    def watcher(name: str) -> str:
        c = checks.get(name)
        return c.status if c else "UNKNOWN"

    def section(fn) -> None:
        """One section never takes the others down with it: a section that raises is a FAIL line with the
        error, and the report goes on."""
        try:
            fn()
        except Exception as exc:                # noqa: BLE001
            db.rollback()
            say("FAIL", f"this section could not be read: {type(exc).__name__}: {str(exc)[:160]}")

    # ── the platform's own watchers ─────────────────────────────────────────────────────────────────
    def _s0() -> None:

        head("the platform's own watchers, as the sweeper last recorded them (services/engineering.py)")
        checks.update({c.name: c for c in db.query(EngineeringCheck).order_by(EngineeringCheck.name).all()})
        newest_run = max((_aware(c.last_run_at) for c in checks.values() if c.last_run_at), default=None)
        if newest_run is None:
            say("NOT TESTED", "no watcher has ever recorded a run — the sweeper has not run on this database")
        else:
            mins = (now - newest_run).total_seconds() / 60
            # One reading cannot tell a long sweep from a stopped loop: the loop is 60 s of sleep PLUS the
            # sweep itself, and on 2026-11-24 production read "8 min ago" while every watcher was GREEN. So
            # the middle band is a WARN that names the second reading, and only a silence no sweep explains
            # is a FAIL.
            verdict = "PASS" if mins <= SWEEP_FRESH_MIN else "WARN" if mins <= SWEEP_DEAD_MIN else "FAIL"
            tail = {"PASS": "",
                    "WARN": f" — over {SWEEP_FRESH_MIN} min: a slow sweep or a stopped loop, and ONE reading cannot say "
                            "which. Run this report again in ten minutes: a later time means the loop is alive and slow",
                    "FAIL": f" — over {SWEEP_DEAD_MIN} min of silence: no sweep takes that long; the sweep loop is stopped"}[verdict]
            say(verdict, f"the sweeper's watchers last recorded {_age(newest_run, now)}" + tail)
        for name, c in checks.items():
            say(word.get(c.status, "NOT TESTED"), f"watcher {name}: {c.status} · {(c.detail or '').strip()[:170]}")
        opened = db.query(Incident).filter(Incident.status.notin_(("RESOLVED", "REJECTED"))).all()
        say("INFO", f"open incidents: {len(opened)}"
            + (" — " + " | ".join(f"{i.public_id} {i.severity} {i.check_name}: {(i.title or '')[:60]}" for i in opened[:8]) if opened else ""))

    # ── D1 signal generation ────────────────────────────────────────────────────────────────────────
    def _s1() -> None:

        head("D1 · signal generation")
        for (system,) in db.query(Signal.system).distinct().all():
            q = db.query(Signal).filter(Signal.system == system)
            n24 = q.filter(Signal.created_at >= now - timedelta(hours=24)).count()
            n7 = q.filter(Signal.created_at >= now - timedelta(days=7)).count()
            newest = db.query(func.max(Signal.created_at)).filter(Signal.system == system).scalar()
            say("INFO", f"signals from {system}: {n24} in 24 h · {n7} in 7 d · newest {_age(newest, now)}")
        week = db.query(Signal).filter(Signal.created_at >= now - timedelta(days=7)).count()
        vol = watcher("signal_volume")
        if week == 0:
            say("FAIL", "no signal of any system has arrived in 7 days")
        else:
            say(word.get(vol, "NOT TESTED") if vol in ("RED", "AMBER") else "PASS",
                f"signals are arriving: {week} in 7 days · the platform's volume watcher reads {vol}")

    # ── D2 signal approval ──────────────────────────────────────────────────────────────────────────
    def _s2() -> None:

        head("D2 · signal approval (the decision stream of both systems)")
        rows = (db.query(DecisionEvent.system, DecisionEvent.status, func.count(DecisionEvent.id))
                .filter(DecisionEvent.created_at >= now - timedelta(days=7))
                .group_by(DecisionEvent.system, DecisionEvent.status).all())
        by_sys: dict = {}
        for system, status, n in rows:
            by_sys.setdefault(system, []).append(f"{status} {n}")
        for system, parts in sorted(by_sys.items()):
            newest = db.query(func.max(DecisionEvent.created_at)).filter(DecisionEvent.system == system).scalar()
            say("INFO", f"{system} decisions in 7 d: {' · '.join(sorted(parts))} · newest {_age(newest, now)}")
        newest_dec = db.query(func.max(DecisionEvent.created_at)).scalar()
        if newest_dec is None:
            say("FAIL", "the decision stream is empty")
        else:
            hours = (now - _aware(newest_dec)).total_seconds() / 3600
            limit = 80 if now.weekday() in (0, 5, 6) else 30            # a weekend may sit between two decisions
            say("PASS" if hours <= limit else "FAIL",
                f"decisions are being recorded: newest {_age(newest_dec, now)} (limit {limit} h on a {now:%A})")
        sig_status = dict(db.query(Signal.status, func.count(Signal.id))
                          .filter(Signal.created_at >= now - timedelta(days=7)).group_by(Signal.status).all())
        say("INFO", f"signal statuses in 7 d: {sig_status or 'none'}")

    # ── D3 entry / SL / TP ──────────────────────────────────────────────────────────────────────────
    def _s3() -> None:

        head("D3 · entry, SL and TP as stored on the signals of the last 30 days")
        recent = (db.query(Signal.signal_id, Signal.direction, Signal.entry, Signal.sl, Signal.tp1, Signal.tp2, Signal.system,
                           Signal.raw_payload)
                  .filter(Signal.created_at >= now - timedelta(days=30)).order_by(Signal.created_at.desc()).all())
        # A level stored as 0 is "this signal has no such level", never a price: the brain sends tp2 0.0 for a
        # single-target signal, and the first production run of this report called eleven correct BUYs wrong.
        full = [r for r in recent if all((r.entry, r.sl, r.tp1)) and r.direction in ("BUY", "SELL")]
        wrong, between, moved = [], [], []

        def _planned_stop(r):
            """The stop the plan was MADE with, from the row's own `risk` — or None when the row does not say, or
            when that stop is the one the row still shows, or when it would itself be on the wrong side."""
            p = r.raw_payload if isinstance(r.raw_payload, dict) else {}
            try:
                risk = float(p.get("risk"))
            except (TypeError, ValueError):
                return None
            if risk <= 0 or abs(abs(r.entry - r.sl) - risk) <= 0.02 * max(risk, abs(r.entry - r.sl)):
                return None
            return round(r.entry - risk if r.direction == "BUY" else r.entry + risk, 6)

        for r in full:
            if r.direction == "BUY":
                ok = r.sl < r.entry < r.tp1 and (not r.tp2 or r.tp2 >= r.tp1)
                inside = r.entry <= r.sl < r.tp1
            else:
                ok = r.sl > r.entry > r.tp1 and (not r.tp2 or r.tp2 <= r.tp1)
                inside = r.tp1 < r.sl <= r.entry
            line = f"{r.signal_id} {r.system} {r.direction} entry {r.entry} sl {r.sl} tp1 {r.tp1} tp2 {r.tp2}"
            if ok:
                continue
            # v5.227 — A STOP BETWEEN THE ENTRY AND THE TARGET IS A WRONG STOP, NOT A MOVED ONE. 5.226 read the box's
            # one such row (a v7 BUY, entry 1.32977, sl 1.33, received already closed) as a break-even stop reported
            # after the trade, and stopped failing it. That was an inference, and it was wrong: the bot side read
            # its journal and its code on 24 Nov — the stop was 1.33 WHEN THE ORDER WAS PLACED (the stop engine
            # rounded 1.3294 to two decimals), the break-even move never rewrites the stop v7 reports, and so on
            # every v7 row `sl` is the stop as placed. No system is known to send a moved stop on this field. So the
            # row fails again, as the first production run had it, and the line says which kind it is.
            # v5.231 — A STOP THE SENDER'S OWN ROW SAYS WAS MOVED IS MOVED. Read on the box (W7, 24 Nov): the NQ-EA
            # posts the same plan on every event, and its row carries `risk`, the plan's own stop distance. That
            # plan was armed with its stop at 41.09 (entry 40.899 + risk 0.191, the right side), filled, and then
            # posted `sl_moved` with the stop at 40.882. So when a row's own `risk` puts the plan's stop on the
            # RIGHT side of the entry and the stop it now shows is a different one, the sender has said in its own
            # numbers that the stop moved: named, not failed. A row with no `risk` (v7's) says nothing of the kind
            # and still fails. This is the row's own evidence — not the shape of the row, which decided wrongly twice.
            was = _planned_stop(r)
            if inside and was is not None:
                moved.append((r.system or "", line + f" (the plan's own stop was {was:g})"))
                continue
            wrong.append(line)
            if inside:
                between.append((r.system or "", line))
        if not full:
            say("NOT TESTED", f"no signal of the last 30 days carries entry, SL and TP1 ({len(recent)} signals in the window)")
        else:
            say("PASS" if not wrong else "FAIL",
                f"{len(full)} signals carry all three levels; {len(full) - len(wrong)} have the stop and the target on the correct "
                f"sides of the entry for their direction" + (f"; {len(wrong)} do NOT: " + " | ".join(wrong[:4]) if wrong else ""))
            # v5.229 — ONE SENTENCE PER SENDER. 5.227 printed v7's fact ("the stop AS PLACED … never rewrites it") beside
            # every such row. The first night on the box a row of ANOTHER sender arrived (the NQ-EA, which posts the
            # same plan again on every event) and the line said of it what only v7's journal had established. What is
            # known is said per system; what is not known is said to be not known, and the row fails either way.
            if moved:
                names = ", ".join(sorted({sy or "(no system)" for sy, _ in moved}))
                say("INFO", f"{len(moved)} more from {names} show a stop between the entry and the target that the row's OWN "
                            f"`risk` says is not the plan's stop: the sender MOVED it after the plan was made (a lock or a "
                            f"trail). Counted as moved, not as wrong: " + " | ".join(ln for _, ln in moved[:3]))
            ours = [ln for sy, ln in between if sy == "v7"]
            other = [(sy, ln) for sy, ln in between if sy != "v7"]
            if ours:
                say("INFO", f"of the wrong ones, {len(ours)} from v7 carry the stop BETWEEN the entry and the target. This is NOT a "
                            f"break-even or trailed stop: v7 reports the stop AS PLACED and never rewrites it (the bot side's "
                            f"journal and code, 24 Nov) — the order went out with its stop on the wrong side. The sender's to "
                            f"correct; nothing on this platform changed the row: " + " | ".join(ours[:3]))
            if other:
                names = ", ".join(sorted({sy or "(no system)" for sy, _ in other}))
                say("INFO", f"of the wrong ones, {len(other)} from {names} carry the stop BETWEEN the entry and the target. Whether "
                            f"that sender posts the stop AS PLACED or AS MOVED is NOT established here — it is not v7, and v7's "
                            f"answer does not cover it. The sender's own posts decide (`scripts.reply_witness --only W7` reads "
                            f"them); until they do the row is counted as wrong: " + " | ".join(ln for _, ln in other[:3]))
        say("INFO", f"signals in 30 d without a full set of levels: {len(recent) - len(full)} of {len(recent)} "
                    "(a decision row without levels is normal for some sources; counted, not judged)")
        pc = watcher("payload_contract")
        say(word.get(pc, "NOT TESTED"), f"the payload contract watcher (append-only fields present on mirrored signals) reads {pc}")
        say("NOT TESTED", "the ARITHMETIC that produced those levels — it runs in the brain and v7, not on this platform; "
                          "the platform stores what they send. Their own journals are the witness for it")

    # ── D4 signal history ───────────────────────────────────────────────────────────────────────────
    def _s4() -> None:

        head("D4 · signal history")
        total, oldest, newest = db.query(func.count(Signal.id), func.min(Signal.created_at), func.max(Signal.created_at)).one()
        months = Counter(f"{_aware(c):%Y-%m}" for (c,) in db.query(Signal.created_at)
                         .filter(Signal.created_at >= now - timedelta(days=125)).all())
        say("PASS" if total and oldest and (now - _aware(oldest)).days >= 30 else ("NOT TESTED" if not total else "WARN"),
            f"{total} signals on record from {str(oldest)[:10]} to {str(newest)[:10]} · by month: "
            + " · ".join(f"{k} {v}" for k, v in sorted(months.items())))

    # ── D5 trade outcome tracking ───────────────────────────────────────────────────────────────────
    def _s5() -> None:

        head("D5 · trade outcome tracking")
        st = dict(db.query(Trade.status, func.count(Trade.id)).group_by(Trade.status).all())
        say("INFO", f"trades on record by status: {st}")
        opened7 = db.query(Trade).filter(Trade.open_time >= now - timedelta(days=7)).count()
        closed7 = db.query(Trade).filter(Trade.status == "closed", Trade.close_time >= now - timedelta(days=7)).count()
        closed14 = db.query(Trade).filter(Trade.status == "closed", Trade.close_time >= now - timedelta(days=14)).count()
        no_time = db.query(Trade).filter(Trade.status == "closed", Trade.close_time.is_(None)).count()
        say("PASS" if closed14 else "WARN",
            f"trades opened in 7 d: {opened7} · closed in 7 d: {closed7} · closed in 14 d: {closed14}"
            + ("" if closed14 else " — no trade has closed in 14 days: quiet, or the reporter is not sending closes"))
        say("PASS" if no_time == 0 else "FAIL", f"closed trades without a close time: {no_time}")
        linked = db.query(Trade).filter(Trade.open_time >= now - timedelta(days=30), Trade.signal_id.isnot(None)).count()
        all30 = db.query(Trade).filter(Trade.open_time >= now - timedelta(days=30)).count()
        say("INFO", f"trades of the last 30 d attributed to a signal: {linked} of {all30}")
        outcomes = dict(db.query(Signal.outcome, func.count(Signal.id))
                        .filter(Signal.created_at >= now - timedelta(days=30)).group_by(Signal.outcome).all())
        say("INFO", f"signal outcomes in 30 d: { {k or '(none yet)': v for k, v in outcomes.items()} }")
        hb = watcher("heartbeats")
        beats = [(a.login, _age(a.last_heartbeat_at, now)) for a in db.query(MT5Account).order_by(MT5Account.login).all()]
        say(word.get(hb, "NOT TESTED"), f"MT5 account heartbeats (who reports trades): watcher reads {hb} · {beats}")

    # ── D6 performance statistics ───────────────────────────────────────────────────────────────────
    def _s6() -> None:

        head("D6 · performance statistics (computed here, now, from the stored trades — the same functions the pages call)")
        from app.services.analytics import closed_trades, core_stats, full_report

        owners = [u for (u,) in db.query(Trade.user_id).filter(Trade.status == "closed").distinct().all()]
        if not owners:
            say("NOT TESTED", "no closed trade exists to compute statistics from")
        for uid in owners:
            try:
                trades = closed_trades(db, uid)
                stats = core_stats(trades)
                full_report(db, uid)
                n_db = db.query(Trade).filter_by(user_id=uid, status="closed").count()
                shown = {k: stats[k] for k in list(stats)[:5]}
                say("PASS" if len(trades) == n_db else "FAIL",
                    f"account owner #{uid}: statistics computed over {len(trades)} closed trades (the table holds {n_db}) · {shown}")
            except Exception as exc:            # noqa: BLE001
                say("FAIL", f"account owner #{uid}: the statistics functions raised {type(exc).__name__}: {str(exc)[:120]}")

    # ── D7 terminal and v7 desk ─────────────────────────────────────────────────────────────────────
    def _s7() -> None:

        head("D7 · v7 Desk and Terminal")
        v7_new = db.query(func.max(DecisionEvent.created_at)).filter(DecisionEvent.system.in_(("v7", "BSv7"))).scalar()
        say("INFO", f"newest v7 decision row: {_age(v7_new, now)}")
        say("NOT TESTED", "that the v7 Desk PAGE draws — `python -m scripts.page_timing` renders every page on this box and prints "
                          "its status and seconds (the line for /v7 is the test)")
        say("NOT TESTED", "the Terminal — it is another application in its own container; its own check is "
                          "`cd /srv/signalmesh-terminal && scripts/acceptance.sh` (must end 0 FAIL). What this platform owes it "
                          "— 200 on /chart/levels.json for an approved session — is tested by scripts.security_verify")

    # ── D8 strategies and historical records ────────────────────────────────────────────────────────
    def _s8() -> None:

        head("D8 · strategies and historical records (row counts and newest row, per table)")
        stamp_cols = ("created_at", "observed_at", "recorded_at", "detected_at", "open_time", "started_at", "ts", "at")
        wanted = ("strategies", "backtest_runs", "experiments", "ml_models", "holdout_spends", "saved_scans",
                  "scan_observations", "lane_observations", "session_candidates", "decision_records", "decision_events",
                  "signals", "signal_events", "trades", "market_snapshots", "market_briefs", "outlooks", "candles",
                  "audit_logs", "analyst_calls", "macro_observations", "event_reactions")
        est = {}
        if pg:
            est = dict(db.execute(text("SELECT relname, reltuples::bigint FROM pg_class WHERE relkind = 'r'")).all())
        empty = []
        for name in wanted:
            t = Base.metadata.tables.get(name)
            if t is None:
                continue
            big = est.get(name, 0) > 500_000
            n = est.get(name) if big else db.execute(text(f"SELECT COUNT(*) FROM {name}")).scalar()
            col = next((c for c in stamp_cols if c in t.c), None)
            newest = db.execute(text(f"SELECT MAX({col}) FROM {name}")).scalar() if col else None
            if not n:
                empty.append(name)
            say("INFO", f"{name:<20} {'about ' if big else ''}{n:>10,} rows" + (f" · newest {_age(newest, now)}" if col else ""))
        say("PASS", "every historical table above was read without error"
            + (f" · empty on this database: {', '.join(empty)}" if empty else ""))
        say("NOT TESTED", "whether a row count is what it was BEFORE the security releases — this tool has no earlier count of its own. "
                          "The purge of 24 Nov printed the kept accounts' trades (#4 204, #14 136, #2 53) against 198 / 136 / 53 "
                          "the evening before: nothing of theirs was removed, and #4's grew by live trades")
        lane = Base.metadata.tables.get("lane_observations")
        if lane is not None:
            col = next((c for c in stamp_cols if c in lane.c), None)
            newest = db.execute(text(f"SELECT MAX({col}) FROM lane_observations "
                                   "WHERE engine NOT IN ('auto-v2', 'scalp-v2', 'session-v2', 'swing-v2')")).scalar() if col else None
            newest = _aware(newest)
            if newest is None:
                say("NOT TESTED", "the Trade Desk lanes — no lane observation is stored")
            else:
                hours = (now - newest).total_seconds() / 3600
                limit = 80 if now.weekday() in (0, 5, 6) else 30
                say("PASS" if hours <= limit else "WARN",
                    f"the Trade Desk lanes are recording: newest lane observation {_age(newest, now)} (limit {limit} h on a {now:%A})")

    # ── E2 database ─────────────────────────────────────────────────────────────────────────────────
    def _s9() -> None:

        head("E2 · database")
        from app.services.schema_guard import check_schema

        sg = check_schema(engine)
        say("PASS" if sg["state"] == "MATCH" else "FAIL",
            f"schema guard: {sg['state']} — {sg['checked_tables']} tables, {sg['checked_columns']} columns compared with the models"
            + (f" · missing {sg['missing_columns'] or sg['missing_tables'] or sg['missing_indexes'] or sg['stray_unique']}" if sg["state"] != "MATCH" else ""))
        if not pg:
            say("NOT TESTED", f"server-level checks — this database is {engine.dialect.name}, not PostgreSQL")
        else:
            ver = db.execute(text("SHOW server_version")).scalar()
            size = db.execute(text("SELECT pg_size_pretty(pg_database_size(current_database()))")).scalar()
            say("INFO", f"PostgreSQL {ver} · database size {size}")
            used = db.execute(text("SELECT COUNT(*) FROM pg_stat_activity")).scalar()
            cap = int(db.execute(text("SHOW max_connections")).scalar())
            say("PASS" if used < 0.8 * cap else "WARN", f"connections in use: {used} of {cap}")
            longest = db.execute(text(
                "SELECT COALESCE(MAX(GREATEST(EXTRACT(EPOCH FROM (clock_timestamp() - query_start)), 0)), 0) FROM pg_stat_activity "
                "WHERE state = 'active' AND pid <> pg_backend_pid() AND backend_type = 'client backend'")).scalar()
            say("PASS" if longest < 300 else "WARN", f"longest statement running right now: {int(longest)} s")
            waiting = db.execute(text("SELECT COUNT(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'")).scalar()
            say("PASS" if waiting == 0 else "WARN", f"sessions waiting on a lock: {waiting}")
            bad_idx = db.execute(text(
                "SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE NOT i.indisvalid")).scalars().all()
            say("PASS" if not bad_idx else "FAIL", f"invalid indexes: {bad_idx or 'none'}")
            top = db.execute(text(
                "SELECT c.relname, pg_size_pretty(pg_total_relation_size(c.oid)), s.n_live_tup, s.n_dead_tup, "
                "COALESCE(to_char(GREATEST(s.last_autovacuum, s.last_vacuum), 'YYYY-MM-DD'), 'never') "
                "FROM pg_class c JOIN pg_stat_user_tables s ON s.relid = c.oid "
                "ORDER BY pg_total_relation_size(c.oid) DESC LIMIT 6")).all()
            for name, sz, live, dead, vac in top:
                ratio = dead / max(live, 1)
                say("WARN" if ratio > 0.3 and dead > 100_000 else "INFO",
                    f"table {name}: {sz} · about {live:,} live rows · {dead:,} dead ({ratio:.0%}) · last vacuum {vac}")

    # ── E3 API errors ───────────────────────────────────────────────────────────────────────────────
    def _s10() -> None:

        head("E3 · ingest and API errors recorded in the last 24 hours (webhook log)")
        day = now - timedelta(hours=24)
        total = db.query(WebhookLog).filter(WebhookLog.created_at >= day).count()
        errs = (db.query(WebhookLog.endpoint, WebhookLog.status_code, func.count(WebhookLog.id))
                .filter(WebhookLog.created_at >= day, WebhookLog.status_code >= 400)
                .group_by(WebhookLog.endpoint, WebhookLog.status_code).order_by(func.count(WebhookLog.id).desc()).limit(8).all())
        n5 = sum(n for _, code, n in errs if code >= 500)
        n4 = sum(n for _, code, n in errs if code < 500)
        say("FAIL" if n5 else "WARN" if n4 else ("PASS" if total else "NOT TESTED"),
            f"{total} ingest requests logged · {n5} answered 5xx · {n4} answered 4xx"
            + (" · " + " | ".join(f"{e} {c} ×{n}" for e, c, n in errs) if errs else "")
            + ("" if total else " — nothing was logged in 24 h, so there is nothing to judge"))
        say("NOT TESTED", "errors of PAGE requests and tracebacks — they are in the container log, not in a table: the shell "
                          "block of the runbook counts them (`docker compose logs --since 24h app | grep -c Traceback`)")

    # ── E5 backups ──────────────────────────────────────────────────────────────────────────────────
    def _s11() -> None:

        head("E5 · backups this container can see (/backups is the host's ./backups, read-only)")
        try:
            files = sorted(((os.path.getmtime(os.path.join("/backups", f)), f, os.path.getsize(os.path.join("/backups", f)))
                            for f in os.listdir("/backups")), reverse=True)
        except OSError:
            files = None
        if files is None:
            say("NOT TESTED", "/backups is not mounted in this container")
        elif not files:
            say("FAIL", "the backups folder is empty")
        else:
            for mtime, name, size in files[:4]:
                say("INFO", f"{name} · {size / 1e6:,.0f} MB · {_age(datetime.fromtimestamp(mtime, timezone.utc), now)}")
            newest_h = (now.timestamp() - files[0][0]) / 3600
            say("PASS" if newest_h <= 26 and files[0][2] > 1e6 else "WARN",
                f"newest backup is {newest_h:.0f} h old" + ("" if newest_h <= 26 else
                " — older than a day: no scheduled backup is writing here (the files seen are the hand-made pre-release ones)"))
            say("NOT TESTED", "that a backup can be RESTORED — only a restore proves it; the runbook has the drill "
                              "(restore the newest file into a scratch database, compare row counts, drop it)")

    # ── the two hunters ─────────────────────────────────────────────────────────────────────────────
    def _s12() -> None:

        head("D8 · the two hunters (their own processes) — by the heartbeats THEY wrote, not by the container's label")
        # `docker compose ps` printed "unhealthy" for both on 2026-11-24. That label is the image's HTTP
        # healthcheck asking a process that serves no HTTP — it can only ever answer unhealthy, so it says
        # nothing either way. What a hunter did is in its own heartbeat table.
        for label, table in (("Stock Hunter", "sh_heartbeats"), ("Crypto Hunter", "ch_heartbeats")):
            try:
                rows = db.execute(text(
                    f"SELECT job, status, started_at, finished_at, note FROM {table} "      # noqa: S608 — two fixed names
                    "ORDER BY started_at DESC LIMIT 400")).all()
            except Exception as exc:            # noqa: BLE001
                db.rollback()
                say("NOT TESTED", f"{label}: {table} could not be read ({type(exc).__name__})")
                continue
            if not rows:
                say("NOT TESTED", f"{label}: no heartbeat was ever written — its loop is not switched on here "
                                  f"(BB_{label.split()[0].upper()}HUNTER_ENABLED), or it has never completed a job")
                continue
            day = [r for r in rows if _aware(r.started_at) and (now - _aware(r.started_at)) <= timedelta(hours=24)]
            by = Counter(r.status for r in day)
            newest = rows[0]
            done = next((r for r in rows if r.status == "COMPLETE"), None)
            verdict = ("PASS" if by.get("COMPLETE") and newest.status != "FAILED"
                       else "WARN" if done is not None and (now - _aware(done.started_at)) <= timedelta(hours=72) else "FAIL")
            say(verdict, f"{label}: newest job {newest.job} {newest.status} {_age(newest.started_at, now)}"
                + (f" ({(newest.note or '')[:90]})" if newest.status == "FAILED" and newest.note else "")
                + f" · last 24 h: {dict(by) or 'no job started'}"
                + ("" if done is None else f" · last COMPLETE {_age(done.started_at, now)}")
                + " · PASS = a job completed in 24 h and the newest did not fail")

    try:
        section(_s0)
        section(_s1)
        section(_s2)
        section(_s3)
        section(_s4)
        section(_s5)
        section(_s6)
        section(_s7)
        section(_s8)
        section(_s9)
        section(_s10)
        section(_s11)
        section(_s12)
    finally:
        db.rollback()
        db.close()

    print(f"\nRESULT — PASS {RESULTS['PASS']} · FAIL {RESULTS['FAIL']} · WARN {RESULTS['WARN']} · NOT TESTED {RESULTS['NOT TESTED']}")
    for f in FAILS:
        print(f"  FAILED: {f[:220]}")
    return 1 if RESULTS["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())

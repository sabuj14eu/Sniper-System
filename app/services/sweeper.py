"""Background sweeper — the platform's watchdog. Runs every minute:

1. Bot-offline detection: active MT5 accounts whose heartbeat went stale get
   one 'bot_offline' notification per outage (Iron Rule 5: silence is the
   signal, not a green endpoint).
2. Risk flag: daily-loss limit and max-consecutive-losses breaches set the
   platform's emergency-stop FLAG automatically, audited and notified.
   NO EXECUTOR READS THAT FLAG (audit RM-01): no route serves it to one —
   this docstring said "Executors poll /api/v1 for the stop flag" until
   5.238 and no such route ever existed. The executors obey their own
   GLOBAL_STOP / kill switch. The flag is a record; it halts nothing.
3. Subscriptions: expiry reminders 3 days out; auto-renew from wallet at
   expiry (one retry per sweep while past_due); downgrade to expired when
   renewal cannot be paid.

Called from the app lifespan task; also callable directly (tests, cron).
"""
from __future__ import annotations

import os
import logging
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.billing import Plan, Subscription
from app.models.trading import MT5Account, RiskLimits, Trade
from app.models.user import AuditLog, User, utcnow
from app.services import stop_flag
from app.services.notify import notify_user

log = logging.getLogger("brotherbot.sweeper")

HEARTBEAT_STALE_SECONDS = 600


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def sweep_offline_bots(db: Session) -> int:
    now = utcnow()
    flagged = 0
    for acc in db.query(MT5Account).filter(MT5Account.status == "active").all():
        stale = acc.last_heartbeat_at is None or (
            (now - _aware(acc.last_heartbeat_at)).total_seconds() > HEARTBEAT_STALE_SECONDS
        )
        if stale and not acc.offline_notified and acc.last_heartbeat_at is not None:
            acc.offline_notified = True
            flagged += 1
            notify_user(db, acc.user_id, "bot_offline", f"Bot offline: {acc.account_name}",
                        "No heartbeat for 10+ minutes. Check your VPS/executor.",
                        telegram_event="system_alert", commit=False)
        elif not stale and acc.offline_notified:
            acc.offline_notified = False
            notify_user(db, acc.user_id, "system", f"Bot back online: {acc.account_name}",
                        "Heartbeats resumed.", telegram_event="system_alert", commit=False)
    db.commit()
    return flagged


def sweep_risk(db: Session) -> int:
    """Set the platform's emergency-stop flag on daily-loss or consecutive-loss
    breaches. A record and a notification — no executor reads it (RM-01)."""
    stopped = 0
    today = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    for limits in db.query(RiskLimits).filter(RiskLimits.emergency_stop.is_(False)).all():
        accounts = db.query(MT5Account).filter_by(user_id=limits.user_id).all()
        baseline = sum(a.balance for a in accounts)
        if baseline <= 0:
            continue
        closed_today = (
            db.query(Trade)
            .filter(Trade.user_id == limits.user_id, Trade.status == "closed", Trade.close_time >= today)
            .order_by(Trade.close_time)
            .all()
        )
        day_pnl = sum(t.net_profit for t in closed_today)
        streak = 0
        for t in reversed(closed_today):
            if t.net_profit < 0:
                streak += 1
            else:
                break

        reason = None
        if day_pnl <= -(limits.daily_loss_limit / 100 * baseline):
            reason = f"daily loss limit hit ({day_pnl:.2f} vs {limits.daily_loss_limit}% of {baseline:.0f})"
        elif limits.max_consecutive_losses and streak >= limits.max_consecutive_losses:
            reason = f"{streak} consecutive losses (limit {limits.max_consecutive_losses})"

        if reason:
            limits.emergency_stop = True
            limits.emergency_stop_at = utcnow()
            stopped += 1
            db.add(AuditLog(user_id=limits.user_id, actor="system", action="risk_change",
                            detail=stop_flag.audit_auto(reason)))
            notify_user(db, limits.user_id, "margin_warning", stop_flag.NOTIFY_AUTO_TITLE,
                        stop_flag.notify_auto_body(reason),
                        telegram_event="system_alert", commit=False)
    db.commit()
    return stopped


def sweep_subscriptions(db: Session) -> int:
    now = utcnow()
    touched = 0
    for sub in db.query(Subscription).filter(Subscription.status == "active").all():
        if not sub.expires_at:
            continue
        expires = _aware(sub.expires_at)
        if timedelta(0) < expires - now <= timedelta(days=3):
            already = (
                db.query(AuditLog)
                .filter(AuditLog.user_id == sub.user_id, AuditLog.action == "subscription_reminder",
                        AuditLog.created_at >= now - timedelta(days=1))
                .first()
            )
            if not already:
                db.add(AuditLog(user_id=sub.user_id, actor="system", action="subscription_reminder",
                                detail=f"expires {expires:%Y-%m-%d}"))
                notify_user(db, sub.user_id, "subscription_expiry", "Subscription expiring soon",
                            f"Your plan renews/expires on {expires:%Y-%m-%d}. Top up your wallet to avoid downgrade.",
                            telegram_event="subscription_reminder", commit=False)
                touched += 1
        elif expires <= now:
            user = db.get(User, sub.user_id)
            plan = db.get(Plan, sub.plan_id)
            renewed = False
            if sub.auto_renew and user and plan and plan.price_monthly > 0:
                from app.services.billing import subscribe

                try:
                    db.commit()  # flush reminder state before nested commit inside subscribe()
                    subscribe(db, user, plan)
                    renewed = True
                    notify_user(db, sub.user_id, "system", "Subscription renewed",
                                f"{plan.name} renewed from your wallet.", commit=False)
                except ValueError:
                    pass  # insufficient balance — falls through to expiry
            if not renewed:
                sub.status = "expired"
                notify_user(db, sub.user_id, "subscription_expiry", "Subscription expired",
                            "Auto-renewal failed (insufficient wallet balance). You are on the Free plan.",
                            telegram_event="subscription_reminder", commit=False)
            touched += 1
    db.commit()
    return touched


def _news_pull() -> str:
    """v5.81 — the headline feeds, pulled by the app itself (INC-0014)."""
    try:
        from app.services.news_pull import maybe_pull

        return maybe_pull()
    except Exception as exc:                     # noqa: BLE001
        log.warning("news pull scheduling fault: %s", exc)
        return "fault"


def _macro_pull() -> str:
    """v5.136 — the official macro series behind the calendar (FRED), pulled by the app itself."""
    try:
        from app.services.macro_sources import maybe_pull

        return maybe_pull()
    except Exception as exc:                     # noqa: BLE001
        log.warning("macro pull scheduling fault: %s", exc)
        return "fault"


def _stress_pull() -> str:
    """v5.268 — the Stress Monitor's own series (FRED), pulled by the app itself. Display data only."""
    try:
        from app.services.stress_monitor import maybe_pull

        return maybe_pull()
    except Exception as exc:                     # noqa: BLE001
        log.warning("stress pull scheduling fault: %s", exc)
        return "fault"


def _nowcast_live() -> str:
    """v5.275 — our own number before each release: refresh first prints, score what printed, write what can
    honestly be written. Display and evidence only; nothing reads the rows but the /macro page."""
    try:
        from app.services.macro_nowcast_live import maybe_run

        return maybe_run()
    except Exception as exc:                     # noqa: BLE001
        log.warning("live nowcast scheduling fault: %s", exc)
        return "fault"


def _cot_pull() -> str:
    """v5.109 — the CFTC Commitments of Traders rows (weekly), pulled by the app itself."""
    try:
        from app.services.cot import maybe_pull

        return maybe_pull()
    except Exception as exc:                     # noqa: BLE001
        log.warning("cot pull scheduling fault: %s", exc)
        return "fault"


# v5.226 — HOW LONG A SWEEP TAKES, AND WHERE. The loop is "sleep 60 s, sweep, repeat" and this file's own comment
# says a sweep is a minute. On 2026-11-24 the box's watchers recorded at 17:02:16 and 17:08:00 and not again by
# 17:13:30: a round was taking five to eight minutes, the ten watchers together 1.3–5.9 s of it, and nothing recorded
# what took the rest. `timed()` wraps one sweep: a second thread looks at the sweep's stack once a second and counts
# which function `run_sweep` is inside. It changes no step and no order; it reads a stack. The result is kept in
# LAST_SWEEP for the watcher `sweep_cadence` and logged at WARNING when a sweep passes SLOW_SWEEP_S.
LAST_SWEEP: dict = {}
SLOW_SWEEP_S = 180


SWEEP_STALE_MIN = 10


def process_status(db, now=None) -> tuple[str, str, str]:
    """(word, colour, why) for the admin page's sweeper line — from the sweep's own last REPORT, not from a
    switch. v5.236: the sweep runs in its own process, so `BB_SWEEPER_ENABLED` in a web worker says nothing
    about it; the line used to print UP whenever that flag was true (a status from a setting, Iron Rule 5).
    The watcher `sweep_cadence` is written by every sweep: its age is the heartbeat."""
    from datetime import datetime, timezone

    from app.models.platform import EngineeringCheck

    row = db.query(EngineeringCheck).filter_by(name="sweep_cadence").first()
    last = getattr(row, "last_run_at", None)
    if last is None:
        return "UNKNOWN", "yellow", "no sweep has reported yet (the first one after a start takes a few minutes)"
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    age = ((now or datetime.now(timezone.utc)) - last).total_seconds() / 60
    if age > SWEEP_STALE_MIN:
        return "STALE", "red", f"the last sweep reported {age:.0f} min ago (over {SWEEP_STALE_MIN}) — is the sweeper service running?"
    why = f"its own process (service `sweeper`) · last report {age:.0f} min ago"
    # v5.293 — the version in the sweeper's own newest report against the version of the app that draws this line.
    # From 19 to 22 Dec 2026 they differed (5.290 and 5.291) and this line read UP: the sweeper WAS sweeping, into
    # rows the app could not read. A split is said here, in red; nothing is restarted by this code.
    try:
        from app.services.version_split import sweeper_version

        kind, sentence = sweeper_version(db, now)
    except Exception as exc:                     # noqa: BLE001 — the version word never costs the status line
        kind, sentence = "WAIT", f"its version could not be read: {type(exc).__name__}"
    if kind == "SPLIT":
        return "VERSION SPLIT", "red", f"{sentence} · it is sweeping: last report {age:.0f} min ago"
    return "UP", "green", f"{why} · {sentence}"


_QUIET_THREADS = {"MainThread", "sweep-timer"}
_QUIET_PREFIXES = ("asyncio", "AnyIO", "ThreadPoolExecutor", "pool-", "Thread-", "QueueFeederThread")


def rss_mb() -> float | None:
    """This process's resident memory in MB, from /proc (Linux); None where that cannot be read. v5.236 — on
    1 Dec 2026 the worker that ran the sweep was found at 2.3 GB after 26 minutes, and nothing said which step
    took it. The sampler below now notes the memory with the time, so the next paste names the step."""
    try:
        with open("/proc/self/statm", encoding="ascii") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1048576
    except (OSError, ValueError, IndexError, AttributeError):
        return None


@contextmanager
def timed(sample_s: float = 1.0):
    import sys
    import threading
    from collections import Counter
    from pathlib import Path

    me = threading.get_ident()
    t0 = time.monotonic()
    stop = threading.Event()
    tally: Counter = Counter()
    grew: Counter = Counter()                    # v5.236 — MB of resident memory gained while each step was running
    rss0 = rss_mb()
    seen = {"rss": rss0}

    def sampler() -> None:
        while not stop.wait(sample_s):
            try:
                frame, chain = sys._current_frames().get(me), []
                while frame is not None:
                    chain.append(frame)
                    frame = frame.f_back
                label = "outside run_sweep"
                for i, f in enumerate(chain):                  # chain[0] is the deepest frame
                    if f.f_code.co_name == "run_sweep":
                        callee = chain[i - 1] if i else None
                        label = (f"{Path(callee.f_code.co_filename).stem}.{callee.f_code.co_name}" if callee is not None
                                 else f"run_sweep itself (line {f.f_lineno})")
                        break
                tally[label] += sample_s
                now_mb = rss_mb()
                if now_mb is not None and seen["rss"] is not None and now_mb > seen["rss"]:
                    # v5.237 — memory is the PROCESS's, and the sweep is not its only thread: the snapshots
                    # (evidence-lab took 545 s on 1 Dec) compute in background threads of the same process.
                    # A gain is filed under the step AND the background threads alive at that moment, so a
                    # step is never blamed alone for memory another thread took.
                    others = sorted(th.name for th in threading.enumerate()
                                    if th.ident != me and th.name not in _QUIET_THREADS and not th.name.startswith(_QUIET_PREFIXES))
                    grew[label + (f" [while {', '.join(others[:3])} ran]" if others else "")] += now_mb - seen["rss"]
                seen["rss"] = now_mb
            except Exception:                    # noqa: BLE001 — a timer must never be the thing that breaks a sweep
                return

    thread = threading.Thread(target=sampler, daemon=True, name="sweep-timer")
    thread.start()
    try:
        yield
    finally:
        stop.set()
        seconds = time.monotonic() - t0
        where = [(k, round(v, 1)) for k, v in tally.most_common(5)]
        LAST_SWEEP.clear()
        LAST_SWEEP.update(finished=time.time(), seconds=round(seconds, 1), where=where, rss_start_mb=rss0,
                          rss_end_mb=rss_mb(), grew=[(k, round(v)) for k, v in grew.most_common(4) if v >= 1])
        if seconds > SLOW_SWEEP_S:
            log.warning("SLOW SWEEP %.0f s — where the time went: %s", seconds,
                        ", ".join(f"{k} {v:.0f} s" for k, v in where) or "not sampled")


def register_warmed_snapshots() -> None:
    """Put every snapshot the sweep warms into the registry of THIS process. `warm_all` warms what is
    registered, and a snapshot registers itself when its module is imported — so a module nobody imports
    here is never warmed here.

    v5.292 — `lane_cells` was missing from this list. It was never needed while the sweep ran inside a web
    worker (every router was imported there). Since 5.236 the sweep is its own process and imports only what a
    sweep imports: the history cells (`lane-cells`, `lane-cells-v2`) were warmed only after some sweep step
    happened to reach `desk.lane_history` — an accident of what the market held, not a schedule. Until then
    each web worker computed its own copy when its copy passed twice the TTL (20 minutes), while the desk said
    "refreshed about every 10 minutes". No TTL, no rule and no number is changed: this names who refreshes."""
    import app.services.hits_snapshot  # noqa: F401 — registers hits-14
    import app.services.macro_engine_snapshot  # noqa: F401 — registers macro-engine (v5.136)
    from app.services import evidence_lab  # noqa: F401 — registers evidence-lab
    import app.services.early_move  # noqa: F401 — registers early-move (v5.289)
    import app.services.lane_cells  # noqa: F401 — registers lane-cells and lane-cells-v2 (v5.292)
    import app.services.source_cards  # noqa: F401 — registers source-cards (v5.293: the same fault; 0 computes in the sweeper's log, 6 Dec)


def run_sweep(db: Session) -> dict:
    from app.services.outcomes import compute_outcomes

    result = {
        "offline_flagged": sweep_offline_bots(db),
        "auto_stops": sweep_risk(db),
        "subscriptions": sweep_subscriptions(db),
        "scan_outcomes": compute_outcomes(db),
    }
    from app.services.research_engine import maybe_run_nightly

    if maybe_run_nightly(db):
        result["nightly_research"] = "started"
    # P2: one batch of blind Bot-vs-AI rounds per session window, so the
    # SESSION CALL card always has a comparable AI line and the experiment
    # samples on a fixed schedule. Failures stay inside the AI lane.
    try:
        from app.services.ai_analyst import maybe_auto_rounds

        n = maybe_auto_rounds(db)
        if n:
            result["ai_rounds"] = n
    except Exception:
        log.exception("auto ai rounds failed")
    # v2.8: freeze News Scenario records before HIGH events and score the
    # matured ones — the news-plan edge experiment samples automatically.
    try:
        from app.services.news_scenarios import evaluate, maybe_record

        n = maybe_record(db)
        if n:
            result["news_scenarios"] = n
        n = evaluate(db)
        if n:
            result["news_scored"] = n
    except Exception:
        log.exception("news scenarios failed")
    # v4.0 PHASE 1: the sensor writes to the memory — every lane, every
    # symbol, once per closed bar; matured rows scored by fixed rules.
    try:
        from app.services.collector import record_all, resolve_all

        n = record_all(db)
        if n:
            result["lane_obs"] = n
        n = resolve_all(db)
        if n:
            result["lane_scored"] = n
    except Exception:
        log.exception("phase-1 collector failed")
    # JOB 4 — the v2 lane engines record their own rows (OFF unless BB_LANES_V2_RECORD=true; a no-op then).
    try:
        from app.services.lanes_v2 import record_all_v2

        n = record_all_v2(db)
        if n:
            result["lane_obs_v2"] = n
    except Exception:
        db.rollback()
        log.exception("lanes-v2 recorder failed")
    # lane-resolve-v2 — the SECOND reading of the same rows, in its own columns and its own step, so a
    # failure here cannot reach the v1 scorer above. Returns 0 while the columns are not migrated.
    try:
        from app.services.collector_v2 import resolve_all_v2

        n = resolve_all_v2(db)
        if n:
            result["lane_scored_v2"] = n
    except Exception:
        db.rollback()
        log.exception("lane-resolve-v2 failed")
    # v5.208 — the analyst ledger: a pending outside call whose target, invalidation or expiry the closed
    # candles have reached gets its outcome filled ONCE. A filled row is never read again.
    try:
        from app.services.analyst_ledger import resolve_pending

        n = resolve_pending(db)
        if n:
            result["analyst_calls"] = n
    except Exception:
        log.exception("analyst ledger resolve failed")
    # v5.210 — the system records its own daily reading as a call (system-daily-call-v1): nobody types it.
    # After the resolve above, so a call the candles have just closed frees its asset for the next daily bar.
    try:
        from app.services.analyst_ledger import record_system_calls

        n = record_system_calls(db)
        if n:
            result["system_calls"] = n
    except Exception:
        log.exception("system daily call failed")
    # v5.12 — warm the desk's evidence line. It is cached for 10 minutes
    # but a cold miss costs 2.2 s, and the person paying it would be
    # whoever opened the Trade Desk first after a restart — exactly the
    # reader the split was meant to protect.
    try:
        from app.services.evidence_lab import desk_summary

        desk_summary(db)
    except Exception:
        log.exception("desk evidence warm failed")
    # v5.125 — the whole lab, off the request path: kick a recompute when
    # the snapshot is older than its TTL (never blocks the sweep)
    try:
        from app.services.snapshots import warm_all

        register_warmed_snapshots()
        warm_all(db)
    except Exception:
        log.exception("evidence lab warm failed")
    # v5.00 — the engineering watchers (observability Part 1 §2). Every
    # sweep is a minute; the checks are cheap read models and their own
    # board records when each last ran, so a stalled watcher is visible
    # rather than assumed healthy.
    #
    # ON ITS OWN SESSION, deliberately. run_checks commits (an incident
    # must survive the sweep that found it), and the first version shared
    # this one: a single UNIQUE violation inside a watcher rolled back the
    # sweeper's transaction and every stage AFTER it — management journal,
    # candle prune, event recorder, market brief — died with
    # PendingRollbackError. A monitor may never take down the thing it
    # monitors, so it gets its own transaction and cannot reach this one.
    try:
        from app.database import SessionLocal
        from app.services.engineering import run_checks

        edb = SessionLocal()
        try:
            res = run_checks(edb)
            bad = [k for k, v in res.items() if v["status"] in ("RED", "AMBER")]
            if bad:
                result["engineering"] = ",".join(sorted(bad))
        finally:
            edb.close()
    except Exception:
        log.exception("engineering checks failed")
    # v5.294 — RED alerts: the board the watchers just wrote is read, a watcher that turned RED is told on Telegram
    # to every admin with a verified bot, followed until it recovers, and what happened to each message is kept
    # (services/watcher_alerts.py). ON ITS OWN SESSION, for the reason given above: it commits, and a notification
    # layer may never take down the sweep whose findings it announces. It restarts and repairs nothing.
    try:
        from app.database import SessionLocal as _SLA
        from app.services import watcher_alerts

        adb = _SLA()
        try:
            said = watcher_alerts.summary(watcher_alerts.process(adb))
            if said:
                result["alerts"] = said
        finally:
            adb.close()
    except Exception:
        log.exception("alert step failed")
    # v5.139 — economic-event reactions v2: every (release, asset) window that
    # has closed, from closed candles, at most every 10 minutes. Own session.
    try:
        from app.database import SessionLocal as _SL2
        from app.services.macro_reactions import maybe_record

        rdb = _SL2()
        try:
            rec = maybe_record(rdb)
            if rec and rec.get("written"):
                result["macro_reactions"] = rec["written"]
        finally:
            rdb.close()
    except Exception:
        log.exception("macro reactions record failed")
    # v5.323 — Investment Plan: tell the OWNER of a saved plan once when it turns DUE, TARGET REACHED or PROVEN WRONG
    # (his word of 1 Jan 2027). A note to the person who made the plan: no signal, no order, nothing reads it. At most
    # every 30 minutes, on its own session, and a fault of it costs this step only.
    try:
        from app.database import SessionLocal as _SL3
        from app.services.investplan_watch import maybe_run as _ip_watch

        idb = _SL3()
        try:
            told = _ip_watch(idb)
            if told and told.get("told"):
                result["investplan_told"] = told["told"]
        finally:
            idb.close()
    except Exception:
        log.exception("investment plan watch failed")
    # v5.325 — the asset reading's TEST RECORD (his word of 2 Jan 2027: "make another test engine"): once per closed
    # daily bar the reading of each asset is written down, and scored by the next daily bar and the fifth. A record,
    # never a signal: no plan, gate, lane or order reads it. At most every ten minutes, on its own session, and a
    # fault of it costs this step only.
    try:
        from app.database import SessionLocal as _SL4
        from app.services.asset_reading import maybe_run as _reading_pass

        adb = _SL4()
        try:
            did = _reading_pass(adb)
            if did and (did.get("written") or did.get("scored")):
                result["asset_readings"] = {"written": did["written"], "scored": did["scored"]}
        finally:
            adb.close()
    except Exception:
        log.exception("asset reading record failed")
    # v5.326 — the PROVING GROUND (his word of 2 Jan 2027: "automatic validation … automatically suspend a strategy
    # … never silently resume"): once an hour every strategy's stored record is measured again and its state moved
    # by printed rules, each move written down. A verdict about a record, never a signal: nothing that plans,
    # gates or sends reads it. On its own session; a fault of it costs this step only.
    try:
        from app.database import SessionLocal as _SL5
        from app.services.proving import maybe_run as _proving_pass

        pdb = _SL5()
        try:
            did = _proving_pass(pdb)
            if did:
                result["proving"] = {"units": did["units"], "moved": did["moved"]}
        finally:
            pdb.close()
    except Exception:
        log.exception("proving ground pass failed")
    # v5.135 — one immutable soak record per soak day, by the sweeper, on
    # its own session for the same reason as the watchers above: the
    # board is computed over seven days of rows and its commit must never
    # poison this transaction. The page still never runs the command.
    try:
        from app.database import SessionLocal as _SL
        from app.services.soak import maybe_record_daily

        sdb = _SL()
        try:
            rec = maybe_record_daily(sdb)
            if rec:
                result["soak_record"] = rec.get("snapshot_id")
        finally:
            sdb.close()
    except Exception:
        log.exception("daily soak record failed")
    # v4.29: judge every open position and journal what changed. The
    # desk_messages journal is the only route any management rule has to
    # Phase 2 validation — display without a journal is unauditable.
    try:
        from app.services.mgmt import emit

        n = emit(db)
        if n:
            result["desk_messages"] = n
    except Exception:
        log.exception("management engine emit failed")
    # v4.29: prune 1m candles beyond the retention window. 1m exists for
    # true MAE/MFE replay and is huge (~1440 rows/symbol/day); the window
    # (default 90 days) far exceeds how long a trade waits to be measured.
    # ONLY tf="1m" is ever touched — deleting any other timeframe would be
    # deleting research history.
    try:
        from datetime import timedelta as _td

        from app.config import get_settings as _gs
        from app.models.trading import Candle as _Candle
        from app.models.user import utcnow as _now

        days = _gs().candle_1m_retention_days
        if days > 0:
            n = (db.query(_Candle)
                 .filter(_Candle.tf == "1m",
                         _Candle.ts < _now() - _td(days=days))
                 .delete(synchronize_session=False))
            if n:
                db.commit()
                result["candles_1m_pruned"] = n
    except Exception:
        log.exception("1m candle prune failed")
    # v5.303: webhook_logs — telemetry receipts older than the window (app/services/keeping.py). Only the three
    # telemetry endpoints; the signal and decision doors are never touched. Due once a day; bounded per run.
    try:
        from app.services.keeping import run_due as _keeping_due

        kept = _keeping_due(db)
        if kept and kept.get("deleted"):
            result["telemetry_receipts_pruned"] = kept["deleted"]
            if kept.get("more"):
                result["telemetry_receipts_more"] = True
    except Exception:
        db.rollback()
        log.exception("telemetry receipt prune failed")
    # v4.24: record what the dollar and the yield curve did around each
    # closed economic event, next to what the asset did. EVIDENCE ONLY —
    # no rule reads it, and a missing macro leg never blocks a row.
    try:
        from app.services.reaction import record_reactions

        n = record_reactions(db)
        if n:
            result["event_reactions"] = n
    except Exception:
        log.exception("event reaction recorder failed")
    # v4.1: one Market Brief per asset per session block. Context layer —
    # it never touches the trading pipeline.
    try:
        from app.services.brief import maybe_refresh

        n = maybe_refresh(db)
        if n:
            result["briefs"] = n
    except Exception:
        log.exception("market brief refresh failed")
    # v4.2: score market-state snapshots whose observation window has
    # CLOSED. Never earlier — an outcome written inside the window would be
    # look-ahead in the dataset the learning layer will read.
    try:
        from app.services.market_memory import resolve_snapshots

        n = resolve_snapshots(db)
        if n:
            result["snapshots_resolved"] = n
    except Exception:
        log.exception("snapshot resolution failed")
    # v3.6: capture PRE-COUNCIL candidates, link the council verdict and
    # score matured ones — the candidate->call conversion measures itself.
    try:
        from app.services.candidates import refresh as _cand_refresh

        for k, v in _cand_refresh(db).items():
            if v:
                result[f"cand_{k}"] = v
    except Exception:
        log.exception("candidate funnel failed")
    # v5.235 — copy the SignalMesh Terminal's v18 fires into their OWN table (GET only; never the
    # `signals` mirror, never a lane, gate or executor). The terminal being down costs this step only.
    try:
        from app.services.terminal_v18 import pull as _terminal_pull

        tp = _terminal_pull(db)
        if tp.get("added"):
            result["terminal_v18_added"] = tp["added"]
    except Exception:
        db.rollback()
        log.exception("terminal v18 pull failed")
    if any(result.values()):
        log.info("sweep: %s", result)
    result["news_pull"] = _news_pull()
    result["cot_pull"] = _cot_pull()
    result["macro_pull"] = _macro_pull()
    result["stress_pull"] = _stress_pull()
    result["nowcast_live"] = _nowcast_live()
    # v5.82 — the live opportunity board: build from the newest snapshots,
    # reconcile against the stored setup states, send the transition
    # alerts. The ONLY place that writes live_opp_states or sends — a
    # page render never does, so a refresh cannot duplicate an alert.
    try:
        from app.services.live_opps import sweep as _live_sweep

        lr = _live_sweep(db)
        if lr.get("alerts") or lr.get("death_alerts") or lr.get("fault"):
            result["live_opps"] = lr
    except Exception:
        log.exception("live opportunities failed")
    # v5.289 — the Asset Radar: reconcile the newest radar against its memory
    # row and send the transition alerts. The ONLY sender of `early_move`;
    # a page render never writes the memory and never sends.
    try:
        from app.services.early_move import sweep as _radar_sweep

        rr = _radar_sweep(db)
        if rr.get("alerts") or rr.get("capped") or rr.get("fault"):
            result["early_move"] = rr
    except Exception:
        db.rollback()
        log.exception("asset radar failed")
    # v5.102 — the session cards: once per session per day, 30 min after the
    # open on the exchange clock; the ONLY sender of that message.
    try:
        from app.services.session_cards import sweep_cards

        cr = sweep_cards(db)
        if cr.get("sent") or cr.get("fault"):
            result["session_cards"] = cr
    except Exception:
        db.rollback()
        log.exception("session cards failed")
    return result

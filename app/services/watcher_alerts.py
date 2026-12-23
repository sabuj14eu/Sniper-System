"""🔔 RED ALERTS (v5.294) — a watcher that turns RED is TOLD on Telegram, FOLLOWED until it recovers, and the
telling WATCHES ITSELF.

WHY. Until 5.293 a RED row on /admin/engineering was seen only by whoever opened the page (CHANGELOG 5.293: "No
Telegram or e-mail is sent for a RED row"). `mt5_outside_witness` stood RED for thirteen days that way.

WHAT THIS IS. A notification layer over the engineering board. It READS the board's rows after `run_checks` wrote
them and keeps its own memory in two tables:

  watcher_alerts   one row per RED EPISODE of one watcher: opened at the first RED read, closed after
                   CLEAR_STREAK consecutive GREEN/AMBER reads. UNKNOWN never closes one ("UNKNOWN is not
                   recovery", engineering._annotate_open).
  alert_messages   the outbox: one row per message per recipient, with what Telegram answered.

WHAT IT IS NOT. It changes no watcher's verdict, threshold or text, opens and resolves no incident, restarts
nothing, repairs nothing, and reaches no executor, broker or box. It writes its own two tables, in-app
Notification rows and ONE `system_settings` row (its state). What to do about a RED is one sentence of advice for
a person; doing it is Shyam's.

THE RULES OF TELLING (each is a test in tests/test_watcher_alerts_5294.py):
  * RED with no open episode ........ ONE message per recipient (kind OPEN). STORM_AT or more opening in the same
                                      evaluation are told in ONE message (kind STORM); each is still followed alone.
  * still RED ....................... nothing. A changed detail is not a change: details carry ages and counts.
                                      A REMINDER after `alert_remind_hours`, and after each further interval,
                                      until the episode is acknowledged on the page.
  * UNKNOWN (or a watcher that stopped running) ... ONE message (kind CHANGE): it can no longer see its
                                      condition. The episode stays open.
  * GREEN / AMBER twice in a row .... ONE message (kind RECOVERED). AMBER is said as "NO LONGER RED: now AMBER —
                                      not healthy yet". One RED read in between resets the count.
  * delivery ........................ bounded: MAX_TRIES sends with a backoff of 1, 2, 4, 8 minutes, then FAILED.
                                      A send that got NO ANSWER may have arrived (notify, 5.224): it is repeated
                                      exactly once and says so in its first line.
  * the layer itself ................ the watcher `alert_delivery` (CHECKS below, on the board with the others):
                                      RED with no recipient, with a FAILED message, with a silent alert step, or
                                      when the layer is switched off. A switched-off alarm is never GREEN.
  * silence ......................... one DAILY message per UTC day. A dead sweeper or a dead box cannot send its
                                      own alarm; the daily message NOT arriving is the only sign from inside.

"STILL RUNNING" is answered from reported heartbeats and stored rows with their age (Iron Rule 5). No HTTP health
endpoint is asked, and what the platform cannot see is said as NOT KNOWN.
"""
from __future__ import annotations

import html
import json
import logging
import re
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.platform import (AlertMessage, CompareReport, EngineeringCheck, Incident, Notification,
                                 NotificationPrefs, SystemSetting, TelegramSettings, WatcherAlert)
from app.models.user import User, utcnow
from app.security import decrypt_secret
from app.services import notify

log = logging.getLogger("brotherbot.alerts")

NAME = "alert_delivery"
STATE_KEY = "watcher-alerts:state"
MAX_TRIES = 5                  # sends of one message before it is FAILED
BACKOFF_MIN = (1, 2, 4, 8)     # minutes before try 2, 3, 4, 5
CLEAR_STREAK = 2               # consecutive GREEN/AMBER reads that close an episode
MAX_SENDS_PER_PASS = 4         # Telegram calls in one sweep: the sweep must not stall on a slow Telegram
STORM_AT = 4                   # this many episodes opening in one evaluation are told in ONE message
STORM_LIST = 6                 # a STORM message spells out this many watchers; the rest are named only
SEND_TIMEOUT_S = 8.0           # one Telegram call (notify's default is 15 s; this runs inside the sweep)
SEND_BUDGET_S = 20.0           # no further send is STARTED in a pass that has already spent this long sending
STATE_STALE_S = 300            # the alert step's own report older than this = "the alert step is not running" ...
STATE_STALE_INTERVALS = 3      # ... or older than this many of its own intervals, when the sweep itself is slower
STARTUP_GRACE_S = 900          # a process younger than this has not had its first sweep's alert step yet
PENDING_SLOW_S = 300           # a message still waiting after this is said (AMBER)
WATCHER_SILENT_S = 900         # a board row not rewritten for this long is not a reading: the watcher did not run
HEARTBEAT_SILENT_S = 300       # `MT5Account.is_online`'s own window
REASON_CHARS = 600
OCCURRENCE_D = 7
ADMIN_ROLES = ("admin", "superadmin")
REPEAT_LINE = "⚠️ POSSIBLE REPEAT — the first send got no answer"
_NEVER_SENT = frozenset(c.__name__ for c in notify._NEVER_SENT)   # the request provably never left
_IMPORTED_AT = time.time()

# ── every watcher: what it watches · how "still running" is answered · what a person can do ───────────────────
# One entry per name in `engineering.CHECKS` (a test fails when a watcher ships without one). The advice is
# READ-ONLY: which page or which box's log to look at. Nothing here is done by the platform.
SWEEPER, REPORTER, CANDLES, SIGNALS, BIAS, WITNESS, HOST, BRAIN, ROWS = (
    "sweeper", "reporter", "candles", "signals", "bias", "witness", "host", "brain", "rows")
COMPONENTS: dict[str, tuple[str, str, str]] = {
    "backup_freshness": (
        "the nightly database backup on the Linux box (the host's own job) and its off-server copy",
        HOST,
        "Read the reason: it names the newest verified dump and the off-server receipt. On the Linux box read "
        "backups/nightly/LAST.json and the backup job's log. The platform starts no backup."),
    "sweep_cadence": (
        "the sweeper — the platform's own once-a-minute process — and how long its last round took",
        SWEEPER,
        "Read the reason: it names the step that took the time. Then read the sweeper's log on the Linux box "
        "(docker compose logs sweeper). Everything the sweep does runs as late as the sweep is long."),
    "candle_freshness": (
        "the 15m candle feed: the MT5 reporter on the Windows box pushing bars to the platform",
        CANDLES,
        "Read which symbols are silent. All of them: on the Windows box check that the MT5 terminal is connected "
        "to its broker (its Journal) and that the reporter service runs. One symbol: look at that symbol in the "
        "terminal's Market Watch."),
    "news_feed_age": (
        "the economic calendar the brain posts every hour (the bot box's news push)",
        BRAIN,
        "While this is RED every v7 entry is blocked as News UNKNOWN. On the bot box check that the hourly news "
        "push ran and read its log. That job belongs to the bot window."),
    "bias_coverage": (
        "the market bias the v18 brain posts per symbol",
        BIAS,
        "Read which symbols the brain stopped speaking about, then check the brain's bias push on the bot box. "
        "A stale bias is unused, never neutral."),
    "heartbeats": (
        "the executors' reporters on the Windows box (the VPS heartbeat) and the council's status",
        REPORTER,
        "Read the reason: it names the user and the MT5 login. On the Windows box check that the MT5 terminal "
        "runs and is connected to its broker (the terminal's Journal) and that the reporter service runs."),
    "fallback_id": (
        "the v18 brain's signal ids: does it adopt Pine's id or mint its own",
        SIGNALS,
        "A finding for the bot window: read the share on /admin/engineering and hand the numbers to the brain "
        "side. Nothing is to be done on the platform."),
    "signal_volume": (
        "the signal mirror: signals arriving from the brain and the arms",
        SIGNALS,
        "First: is the market open? Then look at the newest row of the Signal Feed and whether the TradingView "
        "alerts still fire. A silent feed looks the same as a quiet market; this watcher is the difference."),
    "git_production_match": (
        "the reporter file running on the Windows box against the file this deployment ships",
        REPORTER,
        "Read both sha256 values in the reason. If a reporter update was intended and not done, do it on the "
        "Windows box; if none was intended, find who changed the file."),
    "payload_contract": (
        "the payload contract of the mirrored signals (the fields the brain and Pine send)",
        SIGNALS,
        "Read which field arrived malformed and from which sender, and hand it to the side that sends it. The "
        "mirror stored every row as sent; nothing was rejected."),
    "identity_flapping": (
        "the VPS heartbeat identity: who writes each reporter row",
        REPORTER,
        "Two writers post to one row. On the Windows box check that only ONE reporter runs with that API key "
        "(services and scheduled tasks). The sequence is in the Identity Journal on /admin/engineering."),
    "mt5_outside_witness": (
        "the daily comparison of MT5's own candles with the platform's (a scheduled task on the Windows box)",
        WITNESS,
        "Read the counts in the reason (missing, extra, different, shifted) and the newest comparison report. "
        "A candle is repaired only on Shyam's word, after a dry run and a fresh backup."),
    "approved_without_ticket": (
        "the executors: a signal the council approved that got neither a ticket nor the executor's own refusal",
        REPORTER,
        "Read the signal ids in the reason, then the executor's log on the Windows box for those ids. The "
        "platform sends nothing to an executor."),
    "shared_signal_ids": (
        "signal identity: one sender id naming two signals",
        ROWS,
        "A report for the bot window (the ids are the sender's). Read the examples on /admin/engineering; "
        "rebuilding rows overwritten before 5.257 needs Shyam's word."),
    "trade_links": (
        "the trade journal: a trade joined to a signal of another instrument",
        ROWS,
        "Read the tickets in the reason. Every win rate that reads those links is wrong by those rows. "
        "Re-pointing a trade is done only on Shyam's word; scripts.repair_trade_links reads out its plan first."),
    "snapshot_cadence": (
        "the read models the sweeper computes for the pages (snapshots)",
        SWEEPER,
        "Read which snapshot takes longer to compute than it is allowed to live: the pages that read it show "
        "old numbers. Its compute time is in the sweeper's log (`computed in N s`)."),
    "sweeper_memory": (
        "the sweeper process's memory against its container's limit",
        SWEEPER,
        "Read the percentage and which step gained the memory. At the limit the container is ended and started "
        "again by Docker itself; decide from the numbers whether the step or the limit is the problem."),
    "signal_arms": (
        "the signal senders (v18, v7, mt5, NQ-EA): who is posting, how much, and when last",
        SIGNALS,
        "Read which sender name no page knows. A new sender needs its name added by a release; nothing is "
        "blocked meanwhile."),
    "snapshot_writers": (
        "the code versions of app and sweeper (who wrote each snapshot row)",
        SWEEPER,
        "Two versions are running. A person runs ONE update command on the Linux box that builds and starts app "
        "AND sweeper together; the platform does not restart itself."),
    NAME: (
        "the RED-alert layer itself: Telegram delivery to the admins",
        SWEEPER,
        "Open /admin/engineering, panel \"RED alerts (Telegram)\": it names what failed. No recipient: an admin "
        "saves and tests a bot on /telegram. Failed sends: press \"Send test message\" there and read the "
        "failure class."),
}
GENERIC = ("a watcher this build has no description for",
           SWEEPER,
           "Open /admin/engineering and read the watcher's own row; it says what it measured.")


def component(watcher: str) -> tuple[str, str, str]:
    return COMPONENTS.get(watcher, GENERIC)


# ── small words ──────────────────────────────────────────────────────────────────────────────────────────────

def _aw(dt: datetime | None) -> datetime | None:
    """sqlite hands stamps back naive; every stamp here is UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def dur(seconds: float) -> str:
    """58 s · 14 min · 3 h 12 min · 2 d 4 h"""
    s = int(max(0.0, float(seconds)))
    if s < 120:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min"
    if s < 86400:
        return f"{s // 3600} h {s % 3600 // 60} min" if s % 3600 // 60 else f"{s // 3600} h"
    return f"{s // 86400} d {s % 86400 // 3600} h" if s % 86400 // 3600 else f"{s // 86400} d"


def stamp(at: datetime, zone: str | None) -> str:
    """`2026-12-23 00:41 UTC · 01:41 CET` — the zone's ABBREVIATION, never its city. The local date is added when
    it is another day. A zone name this box does not know: UTC alone, and it says the local time is NOT KNOWN."""
    at = _aw(at).astimezone(timezone.utc)
    utc = f"{at:%Y-%m-%d %H:%M} UTC"
    name = (zone or "").strip()
    if not name or name.upper() == "UTC":
        return utc
    try:
        loc = at.astimezone(ZoneInfo(name))
    except Exception:                            # noqa: BLE001 — ZoneInfoNotFoundError, ValueError, a directory name …
        return f"{utc} · local time: NOT KNOWN (zone name not recognised)"
    word = loc.strftime("%Z") or "local time"
    if word[:1] in "+-":
        word = "UTC" + word
    return f"{utc} · {loc:%H:%M} {word}" + (f" on {loc:%d %b}" if loc.date() != at.date() else "")


def zone_for(user: User | None) -> str:
    """The recipient's own profile zone when it is set and is not UTC; else the box's (`alert_timezone`)."""
    own = (getattr(user, "timezone", "") or "").strip()
    return own if own and own.upper() != "UTC" else get_settings().alert_timezone


def _e(text) -> str:
    return html.escape(str(text if text is not None else ""), quote=False)


def _cut(text: str, n: int = REASON_CHARS) -> str:
    """The first n characters of a RAW text, escaped. Cut BEFORE escaping: a cut inside `&amp;` would make
    Telegram refuse the whole message."""
    raw = " ".join(str(text or "").split())
    out = raw[:n] + (" …" if len(raw) > n else "")
    return _e(out) or "(the watcher gave no detail)"


def page_url() -> str:
    return get_settings().base_url.rstrip("/") + "/admin/engineering"


# ── who is told ──────────────────────────────────────────────────────────────────────────────────────────────

def admins(db: Session) -> list[User]:
    """Admins who may open the platform now (`User.has_access`: approved, not suspended, not banned)."""
    return [u for u in db.query(User).filter(User.role.in_(ADMIN_ROLES)).order_by(User.id).all() if u.has_access]


def _telegram_of(db: Session, user_id: int) -> TelegramSettings | None:
    tg = db.query(TelegramSettings).filter_by(user_id=user_id).first()
    if tg is None or not tg.verified or not tg.bot_token_enc or not (tg.chat_id or "").strip():
        return None
    prefs = db.query(NotificationPrefs).filter_by(user_id=user_id).first()
    if prefs is not None and not prefs.telegram_enabled:
        return None                              # the account's own master switch for Telegram is off
    return tg


def recipients(db: Session) -> list[User]:
    """The admins with a VERIFIED Telegram bot of their own, a chat id, and Telegram not switched off."""
    return [u for u in admins(db) if _telegram_of(db, u.id) is not None]


# ── the server's own channel (5.295) ─────────────────────────────────────────────────

CHANNEL_ID = 0                 # `AlertMessage.user_id` of a message for the server's channel: no account has id 0
CHANNEL_OWN = "BB_ALERT_TELEGRAM_*"
CHANNEL_INHERITED = "BB_STOCKHUNTER_TELEGRAM_* (the same chat as Stock Hunter)"


class Channel:
    """Stands where a User stands in `people`: the server's own Telegram channel, taken from its environment.
    `repr` never carries the token or the chat id."""

    id, timezone, email, display_name = CHANNEL_ID, "", "", "the server's Telegram channel"

    def __init__(self, token: str, chat: str, source: str):
        self.token, self.chat, self.source = token, chat, source

    def __repr__(self) -> str:
        return f"<Channel {self.source}>"


def operator_channel() -> Channel | None:
    """The channel in the server's environment, or None. Its own names first; Stock Hunter's when those are empty
    and inheriting is not switched off. Half a pair (a token without a chat id) is no channel, never a guess."""
    cfg = get_settings()
    token, chat = (cfg.alert_telegram_bot_token or "").strip(), (cfg.alert_telegram_chat_id or "").strip()
    if token and chat:
        return Channel(token, chat, CHANNEL_OWN)
    if not cfg.alert_telegram_inherit:
        return None
    token, chat = (cfg.stockhunter_telegram_bot_token or "").strip(), (cfg.stockhunter_telegram_chat_id or "").strip()
    return Channel(token, chat, CHANNEL_INHERITED) if token and chat else None


def audience(db: Session) -> list:
    """Who is told. The admins with a bot of their own; ONLY when there is none, the server's channel — so the
    same alert never arrives twice in one chat."""
    own = recipients(db)
    if own:
        return own
    ch = operator_channel()
    return [ch] if ch is not None else []


# ── "still running": reported heartbeats and stored rows, with their age ─────────────────────────────────────

def _age(at: datetime | None, now: datetime) -> float | None:
    return None if at is None else (now - _aw(at)).total_seconds()


def _heartbeats(db: Session, now: datetime) -> str:
    from app.models.trading import MT5Account

    rows = (db.query(MT5Account.login, MT5Account.last_heartbeat_at)
            .filter(MT5Account.status == "active", MT5Account.last_heartbeat_at.isnot(None))
            .order_by(MT5Account.last_heartbeat_at.desc()).limit(5).all())
    if not rows:
        return "NOT KNOWN: no active MT5 account has ever sent a heartbeat"
    said = []
    for login, at in rows[:4]:
        age = _age(at, now)
        said.append(f"MT5 {login} reporter heartbeat {dur(age)} ago" if age <= HEARTBEAT_SILENT_S
                    else f"MT5 {login} reporter SILENT {dur(age)}")
    return " · ".join(said) + (" · more accounts not listed" if len(rows) > 4 else "")


def still_running(db: Session, probe: str, now: datetime) -> str:
    """One honest line per probe kind. Never an HTTP health endpoint: a heartbeat or a stored row, and its age."""
    try:
        if probe == SWEEPER:
            return "sweeper: yes (it sent this)"
        if probe == ROWS:
            return "not a service: this watcher counts stored rows · sweeper: yes (it sent this)"
        if probe == REPORTER:
            return _heartbeats(db, now)
        if probe == CANDLES:
            from app.models.trading import Candle

            newest = db.query(func.max(Candle.ts)).filter(Candle.tf == "15m").scalar()
            feed = ("no 15m candle is stored" if newest is None
                    else f"newest 15m candle on the platform opened {dur(_age(newest, now))} ago")
            return f"{feed} · {_heartbeats(db, now)}"
        if probe == SIGNALS:
            from app.models.trading import Signal

            newest = db.query(func.max(Signal.created_at)).scalar()
            return ("the brain and the arms: NOT KNOWN from the platform · no signal is stored" if newest is None
                    else f"the brain and the arms: NOT KNOWN from the platform · newest signal received {dur(_age(newest, now))} ago")
        if probe == BIAS:
            from app.models.trading import MarketBias

            newest = db.query(func.max(MarketBias.updated_at)).scalar()
            return ("the brain: NOT KNOWN from the platform · no bias row is stored" if newest is None
                    else f"the brain: NOT KNOWN from the platform · newest bias row written {dur(_age(newest, now))} ago")
        if probe == WITNESS:
            from app.models.platform import CompareReport

            newest = db.query(func.max(CompareReport.received_at)).scalar()
            return ("the Windows task: NOT KNOWN from the platform · " +
                    ("no comparison report was ever received" if newest is None
                     else f"newest comparison report received {dur(_age(newest, now))} ago"))
        if probe == HOST:
            return "NOT KNOWN from the platform (a job on the host; the platform reads only the files it leaves)"
        if probe == BRAIN:
            return "NOT KNOWN from the platform (a job on the bot box; the reason above carries the age of its last post)"
    except Exception as exc:                     # noqa: BLE001 — one unreadable table never costs the alert
        return f"NOT KNOWN (the platform could not read its own rows: {type(exc).__name__})"
    return "NOT KNOWN from the platform"


# ── the facts of one episode ─────────────────────────────────────────────────────────────────────────────────

def _open_incident(db: Session, watcher: str) -> Incident | None:
    return (db.query(Incident)
            .filter(Incident.check_name == watcher, Incident.status.notin_(("RESOLVED", "REJECTED")))
            .order_by(Incident.detected_at.asc()).first())


def _incident_line(db: Session, a: WatcherAlert, now: datetime) -> str:
    inc = _open_incident(db, a.watcher)
    if inc is not None:
        return f"{inc.public_id}, open {dur(_age(inc.detected_at, now))}"
    if a.incident_public_id:
        was = db.query(Incident).filter_by(public_id=a.incident_public_id).first()
        return f"{a.incident_public_id} is now {was.status}" if was is not None else f"{a.incident_public_id} (no longer on the board)"
    return "none (this watcher opens no incident)"


def _occurrence(db: Session, a: WatcherAlert, now: datetime) -> int:
    return (db.query(func.count(WatcherAlert.id))
            .filter(WatcherAlert.watcher == a.watcher,
                    WatcherAlert.opened_at >= now - timedelta(days=OCCURRENCE_D)).scalar() or 0)


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


# ── the outlook (5.296): what the platform's OWN stored rows say about where a RED is going ──────────────────────
# Shyam, 23 Dec 2026, choosing "automatic, no risk": "again i see then check then ask you that too much". So the
# message carries the reading a person would otherwise have to ask for. WORDS ONLY: an outlook never changes a
# watcher's verdict, never acknowledges, never closes, never writes outside this layer's own outbox. A watcher
# with no entry in DIAGNOSERS gets no outlook line at all: silence is not "it will clear".

MAY_CLEAR, NEEDS_PERSON, NOT_KNOWN = "MAY CLEAR BY ITSELF", "NEEDS A PERSON", "NOT KNOWN"
WITNESS_DIFF = "DIFFERENCES FOUND"           # `compare_reports.verdict`, the word the tool sends
OUTLOOK_RUNS = 5                             # the newest reports of one MT5 login that are read
OUTLOOK_FALLS = 3                            # strictly lower this many reports in a row before "may clear" is said


def _witness_outlook(db: Session, now: datetime) -> dict | None:
    """`mt5_outside_witness`: the counts of the newest stored comparison reports, per MT5 login. The platform holds
    COUNTS only; which bars differ is in the tool's own file on the Windows box, and this says so."""
    by: dict[str, list] = {}
    for r in (db.query(CompareReport).filter(CompareReport.by_admin.is_(True))
              .order_by(CompareReport.received_at.desc(), CompareReport.id.desc()).limit(200)):
        runs = by.setdefault(r.mt5_login or "", [])
        if len(runs) < OUTLOOK_RUNS:
            runs.append(r)
    red = {login: runs for login, runs in by.items() if runs[0].verdict == WITNESS_DIFF}
    if not red:
        return None
    kinds, said, keys = [], [], []
    for login, runs in sorted(red.items()):
        r = runs[0]
        seq = [x.n_differences or 0 for x in reversed(runs)]            # oldest first
        trail = " → ".join(str(n) for n in seq)
        nxt = _aw(r.received_at) + timedelta(hours=24)
        when = f"The next daily report is expected about {nxt.strftime('%H:%M UTC on %d %b')}"
        hard = [f"{k} {v}" for k, v in (("MISSING", r.missing), ("EXTRA", r.extra), ("SHIFTED", r.shifted)) if v]
        if (r.clock_status or "") != "AGREE":
            hard.append(f"clock {r.clock_status or 'not stated'}")
        streak = 0
        for older, newer in zip(seq[::-1][1:], seq[::-1]):                # newest pair first
            if newer < older:
                streak += 1
            else:
                break
        if hard:
            kind = NEEDS_PERSON
            why = (f"the newest report holds {', '.join(hard)}. Bars that are missing, extra or shifted, or a clock "
                   f"that does not agree, do not go away as the compared range moves")
        elif len(seq) >= 2 and seq[-1] > seq[-2]:
            kind = NEEDS_PERSON
            why = f"series that differ are RISING over the last {len(seq)} reports ({trail})"
        elif streak >= OUTLOOK_FALLS:
            kind = MAY_CLEAR
            why = (f"series that differ fell {streak} reports in a row ({trail}); only DIFFERENT bars "
                   f"({r.different or 0}), none missing, extra or shifted, clock AGREE. That is the pattern of old "
                   f"bars leaving the compared range. Nothing to do now. {when}; if it is not lower, the next "
                   f"message says so")
        else:
            kind = NOT_KNOWN
            why = (f"series that differ over the last {len(seq)} report(s): {trail}. Too few reports, or no steady "
                   f"fall, to expect anything. {when}")
        kinds.append(kind)
        said.append((f"MT5 {login}: " if len(red) > 1 else "") + why)
        keys.append(f"#{r.id} ({r.n_differences or 0} of {r.series or 0} series, DIFFERENT {r.different or 0}, "
                    f"MISSING {r.missing or 0}, EXTRA {r.extra or 0}, SHIFTED {r.shifted or 0})")
    kind = NEEDS_PERSON if NEEDS_PERSON in kinds else NOT_KNOWN if NOT_KNOWN in kinds else MAY_CLEAR
    return {"kind": kind, "evidence": "comparison report " + "; ".join(keys),
            "text": f"{kind} — " + " | ".join(said) + ". Read from the stored counts, not from the bars: which bars "
                    "differ is only in the tool's own file on the Windows box"}


DIAGNOSERS = {"mt5_outside_witness": _witness_outlook}


def outlook(db: Session, watcher: str, now: datetime) -> dict | None:
    """{kind, text, evidence} for a watcher that has a diagnoser and something to read; else None. Never raises:
    a reading that fails is no reading, and the alert is told without it."""
    fn = DIAGNOSERS.get(watcher)
    if fn is None:
        return None
    try:
        return fn(db, now)
    except Exception:                            # noqa: BLE001
        log.exception("outlook of %s could not be read", watcher)
        return None


def _counts_of(evidence: str) -> str:
    """An evidence line without its report numbers: two reports with the same counts say the same thing."""
    return re.sub(r"#\d+", "#", evidence or "")


def _told_evidence(db: Session, a: WatcherAlert) -> tuple[str, str]:
    """What this episode's newest message with a reading carried: its `Evidence:` line and its outlook's kind."""
    evidence, kind = "", ""
    for (text,) in db.query(AlertMessage.text).filter(AlertMessage.alert_id == a.id).order_by(AlertMessage.id).all():
        for line in (text or "").split("\n"):
            if line.startswith("Evidence: "):
                evidence = line[len("Evidence: "):]
            elif line.startswith("Outlook: "):
                kind = line[len("Outlook: "):].split(" — ", 1)[0]
    return evidence, kind


def _body(db: Session, a: WatcherAlert, now: datetime, reason: str) -> dict:
    what, probe, action = component(a.watcher)
    o = outlook(db, a.watcher, now)
    return {"watcher": _e(a.watcher), "component": _e(what), "reason": _cut(reason),
            "incident": _e(_incident_line(db, a, now)), "still": _e(still_running(db, probe, now)),
            "action": _e(action), "page": _e(page_url()),
            "outlook": _e(o["text"]) if o else "", "evidence": _e(o["evidence"]) if o else "",
            "outlook_kind": o["kind"] if o else ""}


def _outlook_lines(f: dict) -> list[str]:
    return [f"Outlook: {f['outlook']}", f"Evidence: {f['evidence']}"] if f.get("outlook") else []


# ── the messages (HTML parse mode; every dynamic text is escaped) ────────────────────────────────────────────

def text_open(f: dict, a: WatcherAlert, zone: str, occurrence: int, note: str = "") -> str:
    lines = [f"🔴 <b>RED — {f['watcher']}</b>"]
    if note:
        lines.append(_e(note))
    lines += [f"Component: {f['component']}",
              f"Reason: {f['reason']}",
              f"Detected: {_e(stamp(a.opened_at, zone))}",
              f"Incident: {f['incident']}",
              f"Still running: {f['still']}",
              f"What to do: {f['action']}",
              *_outlook_lines(f),
              f"Occurrence: {_ordinal(max(1, occurrence))} RED episode of this watcher in {OCCURRENCE_D} days",
              f"Page: {f['page']}"]
    return "\n".join(lines)


def text_reminder(f: dict, a: WatcherAlert, zone: str, now: datetime, n: int, every_h: float) -> str:
    return "\n".join([
        f"🔴 <b>STILL RED — {f['watcher']} ({dur(_age(a.opened_at, now))})</b>",
        f"Component: {f['component']}",
        f"Reason now: {f['reason']}",
        f"Detected: {_e(stamp(a.opened_at, zone))}",
        f"Incident: {f['incident']}",
        f"Still running: {f['still']}",
        f"What to do: {f['action']}",
        *_outlook_lines(f),
        f"Reminder {n}. The next one in {every_h:g} h unless it recovers or is acknowledged on the page.",
        f"Page: {f['page']}"])


def text_update(f: dict, a: WatcherAlert, zone: str, now: datetime) -> str:
    """New evidence arrived while the watcher is still RED: the reading of it, so nobody has to go and ask."""
    head = {MAY_CLEAR: "🟠 <b>STILL RED, GETTING BETTER", NEEDS_PERSON: "🔴 <b>STILL RED, NEEDS YOU"}.get(
        f.get("outlook_kind"), "🔴 <b>STILL RED, NEW EVIDENCE")
    return "\n".join([
        f"{head} — {f['watcher']} ({dur(_age(a.opened_at, now))})</b>",
        *_outlook_lines(f),
        f"Reason now: {f['reason']}",
        f"RED since: {_e(stamp(a.opened_at, zone))}",
        f"Seen: {_e(stamp(now, zone))}",
        f"Incident: {f['incident']}",
        f"What to do: {f['action']}",
        "This message came because new evidence arrived, not because time passed. The next reminder counts from now.",
        f"Page: {f['page']}"])


def text_change(f: dict, a: WatcherAlert, zone: str, now: datetime) -> str:
    return "\n".join([
        f"⚪ <b>CAN NO LONGER SEE — {f['watcher']}</b>",
        "The watcher can no longer see its condition: it now reads UNKNOWN. This is NOT a recovery, and the "
        "alert stays open.",
        f"Component: {f['component']}",
        f"The watcher says: {f['reason']}",
        f"RED since: {_e(stamp(a.opened_at, zone))} ({dur(_age(a.opened_at, now))})",
        f"Seen: {_e(stamp(now, zone))}",
        f"Incident: {f['incident']}",
        f"Still running: {f['still']}",
        f"Page: {f['page']}"])


def text_recovered(f: dict, a: WatcherAlert, zone: str, now: datetime, to: str) -> str:
    took = dur(_age(a.opened_at, now))
    if to == "GREEN":
        head = [f"🟢 <b>RECOVERED — {f['watcher']}</b>", f"RED → GREEN after {took}"]
    else:
        head = [f"🟡 <b>NO LONGER RED — {f['watcher']}</b>",
                f"NO LONGER RED: now {_e(to)} — not healthy yet (RED → {_e(to)} after {took})"]
    return "\n".join(head + [
        f"Component: {f['component']}",
        f"The watcher says now: {f['reason']}",
        f"Was RED since: {_e(stamp(a.opened_at, zone))}",
        f"Seen not RED on {CLEAR_STREAK} checks in a row, the second at: {_e(stamp(now, zone))}",
        f"Incident: {f['incident']}",
        f"Page: {f['page']}"])


def text_storm(items: list[dict], zone: str, now: datetime, note: str = "") -> str:
    def build(full: int) -> str:
        lines = [f"🔴 <b>RED — {len(items)} watchers at once</b>"]
        if note:
            lines.append(_e(note))
        lines.append(f"Detected: {_e(stamp(now, zone))}")
        for i, it in enumerate(items[:full], 1):
            lines += [f"{i}. <b>{it['watcher']}</b> — {it['component']}",
                      f"   Reason: {it['short']}" + (f" (RED since {_e(stamp(it['since'], zone))})" if it.get("since") else ""),
                      f"   Incident: {it['incident']} · Still running: {it['still']}",
                      f"   What to do: {it['action']}"]
        if len(items) > full:
            lines.append("Also RED: " + ", ".join(it["watcher"] for it in items[full:]))
        lines += [f"One message instead of {len(items)}. Each watcher is followed on its own from here: "
                  f"reminders and recoveries come one by one.",
                  f"Page: {_e(page_url())}"]
        return "\n".join(lines)

    for full in (STORM_LIST, 3, 0):              # Telegram refuses a text over 4096 characters
        out = build(full)
        if len(out) <= 3900:
            break
    return out


def text_test(zone: str, now: datetime) -> str:
    return "\n".join([
        "🧪 <b>TEST — RED-alert delivery</b>",
        f"Asked for on /admin/engineering at {_e(stamp(now, zone))}.",
        "If you read this, a RED watcher's alert reaches this chat. Nothing is RED because of this message.",
        f"Page: {_e(page_url())}"])


# ── the outbox ───────────────────────────────────────────────────────────────────────────────────────────────

def _queue(db: Session, kind: str, alert_id: int | None, users: list[User], build, now: datetime,
           notice: tuple[str, str] | None = None) -> int:
    """One PENDING message per recipient; `build(zone)` writes its text. `notice` adds ONE in-app Notification
    row per recipient (a retry never adds another)."""
    written = [(u, build(zone_for(u))) for u in users]    # every text first: none counts another's row
    for u, text in written:
        db.add(AlertMessage(alert_id=alert_id, kind=kind, user_id=u.id, text=text, created_at=now,
                            state="PENDING", attempts=0, next_try_at=now))
        for reader in ((admins(db) if u.id == CHANNEL_ID else [u]) if notice else []):
            db.add(Notification(user_id=reader.id, type="system", title=notice[0][:255], body=notice[1]))
    return len(users)


def _told_ids(db: Session, alerts: list[WatcherAlert]) -> set[int]:
    """The episodes somebody has been told about: an OPEN message of their own, or the STORM message that named
    them."""
    ids = {a.id for a in alerts} | {a.storm_of for a in alerts if a.storm_of}
    if not ids:
        return set()
    have = {(k, i) for k, i in db.query(AlertMessage.kind, AlertMessage.alert_id)
            .filter(AlertMessage.alert_id.in_(ids), AlertMessage.kind.in_(("OPEN", "STORM"))).all()}
    return {a.id for a in alerts if ("OPEN", a.id) in have or (a.storm_of and ("STORM", a.storm_of) in have)}


def _credentials(db: Session, user_id: int) -> tuple[str, str] | str:
    """(token, chat id) of the recipient, or the reason there is none — a few words, never a secret."""
    if user_id == CHANNEL_ID:
        ch = operator_channel()
        return (ch.token, ch.chat) if ch is not None else "the server's Telegram channel is no longer set in its .env"
    user = db.get(User, user_id)
    if user is None or not user.is_admin or not user.has_access:
        return "recipient is no longer an admin with access"
    tg = _telegram_of(db, user_id)
    if tg is None:
        return "recipient has no verified Telegram any more"
    try:
        return decrypt_secret(tg.bot_token_enc), str(tg.chat_id).strip()
    except Exception:                            # noqa: BLE001 — never the text of the exception: it can quote the value
        return "token undecryptable"


def _plain(text: str) -> str:
    return html.unescape(re.sub(r"</?b>", "", text or ""))


def _email_fallback(db: Session, m: AlertMessage) -> str:
    """ONE e-mail to the admin whose Telegram message ended FAILED. Says what happened in a few words."""
    try:
        from app.services import mailer

        readers = admins(db) if m.user_id == CHANNEL_ID else [db.get(User, m.user_id)]
        to = [u.email for u in readers if u is not None and u.email and u.has_access]
        if not to:
            return "e-mail fallback: not configured (no address on this account)"
        if mailer.active_route().get("provider") in ("none", "console"):
            return "e-mail fallback: not configured"
        plain = _plain(m.text)
        ok = [mailer.send_email(
            addr, "SignalMesh alert NOT delivered by Telegram — " + plain.split("\n", 1)[0][:120],
            plain + "\n\n(This e-mail was sent because the Telegram message could not be delivered after "
                    f"{m.attempts} tries. Open the page above and read the panel \"RED alerts (Telegram)\".)")
              for addr in to]
        return "e-mail fallback: sent" if all(ok) else "e-mail fallback: failed"
    except Exception as exc:                     # noqa: BLE001
        return f"e-mail fallback: failed ({type(exc).__name__})"


def _send_one(db: Session, m: AlertMessage, now: datetime) -> str:
    """One try of one message. Returns its new state. Commits what happened before returning: a message that was
    sent must never be sent again because a later row failed."""
    repeat = m.state == "UNCERTAIN"
    creds = _credentials(db, m.user_id)
    if isinstance(creds, str):
        ok, definite, why = False, True, creds
    else:
        try:
            answer = notify.telegram_call(creds[0], "sendMessage", {
                "chat_id": creds[1], "text": (REPEAT_LINE + "\n" if repeat else "") + m.text,
                "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=SEND_TIMEOUT_S)
        except Exception as exc:                 # noqa: BLE001 — `telegram_call` never raises; whatever replaces it may
            answer = {"ok": False, "status": None, "error": type(exc).__name__}
        ok = bool(answer.get("ok"))
        why = notify.failure_class(answer)
        # an HTTP status = Telegram answered and refused; a connect failure = the request never left. Anything
        # else (a read timeout) left and was not answered: it MAY have arrived.
        definite = answer.get("status") is not None or (answer.get("error") or "") in _NEVER_SENT
    m.attempts = (m.attempts or 0) + 1
    if ok:
        m.state, m.sent_at, m.next_try_at = "SENT", now, None
        m.last_error = f"repeat sent after: {m.last_error}"[:160] if repeat else ""
    elif not definite and not repeat and m.attempts < MAX_TRIES:
        m.state, m.last_error = "UNCERTAIN", why[:160]
        m.next_try_at = now + timedelta(minutes=BACKOFF_MIN[0])
        log.warning("alert message %s (%s): %s — it may have arrived; ONE repeat follows, marked as a possible repeat",
                    m.id, m.kind, why)
    elif repeat or m.attempts >= MAX_TRIES:
        m.state, m.next_try_at = "FAILED", None
        m.last_error = (f"{why} — also after the one repeat" if repeat else why)[:160]
        log.warning("alert message %s (%s) FAILED after %d send(s): %s", m.id, m.kind, m.attempts, why)
    else:
        m.last_error = why[:160]
        m.next_try_at = now + timedelta(minutes=BACKOFF_MIN[min(m.attempts, len(BACKOFF_MIN)) - 1])
        log.warning("alert message %s (%s) not delivered (try %d of %d): %s", m.id, m.kind, m.attempts, MAX_TRIES, why)
    state = m.state
    db.commit()
    if state == "FAILED" and m.kind != "TEST":
        said = _email_fallback(db, m)            # after the commit: the mailer writes its own row on its own session
        m.last_error = f"{m.last_error} · {said}"[:160]
        db.commit()
    return state


def deliver(db: Session, now: datetime | None = None, only_id: int | None = None) -> dict:
    """Send what is due: PENDING and UNCERTAIN rows whose `next_try_at` has come, oldest first, at most
    MAX_SENDS_PER_PASS, and none started once SEND_BUDGET_S is spent."""
    now = _aw(now) or utcnow()
    q = db.query(AlertMessage).filter(AlertMessage.state.in_(("PENDING", "UNCERTAIN")))
    if only_id is not None:
        q = q.filter(AlertMessage.id == only_id)
    else:
        q = q.filter(or_(AlertMessage.next_try_at.is_(None), AlertMessage.next_try_at <= now))
    out, t0 = Counter(), time.monotonic()
    for m in q.order_by(AlertMessage.id).limit(MAX_SENDS_PER_PASS).all():
        if out and time.monotonic() - t0 > SEND_BUDGET_S:
            break
        try:
            out[_send_one(db, m, now)] += 1
        except Exception:                        # noqa: BLE001 — one row never costs the others
            db.rollback()
            out["fault"] += 1
            log.exception("alert message could not be processed")
    return dict(out)


# ── the tally: what the outbox holds ─────────────────────────────────────────────────────────────────────────

def tally(db: Session, now: datetime) -> dict:
    """Counts of the last 24 h, from the outbox rows. Messages of `alert_delivery`'s OWN episodes are counted
    apart: a failed alert about failed alerts must not keep the watcher RED by itself."""
    since = now - timedelta(hours=24)
    own = {i for (i,) in db.query(WatcherAlert.id).filter(WatcherAlert.watcher == NAME).all()}
    rows = (db.query(AlertMessage)
            .filter(or_(AlertMessage.created_at >= since, AlertMessage.state.in_(("PENDING", "UNCERTAIN"))))
            .order_by(AlertMessage.id.desc()).all())
    t = {"sent": 0, "failed": 0, "failed_own": 0, "pending": 0, "slow": 0, "uncertain": 0, "failed_rows": [],
         "oldest_pending_s": 0.0}
    for m in rows:
        mine = m.alert_id in own
        if m.state == "SENT":
            t["sent"] += 1
            if (m.last_error or "").startswith("repeat sent after"):
                t["uncertain"] += 1
        elif m.state == "FAILED":
            if mine:
                t["failed_own"] += 1
            else:
                t["failed"] += 1
                t["failed_rows"].append(m)
        else:
            t["pending"] += 1
            waited = _age(m.created_at, now) or 0.0
            t["oldest_pending_s"] = max(t["oldest_pending_s"], waited)
            if waited > PENDING_SLOW_S and not mine:
                t["slow"] += 1
            if m.state == "UNCERTAIN":
                t["uncertain"] += 1
    return t


def state(db: Session) -> dict | None:
    """The alert step's own last report (`system_settings`), or None when it never wrote one."""
    row = db.query(SystemSetting).filter_by(key=STATE_KEY).first()
    if row is None or not row.value:
        return None
    try:
        d = json.loads(row.value)
        d["at"] = datetime.fromisoformat(d["at"])
        return d
    except (ValueError, KeyError, TypeError):
        return {"at": None, "unreadable": True}


def _write_state(db: Session, now: datetime, evaluated: int, n_recipients: int, fault: str) -> None:
    from app.version import VERSION

    prev = state(db)
    gap = _age(prev["at"], now) if prev and prev.get("at") else None
    t = tally(db, now)
    value = json.dumps({
        "at": now.isoformat(timespec="seconds"), "version": VERSION, "evaluated": evaluated,
        "open": db.query(func.count(WatcherAlert.id)).filter(WatcherAlert.state == "OPEN").scalar() or 0,
        "pending": t["pending"], "failed_24h": t["failed"], "sent_24h": t["sent"], "recipients": n_recipients,
        # how far apart this step's own passes are, so that a slow sweep is not read as a dead alert step
        "interval_s": round(min(gap, 1200.0), 1) if gap is not None and gap > 0 else None,
        "fault": fault})
    row = db.query(SystemSetting).filter_by(key=STATE_KEY).first()
    if row is None:
        db.add(SystemSetting(key=STATE_KEY, value=value))
    else:
        row.value = value
    db.commit()


# ── the evaluation: what each watcher's row says now, against the open episodes ──────────────────────────────

def _reading(row: EngineeringCheck | None, now: datetime) -> tuple[str, str]:
    """(status, detail) as the board row gives it NOW. A row that was not rewritten for WATCHER_SILENT_S is not a
    reading: the watcher did not run, and its last word is not its word now (Freshness Law)."""
    if row is None:
        return "UNKNOWN", "this watcher has no row on the board any more"
    age = _age(row.last_run_at, now)
    if age is None:
        return "UNKNOWN", "this watcher has never run"
    if age > WATCHER_SILENT_S:
        return "UNKNOWN", (f"this watcher has not run for {dur(age)}; its last word was {row.status}: "
                           f"{(row.detail or '')[:300]}")
    return (row.status or "UNKNOWN"), (row.detail or "")


def evaluate(db: Session, now: datetime, people: list[User], first_run: bool = False) -> dict:
    cfg = get_settings()
    remind_s = max(0.0, float(cfg.alert_remind_hours)) * 3600
    out = Counter()
    rows = {r.name: r for r in db.query(EngineeringCheck).all()}
    open_by = {a.watcher: a for a in db.query(WatcherAlert).filter(WatcherAlert.state == "OPEN")
               .order_by(WatcherAlert.id).all()}
    told = _told_ids(db, list(open_by.values()))
    untold: list[tuple[WatcherAlert, str, bool]] = []      # (episode, reason, opened in this evaluation)
    for name in sorted(set(rows) | set(open_by)):
        status, detail = _reading(rows.get(name), now)
        a = open_by.get(name)
        out["evaluated"] += 1
        if a is None:
            if status != "RED":
                continue
            inc = _open_incident(db, name)
            a = WatcherAlert(watcher=name, state="OPEN", opened_at=now, detail_at_open=detail[:2000],
                             incident_public_id=inc.public_id if inc is not None else "", last_status="RED",
                             last_detail=detail[:2000], last_seen_at=now, clear_streak=0, unknown_told=False,
                             reminders=0, recovered_to="")
            db.add(a)
            db.flush()
            out["opened"] += 1
            untold.append((a, detail, True))
            continue
        a.last_status, a.last_detail, a.last_seen_at = status, detail[:2000], now
        if status == "RED":
            a.clear_streak = 0
            if not a.incident_public_id:
                inc = _open_incident(db, name)
                a.incident_public_id = inc.public_id if inc is not None else ""
            fresh = None
            if a.id in told and people and a.watcher in DIAGNOSERS:
                o = outlook(db, a.watcher, now)
                if o is not None:
                    # NEW means the reading changed: another outlook, or other counts. A daily report that
                    # repeats yesterday's counts is not news (the reminder covers a RED that only stays RED)
                    last_evidence, last_kind = _told_evidence(db, a)
                    worse = o["kind"] == NEEDS_PERSON and last_kind != NEEDS_PERSON
                    changed = o["kind"] != last_kind or _counts_of(_e(o["evidence"])) != _counts_of(last_evidence)
                    if changed and (a.acked_at is None or worse):
                        fresh = o
            if a.id not in told:
                untold.append((a, detail, False))          # opened while nobody could be told
            elif fresh is not None:                        # new evidence: told once, in place of the reminder
                a.last_reminder_at = now
                f = _body(db, a, now, detail)
                out["queued"] += _queue(db, "UPDATE", a.id, people,
                                        lambda z, f=f, a=a: text_update(f, a, z, now), now)
                out["updated"] += 1
            elif a.acked_at is None and remind_s > 0 and people and \
                    _age(max(_aw(a.opened_at), _aw(a.last_reminder_at) or _aw(a.opened_at)), now) >= remind_s:
                a.reminders = (a.reminders or 0) + 1
                a.last_reminder_at = now
                f = _body(db, a, now, detail)
                n, every = a.reminders, float(cfg.alert_remind_hours)
                out["queued"] += _queue(db, "REMINDER", a.id, people,
                                        lambda z, f=f, a=a, n=n: text_reminder(f, a, z, now, n, every), now)
        elif status in ("GREEN", "AMBER"):
            a.clear_streak = (a.clear_streak or 0) + 1
            if a.clear_streak >= CLEAR_STREAK:
                a.state, a.recovered_at, a.recovered_to = "RECOVERED", now, status
                out["recovered"] += 1
                if people and a.id in told:                # nobody heard it was RED: nobody is told it no longer is
                    f = _body(db, a, now, detail)
                    title = (f"🟢 RECOVERED — {a.watcher}" if status == "GREEN"
                             else f"🟡 NO LONGER RED — {a.watcher} (now {status}, not healthy yet)")
                    out["queued"] += _queue(db, "RECOVERED", a.id, people,
                                            lambda z, f=f, a=a, s=status: text_recovered(f, a, z, now, s), now,
                                            notice=(title, f"RED for {dur(_age(a.opened_at, now))}. /admin/engineering"))
        else:                                              # UNKNOWN, or a word this layer does not know
            a.clear_streak = 0
            if not a.unknown_told and people and a.id in told:
                a.unknown_told = True
                f = _body(db, a, now, detail)
                out["queued"] += _queue(db, "CHANGE", a.id, people,
                                        lambda z, f=f, a=a: text_change(f, a, z, now), now)
    if untold and people:
        note_first = ("Already RED when alerts were switched on: this is the first evaluation, and how long it "
                      "was RED before is not on the board (an open incident's age is, where there is one).")
        # `alert_delivery` is never folded into a STORM: its own messages must stay tellable from the others'
        storm = [u for u in untold if u[0].watcher != NAME]
        if len(storm) >= STORM_AT:
            lead = storm[0][0]
            items = []
            for a, detail, new in storm:
                a.storm_of = lead.id
                f = _body(db, a, now, detail)
                f["short"], f["since"] = _cut(detail, 160), (None if new else a.opened_at)
                if not new:
                    a.last_reminder_at = now               # told now: the reminder interval runs from here
                items.append(f)
            note = note_first if first_run else ""
            out["queued"] += _queue(db, "STORM", lead.id, people, lambda z: text_storm(items, z, now, note), now,
                                    notice=(f"🔴 RED — {len(storm)} watchers at once",
                                            ", ".join(a.watcher for a, _d, _n in storm) + ". /admin/engineering"))
            out["storm"] += 1
            untold = [u for u in untold if u[0].watcher == NAME]
        for a, detail, new in untold:
            f = _body(db, a, now, detail)
            occ = _occurrence(db, a, now)
            note = (note_first if first_run else "" if new else
                    f"RED since {stamp(a.opened_at, 'UTC')}: nobody could be told then (no recipient).")
            if not new:
                a.last_reminder_at = now                   # told now: the reminder interval runs from here
            out["queued"] += _queue(db, "OPEN", a.id, people,
                                    lambda z, f=f, a=a, occ=occ, note=note: text_open(f, a, z, occ, note), now,
                                    notice=(f"🔴 RED — {a.watcher}", f"{' '.join(detail.split())[:300]} /admin/engineering"))
    return dict(out)


# ── the daily "still alive" message ──────────────────────────────────────────────────────────────────────────

def text_daily(db: Session, zone: str, now: datetime) -> str:
    rows = db.query(EngineeringCheck).all()
    by = Counter(_reading(r, now)[0] for r in rows)
    newest = max((_aw(r.last_run_at) for r in rows if r.last_run_at is not None), default=None)
    ran = ("no watcher has ever run" if newest is None else
           f"newest watcher run {dur(_age(newest, now))} ago" if _age(newest, now) <= WATCHER_SILENT_S else
           f"WATCHERS NOT RUNNING: the newest run was {dur(_age(newest, now))} ago")
    opened = db.query(WatcherAlert).filter(WatcherAlert.state == "OPEN").order_by(WatcherAlert.opened_at).all()
    t = tally(db, now)
    lines = [f"{'🔴' if by.get('RED') else '🟢'} <b>Daily check — the alert layer is alive</b>",
             _e(stamp(now, zone)),
             "Watchers: " + " · ".join(f"{by.get(k, 0)} {k}" for k in ("GREEN", "AMBER", "RED", "UNKNOWN")) + f" ({_e(ran)})",
             f"Open RED alerts: {len(opened)}"]
    for a in opened[:10]:
        o = outlook(db, a.watcher, now) if a.last_status == "RED" else None
        lines.append(f"• {_e(a.watcher)} — {_e(a.last_status)} now, opened {dur(_age(a.opened_at, now))} ago"
                     + (" (acknowledged)" if a.acked_at else "")
                     + (" — no longer RED: closes at the next check if it stays so"
                        if a.last_status in ("GREEN", "AMBER") else "")
                     + (f" — outlook: {_e(o['kind'])}" if o else ""))
    if len(opened) > 10:
        lines.append(f"• and {len(opened) - 10} more on the page")
    lines += [f"Alert messages in 24 h: {t['sent']} sent · {t['failed'] + t['failed_own']} failed · {t['pending']} waiting",
              "If this message does not come tomorrow, the sweeper or the whole box is down: nothing inside it "
              "can say so.",
              f"Page: {_e(page_url())}"]
    return "\n".join(lines)


def daily(db: Session, now: datetime, people: list[User]) -> int:
    """One DAILY message per recipient per UTC day, at or after `alert_daily_utc_hour`. The day is told from the
    outbox itself: a DAILY row created today means it was done."""
    cfg = get_settings()
    if not cfg.alert_daily or not people or now.hour < int(cfg.alert_daily_utc_hour):
        return 0
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if db.query(AlertMessage.id).filter(AlertMessage.kind == "DAILY", AlertMessage.created_at >= day).first():
        return 0
    return _queue(db, "DAILY", None, people, lambda z: text_daily(db, z, now), now)


# ── the step the sweeper calls ───────────────────────────────────────────────────────────────────────────────

def process(db: Session, now: datetime | None = None) -> dict:
    """Evaluate, queue, deliver, report. Never raises: an alert layer that takes the sweep down would silence
    every watcher it exists to announce. Each stage stands alone, so a fault in one does not stop the others,
    and the fault's class goes into the state row where `alert_delivery` reads it."""
    now = (_aw(now) or utcnow()).astimezone(timezone.utc)
    out: dict = {}
    try:
        if not get_settings().alerts_enabled:
            return {"enabled": False}
    except Exception:                            # noqa: BLE001
        log.exception("alert settings could not be read")
        return {"fault": "settings"}
    faults, people = [], []
    try:
        first_run = state(db) is None and db.query(WatcherAlert.id).first() is None
        people = audience(db)
        out.update(evaluate(db, now, people, first_run=first_run))
        db.commit()
    except Exception as exc:                     # noqa: BLE001
        db.rollback()
        faults.append(f"evaluate: {type(exc).__name__}")
        log.exception("alert evaluation failed")
    try:
        n = daily(db, now, people)
        if n:
            out["daily"] = n
        db.commit()
    except Exception as exc:                     # noqa: BLE001
        db.rollback()
        faults.append(f"daily: {type(exc).__name__}")
        log.exception("daily alert message failed")
    try:
        sent = deliver(db, now)
        if sent:
            out["delivery"] = sent
    except Exception as exc:                     # noqa: BLE001
        db.rollback()
        faults.append(f"deliver: {type(exc).__name__}")
        log.exception("alert delivery failed")
    try:
        _write_state(db, now, out.get("evaluated", 0), len(people), "; ".join(faults))
    except Exception:                            # noqa: BLE001
        db.rollback()
        log.exception("alert state row not written")
    if faults:
        out["fault"] = "; ".join(faults)
    return out


def summary(res: dict) -> str:
    """What the sweep's own log line carries: only when something was queued or went wrong."""
    d = res.get("delivery") or {}
    bits = [f"{k} {res[k]}" for k in ("opened", "recovered", "updated", "queued", "storm", "daily") if res.get(k)]
    bits += [f"{k.lower()} {d[k]}" for k in ("SENT", "UNCERTAIN", "FAILED", "PENDING", "fault") if d.get(k)]
    if res.get("fault"):
        bits.append(f"FAULT {res['fault']}")
    return " · ".join(bits) if (res.get("queued") or res.get("daily") or res.get("fault")
                               or any(d.get(k) for k in ("UNCERTAIN", "FAILED", "PENDING", "fault"))) else ""


# ── the watcher of the alert layer itself ────────────────────────────────────────────────────────────────────

def check_alert_delivery(db: Session, now: datetime | None = None, started_at: float | None = None) -> tuple[str, str, list]:
    """Can a RED watcher's alert reach an admin, and did the last ones? Report-only: it opens no incident.

      RED    the layer is switched off · no admin has a verified Telegram · a message of the last 24 h is FAILED ·
             the alert step has not reported (or reported a fault of its own)
      AMBER  a message has been waiting for more than 5 minutes · a send of the last 24 h got no answer
      GREEN  recipients, a fresh report from the alert step, and nothing failed or stuck
    Messages of this watcher's OWN episodes do not count as failures here (they are named, in words)."""
    now = (_aw(now) or utcnow()).astimezone(timezone.utc)
    cfg = get_settings()
    if not cfg.alerts_enabled:
        return "RED", ("RED alerts are SWITCHED OFF by config (BB_ALERTS_ENABLED=false): no Telegram message is sent "
                       "for any RED watcher, no recovery is told, and nothing here is followed. A switched-off alarm "
                       "is not a healthy one."), []
    people, every = audience(db), admins(db)
    via = people[0].source if people and people[0].id == CHANNEL_ID else ""
    t = tally(db, now)
    st = state(db)
    n_open = db.query(func.count(WatcherAlert.id)).filter(WatcherAlert.state == "OPEN").scalar() or 0
    up_s = time.time() - (_IMPORTED_AT if started_at is None else started_at)
    red, amber, waiting = [], [], ""
    if not people:
        red.append(f"NO RECIPIENT: {len(every)} admin(s) may open the platform and none has a verified Telegram bot "
                   f"with a chat id and Telegram switched on. An admin saves and tests a bot on /telegram. Until "
                   f"then a RED watcher is told to nobody (the server's .env holds no channel either: "
                   f"BB_ALERT_TELEGRAM_BOT_TOKEN with _CHAT_ID, or Stock Hunter's pair)")
    if t["failed"]:
        named = []
        for m in t["failed_rows"][:3]:
            a = db.get(WatcherAlert, m.alert_id) if m.alert_id else None
            named.append(f"{m.kind}{' for ' + a.watcher if a is not None else ''} ({m.last_error or 'no reason kept'})")
        red.append(f"{t['failed']} message(s) of the last 24 h FAILED — every retry is spent: {'; '.join(named)}"
                   + (" …" if t["failed"] > 3 else ""))
    age = _age(st["at"], now) if st and st.get("at") else None
    limit = max(float(STATE_STALE_S), STATE_STALE_INTERVALS * float((st or {}).get("interval_s") or 0))
    if age is None or age > limit:
        said = ("the alert step has never reported" if st is None else
                "the alert step's report is unreadable" if age is None else
                f"the alert step last reported {dur(age)} ago (over {dur(limit)})")
        if up_s <= STARTUP_GRACE_S:
            waiting = f"{said}; this process started {dur(up_s)} ago and its first pass is still to come"
        else:
            red.append(f"THE ALERT STEP IS NOT RUNNING: {said}. Watchers are still read and shown here, and no "
                       f"Telegram message is sent for any of them. Read the sweeper's log for `alert step failed`")
    elif st.get("fault"):
        red.append(f"the alert step FAILED inside its last pass ({st['fault']}); read the sweeper's log")
    if t["slow"]:
        amber.append(f"{t['slow']} message(s) waiting for more than {dur(PENDING_SLOW_S)} "
                     f"(the oldest {dur(t['oldest_pending_s'])}): being retried")
    if t["uncertain"]:
        amber.append(f"{t['uncertain']} send(s) of the last 24 h got no answer from Telegram: each may have arrived "
                     f"twice, once, or not at all")
    counts = (f"{len(people)} recipient(s)"
              + (f": the server's own Telegram channel, from {via} — no admin has a bot of their own" if via else "")
              + " · "
              + (f"alert step ran {dur(age)} ago" if age is not None else "alert step: no report")
              + f" · 24 h: {t['sent']} sent, {t['failed']} failed, {t['pending']} pending · open alerts {n_open}")
    own = (f" · {t['failed_own']} failed message(s) about this watcher itself are not counted" if t["failed_own"] else "")
    if red:
        return "RED", "; ".join(red) + (" · also: " + "; ".join(amber) if amber else "") + f" · {counts}{own}", []
    if waiting:
        return "UNKNOWN", f"{waiting} · {counts}{own}", []
    if amber:
        return "AMBER", "; ".join(amber) + f" · {counts}{own}", []
    return "GREEN", counts + own, []


CHECKS = {NAME: check_alert_delivery}


# ── the page: /admin/engineering, panel "RED alerts (Telegram)" ──────────────────────────────────────────────

def panel(db: Session, now: datetime | None = None) -> dict:
    now = (_aw(now) or utcnow()).astimezone(timezone.utc)
    cfg = get_settings()
    verdict = db.query(EngineeringCheck).filter_by(name=NAME).first()
    opened = db.query(WatcherAlert).filter(WatcherAlert.state == "OPEN").order_by(WatcherAlert.opened_at).all()
    names = {u.id: u.display_name for u in db.query(User).filter(
        User.id.in_({a.acked_by for a in opened if a.acked_by} or {0})).all()}
    rows = []
    for a in opened:
        msgs = (db.query(AlertMessage)
                .filter(or_(AlertMessage.alert_id == a.id,
                            (AlertMessage.alert_id == a.storm_of) & (AlertMessage.kind == "STORM")) if a.storm_of
                        else AlertMessage.alert_id == a.id)
                .order_by(AlertMessage.id).all())
        first = next((m for m in msgs if m.kind in ("OPEN", "STORM")), None)
        last = msgs[-1] if msgs else None
        rows.append({"a": a, "red_for": dur(_age(a.opened_at, now)),
                     "outlook": outlook(db, a.watcher, now) if a.last_status == "RED" else None,
                     "told": first, "last": last,
                     "acked_by": names.get(a.acked_by, f"user {a.acked_by}") if a.acked_by else ""})
    recent = db.query(AlertMessage).order_by(AlertMessage.id.desc()).limit(10).all()
    watcher_of = {a.id: a for a in db.query(WatcherAlert).filter(
        WatcherAlert.id.in_({m.alert_id for m in recent if m.alert_id} or {0})).all()}
    ch = operator_channel()
    return {"verdict": verdict, "recipients": len(recipients(db)), "admins": len(admins(db)),
            "channel": ch.source if ch is not None else "",
            "enabled": bool(cfg.alerts_enabled), "remind_h": float(cfg.alert_remind_hours),
            "daily": bool(cfg.alert_daily), "daily_hour": int(cfg.alert_daily_utc_hour),
            "open": rows, "state": state(db),
            "recent": [{"m": m, "watcher": (watcher_of[m.alert_id].watcher if m.alert_id in watcher_of else "—")
                        + (" + others" if m.kind == "STORM" else "")} for m in recent],
            "max_tries": MAX_TRIES, "clear_streak": CLEAR_STREAK, "storm_at": STORM_AT}


def send_test(db: Session, user: User, now: datetime | None = None) -> dict:
    """Queue ONE test message to the admin who asked and try it at once. {state, why}: SENT, or the failure class
    and what happens next. The sweeper leaves the row alone for a minute, so the two cannot both send it."""
    now = (_aw(now) or utcnow()).astimezone(timezone.utc)
    to = user.id if _telegram_of(db, user.id) is not None else CHANNEL_ID if operator_channel() is not None else None
    if to is None:
        return {"state": "NOT SENT", "why": "this admin account has no verified Telegram bot with a chat id (or "
                                            "Telegram is switched off for it): save and test one on /telegram"}
    m = AlertMessage(alert_id=None, kind="TEST", user_id=to, text=text_test(zone_for(user), now),
                     created_at=now, state="PENDING", attempts=0, next_try_at=now + timedelta(minutes=BACKOFF_MIN[0]))
    db.add(m)
    db.commit()
    result = _send_one(db, m, now)
    left = MAX_TRIES - (m.attempts or 0)
    return {"state": result, "id": m.id, "channel": to == CHANNEL_ID,
            "why": "" if result == "SENT" else
                   f"{m.last_error} — the one repeat follows within about a minute" if result == "UNCERTAIN" else
                   f"{m.last_error}" if result == "FAILED" else
                   f"{m.last_error} — it is retried {left} more time(s) by the sweeper"}


def acknowledge(db: Session, alert_id: int, user: User, now: datetime | None = None) -> WatcherAlert | None:
    """An admin has seen this episode: its REMINDERS stop. Its recovery and an UNKNOWN are still told. Only this
    episode: the next RED of the same watcher is a new one."""
    a = db.get(WatcherAlert, alert_id)
    if a is None:
        return None
    if a.acked_at is None:
        a.acked_at, a.acked_by = (_aw(now) or utcnow()), user.id
    return a

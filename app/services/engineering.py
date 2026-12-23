"""🛠 ENGINEERING WATCHERS (v5.00, observability milestone Part 1).

Seven deterministic checks. NO AI anywhere in this file: every verdict
is arithmetic over stored rows, so the same inputs give the same answer
forever and a reviewer can re-derive any of them by hand.

THE LAW THIS FILE EXISTS FOR (Iron Rule 5): health endpoints lie. A
check that has never run is UNKNOWN, never GREEN — a board that reads
green before it has looked is exactly the failure that let an executor
serve 200s for six days while placing nothing.

Each check returns (status, detail, incident_or_None):
  GREEN  nothing to say
  AMBER  degraded, worth an incident at LOW/MED
  RED    broken, worth an incident at HIGH
A failing check OPENS one incident per (check, service) or UPDATES the
open one; recovery RESOLVES it and stamps the recovery time. Nothing
here executes, deploys, or reaches a box.
"""
from __future__ import annotations

import logging
import time
from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.platform import EngineeringCheck, Incident
from app.models.user import utcnow

log = logging.getLogger("brotherbot.engineering")

# Thresholds are named constants so a reviewer can see every number that
# decides a colour, and change one without hunting through prose.
CANDLE_STALE_MIN = 90          # 15m feed silent this long -> AMBER
CANDLE_DEAD_MIN = 240          # ... this long -> RED
BIAS_STALE_H = 24              # the Freshness Law's own bias window
BIAS_DEAD_D = 5                # coverage gap worth an incident
HEARTBEAT_STALE_MIN = 15
FALLBACK_ID_MAX_PCT = 20.0     # share of joined-by-guess groups
SIGNAL_ANOMALY_FACTOR = 0.25   # today vs the trailing 7-day mean
CONTRACT_SAMPLE = 50           # last N mirrored payloads to type-check

# ── RETIRED INSTRUMENTS ───────────────────────────────────────────────
# A symbol whose feed ended because the INSTRUMENT ended. Not a fault,
# and never recoverable: a watcher left to itself would hold this red
# forever, and a board that is permanently red is a board nobody reads.
#
# THE RULE THAT MAKES THIS SAFE: retirement is a HUMAN DECISION, never
# an inference. Nothing here may conclude "silent for N days, therefore
# delisted" — that reasoning would let any real outage suppress itself
# by lasting long enough, which is the worst failure this file could
# have. An entry is added by hand, dated, with the evidence that closed
# it, and an entry missing its date or reason is IGNORED (fail closed:
# a half-written retirement must not silence a live fault).
#
# Retired symbols are still NAMED on every verdict. Retired is not
# hidden; it is a different fact, reported as itself.
RETIRED_SYMBOLS = {
    # v5.22 — three rows retired by Shyam's explicit decision, 2026-09-03,
    # in his words. Retirement is a HUMAN fact recorded here, never a
    # timer's inference: these were STALE for 21-35 days and the platform
    # refused to conclude anything from that silence until told.
    "XRPUSD": ("2026-09-03 09:30 UTC",
               "pre-alias leftover now that XRP is live — the ingest "
               "canonicalizes XRPUSD to XRP, so this row can never be "
               "written again. No writer, by decision, 2026-09-03 (Shyam). "
               "Nothing deleted; history stays."),
    "USA500": ("2026-09-03 09:30 UTC",
               "dead alert since 2026-08-01. No writer, by decision, "
               "2026-09-03 (Shyam). Nothing deleted; history stays."),
    "USOIL": ("2026-09-03 09:30 UTC",
              "pre-alias name for OIL — the ingest canonicalizes USOIL to "
              "OIL, so this row can never be written again. No writer, by "
              "decision, 2026-09-03 (Shyam). Nothing deleted; history "
              "stays."),
    "US10Y": ("2026-08-27 20:58 UTC",
              "broker contract roll with NO SUCCESSOR — no US 10-year "
              "contract in either terminal's catalogue (confirmed on both "
              "terminals 2026-09-02, bot session; 12,949 rows over 19 "
              "months ended at that timestamp). Not a platform or reporter "
              "code change: the platform's candle ingest was untouched "
              "24-29 Aug. ADDED 2026-11-22 (bot side's catalogue read): the v7 "
              "terminal lists a ten-year contract again (UST10Y_H7, and "
              "TY_Z6_CFD), so 'no successor' is no longer true of that "
              "terminal. The retirement stands: nothing pushes it, and with "
              "its suffix stripped it would be written under US10Y, a name "
              "that now means the Treasury YIELD (series-identity-v1). A "
              "note price needs its own name before it is ever pushed "
              "again. ADDED 2026-12-15 (5.281, Shyam: 'Build us10Y'): it has "
              "one now — the ingest writes the broker's UST10Y_* contract "
              "under UST10Y, the T-note PRICE, never under US10Y. US10Y "
              "stays the yield; the old note-price rows under it stay "
              "where they are, excluded by series-identity-v1."),
}


def is_retired(symbol: str) -> tuple[str, str] | None:
    """The retirement record for a symbol, or None. Fails closed: an
    entry missing its date or its reason does not retire anything."""
    rec = RETIRED_SYMBOLS.get((symbol or "").upper())
    if not rec or len(rec) != 2 or not all(str(x).strip() for x in rec):
        return None
    return rec


def _sev(status: str) -> str:
    return {"RED": "HIGH", "AMBER": "MED"}.get(status, "LOW")


# ── the checks ────────────────────────────────────────────────────────

def check_candle_freshness(db: Session) -> tuple[str, str, list]:
    """Per symbol: is the 15m feed still arriving, on the symbol's OWN
    clock?

    v5.135 — silence is aged over OPEN minutes on the feed clock
    (`services/feed_clock`): the hour-of-week slots in which the symbol
    has printed bars over the last four weeks. DXY's nightly ICE pause
    (~21:00-00:00 UTC) read "slow: DXY 123m" and opened an incident every
    evening; on the feed clock those minutes are a scheduled break, not a
    silence. A symbol with fewer than two weeks of bars is judged on the
    calendar clock exactly as before, and the detail names which clock
    judged it — a dead feed learns no clock and cannot excuse itself.
    """
    from app.models.trading import Candle
    from app.services.feed_clock import open_age_minutes
    from app.services.market_time import aware
    from sqlalchemy import func

    rows = (db.query(Candle.symbol, func.max(Candle.ts))
            .filter(Candle.tf == "15m").group_by(Candle.symbol).all())
    stale, dead, retired, calendar = [], [], [], []
    for sym, newest in rows:
        if newest is None:
            continue
        rec = is_retired(sym)
        if rec is not None:
            retired.append(f"{sym} (retired {rec[0]})")
            continue
        age, clock = open_age_minutes(db, sym, aware(newest), cap=CANDLE_DEAD_MIN + 60)
        if clock == "calendar":
            calendar.append(sym)
        if age > CANDLE_DEAD_MIN:
            dead.append(f"{sym} {age/60:.0f}h")
        elif age > CANDLE_STALE_MIN:
            stale.append(f"{sym} {age:.0f}m")
    tail = (f" · retired: {', '.join(sorted(retired))}" if retired else "")
    if calendar:
        tail += (f" · on the calendar clock (under two weeks of bars): "
                 f"{', '.join(sorted(calendar)[:8])}")
    if dead:
        return "RED", f"no 15m candles: {', '.join(sorted(dead)[:8])}" + tail, [
            {"service": "reporter", "symbol": "", "title": "candle feed dead",
             "evidence": f"{len(dead)} symbol(s) beyond {CANDLE_DEAD_MIN}m of OPEN "
                         f"time on the feed clock: {', '.join(sorted(dead))}"}]
    if stale:
        return "AMBER", f"slow: {', '.join(sorted(stale)[:8])}" + tail, [
            {"service": "reporter", "symbol": "", "title": "candle feed slow",
             "evidence": f"{len(stale)} symbol(s) beyond {CANDLE_STALE_MIN}m of OPEN "
                         f"time on the feed clock: {', '.join(sorted(stale))}"}]
    return ("GREEN", f"{len(rows) - len(retired)} symbol(s) current on the feed clock "
                     f"(scheduled breaks learned from each symbol's own bars)" + tail, [])


def check_bias_coverage(db: Session) -> tuple[str, str, list]:
    """The bias_coverage logic as a check: which symbols has the brain
    stopped speaking about? (SILVER/US100 lived here for a week.)"""
    from datetime import timedelta as _td

    from app.models.trading import MarketBias
    from app.routers.webhooks import NEVER_POSTED, canonical_symbol
    from app.services.market_time import aware
    from app.services.scanner import bias_freshness

    silent, never, unreachable, invalid, quiet, retired = [], [], [], 0, [], []
    for row in db.query(MarketBias).all():
        valid, stale_h = bias_freshness(row, row.symbol)
        if valid is not None:
            continue
        invalid += 1
        # UNREACHABLE, not silent (v5.03). Ingest canonicalizes every
        # symbol, so a row stored under an ALIAS name — USOIL when the
        # canonical name is OIL — can never be written again: today's
        # push for USOIL lands on OIL. Such a row is frozen by
        # construction, and calling it a "brain push gap" sends the bot
        # side hunting for a push that is arriving correctly under the
        # canonical name. Dead storage is not a coverage gap.
        canon = canonical_symbol(row.symbol)
        if canon != row.symbol:
            unreachable.append(f"{row.symbol}→{canon}")
            continue
        # NEVER_POSTED is not "silent for 20,000 days". A row created by a
        # spread-only push has never carried an opinion; reporting it as a
        # coverage GAP would send the brain looking for a push it stopped
        # making, when it never started (v4.99's sentinel).
        if row.updated_at is not None and aware(row.updated_at) <= NEVER_POSTED + _td(days=1):
            never.append(row.symbol)
        elif is_retired(row.symbol):
            # v5.74 — RETIRED by a logged human decision (USA500, 3 Sep; out of
            # the bias core set 15 Sep) is not "silent": silence is a fault,
            # retirement is a fact. Named apart, never AMBER.
            retired.append(f"{row.symbol} ({is_retired(row.symbol)[0][:10]})")
        elif stale_h and stale_h > BIAS_DEAD_D * 24:
            silent.append(f"{row.symbol} {stale_h/24:.0f}d")
        elif stale_h and stale_h > BIAS_STALE_H:
            # v5.15 — THE BLIND WINDOW. The Freshness Law invalidates a
            # bias at 24h and the Radar shows it STALE from that moment,
            # but this check only opened an incident past 5 days. Between
            # the two the desk said INVALID while the board said GREEN —
            # two pages disagreeing about whether the same silence
            # matters. These are now NAMED (not alarmed: a symbol quiet
            # for a day is a fact to see, not a fault to raise), so what
            # the reader sees on the Radar is also on the board.
            quiet.append(f"{row.symbol} {stale_h/24:.1f}d")
    # The never-posted list rides on EVERY verdict, not just the quiet
    # one: it is the same fact whether or not some other symbol has also
    # gone silent, and a fact that only appears on the GREEN branch is a
    # fact nobody sees on the day it matters.
    tail = (f" · never posted: {', '.join(sorted(never)[:8])}" if never else "")
    if quiet:
        tail += (f" · INVALID past the {BIAS_STALE_H}h Freshness Law window "
                 f"(shown STALE on the Radar): {', '.join(sorted(quiet)[:8])}")
    if unreachable:
        tail += (f" · UNREACHABLE alias rows (frozen, cannot ever update): "
                 f"{', '.join(sorted(unreachable)[:8])}")
    if retired:
        tail += f" · RETIRED by decision (not silent): {', '.join(sorted(retired)[:8])}"
    if silent:
        return "AMBER", f"brain silent on {', '.join(sorted(silent)[:8])}" + tail, [
            {"service": "brain", "symbol": "", "title": "bias push coverage gap",
             "evidence": f"{len(silent)} symbol(s) past {BIAS_DEAD_D}d: "
                         f"{', '.join(sorted(silent))}. Candles unaffected — "
                         f"this is a PUSH gap, not a data outage."}]
    return "GREEN", f"{invalid} invalid, none past {BIAS_DEAD_D}d" + tail, []


def check_heartbeats(db: Session) -> tuple[str, str, list]:
    """Is anything reporting that it is alive, and is what it reports
    actually health?

    Two independent channels: the per-user VPS heartbeat, written by an
    executor's own reporter, and the council's `brain_status` artifact.
    Either can be silent while the other speaks, so both are named.

    TWO DISTINCTIONS, EARNED SEPARATELY (v5.06, from the live rows):

    1. SILENCE IS ONLY A FAULT WHERE A REPORT IS EXPECTED. The board
       showed rows 1 and 2 frozen at 2026-07-25 — demo rows written once
       and abandoned — beside row 4 reporting live. Treating every stored
       row as an expected witness holds the board red forever on dead
       records. Expectation is a FACT (does the user have an ACTIVE MT5
       account?), never an inference from age: "silent long enough,
       therefore not expected" would let a genuinely dead executor
       silence itself by staying dead, which is the same trap as
       inferring a delisting from silence.

    2. A FRESH HEARTBEAT IS NOT HEALTH. Row 4 reports every minute with
       `ea_running=true` and **`mt5_running=false`** — the reporter is
       alive and the terminal that places the orders is not. Reading
       only the timestamp calls that GREEN, which is Iron Rule 6 word
       for word: an executor served 200s for six days while placing
       nothing. What a live row REPORTS is checked, not just when.

    3. A TERMINAL THAT RUNS IS NOT A TERMINAL THAT IS CONNECTED (5.263,
       from the box and the terminal's Journal, 8 Dec 2026). 52834417
       lost its broker 09:52:20 -> 11:38:52 UTC. Its reporter posted every
       minute: `mt5_running=true`, `internet_ok=false` (the reporter fills
       that from MT5's own `terminal_info().connected`). The candles
       froze, v7 could not manage an open position and logged nothing,
       and this check read "1 reporting, terminals up" because it never
       read the flag. A fresh row that says "no broker" is RED; a stale
       row is judged as stale, never by what it last said.
    """
    from app.models.trading import MT5Account, VPSStatus
    from app.services.brain_status import latest_status
    from app.services.market_time import aware

    accounts = db.query(MT5Account).all()
    expected = {a.user_id for a in accounts if a.status == "active"}
    # v5.135 — a user number is a key, not a place: the reader who must act
    # on "user 14 MT5 NOT RUNNING" needs the terminal it names. The logins
    # registered to that user ride on the line (the heartbeat itself does
    # not carry one; the account heartbeat does, per login).
    logins: dict[int, list[str]] = {}
    for a in accounts:
        logins.setdefault(a.user_id, []).append(str(a.login))

    rows = db.query(VPSStatus).all()
    late, never, unexpected, live, sick, cut_off = [], [], [], 0, [], []
    for r in rows:
        if r.updated_at is None:
            never.append(f"user {r.user_id}")
            continue
        age = (utcnow() - aware(r.updated_at)).total_seconds() / 60
        if age <= HEARTBEAT_STALE_MIN:
            live += 1
            # It is reporting NOW, so it is an active reporter whatever
            # the account table says — and what it reports is the point.
            down = [n for n, ok in (("MT5", r.mt5_running),
                                    ("EA", r.ea_running)) if not ok]
            where = (f" (MT5 {'/'.join(sorted(set(logins[r.user_id])))})"
                     if logins.get(r.user_id) else " (no MT5 login registered)")
            if down:
                sick.append(f"user {r.user_id}{where} {'+'.join(down)} NOT RUNNING "
                            f"(heartbeat {age:.0f}m fresh)")
            elif not r.internet_ok:
                # MT5 down already says nothing can be placed; this is the other fact: it runs, and it
                # has no broker. Only the MT5 reporter sends this flag (terminal_info().connected).
                cut_off.append(f"user {r.user_id}{where} MT5 running, NOT CONNECTED TO ITS BROKER "
                               f"(heartbeat {age:.0f}m fresh)")
        elif r.user_id in expected:
            late.append(f"user {r.user_id} {age/60:.0f}h")
        else:
            unexpected.append(f"user {r.user_id} {age/60:.0f}h")

    brain = latest_status(db)
    tail = f" · council {brain['state'].lower()}"
    if brain.get("age_min") is not None:
        tail += f" ({brain['age_min']}m old)"
    if never:
        tail += f" · never posted: {', '.join(sorted(never)[:6])}"
    if unexpected:
        tail += (f" · no active account, silence expected: "
                 f"{', '.join(sorted(unexpected)[:6])}")

    # A live reporter whose terminal is down outranks a silent one: the
    # first is a measured fact from the executor itself.
    if sick:
        also = (f" Also: {'; '.join(cut_off)} — that terminal runs with no broker connection."
                if cut_off else "")
        return "RED", f"reporting but NOT TRADING: {'; '.join((sick + cut_off)[:4])}" + tail, [
            {"service": "executor", "symbol": "", "title": "heartbeat fresh, executor down",
             "evidence": f"{'; '.join(sick)}. The heartbeat is CURRENT — this "
                         f"is not staleness, it is the executor reporting its "
                         f"own terminal as down. A fresh heartbeat is not "
                         f"health (Iron Rule 6): nothing can be placed while "
                         f"MT5 is not running." + also}]
    if cut_off:
        return "RED", f"reporting but NOT TRADING: {'; '.join(cut_off[:4])}" + tail, [
            {"service": "executor", "symbol": "", "title": "heartbeat fresh, terminal has no broker connection",
             "evidence": f"{'; '.join(cut_off)}. The heartbeat is CURRENT — this is not staleness, it is "
                         f"the reporter saying its own terminal is not connected to its broker "
                         f"(MT5's terminal_info().connected). A terminal with no broker cannot place, "
                         f"modify or close an order, and the candles it feeds stop at the minute it "
                         f"dropped while its posts go on answering 200. Stops and targets already at "
                         f"the broker still stand; nothing the bot manages itself can happen. Read the "
                         f"terminal's Journal on the Windows VPS for the minute and the reason."}]
    if late:
        return "RED", f"stale: {', '.join(late[:6])}" + tail, [
            {"service": "executor", "symbol": "", "title": "heartbeat stale",
             "evidence": f"beyond {HEARTBEAT_STALE_MIN}m on accounts that are "
                         f"ACTIVE and therefore expected to report: "
                         f"{', '.join(late)}. A stale heartbeat is UNKNOWN "
                         f"health, never healthy."}]
    if not live:
        return "UNKNOWN", ("no reporter is currently posting a VPS heartbeat "
                           "— UNKNOWN, which is neither healthy nor failing"
                           + tail), []
    return "GREEN", f"{live} reporting, terminals up" + tail, []


def check_fallback_id(db: Session) -> tuple[str, str, list]:
    """FALLBACK_ID share should trend to zero now the brain adopts
    Pine's id. If it does not, that is a FINDING, not a shrug."""
    from app.models.trading import Signal

    since = utcnow() - timedelta(days=3)
    rows = (db.query(Signal.raw_payload)
            .filter(Signal.created_at >= since,
                    Signal.system == "v18").all())
    n = len(rows)
    if n < 10:
        return "UNKNOWN", f"only {n} v18 signal(s) in 3d — under the floor", []
    guessed = sum(1 for (p,) in rows if not (p or {}).get("pine_signal_id"))
    pct = guessed / n * 100
    if pct > FALLBACK_ID_MAX_PCT:
        return "AMBER", f"{pct:.0f}% joined by guess ({guessed}/{n})", [
            {"service": "brain", "symbol": "", "title": "FALLBACK_ID not falling",
             "evidence": f"{guessed} of {n} v18 signals in 3 days carry no "
                         f"pine_signal_id ({pct:.0f}%, ceiling "
                         f"{FALLBACK_ID_MAX_PCT}%). The brain should adopt "
                         f"Pine's id; this is the acceptance test for it."}]
    return "GREEN", f"{pct:.0f}% fallback ({guessed}/{n})", []


def check_signal_volume(db: Session) -> tuple[str, str, list]:
    """Today's signal count against a trailing 7-day baseline. A feed
    that stops is silent, not healthy — this is what catches it."""
    from app.models.trading import Signal

    now = utcnow()
    # v5.37 — a reconstruction row (backfill: true) is HEARD now and was
    # decided days ago; counting it here would let 26 replayed rows mask
    # a real collapse on the day they arrive, or fatten the baseline.
    def _live(rows):
        return sum(1 for r in rows if not (r.raw_payload or {}).get("backfill"))

    today = _live(db.query(Signal).filter(Signal.created_at >= now - timedelta(hours=24)).all())
    prior = _live(db.query(Signal).filter(Signal.created_at >= now - timedelta(days=8),
                                          Signal.created_at < now - timedelta(days=1)).all())
    if prior < 14:
        return "UNKNOWN", f"baseline too thin ({prior} in 7d)", []
    mean = prior / 7.0
    if today < mean * SIGNAL_ANOMALY_FACTOR:
        return "RED", f"{today} today vs {mean:.1f}/day baseline", [
            {"service": "brain", "symbol": "", "title": "signal volume collapse",
             "evidence": f"{today} signal(s) in 24h against a 7-day mean of "
                         f"{mean:.1f}/day (floor {SIGNAL_ANOMALY_FACTOR:.0%}). "
                         f"A silent feed reads identical to a quiet market — "
                         f"this check is the difference."}]
    return "GREEN", f"{today} today, baseline {mean:.1f}/day", []


REPORTER_FILE = "agents/mt5_reporter/mt5_reporter.py"


def shipped_sha256(path: str = REPORTER_FILE) -> str | None:
    """sha256 of a file as THIS DEPLOYMENT ships it, or None if absent.

    The container has no .git — a commit cannot be read at runtime (the
    v4.33 lesson, in version.py). But the file itself is in the image
    (`COPY agents ./agents`), so its bytes can be digested, and bytes are
    the thing a label was only ever standing in for.
    """
    import hashlib
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    f = root / path
    try:
        return hashlib.sha256(f.read_bytes()).hexdigest()
    except OSError:
        return None


def check_git_production_match(db: Session) -> tuple[str, str, list]:
    """Do the boxes run the code we think they run?

    v5.07 turns this from a LABEL into a MEASUREMENT. A `git_commit`
    string says what somebody believes was deployed and can be stale,
    copied or simply wrong; nothing on this side can check it. A
    `file_sha256` of the running file can be compared against the bytes
    this deployment ships, and that comparison either holds or does not.

    A DIFFERENCE IS NOT A FAULT. The reporter may legitimately run from
    its own sidecar repo at a different commit, so a mismatch is reported
    as what it is — the running bytes differ from the bytes shipped here,
    both digests named — and never as "wrong". Absent stays UNKNOWN.
    """
    from app.models.trading import VPSStatus

    rows = db.query(VPSStatus).all()
    digests = {(r.file_sha256 or "").strip().lower() for r in rows
               if (r.file_sha256 or "").strip()}
    labels = " · ".join(sorted(
        f"{(r.service_version or '?')}@{(r.git_commit or '')[:8]}"
        for r in rows if (r.git_commit or "").strip()))

    shipped = shipped_sha256()
    if shipped is None:
        return "UNKNOWN", (f"cannot measure: this deployment does not ship "
                           f"{REPORTER_FILE}"), []
    if not digests:
        # Fall back to the LABEL, and say plainly that it is one.
        if labels:
            return "UNKNOWN", (f"labels only, unverifiable: {labels} · no "
                               f"file_sha256 reported, so nothing is measured"), []
        return "UNKNOWN", ("no service reports git_commit or file_sha256 yet "
                           "— an absent commit is UNKNOWN, never a match"), []

    matched = {d for d in digests if d == shipped}
    differing = digests - matched
    if differing:
        return "AMBER", (f"running bytes differ from shipped: "
                         f"{', '.join(sorted(d[:12] for d in differing))} vs "
                         f"shipped {shipped[:12]}" + (f" · {labels}" if labels else "")), [
            {"service": "fleet", "symbol": "", "title": "running bytes differ from shipped",
             "evidence": f"reporter file_sha256 {', '.join(sorted(differing))} "
                         f"against {REPORTER_FILE} shipped by this deployment "
                         f"as {shipped}. This is a DIFFERENCE, not a verdict: "
                         f"the reporter may run from its own sidecar repo at "
                         f"another commit. Both digests are named so a human "
                         f"can decide which is intended."}]
    return "GREEN", (f"MEASURED match: {shipped[:12]} — the reporter is "
                     f"running the bytes this deployment ships"
                     + (f" · {labels}" if labels else "")), []


def check_payload_contract(db: Session) -> tuple[str, str, list]:
    """Type-check the last N mirrored payloads against the append-only
    contract. Never rejects anything — the mirror already stored them;
    this only reports what arrived malformed."""
    from app.models.trading import Signal

    rows = (db.query(Signal.signal_id, Signal.raw_payload)
            .order_by(Signal.created_at.desc()).limit(CONTRACT_SAMPLE).all())
    if not rows:
        return "UNKNOWN", "no mirrored signals yet", []
    bad = []
    for sid, p in rows:
        p = p or {}
        for key, kinds in (("symbol", str), ("direction", str),
                           ("entry", (int, float)), ("sl", (int, float))):
            v = p.get(key)
            if v is None:
                continue                      # absent is allowed; wrong TYPE is not
            if isinstance(v, str) and kinds is not str:
                try:
                    float(v)
                except ValueError:
                    bad.append(f"{sid}:{key}={v!r}")
            elif not isinstance(v, kinds) and not (kinds is str and isinstance(v, str)):
                bad.append(f"{sid}:{key}={type(v).__name__}")
    if bad:
        return "AMBER", f"{len(bad)} field(s) off-contract", [
            {"service": "brain", "symbol": "", "title": "payload contract drift",
             "evidence": f"in the last {len(rows)} mirrored signals: "
                         f"{', '.join(bad[:10])}"}]
    return "GREEN", f"last {len(rows)} payloads well-formed", []


def check_identity_flapping(db: Session) -> tuple[str, str, list]:
    """v5.28 (B9) — is more than one writer posting to one VPS row?

    Read from the append-only identity journal, never from the mutable
    `vps_status` row: a row that only holds its last writer cannot show
    alternation, so anything concluded from it would be an inference.
    FLAPPING (an identity returned after being replaced inside the
    window) is RED — two writers, one row, the v5.23 twins' cause seen
    from the heartbeat side. CHANGED is a deploy and is GREEN with the
    change named. No journal rows anywhere is UNKNOWN, never GREEN.
    """
    from app.services.identity_journal import CHANGED, FLAPPING, board

    b = board(db)
    if not b["rows"]:
        return "UNKNOWN", ("no identity journal rows yet — the journal starts "
                           "at the first heartbeat after v5.28; nothing is "
                           "known about the writers until then"), []
    specs = []
    for r in b["flapping"]:
        specs.append({"service": "executor", "symbol": "",
                      "title": "two writers, one row",
                      "evidence": f"user {r['user_id']}: {r['note']}. Measured "
                                  f"from the append-only identity journal "
                                  f"({r['rule']}), not inferred from the "
                                  f"mutable vps_status row."})
    if specs:
        return "RED", (f"identity FLAPPING on {len(specs)} row(s): "
                       + "; ".join(f"user {r['user_id']} {r['current']}" for r in b["flapping"])), specs
    changed = "; ".join(f"user {r['user_id']}: {r['note']}" for r in b["changed"])
    steady = len(b["rows"]) - len(b["changed"])
    return "GREEN", (f"{steady} row(s) stable"
                     + (f" · deploy seen — {changed}" if changed else "")
                     + f" ({b['window_h']}h window)"), []


def check_news_feed_age(db: Session) -> tuple[str, str, list]:
    """v5.45 — is the calendar the bots ASK still being posted?

    Since 2026-09-16 v7's NEWS01 gate reads `GET /api/v1/news/state` on
    every alert and blocks every entry when this platform answers
    UNKNOWN — which it does, by the Freshness Law, once the calendar's
    last post is older than FEED_MAX_AGE_H (180 min). A dead calendar
    here is therefore a visible cost on the bot side, and the bot side
    asked for the alarm. AMBER after one missed hourly post (90 min) so
    the alarm precedes the cost; RED at the cost itself; UNKNOWN when no
    post has ever been logged (the log line exists since v5.43).
    """
    from app.services.news_state import FEED_MAX_AGE_H, calendar_facts

    cal = calendar_facts(db, utcnow())
    if cal["last_post_at"] is None:
        return "UNKNOWN", ("no calendar post logged yet — the fetch clock starts at the first "
                           "post after v5.43; until then every symbol reads UNKNOWN and every v7 "
                           "entry is blocked as News UNKNOWN"), []
    age = cal["age_min"]
    limit = FEED_MAX_AGE_H * 60
    if age > limit:
        return "RED", (f"calendar last posted {age} min ago (limit {limit}) — every symbol reads "
                       f"UNKNOWN and EVERY v7 entry is blocked as News UNKNOWN until the brain's "
                       f"hourly push_news.py posts again"), [
            {"service": "brain", "symbol": "",
             "title": "calendar dead — every v7 entry blocks as News UNKNOWN",
             "evidence": (f"newest POST /webhooks/brain/news is {age} min old; the news_state feed "
                          f"answers UNKNOWN past {limit} min by the Freshness Law, and v7's NEWS01 "
                          f"gate (live 16 Sep) blocks on UNKNOWN. Measured from the webhook log, "
                          f"not inferred from event dates.")}]
    if age > 90:
        return "AMBER", (f"calendar last posted {age} min ago — one hourly post missed; at {limit} "
                         f"min every v7 entry blocks"), []
    return "GREEN", (f"calendar posted {age} min ago · {cal['high_24h_ahead']} HIGH event(s) in the "
                     f"next 24h · v7 asks this feed on every alert"), []


BACKUP_DIR_ENV = "BB_BACKUP_DIR"           # where the app container sees the host's backups/nightly (read-only mount)
BACKUP_LATE_H = 26                         # one night missed
BACKUP_DEAD_H = 50                         # two nights missed: an incident


def check_backup_freshness(db: Session) -> tuple[str, str, list]:
    """v5.226 — is there a VERIFIED database backup from last night, and is a copy off this server?

    Why a watcher and not only the job's own message. On 2026-11-24 the box turned out to have no scheduled
    backup at all — nothing had failed, the job simply did not exist, and nothing can report its own absence.
    So this judges the backup the way every feed here is judged: by the AGE of the newest verified file
    (`scripts/backup.sh` renames a dump to `brotherbot-*.dump` only after `pg_restore --list` has read it),
    never by "the job said OK". It reads the directory and LAST.json; it runs nothing and writes nothing.

    UNKNOWN — never GREEN — when no nightly backup has ever been recorded. AMBER when the backup is good but
    exists only on the server it backs up: that is one disk failure from having none, and it is not a pass.
    Proving a dump RESTORES is `scripts/restore_drill.sh`; this watcher does not claim it."""
    import json
    import os
    from pathlib import Path

    root = Path(os.environ.get(BACKUP_DIR_ENV, "/backups/nightly"))
    dumps = sorted(root.glob("brotherbot-*.dump"), key=lambda p: p.stat().st_mtime, reverse=True) if root.is_dir() else []
    last = {}
    try:
        last = json.loads((root / "LAST.json").read_text())
    except (OSError, ValueError):
        last = {}
    if not dumps and not last:
        return "UNKNOWN", (f"no nightly backup has ever been recorded in {root} — the job is not installed "
                           f"(runbook H2) or its directory is not mounted. Hand-made pre-release dumps are not judged here"), []
    spec = lambda title, evidence: [{"service": "platform", "symbol": "", "title": title, "evidence": evidence}]  # noqa: E731
    if last and last.get("ok") is False:
        why = str(last.get("reason") or "no reason recorded")[:300]
        return "RED", f"the last backup run FAILED ({last.get('finished', '?')}): {why}", spec(
            "nightly database backup failed", f"backups/nightly/LAST.json: {why}")
    if not dumps:
        return "RED", f"LAST.json reports a backup but {root} holds no verified dump", spec(
            "nightly backup file is missing", f"LAST.json names {last.get('file')}; no brotherbot-*.dump exists in {root}")
    newest = dumps[0]
    age_h = (time.time() - newest.stat().st_mtime) / 3600
    size = f"{newest.stat().st_size / 1048576:.0f} MB"
    what = f"{newest.name} · {size} · {age_h:.1f} h old · {len(dumps)} kept"
    if age_h > BACKUP_DEAD_H:
        return "RED", f"newest verified backup is {age_h:.0f} h old — two nights missed: {what}", spec(
            "no database backup for two nights", f"newest verified dump {newest.name} is {age_h:.0f} h old (limit {BACKUP_DEAD_H} h); "
            f"the job is not running or is failing before it can say so — read backups/nightly/backup.log and `crontab -l`")
    if age_h > BACKUP_LATE_H:
        return "AMBER", f"newest verified backup is {age_h:.0f} h old — last night's run is missing: {what}", []
    offsite = str(last.get("offsite") or "")
    if offsite.startswith("FAILED"):
        return "AMBER", f"backup verified, but the OFF-SITE copy failed: {offsite[:160]} · {what}", spec(
            "off-site backup copy failed", f"backups/nightly/LAST.json: {offsite[:300]}")
    if offsite.startswith("OK"):
        return "GREEN", f"verified and copied off the server: {what} · read as an archive by pg_restore, sha256 recorded", []
    # THE SECOND SERVER'S RECEIPT (Shyam, 24 Nov: no paid storage — "manage with this 2 server"). The other machine
    # PULLS the newest dump, checks its sha256 against the one recorded here, and writes OFFSITE.json back
    # (`scripts/offsite_pull.ps1`, through the one door `scripts/offsite_door.py`). A copy is believed only on the receiver's own word about what it stored: the
    # receipt must name a dump this directory still holds, with that dump's own sha256, and be fresh.
    receipt = {}
    try:
        receipt = json.loads((root / "OFFSITE.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        receipt = {}
    if receipt:
        named = root / str(receipt.get("file") or "-")
        sha_here = ""
        try:
            sha_here = (root / (named.name + ".sha256")).read_text().split()[0]
        except (OSError, IndexError):
            sha_here = ""
        held_h = (time.time() - named.stat().st_mtime) / 3600 if named.is_file() else None
        who = str(receipt.get("host") or "the second server")[:40]
        if held_h is not None and sha_here and str(receipt.get("sha256") or "").lower() == sha_here.lower() and held_h <= BACKUP_DEAD_H:
            return "GREEN", (f"verified here and held on {who}: {named.name} (its sha256 matches; that dump is {held_h:.0f} h old) · "
                             f"newest here {what}"), []
        why = ("names a dump that is no longer here" if held_h is None else
               "carries a sha256 that is not this dump's" if not sha_here or str(receipt.get("sha256") or "").lower() != sha_here.lower()
               else f"is for a dump {held_h:.0f} h old — the second server has not pulled for two nights")
        return "AMBER", f"backup verified ({what}) — the second server's receipt {why}: {who}, {receipt.get('file')}", spec(
            "the second server's backup copy is stale or does not match", f"backups/nightly/OFFSITE.json {why}")
    return "AMBER", (f"backup verified ({what}) — but it exists ONLY on the server it backs up: a lost disk loses "
                     f"both. No receipt from a second server yet (backups/nightly/OFFSITE.json)"), []


def check_sweep_cadence(db: Session) -> tuple[str, str, list]:
    """v5.226 — how long the PREVIOUS sweep took, and where its time went (`sweeper.timed`).

    The loop is 60 s of sleep plus the sweep, and everything the sweep does — expiring signals, resolving lanes,
    warming snapshots, these watchers — is as late as the sweep is long. On 24 Nov a round took five to eight
    minutes and nothing said why. This reports; it opens no incident and changes nothing: what to do about a slow
    step is decided after the step is known. UNKNOWN until one sweep has finished in this process."""
    from app.services import sweeper

    last = dict(sweeper.LAST_SWEEP)
    if not last:
        return "UNKNOWN", "no sweep has been timed in this process yet (the first sweep after a start is the one running now)", []
    where = ", ".join(f"{k} {v:.0f} s" for k, v in (last.get("where") or [])[:4]) or "under a second everywhere it was sampled"
    seconds = float(last.get("seconds") or 0)
    detail = f"the previous sweep took {seconds:.0f} s · where: {where}"
    if last.get("rss_end_mb") is not None:       # v5.236 — the sweeping process's memory, and which step gained it
        gained = ", ".join(f"{k} +{v} MB" for k, v in (last.get("grew") or [])) or "no step gained a megabyte"
        detail += (f" · memory of the sweeping process {last.get('rss_start_mb') or 0:.0f} MB -> {last['rss_end_mb']:.0f} MB"
                   f" · gained while running: {gained}")
    if seconds > sweeper.SLOW_SWEEP_S:
        return "AMBER", detail + f" · over {sweeper.SLOW_SWEEP_S} s: everything the sweep does runs that late", []
    return "GREEN", detail, []


# ── THE OUTSIDE WITNESS ───────────────────────────────────────────────
# Every check above compares the platform with itself, and INTERNAL
# CONSISTENCY IS NOT CORRECTNESS: for weeks every 1m..30m candle of the
# clock-mismatch weeks sat one hour late and this board stayed green. The
# one witness outside the platform is agents/mt5_reporter/mt5_compare.py
# on the Windows box (MT5's own bars against the read API, bar by bar).
# Run with --report it POSTs its SUMMARY; this check reads the newest one.
COMPARE_FILE = "agents/mt5_reporter/mt5_compare.py"
WITNESS_STALE_H = 26           # the standing task is DAILY: 24 h, plus two for a long run or a late start.
                               # Past this the newest report is STALE: its verdict is history, not a reading
WITNESS_CLOCK_GAP_MIN = 15     # the box's "finished" against this platform's "received": named beyond this
WITNESS_MATCH, WITNESS_DIFF, WITNESS_NOT_COMPARABLE = "MATCH", "DIFFERENCES FOUND", "NOT COMPARABLE"
WITNESS_STALE, WITNESS_NEVER = "STALE", "NEVER REPORTED"
WITNESS_TOOL, WITNESS_INCONSISTENT = "TOOL NOT RECOGNISED", "INCONSISTENT REPORT"
WITNESS_LOOSENED, WITNESS_UNREADABLE = "LOOSENED TOLERANCE", "UNREADABLE VERDICT"
_WITNESS_COLOUR = {WITNESS_MATCH: "GREEN", WITNESS_DIFF: "RED"}      # every other state is AMBER; NEVER is UNKNOWN


def _witness_contradiction(r) -> str:
    """Why a row that says MATCH does not carry a match's counts, or ''. One word must not carry two facts."""
    if r.series <= 0 or r.bars_compared <= 0:
        return "it compared nothing"
    if r.n_match != r.series or r.n_differences or r.n_not_compared:
        return f"{r.n_match} of {r.series} series matched ({r.n_differences} differ, {r.n_not_compared} not compared)"
    if r.identical != r.bars_compared or r.missing or r.extra or r.different or r.shifted:
        return (f"{r.identical} of {r.bars_compared} bars identical, MISSING {r.missing}, EXTRA {r.extra}, "
                f"DIFFERENT {r.different}, SHIFTED {r.shifted}")
    if r.clock_status != "AGREE":
        return f"its clock witness reads {r.clock_status or 'nothing'}, and a match needs AGREE"
    if r.exit_code not in (0, None):
        return f"its exit code was {r.exit_code}"
    return ""


def outside_witness(db: Session, now=None) -> dict:
    """The newest report per MT5 login, each folded to ONE state. Reads only.

    Judged: rows sent with an admin's key (`by_admin`). Rows from any other key are counted and named, never
    judged. Staleness is measured on THIS platform's clock (`received_at`), never on the sender's."""
    from app.models.platform import CompareReport
    from app.services.market_time import aware

    now = now or utcnow()
    served = shipped_sha256(COMPARE_FILE)
    not_judged = db.query(CompareReport).filter(CompareReport.by_admin.is_(False)).count()
    newest: dict[str, object] = {}
    for r in (db.query(CompareReport).filter(CompareReport.by_admin.is_(True))
              .order_by(CompareReport.received_at.desc(), CompareReport.id.desc()).limit(500)):
        newest.setdefault(r.mt5_login or "", r)
    out = []
    for login, r in sorted(newest.items()):
        age_h = (now - aware(r.received_at)).total_seconds() / 3600
        counts = (f"{r.series} series ({r.n_match} MATCH, {r.n_differences} DIFFERENCES, {r.n_not_compared} NOT "
                  f"COMPARED), {r.bars_compared} bars compared, {r.identical} identical, MISSING {r.missing}, "
                  f"EXTRA {r.extra}, DIFFERENT {r.different}, SHIFTED {r.shifted}, clock {r.clock_status or 'not stated'}")
        tool_ok = bool(served) and r.tool_sha256 == served
        tool = (f"tool {r.tool_version or '?'} ({'the file this deployment serves' if tool_ok else 'see below'})")
        tool_flag = ("" if tool_ok else
                     f"the tool sha256 is NOT the one this deployment serves: sent {(r.tool_sha256 or 'none')[:12]}, "
                     f"served {(served or 'UNREADABLE')[:12]} (fetch /downloads/mt5-compare.py again, block W2)")
        text = " ".join((r.verdict_text or "").split())[:300]
        contradiction = _witness_contradiction(r) if r.verdict == WITNESS_MATCH else ""
        if age_h > WITNESS_STALE_H:
            state = WITNESS_STALE
            said = (f"no report for {age_h:.1f} h (limit {WITNESS_STALE_H} h): the daily run did not happen or its "
                    f"report did not arrive. its last word was {r.verdict or 'nothing'}, and that is history, not a "
                    f"reading of today")
        elif r.verdict == WITNESS_DIFF:
            state, said = WITNESS_DIFF, f"{text or WITNESS_DIFF} · {counts}"
        elif r.verdict == WITNESS_NOT_COMPARABLE:
            state, said = WITNESS_NOT_COMPARABLE, (f"the witness ran and could not witness: {text or 'no reason sent'} "
                                                   f"· {counts}. This is neither a match nor a difference")
        elif r.verdict.startswith("MATCH ONLY AT A LOOSENED"):
            state, said = WITNESS_LOOSENED, f"{text or r.verdict} · {counts}. Not the acceptance rule, so not a match"
        elif r.verdict != WITNESS_MATCH:
            state, said = WITNESS_UNREADABLE, (f"the report's verdict is {r.verdict or 'empty'!r}, which this check "
                                               f"does not know · {counts}")
        elif contradiction:
            state, said = WITNESS_INCONSISTENT, (f"the report says MATCH and its own counts do not: {contradiction}. "
                                                 f"Not believed")
        elif not tool_ok:
            state, said = WITNESS_TOOL, f"the report says MATCH ({counts}), but {tool_flag}. Not believed as a match"
        else:
            state, said = WITNESS_MATCH, f"{counts}"
        line = f"MT5 {login or '(login not read)'}: {state} — {said}"
        if state not in (WITNESS_TOOL,) and tool_flag:
            line += f" · {tool_flag}"
        line += f" · windows {', '.join(str(w) for w in (r.windows or [])[:6]) or 'not stated'} · {tool}".replace(
            " (see below)", "")
        line += f" · received {age_h:.1f} h ago"
        if r.finished_at is not None:
            gap = abs((aware(r.received_at) - aware(r.finished_at)).total_seconds()) / 60
            if gap > WITNESS_CLOCK_GAP_MIN:
                line += (f" · the box stamped its finish {gap:.0f} min away from this platform's receipt: one of "
                         f"the two clocks, or a slow send")
        out.append({"login": login, "state": state, "line": line, "said": said, "row_id": r.id,
                    "colour": _WITNESS_COLOUR.get(state, "AMBER")})
    return {"rule": "outside-witness-v1", "logins": out, "not_judged": not_judged, "served": served,
            "stale_h": WITNESS_STALE_H}


def check_mt5_outside_witness(db: Session, now=None) -> tuple[str, str, list]:
    """Has something OUTSIDE the platform compared its candles with the broker's, lately, and what did it say?

    The states, each its own and none inferred from another:
      MATCH                fresh, by the tool this deployment serves, counts consistent        -> GREEN
      DIFFERENCES FOUND    the witness found bars that differ; the counts are printed          -> RED
      NOT COMPARABLE       the witness ran and could not compare (no terminal, a refused key)  -> AMBER
      STALE                the newest report is older than WITNESS_STALE_H, whatever it said   -> AMBER
      TOOL NOT RECOGNISED  a MATCH from a file whose sha256 this deployment does not serve     -> AMBER
      INCONSISTENT REPORT  a MATCH whose own counts are not a match's                          -> AMBER
      NEVER REPORTED       no report has ever arrived: not green, and not red by inference     -> UNKNOWN
    One line per MT5 login (each terminal is its own witness); the worst colour decides. It reads rows; it
    sends nothing, and a MATCH here says what the tool compared and no more (the detail carries the size)."""
    w = outside_witness(db, now=now)
    tail = (f" · {w['not_judged']} report(s) sent with a key whose owner is not an admin are stored and not judged"
            if w["not_judged"] else "")
    if not w["logins"]:
        return "UNKNOWN", (f"{WITNESS_NEVER} — no run of mt5_compare --report has reached this platform. That is "
                           f"not a match and not a difference: nothing outside the platform has been compared with "
                           f"it. The daily task is in agents/mt5_reporter/README.md, 'The standing check'" + tail), []
    colours = {x["colour"] for x in w["logins"]}
    status = "RED" if "RED" in colours else "AMBER" if "AMBER" in colours else "GREEN"
    worst = next(x for x in w["logins"] if x["colour"] == status)
    detail = f"{worst['state']} — " + " | ".join(x["line"] for x in w["logins"]) + tail
    specs = [{"service": f"mt5:{x['login'] or 'unknown'}", "symbol": "",
              "title": {WITNESS_DIFF: "MT5 and the platform hold different candles",
                        WITNESS_STALE: "the outside witness has stopped reporting",
                        WITNESS_NOT_COMPARABLE: "the outside witness could not compare"}.get(
                            x["state"], f"outside witness: {x['state'].lower()}"),
              "evidence": f"{x['line']} (compare_reports row {x['row_id']}). The offending bars are in the tool's "
                          f"own output on the Windows box (compare_daily.txt); this platform holds the counts only."}
             for x in w["logins"] if x["colour"] in ("RED", "AMBER")]
    return status, detail, specs


# ── APPROVED WITHOUT TICKET ───────────────────────────────────────────
# Five checks of 2 Dec 2026, section 5: "Nothing says 'approved but no
# ticket'". This reads the mirror the platform already receives and
# counts approvals that no executor word followed. It OBSERVES: nothing
# here reaches the brain, a bridge or an executor.
AWT_WINDOW_H = 72              # approvals heard in the last three days are read
AWT_GRACE_MIN = 30             # an approval younger than this is WAITING: the executor-outcome mirror
                               # re-posts every 10 minutes, so three rounds may pass before silence is named
AWT_OK, AWT_FLAGGED = "OK", "APPROVED WITHOUT TICKET"
AWT_NOTHING, AWT_CANNOT = "NOTHING APPROVED", "CANNOT MEASURE"
_AWT_EMPTY = (None, "", 0, "0", False)


def _awt_fold(system: str, mirrored: int, cases: list[dict], backfilled: int, what: str) -> dict:
    """cases: {"ref", "when", "word": ticket|refused|answered|silent|waiting, "note"}."""
    n = {k: sum(1 for c in cases if c["word"] == k) for k in ("ticket", "refused", "answered", "silent", "waiting")}
    due = len(cases) - n["waiting"]
    flagged = [c for c in cases if c["word"] in ("answered", "silent")]
    if not mirrored:
        state = AWT_CANNOT
        line = (f"no {what} reached the mirror in {AWT_WINDOW_H} h, so what {system} approved and placed cannot be "
                f"seen from here. That is not a clean record")
    elif not due:
        state = AWT_NOTHING
        line = f"{mirrored} {what}(s) mirrored, none of them an approval older than the grace period"
    else:
        state = AWT_FLAGGED if flagged else AWT_OK
        line = f"{n['ticket']} of {due} approval(s) carry a ticket"
        if n["refused"]:
            line += f", {n['refused']} refused by the executor in its own words"
        if flagged:
            line += f". {len(flagged)} of {due} have NO TICKET"
            if n["silent"]:
                line += f": {n['silent']} with no executor word at all"
            if n["answered"]:
                line += f"{',' if n['silent'] else ':'} {n['answered']} answered by the executor with no ticket"
            line += " — " + ", ".join(f"{c['ref']}{c['note']}" for c in flagged[:8])
            if len(flagged) > 8:
                line += f" and {len(flagged) - 8} more"
    if n["waiting"]:
        line += f" · {n['waiting']} inside the grace period, not judged yet"
    if backfilled:
        line += f" · {backfilled} backfilled row(s) counted apart, never judged"
    return {"system": system, "state": state, "line": f"{system}: {state} — {line}", "mirrored": mirrored,
            "approved": due, "flagged": flagged, "backfilled": backfilled, **n}


def approved_without_ticket(db: Session, now=None) -> dict:
    """Per system, the approvals of the last AWT_WINDOW_H and what the mirror holds of the executor's word.

    WHAT THE MIRROR CAN SEE, and so what this can say:
      v18  `signals` rows with status approved / executed (the council's decision), and for each one the
           executor's word exactly as `soak._executor_word` reads it (ticket, executor_status on the mirrored
           payload or the newest decision row for the id), a broker row joined by attribution-v1, or a stored
           attribution. The signal's own status "executed" is the BRAIN's word, never the executor's.
      v7   `decision_events` rows v7 mirrored as accepted / executed / approved, grouped by signal id, and on
           ANY v7 row of that id: `order_id` or `ticket` (the MT5 ticket), an executor-stage refusal
           (`stage` executor / gate EXECUTOR-*), or a stored attribution (v7's own open-slot list).
    WHAT IT CANNOT SEE: an approval that never reached the mirror (five checks N1); whether a ticket is a
    real position at the broker (that is the reporter's trade row, and `soak` dimension 1 reads it); why a
    ticket is absent. A flagged row means the MIRROR holds no ticket and no refusal for an approval, not that
    nothing was placed. A system with no row in the window is CANNOT MEASURE, never OK. Reads only."""
    from sqlalchemy import or_

    from app.models.trading import DecisionEvent, Signal, SignalAttribution, Trade
    from app.services.market_time import aware
    from app.services.routes import TRADED
    from app.services.soak import APPROVED, _REFUSAL_WORDS, _executor_word, _is_backfill

    now = now or utcnow()
    since, grace = now - timedelta(hours=AWT_WINDOW_H), now - timedelta(minutes=AWT_GRACE_MIN)

    def attributed(refs: set) -> set:
        if not refs:
            return set()
        return {sid for (sid,) in db.query(SignalAttribution.signal_id)
                .filter(SignalAttribution.signal_id.in_(sorted(refs))).all()}

    # ---- v18: the council's approvals ----
    rows = (db.query(Signal).filter(Signal.system == "v18", Signal.created_at >= since, Signal.created_at <= now)
            .order_by(Signal.created_at.asc()).all())
    approved = [s for s in rows if s.status in APPROVED]
    back = [s for s in approved if _is_backfill(s)]
    approved = [s for s in approved if not _is_backfill(s)]
    ids = [s.id for s in approved]
    joined = ({sid for (sid,) in db.query(Trade.signal_id).filter(Trade.signal_id.in_(ids)).all()} if ids else set())
    mapped = attributed({s.signal_id for s in approved})
    cases = []
    for s in approved:
        case = {"ref": s.signal_id, "when": aware(s.created_at), "note": ""}
        word = _executor_word(db, s)
        if s.id in joined or s.signal_id in mapped or word["ticket"]:
            case["word"] = "ticket"
        elif word["status"] and any(x in word["status"].lower() for x in _REFUSAL_WORDS):
            case["word"] = "refused"
        elif aware(s.created_at) > grace:
            case["word"] = "waiting"
        elif word["status"]:
            case["word"], case["note"] = "answered", f" (executor said {word['status'][:24]})"
        else:
            case["word"] = "silent"
            case["note"] = " (the brain's own status is executed)" if s.status == "executed" else ""
        cases.append(case)
    v18 = _awt_fold("v18", len(rows), cases, len(back), "v18 signal row")

    # ---- v7: the acceptances v7 itself mirrored ----
    drows = (db.query(DecisionEvent)
             .filter(DecisionEvent.system == "v7", DecisionEvent.created_at >= since, DecisionEvent.created_at <= now)
             .order_by(DecisionEvent.created_at.asc(), DecisionEvent.id.asc()).all())
    groups: dict[str, dict] = {}
    n_back = 0
    for d in drows:
        p = d.raw_payload if isinstance(d.raw_payload, dict) else {}
        if d.status not in TRADED or str(p.get("kind") or "").startswith("executor_outcome"):
            continue
        if p.get("backfill"):
            n_back += 1
            continue
        ref = (d.signal_ref or "").strip()
        groups.setdefault(ref or f"(v7 row {d.id}, no signal id)", {"ref": ref, "when": aware(d.created_at)})
    refs = {g["ref"] for g in groups.values() if g["ref"]}
    said: dict[str, str] = {}
    if refs:
        # every v7 row of those ids, whenever it was heard: the ticket may ride a later row than the acceptance
        for d in (db.query(DecisionEvent).filter(DecisionEvent.system == "v7",
                                                 DecisionEvent.signal_ref.in_(sorted(refs))).all()):
            p = d.raw_payload if isinstance(d.raw_payload, dict) else {}
            if p.get("order_id") not in _AWT_EMPTY or p.get("ticket") not in _AWT_EMPTY:
                said[d.signal_ref] = "ticket"
            elif (str(p.get("stage") or "").lower() == "executor"
                  or str(p.get("gate") or "").upper().startswith("EXECUTOR")):
                said.setdefault(d.signal_ref, "refused")
    mapped = attributed(refs | {f"v7-{r}" for r in refs})
    by_trade = set()
    if refs:
        by_trade = {sid for (sid,) in db.query(Signal.signal_id).join(Trade, Trade.signal_id == Signal.id)
                    .filter(or_(Signal.signal_id.in_(sorted(refs)),
                                Signal.signal_id.in_(sorted(f"v7-{r}" for r in refs)))).all()}
    cases = []
    for label, g in groups.items():
        ref = g["ref"]
        case = {"ref": label, "when": g["when"], "note": ""}
        if ref and (said.get(ref) == "ticket" or ref in mapped or f"v7-{ref}" in mapped
                    or ref in by_trade or f"v7-{ref}" in by_trade):
            case["word"] = "ticket"
        elif ref and said.get(ref) == "refused":
            case["word"] = "refused"
        elif g["when"] > grace:
            case["word"] = "waiting"
        else:
            case["word"] = "silent"
        cases.append(case)
    v7 = _awt_fold("v7", len(drows), cases, n_back, "v7 decision row")
    return {"rule": "approved-without-ticket-v1", "v18": v18, "v7": v7, "window_h": AWT_WINDOW_H,
            "grace_min": AWT_GRACE_MIN}


def check_approved_without_ticket(db: Session, now=None) -> tuple[str, str, list]:
    """Did every approval the mirror holds get a ticket, or the executor's own refusal? Per system.

      OK                       every approval older than the grace period carries a ticket or a refusal
      APPROVED WITHOUT TICKET  at least one carries neither                              -> RED, ids named
      NOTHING APPROVED         rows reached the mirror, none an approval to judge
      CANNOT MEASURE           no row of that system reached the mirror in the window
    RED if either system is flagged. Otherwise UNKNOWN while either system CANNOT MEASURE (a board must not
    read green over an arm it cannot see), or while neither had anything to judge. GREEN only when at least
    one system was judged clean and the other was judged clean or had nothing approved; the detail says
    which. It reads the mirror and sends nothing anywhere."""
    r = approved_without_ticket(db, now=now)
    both = (r["v18"], r["v7"])
    detail = (" | ".join(x["line"] for x in both)
              + f" · window {AWT_WINDOW_H} h, grace {AWT_GRACE_MIN} min · the mirror's word only: a missing ticket "
                f"here is a ticket the mirror does not hold")
    states = {x["state"] for x in both}
    if AWT_FLAGGED in states:
        specs = [{"service": x["system"], "symbol": "", "title": f"{x['system']}: approved without ticket",
                  "evidence": (f"{x['line']}. Every id: {', '.join(c['ref'] for c in x['flagged'][:60])}. This says "
                               f"the mirror holds no ticket and no executor refusal for these approvals, not that "
                               f"nothing was placed: read the executor's own log and the broker's tickets for each "
                               f"id before concluding. The platform sent nothing and will send nothing.")}
                 for x in both if x["state"] == AWT_FLAGGED]
        return "RED", detail, specs
    if AWT_CANNOT in states or AWT_OK not in states:
        return "UNKNOWN", detail, []
    return "GREEN", detail, []


CHECKS = {
    "backup_freshness": check_backup_freshness,
    "sweep_cadence": check_sweep_cadence,
    "candle_freshness": check_candle_freshness,
    "news_feed_age": check_news_feed_age,
    "bias_coverage": check_bias_coverage,
    "heartbeats": check_heartbeats,
    "fallback_id": check_fallback_id,
    "signal_volume": check_signal_volume,
    "git_production_match": check_git_production_match,
    "payload_contract": check_payload_contract,
    "identity_flapping": check_identity_flapping,
    "mt5_outside_witness": check_mt5_outside_witness,
    "approved_without_ticket": check_approved_without_ticket,
}
# v5.257 — the control checks (services/control_checks.py): shared signal ids, trade links, snapshot compute time,
# the sweeping process's memory, who is posting. Report-only: none opens an incident.
from app.services.control_checks import CHECKS as _CONTROL_CHECKS  # noqa: E402

CHECKS.update(_CONTROL_CHECKS)
# v5.293 — `snapshot_writers` (services/version_split.py): who wrote each sweep-warmed snapshot row and whether it is
# inside its promise; RED when two code versions are writing. Report-only. Its detail carries the runner's version.
from app.services.version_split import CHECKS as _VERSION_CHECKS  # noqa: E402

CHECKS.update(_VERSION_CHECKS)
# v5.294 — `alert_delivery` (services/watcher_alerts.py): can a RED watcher's Telegram alert reach an admin, and did
# the last ones. Report-only. The alert layer READS this board after `run_checks`; nothing above is changed by it.
from app.services.watcher_alerts import CHECKS as _ALERT_CHECKS  # noqa: E402

CHECKS.update(_ALERT_CHECKS)


# ── incident lifecycle ────────────────────────────────────────────────

def _next_public_id(db: Session) -> str:
    """The next free INC-nnnn.

    Two traps, both hit in one run: the session is `autoflush=False`, so
    rows added earlier in THIS pass are invisible to a query until they
    are flushed — flush first or a second incident in the same sweep is
    handed the same id and the UNIQUE constraint poisons the whole
    transaction. And COUNT is not a sequence: once anything is deleted,
    count+1 collides with a live id. Read the highest number that
    exists and add one."""
    db.flush()
    top = 0
    for (pid,) in db.query(Incident.public_id).all():
        try:
            top = max(top, int(str(pid).split("-")[-1]))
        except ValueError:                       # a hand-typed id: skip it
            continue
    return f"INC-{top + 1:04d}"


def _open_or_update(db: Session, check: str, status: str, spec: dict) -> Incident:
    """One incident per (check, service) while the fault persists."""
    row = (db.query(Incident)
           .filter(Incident.check_name == check,
                   Incident.service == spec.get("service", ""),
                   Incident.status.notin_(("RESOLVED", "REJECTED")))
           .first())
    now = utcnow()
    if row is None:
        row = Incident(public_id=_next_public_id(db), check_name=check,
                       service=spec.get("service", ""),
                       symbol=spec.get("symbol", ""), tf=spec.get("tf", ""),
                       detected_at=now, status="OPEN")
        db.add(row)
    row.severity = _sev(status)
    row.title = spec.get("title", check)[:255]
    # v5.15 — A RECURRENCE IS NOT A NEW FAULT, and it is not the same one
    # either. The table already knows: every recovery resolves an
    # incident and the next fault opens a fresh one, so prior RESOLVED
    # rows for this (check, service) are a count nobody was reading. A
    # feed that goes quiet, recovers, and goes quiet again has a
    # different cause than a feed that stopped once — and the reader
    # cannot see that from a single open incident.
    prior = (db.query(Incident)
             .filter(Incident.check_name == check,
                     Incident.service == spec.get("service", ""),
                     Incident.status == "RESOLVED",
                     Incident.id != row.id).count())
    ordinal = prior + 1
    row.evidence = spec.get("evidence", "")
    if prior:
        row.evidence += (f" · OCCURRENCE #{ordinal} — this condition has "
                         f"recovered and returned {prior} time(s) before. A "
                         f"recurring gap has a different cause than a one-off; "
                         f"fixing the symptom {prior} time(s) has not held.")
    row.updated_at = now
    return row


def _annotate_open(db: Session, check: str, detail: str) -> int:
    """A check that has gone UNKNOWN can no longer SEE its condition.

    It must not resolve — UNKNOWN is not recovery, and auto-closing here
    would claim a recovery nobody witnessed. But leaving the incident
    frozen at evidence the watcher no longer stands behind is its own
    lie: the board would still read "beyond 15m: user 1 54971m" while
    the check now says the channel is unwired. So the record is brought
    up to date and the status is left for a human, which is what the
    REJECT button is for.
    """
    now = utcnow()
    n = 0
    for row in (db.query(Incident)
                .filter(Incident.check_name == check,
                        Incident.status.notin_(("RESOLVED", "REJECTED"))).all()):
        stamp = now.strftime("%Y-%m-%d %H:%M UTC")
        marker = "\n\n[watcher now UNKNOWN"
        if marker not in row.evidence:
            row.evidence = (f"{row.evidence}{marker} @ {stamp}] The check can "
                            f"no longer observe this condition: {detail}. NOT "
                            f"resolved — UNKNOWN is not recovery, and this "
                            f"platform does not close an incident it did not "
                            f"watch recover. A human decides.")[:8000]
            row.updated_at = now
            n += 1
    return n


def _resolve_open(db: Session, check: str) -> int:
    now = utcnow()
    n = 0
    for row in (db.query(Incident)
                .filter(Incident.check_name == check,
                        Incident.status.notin_(("RESOLVED", "REJECTED"))).all()):
        row.status = "RESOLVED"
        row.resolved_at = now
        row.updated_at = now
        n += 1
    return n


def run_checks(db: Session, only: str | None = None) -> dict:
    """Run every watcher, record the board, open/resolve incidents.
    Never raises: a check that fails is RED with its own error, because
    a monitor that dies silently is worse than no monitor."""
    out = {}
    for name, fn in CHECKS.items():
        if only and name != only:
            continue
        t0 = time.perf_counter()
        try:
            status, detail, specs = fn(db)
        except Exception as exc:                 # noqa: BLE001
            status, detail, specs = "RED", f"check raised {type(exc).__name__}: {exc}", []
            log.exception("engineering check %s failed", name)
        ms = int((time.perf_counter() - t0) * 1000)
        row = db.query(EngineeringCheck).filter_by(name=name).first()
        if row is None:
            row = EngineeringCheck(name=name)
            db.add(row)
        row.status, row.detail = status, detail[:2000]
        row.last_run_at, row.duration_ms = utcnow(), ms
        if status in ("RED", "AMBER") and specs:
            for spec in specs:
                _open_or_update(db, name, status, spec)
        elif status == "GREEN":
            _resolve_open(db, name)
        elif status == "UNKNOWN":
            _annotate_open(db, name, detail)
        out[name] = {"status": status, "detail": detail, "ms": ms}
    # "Never raises" has to include the write. A board that dies on its
    # own commit leaves a poisoned session behind, which is how one
    # watcher took the whole sweep down once already.
    try:
        db.commit()
    except Exception:                            # noqa: BLE001
        db.rollback()
        log.exception("engineering board commit failed")
    return out


def board(db: Session) -> dict:
    checks = db.query(EngineeringCheck).order_by(EngineeringCheck.name).all()
    open_rows = (db.query(Incident)
                 .filter(Incident.status.notin_(("RESOLVED", "REJECTED")))
                 .order_by(Incident.detected_at.desc()).all())
    recent = (db.query(Incident)
              .order_by(Incident.updated_at.desc()).limit(25).all())
    never_ran = [c.name for c in checks if c.last_run_at is None]
    return {"rule": "engineering-v1", "checks": checks, "open": open_rows,
            "recent": recent,
            "missing": sorted(set(CHECKS) - {c.name for c in checks}),
            "never_ran": never_ran,
            "note": ("every verdict here is arithmetic over stored rows — no "
                     "AI, no thresholds hidden in prose. A check that has "
                     "never run reads UNKNOWN, never GREEN.")}

"""MT5 CALENDAR ACTUALS -- the released value, taken from the broker's terminal (mt5-calendar-v1).

WHY. The news feed the bot side posts carries forecast and previous and never the released ACTUAL (witnessed
2026-12-02: 202 released events in 14 days, none with an actual). The MetaTrader5 Python package has no
calendar API, MQL5 has. `agents/mt5_reporter/mql5/BBCalendarExport.mq5` (a Service) writes the values to a CSV,
`agents/mt5_reporter/mt5_calendar_push.py` posts it, this module stores and reads it.

LAWS.
- DISPLAY AND EVIDENCE ONLY. Nothing in news_state / news_lens / any gate reads this table (a test pins it).
  Iron Rule 1: no path to an executor, none to a signal.
- APPEND-ONLY, BESIDE THE FEED. The feed's `actual` is never written. A value that changes is a new row.
- ABSENT IS NOT ZERO. An empty cell is None end to end; "0" is a zero MT5 said.
- A CLOCK NEEDS TWO WITNESSES. MQL5 calendar times are TRADE-SERVER time. Witness 1 is the row's own
  TimeGMT-TimeTradeServer at write time; witness 2 is the platform's broker calendar (broker_clock: New York
  + 7h). They must agree at the write instant (to OFFSET_TOL_S: the two clocks are read a few seconds apart) or
  the row has NO UTC time and is never shown or matched. An event on the other side of a clock change from the
  write instant is converted by the CALENDAR at the event's own instant (a scalar would be an hour wrong), which
  is allowed only because the calendar was just confirmed against the terminal at the write instant. A stamp
  within broker_clock.GUARD_S of a clock change is UNDECIDED, not guessed. DST CAVEAT: the calendar rule is this
  platform's reading of THIS broker (New York + 7h); a broker on another rule makes witness 1 and 2 disagree and
  every row UNVERIFIED -- the failure is loud, not silent.
- MATCHING IS CONSERVATIVE. An MT5 value is attached to a feed event only when currency is equal, the UTC
  times are within MATCH_WINDOW_S, the names agree (equal after normalising, or >= 0.9 similar with the same
  qualifiers m/m, y/y, q/q, core, flash, ... and the same numbers) and exactly ONE feed event and ONE MT5 value
  pair off. Otherwise the MT5 value stays under its OWN name in `mt5_events`.
- FRESHNESS. Every value carries source, its event time, received_at and age; the block says when the last push
  arrived and whether that is FRESH / STALE / NEVER.
"""
from __future__ import annotations

import difflib
import math
import re
from datetime import datetime, timedelta, timezone

RULE = "mt5-calendar-v1"
ENDPOINT = "/api/v1/calendar/mt5-actuals"
SOURCE = "mt5"
OFFSET_TOL_S = 900                  # the two clocks are read seconds apart; real offsets are multiples of 15 min
MATCH_WINDOW_S = 300
MAX_AGE_MIN = 30                    # the tool pushes every few minutes; older than this is STALE
MAX_FILE_AGE_S = 24 * 3600          # a file older than this is refused whole
MAX_ROWS = 5000
UTC = timezone.utc
IMPACT = {"NONE": "", "LOW": "low", "MODERATE": "medium", "HIGH": "high"}
_NUM_FIELDS = ("actual", "forecast", "previous", "revised_previous")
NOTE = ("MT5's own economic-calendar values (source mt5), stored beside the news feed and never in place of "
        "it. null = MT5 had no value (not released / not received), never zero. Times are converted from "
        "the trade-server stamp and checked against the platform's broker calendar; a row whose clock "
        "cannot be verified is not shown. Display only; gates nothing.")


def _int(v, lo, hi):
    try:
        n = int(str(v).strip())
    except (TypeError, ValueError):
        return None
    return n if lo <= n <= hi else None


def _num(v):
    """('', ok) -> None; a finite number as MT5 wrote it -> that string; anything else -> reject."""
    s = "" if v is None else str(v).strip()
    if s == "":
        return None, True
    try:
        f = float(s)
    except ValueError:
        return None, False
    if not math.isfinite(f) or len(s) > 32:
        return None, False
    return s, True


def parse_row(raw: dict):
    """One CSV row -> (clean dict, None) or (None, reason). Nothing is repaired or defaulted."""
    if not isinstance(raw, dict):
        return None, "not an object"
    vid = str(raw.get("value_id", "")).strip()
    if not re.fullmatch(r"\d{1,20}", vid):
        return None, "value_id %r is not a number" % vid[:24]
    tag = "value_id %s: " % vid
    server = _int(raw.get("time_server"), 946684800, 4102444800)          # 2000..2100
    if server is None:
        return None, tag + "time_server is not a plausible Unix time"
    off = _int(raw.get("gmt_offset_s"), -14 * 3600, 14 * 3600)
    if off is None:
        return None, tag + "gmt_offset_s missing or outside +-14h"
    wgmt = _int(raw.get("written_gmt"), 946684800, 4102444800)
    if wgmt is None:
        return None, tag + "written_gmt missing or implausible"
    cur = str(raw.get("currency", "")).strip().upper()
    title = str(raw.get("event", "")).strip()
    if not cur or len(cur) > 8:
        return None, tag + "currency missing"
    if not title:
        return None, tag + "event name missing"
    out = {"value_id": vid, "event_id": str(raw.get("event_id", "")).strip()[:24], "server_epoch": server,
           "gmt_offset_s": off, "written_gmt": wgmt, "country": str(raw.get("country", "")).strip().upper()[:8],
           "currency": cur, "title": title[:255], "unit": str(raw.get("unit", "")).strip()[:16],
           "multiplier": str(raw.get("multiplier", "")).strip()[:8]}
    imp = str(raw.get("importance", "")).strip().upper()
    out["importance"] = imp[:12]
    out["impact"] = IMPACT.get(imp, "")
    for f in _NUM_FIELDS:
        val, ok = _num(raw.get(f))
        if not ok:
            return None, tag + "%s is not a number: %r" % (f, str(raw.get(f))[:20])
        out[f] = val
    return out, None


def clock_for(server_epoch: int, gmt_offset_s: int, written_gmt: int):
    """(time_utc | None, status, note). Two witnesses, see the module docstring."""
    from app.services import broker_clock as bc

    written = datetime.fromtimestamp(int(written_gmt), tz=UTC)
    if bc.season(written) is None:
        return None, "UNVERIFIED", "written inside a broker clock-change window: the witnesses cannot be compared"
    reported = -int(gmt_offset_s)                           # server minus UTC, from the terminal itself
    cal = bc.offset_s(written)                              # server minus UTC, from the broker calendar
    if abs(reported - cal) > OFFSET_TOL_S:
        return None, "UNVERIFIED", ("the terminal's own offset (%+.1fh) and the broker calendar (%+.1fh) disagree "
                                    "at the write instant" % (reported / 3600, cal / 3600))
    utc = datetime.fromtimestamp(bc.wall_to_utc(server_epoch), tz=UTC)
    if bc.season(utc) is None:
        return None, "UNVERIFIED", "stamp inside a broker clock-change window: the hour is undecided"
    if bc.offset_s(utc) == bc.offset_s(written):
        return utc, "AGREE", "terminal offset and broker calendar agree at the write instant and at the event"
    return utc, "CONVERTED_BY_CALENDAR", ("a broker clock change lies between the write instant and the event: "
                                         "converted by the calendar at the event's own instant, not by the "
                                         "write-time offset")


# ── matching ───────────────────────────────────────────────────────────

_QUAL = {"mom", "yoy", "qoq", "core", "flash", "prelim", "final", "advance", "revised"}
_SYN = (("m/m", " mom "), ("y/y", " yoy "), ("q/q", " qoq "), ("preliminary", " prelim "))


def norm_title(title: str) -> list[str]:
    s = " " + (title or "").lower() + " "
    for a, b in _SYN:
        s = s.replace(a, b)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return [t for t in s.split() if t]


def _name_agrees(a: str, b: str) -> bool:
    ta, tb = norm_title(a), norm_title(b)
    if not ta or not tb:
        return False
    if ta == tb:
        return True
    if {t for t in ta if t in _QUAL} != {t for t in tb if t in _QUAL}:
        return False
    if {t for t in ta if any(c.isdigit() for c in t)} != {t for t in tb if any(c.isdigit() for c in t)}:
        return False
    return difflib.SequenceMatcher(None, " ".join(ta), " ".join(tb)).ratio() >= 0.9


def match_event(row: dict, events):
    """The ONE feed event this MT5 value belongs to, or None. Not certain = None."""
    t = row.get("time_utc")
    if t is None:
        return None
    hits = []
    for e in events:
        if (e.currency or "").upper() != (row.get("currency") or "").upper():
            continue
        et = e.event_time if e.event_time.tzinfo else e.event_time.replace(tzinfo=UTC)
        if abs((et - t).total_seconds()) > MATCH_WINDOW_S:
            continue
        if _name_agrees(row["title"], e.title):
            hits.append(e)
    return hits[0] if len(hits) == 1 else None


# ── ingest ─────────────────────────────────────────────────────────────

_CONTENT = ("server_epoch", "event_id", "title", "currency", "importance", "unit", "multiplier") + _NUM_FIELDS


def ingest(db, user_id, payload: dict, now: datetime | None = None) -> dict:
    """Store what changed; say what was stored. Never raises on a bad row."""
    from app.models.platform import Mt5CalendarValue, WebhookLog

    now = now or datetime.now(UTC)
    raws = payload.get("rows") or []
    out = {"ok": True, "rule": RULE, "received": len(raws), "stored": 0, "unchanged": 0, "rejected": 0,
           "rejected_reasons": [], "unverified_clock": 0, "with_actual": 0, "stale_file": False,
           "file_age_s": None, "received_at": now.isoformat()}
    clean = []
    for raw in raws:
        row, why = parse_row(raw)
        if row is None:
            out["rejected"] += 1
            if len(out["rejected_reasons"]) < 10:
                out["rejected_reasons"].append(why)
        else:
            clean.append(row)
    if clean:
        newest = max(r["written_gmt"] for r in clean)
        age = int(now.timestamp()) - newest
        out["file_age_s"] = age
        if age > MAX_FILE_AGE_S or age < -600:
            out["stale_file"] = True
            out["note"] = "file written %ds before receipt: refused whole, nothing stored" % age
            return out
    tool = str(payload.get("tool_version", ""))[:16]
    latest: dict[str, Mt5CalendarValue] = {}
    for row in clean:
        vid = row["value_id"]
        if vid not in latest:
            latest[vid] = (db.query(Mt5CalendarValue).filter(Mt5CalendarValue.value_id == vid)
                           .order_by(Mt5CalendarValue.id.desc()).first())
        utc, status, note = clock_for(row["server_epoch"], row["gmt_offset_s"], row["written_gmt"])
        if status == "UNVERIFIED":
            out["unverified_clock"] += 1
        if row["actual"] is not None:
            out["with_actual"] += 1
        prev = latest[vid]
        if prev is not None and all(getattr(prev, k) == row[k] for k in _CONTENT) \
                and (prev.time_utc is None) == (utc is None):
            out["unchanged"] += 1
            continue
        obj = Mt5CalendarValue(
            source=SOURCE, value_id=vid, event_id=row["event_id"], server_epoch=row["server_epoch"],
            gmt_offset_s=row["gmt_offset_s"], written_gmt=row["written_gmt"], time_utc=utc, clock_status=status,
            clock_note=note[:160], country=row["country"], currency=row["currency"], title=row["title"],
            importance=row["importance"], unit=row["unit"], multiplier=row["multiplier"],
            actual=row["actual"], forecast=row["forecast"], previous=row["previous"],
            revised_previous=row["revised_previous"], received_at=now, user_id=user_id, tool_version=tool)
        db.add(obj)
        db.flush()
        latest[vid] = obj
        out["stored"] += 1
    db.add(WebhookLog(source="mt5_calendar", endpoint=ENDPOINT,
                      payload={"rule": RULE, "received": out["received"], "stored": out["stored"],
                               "unchanged": out["unchanged"], "rejected": out["rejected"],
                               "unverified_clock": out["unverified_clock"], "file_age_s": out["file_age_s"],
                               "tool_version": tool}))
    db.commit()
    return out


# ── read path ──────────────────────────────────────────────────────────

def _aware(d):
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def _shape(r, now: datetime) -> dict:
    t = _aware(r.time_utc)
    rec = _aware(r.received_at)
    return {"source": SOURCE, "mt5_value_id": r.value_id, "mt5_event_id": r.event_id, "title": r.title,
            "mt5_event_name": r.title, "currency": r.currency, "importance": r.importance,
            "impact": IMPACT.get(r.importance, ""), "unit": r.unit, "multiplier": r.multiplier,
            "event_time": t.isoformat(), "epoch": int(t.timestamp()),
            "actual": r.actual, "forecast": r.forecast, "previous": r.previous,
            "revised_previous": r.revised_previous,
            "actual_state": "RECEIVED" if r.actual is not None else "NOT_RECEIVED",
            "server_epoch": r.server_epoch, "gmt_offset_s": r.gmt_offset_s, "clock_status": r.clock_status,
            "received_at": rec.isoformat(), "age_s": max(0, int((now - rec).total_seconds()))}


def overlay(db, now: datetime, events, start: datetime, end: datetime, impact: str = "") -> dict:
    """{'by_event': {event.id: shaped}, 'own': [shaped...], 'block': {...}}. Never raises."""
    from app.models.platform import Mt5CalendarValue, WebhookLog

    block = {"rule": RULE, "source": SOURCE, "state": "UNKNOWN", "last_push_at": None, "last_push_age_min": None,
             "max_age_min": MAX_AGE_MIN, "values_in_window": 0, "matched": 0, "unmatched": 0,
             "unverified_clock_in_last_push": 0, "note": NOTE, "fault": ""}
    out = {"by_event": {}, "own": [], "block": block}
    try:
        last = (db.query(WebhookLog).filter(WebhookLog.endpoint == ENDPOINT)
                .order_by(WebhookLog.id.desc()).first())
        if last is None:
            block["state"] = "NEVER"
            return out
        la = _aware(last.created_at)
        age = round((now - la).total_seconds() / 60)
        block.update(state="FRESH" if age <= MAX_AGE_MIN else "STALE", last_push_at=la.isoformat(),
                     last_push_age_min=age)
        if isinstance(last.payload, dict):
            block["unverified_clock_in_last_push"] = int(last.payload.get("unverified_clock") or 0)
        pad = timedelta(seconds=MATCH_WINDOW_S)
        rows = (db.query(Mt5CalendarValue)
                .filter(Mt5CalendarValue.time_utc >= start - pad, Mt5CalendarValue.time_utc <= end + pad)
                .order_by(Mt5CalendarValue.id.desc()).all())
        cur, seen = [], set()
        for r in rows:                                       # newest row of each value_id is the reading
            if r.value_id in seen:
                continue
            seen.add(r.value_id)
            if r.clock_status != "UNVERIFIED" and r.time_utc is not None:
                cur.append(r)
        block["values_in_window"] = len(cur)
        pairs: dict[int, list] = {}
        for r in cur:
            e = match_event({"title": r.title, "currency": r.currency, "time_utc": _aware(r.time_utc)}, events)
            if e is not None:
                pairs.setdefault(e.id, []).append(r)
        matched_ids = set()
        for eid, rs in pairs.items():
            if len(rs) == 1:                                 # one feed event, one MT5 value, or nothing
                out["by_event"][eid] = _shape(rs[0], now)
                matched_ids.add(rs[0].value_id)
        want = (impact or "").strip().lower()
        for r in sorted(cur, key=lambda x: x.time_utc):
            if r.value_id in matched_ids:
                continue
            s = _shape(r, now)
            if want and s["impact"] != want:
                continue
            out["own"].append(s)
        out["own"] = out["own"][:300]
        block["matched"], block["unmatched"] = len(out["by_event"]), len(out["own"])
    except Exception as exc:                                 # noqa: BLE001 -- display only, never breaks the feed
        block["state"], block["fault"] = "UNKNOWN", type(exc).__name__
        out["by_event"], out["own"] = {}, []
    return out

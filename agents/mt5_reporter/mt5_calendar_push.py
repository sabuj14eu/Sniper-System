#!/usr/bin/env python3
"""mt5_calendar_push.py -- send the MT5 economic-calendar CSV to the platform. Read-only on MT5: it never
touches the terminal at all.

WHY. The news feed the platform has carries forecast and previous and never the released ACTUAL. The MetaTrader5
Python package has no calendar API; MQL5 has. The MQL5 Service `mql5/BBCalendarExport.mq5` writes the values
[now-3d, now+7d] to a CSV in the terminal's COMMON files folder every few minutes; this file reads that CSV and
POSTs it to `POST /api/v1/calendar/mt5-actuals` with the reporter's own key (write scope). No secret lives in
MQL5 and MQL5 makes no web request.

A PUSH IS NOT DELIVERED UNTIL THE RECEIVER SAYS WHAT IT STORED. The last lines printed are the platform's own
counts (stored / unchanged / rejected / unverified clock). If the platform does not answer with `ok` and a
`stored` count the tool says NOT STORED and exits 2.

ABSENT IS NOT ZERO. An empty actual / forecast / previous / revised_previous cell is sent as "" and stays absent
on the platform; "0" is a zero MT5 said. Nothing here fills, rounds or defaults a value.

A CLOCK NEEDS TWO WITNESSES. The CSV carries MT5's raw trade-server stamp and TimeGMT-TimeTradeServer captured
when the file was written. This tool converts NOTHING: the platform checks that offset against its broker
calendar and refuses to show a row whose clock it cannot verify. A file older than --max-age-min is NOT sent
(a dead MQL5 service must not look like a live feed).

    python mt5_calendar_push.py --service BrotherBotReporter --dry-run
    python mt5_calendar_push.py --service BrotherBotReporter
    python mt5_calendar_push.py --service BrotherBotReporter --loop 300

Settings: BB_PLATFORM_URL, BB_API_KEY (as the reporter), BB_CALENDAR_CSV (path; default: the terminal Common
Files folder of THIS Windows user, %APPDATA%\\MetaQuotes\\Terminal\\Common\\Files\\bb_calendar.csv).
--service NAME takes the BB_* settings of that NSSM service from the registry (names printed, never values).

Exit code 0: stored by the platform. 2: anything else (file missing / stale / unreadable, nothing sent, refused).
Dry run: parses and prints counts, sends nothing, exit 0 when the file is usable.
"""
from __future__ import annotations

import argparse
import csv
import io
import os
import sys
import time

TOOL = "mt5_calendar_push"
VERSION = "1.0.0"
PATH = "/api/v1/calendar/mt5-actuals"
DEFAULT_NAME = "bb_calendar.csv"
CHUNK = 1000                           # rows per POST (the receiver takes up to 5000)
MAX_AGE_MIN = 30
TIMEOUT = 60
COLUMNS = ("value_id", "event_id", "time_server", "written_server", "written_gmt", "gmt_offset_s", "country",
           "currency", "event", "importance", "unit", "multiplier", "actual", "forecast", "previous",
           "revised_previous")


# -- pure parsing (unit-tested) --------------------------------------------

def decode_csv_bytes(raw: bytes) -> str:
    """MQL5 FILE_UNICODE writes UTF-16LE with a BOM; accept UTF-8 (with or without BOM) too."""
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def parse_csv(text: str):
    """(rows, problems). Every row is the dict of COLUMNS as STRINGS, empty cells kept as "" (absent, never 0).
    A file whose header lacks a column is refused whole: a missing column must not be read as absent values."""
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")))
    try:
        header = [h.strip() for h in next(reader)]
    except StopIteration:
        return [], ["the file is empty"]
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        return [], ["header lacks column(s): " + ", ".join(missing)]
    rows, problems = [], []
    for n, cells in enumerate(reader, start=2):
        if not cells or all(not c.strip() for c in cells):
            continue
        if len(cells) != len(header):
            problems.append("line %d: %d cells, header has %d (row skipped)" % (n, len(cells), len(header)))
            continue
        rec = dict(zip(header, cells))
        rows.append({c: rec[c].strip() for c in COLUMNS})
    return rows, problems


def file_written_gmt(rows) -> int | None:
    """The newest written_gmt of the file (every row of one write carries the same stamp)."""
    vals = []
    for r in rows:
        try:
            vals.append(int(r["written_gmt"]))
        except (KeyError, ValueError):
            pass
    return max(vals) if vals else None


def file_age_s(rows, now: float) -> int | None:
    w = file_written_gmt(rows)
    return None if w is None else int(now) - w


def summarise(rows) -> dict:
    """What THIS side holds, counted: to be compared with what the receiver says it stored."""
    return {"rows": len(rows), "with_actual": sum(1 for r in rows if r["actual"] != ""),
            "without_actual": sum(1 for r in rows if r["actual"] == "")}


def chunks(rows, size: int = CHUNK):
    for i in range(0, len(rows), size):
        yield rows[i:i + size]


def merge_replies(replies) -> dict:
    """Add the receiver's counts of several chunks. A chunk that did not say `ok` makes the whole push NOT STORED."""
    tot = {"received": 0, "stored": 0, "unchanged": 0, "rejected": 0, "unverified_clock": 0, "with_actual": 0}
    reasons, ok, stale = [], bool(replies), False
    for r in replies:
        if not isinstance(r, dict) or not r.get("ok") or not isinstance(r.get("stored"), int):
            ok = False
            continue
        for k in tot:
            tot[k] += int(r.get(k) or 0)
        reasons += list(r.get("rejected_reasons") or [])
        stale = stale or bool(r.get("stale_file"))
    return {"ok": ok, "stale_file": stale, "rejected_reasons": reasons[:10], **tot}


def default_csv_path(env=None) -> str:
    env = os.environ if env is None else env
    if env.get("BB_CALENDAR_CSV"):
        return env["BB_CALENDAR_CSV"]
    appdata = env.get("APPDATA", "")
    return os.path.join(appdata, "MetaQuotes", "Terminal", "Common", "Files", DEFAULT_NAME)


# -- configuration (same style as mt5_compare.py) ---------------------------

def service_environment(service: str, winreg_mod=None) -> dict:
    """The BB_* settings NSSM holds for a service. A read; values are returned and never printed."""
    if winreg_mod is None:
        import winreg as winreg_mod                      # Windows only
    key_path = "SYSTEM\\CurrentControlSet\\Services\\" + service + "\\Parameters"
    found = {}
    with winreg_mod.OpenKey(winreg_mod.HKEY_LOCAL_MACHINE, key_path) as key:
        for value_name in ("AppEnvironment", "AppEnvironmentExtra"):
            try:
                raw, _kind = winreg_mod.QueryValueEx(key, value_name)
            except OSError:
                continue
            lines = raw if isinstance(raw, (list, tuple)) else str(raw).split("\0")
            for line in lines:
                name, eq, value = str(line).partition("=")
                if eq and name.strip().startswith("BB_"):
                    found[name.strip()] = value
    return found


def read_file(path: str, tries: int = 3) -> bytes:
    """The MQL5 side moves a finished temp file over the old one; on Windows a read can still meet a sharing
    error for an instant, so try a few times before giving up."""
    last = None
    for _ in range(tries):
        try:
            with open(path, "rb") as fh:
                return fh.read()
        except OSError as exc:
            last = exc
            time.sleep(0.5)
    raise last


def post_chunk(http, url: str, rows, version: str = VERSION):
    resp = http.post(url, json={"tool": TOOL, "tool_version": version, "rows": rows}, timeout=TIMEOUT)
    if resp.status_code in (401, 403):
        raise RuntimeError("the platform refused the key (HTTP %s): this route needs a key with write scope"
                           % resp.status_code)
    if resp.status_code == 404:
        raise RuntimeError("this platform build has no calendar route (HTTP 404)")
    if resp.status_code != 200:
        raise RuntimeError("the platform answered HTTP %s" % resp.status_code)
    return resp.json()


def run_once(path: str, base_url: str, http, dry_run: bool, max_age_min: int, now: float | None = None,
             out=print) -> int:
    now = time.time() if now is None else now
    out("mt5_calendar_push %s | file %s" % (VERSION, path))
    try:
        raw = read_file(path)
    except OSError as exc:
        out("NOT SENT: the CSV cannot be read (%s). Is the BBCalendarExport service running as the SAME Windows "
            "user as this tool?" % type(exc).__name__)
        return 2
    rows, problems = parse_csv(decode_csv_bytes(raw))
    for p in problems[:10]:
        out("problem: " + p)
    if not rows:
        out("NOT SENT: no usable rows in the file")
        return 2
    s = summarise(rows)
    age = file_age_s(rows, now)
    out("file holds %d value(s): %d with an actual, %d without (absent = not released / not received, never 0)"
        % (s["rows"], s["with_actual"], s["without_actual"]))
    if age is None:
        out("NOT SENT: the file carries no written_gmt stamp, so its age is NOT KNOWN")
        return 2
    out("file written %d s ago (limit %d min)" % (age, max_age_min))
    if age > max_age_min * 60 or age < -600:
        out("NOT SENT: the file is %s: a stopped MQL5 service must not look like a live feed"
            % ("too old" if age > 0 else "stamped in the future (box clock?)"))
        return 2
    if dry_run:
        out("DRY RUN: nothing sent. Would POST %d row(s) in %d request(s) to %s"
            % (len(rows), (len(rows) + CHUNK - 1) // CHUNK, base_url + PATH))
        return 0
    replies = []
    try:
        for part in chunks(rows):
            replies.append(post_chunk(http, base_url + PATH, part))
    except Exception as exc:                             # noqa: BLE001
        out("NOT STORED: %s: %s" % (type(exc).__name__, exc))
        return 2
    m = merge_replies(replies)
    if not m["ok"]:
        out("NOT STORED: the platform answered but did not report a stored count for every request")
        return 2
    out("platform says: received %(received)d, STORED %(stored)d, unchanged %(unchanged)d, rejected %(rejected)d, "
        "unverified clock %(unverified_clock)d, with actual %(with_actual)d" % m)
    for reason in m["rejected_reasons"]:
        out("  rejected: " + reason)
    if m["stale_file"]:
        out("NOT STORED: the platform refused the file as too old")
        return 2
    if m["received"] != s["rows"]:
        out("COUNT MISMATCH: sent %d row(s), the platform received %d" % (s["rows"], m["received"]))
        return 2
    if m["unverified_clock"]:
        out("NOTE: %d row(s) have a clock the platform could not verify against its broker calendar; it will not "
            "show them" % m["unverified_clock"])
    return 0


def main(argv=None, http=None) -> int:
    ap = argparse.ArgumentParser(description="Send the MT5 calendar CSV to the platform.")
    ap.add_argument("--service", default="", help="NSSM service whose BB_* settings to use")
    ap.add_argument("--file", default="", help="CSV path (default BB_CALENDAR_CSV or the Common Files folder)")
    ap.add_argument("--dry-run", action="store_true", help="parse and count; send nothing")
    ap.add_argument("--max-age-min", type=int, default=MAX_AGE_MIN)
    ap.add_argument("--loop", type=int, default=0, help="repeat every N seconds (0 = once)")
    args = ap.parse_args(argv)
    if args.service:
        try:
            env = service_environment(args.service)
        except Exception as exc:                         # noqa: BLE001
            print("the settings of service %s could not be read (%s: %s)" % (args.service, type(exc).__name__, exc))
            return 2
        os.environ.update(env)
        print("settings taken from service %s (names only): %s" % (args.service, ", ".join(sorted(env)) or "NONE FOUND"))
    base = os.environ.get("BB_PLATFORM_URL", "http://127.0.0.1:8000").rstrip("/")
    key = os.environ.get("BB_API_KEY", "")
    if not key and not args.dry_run:
        print("BB_API_KEY is not set in this process (use --service NAME, or set it)")
        return 2
    if http is None and not args.dry_run:
        import requests
        http = requests.Session()
        http.headers["Authorization"] = "Bearer " + key
    path = args.file or default_csv_path()
    while True:
        code = run_once(path, base, http, args.dry_run, args.max_age_min)
        if not args.loop:
            return code
        time.sleep(args.loop)


if __name__ == "__main__":
    sys.exit(main())

"""MT5 <-> platform candle comparison. READ-ONLY on both sides: it changes no bar
anywhere. With --report (and only then) it also sends ONE POST of its own counts.

WHY THIS EXISTS. The November audit's acceptance criterion 1 -- "platform
candles = broker candles" -- stood at NOT VERIFIED, because every check so
far compared the platform's data with itself, and INTERNAL CONSISTENCY IS
NOT CORRECTNESS (CLAUDE.md): a uniformly wrong series passes every
self-consistency test. This file is the outside witness: it reads the bars
the MT5 terminal itself holds and the bars the platform stored, and
compares them one by one.

WHERE IT RUNS. On the Windows VPS, in the SAME FOLDER as mt5_reporter.py,
which it imports. So it uses the reporter's own configuration (BB_* names),
its own key, its own MT5 path and -- above all -- its own per-bar time
conversion (server_epoch_to_utc) and its own closed-bar rule
(bar_is_closed). Nothing of that is re-implemented here: a second copy of
a wrong conversion would agree with the first and hide the fault. Because
"same conversion on both sides" can still be uniformly wrong, a separate
CLOCK WITNESS block compares the newest closed 1m bar with THIS MACHINE'S
OWN UTC CLOCK and with the terminal's live tick.

    python mt5_compare.py --service BrotherBotReporter
    python mt5_compare.py --service BrotherBotReporter --symbols BTCUSD,EURUSD,XAUUSD --tfs 1m,1h
    python mt5_compare.py --service BrotherBotReporter --from 2026-10-26 --to 2026-10-30 --tfs 15m,1h
    python mt5_compare.py --service BrotherBotReporter --no-named-windows --past-days 7 --report

PAST WINDOWS. --from / --to (UTC dates, both inclusive) judge one window of
history instead of the newest bars. A default run also judges two NAMED
windows after the newest bars (NAMED_WINDOWS below): a week in which the
US and the European clock calendars disagree, and an ordinary winter week.
History converted under an earlier clock rule sits one hour late there,
possibly BESIDE correct rows. For the metals symbol of each window the
BROKER'S OWN DAILY BREAK is printed as MT5 shows it -- the server-time
hours that hold no 1h bar on each weekday: the direct witness of which
daylight-saving rule the server follows, read from the terminal alone.

--past-days N adds ONE rolling window after the newest bars: the N whole
UTC days before today, on the same symbols and timeframes. It is what a
standing daily run uses, where a fixed --from/--to would go stale.

--report (1.1.0). Without it this file sends nothing but GET, as before.
With it, after the run, it sends ONE POST to /api/v1/heartbeat/compare-report
holding ONLY THE SUMMARY: this file's version and sha256, the reporter's
version and sha256, the MT5 login, the window labels, the symbols and
timeframes asked for, the counts printed under == SUMMARY ==, the clock
status, the overall verdict and its sentence, the exit code, and when the
run started and finished (UTC, this machine's clock). No bar, no price, no
offender row. The platform's Engineering check `mt5_outside_witness` reads
the newest report; the offending bars stay in this tool's own output. The
POST needs a key with write scope (the reporter's has it); the platform's
answer is printed (STORED as #n, or NOT STORED and why) and never changes
the verdict or the exit code.

--service NAME reads the BB_* settings of that NSSM service from the
registry INTO THIS PROCESS ONLY and prints their NAMES, never a value.
Without it the settings must already be in the environment.

EVERY MT5 CALL THIS FILE MAKES (all of them reads):
  initialize(path=BB_MT5_PATH)  attach to the terminal, as the reporter does:
                                no login, no password, no server argument
  terminal_info()               path / connected, to say which terminal answered
  account_info()                login, server, trade mode -- to say which account
  symbol_info(sym)              point, digits, and whether it is in Market Watch
  symbol_info_tick(sym)         the clock witness only (also inside the
                                reporter's own detect_broker_offset)
  copy_rates_from_pos(...)      the newest bars
  copy_rates_from(...)          the --deep window, further back
  copy_rates_range(...)         a --from/--to window or a named window
  last_error()                  to print why a read returned nothing
  shutdown()                    closes THIS process's connection only
It never selects or hides a symbol (a symbol that is not in Market Watch is
listed NOT COMPARED), never touches an order, a position or a setting.
A history read may make the terminal fetch bars it had not cached yet;
that is the terminal filling its own cache, and the only side effect.

RUNNING IT WHILE THE REPORTER RUNS. Each Python process that calls
initialize() gets its own connection to the terminal, and shutdown() closes
only the caller's; on this system an executor and a reporter already share
each terminal that way. What WOULD disturb the others is not done here:
no login/server argument (that switches the account for every client), no
symbol selection (Market Watch is shared), and no attach when the terminal
is not running or runs under another Windows account (initialize() would
START one) -- that case stops with NOT COMPARABLE unless --allow-launch.
The terminal answers its clients in turn, so a reporter call may wait a
moment behind a history read. NOT VERIFIED WHERE THIS WAS WRITTEN: there
is no MetaTrader5 on Linux; the first run on the box is its test.

EVERY PLATFORM CALL: GET /api/v1/market/candles (symbol, tf, n, and for
an older window `before`), and with --report the ONE POST above. Nothing else. The route serves the newest n <= 1000
closed bars; `before` exists only on platform builds that carry it, and
the reply must SAY it was applied. Where it is not, a window older than
the newest 1000 bars is NOT COMPARED, and the line says what is needed. The key travels in the reporter's own session
header and is never printed.

THE RULES, STATED, NOT HIDDEN:
  closed ........ a bar is compared only if the reporter's bar_is_closed says
                  so; the forming bar never is.
  settling ...... a bar whose end is younger than SETTLE_S on this machine's
                  clock is not compared yet: the reporter pushes once a cycle
                  and it may simply not have been sent. Counted, and printed.
  prices ........ open, high, low and close must be equal to within HALF A
                  POINT of the symbol (symbol_info.point) -- floating
                  representation, nothing looser. --tolerance-points exists
                  for diagnosis; its use is printed in the verdict and the
                  exit code is then never 0.
  volume ........ tick volume is compared and REPORTED only.
  MISSING ....... MT5 has the bar, the platform does not.
  EXTRA ......... the platform has a bar inside the compared range that MT5
                  does not have (a phantom).
  DIFFERENT ..... both have it, a price differs by more than the tolerance.
  SHIFTED ....... a platform row that is not right in its own place holds
                  exactly the values of the MT5 bar a whole number of hours
                  (1 to 12) away -- the signature of a wrong time conversion.
                  A row that equals MT5's own bar at its own time is right in
                  its place wherever it lies, margin included (1.1.1).
                  Believed only when at least SHIFT_MIN_ROWS rows show the
                  same shift. Each is told apart: an EXTRA ROW (MT5 has no
                  bar at that time -- a parallel wrong series beside the
                  right one) or IN PLACE of MT5's own bar (overwritten).
                  An EXTRA row that is no such copy is said to be none.
  NOT COMPARED .. anything that could not be read, with the reason. It is
                  never a match.
OVERALL: MATCH / DIFFERENCES FOUND / NOT COMPARABLE. MATCH needs every pair
compared and identical AND the clock witness agreeing. Exit code 0 only for
MATCH at the half-point rule; 1 differences; 2 not comparable; 3 identical
only at a loosened tolerance.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import math
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

COMPARE_VERSION = "1.1.3"
SCRIPT_PATH = os.path.abspath(__file__)
SEP = " " + chr(183) + " "
DEFAULT_TFS = ("1m", "15m", "1h", "4h", "1d")
HALF_POINT = 0.5               # the acceptance tolerance, in points
SETTLE_S = 300                 # a bar younger than this may not have been pushed yet
SHIFT_HOURS = tuple(range(1, 13))
SHIFT_MIN_ROWS = 3             # rows that must show one shift before it is believed
PLATFORM_MAX_N = 1000          # api_v1.MAX_CANDLES: the read route serves no more
PLATFORM_MARGIN = 150          # extra platform rows read around the MT5 window
LIVE_BAR_MAX_AGE_S = 900       # newest closed 1m bar of a LIVE market is younger than this
GET_TIMEOUT = 120
REPORT_PATH = "/api/v1/heartbeat/compare-report"
REPORT_TIMEOUT = 60
MAX_PAGES = 20                 # platform pages read for one past window
RANGE_MARGIN_S = 13 * 3600     # read this much around a window: server time is not UTC,
                               # and a shifted copy lies up to 12 h outside it
# (label, first UTC date, last UTC date, platform symbols, timeframes).
# Judged after the newest bars in a default run. Why these: the platform
# held bars INSIDE the New York 17:00-18:00 break in the weeks the US and
# European calendars disagree, and on US100 / US30 through two winters.
NAMED_WINDOWS = (
    ("DST-mismatch week 2026-10-26..2026-10-30", "2026-10-26", "2026-10-30",
     ("GOLD", "SILVER", "US100"), ("15m", "1h")),
    ("winter week 2026-01-12..2026-01-16", "2026-01-12", "2026-01-16",
     ("US100", "GOLD"), ("1h",)),
)
METALS = ("GOLD", "SILVER")
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
U = timezone.utc

# The platform's ingest folds broker names onto canonical ones
# (app/routers/webhooks.py SYMBOL_ALIASES / canonical_symbol); the read
# route does not, and the reporter holds no map at all -- it sends the
# broker's name. So the map is copied here and a platform test keeps the
# two equal. The response's own `symbol` is printed beside it.
SYMBOL_ALIASES = {
    "XAUUSD": "GOLD", "XAGUSD": "SILVER", "NAS100": "US100", "USTEC": "US100",
    "US30CASH": "US30", "WTICOUSD": "OIL", "XTIUSD": "OIL", "USOIL": "OIL",
    "BTCUSD": "BTC", "ETHUSD": "ETH", "DX": "DXY",
    "DX1!": "DXY", "USDX": "DXY", "DXY.I": "DXY",
    "TNX": "US10Y", "US10YR": "US10Y", "US10": "US10Y",
    "USB10YUSD": "US10Y", "US10Y.I": "US10Y",
    "UST10YR": "UST10Y", "USTNOTE10Y": "UST10Y",       # 1.1.3: the T-note PRICE keeps its own name (platform 5.281)
    "UST30Y": "US30Y", "UST30YR": "US30Y", "USTBOND30Y": "US30Y",
    "VIX1!": "VIX", "VX1!": "VIX", "VIX.I": "VIX",
    "DE40": "GER40", "BNBUSD": "BNB", "DOTUSD": "DOT",
    "WTI": "OIL", "CL1!": "OIL", "USOIL.I": "OIL",
    "RIPPLE": "XRP", "XRPUSD": "XRP", "RIPPLEUSD": "XRP",
    "LITECOIN": "LTC", "LTCUSD": "LTC", "LITECOINUSD": "LTC",
    "SOLANA": "SOL", "SOLUSD": "SOL", "SOLANAUSD": "SOL",
    "CARDANO": "ADA", "ADAUSD": "ADA", "CARDANOUSD": "ADA",
    "CHAINLINK": "LINK", "LINKUSD": "LINK", "CHAINLINKUSD": "LINK",
    "ETHEREUM": "ETH", "BITCOIN": "BTC",
    "NVDA.NAS-24": "NVDA", "NVDA.NAS": "NVDA", "NVDAUSD": "NVDA",
    "AAPL.NAS-24": "AAPL", "ANT.NAS-24": "ANT",
}
_FUTURES_SUFFIX = re.compile(r"_([FGHJKMNQUVXZ])(\d{1,2})$")


def canonical_symbol(symbol: str) -> str:
    s = symbol.upper().split(":")[-1]
    if s in SYMBOL_ALIASES:
        return SYMBOL_ALIASES[s]
    base = _FUTURES_SUFFIX.sub("", s)
    return SYMBOL_ALIASES.get(base, base)


_PRINTED: list = []
# What a run knows about itself, for --report. Filled as the run goes, so a
# run that stops early still says how far it got. Counts and labels only.
_SUMMARY: dict = {}
_REP: list = []                # the reporter module, once it has loaded


def out(text: str = "") -> None:
    _PRINTED.append(text)
    print(text, flush=True)


def self_sha256(path: str = "") -> str:
    try:
        with open(path or SCRIPT_PATH, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return "UNREADABLE"


def iso(epoch) -> str:
    return datetime.fromtimestamp(int(epoch), tz=U).strftime("%Y-%m-%d %H:%M:%S")


def _now() -> float:
    return time.time()


# -- configuration ---------------------------------------------------------

def service_environment(service: str, winreg_mod=None) -> dict:
    """The BB_* settings NSSM holds for a service (AppEnvironmentExtra, and
    AppEnvironment if used), read from the registry. A read; values are
    returned to the caller and never printed."""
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


def load_reporter(path: str = ""):
    """Import mt5_reporter.py from this file's own folder, or the reporter
    file named with --reporter (a box may keep one copy per service)."""
    if path:
        import importlib.util

        spec = importlib.util.spec_from_file_location("mt5_reporter", path)
        if spec is None or spec.loader is None:
            raise ImportError("not a Python file: %s" % path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["mt5_reporter"] = module
        spec.loader.exec_module(module)
        return module
    here = os.path.dirname(SCRIPT_PATH)
    if here not in sys.path:
        sys.path.insert(0, here)
    import mt5_reporter
    return mt5_reporter


def _session_of(pid):
    """The Windows session a process lives in, or None where that cannot be
    read (not Windows, or the call is refused). Services live in session 0,
    a remote-desktop shell in session 1 or higher."""
    if os.name != "nt" or pid is None:
        return None
    try:
        import ctypes
        sid = ctypes.c_ulong(0)
        if not ctypes.windll.kernel32.ProcessIdToSessionId(int(pid), ctypes.byref(sid)):
            return None
        return int(sid.value)
    except Exception:                                    # noqa: BLE001
        return None


def terminal_running(path: str):
    """Is the terminal this tool would attach to ALREADY running, as this
    account AND in this Windows session? Returns True, False, None (cannot
    tell), or a sentence naming what is in the way. initialize() STARTS a
    terminal when it finds none to attach to; from another Windows account,
    or from another Windows SESSION of the same account (a desktop shell
    against a terminal a service started in session 0), it may start a
    second one instead of joining the first. Either is a change on the box,
    so it is checked first where psutil allows."""
    try:
        import psutil
    except ImportError:
        return None
    want = os.path.normcase(os.path.abspath(path)) if path else ""
    try:
        me = (psutil.Process().username() or "").lower()
    except Exception:                                    # noqa: BLE001
        me = ""
    my_session = _session_of(os.getpid())
    unreadable, others, running, sessions = 0, [], [], []
    for proc in psutil.process_iter(["pid", "name", "exe", "username"]):
        try:
            if not (proc.info.get("name") or "").lower().startswith("terminal64"):
                continue
            exe = proc.info.get("exe") or ""
            if not exe:
                unreadable += 1
                continue
            if want and os.path.normcase(exe) != want:
                continue
            running.append(exe)
            sessions.append(_session_of(proc.info.get("pid")))
            owner = (proc.info.get("username") or "").lower()
            if me and owner and owner != me:
                others.append(owner)
        except Exception:                                # noqa: BLE001
            unreadable += 1
    if not want and len(set(running)) > 1:
        return ("BB_MT5_PATH is not set and %d different terminals are running, so which one "
                "would answer is not known" % len(set(running)))
    if running and len(others) == len(running):
        return ("the terminal runs under another Windows account (%s) than this shell (%s); "
                "attaching from here may start a second terminal instead of joining it"
                % (", ".join(sorted(set(others))), me))
    if running and my_session is not None:
        if my_session not in sessions:
            if any(x is None for x in sessions):
                return None                              # one could not be read: cannot tell
            return ("the terminal runs in Windows session %s and this shell is in session %d; "
                    "attaching from here may start a second terminal instead of joining it. "
                    "Run this tool in the terminal's own session (for a terminal a service "
                    "started: a scheduled task set to run whether logged on or not)"
                    % (", ".join(str(x) for x in sorted(set(sessions))), my_session))
    if running:
        return True
    return None if unreadable else False


def terminal_pids(path: str):
    """The process ids of the terminals at this path (all terminals when no
    path is set), or None where they cannot be listed."""
    try:
        import psutil
    except ImportError:
        return None
    want = os.path.normcase(os.path.abspath(path)) if path else ""
    pids = set()
    for proc in psutil.process_iter(["pid", "name", "exe"]):
        try:
            if not (proc.info.get("name") or "").lower().startswith("terminal64"):
                continue
            exe = proc.info.get("exe") or ""
            if want and os.path.normcase(exe) != want:
                continue
            pids.add(proc.info.get("pid"))
        except Exception:                                # noqa: BLE001
            continue
    return pids


def started_by_attach(before, after):
    """The sentence for a terminal that exists after the attach and did not
    before it, or '' when none did (or when the two lists cannot be read)."""
    if before is None or after is None:
        return ""
    new = sorted(x for x in after - before if x is not None)
    if not new:
        return ""
    return ("WARNING: ATTACHING STARTED A TERMINAL (pid %s). It was not running before this tool "
            "attached, and this tool does not close it. It is a second copy if the same terminal "
            "runs elsewhere on this box: say so before anything else is run"
            % ", ".join(str(x) for x in new))


# -- reading ---------------------------------------------------------------

def _bar(rep, r, tf: str, now: float):
    raw = int(r["time"])
    return {"raw": raw, "ts": rep.server_epoch_to_utc(raw),
            "end": rep.server_epoch_to_utc(raw + rep._TF_SECONDS[tf]),
            "closed": rep.bar_is_closed(raw, tf, now_utc=now),
            "o": float(r["open"]), "h": float(r["high"]), "l": float(r["low"]),
            "c": float(r["close"]), "v": float(r["tick_volume"])}


def _dt(epoch) -> datetime:
    return datetime.fromtimestamp(int(epoch), tz=U)


def read_mt5(rep, symbol: str, tf: str, bars: int, now: float, end=None,
             settle_s: int = SETTLE_S, window=None) -> dict:
    """The newest `bars` CLOSED and SETTLED bars (or, with `end`, the bars
    ending at that UTC datetime). Returns {"bars", "all", "forming",
    "settling", "collisions", "reason"}; `all` is every closed bar read,
    kept as the lookup for shifted copies."""
    mt5 = rep.mt5
    res = {"bars": [], "all": {}, "forming": 0, "settling": 0, "collisions": 0, "collided": [],
           "reason": ""}
    tf_const = rep._TF_CONSTS.get(tf)
    if tf_const is None or tf not in rep._TF_SECONDS:
        res["reason"] = "timeframe %s is not known to the reporter" % tf
        return res
    period = rep._TF_SECONDS[tf]
    extra = 2 + int(math.ceil(settle_s / float(period)))
    # Bars read AROUND the compared ones, never compared themselves: they are
    # where a shifted copy's original is looked up, so that the edge of the
    # compared range is not mistaken for DIFFERENT bars.
    margin = min(720, int(math.ceil(12 * 3600 / float(period))))
    end_at = None
    if window is not None:
        rates = mt5.copy_rates_range(symbol, tf_const, _dt(window[0] - RANGE_MARGIN_S),
                                     _dt(window[1] + RANGE_MARGIN_S))
    elif end is None:
        rates = mt5.copy_rates_from_pos(symbol, tf_const, 0, bars + extra + margin)
    else:
        end_at = int(end.timestamp())
        rates = mt5.copy_rates_from(symbol, tf_const, _dt(end_at + RANGE_MARGIN_S),
                                    bars + 2 * margin)
    if rates is None or len(rates) == 0:
        res["reason"] = "MT5 returned 0 bars (last_error=%s)" % (mt5.last_error(),)
        return res
    keep = []
    for r in rates:
        b = _bar(rep, r, tf, now)
        if not b["closed"]:
            res["forming"] += 1                          # never compared
            continue
        if b["ts"] in res["all"]:
            res["collisions"] += 1                       # two server stamps, one UTC stamp
            res["collided"].append(b["ts"])              # 1.0.2: which UTC time, for the repair
        res["all"][b["ts"]] = b
        if now - b["end"] < settle_s:
            res["settling"] += 1
            continue
        keep.append(b)
    keep.sort(key=lambda b: b["ts"])
    if window is not None:
        res["bars"] = [b for b in keep if window[0] <= b["ts"] <= window[1]]
    elif end_at is not None:
        res["bars"] = [b for b in keep if b["ts"] <= end_at][-bars:]
    else:
        res["bars"] = keep[-bars:]
    if not res["bars"]:
        res["reason"] = ("MT5 holds no closed bar inside the window" if window is not None
                         else "MT5 returned no closed, settled bar")
    return res


def _epoch_of(ts_raw) -> int:
    if isinstance(ts_raw, (int, float)):
        return int(ts_raw)
    d = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
    if d.tzinfo is None:
        d = d.replace(tzinfo=U)
    return int(d.timestamp())


def fetch_platform(rep, canon: str, tf: str, n: int, before=None) -> dict:
    """GET the platform's closed candles. Returns {"rows": {utc: row},
    "n", "full", "before_honoured", "symbol", "reason", "refused"}."""
    res = {"rows": {}, "n": n, "full": False, "before_honoured": False,
           "symbol": "", "reason": "", "refused": False}
    params = {"symbol": canon, "tf": tf, "n": n}
    if before is not None:
        params["before"] = datetime.fromtimestamp(int(before), tz=U).isoformat()
    try:
        resp = rep.session_http.get(rep.PLATFORM_URL + "/api/v1/market/candles",
                                    params=params, timeout=GET_TIMEOUT)
    except Exception as exc:                             # noqa: BLE001
        res["reason"] = "platform not reachable (%s)" % type(exc).__name__
        return res
    if resp.status_code in (401, 403):
        res["refused"] = True
        res["reason"] = "the platform refused the key (HTTP %s)" % resp.status_code
        return res
    if resp.status_code != 200:
        res["reason"] = "platform answered HTTP %s" % resp.status_code
        return res
    try:
        body = resp.json()
        for c in body.get("candles", []):
            res["rows"][_epoch_of(c["ts"])] = {
                "o": float(c["open"]), "h": float(c["high"]), "l": float(c["low"]),
                "c": float(c["close"]),
                "v": None if c.get("tick_volume") is None else float(c["tick_volume"]),
                "source": str(c.get("source") or "")}
    except Exception as exc:                             # noqa: BLE001
        res["rows"] = {}
        res["reason"] = "platform reply could not be read (%s)" % type(exc).__name__
        return res
    res["symbol"] = str(body.get("symbol") or "")
    res["full"] = len(res["rows"]) >= n
    # Never inferred from silence: the server must SAY it applied `before`.
    res["before_honoured"] = before is not None and bool(body.get("before"))
    return res


def fetch_platform_window(rep, canon: str, tf: str, lo: int, hi: int, pause: float = 0.0) -> dict:
    """Every platform row from RANGE_MARGIN_S before `lo` to RANGE_MARGIN_S
    after `hi`, paging backwards with `before`. If this platform build does
    not apply `before`, its newest PLATFORM_MAX_N rows are used when they
    reach back over the window, and otherwise the window is refused."""
    want_lo = lo - RANGE_MARGIN_S
    before = hi + RANGE_MARGIN_S + rep._TF_SECONDS[tf]
    res = {"rows": {}, "reason": "", "refused": False, "symbol": "", "pages": 0, "full": False}
    for _page in range(MAX_PAGES):
        p = fetch_platform(rep, canon, tf, PLATFORM_MAX_N, before=before)
        res["pages"] += 1
        res["symbol"] = p["symbol"] or res["symbol"]
        if p["reason"]:
            res.update(reason=p["reason"], refused=p["refused"], rows={})
            return res
        if not p["before_honoured"]:
            if p["rows"] and min(p["rows"]) > want_lo and p["full"]:
                res["rows"] = {}
                res["reason"] = (
                    "this window (%s to %s UTC) is older than the newest %d %s bars, and this "
                    "platform build's read route has no `before` parameter. NEEDED INSTEAD: the "
                    "platform build that adds `before` to GET /api/v1/market/candles (it arrives "
                    "with this tool), or a read of the candles table for this window on the "
                    "Linux box" % (iso(lo), iso(hi), PLATFORM_MAX_N, tf))
                return res
            res["rows"] = dict(p["rows"])
            return res
        res["rows"].update(p["rows"])
        if not p["full"] or not p["rows"] or min(p["rows"]) <= want_lo:
            return res
        before = min(p["rows"])
        if pause:
            time.sleep(pause)
    res["rows"] = {}
    res["reason"] = "the window was not reached in %d platform pages" % MAX_PAGES
    return res


# -- comparing (pure: no MT5, no network) ----------------------------------

def _max_diff(m: dict, p: dict):
    """(largest |difference| over o/h/l/c, the field it is in)."""
    best, field = 0.0, ""
    for k in ("o", "h", "l", "c"):
        d = abs(m[k] - p[k])
        if d > best:
            best, field = d, k
    return best, field


def compare_series(m_bars: list, m_all: dict, p_rows: dict, point: float,
                   tol_points: float = HALF_POINT, platform_full: bool = False,
                   lo=None, hi=None) -> dict:
    """Bar by bar on the UTC open time. See the module docstring for what
    each word means."""
    tol = tol_points * point
    res = {"compared": 0, "identical": 0, "missing": [], "extra": [], "different": [],
           "shifted": [], "shift_hours": [], "volume_diff": 0, "max_points": 0.0,
           "max_price": 0.0, "out_of_reach": 0, "sources": {}}
    if not m_bars:
        return res
    scope = list(m_bars)
    if platform_full and p_rows:
        # The platform returned as many rows as it was asked for, so what is
        # older than its oldest row was simply not served: out of reach, not
        # missing.
        oldest = min(p_rows)
        res["out_of_reach"] = sum(1 for b in scope if b["ts"] < oldest)
        scope = [b for b in scope if b["ts"] >= oldest]
    res["compared"] = len(scope)
    if not scope:
        return res
    if lo is None:
        lo, hi = scope[0]["ts"], scope[-1]["ts"]
    m_scope = {b["ts"]: b for b in scope}

    def same(m, p):
        return _max_diff(m, p)[0] <= tol

    identical = {t for t, b in m_scope.items() if t in p_rows and same(b, p_rows[t])}
    # Shifted copies: platform rows NOT right in their own place that hold
    # the values of the MT5 bar k hours away.
    votes = {}
    for p_ts, p in p_rows.items():
        if p_ts in identical:
            continue
        own = m_all.get(p_ts)
        if own is not None and same(own, p):
            # 1.1.1: right in its own place WHEREVER it lies. `identical` covers only the compared
            # window; a row in the look-up margin that equals MT5's own bar at its own time is no
            # shifted copy, though a thin market's flat bars also equal bars k hours away.
            # (A row with no MT5 bar loaded at its time cannot be judged right: it stays a candidate.)
            continue
        for hrs in SHIFT_HOURS:
            for sign in (1, -1):
                shift = sign * hrs * 3600
                src = m_all.get(p_ts - shift)
                if src is not None and same(src, p):
                    votes.setdefault(shift, []).append(p_ts)
    single = {}                                          # platform ts -> a shift seen, believed or not
    for shift, rows in votes.items():
        for p_ts in rows:
            if p_ts not in single or abs(shift) < abs(single[p_ts]):
                single[p_ts] = shift
    shifted_p = {}                                       # platform ts -> shift seconds
    for shift, rows in sorted(votes.items(), key=lambda kv: -len(kv[1])):
        if len(rows) < SHIFT_MIN_ROWS:
            continue
        for p_ts in rows:
            shifted_p.setdefault(p_ts, shift)
    explained_m = {p_ts - shift for p_ts, shift in shifted_p.items()}

    for t, b in sorted(m_scope.items()):
        p = p_rows.get(t)
        if t in identical:
            res["identical"] += 1
            if p["v"] is not None and abs(p["v"] - b["v"]) > 1e-9:
                res["volume_diff"] += 1
        elif p is None:
            if t not in explained_m:
                res["missing"].append({"ts": t, "m": b, "p": None})
        elif t not in shifted_p:
            d, field = _max_diff(b, p)
            pts = d / point
            if pts > res["max_points"]:
                res["max_points"], res["max_price"] = pts, d
            res["different"].append({"ts": t, "m": b, "p": p, "points": pts,
                                     "price": d, "field": field})
    for p_ts, p in sorted(p_rows.items()):
        if lo <= p_ts <= hi:
            src = p["source"] or "(none)"
            res["sources"][src] = res["sources"].get(src, 0) + 1
        if p_ts in shifted_p:
            shift = shifted_p[p_ts]
            if lo <= p_ts <= hi or lo <= p_ts - shift <= hi:
                # EXTRA ROW: MT5 has no bar at this time at all, so this is a
                # copy standing BESIDE the series. IN PLACE: MT5 has its own
                # bar here and the platform holds another bar's values instead.
                res["shifted"].append({"ts": p_ts, "m": m_all[p_ts - shift], "p": p,
                                       "shift_h": shift // 3600,
                                       "kind": "IN PLACE" if p_ts in m_all else "EXTRA ROW"})
        elif lo <= p_ts <= hi and p_ts not in m_scope and p_ts not in m_all:
            hint = single.get(p_ts)
            res["extra"].append({"ts": p_ts, "m": None, "p": p,
                                 "copy_h": None if hint is None else hint // 3600})
    res["shift_hours"] = sorted({r["shift_h"] for r in res["shifted"]})
    return res


def pair_verdict(c: dict) -> str:
    if c.get("reason"):
        return "NOT COMPARED"
    if c["missing"] or c["extra"] or c["different"] or c["shifted"]:
        return "DIFFERENCES"
    if not c["compared"]:
        return "NOT COMPARED"
    return "MATCH"


def pair_line(label: str, tf: str, c: dict) -> str:
    if c.get("reason"):
        return "%s %s%sNOT COMPARED: %s" % (label, tf, SEP, c["reason"])
    diff = "DIFFERENT %d" % len(c["different"])
    if c["different"]:
        diff += " (max %.1f points = %.10g)" % (c["max_points"], c["max_price"])
    shf = "SHIFTED %d" % len(c["shifted"])
    if c["shifted"]:
        beside = sum(1 for r in c["shifted"] if r["kind"] == "EXTRA ROW")
        shf += " (by %s h; %d extra rows beside the series, %d in place of MT5's own bar)" % (
            ",".join("%+d" % h for h in c["shift_hours"]), beside, len(c["shifted"]) - beside)
    parts = ["%s %s" % (label, tf), "compared %d" % c["compared"],
             "identical %d" % c["identical"], "MISSING %d" % len(c["missing"]),
             "EXTRA %d" % len(c["extra"]), diff, shf, pair_verdict(c)]
    notes = []
    if c.get("clock"):
        notes.append("server-UTC %s" % c["clock"])
    if c.get("settling"):
        notes.append("%d settling bar(s) left out" % c["settling"])
    if c.get("out_of_reach"):
        notes.append("%d older than the platform served" % c["out_of_reach"])
    if c.get("volume_diff"):
        notes.append("tick volume differs on %d (reported only)" % c["volume_diff"])
    if c.get("collisions"):
        notes.append("%d MT5 bars share a UTC stamp" % c["collisions"])
    if c.get("foreign_source"):
        notes.append("platform rows written by %s" % c["foreign_source"])
    return SEP.join(parts) + ("  [" + "; ".join(notes) + "]" if notes else "")


def _vals(b) -> str:
    if b is None:
        return "-"
    return "O %.10g H %.10g L %.10g C %.10g V %s" % (
        b["o"], b["h"], b["l"], b["c"], "-" if b.get("v") is None else "%.10g" % b["v"])


def offender_lines(c: dict, show: int) -> list:
    lines = []
    for kind, key in (("MISSING", "missing"), ("EXTRA", "extra"),
                      ("DIFFERENT", "different"), ("SHIFTED", "shifted")):
        rows = c.get(key) or []
        for r in rows[:show]:
            head = "    %-9s %s UTC" % (kind, iso(r["ts"]))
            if kind == "DIFFERENT":
                head += " (%.1f points on %s)" % (r["points"], r["field"])
            if kind == "SHIFTED":
                head += " holds MT5's bar of %s UTC (platform %+d h) -- %s" % (
                    iso(r["ts"] - r["shift_h"] * 3600), r["shift_h"],
                    "EXTRA ROW: MT5 has no bar at this time" if r["kind"] == "EXTRA ROW"
                    else "IN PLACE of MT5's own bar")
            if kind == "EXTRA":
                head += (" -- not a copy of any MT5 bar within 12 h" if r.get("copy_h") is None
                         else " -- equals MT5's bar %+d h away, but fewer than %d rows show "
                              "that shift" % (-r["copy_h"], SHIFT_MIN_ROWS))
            lines.append(head)
            lines.append("              MT5      %s%s" % (
                _vals(r["m"]), "" if r["m"] is None else "   [server %s]" % iso(r["m"]["raw"])))
            lines.append("              platform %s" % _vals(r["p"]))
        if len(rows) > show:
            lines.append("    %-9s ... and %d more (use --csv for all)" % (kind, len(rows) - show))
    return lines


def write_csv(path: str, results: list) -> int:
    n = 0
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["window", "symbol", "platform_symbol", "tf", "kind", "utc", "mt5_server_time",
                    "shift_h", "field", "diff_points", "mt5_o", "mt5_h", "mt5_l", "mt5_c", "mt5_v",
                    "plat_o", "plat_h", "plat_l", "plat_c", "plat_v", "plat_source"])
        for c in results:
            for kind, key in (("MISSING", "missing"), ("EXTRA", "extra"),
                              ("DIFFERENT", "different"), ("SHIFTED", "shifted")):
                for r in c.get(key) or []:
                    m, p = r["m"] or {}, r["p"] or {}
                    w.writerow([c["window"], c["symbol"], c["canon"], c["tf"],
                                kind + (" " + r["kind"] if r.get("kind") else ""), iso(r["ts"]),
                                iso(m["raw"]) if m else "", r.get("shift_h", ""), r.get("field", ""),
                                "%.2f" % r["points"] if "points" in r else "",
                                m.get("o", ""), m.get("h", ""), m.get("l", ""), m.get("c", ""),
                                m.get("v", ""), p.get("o", ""), p.get("h", ""), p.get("l", ""),
                                p.get("c", ""), p.get("v", ""), p.get("source", "")])
                    n += 1
    return n


# -- one pair --------------------------------------------------------------

def compare_pair(rep, symbol: str, canon: str, tf: str, bars: int, now: float,
                 tol_points: float, login: str, deep_days: int = 0,
                 settle_s: int = SETTLE_S, window=None, pause: float = 0.0) -> dict:
    """`window` is (label, lo, hi) in UTC epochs, both inclusive."""
    mt5 = rep.mt5
    base = {"symbol": symbol, "canon": canon, "tf": tf, "reason": "",
            "window": window[0] if window else "deep" if deep_days else "newest"}

    def refuse(reason, **more):
        return dict(base, reason=reason, **more)

    info = mt5.symbol_info(symbol)
    if info is None:
        return refuse("%s is not known to this terminal" % symbol)
    if not (getattr(info, "select", False) or getattr(info, "visible", False)):
        return refuse("%s is not in Market Watch (this tool never selects a symbol)" % symbol)
    point = float(getattr(info, "point", 0) or 0)
    if point <= 0:
        return refuse("the point size of %s could not be read" % symbol)
    end = None
    if deep_days:
        end = datetime.fromtimestamp(now, tz=U) - timedelta(days=deep_days)
    span = (window[1], window[2]) if window else None
    m = read_mt5(rep, symbol, tf, bars, now, end=end, settle_s=settle_s, window=span)
    if m["reason"]:
        return refuse(m["reason"])
    n = min(PLATFORM_MAX_N, bars + PLATFORM_MARGIN)
    if window:
        p = fetch_platform_window(rep, canon, tf, span[0], span[1], pause=pause)
    elif deep_days:
        p = fetch_platform_window(rep, canon, tf, m["bars"][0]["ts"], m["bars"][-1]["ts"],
                                  pause=pause)
    else:
        p = fetch_platform(rep, canon, tf, n)
    if p["reason"]:
        return refuse(p["reason"], refused=p["refused"])
    if not p["rows"]:
        return refuse("the platform holds no closed %s candles under %s" % (tf, canon))
    c = compare_series(m["bars"], m["all"], p["rows"], point, tol_points,
                       platform_full=p["full"], lo=span[0] if span else None,
                       hi=span[1] if span else None)
    c.update(base, point=point, settling=m["settling"], forming=m["forming"],
             collisions=m["collisions"], platform_symbol=p["symbol"])
    offs = sorted({(b["raw"] - b["ts"]) // 3600 for b in m["bars"]})
    c["clock"] = ",".join("%+dh" % o for o in offs)
    mine = "mt5:%s" % login
    others = sorted(s for s in c["sources"] if s != mine)
    if others:
        c["foreign_source"] = ",".join(others) + " (this terminal is %s)" % mine
    if not c["compared"]:
        c["reason"] = "no MT5 bar falls inside what the platform served"
    return c


# -- the broker's own daily break, as MT5 shows it -------------------------

def day_bounds(first: str, last: str) -> tuple:
    """Two UTC dates (YYYY-MM-DD), both inclusive -> (lo, hi) epochs."""
    lo = datetime.strptime(first, "%Y-%m-%d").replace(tzinfo=U)
    hi = datetime.strptime(last, "%Y-%m-%d").replace(tzinfo=U) + timedelta(days=1)
    if hi <= lo:
        raise ValueError("--to is before --from")
    return int(lo.timestamp()), int(hi.timestamp()) - 1


def break_hours(rep, symbol: str, lo: int, hi: int) -> list:
    """Lines: for each weekday of the window, the SERVER-TIME hours that
    hold no 1h bar in MT5, and what the reporter converts them to. Read
    from the terminal alone; the platform is not asked."""
    mt5 = rep.mt5
    rates = mt5.copy_rates_range(symbol, rep._TF_CONSTS["1h"], _dt(lo - RANGE_MARGIN_S),
                                 _dt(hi + RANGE_MARGIN_S))
    if rates is None or len(rates) == 0:
        return ["  %s: MT5 returned no 1h bars for this window (last_error=%s) -- the break "
                "cannot be read" % (symbol, mt5.last_error())]
    have = {int(r["time"]) for r in rates}
    lines = ["  %s -- server-time hours with NO 1h bar, per weekday (raw MT5 stamps):" % symbol]
    seen = {}
    day = lo // 86400 * 86400                            # the window's dates, read as SERVER dates
    while day <= hi:
        wd = _dt(day).weekday()
        if wd < 5:
            gaps = [h for h in range(24) if day + h * 3600 not in have]
            if len(gaps) == 24:
                lines.append("    %s %s  no 1h bar at all (holiday, or history not held)"
                             % (WEEKDAYS[wd], iso(day)[:10]))
            elif not gaps:
                lines.append("    %s %s  a bar in every hour" % (WEEKDAYS[wd], iso(day)[:10]))
            else:
                for h in gaps:
                    seen[h] = seen.get(h, 0) + 1
                lines.append("    %s %s  server %s  = UTC %s by the reporter's rule" % (
                    WEEKDAYS[wd], iso(day)[:10], ",".join("%02d:00" % h for h in gaps),
                    ",".join(iso(rep.server_epoch_to_utc(day + h * 3600))[11:16] for h in gaps)))
        day += 86400
    if seen:
        lines.append("    the break sits at server hour(s) %s" % ", ".join(
            "%02d:00 on %d day(s)" % (h, n) for h, n in sorted(seen.items())))
    lines.append("    READING IT: a server on New York + 7 h shuts metals at server 00:00 in every "
                 "week of the year.")
    lines.append("    A server on the European calendar shows the break at server 23:00 in the "
                 "weeks the two calendars differ.")
    return lines


def broker_name(rep, canon: str, symbols: list) -> str:
    """The MT5 name this terminal uses for a platform symbol: first among
    the symbols in use, then any alias the terminal knows. '' if none."""
    for s in symbols:
        if canonical_symbol(s) == canon:
            return s
    for alias, target in SYMBOL_ALIASES.items():
        if target == canon and rep.mt5.symbol_info(alias) is not None:
            return alias
    return canon if rep.mt5.symbol_info(canon) is not None else ""


# -- the independent clock witness ----------------------------------------

def _live_tick(mt5, symbol: str, wait_s: float, tries: int = 3):
    """(tick time in server wall clock, did it ADVANCE between two reads)."""
    first = mt5.symbol_info_tick(symbol)
    t0 = int(getattr(first, "time", 0) or 0) if first else 0
    if not t0:
        return 0, False
    for _ in range(tries):
        if wait_s:
            time.sleep(wait_s)
        again = mt5.symbol_info_tick(symbol)
        t1 = int(getattr(again, "time", 0) or 0) if again else 0
        if t1 > t0:
            return t1, True
    return t0, False


def clock_witness(rep, symbol: str, canon: str, kind: str, wait_s: float) -> dict:
    """Newest closed 1m bar of one symbol against three clocks. Returns
    {"lines": [...], "status": AGREE | DISAGREE | CANNOT MEASURE}."""
    mt5 = rep.mt5
    lines = ["  %s (%s, platform %s)" % (symbol, kind, canon)]
    w = {"symbol": symbol, "lines": lines, "status": "CANNOT MEASURE"}
    info = mt5.symbol_info(symbol)
    if info is None or not (getattr(info, "select", False) or getattr(info, "visible", False)):
        lines.append("    CANNOT MEASURE: %s is not in this terminal's Market Watch" % symbol)
        return w
    # 800 bars, not 3: a conversion that is hours LATE makes that many of the
    # newest bars look "forming", and the newest CLOSED one must still be found.
    rates = mt5.copy_rates_from_pos(symbol, rep._TF_CONSTS["1m"], 0, 800)
    now = _now()                                         # this machine's clock: the third witness
    if rates is None or len(rates) == 0:
        lines.append("    CANNOT MEASURE: MT5 returned no 1m bar (last_error=%s)"
                     % (mt5.last_error(),))
        return w
    closed = [r for r in rates if rep.bar_is_closed(int(r["time"]), "1m", now_utc=now)]
    if not closed:
        w["status"] = "DISAGREE"
        lines.append("    DISAGREE: none of MT5's newest %d 1m bars is closed by the reporter's "
                     "rule on this machine's clock -- the conversion puts them all in the future"
                     % len(rates))
        return w
    raw = int(closed[-1]["time"])
    conv = rep.server_epoch_to_utc(raw)
    cal_h = (raw - conv) / 3600.0
    age = now - (conv + 60)
    # The bar at position 0 -- whatever the closed-bar rule thinks of it. The
    # closed-bar rule USES the conversion, so a conversion that is LATE makes
    # the true newest bars look "forming" and hides itself from any check made
    # on closed bars only. The newest bar MT5 holds cannot open in the future.
    raw0 = int(rates[-1]["time"])
    lead = now - rep.server_epoch_to_utc(raw0)
    lines.append("    MT5 raw server time of the newest closed 1m bar : %s" % iso(raw))
    lines.append("    the reporter's conversion of it (UTC)           : %s   -> the calendar "
                 "applied %+gh" % (iso(conv), cal_h))
    lines.append("    this machine's own UTC clock (third witness)    : %s   -> the bar ended "
                 "%d s ago" % (iso(now), age))
    lines.append("    MT5's newest bar of all (position 0), converted : %s   -> opened %d s "
                 "before the machine clock" % (iso(rep.server_epoch_to_utc(raw0)), lead))
    tick_t, live = _live_tick(mt5, symbol, wait_s)
    verdicts = []
    if live:
        tick_h = (tick_t - _now()) / 3600.0
        whole = abs(tick_h - round(tick_h)) <= 0.25
        lines.append("    the live tick against the machine clock         : server is %+.2fh "
                     "from UTC" % tick_h)
        ok = whole and int(round(tick_h)) * 3600 == raw - conv
        verdicts.append(ok)
        lines.append("      pair TICK+MACHINE CLOCK vs REPORTER CALENDAR  : %s" % (
            "AGREE (%+dh both)" % round(tick_h) if ok else
            "DISAGREE (the tick says %+.2fh, the calendar applied %+gh)" % (tick_h, cal_h)))
        ok = (-5 <= lead < LIVE_BAR_MAX_AGE_S
              and -rep.LAST_BAR_GRACE_S - 5 <= age < LIVE_BAR_MAX_AGE_S)
        verdicts.append(ok)
        lines.append("      pair CONVERTED BARS vs MACHINE CLOCK          : %s" % (
            "AGREE (a live market: newest bar opened %d s ago, newest closed bar ended %d s ago)"
            % (lead, age) if ok else
            "DISAGREE (the market is ticking, yet its newest bar opens %+.2f h and its newest "
            "closed bar ended %+.2f h from this machine's clock: the conversion, or this "
            "machine's clock, is off)" % (-lead / 3600.0, -age / 3600.0)))
    else:
        lines.append("    the tick did not advance between reads: this market is shut or paused, "
                     "so neither the tick nor the bar's age can witness the clock now")
        if lead < -5:
            verdicts.append(False)
            lines.append("      pair CONVERTED BARS vs MACHINE CLOCK          : DISAGREE (MT5's "
                         "newest bar opens %d s in the FUTURE of this machine's clock)" % -lead)
    p = fetch_platform(rep, canon, "1m", 3)
    if p["reason"] or not p["rows"]:
        lines.append("    the platform's newest 1m bar                    : NOT READ (%s)"
                     % (p["reason"] or "no 1m candles under %s" % canon))
        plat_ok = None
    else:
        p_new = max(p["rows"])
        delta = p_new - conv
        lines.append("    the platform's newest closed 1m bar (UTC)       : %s   -> %+d s from "
                     "the converted MT5 bar" % (iso(p_new), delta))
        plat_ok = -(SETTLE_S + 60) <= delta <= 120
        if live or plat_ok or delta > 120:
            verdicts.append(plat_ok)
            lines.append("      pair PLATFORM vs CONVERTED BAR                : %s" % (
                "AGREE (same bar, or within the push delay)" if plat_ok else
                "DISAGREE (%+.2f h: the platform is behind, ahead, or stamped on another hour "
                "-- the series lines say which)" % (delta / 3600.0)))
    if verdicts and all(verdicts) and live and plat_ok:
        w["status"] = "AGREE"
    elif any(v is False for v in verdicts):
        w["status"] = "DISAGREE"
    lines.append("    => %s" % w["status"])
    return w


def reporter_detection(rep) -> tuple:
    """The reporter's OWN measurement against its calendar, as it does at
    start. (status, line)"""
    cal = rep.calendar_offset_s()
    try:
        det = rep.detect_broker_offset()
    except rep.OffsetUndetectable as exc:
        return "CANNOT MEASURE", ("  reporter's own detection: UNDETECTABLE now (%s); its calendar "
                                  "%s says %+dh" % (exc, rep.BROKER_TZ_NAME, cal // 3600))
    pinned = " (PINNED by BB_BROKER_UTC_OFFSET, not measured)" if os.environ.get(
        "BB_BROKER_UTC_OFFSET", "") else ""
    status = "AGREE" if det == cal else "DISAGREE"
    return status, "  reporter's own detection: %+dh%s; its calendar %s says %+dh -> %s" % (
        det // 3600, pinned, rep.BROKER_TZ_NAME, cal // 3600, status)


def last_calendar_change(rep, now: float):
    """UTC epoch (to the hour) of the calendar's last offset change in the
    past 250 days, or None."""
    cur = rep.calendar_offset_s(now)
    t = int(now) // 3600 * 3600
    for _ in range(250 * 24):
        t -= 3600
        if rep.calendar_offset_s(t) != cur:
            return t + 3600
    return None


# -- main ------------------------------------------------------------------

def overall_verdict(results: list, clock_status: str, tol_points: float, fatal: str = ""):
    """(verdict text, exit code)."""
    if fatal:
        return "NOT COMPARABLE: " + fatal, 2
    diffs = [c for c in results if pair_verdict(c) == "DIFFERENCES"]
    skipped = [c for c in results if pair_verdict(c) == "NOT COMPARED"]
    matched = [c for c in results if pair_verdict(c) == "MATCH"]
    if diffs or clock_status == "DISAGREE":
        why = []
        if diffs:
            why.append("%d of %d series differ" % (len(diffs), len(results)))
        if clock_status == "DISAGREE":
            why.append("THE CLOCK WITNESSES DISAGREE")
        if skipped:
            why.append("%d not compared" % len(skipped))
        return "DIFFERENCES FOUND: " + "; ".join(why), 1
    if skipped:
        return "NOT COMPARABLE: %d of %d series could not be compared (listed above)" % (
            len(skipped), len(results)), 2
    if not matched:
        return "NOT COMPARABLE: nothing was compared", 2
    if clock_status != "AGREE":
        return ("NOT COMPARABLE: all %d series are identical under the reporter's conversion, but "
                "that conversion has no independent witness in this run (clock: %s)"
                % (len(matched), clock_status)), 2
    if tol_points > HALF_POINT:
        return ("MATCH ONLY AT A LOOSENED TOLERANCE (--tolerance-points %g; the acceptance rule "
                "is %g)" % (tol_points, HALF_POINT)), 3
    return "MATCH: %d series, every compared bar identical to within %g point" % (
        len(matched), HALF_POINT), 0


def _verdict_word(text: str) -> str:
    return text.split(":", 1)[0].strip()


def build_report(args, verdict_text: str, code: int, started: float, finished: float) -> dict:
    """The summary --report sends. Counts, labels and a verdict; never a bar."""
    rep = _REP[0] if _REP else None
    s = _SUMMARY
    return {
        "tool": "mt5_compare", "tool_version": COMPARE_VERSION, "tool_sha256": self_sha256(),
        "reporter_version": str(getattr(rep, "REPORTER_VERSION", "")),
        "reporter_sha256": self_sha256(rep.SCRIPT_PATH) if rep is not None else "",
        "mt5_login": str(s.get("login", "")),
        "windows": [str(w)[:120] for w in s.get("windows", [])][:40],
        "symbols": [str(x)[:32] for x in s.get("symbols", [])][:200],
        "tfs": [str(x)[:8] for x in s.get("tfs", [])][:20],
        "bars_asked": int(s.get("bars", 0)), "tolerance_points": float(args.tolerance_points),
        "series": int(s.get("series", 0)), "match": int(s.get("match", 0)),
        "differences": int(s.get("differences", 0)), "not_compared": int(s.get("not_compared", 0)),
        "bars_compared": int(s.get("bars_compared", 0)), "identical": int(s.get("identical", 0)),
        "missing": int(s.get("missing", 0)), "extra": int(s.get("extra", 0)),
        "different": int(s.get("different", 0)), "shifted": int(s.get("shifted", 0)),
        "clock_status": str(s.get("clock_status", "CANNOT MEASURE")),
        "verdict": _verdict_word(verdict_text), "verdict_text": verdict_text[:1500], "exit_code": int(code),
        "started_utc": datetime.fromtimestamp(int(started), tz=U).isoformat(),
        "finished_utc": datetime.fromtimestamp(int(finished), tz=U).isoformat(),
    }


def send_report(payload: dict) -> str:
    """The ONE POST of this file: the summary, to the platform. Returns the line to print."""
    rep = _REP[0] if _REP else None
    if rep is None:
        return "report: NOT STORED (the reporter did not load, so there is no platform address or key)"
    if not rep.API_KEY:
        return "report: NOT STORED (BB_API_KEY is not set in this process)"
    try:
        resp = rep.session_http.post(rep.PLATFORM_URL + REPORT_PATH, json=payload, timeout=REPORT_TIMEOUT)
    except Exception as exc:                             # noqa: BLE001
        return "report: NOT STORED (platform not reachable: %s)" % type(exc).__name__
    if resp.status_code in (401, 403):
        return ("report: NOT STORED (the platform refused the key, HTTP %s: the report route needs a key "
                "with write scope)" % resp.status_code)
    if resp.status_code == 404:
        return ("report: NOT STORED (this platform build has no report route, HTTP 404: it arrives with the "
                "build that serves this tool)")
    if resp.status_code != 200:
        return "report: NOT STORED (platform answered HTTP %s)" % resp.status_code
    try:
        body = resp.json()
        stored = body.get("stored") if body.get("ok") else None
    except Exception as exc:                             # noqa: BLE001
        return "report: NOT STORED (platform reply could not be read: %s)" % type(exc).__name__
    if not stored:
        return "report: NOT STORED (the platform answered 200 and did not say it stored a row)"
    line = "report: STORED by the platform as #%s%sverdict %s%sthis tool's file is %s" % (
        stored, SEP, payload["verdict"], SEP,
        "the one the platform serves" if body.get("tool_sha256_is_served")
        else "NOT the one the platform serves (fetch it again: the board will flag this report)")
    if body.get("judged_by_the_board") is False:
        line += SEP + "NOT JUDGED by the Engineering board: this key's owner is not an admin"
    return line


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Compare MT5's bars with the platform's. Read-only.")
    ap.add_argument("--service", default="", help="NSSM service whose BB_* settings to use")
    ap.add_argument("--reporter", default="", help="path of the reporter file to import "
                    "(default: mt5_reporter.py beside this file)")
    ap.add_argument("--out", default="", help="also write everything printed to this file (UTF-8)")
    ap.add_argument("--symbols", default="", help="MT5 names, comma-separated "
                    "(default: the reporter's BB_CANDLE_SYMBOLS)")
    ap.add_argument("--tfs", default=",".join(DEFAULT_TFS))
    ap.add_argument("--bars", type=int, default=300)
    ap.add_argument("--deep", action="store_true", help="also a window --deep-days back")
    ap.add_argument("--deep-days", type=int, default=40)
    ap.add_argument("--from", dest="date_from", default="", help="UTC date YYYY-MM-DD: judge "
                    "this past window instead of the newest bars (with --to)")
    ap.add_argument("--to", dest="date_to", default="", help="UTC date YYYY-MM-DD, inclusive")
    ap.add_argument("--no-named-windows", action="store_true",
                    help="skip the two named past windows of a default run")
    ap.add_argument("--past-days", type=int, default=0, help="after the newest bars, also judge "
                    "one rolling window: this many whole UTC days before today")
    ap.add_argument("--report", action="store_true", help="after the run, send ONE POST holding "
                    "only the summary (counts, verdict, versions) to the platform; no bars")
    ap.add_argument("--tolerance-points", type=float, default=HALF_POINT)
    ap.add_argument("--settle", type=int, default=SETTLE_S)
    ap.add_argument("--map", default="", help="MT5NAME=PLATFORMNAME,... overriding the alias map")
    ap.add_argument("--witness-crypto", default="")
    ap.add_argument("--witness-fx", default="")
    ap.add_argument("--tick-wait", type=float, default=3.0)
    ap.add_argument("--csv", default="")
    ap.add_argument("--show", type=int, default=5)
    ap.add_argument("--pause", type=float, default=0.2, help="seconds between platform reads")
    ap.add_argument("--allow-launch", action="store_true",
                    help="attach even if the terminal does not seem to be running")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:                                    # noqa: BLE001
        pass
    args = parse_args(sys.argv[1:] if argv is None else argv)
    del _PRINTED[:]
    del _REP[:]
    _SUMMARY.clear()
    started = time.time()
    try:
        code = _main(args)
        if args.report:
            text = next((l for l in reversed(_PRINTED) if l.startswith("OVERALL VERDICT: ")), "")
            out(send_report(build_report(args, text[len("OVERALL VERDICT: "):], code, started, time.time())))
        return code
    finally:
        if args.out:
            try:
                with open(args.out, "w", encoding="utf-8") as f:
                    f.write("\n".join(_PRINTED) + "\n")
                print("(this output was also written to %s)" % args.out, flush=True)
            except OSError as exc:
                print("(--out NOT WRITTEN: %s)" % exc, flush=True)


def _main(args) -> int:
    out("mt5_compare %s%ssha256 %s%s%s" % (COMPARE_VERSION, SEP, self_sha256(), SEP, SCRIPT_PATH))
    out("READ-ONLY: MT5 is only read; the platform is only asked with GET."
        + (" --report: ONE POST of this run's counts follows the verdict; no bars." if args.report else ""))

    def finish(fatal):
        verdict, code = overall_verdict([], "CANNOT MEASURE", args.tolerance_points, fatal)
        out("")
        out("OVERALL VERDICT: " + verdict)
        return code

    if args.service:
        try:
            env = service_environment(args.service)
        except Exception as exc:                         # noqa: BLE001
            return finish("the settings of service %s could not be read (%s: %s)"
                          % (args.service, type(exc).__name__, exc))
        for name, value in env.items():
            os.environ[name] = value
        out("settings taken from service %s (names only): %s"
            % (args.service, ", ".join(sorted(env)) or "NONE FOUND"))
    try:
        rep = load_reporter(args.reporter) if args.reporter else load_reporter()
    except SystemExit as exc:
        return finish("mt5_reporter.py refused to load (%s)" % exc)
    except Exception as exc:                             # noqa: BLE001
        return finish("the reporter could not be imported from %s (%s: %s) -- if its file has "
                      "another name on this box, pass --reporter PATH"
                      % (args.reporter or os.path.dirname(SCRIPT_PATH), type(exc).__name__, exc))
    _REP.append(rep)
    out("reporter %s%ssha256 %s%s%s" % (rep.REPORTER_VERSION, SEP,
                                         self_sha256(rep.SCRIPT_PATH), SEP, rep.SCRIPT_PATH))
    out("platform %s%skey %s%sBB_MT5_PATH %s" % (
        rep.PLATFORM_URL, SEP, "set (never printed)" if rep.API_KEY else "NOT SET",
        SEP, rep.MT5_TERMINAL_PATH or "<not set: the default terminal>"))
    if not rep.API_KEY:
        return finish("BB_API_KEY is not set in this process (use --service NAME, or set it)")
    mt5 = rep.mt5

    running = terminal_running(rep.MT5_TERMINAL_PATH)
    if running is False and not args.allow_launch:
        return finish("no running terminal64.exe matches BB_MT5_PATH; attaching would START one, "
                      "which is a change on this box. Start the terminal as usual, or pass "
                      "--allow-launch")
    if isinstance(running, str) and not args.allow_launch:
        return finish(running + ". Nothing was attached. Run this from the account and the "
                      "Windows session the terminal runs under, or pass --allow-launch once that "
                      "has been looked at")
    if running is None:
        out("NOTE: it could not be checked that the terminal is already running (psutil missing, "
            "or the process is not readable from this account); if it is not, attaching starts it.")
    kwargs = {"path": rep.MT5_TERMINAL_PATH} if rep.MT5_TERMINAL_PATH else {}
    before = terminal_pids(rep.MT5_TERMINAL_PATH)
    ok = mt5.initialize(**kwargs)
    started = started_by_attach(before, terminal_pids(rep.MT5_TERMINAL_PATH))
    if started:
        out(started)
    if not ok:
        return finish("MT5 not attached: initialize failed (%s) -- is the terminal running?"
                      % (mt5.last_error(),))
    try:
        return _run(rep, args)
    finally:
        mt5.shutdown()
        if started:
            out(started)                                 # again, last: it must not scroll away


def _run(rep, args) -> int:
    mt5 = rep.mt5
    acct, term = mt5.account_info(), mt5.terminal_info()
    if acct is None:
        verdict, code = overall_verdict([], "CANNOT MEASURE", args.tolerance_points,
                                        "MT5 attached but account_info() is empty")
        out("")
        out("OVERALL VERDICT: " + verdict)
        return code
    login = str(acct.login)
    _SUMMARY["login"] = login
    out("attached to MT5 account %s%sserver %s%strade_mode %s (0 demo, 2 real)%sterminal %s%sconnected %s"
        % (login, SEP, getattr(acct, "server", "?"), SEP, getattr(acct, "trade_mode", "?"), SEP,
           getattr(term, "path", "?"), SEP, getattr(term, "connected", "?")))
    now = _now()
    change = last_calendar_change(rep, now)
    out("broker calendar %s%sserver is %+dh from UTC now%slast change %s"
        % (rep.BROKER_TZ_NAME, SEP, rep.calendar_offset_s(now) // 3600, SEP,
           (iso(change) + " UTC") if change else "none in 250 days"))
    tol = args.tolerance_points
    out("tolerance: prices equal to within %g point(s) of each symbol%s%s%ssettle %d s%sa shift "
        "needs %d rows" % (tol, SEP, "THE ACCEPTANCE RULE" if tol <= HALF_POINT else
                           "LOOSENED FOR DIAGNOSIS -- NOT THE ACCEPTANCE RULE", SEP, args.settle,
                           SEP, SHIFT_MIN_ROWS))

    overrides = {}
    for item in [x for x in args.map.split(",") if x.strip()]:
        k, _eq, v = item.partition("=")
        overrides[k.strip()] = v.strip().upper()
    symbols = [s.strip() for s in args.symbols.split(",") if s.strip()]
    if not symbols:
        # 1.1.2: the reporter (1.13.0) follows a dated contract forward by itself, so the setting can name
        # a contract that is dead. Compare what the reporter PUSHES: its own proven choice, same rule, read
        # here from the same terminal. An older reporter has no such rule and its list is taken as it is.
        symbols = list(rep.CANDLE_SYMBOLS)
        if hasattr(rep, "live_symbols_now"):
            live = list(rep.live_symbols_now(symbols))
            for was, now_name in zip(symbols, live):
                if was != now_name:
                    out("contract: the setting names %s, the reporter's rule proves %s live; comparing %s"
                        % (was, now_name, now_name))
            symbols = live
    tfs = [t.strip().lower() for t in args.tfs.split(",") if t.strip()]
    bars = max(1, min(args.bars, PLATFORM_MAX_N - PLATFORM_MARGIN))
    if bars != args.bars:
        out("NOTE: --bars %d reduced to %d (the read route serves at most %d rows)"
            % (args.bars, bars, PLATFORM_MAX_N))
    if not symbols:
        verdict, code = overall_verdict([], "CANNOT MEASURE", tol,
                                        "no symbols: BB_CANDLE_SYMBOLS is empty and --symbols was not given")
        out("")
        out("OVERALL VERDICT: " + verdict)
        return code
    _SUMMARY.update(symbols=list(symbols), tfs=list(tfs), bars=bars)
    pushed = [t for t, _c in rep.CANDLE_TFS]
    out("symbols %s%stimeframes %s (this reporter pushes %s)%s%d newest closed bars%s"
        % (",".join(symbols), SEP, ",".join(tfs), ",".join(pushed) or "none", SEP, bars,
           "%s and %d bars ending %d days ago" % (SEP, bars, args.deep_days) if args.deep else ""))

    def canon_of(sym):
        return overrides.get(sym) or canonical_symbol(sym)

    # ---- the clock witness ----
    out("")
    out("== CLOCK WITNESS: newest closed 1m bar against three clocks ==")
    out("  The series below are converted by the reporter's own rule on both sides, so they cannot")
    out("  show a rule that is uniformly wrong. This block can: THIS MACHINE'S CLOCK is the third,")
    out("  independent witness (it is only as good as Windows time sync on this box).")
    det_status, det_line = reporter_detection(rep)
    out(det_line)
    crypto = args.witness_crypto or next((s for s in symbols if s in rep.ALWAYS_ON), "") or rep.ALWAYS_ON[0]
    fx = args.witness_fx or next((s for s in symbols if s not in rep.ALWAYS_ON
                                  and re.fullmatch(r"[A-Z]{6}", s) and not s.startswith("XA")), "") \
        or "EURUSD"
    w_crypto = clock_witness(rep, crypto, canon_of(crypto), "24/7", args.tick_wait)
    w_fx = clock_witness(rep, fx, canon_of(fx), "FX", args.tick_wait)
    for w in (w_crypto, w_fx):
        for line in w["lines"]:
            out(line)
    statuses = (det_status, w_crypto["status"], w_fx["status"])
    if "DISAGREE" in statuses:
        clock_status = "DISAGREE"
    elif w_crypto["status"] == "AGREE":
        clock_status = "AGREE"                           # the 24/7 witness is the one that must speak
    else:
        clock_status = "CANNOT MEASURE"
    _SUMMARY["clock_status"] = clock_status
    out("  CLOCK: %s  (24/7 %s %s; FX %s %s; reporter detection %s)"
        % (clock_status, crypto, w_crypto["status"], fx, w_fx["status"], det_status))
    out("  It witnesses TODAY's offset only. Bars from before the calendar's last change are compared")
    out("  under the reporter's calendar with no third witness in this tool.")

    # ---- the series ----
    results, state = [], {"fatal": ""}

    def one(symbol, canon, tf, label_extra="", **kw):
        if state["fatal"]:
            return
        label = symbol if canon == symbol.upper() else "%s>%s" % (symbol, canon)
        c = compare_pair(rep, symbol, canon, tf, bars, _now(), tol, login,
                         settle_s=args.settle, pause=args.pause, **kw)
        results.append(c)
        out(pair_line(label + label_extra, tf, c))
        for line in offender_lines(c, args.show):
            out(line)
        if c.get("refused"):
            state["fatal"] = c["reason"]
        elif args.pause:
            time.sleep(args.pause)

    def window_block(label, lo, hi, pairs, metal):
        out("")
        out("== WINDOW: %s  (%s to %s UTC) ==" % (label, iso(lo), iso(hi)))
        for symbol, canon, tf in pairs:
            if symbol:
                one(symbol, canon, tf, window=(label, lo, hi))
            else:
                c = {"symbol": canon, "canon": canon, "tf": tf, "window": label,
                     "reason": "no MT5 name for %s is known to this terminal" % canon}
                results.append(c)
                out(pair_line(canon, tf, c))
        out("  THE BROKER'S DAILY BREAK IN THIS WINDOW, AS MT5 ITSELF SHOWS IT:")
        if metal:
            for line in break_hours(rep, metal, lo, hi):
                out(line)
        else:
            out("  no metals symbol among those read, so the break was not printed")

    def metal_of(pairs):
        return next((s for s, canon, _tf in pairs if s and canon in METALS), "")

    if args.date_from or args.date_to:
        try:
            lo, hi = day_bounds(args.date_from, args.date_to)
        except ValueError as exc:
            state["fatal"] = "--from and --to must both be UTC dates YYYY-MM-DD (%s)" % exc
        else:
            pairs = [(s, canon_of(s), tf) for s in symbols for tf in tfs]
            window_block("%s..%s" % (args.date_from, args.date_to), lo, hi, pairs,
                         metal_of(pairs) or broker_name(rep, "GOLD", symbols))
    else:
        out("")
        out("== SERIES: MT5 against the platform, bar by bar on the UTC open time ==")
        for symbol in symbols:
            for tf in tfs:
                one(symbol, canon_of(symbol), tf)
                if args.deep:
                    one(symbol, canon_of(symbol), tf, label_extra=" deep", deep_days=args.deep_days)
        if not args.no_named_windows:
            for label, first, last, canons, w_tfs in NAMED_WINDOWS:
                lo, hi = day_bounds(first, last)
                pairs = [(broker_name(rep, canon, symbols), canon, tf)
                         for canon in canons for tf in w_tfs]
                window_block(label, lo, hi, pairs, metal_of(pairs))
        if args.past_days > 0:
            today = datetime.fromtimestamp(_now(), tz=U).date()
            first = (today - timedelta(days=args.past_days)).isoformat()
            last = (today - timedelta(days=1)).isoformat()
            lo, hi = day_bounds(first, last)
            pairs = [(s, canon_of(s), tf) for s in symbols for tf in tfs]
            window_block("past %d days %s..%s" % (args.past_days, first, last), lo, hi, pairs,
                         metal_of(pairs) or broker_name(rep, "GOLD", symbols))
    fatal = state["fatal"]

    # ---- summary ----
    out("")
    out("== SUMMARY ==")
    counts = {"MATCH": 0, "DIFFERENCES": 0, "NOT COMPARED": 0}
    for c in results:
        counts[pair_verdict(c)] += 1
    tot = {k: sum(len(c.get(k) or []) for c in results)
           for k in ("missing", "extra", "different", "shifted")}
    out("series %d%sMATCH %d%sDIFFERENCES %d%sNOT COMPARED %d"
        % (len(results), SEP, counts["MATCH"], SEP, counts["DIFFERENCES"], SEP, counts["NOT COMPARED"]))
    out("bars compared %d%sidentical %d%sMISSING %d%sEXTRA %d%sDIFFERENT %d%sSHIFTED %d"
        % (sum(c.get("compared", 0) for c in results), SEP,
           sum(c.get("identical", 0) for c in results), SEP, tot["missing"], SEP, tot["extra"],
           SEP, tot["different"], SEP, tot["shifted"]))
    windows = []
    for c in results:
        if c.get("window") and c["window"] not in windows:
            windows.append(c["window"])
    _SUMMARY.update(
        windows=windows, series=len(results), match=counts["MATCH"], differences=counts["DIFFERENCES"],
        not_compared=counts["NOT COMPARED"], bars_compared=sum(c.get("compared", 0) for c in results),
        identical=sum(c.get("identical", 0) for c in results), missing=tot["missing"], extra=tot["extra"],
        different=tot["different"], shifted=tot["shifted"])
    for c in results:
        if pair_verdict(c) == "NOT COMPARED":
            out("  NOT COMPARED %s %s%s: %s" % (
                c["symbol"], c["tf"], "" if c["window"] == "newest" else " [%s]" % c["window"],
                c.get("reason") or "nothing in range"))
    if args.csv:
        try:
            out("csv: %d offender rows written to %s" % (write_csv(args.csv, results), args.csv))
        except OSError as exc:
            out("csv: NOT WRITTEN (%s)" % exc)
    verdict, code = overall_verdict(results, clock_status, tol, fatal)
    out("")
    out("OVERALL VERDICT: " + verdict)
    out("exit code %d" % code)
    return code


if __name__ == "__main__":
    sys.exit(main())

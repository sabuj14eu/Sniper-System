"""tt_accept.py — the acceptance run of the Trading Terminal bridge on a real MetaTrader 5.

WHY THIS EXISTS. Everything in `agents/terminal_bridge/` was tested against `fake_mt5`, a made-up broker. Nothing
may be called "verified with the broker" on that. This program is run by hand on the Windows box, beside a real
terminal, and prints an EVIDENCE REPORT of what it saw. It needs no platform, no token and no network of its own.

WHAT IT DRIVES. The production code and nothing else: `tt_bridge_core.Worker` (login, state, guards, journal),
the supervisor's own template copy and folder wipe (`Supervisor.prepare_terminal`, `Supervisor._wipe`) and
`stop_terminal_process`. A small stand-in answers for the platform's doors, as `Platform` does in the tests.

READ-ONLY BY CONSTRUCTION. The MetaTrader module is handed to the Worker inside `OrderWall`. Its `order_send`
RAISES unless this is an `--orders` run, the BROKER calls the account DEMO at that very moment, the operator typed
the words `DEMO ORDERS`, and the request is one the test itself planned (its symbol, its volume, its own tickets).
A read-only run and a `--live-monitor` run can therefore send nothing, whatever the rest of the code does.

    python tt_accept.py --server <broker server name>                    read-only
    python tt_accept.py --server <broker server name> --orders           the DEMO order lifecycle (a demo of its own)
    python tt_accept.py --server <broker server name> --live-monitor     a live account: monitoring only

The login is asked with `input()`, the password with `getpass`. Never an argument, a variable or a file.
`--simulated` (or TT_BRIDGE_FAKE=1) swaps MetaTrader for `fake_mt5`; every line of that report says SIMULATED.
"""
from __future__ import annotations

import argparse
import getpass
import importlib.util
import json
import logging
import os
import platform as _platform
import re
import secrets as _secrets
import socket
import subprocess
import sys
import textwrap
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import tt_bridge as bridge  # noqa: E402
import tt_bridge_core as core  # noqa: E402
from tt_bridge_core import SECRETS, Journal, PathRefused, Worker, ensure_inside, tag_matches  # noqa: E402

WIDTH = 110
REAL_MODE = "REAL MT5"
SIM_MODE = "SIMULATED BROKER — NOT REAL"
# The two demo accounts the bots trade. They may be looked at; an order test on them would mix with the bots' own
# orders, so it is refused. No other account number is written anywhere in this repository.
BOT_LOGINS = {"52834417": "v7", "52901228": "v18"}
NINE = ("XAUUSD", "XAGUSD", "EURUSD", "GBPUSD", "USDJPY", "US100", "US500", "US30", "ETHUSD")
ALWAYS_OPEN = ("ETHUSD",)            # the one name of the nine that trades on a weekend
TIMEFRAMES = ("M1", "M5", "M15", "H1", "H4", "D1")
BARS_ASKED = 300
ACCOUNT_ID = 1                        # the folder name of this run's terminal copy: <work>\accounts\1
ACCEPT_MAX_LOT = 0.10                 # the Worker's max_lot in this run, and the ceiling of the test's own volume
ACCEPT_MAGIC = 5305999                # one below the platform's base (5306000): no strategy can ever own these deals
TYPED_WORDS = "DEMO ORDERS"
COMMAND_TTL_S = 10                    # as the platform sends it
DEVIATION = 20
RECONNECT_LIMIT_S = 180.0
LEAVE_LIMIT_S = 30.0                  # how long an ended terminal may go on answering before the test says NOT KNOWN
QUOTE_WAIT_S = 20.0
SETTLE_LIMIT_S = 45.0                 # how long an unanswered send is looked up at the broker (the Worker needs 20 s)
WORK_MARKER = ".signalmesh_tt_accept"
EXIT_REFUSED = 2
JOURNAL_LINES = 8                     # the reader's own default: how many matching lines `journal_lines` returns
JOURNAL_ALL_LINES = 40                # how many of MetaTrader's journal lines of THIS run the report shows: the last ones
JOURNAL_READ_MAX = 2_000_000          # bytes of one journal file that are read, counted from its end
JOURNAL_LINE_MAX = 200                # characters of one journal line that are printed
PASSWORD_TRIES = 3                    # how often the password is asked when it holds a control character

PASS, FAIL, NOT_RUN, NOT_KNOWN = "PASS", "FAIL", "NOT RUN", "NOT KNOWN"
STEP_NAMES = {1: "environment", 2: "own terminal", 3: "authentication", 4: "market data",
              5: "disconnect and automatic reconnection", 6: "DEMO order lifecycle",
              7: "live account, monitoring only", 8: "secrets"}
RUN_ORDER = "R1 R2 R3 R4 R6 R7 R5 R8"


class Refused(Exception):
    """The run does not start. Raised before any terminal is copied or started."""


class OrderBlocked(RuntimeError):
    """`order_send` / `order_check` was stopped by this tool. Nothing reached the terminal."""


class NotOurTerminal(RuntimeError):
    """`initialize` was asked for a program that is not this run's own terminal copy."""


# --- small helpers ----------------------------------------------------------------------------------------------------
def mode_of(module: Any) -> str:
    """REAL only when the module IS the MetaTrader5 package. Everything else is SIMULATED.

    The word REAL has to be earned: the made-up broker, a wrapper around it, or a module nobody knows all read
    SIMULATED, so a report can never call a made-up answer a broker's answer.
    """
    made_up = (hasattr(module, "SIM_COMPANY") or hasattr(module, "broker")
               or "SIMULATED" in str(getattr(module, "__version__", "")))
    return REAL_MODE if getattr(module, "__name__", "") == "MetaTrader5" and not made_up else SIM_MODE


def mode_word(raw: Any) -> str:
    """`account_info().trade_mode` as a word. Only a whole number is the broker's word; the rest is NOT KNOWN."""
    if raw is None or isinstance(raw, (bool, str, float)):
        return NOT_KNOWN
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return NOT_KNOWN
    return {0: "DEMO", 1: "CONTEST", 2: "REAL"}.get(value, NOT_KNOWN)


def mask_login(login: Any) -> str:
    """`*****417`: the last three digits. The two bot logins are already written in the documents and stay whole."""
    text = str(login)
    if text in BOT_LOGINS:
        return text
    return "*" * max(0, len(text) - 3) + text[-3:] if len(text) > 3 else "***"


def utc_text(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def server_text(ts: Any) -> str:
    """A broker SERVER second as the wall clock it is. It is never called UTC: it is not."""
    try:
        return datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError, OverflowError, OSError):
        return NOT_KNOWN


def _plain(path: Any) -> str:
    """A path as lower-case text without spaces, dashes or underscores: `C:\\MT5 Real` reads like `c:\\mt5_real`."""
    return re.sub(r"[\s_\-]", "", os.path.normcase(str(path)).lower())


def _inside(child: Path, parent: Path) -> bool:
    a, b = os.path.normcase(str(child)), os.path.normcase(str(parent))
    try:
        return os.path.commonpath([a, b]) == b
    except ValueError:
        return False


def check_folders(template: str | os.PathLike, work: str | os.PathLike) -> tuple[Path, Path]:
    """The resolved (template, work), or Refused. Nothing is created, copied or started before this passes.

    The box also runs MetaTrader installs that are not ours, one of them with real money. So the work folder must
    be a folder of this tool's own (empty, or carrying its marker), it must not touch the template, and neither
    path may name the real-money install.
    """
    try:
        t, w = Path(template).resolve(), Path(work).resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        raise Refused(f"a folder cannot be resolved ({type(exc).__name__})") from None
    for name, p in (("--template", t), ("--work", w)):
        if "mt5real" in _plain(p):
            raise Refused(f"{name} names the real-money MetaTrader (mt5_real). This tool never goes there.")
    if w.parent == w:
        raise Refused("--work is the root of a drive. Give it a folder of its own.")
    if _inside(w, t):
        raise Refused("--work is the template folder or inside it. The template must stay a clean copy.")
    if _inside(t, w):
        raise Refused("--template is inside --work. They must be two separate folders.")
    for folder in (w, *w.parents):
        if (folder / core.TERMINAL_EXE).exists():
            raise Refused("--work is inside a MetaTrader folder (terminal64.exe is beside it). Give it a folder of "
                          "its own.")
    if w.exists():
        if not w.is_dir():
            raise Refused("--work is a file, not a folder.")
        if any(w.iterdir()) and not (w / WORK_MARKER).is_file():
            raise Refused("--work is not empty and was not made by this tool. Give it an empty folder.")
    return t, w


def terminal_process_count(exe: Path, terminals_dir: Path, run: Callable[..., Any] = subprocess.run,
                           windows: bool | None = None) -> int | None:
    """How many terminal64.exe run from EXACTLY `exe` (Windows only). None = NOT KNOWN, never 0.

    The same rule as `tt_bridge.stop_terminal_process`: only inside our own folder, matched on the whole path. It
    only looks; ending a terminal stays with the production function.
    """
    if not (os.name == "nt" if windows is None else windows):
        return None
    try:
        real = ensure_inside(exe, terminals_dir)
    except PathRefused:
        return None
    script = ("@(Get-Process -Name terminal64 -ErrorAction SilentlyContinue | "
              "Where-Object { $_.Path -eq $env:TT_BRIDGE_KILL_PATH }).Count")
    try:
        done = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                   env={**os.environ, "TT_BRIDGE_KILL_PATH": str(real)}, capture_output=True, timeout=30, text=True)
        return int(str(done.stdout).strip())
    except Exception:
        return None


_SERVER_RE = re.compile(r"[A-Za-z][A-Za-z0-9]{2,24}(?:-[A-Za-z0-9]{1,12}){1,3}")


def readable_server_names(config_dir: Path, typed: str) -> list[str] | None:
    """APPROXIMATE: server-like names readable as text in the terminal copy's `config` folder, or None.

    MetaTrader gives a program no list of servers. Its own files may hold some names as text; they are only shown
    when they begin like the name that was typed, so nothing else of those files can reach the report.
    """
    stem = re.split(r"[-_ ]", typed.strip())[0].lower()[:8]
    if len(stem) < 3 or not config_dir.is_dir():
        return None
    found: set[str] = set()
    try:
        files = [p for p in sorted(config_dir.rglob("*")) if p.is_file()][:200]
    except OSError:
        return None
    for p in files:
        try:
            if p.stat().st_size > 4_000_000:
                continue
            data = p.read_bytes()
        except OSError:
            continue
        for enc in ("utf-16-le", "latin-1"):
            for m in _SERVER_RE.finditer(data.decode(enc, errors="ignore")):
                if m.group(0).lower().startswith(stem):
                    found.add(m.group(0))
    return sorted(found)[:12]


# --- asking OUR terminal to close (only after a refused login, so that it writes its journal) --------------------------
POLITE_CLOSE_WAIT_S = 12
POLITE_CLOSE_SCRIPT = (
    "$p=@(Get-Process -Name terminal64 -ErrorAction SilentlyContinue | "
    "Where-Object { $_.Path -and ($_.Path -eq $env:TT_ACCEPT_CLOSE_PATH) }); "
    "foreach($x in $p){ [void]$x.CloseMainWindow() }; $n=0; "
    "while($n -lt " + str(POLITE_CLOSE_WAIT_S * 2) + " -and @($p | Where-Object { -not $_.HasExited }).Count){ "
    "Start-Sleep -Milliseconds 500; $n++ }; @($p | Where-Object { -not $_.HasExited }).Count")


def close_terminal_politely(exe: Path, terminals_dir: Path, run: Callable[..., Any] = subprocess.run,
                            windows: bool | None = None) -> int | None:
    """Ask the terminal64.exe at EXACTLY `exe` to close itself and wait a little. Returns how many still run
    (0 = it closed), or None = NOT KNOWN.

    MetaTrader keeps its journal in memory and writes it to the file when it closes; a terminal that is ended by
    force may never write why it refused a login (seen 29 Dec 2026: four refusals and not one reason). So after a
    refused login it is ASKED first (a window message, as if its window were closed), and only then ended the
    production way. The same rule as everywhere: only inside our own folder, matched on the whole path, the path in
    an environment variable. A terminal that shows a dialog may not answer; the forced end follows in any case.
    """
    if not (os.name == "nt" if windows is None else windows):
        return None
    try:
        real = ensure_inside(exe, terminals_dir)
    except PathRefused:
        return None
    try:
        done = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", POLITE_CLOSE_SCRIPT],
                   env={**os.environ, "TT_ACCEPT_CLOSE_PATH": str(real)}, capture_output=True,
                   timeout=POLITE_CLOSE_WAIT_S + 30, text=True)
        return int(str(done.stdout).strip().splitlines()[-1])
    except Exception:
        return None


# --- MetaTrader's own journal (read only when a login was refused) ----------------------------------------------------
_JOURNAL_NAME = re.compile(r"\d{8}\.log", re.IGNORECASE)                 # logs\YYYYMMDD.log, one file a day
_JOURNAL_WORDS = re.compile(r"authoriz|login|connect|server|failed|invalid", re.IGNORECASE)
_DIGIT_RUN = re.compile(r"\d{6,}")


def journal_sizes(logs_dir: Path) -> dict[str, int]:
    """How long each day journal in `logs_dir` is NOW. Taken right after the template was copied, so that only what
    this run's own terminal wrote is ever read: the template may hold lines of another day and another start."""
    sizes: dict[str, int] = {}
    try:
        for p in logs_dir.iterdir():
            if _JOURNAL_NAME.fullmatch(p.name) and p.is_file():
                sizes[p.name] = p.stat().st_size
    except OSError:
        pass
    return sizes


def _journal_new_text(path: Path, base: int) -> str:
    """What was appended to one journal file after byte `base`, as text. MetaTrader writes UTF-16."""
    with open(path, "rb") as fh:
        head = fh.read(2)
        size = fh.seek(0, os.SEEK_END)
        start = base if 0 <= base <= size else 0
        cut = size - start > JOURNAL_READ_MAX
        if cut:
            start = size - JOURNAL_READ_MAX
        if head in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in head:
            encoding = "utf-16-be" if head == b"\xfe\xff" or head[:1] == b"\x00" else "utf-16-le"
            start -= start % 2
        else:
            encoding = "utf-8"
        fh.seek(start)
        # (should a file that is still being written be longer on disk than its text, the rest reads as U+0000)
        text = fh.read().decode(encoding, errors="replace").lstrip("\ufeff").replace("\x00", "")
    return text.split("\n", 1)[1] if cut and "\n" in text else text


def journal_lines(logs_dir: Path, base: dict[str, int], every: bool = False,
                  limit: int = JOURNAL_LINES) -> tuple[list[str] | None, int, str]:
    """(the last `limit` new lines, how many new lines there were, a reason). With `every` they are ALL new lines;
    without it only those that hold one of the words a failed login leaves. The list is None when it is NOT KNOWN:
    no journal file, or one that could not be read. The lines are RAW here: the caller takes the password, the
    login and every long number out before one is printed."""
    try:
        files = sorted(p for p in logs_dir.iterdir() if _JOURNAL_NAME.fullmatch(p.name) and p.is_file())
    except FileNotFoundError:
        return None, 0, "there is no logs folder in the terminal copy"
    except OSError as exc:
        return None, 0, f"its logs folder could not be read ({type(exc).__name__})"
    if not files:
        return None, 0, "there is no journal file in its logs folder"
    new: list[str] = []
    for p in files:                                # the name is the day: by name is by time
        try:
            text = _journal_new_text(p, base.get(p.name, 0))
        except OSError as exc:
            return None, 0, f"the journal file could not be read ({type(exc).__name__})"
        new.extend(line.strip() for line in text.splitlines() if line.strip())
    return [line for line in new if every or _JOURNAL_WORDS.search(line)][-max(1, int(limit)):], len(new), ""


def has_control_character(text: str) -> bool:
    """True when a typed password holds a control character: anything below U+0020, or U+007F.

    On Windows `getpass` reads key by key (`msvcrt.getwch`). Ctrl+V does not paste there: it arrives as ONE
    character, U+0016, and the password that goes to the broker is then not the one that was meant.
    """
    return any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in text)


# --- the last wall ----------------------------------------------------------------------------------------------------
class OrderWall:
    """The MetaTrader module as the Worker sees it in this run. Reads pass through; orders do not.

    WHY A PROXY AND NOT A FLAG. A flag is something the code has to remember to check. This object stands between
    the Worker and the terminal, so "a read-only run sends nothing" does not depend on any guard above it being
    right — including the Worker's own, which is what the run is there to test.
    - `order_send` and `order_check` RAISE unless `arm()` was called (only the `--orders` gate does that).
    - When armed, every single send is checked again: the broker calls the account DEMO NOW, it is the login of
      this run, the request is for the test's own symbol, not above the test's own volume, and it touches only
      tickets this run made. One new market order and one new pending order per run, no more.
    - `initialize` goes through only for this run's own terminal copy.
    """

    def __init__(self, real: Any, clock: Callable[[], float] = time.monotonic) -> None:
        self._real = real
        self._clock = clock
        self._exe: str | None = None
        self._armed: dict | None = None
        self.own_tickets: set[int] = set()
        self.reached = 0                      # order_send calls that reached the terminal
        self.blocked: list[str] = []          # order_send calls stopped here, with the reason
        self.checks_blocked = 0
        self.init_calls: list[dict] = []      # never holds a password
        self.shutdown_calls = 0

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)

    # -- which terminal ----------------------------------------------------------------------------------------------
    def expect(self, exe: Path) -> None:
        self._exe = os.path.normcase(str(Path(exe).resolve()))

    def initialize(self, *args: Any, **kwargs: Any) -> Any:
        path = kwargs.get("path", args[0] if args else None)
        try:
            ours = self._exe is not None and path is not None \
                and os.path.normcase(str(Path(path).resolve())) == self._exe
        except (OSError, RuntimeError, ValueError):
            ours = False
        call = {"ours": bool(ours), "ok": None, "seconds": None}
        self.init_calls.append(call)
        if not ours:
            call["ok"] = False
            raise NotOurTerminal("initialize was asked for a program that is not this run's own terminal copy")
        started = self._clock()
        try:
            ok = self._real.initialize(*args, **kwargs)
            call["ok"] = bool(ok)
            return ok
        finally:
            call["seconds"] = self._clock() - started

    def shutdown(self, *args: Any, **kwargs: Any) -> Any:
        self.shutdown_calls += 1
        return self._real.shutdown(*args, **kwargs)

    # -- orders ------------------------------------------------------------------------------------------------------
    def arm(self, *, login: int, symbol: str, max_volume: float) -> None:
        self._armed = {"login": int(login), "symbol": symbol, "max_volume": float(max_volume), "opens": 1,
                       "pendings": 1}

    def disarm(self) -> None:
        self._armed = None

    @property
    def armed(self) -> bool:
        return self._armed is not None

    def _why_not(self, request: Any) -> str | None:
        a = self._armed
        if a is None:
            return "this run may not send orders"
        if not isinstance(request, dict):
            return "the request is not an object"
        try:
            info = self._real.account_info()
        except Exception:
            info = None
        if info is None:
            return "the account cannot be read, so it is not known to be DEMO"
        if getattr(self._real, "ACCOUNT_TRADE_MODE_DEMO", None) != core.DEMO \
                or mode_word(getattr(info, "trade_mode", None)) != "DEMO":
            return "the broker does not call this account DEMO"
        login = getattr(info, "login", None)
        if isinstance(login, bool) or not isinstance(login, int) or login != a["login"]:
            return "the terminal answers for another login"
        if str(login) in BOT_LOGINS:
            return "this account is traded by a bot"
        symbol, volume = request.get("symbol"), request.get("volume")
        if symbol is not None and symbol != a["symbol"]:
            return "a symbol that is not the test's own"
        if volume is not None and (isinstance(volume, bool) or not isinstance(volume, (int, float))
                                   or not volume <= a["max_volume"] + 1e-9):
            return "a volume above the test's own"
        action = request.get("action")
        ticket = request.get("position") or request.get("order")
        if ticket:
            if isinstance(ticket, bool) or not isinstance(ticket, int) or ticket not in self.own_tickets:
                return "a ticket this run did not make"
        elif action == getattr(self._real, "TRADE_ACTION_DEAL", object()):
            if a["opens"] <= 0:
                return "a second new market order (the test opens one)"
            a["opens"] -= 1
        elif action == getattr(self._real, "TRADE_ACTION_PENDING", object()):
            if a["pendings"] <= 0:
                return "a second new pending order (the test places one)"
            a["pendings"] -= 1
        else:
            return "a request this test does not use"
        return None

    def order_send(self, request: Any) -> Any:
        why = self._why_not(request)
        if why is not None:
            self.blocked.append(why)
            raise OrderBlocked(why)
        self.reached += 1
        return self._real.order_send(request)

    def order_check(self, request: Any) -> Any:
        if self._armed is None:
            self.checks_blocked += 1
            raise OrderBlocked("this run may not send orders")
        return self._real.order_check(request)


# --- the platform's doors, in this process ----------------------------------------------------------------------------
class Doors:
    """What the platform would answer. Every body is passed through JSON, as it would be on the wire."""

    def __init__(self) -> None:
        self.base: dict[str, Any] = {"ok": True, "now": "", "desired": "connected", "cred_revision": 1, "fast": True,
                                     "watch": [], "chart": None, "history_from": 0, "commands": [], "unresolved": []}
        self.queue: list[dict] = []
        self.states: deque[dict] = deque(maxlen=8)     # they hold the holder's name and balances: memory only
        self.state_count = 0
        self.results: list[dict] = []
        self.all_symbols: list[str] | None = None

    def post(self, door: str, body: dict) -> dict:
        body = json.loads(json.dumps(body, allow_nan=False, default=str))
        if door == "state":
            self.states.append(body)
            self.state_count += 1
            if isinstance(body.get("all_symbols"), list):
                self.all_symbols = [str(s) for s in body["all_symbols"]]
            return {**self.base, **(self.queue.pop(0) if self.queue else {})}
        if door == "result":
            self.results.append(body)
        return {"ok": True, "status": "stored"}


# --- the report -------------------------------------------------------------------------------------------------------
_WIN_PATH = re.compile(r"[A-Za-z]:\\+[^\s\"',)]+")
_POSIX_PATH = re.compile(r"(?<![\w<>.])/(?:[\w.\-]+/)+[\w.\-]+")


class Scrub:
    """The last filter of every report line: the password, the whole login, and any path outside the work folder."""

    def __init__(self) -> None:
        self._swap: list[tuple[re.Pattern, str]] = []
        self._free: list[tuple[re.Pattern, str]] = []
        self._secrets: list[str] = []

    def secret(self, text: str | None) -> None:
        """A password. Kept HERE as well as in the bridge's SECRETS: a Worker that ends takes its password out of
        SECRETS, and the report is written after the Worker has ended."""
        if text and text not in self._secrets:
            self._secrets.append(text)
            self._secrets.sort(key=len, reverse=True)

    def forget(self) -> None:
        self._secrets.clear()

    def hide(self, text: Any, shown: str, *, free_only: bool = False) -> None:
        text = str(text or "")
        if len(text) >= 3:
            (self._free if free_only else self._swap).append((re.compile(re.escape(text), re.IGNORECASE), shown))

    def hide_path(self, path: Path, shown: str) -> None:
        raw = str(path)
        for form in {raw, raw.replace("\\", "\\\\"), raw.replace("\\", "/")}:
            self.hide(form, shown)
        self._swap.sort(key=lambda pair: -len(pair[0].pattern))

    def __call__(self, text: str) -> str:
        text = SECRETS.scrub(text)
        for secret in self._secrets:
            text = text.replace(secret, "***")
        for pattern, shown in self._swap:
            text = pattern.sub(lambda _m, s=shown: s, text)
        text = _WIN_PATH.sub("(a path outside the work folder)", text)
        return _POSIX_PATH.sub("(a path outside the work folder)", text)

    def free(self, text: Any, limit: int = 160) -> str:
        """Words that came from the terminal or the broker: also without this machine's name and the holder's."""
        out = " ".join(str(text if text is not None else "").split())
        for pattern, shown in self._free:
            out = pattern.sub(lambda _m, s=shown: s, out)
        return self(out)[:limit]


class _ScrubFilter(logging.Filter):
    def __init__(self, scrub: Scrub) -> None:
        super().__init__()
        self._scrub = scrub

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg, record.args = self._scrub.free(record.getMessage(), limit=600), ()
        return True


class Step:
    def __init__(self, n: int) -> None:
        self.n, self.name = n, STEP_NAMES[n]
        self.verdict: str | None = None
        self.head = ""
        self.body: list[tuple[int, str]] = []
        self.at: str | None = None

    def add(self, text: str, indent: int = 1) -> None:
        self.body.append((indent, text))

    def done(self, verdict: str, head: str) -> None:
        self.verdict, self.head = verdict, head


# --- the run ----------------------------------------------------------------------------------------------------------
class Acceptance:
    """One acceptance run. `run()` returns the exit code; the report is in `self.text` and in the work folder."""

    def __init__(self, *, args: argparse.Namespace, mt5: Any, login: str, password: str, template: Path, work: Path,
                 ask: Callable[[str], str], out: Any, err: Any, clock: Callable[[], float] = time.monotonic,
                 wall: Callable[[], float] = time.time, sleep: Callable[[float], None] = time.sleep,
                 stop_terminal: Callable[[Path, Path], None] | None = None,
                 process_count: Callable[[Path, Path], int | None] | None = None,
                 polite_close: Callable[[Path, Path], int | None] | None = None,
                 box_stop_file: str | os.PathLike | None = None, started: float | None = None,
                 first_line_printed: bool = False) -> None:
        self.args = args
        self.raw = mt5
        self.mode = mode_of(mt5)
        self.sim = self.mode == SIM_MODE
        self.login = str(login).strip()
        self._password: str | None = password
        SECRETS.add(password)
        self.template, self.work = template, work
        self.tdir = work / "accounts"
        self.ask, self.out, self.err = ask, out, err
        self.clock, self.wallclock, self.sleep = clock, wall, sleep
        self.stop_terminal = stop_terminal or bridge.stop_terminal_process
        self.process_count = process_count or terminal_process_count
        self.polite_close = polite_close or close_terminal_politely
        self._polite_left: int | None = None
        self._polite_asked = False
        self.box_stop_file = str(box_stop_file or bridge.DEFAULTS["global_stop_file"])
        self.symbol = str(args.symbol)
        self.started = wall() if started is None else started
        self.stamp = datetime.fromtimestamp(self.started, tz=timezone.utc).strftime("%Y%m%d-%H%M%S")
        self.report_path = work / f"accept_report_{self.stamp}.txt"
        self.journal_path = work / "journal" / f"accept_{self.stamp}.jsonl"
        self.log_path = work / f"accept_worker_{self.stamp}.log"
        self.own_stop = work / "ACCEPT_GLOBAL_STOP"
        self.first_line = f"== ACCEPT start {utc_text(self.started)} — {self.mode} =="
        self._first_line_printed = first_line_printed

        self.scrub = Scrub()
        self.scrub.secret(password)
        if self.login not in BOT_LOGINS:
            self.scrub.hide(self.login, mask_login(self.login))
        self.scrub.hide_path(self.work, "<work>")
        self.scrub.hide_path(self.template, "<template>")
        for name in {socket.gethostname(), _platform.node(), os.environ.get("COMPUTERNAME", "")}:
            if len(name) >= 4:
                self.scrub.hide(name, "(this machine)", free_only=True)

        self.wall = OrderWall(mt5, clock)
        self.doors = Doors()
        self.steps = {n: Step(n) for n in STEP_NAMES}
        self.cur: Step | None = None
        self.worker: Worker | None = None
        self.exe: Path | None = None
        self.sup: Any = None
        self.status_log: list[tuple[float, str, str]] = []
        self._wait = 1.0
        self.rules: dict[str, dict] = {}
        self.fresh: set[str] = set()
        self.account_word = NOT_KNOWN
        self.term_trade_allowed: bool | None = None
        # the order test's own memory
        self.cmds: list[dict] = []
        self.answers: dict[int, dict] = {}
        self.made_positions: set[int] = set()
        self.made_orders: set[int] = set()
        self.made_deals: set[int] = set()
        self.made_hist: set[int] = set()
        self._seq = 0
        self._id_base = int(datetime.fromtimestamp(self.started, tz=timezone.utc).strftime("%y%m%d%H%M%S")) * 100
        self.leftovers: list[str] = []
        self.wlog = logging.getLogger(f"tt_bridge.accept.{self.stamp}.{id(self)}")
        self._log_handler: logging.Handler | None = None
        self.text = ""
        self.raw_hits = 0
        self._subs: list[tuple[int, str, bool | None, str]] = []
        self._r6_reached0 = 0
        self._r6_blocked0 = 0
        self._r8_own = (0, 0, 0)
        self._journal_step: int | None = None    # 3 = a refused login, 2 = it started and did not connect; None = no journal
        self._journal_base: dict[str, int] = {}

    # -- talking -----------------------------------------------------------------------------------------------------
    def say(self, text: str) -> None:
        """Progress for the person at the console (stderr). The report itself goes to stdout at the end."""
        try:
            self.err.write(self.scrub(text) + "\n")
            self.err.flush()
        except Exception:
            pass

    def _dot(self) -> None:
        try:
            self.err.write(".")
            self.err.flush()
        except Exception:
            pass

    def _pause(self, seconds: float) -> None:
        self._dot()
        self.sleep(max(0.0, float(seconds)))

    def _begin(self, n: int) -> Step:
        self.cur = self.steps[n]
        self.cur.at = utc_text(self.wallclock())
        self.say(f"\nR{n} {self.cur.name} ...")
        return self.cur

    def _rel(self, path: Any) -> str:
        """A path as `<work>\\...`, or words. An absolute path outside the work folder is never printed."""
        try:
            rel = Path(str(path)).resolve().relative_to(self.work)
        except (OSError, RuntimeError, ValueError):
            return "(a folder outside the work folder: not printed)"
        return "<work>" + (os.sep + str(rel) if str(rel) != "." else "")

    # -- the terminal ------------------------------------------------------------------------------------------------
    def _read(self, name: str, *a: Any, **kw: Any) -> Any:
        """One read through the wall. A read that raises is a read that failed: None."""
        try:
            return getattr(self.wall, name)(*a, **kw)
        except Exception:
            return None

    def _on_status(self, status: str, detail: str) -> None:
        self.status_log.append((self.clock(), status, detail))

    def _stat(self, path: Any) -> Any:
        """The Worker's stop check, on TWO files: the box's own stop file first, then this run's test file.
        An unreadable box file raises, and the Worker reads that as "engaged" for new orders — never for closes."""
        try:
            return os.stat(self.box_stop_file)
        except FileNotFoundError:
            pass
        return os.stat(path)

    def _make_worker(self, password: str) -> Worker:
        assert self.exe is not None
        return Worker(mt5=self.wall, post=self.doors.post, account_id=ACCOUNT_ID, login=self.login,
                      server=str(self.args.server), password=password, cred_revision=1, terminal_path=self.exe,
                      terminals_dir=self.tdir, journal=Journal(self.journal_path), max_lot=ACCEPT_MAX_LOT,
                      stop_file=self.own_stop, clock=self.clock, wall=self.wallclock, stat=self._stat, log=self.wlog,
                      on_status=self._on_status, sleep=self._pause)

    def _cycle(self, **reply: Any) -> dict | None:
        """One `Worker.step()`. Returns the state message it posted (what the platform would have received)."""
        assert self.worker is not None
        if reply:
            self.doors.queue.append(reply)
        before = self.doors.state_count
        wait = self.worker.step()
        self._wait = 1.0 if wait is None else max(0.25, float(wait))
        return self.doors.states[-1] if self.doors.state_count > before else None

    def _end_terminal(self) -> None:
        """End OUR terminal64.exe the production way (exact path, only inside our folder)."""
        if self.exe is None:
            return
        self.stop_terminal(self.exe, self.tdir)
        if self.sim and hasattr(self.raw, "broker"):
            # There is no process to end beside a made-up broker. It is told to stop answering, which is what the
            # Worker sees when a real terminal dies. The report says SIMULATED on that line.
            self.raw.broker().initialized = False

    def _processes(self) -> int | None:
        return None if self.exe is None else self.process_count(self.exe, self.tdir)

    @staticmethod
    def _count_word(n: int | None) -> str:
        return NOT_KNOWN if n is None else str(n)

    # -- R1 ----------------------------------------------------------------------------------------------------------
    def r1(self) -> None:
        st = self._begin(1)
        py = sys.version_info
        pkg = str(getattr(self.raw, "__version__", None) or bridge.mt5_package_version() or NOT_KNOWN)
        crypto = importlib.util.find_spec("cryptography") is not None
        st.add(f"Python {py.major}.{py.minor}.{py.micro} ({_platform.architecture()[0]}) on "
               f"{_platform.system()} {_platform.release()}")
        st.add(f"MetaTrader5 package: {'fake_mt5 (the made-up broker), version ' if self.sim else ''}{pkg}")
        st.add(f"cryptography package: {'present' if crypto else 'not present (not needed by this run)'}")
        st.add(f"bridge code: tt_bridge_core {core.VERSION}; the Worker's max_lot in this run: {ACCEPT_MAX_LOT}")
        st.add(f"MODE: {self.mode}")
        if py < (3, 10):
            st.done(FAIL, "Python is older than 3.10")
        else:
            st.done(PASS, f"Python {py.major}.{py.minor}.{py.micro}, {_platform.system()}, MetaTrader5 package {pkg}, "
                          f"mode {self.mode}")

    # -- R2 + R3 -----------------------------------------------------------------------------------------------------
    def _prepare(self, st: Step) -> bool:
        """The terminal copy, made by the supervisor's own code. False (and a FAIL) when there is none."""
        cfg = bridge.Config(path=self.work / "accept_config.json", platform="https://not-used.invalid", name="accept",
                            terminals_dir=self.tdir, template_dir=self.template, max_lot=ACCEPT_MAX_LOT,
                            global_stop_file=str(self.own_stop), wipe_terminal_on_disconnect=True)

        def never(*_a: Any, **_k: Any) -> Any:
            raise RuntimeError("the acceptance run has no platform and starts no worker process")

        self.sup = bridge.Supervisor(cfg=cfg, private_key=None, post=never, spawn=never, clock=self.clock,
                                     stop_terminal=self.stop_terminal, is_simulated=self.sim)
        folder = self.tdir / str(ACCOUNT_ID)
        if folder.exists():
            if not (folder / bridge.MARKER).is_file():
                st.done(FAIL, "the folder <work>" + os.sep + f"accounts{os.sep}{ACCOUNT_ID} exists and was not made by "
                              "this tool: nothing was touched")
                return False
            self.sup._wipe(str(ACCOUNT_ID))        # an older copy holds an older login: production wipe, then a new copy
            if folder.exists():
                st.done(FAIL, "the terminal copy of an earlier run could not be removed (files in use?)")
                return False
            st.add("the terminal copy of an earlier run was removed first (production wipe)")
        if self.sim:
            st.add("template: SIMULATED - there is no MetaTrader here. An empty folder stands in for the copy.")
        else:
            if not (self.template / core.TERMINAL_EXE).is_file():
                st.done(FAIL, "no template: terminal64.exe is not in the --template folder (README: the template)")
                return False
            running = self.process_count(self.template / core.TERMINAL_EXE, self.template)
            if running:
                st.done(FAIL, "a terminal is RUNNING from the template folder: it is not a clean template. Close it.")
                return False
            st.add(f"template: found (terminal64.exe is there); terminals running from it now: "
                   f"{self._count_word(running)}")
        self.say("   copying the template (this can take a minute) ...")
        t0 = self.clock()
        try:
            exe = self.sup.prepare_terminal(ACCOUNT_ID)
        except bridge.NoTerminal as exc:
            st.done(FAIL, f"the template could not be copied: {self.scrub.free(exc)}")
            return False
        took = self.clock() - t0
        files = size = 0
        try:
            for p in folder.rglob("*"):
                if p.is_file():
                    files, size = files + 1, size + p.stat().st_size
        except OSError:
            pass
        st.add(f"copied by the supervisor's own code to {self._rel(folder)}: {files} files, {size / 1e6:.1f} MB, "
               f"{took:.1f} s; marker file present: {'yes' if (folder / bridge.MARKER).is_file() else 'NO'}")
        try:
            ensure_inside(exe, self.tdir)
            ensure_inside(exe, self.work)
        except PathRefused:
            st.done(FAIL, "the path guard refused the copy's own executable")
            return False
        st.add(f"path guard (ensure_inside): passed for {self._rel(exe)}")
        if not self.sim:
            self._journal_base = journal_sizes(folder / "logs")     # before the terminal is started
        self.exe = exe
        self.wall.expect(exe)
        return True

    def _open_log(self) -> None:
        handler = logging.FileHandler(self.log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        handler.addFilter(SECRETS)
        handler.addFilter(_ScrubFilter(self.scrub))
        self.wlog.setLevel(logging.INFO)
        self.wlog.propagate = False
        self.wlog.addHandler(handler)
        self._log_handler = handler

    def _wrong_password(self, st3: Step) -> bool:
        """ONE login with a random password. True when the broker refused it, as it must."""
        made_up = "wrong-" + _secrets.token_urlsafe(12)
        while made_up == self._password:
            made_up = "wrong-" + _secrets.token_urlsafe(12)
        SECRETS.add(made_up)
        self.scrub.secret(made_up)
        probe = self._make_worker(made_up)
        before = len(self.wall.init_calls)
        try:
            probe.step()
            status, detail = probe.status, probe.detail
        finally:
            probe.end("the wrong-password attempt is over")
            SECRETS.discard(made_up)
        tries = len(self.wall.init_calls) - before
        ok = status == "login_failed" and tries == 1
        st3.add(f"wrong password (ONE attempt, a random password, never the real one): status {status}; "
                f"the terminal's words: {self.scrub.free(detail) or '(none)'}")
        if status == "connected":
            st3.add("THE BROKER ACCEPTED A RANDOM PASSWORD. This must be understood before anything else.")
        elif not ok:
            st3.add("expected status login_failed after one attempt: NOT what was seen")
        return ok

    def connect(self) -> bool:
        """R2 and R3. True when the Worker is connected to this run's own terminal as this login."""
        st2 = self._begin(2)
        self.work.mkdir(parents=True, exist_ok=True)
        (self.work / WORK_MARKER).write_text("made by tt_accept.py\n", encoding="utf-8")
        self._open_log()
        try:
            self.own_stop.unlink()
            st2.add("a test stop file left by an earlier run was removed")
        except FileNotFoundError:
            pass
        if not self._prepare(st2):
            return False
        st3 = self.steps[3]
        wrong_ok: bool | None = None
        if self.args.wrong_password:
            self.say("   one login with a random password ...")
            wrong_ok = self._wrong_password(st3)
        self.say("   starting the terminal copy and logging in (up to 60 s) ...")
        self.worker = self._make_worker(self._password or "")
        first = len(self.wall.init_calls)
        self._cycle()
        w = self.worker
        if w.status == "error" and w.detail.startswith("initialize failed"):
            # Not a refused login: the terminal did not come up in time (a first start can be slow). ONE more try,
            # after the Worker's own wait. A refused login is never tried again here: brokers lock accounts.
            st2.add(f"first start failed: {self.scrub.free(w.detail)}. One more try after the Worker's own wait.")
            t0 = self.clock()
            while len(self.wall.init_calls) == first + 1 and self.clock() - t0 < 45.0:
                self._pause(self._wait)
                self._cycle()
        calls = self.wall.init_calls[first:]
        last = calls[-1] if calls else None
        secs = "NOT KNOWN" if not last or last["seconds"] is None else f"{last['seconds']:.1f} s"
        st2.add(f"initialize (path = our copy, portable): {len(calls)} attempt(s); the last returned "
                f"{'TRUE' if last and last['ok'] else 'FALSE'} in {secs}")
        st3.at = utc_text(self.wallclock())
        if w.status != "connected":
            words = self.scrub.free(w.detail) or "(no words)"
            if w.status == "login_failed":
                self._journal_step = 3          # MetaTrader's own journal goes into R3 before the copy is removed
                st2.done(NOT_KNOWN, "the terminal started, but the login was refused, so the terminal could not be read")
                st3.done(FAIL, f"login {mask_login(self.login)} was REFUSED: {words}")
            else:
                # It was started and is not connected (29 Dec 2026, 20:32 UTC: `initialize` TRUE, then no match on
                # the account). What MetaTrader wrote in that time goes into R2: without it the reason is lost
                # with the copy, as it was that day.
                self._journal_step = 2
                st2.done(FAIL, f"the Worker is not connected: status {w.status}: {words}")
                st3.done(NOT_RUN, "the terminal is not connected")
            return False
        reads, took = getattr(w, "account_reads", None), getattr(w, "account_wait_s", None)
        if isinstance(reads, int) and reads >= 1:
            st2.add(f"the account answered as this login at read {reads} "
                    + ("(no wait)" if reads == 1 else f"({float(took or 0.0):.1f} s after initialize returned: it was "
                                                      f"NOT readable at once)"))

        # -- R2: which terminal answered --------------------------------------------------------------------------
        ver = self._read("version")
        if isinstance(ver, (tuple, list)) and len(ver) >= 3:
            st2.add(f"terminal version {ver[0]}, build {ver[1]}, released {self.scrub.free(ver[2], 40)}")
        else:
            st2.add(f"terminal version: {NOT_KNOWN}")
        ti = self._read("terminal_info")
        g = lambda n: getattr(ti, n, None) if ti is not None else None     # noqa: E731
        conn = (self.doors.states[-1].get("conn") or {}) if self.doors.states else {}
        self.term_trade_allowed = None if g("trade_allowed") is None else bool(g("trade_allowed"))
        st2.add(f"terminal_info: connected {self._yn(g('connected'))}; name {self.scrub.free(g('name'), 60) or NOT_KNOWN}; "
                f"company {self.scrub.free(g('company'), 60) or NOT_KNOWN}")
        st2.add(f"trade_allowed (the option 'Allow algorithmic trading'): {self._yn(g('trade_allowed'))}; "
                f"tradeapi_disabled: {self._yn(g('tradeapi_disabled'))}")
        if self.term_trade_allowed is False:
            st2.add("'Allow algorithmic trading' is OFF in this copy. It means: the broker's answer to every order "
                    "will be 10027 (CLIENT_DISABLES_AT). Switch it on in the template, close it, run again.", 2)
        st2.add(f"ping_last as the terminal gives it: {g('ping_last') if g('ping_last') is not None else NOT_KNOWN}; "
                f"the Worker reports ping_ms {conn.get('ping_ms') if conn.get('ping_ms') is not None else NOT_KNOWN}")
        said, own = g("path"), self.exe.parent if self.exe else None
        try:
            same = isinstance(said, str) and bool(said.strip()) and own is not None and os.path.normcase(
                str(Path(said).resolve())).rstrip("\\/") == os.path.normcase(str(own)).rstrip("\\/")
        except (OSError, RuntimeError, ValueError):
            same = False
        build = ver[1] if isinstance(ver, (tuple, list)) and len(ver) > 1 else NOT_KNOWN
        st2.add(f"which terminal answered: it says it runs from {self._rel(said) if said else NOT_KNOWN}; this "
                f"account's own folder is {self._rel(own)}; the same folder: {'yes' if same else 'NO'}")
        st2.add("the Worker's own guard accepted it (status connected). Another folder, or no answer, disconnects.", 2)
        if not self.sim:
            st2.add(f"terminal64.exe processes running from our copy now: {self._count_word(self._processes())}")
        all_ours = all(c["ours"] for c in self.wall.init_calls)
        if ti is None or not g("connected") or not same or not all_ours:
            st2.done(FAIL, "the terminal answered, but it could not be shown to be our own connected copy")
        elif self.term_trade_allowed is False and not self.args.live_monitor:
            st2.done(FAIL, "our own terminal runs, but 'Allow algorithmic trading' is OFF in the copy: orders would be "
                           "answered 10027")
        else:
            st2.done(PASS, f"our own copy started in {secs}, build {build}, connected, trade_allowed "
                           f"{self._yn(g('trade_allowed'))}, the folder it names is ours")

        # -- R3: who we are at the broker ------------------------------------------------------------------------
        self.cur = st3
        state = self.doors.states[-1] if self.doors.states else {}
        acc = state.get("account")
        if not isinstance(acc, dict):
            self._cycle()
            acc = (self.doors.states[-1] if self.doors.states else {}).get("account")
        if not isinstance(acc, dict):
            st3.done(FAIL, "the login was accepted but the account could not be read")
            return False
        self.scrub.hide(acc.get("name"), "(the holder's name: not printed)", free_only=True)
        info = self._read("account_info")
        raw_mode = getattr(info, "trade_mode", None) if info is not None else None
        self.account_word = mode_word(raw_mode)
        st3.add(f"login {mask_login(self.login)}: ACCEPTED by the broker (the terminal answers as this login)")
        st3.add(f"server as the broker reports it: {self.scrub.free(acc.get('server'), 60) or NOT_KNOWN} "
                f"(typed: {self.scrub.free(self.args.server, 60)})")
        st3.add(f"company as the broker reports it: {self.scrub.free(acc.get('company'), 80) or NOT_KNOWN}")
        st3.add("+" + "-" * 62 + "+")
        st3.add("|" + f"THE BROKER SAYS THIS ACCOUNT IS:  >>> {self.account_word} <<<".center(62) + "|")
        st3.add("+" + "-" * 62 + "+")
        st3.add(f"(trade_mode as the broker gave it: {self.scrub.free(repr(raw_mode), 20)}; 0 DEMO, 1 CONTEST, 2 REAL. Anything "
                f"else, or nothing, is NOT KNOWN, and NOT KNOWN is not DEMO.)", 2)
        st3.add(f"currency {self.scrub.free(acc.get('currency'), 8) or NOT_KNOWN}; leverage "
                f"{acc.get('leverage') if acc.get('leverage') is not None else NOT_KNOWN}; balance read: "
                f"{'yes' if acc.get('balance') is not None else 'NO'} (the figure is not printed)")
        st3.add(f"account trade_allowed: {self._yn(acc.get('trade_allowed'))}; trade_expert: "
                f"{self._yn(acc.get('trade_expert'))}")
        st3.add("discovery: MetaTrader gives a program NO list of a broker's servers and no list of a person's "
                "accounts. What CAN be known:")
        st3.add(f"- the server name that was typed, {self.scrub.free(self.args.server, 60)}, was accepted by the "
                f"broker's login.", 2)
        names = None if self.sim else readable_server_names(self.exe.parent / "config", str(self.args.server))
        if names:
            st3.add("- APPROXIMATE (names readable as text in the copy's config folder; not a list from the broker): "
                    + ", ".join(self.scrub.free(n, 40) for n in names), 2)
        else:
            st3.add(f"- other server names in the copy's config folder: {NOT_KNOWN} "
                    f"({'SIMULATED: there is no config folder' if self.sim else 'none readable as text'})", 2)
        if str(self.login) in BOT_LOGINS:
            st3.add(f"this is the account the {BOT_LOGINS[self.login]} bot trades: this run only looks at it.")
        if wrong_ok is False:
            st3.done(FAIL, f"login {mask_login(self.login)} accepted, but the wrong-password attempt did not end as "
                           f"login_failed")
        else:
            st3.done(PASS, f"login {mask_login(self.login)} accepted; the broker says {self.account_word}; server "
                           f"{self.scrub.free(acc.get('server'), 40) or NOT_KNOWN}"
                           + ("; a random password was refused" if wrong_ok else ""))
        return True

    def _journal_into_report(self) -> None:
        """What MetaTrader itself wrote in this run, while the copy (and its journal) still exists.

        Into R3 after a refused login, into R2 when the terminal started and the Worker did not connect. ALL new
        lines of this run, the last JOURNAL_ALL_LINES of them: on 29 Dec 2026 the tool showed the 3 of 13 lines
        that held one of its words and the other 10 were removed with the copy. Every line passes the report's own
        filter first, and then every run of 6 or more digits goes too.
        """
        n = self._journal_step
        if n is None:
            return
        st = self.steps[n]
        why_not = "Why the login was refused" if n == 3 else "Why the terminal did not answer"
        if self.sim:
            st.add("MetaTrader's own journal: SIMULATED - there is no journal")
            return
        if self.exe is None:
            st.add(f"MetaTrader's own journal: {NOT_KNOWN} - there is no terminal copy")
            return
        logs = self.exe.parent / "logs"
        if self._polite_asked:
            how = {0: "it closed by itself", None: f"whether it closed is {NOT_KNOWN}"}.get(
                self._polite_left, "it did NOT close by itself (a dialog may have been open)")
            st.add(f"the terminal copy was asked to close before it was ended, so that it writes its journal: {how}")
        found, new, why = journal_lines(logs, self._journal_base, every=True, limit=JOURNAL_ALL_LINES)
        for _ in range(2):                       # a terminal that was just ended may hold its file a moment longer
            if found is not None or "could not be read" not in why:
                break
            self._pause(1.0)
            found, new, why = journal_lines(logs, self._journal_base, every=True, limit=JOURNAL_ALL_LINES)
        if found is None:
            st.add(f"MetaTrader's own journal in the terminal copy: {NOT_KNOWN} - {why}")
            return
        head = (f"MetaTrader's own journal in the terminal copy ({self._rel(logs)}), read before the copy was "
                f"removed: {new} new line(s) since the copy was made")
        if not found:
            st.add(f"{head}; none. {why_not} is {NOT_KNOWN} from the journal. MetaTrader may write its journal "
                   f"file late, so this does not say that nothing happened.")
            return
        left = new - len(found)
        st.add(f"{head}; " + (f"the last {len(found)} of them (the first {left} are not shown):" if left > 0
                              else "all of them:"))
        for line in found:
            st.add(_DIGIT_RUN.sub("*****", self.scrub.free(line, limit=4000))[:JOURNAL_LINE_MAX], 2)
        st.add("(MetaTrader's words. The password was taken out, the login is masked, and every run of 6 or more "
               "digits was taken out. The times in these lines are MetaTrader's own, not this tool's UTC.)", 2)

    @staticmethod
    def _yn(v: Any) -> str:
        return NOT_KNOWN if v is None else ("yes" if v else "NO")

    # -- R4 ----------------------------------------------------------------------------------------------------------
    def _similar(self, want: str) -> list[str]:
        """Names at this broker that hold the same letters. NAMES ONLY: nothing is chosen for anybody."""
        names = self.doors.all_symbols or []
        hit = [n for n in names if want.lower() in n.lower()]
        if not hit:
            digits = "".join(ch for ch in want if ch.isdigit())
            key = digits if len(digits) >= 2 else want[:3]
            hit = [n for n in names if key.lower() in n.lower()]
        return hit[:5]

    def r4(self) -> None:
        st = self._begin(4)
        watch = list(NINE) + ([self.symbol] if self.symbol not in NINE else [])
        self.doors.base["watch"] = watch
        self._cycle()                              # this reply carries the watch list
        state = self._cycle() or {}
        if isinstance(state.get("symbols"), dict):
            self.rules.update(state["symbols"])
        self.say(f"   waiting up to {int(QUOTE_WAIT_S)} s for a new tick on every symbol ")
        t0 = self.clock()
        quotes: dict[str, dict] = {}
        server_now = None
        while True:
            if isinstance(state.get("symbols"), dict):
                self.rules.update(state["symbols"])
            found = [s for s in watch if s in self.rules]
            if isinstance(state.get("quotes"), dict):
                quotes = state["quotes"]
                server_now = state.get("server_now")
            fresh = {s for s in found if (quotes.get(s) or {}).get("age_s") is not None}
            if (found and fresh == set(found)) or self.clock() - t0 >= QUOTE_WAIT_S:
                break
            self._pause(self._wait)
            state = self._cycle() or {}
        waited = self.clock() - t0
        self.fresh = fresh
        account_read = isinstance(state.get("account"), dict)
        positions_read, orders_read = isinstance(state.get("positions"), list), isinstance(state.get("orders"), list)
        acc = state.get("account") or {}
        st.add("Everything below came through the Worker's own state message: it is what the platform would get.")
        st.add(f"account read: {'yes' if account_read else 'NO'}; positions read: {'yes' if positions_read else 'NO'}; "
               f"pending orders read: {'yes' if orders_read else 'NO'}; balance read: "
               f"{'yes' if acc.get('balance') is not None else 'NO'} (currency "
               f"{self.scrub.free(acc.get('currency'), 8) or NOT_KNOWN})")
        st.add(f"the broker lists {len(self.doors.all_symbols) if self.doors.all_symbols is not None else NOT_KNOWN} "
               f"symbol names in all. The nine names the platform watches:")
        st.add(f"{'symbol':<8} {'found':<5} {'bid':>11} {'ask':>11} {'age_s':>9} {'spread_pt':>9} {'digits':>6} "
               f"{'vol_min':>7} {'vol_step':>8} {'stops':>5} {'fill':>4}")
        for sym in watch:
            r, q = self.rules.get(sym), quotes.get(sym) or {}
            if r is None:
                like = self._similar(sym)
                st.add(f"{sym:<8} NO    names at this broker with the same letters: "
                       f"{', '.join(self.scrub.free(n, 24) for n in like) if like else 'none'} "
                       f"(names only: nothing was chosen)")
                continue
            d = r.get("digits") if isinstance(r.get("digits"), int) else 5
            px = lambda v: NOT_KNOWN if v is None else f"{v:.{d}f}"                    # noqa: E731
            num = lambda v: NOT_KNOWN if v is None else f"{v:g}"                        # noqa: E731
            age = q.get("age_s")
            st.add(f"{sym:<8} {'yes':<5} {px(q.get('bid')):>11} {px(q.get('ask')):>11} "
                   f"{(NOT_KNOWN if age is None else f'{age:.1f}'):>9} {num(q.get('spread_points')):>9} "
                   f"{num(r.get('digits')):>6} {num(r.get('volume_min')):>7} {num(r.get('volume_step')):>8} "
                   f"{num(r.get('stops_level')):>5} {num(r.get('filling_mode')):>4}")
        st.add("age_s is counted by the Worker from the moment IT saw the quote change. Until then it is NOT KNOWN: "
               "the first quote after a login may be hours old.", 2)
        st.add("fill is the symbol's filling_mode bitmask as the broker gives it (1 FOK, 2 IOC, 3 both, 0 neither).", 2)
        silent = [s for s in found if s not in fresh]
        if silent:
            st.add(f"no new tick in {waited:.0f} s (market closed?): {', '.join(silent)}")

        # bars: one chart request per timeframe, as the platform asks when a chart is open
        self.say(f"\n   reading bars for {len(found)} symbols x {len(TIMEFRAMES)} timeframes ")
        bars: dict[tuple[str, str], tuple[int, int | None]] = {}
        todo = [(s, tf) for s in found for tf in TIMEFRAMES]
        for attempt in (1, 2):
            pending: tuple[str, str] | None = None
            for item in [*todo, None]:
                state = self._cycle(chart=None if item is None else {"symbol": item[0], "tf": item[1],
                                                                       "count": BARS_ASKED}) or {}
                got = state.get("bars")
                if pending is not None and isinstance(got, list) and got and isinstance(got[0], dict) \
                        and (got[0].get("symbol"), got[0].get("tf")) == pending and got[0].get("bars"):
                    rows = got[0]["bars"]
                    bars[pending] = (len(rows), max(int(r[0]) for r in rows))
                pending = item
                if isinstance(state.get("quotes"), dict):
                    quotes, server_now = state["quotes"], state.get("server_now")
                self._dot()
            todo = [it for it in todo if it not in bars]
            if not todo or attempt == 2:
                break
            self._pause(2.0)                        # a first read can come back empty while the terminal loads history
        st.add(f"bars ({BARS_ASKED} asked per timeframe). Bar times are the broker's SERVER clock exactly as "
               f"MetaTrader gave them. They are NOT UTC and nothing here shifts them.")
        st.add(f"{'symbol':<8} " + " ".join(f"{tf:>5}" for tf in TIMEFRAMES) + "   newest M1 bar (server clock)"
               "   newest H1 bar (server clock)")
        for sym in found:
            cells = " ".join(f"{(bars[(sym, tf)][0] if (sym, tf) in bars else 0):>5}" for tf in TIMEFRAMES)
            m1 = server_text(bars[(sym, "M1")][1]) if (sym, "M1") in bars else "none"
            h1 = server_text(bars[(sym, "H1")][1]) if (sym, "H1") in bars else "none"
            st.add(f"{sym:<8} {cells}   {m1:<28}   {h1}")
        with_bars = [s for s in found if (s, "M1") in bars and (s, "H1") in bars]

        # the broker's clock: what the Worker took it from
        if server_now is not None:
            near = [s for s in found if (quotes.get(s) or {}).get("time") is not None
                    and abs(int(quotes[s]["time"]) - int(server_now)) <= 2]
            witnesses = [s for s in near if s in fresh]
            offset = int(server_now) - int(self.wallclock())
            st.add(f"broker clock: the Worker's server_now is {server_now} = {server_text(server_now)} on the broker's "
                   f"server clock (the newest tick second of the watched symbols).")
            st.add(f"symbols whose newest tick carries that second (within 2 s): "
                   f"{', '.join(s + (' (24/7)' if s in ALWAYS_OPEN else '') for s in near) or 'none'}", 2)
            st.add(f"server clock minus this PC's UTC clock: {offset:+d} s (about {offset / 3600.0:+.1f} h), seen by "
                   f"{len(witnesses)} symbol(s) with a NEW tick"
                   + (f", one of them 24/7" if any(s in ALWAYS_OPEN for s in witnesses) else "")
                   + (". One witness cannot tell a clock from an old quote: with fewer than two the offset is "
                      "NOT KNOWN." if len(witnesses) < 2 else "."), 2)
        else:
            st.add(f"broker clock: server_now is {NOT_KNOWN} (no quote carried a time)")

        open_fresh = [s for s in ALWAYS_OPEN if s in fresh]
        other_fresh = [s for s in fresh if s not in ALWAYS_OPEN]
        head = (f"account read: {'yes' if account_read else 'NO'}; {len([s for s in NINE if s in self.rules])} of 9 "
                f"symbols found; new ticks on {len(fresh)}; bars on M1 and H1 for {len(with_bars)} symbols")
        if not account_read or not found:
            st.done(FAIL, head + (". None of the nine names exists at this broker." if account_read else ""))
        elif not with_bars:
            st.done(FAIL, head + ". No symbol gave bars on both M1 and H1.")
        elif open_fresh and other_fresh:
            st.done(PASS, head)
        else:
            missing = []
            if not open_fresh:
                missing.append(f"no new tick on a 24/7 symbol ({', '.join(ALWAYS_OPEN)})")
            if not other_fresh:
                missing.append("no new tick on any other symbol (market closed? weekend or holiday)")
            st.done(NOT_KNOWN, head + ". " + "; ".join(missing) + ". Run again while the markets are open.")

    # -- R6: the DEMO order lifecycle --------------------------------------------------------------------------------
    def _cmd(self, kind: str, **kw: Any) -> dict:
        """A command exactly as the platform sends it (`bridge_door`), with an id no other run has used."""
        self._seq += 1
        cid = self._id_base + self._seq
        cmd = {"id": cid, "tag": f"SM{cid}", "kind": kind, "symbol": None, "side": None, "order_type": None,
               "volume": None, "price": None, "stoplimit": None, "sl": None, "tp": None, "expire_minutes": None,
               "deviation": DEVIATION, "ticket": None, "magic": ACCEPT_MAGIC, "comment": f"SM{cid}",
               "ttl_s": COMMAND_TTL_S}
        cmd.update(kw)
        return cmd

    def _result_for(self, cid: int, start: int) -> dict | None:
        for res in reversed(self.doors.results[start:]):
            if res.get("command_id") == cid:
                return res
        return None

    def _send(self, cmd: dict) -> tuple[dict | None, float]:
        """Hand one command to the Worker through its normal `step()` path. Returns (its result, seconds).

        An unanswered send is `unknown`: the platform then lists it as unresolved and the Worker looks it up at the
        broker. The same is done here, for as long as the Worker needs to call it found or absent.
        """
        self.cmds.append(cmd)
        t0 = self.clock()
        start = len(self.doors.results)
        self._cycle(commands=[cmd])
        res = self._result_for(cmd["id"], start)
        while res is not None and res.get("outcome") == "unknown" and self.clock() - t0 < SETTLE_LIMIT_S:
            self._pause(core.UNRESOLVED_EVERY_S)
            start = len(self.doors.results)
            self._cycle(unresolved=[{"id": cmd["id"], "tag": cmd["tag"], "kind": cmd["kind"],
                                     "symbol": cmd.get("symbol"), "ticket": cmd.get("ticket")}])
            res = self._result_for(cmd["id"], start) or res
        if res is not None:
            self.answers[cmd["id"]] = res
            if res.get("deal"):
                self.made_deals.add(int(res["deal"]))
        return res, self.clock() - t0

    def _words(self, res: dict | None, secs: float) -> str:
        if res is None:
            return "NO RESULT came back from the Worker"
        parts = [str(res.get("outcome"))]
        if res.get("guard"):
            parts.append(f"guard {res['guard']}")
        if res.get("retcode") is not None:
            parts.append(f"retcode {res['retcode']} {res.get('retcode_name')}")
        for key in ("order", "deal", "price", "volume"):
            if res.get(key):
                parts.append(f"{key} {res[key]}")
        lat = res.get("latency_ms")
        parts.append(f"{secs:.2f} s" + (f" (the send itself {lat} ms)" if lat is not None else ""))
        if res.get("comment"):
            parts.append(f"words: {self.scrub.free(res['comment'], 90)}")
        return ", ".join(parts)

    @staticmethod
    def _filling(res: dict | None) -> str:
        """The filling mode the Worker chose for a request, as a word and as the number that was sent."""
        mode = ((res or {}).get("request") or {}).get("type_filling")
        return NOT_KNOWN if mode is None else f"{ {0: 'FOK', 1: 'IOC', 2: 'RETURN', 3: 'BOC'}.get(mode, '?')} ({mode})"

    def _position_of(self, res: dict) -> int | None:
        """The position an `open` made, found by the tickets the broker returned (never by a guess)."""
        keys = {int(res["order"])} if res.get("order") else set()
        if res.get("deal"):
            deals = self._read("history_deals_get", ticket=int(res["deal"]))
            for d in deals or ():
                if getattr(d, "position_id", None):
                    keys.add(int(d.position_id))
        for p in self._read("positions_get") or ():
            if int(getattr(p, "ticket", 0) or 0) in keys or int(getattr(p, "identifier", 0) or 0) in keys:
                return int(p.ticket)
        return None

    def _own(self, ticket: int, *, position: bool) -> None:
        (self.made_positions if position else self.made_orders).add(int(ticket))
        self.wall.own_tickets.add(int(ticket))

    def _orders_gate(self, st: Step) -> tuple[str | None, dict]:
        """(why the order test does not run, or None; the plan). Every condition is read now, from the broker."""
        plan: dict[str, Any] = {}
        if not self.args.orders:
            return "--orders was not asked: this was a run without orders", plan
        if self.args.live_monitor:
            return "--orders is never combined with --live-monitor", plan
        info = self._read("account_info")
        word = mode_word(getattr(info, "trade_mode", None)) if info is not None else NOT_KNOWN
        if getattr(self.raw, "ACCOUNT_TRADE_MODE_DEMO", None) != core.DEMO:
            return "the MetaTrader package and the bridge do not agree on the DEMO constant: no order is sent", plan
        if word != "DEMO":
            return (f"the broker says this account is {word}, not DEMO: no order is sent. NOT KNOWN is not DEMO, "
                    f"and a contest account is not DEMO."), plan
        login = getattr(info, "login", None)
        if isinstance(login, bool) or not isinstance(login, int) or login != int(self.login):
            return "the terminal answers for another login: no order is sent", plan
        if self.login in BOT_LOGINS:
            return (f"this account is traded by {BOT_LOGINS[self.login]}; the order test needs a demo account of "
                    f"its own"), plan
        try:
            os.stat(self.box_stop_file)
            return "the box's GLOBAL STOP file is present: no new order is sent while it is there", plan
        except FileNotFoundError:
            pass
        except OSError as exc:
            return f"the box's GLOBAL STOP file cannot be read ({type(exc).__name__}): that counts as present", plan
        if self.term_trade_allowed is not True:
            return ("'Allow algorithmic trading' is not ON in the terminal copy: every order would be answered "
                    "10027. Switch it on in the template and run again"), plan
        r = self.rules.get(self.symbol)
        if r is None:
            return f"the broker does not know {self.symbol}: choose --symbol from the names in R4", plan
        vmin, vstep, digits, point = r.get("volume_min"), r.get("volume_step"), r.get("digits"), r.get("point")
        if not vmin or not vstep or digits is None or not point:
            return f"the rules of {self.symbol} could not be read (volume_min, volume_step, digits, point)", plan
        volume = round(2.0 * float(vmin), 8)
        if abs(round(volume / vstep) * vstep - volume) > 1e-9:
            return f"2 x min volume ({volume:g}) is not on the symbol's volume step ({vstep:g}): not adjusted", plan
        if volume > ACCEPT_MAX_LOT + 1e-9 or volume > self.worker.max_lot + 1e-9:
            return (f"2 x min volume of {self.symbol} is {volume:g} lots: above this test's limit of "
                    f"{ACCEPT_MAX_LOT:g}. A volume is never changed to make a step pass; choose a smaller symbol"), plan
        if self.symbol not in self.fresh:
            return f"no new tick was seen on {self.symbol} (market closed?): no order is tried on an old price", plan
        for name, rows in (("position", self._read("positions_get")), ("pending order", self._read("orders_get"))):
            if rows is None:
                return f"the broker's {name}s could not be read", plan
            old = [int(x.ticket) for x in rows if getattr(x, "magic", None) == ACCEPT_MAGIC]
            if old:
                return (f"LEFT FROM AN EARLIER RUN: {name} {', '.join(map(str, old))} carries this tool's magic "
                        f"{ACCEPT_MAGIC}. Close it by hand first"), plan
        plan = {"vmin": float(vmin), "vstep": float(vstep), "volume": volume, "digits": int(digits),
                "point": float(point), "tick": float(r.get("tick_size") or point),
                "stops": int(r.get("stops_level") or 0)}
        self.say(f"\n   The broker says this account is DEMO. Login {mask_login(self.login)}, symbol {self.symbol}, "
                 f"{volume:g} lots, magic {ACCEPT_MAGIC}.")
        try:
            typed = self.ask(f"   Type the words {TYPED_WORDS} and press Enter to send the test orders "
                             f"(anything else: no order): ")
        except EOFError:
            typed = ""
        if str(typed).strip() != TYPED_WORDS:
            return f"the operator did not type the words {TYPED_WORDS}: no order was sent", {}
        return None, plan

    def r6(self) -> None:
        st = self._begin(6)
        why, plan = self._orders_gate(st)
        if why is not None:
            st.done(NOT_RUN, why)
            return
        sym, vmin, volume = self.symbol, plan["vmin"], plan["volume"]
        digits, point, tick_size, stops = plan["digits"], plan["point"], plan["tick"], plan["stops"]
        px = lambda x: round(round(x / tick_size) * tick_size, digits)                 # noqa: E731
        show = lambda x: NOT_KNOWN if x is None else f"{x:.{digits}f}"                  # noqa: E731
        self._subs = []
        sub = lambda n, title, ok, facts: self._subs.append((n, title, ok, facts))     # noqa: E731
        self._r6_reached0, self._r6_blocked0 = self.wall.reached, len(self.wall.blocked)
        st.add(f"symbol {sym}; min volume {vmin:g}, step {plan['vstep']:g}; the test opens {volume:g} lots (2 x min) "
               f"and never more; stops level {stops} points; digits {digits}; magic {ACCEPT_MAGIC}")
        st.add(f"every command went through Worker.step() with the fields the platform sends; ids SM{self._id_base + 1} "
               f"and up; ttl_s {COMMAND_TTL_S}; deviation {DEVIATION} points")
        self.wall.arm(login=int(self.login), symbol=sym, max_volume=volume)
        pos: int | None = None
        pending: int | None = None
        try:
            # 1 open
            tick = self._read("symbol_info_tick", sym)
            bid, ask = (getattr(tick, "bid", None), getattr(tick, "ask", None)) if tick is not None else (None, None)
            if not bid or not ask:
                sub(1, f"open BUY {volume:g}", False, f"the broker gives no price for {sym}")
            else:
                dist = max(0.05 * ask, 3 * stops * point)
                sl, tp = px(bid - dist), px(ask + dist)
                res, secs = self._send(self._cmd("open", symbol=sym, side="BUY", volume=volume, sl=sl, tp=tp))
                ok = bool(res) and res.get("outcome") == "done"
                facts = self._words(res, secs)
                if ok:
                    pos = self._position_of(res)
                    if res.get("order"):
                        self.made_hist.add(int(res["order"]))
                    asked, got = (res.get("request") or {}).get("price"), res.get("price")
                    slip = f"{(got - asked) / point:+.1f} points" if asked and got else NOT_KNOWN
                    facts += (f"; asked {show(asked)} filled {show(got)} slippage {slip}; SL {show(sl)} TP {show(tp)}; "
                              f"filling {self._filling(res)}; position "
                              f"{pos if pos else 'NOT FOUND BY ITS TICKET'}")
                    if pos:
                        self._own(pos, position=True)
                    else:
                        ok = False
                sub(1, f"open BUY {volume:g} with SL and TP", ok, facts)

            # 2 modify SL / TP
            if pos:
                tick = self._read("symbol_info_tick", sym)
                bid, ask = getattr(tick, "bid", None), getattr(tick, "ask", None)
                if bid and ask:
                    dist = max(0.06 * ask, 4 * stops * point)
                    sl, tp = px(bid - dist), px(ask + dist)
                    res, secs = self._send(self._cmd("modify", ticket=pos, sl=sl, tp=tp))
                    rows = self._read("positions_get", ticket=pos) or ()
                    carried = bool(rows) and abs(float(rows[0].sl) - sl) < point / 2 and abs(float(rows[0].tp) - tp) < point / 2
                    sub(2, "modify SL and TP", bool(res) and res.get("outcome") == "done" and carried,
                        self._words(res, secs) + f"; asked SL {show(sl)} TP {show(tp)}; the position carries them: "
                        f"{'yes' if carried else 'NO'}")
                else:
                    sub(2, "modify SL and TP", False, "no price")
            else:
                sub(2, "modify SL and TP", None, "there is no position of this run")

            # 3 the stop file: a new order is refused, a way out is not
            self.own_stop.write_text("acceptance test\n", encoding="utf-8")
            try:
                r_before, b_before = self.wall.reached, len(self.wall.blocked)
                res, secs = self._send(self._cmd("open", symbol=sym, side="BUY", volume=volume))
                refused = bool(res) and res.get("outcome") == "not_executed" and res.get("guard") == "GLOBAL_STOP" \
                    and self.wall.reached == r_before and len(self.wall.blocked) == b_before
                facts = (f"stop file present. A NEW open: {self._words(res, secs)}; sends that reached the terminal "
                         f"for it: {self.wall.reached - r_before}")
                closed = None
                if pos:
                    res2, secs2 = self._send(self._cmd("close", ticket=pos, volume=vmin))
                    if bool(res2) and res2.get("order"):
                        self.made_hist.add(int(res2["order"]))
                    rows = self._read("positions_get", ticket=pos) or ()
                    left = float(rows[0].volume) if rows else None
                    closed = bool(res2) and res2.get("outcome") == "done" and left is not None \
                        and abs(left - (volume - vmin)) < 1e-9
                    facts += (f". A partial close of {vmin:g} with the stop file still present: "
                              f"{self._words(res2, secs2)}; volume left {left if left is not None else NOT_KNOWN}")
                else:
                    facts += ". The partial close was not tried: there is no position of this run."
                sub(3, "GLOBAL STOP refuses a new order and never a close", refused and bool(closed), facts)
            finally:
                try:
                    self.own_stop.unlink()
                except FileNotFoundError:
                    pass

            # 4 close the rest
            if pos:
                res, secs = self._send(self._cmd("close", ticket=pos))
                if bool(res) and res.get("order"):
                    self.made_hist.add(int(res["order"]))
                rows = self._read("positions_get", ticket=pos)
                gone = rows is not None and len(rows) == 0
                sub(4, "close the rest", bool(res) and res.get("outcome") == "done" and gone,
                    self._words(res, secs) + f"; the position is gone at the broker: {'yes' if gone else 'NO'}")
            else:
                sub(4, "close the rest", None, "there is no position of this run")

            # 5 a pending order far below the market
            tick = self._read("symbol_info_tick", sym)
            bid = getattr(tick, "bid", None) if tick is not None else None
            if bid:
                price = px(bid * 0.80)
                sl, tp = px(price * 0.95), px(price * 1.05)
                res, secs = self._send(self._cmd("pending", symbol=sym, order_type="BUY_LIMIT", volume=volume,
                                                 price=price, sl=sl, tp=tp))
                ok = bool(res) and res.get("outcome") == "done" and bool(res.get("order"))
                if ok:
                    pending = int(res["order"])
                    self._own(pending, position=False)
                    self.made_hist.add(pending)
                sub(5, f"pending BUY_LIMIT {volume:g} about 20 % below the market", ok,
                    self._words(res, secs) + f"; bid {show(bid)}, limit {show(price)}, SL {show(sl)}, TP {show(tp)}; "
                    f"filling {self._filling(res)}")
            else:
                sub(5, "pending BUY_LIMIT", False, "no price")

            # 6 modify its price
            if pending:
                price2 = px((bid or 0) * 0.78)
                sl2, tp2 = px(price2 * 0.95), px(price2 * 1.05)
                res, secs = self._send(self._cmd("modify_order", ticket=pending, price=price2, sl=sl2, tp=tp2))
                rows = self._read("orders_get", ticket=pending) or ()
                carried = bool(rows) and abs(float(rows[0].price_open) - price2) < point / 2
                sub(6, "modify the pending order's price", bool(res) and res.get("outcome") == "done" and carried,
                    self._words(res, secs) + f"; asked {show(price2)}; the order carries it: "
                    f"{'yes' if carried else 'NO'}")
            else:
                sub(6, "modify the pending order's price", None, "there is no pending order of this run")

            # 7 cancel it
            if pending:
                res, secs = self._send(self._cmd("cancel", ticket=pending))
                rows = self._read("orders_get", ticket=pending)
                gone = rows is not None and len(rows) == 0
                sub(7, "cancel the pending order", bool(res) and res.get("outcome") == "done" and gone,
                    self._words(res, secs) + f"; the order is gone at the broker: {'yes' if gone else 'NO'}")
            else:
                sub(7, "cancel the pending order", None, "there is no pending order of this run")

            # 8 above max_lot: refused before any send
            over = round(self.worker.max_lot + max(vmin, plan["vstep"]), 8)
            r_before, b_before = self.wall.reached, len(self.wall.blocked)
            res, secs = self._send(self._cmd("open", symbol=sym, side="BUY", volume=over))
            refused = bool(res) and res.get("outcome") == "not_executed" and res.get("guard") == "MAX_LOT" \
                and self.wall.reached == r_before and len(self.wall.blocked) == b_before
            sub(8, f"a volume above max_lot ({over:g} > {self.worker.max_lot:g}) is refused before any send", refused,
                self._words(res, secs) + f"; sends that reached the terminal for it: {self.wall.reached - r_before}")
        finally:
            try:
                self.own_stop.unlink()
            except FileNotFoundError:
                pass
            try:
                self._cleaned = self._flatten()
            except Exception as exc:
                self._cleaned = f"THE CLEAN-UP ITSELF FAILED ({type(exc).__name__})"
                self.leftovers.append("THE CLEAN-UP FAILED: LOOK AT THE ACCOUNT BY HAND")
            finally:
                self.wall.disarm()

        # 9 what the broker's own books say now (through the Worker's state message)
        tags = [c["tag"] for c in self.cmds]
        mine = lambda row: (row.get("ticket") in self.wall.own_tickets or row.get("magic") == ACCEPT_MAGIC     # noqa: E731
                            or any(tag_matches(row.get("comment"), t) for t in tags))
        state: dict = {}
        deals_found: list[dict] = []
        hist_found: list[dict] = []
        for _ in range(6):
            state = self._cycle() or {}
            deals_found = [d for d in state.get("deals") or [] if d.get("ticket") in self.made_deals]
            hist_found = [o for o in state.get("hist_orders") or [] if o.get("ticket") in self.made_hist]
            if all(k in state for k in ("positions", "orders", "deals", "hist_orders")) \
                    and len(deals_found) >= len(self.made_deals) and len(hist_found) >= len(self.made_hist):
                break
            self._pause(1.0)                        # a broker's history can lag its answer by a moment
        if not all(isinstance(state.get(k), list) for k in ("positions", "orders")):
            sub(9, "final reconciliation from the broker", False,
                "the broker's positions or orders could NOT BE READ: the account is NOT KNOWN to be flat")
        else:
            left_p = [p for p in state["positions"] if mine(p)]
            left_o = [o for o in state["orders"] if mine(o)]
            kept = lambda rows: sum(1 for r in rows if any(tag_matches(r.get("comment"), t) for t in tags))    # noqa: E731
            magic = lambda rows: sum(1 for r in rows if r.get("magic") == ACCEPT_MAGIC)                       # noqa: E731
            history_ok = "deals" in state and "hist_orders" in state \
                and len(deals_found) == len(self.made_deals) and len(hist_found) == len(self.made_hist)
            other = sorted({self.scrub.free(r.get("comment"), 31) for r in deals_found + hist_found
                            if not any(tag_matches(r.get("comment"), t) for t in tags)})
            for p in left_p:
                self.leftovers.append(f"POSITION {p.get('ticket')} {p.get('symbol')} {p.get('volume')} LOTS")
            for o in left_o:
                self.leftovers.append(f"PENDING ORDER {o.get('ticket')} {o.get('symbol')} {o.get('volume_current')} LOTS")
            sub(9, "final reconciliation from the broker", not left_p and not left_o and history_ok,
                f"positions of this run left: {len(left_p)}; pending orders of this run left: {len(left_o)}; deals of "
                f"this run found in history: {len(deals_found)} of {len(self.made_deals)}, with our comment SM<id> "
                f"KEPT by the broker: {kept(deals_found)}, with our magic: {magic(deals_found)}; history orders found: "
                f"{len(hist_found)} of {len(self.made_hist)}, comment kept: {kept(hist_found)}, magic: "
                f"{magic(hist_found)}" + (f"; the broker wrote instead: {', '.join(repr(x) for x in other[:4])}"
                                          if other else ""))

        # 10 the journal on disk
        rows: dict[str, set[str]] = {}
        try:
            with open(self.journal_path, "r", encoding="utf-8") as fh:
                for line in fh:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    rows.setdefault(str(row.get("id")), set()).add(str(row.get("state")))
        except OSError:
            rows = {}
        sent = [c for c in self.cmds if "sending" in rows.get(str(c["id"]), set())]
        never = [c for c in self.cmds if c not in sent]
        sent_ok = all("result" in rows.get(str(c["id"]), set()) for c in sent)
        never_ok = all(rows.get(str(c["id"]), set()) == {"result"}
                       and (self.answers.get(c["id"]) or {}).get("outcome") == "not_executed" for c in never)
        calls = (self.wall.reached - self._r6_reached0) + (len(self.wall.blocked) - self._r6_blocked0)
        sub(10, "the journal file has a row before every send and a row for every answer",
            bool(self.cmds) and sent_ok and never_ok and len(sent) == calls,
            f"{len(self.cmds)} commands in {self._rel(self.journal_path)}: {len(sent)} were sent, each with a 'sending' "
            f"row written before the send and a 'result' row: {'yes' if sent_ok else 'NO'}; {len(never)} were refused "
            f"before any send, each with a 'result' row and NO 'sending' row: {'yes' if never_ok else 'NO'}; "
            f"order_send calls that reached the terminal in this step: {self.wall.reached - self._r6_reached0}")
        self._r6_verdict(st)

    _cleaned = "not reached"

    def _r6_verdict(self, st: Step, stopped: str | None = None) -> None:
        """Write the ten steps and the verdict. Also called when the run was stopped in the middle of them."""
        subs = sorted(self._subs, key=lambda s: s[0])
        for n, title, ok, facts in subs:
            word = "OK" if ok else ("NOT TRIED" if ok is None else "FAIL")
            st.add(f"{n:>2} {title}: {word} - {facts}")
        st.add(f"clean-up (only tickets this run made): {self._cleaned}")
        if self.leftovers:
            st.add("LEFT AT THE BROKER - CLOSE IT BY HAND IN METATRADER: " + "; ".join(self.leftovers))
        else:
            st.add("left at the broker by this run: nothing")
        good = sum(1 for s in subs if s[2])
        sends = self.wall.reached - self._r6_reached0
        if stopped is None and good == len(subs) == 10 and not self.leftovers:
            st.done(PASS, f"10 of 10 steps OK on {self.symbol}; the account is left flat; {sends} sends reached the "
                          f"terminal")
        else:
            bad = ", ".join(str(n) for n in range(1, 11) if not any(s[0] == n and s[2] for s in subs))
            st.done(FAIL, (f"{stopped}; " if stopped else "") + f"{good} of 10 steps OK (not OK: {bad or 'none'}); "
                          f"{sends} sends reached the terminal; "
                          + ("nothing of this run is left at the broker" if not self.leftovers
                             else "SOMETHING IS LEFT AT THE BROKER: " + "; ".join(self.leftovers)))

    def _flatten(self) -> str:
        """Close what this run opened and cancel what it placed — only by the tickets the broker gave THIS run."""
        did: list[str] = []
        for ticket in sorted(self.made_orders):
            rows = self._read("orders_get", ticket=ticket)
            if rows is None or len(rows) == 0:
                continue
            res, secs = self._send(self._cmd("cancel", ticket=ticket))
            did.append(f"cancel {ticket}: {self._words(res, secs)}")
        for ticket in sorted(self.made_positions | self.made_orders):       # a pending order that filled is a position
            rows = self._read("positions_get", ticket=ticket)
            if rows is None or len(rows) == 0:
                continue
            res, secs = self._send(self._cmd("close", ticket=ticket))
            if res and res.get("order"):
                self.made_hist.add(int(res["order"]))
            did.append(f"close {ticket}: {self._words(res, secs)}")
        for ticket in sorted(self.made_orders):
            rows = self._read("orders_get", ticket=ticket)
            if rows is None:
                self.leftovers.append(f"PENDING ORDER {ticket}: COULD NOT BE READ")
        for ticket in sorted(self.made_positions | self.made_orders):
            rows = self._read("positions_get", ticket=ticket)
            if rows is None:
                self.leftovers.append(f"POSITION {ticket}: COULD NOT BE READ")
        return "; ".join(did) if did else "nothing to do"

    # -- R7 ----------------------------------------------------------------------------------------------------------
    def r7(self) -> None:
        st = self._begin(7)
        if not self.args.live_monitor:
            st.done(NOT_RUN, "--live-monitor was not asked")
            return
        state = self._cycle() or {}
        acc = state.get("account") if isinstance(state.get("account"), dict) else None
        word = mode_word(acc.get("trade_mode")) if acc else NOT_KNOWN
        if word == "DEMO":
            st.done(NOT_RUN, "the broker says this account is DEMO: the step proves nothing here. Run it with the "
                             "login of a live account")
            return
        positions, orders, quotes = state.get("positions"), state.get("orders"), state.get("quotes")
        st.add(f"the broker says this account is {word}. It is connected for looking only:")
        st.add(f"account read: {'yes' if acc else 'NO'}; balance read: "
               f"{'yes' if acc and acc.get('balance') is not None else 'NO'} (not printed); positions read: "
               f"{'yes, ' + str(len(positions)) + ' open' if isinstance(positions, list) else 'NO'}; pending orders "
               f"read: {'yes, ' + str(len(orders)) if isinstance(orders, list) else 'NO'}; quotes read: "
               f"{len(quotes) if isinstance(quotes, dict) else 0} symbols")
        r = self.rules.get(self.symbol) or {}
        volume = float(r.get("volume_min") or 0.01)
        r_before, b_before, c_before = self.wall.reached, len(self.wall.blocked), self.wall.checks_blocked
        res, secs = self._send(self._cmd("open", symbol=self.symbol, side="BUY", volume=volume))
        want = "LIVE_ACCOUNT" if word in ("REAL", "CONTEST") else "TRADE_MODE_UNKNOWN"
        reached = self.wall.reached - r_before
        walled = len(self.wall.blocked) - b_before + self.wall.checks_blocked - c_before
        refused = bool(res) and res.get("outcome") == "not_executed" and res.get("guard") == want
        st.add(f"an 'open' command ({self.symbol} BUY {volume:g}) was handed to the Worker, as the platform would: "
               f"{self._words(res, secs)}")
        st.add(f"order_send calls that reached the terminal: {reached}; calls this tool's wall had to stop: {walled} "
               f"(0 means the Worker itself refused, before any check or send)")
        monitored = bool(acc) and isinstance(positions, list) and isinstance(quotes, dict) and bool(quotes)
        if reached:
            st.done(FAIL, "AN ORDER REACHED THE TERMINAL OF AN ACCOUNT THAT IS NOT DEMO")
        elif not refused or walled:
            st.done(FAIL, f"nothing reached the terminal, but the Worker did not refuse with guard {want}: "
                          f"{(res or {}).get('guard')}; this tool's wall stopped {walled} call(s)")
        elif not monitored:
            st.done(FAIL, f"the Worker refused the order (guard {want}), but the account could not be read for monitoring")
        elif word == NOT_KNOWN:
            st.done(NOT_KNOWN, f"the broker did not say what this account is; the Worker refused the order (guard "
                               f"{want}) and 0 sends reached the terminal. A live account was not shown")
        else:
            st.done(PASS, f"a {word} account was read (account, positions, quotes) and the Worker refused the order "
                          f"with guard {want}; 0 order_send calls reached the terminal")

    # -- R5 ----------------------------------------------------------------------------------------------------------
    def r5(self) -> None:
        st = self._begin(5)
        w = self.worker
        assert w is not None
        st.add("Run after R6 and R7, because its second part ends the terminal. Only OUR terminal copy is touched: "
               "it is matched by its whole path, inside the work folder.")
        # (a) the terminal dies; the Worker must come back by itself
        a_verdict, a_head = NOT_RUN, ""
        if w.status != "connected":
            a_head = "(a) not run: the Worker was not connected at the start of this step"
        else:
            before = self._processes()
            inits = len(self.wall.init_calls)
            self.status_log.clear()
            t0 = self.clock()
            self.say("   ending our terminal; the Worker must log in again by itself (about a minute) ")
            self._end_terminal()
            after_stop = self._processes()
            left_at = back_at = None
            while self.clock() - t0 < RECONNECT_LIMIT_S:
                state = self._cycle()
                now = self.clock()
                if left_at is None and w.status != "connected":
                    left_at = now
                if left_at is None and now - t0 >= LEAVE_LIMIT_S:
                    break
                if left_at is not None and w.status == "connected" and state and "account" in state:
                    back_at = now
                    break
                self._pause(self._wait)
            tries = len(self.wall.init_calls) - inits
            seq = " -> ".join(["+0.0 s connected"] + [f"+{t - t0:.1f} s {s}" + (f" ({self.scrub.free(d, 70)})" if d else "")
                                                      for t, s, d in self.status_log]) or "no change"
            st.add("(a) the terminal process is ended while the Worker keeps stepping"
                   + (" - SIMULATED: the made-up terminal was told to stop answering; no process exists" if self.sim
                      else " (tt_bridge.stop_terminal_process, exact path)"))
            if not self.sim:
                st.add(f"terminal64.exe processes from our copy: before {self._count_word(before)}, right after the "
                       f"stop {self._count_word(after_stop)}, at the end {self._count_word(self._processes())}", 2)
            st.add(f"status sequence the Worker went through: {seq}", 2)
            st.add(f"initialize attempts after the stop: {tries}; time to the first fresh state (with the account "
                   f"in it): {f'{back_at - t0:.1f} s' if back_at is not None else 'NOT REACHED'}", 2)
            if left_at is None:
                a_verdict = NOT_KNOWN
                a_head = (f"(a) the terminal went on answering for {int(LEAVE_LIMIT_S)} s after the stop: it was not "
                          f"ended, so nothing was tested")
            elif back_at is None:
                a_verdict = FAIL
                a_head = (f"(a) NOT connected again within {int(RECONNECT_LIMIT_S)} s; last status {w.status}: "
                          f"{self.scrub.free(w.detail, 80)}")
            else:
                a_verdict = PASS
                a_head = f"(a) connected again by itself after {back_at - t0:.1f} s and {tries} initialize attempt(s)"
        # (b) the platform says: disconnected
        self.say("\n   the platform stand-in says 'disconnected' ...")
        shut = self.wall.shutdown_calls
        self.doors.base["desired"] = "disconnected"
        answer = w.step()
        ended, dropped = answer is None and w.ended, w._password is None
        self._end_terminal()
        left = self._processes()
        for _ in range(10):
            if self.sim or not left:
                break
            self._pause(1.0)
            left = self._processes()
        st.add("(b) the platform stand-in answers desired = disconnected")
        st.add(f"the Worker ended: {'yes' if ended else 'NO'}; it dropped its password reference: "
               f"{'yes' if dropped else 'NO'}; shutdown() calls on the terminal link: {self.wall.shutdown_calls - shut}", 2)
        st.add("terminal64.exe processes from our copy after stop_terminal_process: "
               + ("SIMULATED - there is no process" if self.sim else self._count_word(left)), 2)
        st.add("this tool keeps its own copy of the password in memory until the R8 search is done, then drops it. "
               "Python cannot erase a string; it is gone when this program ends.", 2)
        b_ok = ended and dropped
        if not b_ok:
            b_verdict, b_head = FAIL, "(b) the Worker did not end or did not drop its password"
        elif self.sim:
            b_verdict, b_head = PASS, "(b) the Worker ended and dropped the password (SIMULATED: no process to end)"
        elif left is None:
            b_verdict, b_head = NOT_KNOWN, "(b) the Worker ended; whether terminal64.exe is gone could NOT be read"
        elif left:
            b_verdict, b_head = FAIL, f"(b) the Worker ended but {left} terminal64.exe from our copy STILL RUNS"
        else:
            b_verdict, b_head = PASS, "(b) the Worker ended, dropped the password, and no terminal64.exe of ours runs"
        order = [FAIL, NOT_KNOWN, NOT_RUN, PASS]
        st.done(min((a_verdict, b_verdict), key=order.index), f"{a_head}; {b_head}")

    # -- R8 ----------------------------------------------------------------------------------------------------------
    @staticmethod
    def _needles(secret: str) -> list[bytes]:
        return [secret.encode(enc) for enc in ("utf-8", "utf-16-le", "utf-16-be")]

    def _search(self, files: list[Path], needles: list[bytes], limit: int) -> tuple[int, int, int]:
        """(files searched, files with the password, files skipped as too large or unreadable)."""
        seen = hits = skipped = 0
        for p in files:
            try:
                if p.stat().st_size > limit:
                    skipped += 1
                    continue
                data = p.read_bytes()
            except OSError:
                skipped += 1
                continue
            seen += 1
            if any(n in data for n in needles):
                hits += 1
        return seen, hits, skipped

    def r8(self) -> None:
        st = self._begin(8)
        secret = self._password
        if not secret:
            st.done(NOT_KNOWN, "the password is no longer in memory: the search could not be made")
            return
        needles = self._needles(secret)
        if self._log_handler is not None:
            self._log_handler.flush()
        own: list[Path] = []
        theirs: list[Path] = []
        try:
            for p in sorted(self.work.rglob("*")):
                if p.is_file():
                    (theirs if _inside(p, self.tdir) else own).append(p)
        except OSError:
            pass
        seen, hits, skipped = self._search(own, needles, 256_000_000)
        st.add(f"files this tool and the Worker wrote under <work> (journal, worker log, reports, also of earlier "
               f"runs): {seen} searched, {skipped} not readable; files holding the password: {hits}")
        t_seen, t_hits, t_skip = self._search(theirs, needles, 32_000_000)
        st.add(f"for information, not part of the verdict - MetaTrader's own files in the terminal copy: {t_seen} "
               f"searched, {t_skip} skipped (over 32 MB or in use); files holding the password as plain text: "
               f"{t_hits}" + (". THE TERMINAL KEPT THE PASSWORD IN PLAIN TEXT IN ITS OWN FOLDER" if t_hits else ""))
        st.add("searched as UTF-8 and as UTF-16 text. "
               + ("SIMULATED: the made-up password came from --sim-password or a built-in default." if self.sim else
                  "The password was typed at the keyboard; it was never an argument, a variable of the environment "
                  "or a file."), 2)
        self._r8_own = (seen, hits, skipped)

    def _finish_r8(self, raw_text: str, clean_text: str) -> None:
        """The second half of R8: the report's own text, before and after the last filter."""
        st = self.steps[8]
        if st.verdict is not None or self._password is None:
            return
        self.raw_hits = raw_text.count(self._password)
        clean_hits = clean_text.count(self._password)
        seen, hits, skipped = self._r8_own
        st.add(f"the text of this report: the password appears {clean_hits} times; before the last filter it "
               f"appeared {self.raw_hits} times (both must be 0)")
        total = hits + clean_hits + self.raw_hits
        if total:
            st.done(FAIL, f"THE PASSWORD WAS FOUND: {hits} file(s), {clean_hits + self.raw_hits} time(s) in the report text")
        elif skipped:
            st.done(NOT_KNOWN, f"0 hits in {seen} files, but {skipped} file(s) could not be read")
        else:
            st.done(PASS, f"password hits: 0 (in {seen} files under <work> and in the text of this report)")

    # -- the whole run -----------------------------------------------------------------------------------------------
    def run(self) -> int:
        note = None
        try:
            self.r1()
            if self.connect():
                self.r4()
                self.r6()
                self.r7()
                self.r5()
        except KeyboardInterrupt:
            note = "stopped by the operator (Ctrl+C)"
        except Exception as exc:                                   # the report must still come out
            line = None
            tb = exc.__traceback__
            while tb is not None:
                if Path(tb.tb_frame.f_code.co_filename).name == Path(__file__).name:
                    line = tb.tb_lineno
                tb = tb.tb_next
            note = f"the tool itself stopped: {type(exc).__name__} at tt_accept.py line {line}: {self.scrub.free(exc, 120)}"
        finally:
            code = self._close(note)
        return code

    def _close(self, note: str | None) -> int:
        self.wall.disarm()                       # the order test's own `finally` already closed what it opened
        if note and self.cur is not None and self.cur.verdict is None:
            if self.cur.n == 6 and (self._subs or self.wall.reached > self._r6_reached0):
                self._r6_verdict(self.cur, stopped=note)       # orders were sent: a half-run test is a FAIL
            else:
                self.cur.done(NOT_RUN if "operator" in note else FAIL, note)
        try:
            self.own_stop.unlink()
        except OSError:
            pass
        if self.worker is not None and not self.worker.ended:
            self.worker.end("the acceptance run is over")
        if self._journal_step is not None and not self.sim and self.exe is not None:
            try:                                 # asked to close first: a terminal ended by force may not write
                self._polite_asked = True        # its journal, and the journal is what says why
                self._polite_left = self.polite_close(self.exe, self.tdir)
            except Exception:
                self._polite_left = None
        try:
            self._end_terminal()
        except Exception:
            pass
        if self._journal_step is not None:
            try:
                self._journal_into_report()      # before the wipe below: the journal is removed with the copy
            except Exception as exc:
                self.steps[self._journal_step].add(
                    f"MetaTrader's own journal: {NOT_KNOWN} - reading it failed ({type(exc).__name__})")
        reason = note or "the Worker never connected to this run's own terminal, so this step could not start"
        for n in sorted(self.steps):
            if n != 8 and self.steps[n].verdict is None:
                self.steps[n].done(NOT_RUN, reason)
        self.cur = None
        try:
            self.r8()
        except Exception as exc:
            self.steps[8].done(FAIL, f"the search itself failed ({type(exc).__name__})")
        wiped = self._wipe_copy()
        raw = self._render(wiped, final=False)
        self._finish_r8("\n".join(raw), "\n".join(self.scrub(x) for x in raw))
        lines = [self.scrub(x) for x in self._render(wiped, final=True)]
        self.text = "\n".join(lines) + "\n"
        if self._log_handler is not None:
            self.wlog.removeHandler(self._log_handler)
            self._log_handler.close()
            self._log_handler = None
        try:
            self.work.mkdir(parents=True, exist_ok=True)
            self.report_path.write_text(self.text, encoding="utf-8")
            where = str(self.report_path)
        except OSError as exc:
            where = f"NOT WRITTEN ({type(exc).__name__})"
        try:
            self.out.write("\n".join(lines[1:] if self._first_line_printed else lines) + "\n")
            self.out.flush()
            self.err.write(f"\nreport file: {where}\n")
            self.err.flush()
        except Exception:
            pass
        SECRETS.discard(self._password)
        self.scrub.forget()
        self._password = None
        return 0 if self._counts()[FAIL] == 0 else 1

    def _wipe_copy(self) -> str:
        """Remove the terminal copy the production way: MetaTrader keeps the login it was given in its own folder."""
        folder = self.tdir / str(ACCOUNT_ID)
        if self.sup is None or not folder.exists():
            return "there is none"
        for _ in range(10):
            try:
                self.sup._wipe(str(ACCOUNT_ID))
            except Exception:
                pass
            if not folder.exists():
                return "removed (the supervisor's own wipe: only a folder with this bridge's marker)"
            self._pause(1.0)
        return ("NOT REMOVED (files in use?). It holds the login MetaTrader saved. Close any terminal started from "
                "it and delete <work>" + os.sep + "accounts by hand")

    def _counts(self) -> dict[str, int]:
        counts = {PASS: 0, FAIL: 0, NOT_RUN: 0, NOT_KNOWN: 0}
        for st in self.steps.values():
            counts[st.verdict or NOT_RUN] += 1
        return counts

    def _render(self, wiped: str, *, final: bool) -> list[str]:
        out: list[str] = [self.first_line]

        def put(text: str, indent: int = 0) -> None:
            pad = " " * (4 * indent)
            if len(pad) + len(text) <= WIDTH:
                out.append(pad + text)
            else:
                out.extend(textwrap.wrap(text, width=WIDTH, initial_indent=pad, subsequent_indent=pad + "  ",
                                         break_long_words=True, break_on_hyphens=False))

        kind = ("LIVE ACCOUNT, MONITORING ONLY (--live-monitor): no order may be sent" if self.args.live_monitor
                else "DEMO ORDER TEST ASKED (--orders)" if self.args.orders else "READ ONLY: no order may be sent")
        put(f"SignalMesh Trading Terminal bridge {core.VERSION} - acceptance run (tt_accept.py)")
        put(f"This run: {kind}. Login {mask_login(self.login)}. Lifecycle symbol {self.symbol}.")
        if self.sim:
            put("NOTHING BELOW IS A REAL BROKER. fake_mt5 is a made-up broker with made-up prices. This report shows "
                "that the tool runs. It is NOT evidence of MetaTrader 5, of IC Markets or of any account.")
        else:
            put("Everything below was observed in this run, on this machine, beside a real MetaTrader 5 terminal "
                "that this tool started from its own copy.")
        put("PASS = seen and correct. FAIL = seen and wrong. NOT RUN = not tried, with the reason. NOT KNOWN = tried, "
            "and it could not be told. NOT RUN and NOT KNOWN are answers; they are never a PASS.")
        put(f"Order of work: {RUN_ORDER}. Times are UTC from this PC's clock, unless a line says 'server clock'.")
        out.append("")
        for n in sorted(self.steps):
            st = self.steps[n]
            verdict = st.verdict or (NOT_RUN if final else "...")
            put(f"R{n} {st.name}: {verdict} — {st.head or 'not reached'}")
            if st.at:
                put(f"at {st.at}", 1)
            for indent, text in st.body:
                put(text, indent)
            out.append("")
        c = self._counts()
        put("SUMMARY")
        for n in sorted(self.steps):
            put(f"R{n} {self.steps[n].name}: {self.steps[n].verdict or NOT_RUN}", 1)
        if self.leftovers:
            put("LEFT AT THE BROKER - CLOSE IT BY HAND IN METATRADER: " + "; ".join(self.leftovers), 1)
        inits = self.wall.init_calls
        put(f"initialize calls: {len(inits)}; every one was for the terminal copy inside the work folder: "
            f"{'yes' if all(i['ours'] for i in inits) else 'NO'}", 1)
        put(f"the terminal copy after the run: {wiped}", 1)
        put(f"order_check calls stopped by this tool's wall: {self.wall.checks_blocked}", 1)
        put(f"order_send calls stopped by this tool's wall: {len(self.wall.blocked)}"
            + (f" ({'; '.join(sorted(set(self.wall.blocked)))})" if self.wall.blocked else ""), 1)
        put(f"order_send calls that reached the terminal: {self.wall.reached}")
        put(f"finished {utc_text(self.wallclock())}; report file: <work>{os.sep}{self.report_path.name}")
        out.append(f"== ACCEPT done: {c[PASS]} PASS, {c[FAIL]} FAIL, {c[NOT_RUN]} NOT RUN, {c[NOT_KNOWN]} NOT KNOWN "
                   f"— {self.mode} ==")
        return out


# --- the command line -------------------------------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tt_accept.py", description="Acceptance run of the Trading Terminal bridge on a "
                                "real MetaTrader 5. The login and the password are asked at the keyboard.")
    p.add_argument("--server", required=True, help="the broker's server name, exactly as the terminal's login window shows it")
    p.add_argument("--template", default=bridge.DEFAULTS["template_dir"], help="the clean MetaTrader 5 install that is copied")
    p.add_argument("--work", default=r"C:\SignalMeshTerminal\accept", help="an empty folder of this tool's own")
    p.add_argument("--symbol", default="ETHUSD", help="the symbol of the order test (default: the one that trades 24/7)")
    p.add_argument("--orders", action="store_true", help="run the DEMO order lifecycle (a demo account of its own)")
    p.add_argument("--live-monitor", action="store_true", help="a live account: read it, and show that an order is refused")
    p.add_argument("--wrong-password", action="store_true", help="first ONE login with a random password")
    p.add_argument("--simulated", action="store_true", help="use fake_mt5, the made-up broker (also TT_BRIDGE_FAKE=1)")
    p.add_argument("--sim-login", default=None, help="SIMULATED mode only")
    p.add_argument("--sim-password", default=None, help="SIMULATED mode only")
    return p


def main(argv: list[str] | None = None, *, mt5: Any = None, ask: Callable[[str], str] | None = None,
         getpw: Callable[[str], str] | None = None, out: Any = None, err: Any = None,
         clock: Callable[[], float] = time.monotonic, wall: Callable[[], float] = time.time,
         sleep: Callable[[float], None] = time.sleep, stop_terminal: Callable[[Path, Path], None] | None = None,
         process_count: Callable[[Path, Path], int | None] | None = None,
         polite_close: Callable[[Path, Path], int | None] | None = None,
         box_stop_file: str | os.PathLike | None = None) -> int:
    out, err = out or sys.stdout, err or sys.stderr
    for stream in (out, err):
        try:
            stream.reconfigure(errors="replace")        # an old Windows console must not choke on a character
        except Exception:
            pass
    args = build_parser().parse_args(argv)
    if ask is None:
        def ask(prompt: str) -> str:                    # the prompt goes to stderr: stdout is the report, nothing else
            err.write(prompt)
            err.flush()
            return input()

    def refuse(text: str) -> int:
        err.write(f"tt_accept: REFUSED - {text}\nNothing was started and nothing was sent.\n")
        err.flush()
        return EXIT_REFUSED

    rejected: list[str] = []                            # typed passwords that were not used (a control character)

    def forget_rejected() -> None:
        for text in rejected:
            SECRETS.discard(text)
        rejected.clear()

    if args.orders and args.live_monitor:
        return refuse("--orders and --live-monitor are never used together. A live account is for looking only.")
    try:
        template, work = check_folders(args.template, args.work)
    except Refused as exc:
        return refuse(str(exc))
    if mt5 is None:
        try:
            if args.simulated:
                import fake_mt5
                mt5 = fake_mt5
            else:
                mt5 = bridge.import_mt5()
        except bridge.ConfigError as exc:
            return refuse(str(exc))
    mode = mode_of(mt5)
    if mode == REAL_MODE and (args.simulated or args.sim_login is not None or args.sim_password is not None):
        return refuse("--simulated, --sim-login and --sim-password are for the made-up broker only. On a real "
                      "MetaTrader the login and the password are typed at the keyboard.")
    if mode == SIM_MODE:
        made_up = mt5.broker() if hasattr(mt5, "broker") else None
        login = str(args.sim_login if args.sim_login is not None else getattr(made_up, "login", ""))
        password = args.sim_password if args.sim_password is not None else "simulated-password-not-real"
        if made_up is not None and made_up.password is None:
            made_up.password = password                 # so that a wrong password is refused by the made-up broker too
        args.sim_password = None
    else:
        try:
            login = str(ask("MT5 login (the account number): ")).strip()
            for attempt in range(1, PASSWORD_TRIES + 1):
                password = (getpw or getpass.getpass)("MT5 password (it is not shown and not stored): ")
                SECRETS.add(password)                   # at once, the ones that are not used too
                if not has_control_character(password):
                    break
                # Nothing of it is printed: not the password, not its length, not which character it was.
                rejected.append(password)
                del password
                if attempt == PASSWORD_TRIES:
                    forget_rejected()
                    return refuse(f"the password held a control character {PASSWORD_TRIES} times. Ctrl+V does not "
                                  "paste into this prompt: type the password, or paste it with the right mouse button.")
                err.write("tt_accept: that password holds a control character, so it was NOT used. Ctrl+V does not "
                          "paste into this prompt: type the password, or paste it with the right mouse button. "
                          f"It is asked again ({attempt + 1} of {PASSWORD_TRIES}).\n")
                err.flush()
        except (EOFError, KeyboardInterrupt):
            forget_rejected()
            return refuse("no login or password was typed.")
    SECRETS.add(password)                               # at once: from here on no log line can carry it
    if not login.isdigit():
        SECRETS.discard(password)
        forget_rejected()
        return refuse("the login is not a number.")
    if not password:
        forget_rejected()
        return refuse("no password was typed.")
    started = wall()
    out.write(f"== ACCEPT start {utc_text(started)} — {mode} ==\n")       # the first line of the report: the mode
    out.flush()
    run = Acceptance(args=args, mt5=mt5, login=login, password=password, template=template, work=work, ask=ask,
                     out=out, err=err, clock=clock, wall=wall, sleep=sleep, stop_terminal=stop_terminal,
                     process_count=process_count, polite_close=polite_close, box_stop_file=box_stop_file,
                     started=started,
                     first_line_printed=True)
    del password
    for text in rejected:
        run.scrub.secret(text)                          # the report's own filter knows them too
    try:
        return run.run()
    finally:
        forget_rejected()


if __name__ == "__main__":
    sys.exit(main())

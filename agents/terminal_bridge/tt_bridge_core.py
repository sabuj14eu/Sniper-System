"""Trading Terminal bridge — the part that decides (no sockets, no subprocesses, no Windows).

Everything a worker does for ONE broker account lives in `Worker`, which is handed its `mt5` module, a function
that posts to the platform, and a clock. That is the whole reason this file exists apart from `tt_bridge.py`: the
guards, the journal and the "never twice" logic can be driven in a test on any machine, against `fake_mt5`.

The wire is `docs/TRADING_TERMINAL_CONTRACT.md`, sections 1 and 2. Three habits run through the file:

- A VALUE THAT IS NOT KNOWN IS `None`. A read that failed is left out of the message; it never becomes `[]` or `0`.
  (An older executor reported "0 positions" while MetaTrader was down.)
- AN ORDER IS SENT AT MOST ONCE. The command id is written to a journal on disk BEFORE `order_send`; an id found
  there is never sent again, whatever the platform or a restart says.
- NOTHING IS ASSUMED ABOUT A SEND THAT DID NOT ANSWER. It is looked up at the broker by its tag; it stays
  `unknown` until the broker's own books settle it.
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

VERSION = "1.1.0"

FAST_S = 1.0                 # state cadence while a browser is looking (the reply says `fast`)
SLOW_S = 4.0                 # state cadence otherwise. It MUST stay under half of the platform's "LIVE" window (10 s):
                             # at 15 s a terminal nobody was looking at read STALE, and so did the first 15 s of a page.
TICK_MIN_S = 0.1             # 1.1.0 - the chart's small messages (door `tick`) between two state messages: the platform
TICK_MAX_S = 1.0             # names the pace (`tick_s` in a state answer); it is held inside these two bounds here
BOOK_ROWS = 64               # at most this many rows of the broker's depth of market in one message
TICK_HOLD_S = 30.0           # after a small message that failed or was slow, none is sent for this long
FULL_EVERY_S = 30.0          # account + positions + orders flagged `full`
SYMBOLS_EVERY_S = 60.0       # contract rules for the watch list
HISTORY_EVERY_S = 10.0       # deals / history orders
HISTORY_DEFAULT_DAYS = 90    # when the platform says history_from = 0
RECONCILE_DAYS = 7           # how far back a tag is searched in the broker's history
ABSENT_AFTER_S = 20.0        # a send is "proven absent" only this long after the attempt
UNRESOLVED_EVERY_S = 5.0     # do not ask the broker about the same lost command more often than this
RESULT_RETRIES = 10          # deliveries tried for one result before it is left to the journal
LOGIN_BACKOFF_S = (30.0, 60.0, 120.0, 240.0, 300.0)   # a wrong password must not hammer a broker (lockout)
MAX_BARS = 1000
INIT_TIMEOUT_MS = 60000
ACCOUNT_WAIT_S = 15.0        # after initialize() said yes: how long the terminal may take to answer as this login
ACCOUNT_POLL_S = 0.5         # ... and how often it is asked in that time
TERMINAL_EXE = "terminal64.exe"

KINDS = ("open", "pending", "modify", "close", "cancel", "modify_order")
# The stop file refuses what ADDS exposure. It never refuses close / cancel / modify: an older kill switch also
# blocked closes, which is the one thing a stop must never do.
ADDS_EXPOSURE = ("open", "pending", "modify_order")
PENDING_TYPES = ("BUY_LIMIT", "SELL_LIMIT", "BUY_STOP", "SELL_STOP", "BUY_STOP_LIMIT", "SELL_STOP_LIMIT")
TIMEFRAMES = ("M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1")

DEMO = 0                     # account_info().trade_mode: 0 demo, 1 contest, 2 real

RETCODE_NAMES = {
    10004: "REQUOTE", 10006: "REJECT", 10007: "CANCEL", 10008: "PLACED", 10009: "DONE", 10010: "DONE_PARTIAL",
    10011: "ERROR", 10012: "TIMEOUT", 10013: "INVALID", 10014: "INVALID_VOLUME", 10015: "INVALID_PRICE",
    10016: "INVALID_STOPS", 10017: "TRADE_DISABLED", 10018: "MARKET_CLOSED", 10019: "NO_MONEY",
    10020: "PRICE_CHANGED", 10021: "PRICE_OFF", 10022: "INVALID_EXPIRATION", 10023: "ORDER_CHANGED",
    10024: "TOO_MANY_REQUESTS", 10025: "NO_CHANGES", 10026: "SERVER_DISABLES_AT", 10027: "CLIENT_DISABLES_AT",
    10028: "LOCKED", 10029: "FROZEN", 10030: "INVALID_FILL", 10031: "CONNECTION", 10032: "ONLY_REAL",
    10033: "LIMIT_ORDERS", 10034: "LIMIT_VOLUME", 10035: "INVALID_ORDER", 10036: "POSITION_CLOSED",
    10038: "INVALID_CLOSE_VOLUME", 10039: "CLOSE_ORDER_EXIST", 10040: "LIMIT_POSITIONS", 10041: "REJECT_CANCEL",
    10042: "LONG_ONLY", 10043: "SHORT_ONLY", 10044: "CLOSE_ONLY", 10045: "FIFO_CLOSE", 10046: "HEDGE_PROHIBITED",
}
RC_PLACED, RC_DONE, RC_PARTIAL = 10008, 10009, 10010

ORDER_TYPE_NAMES = {0: "BUY", 1: "SELL", 2: "BUY_LIMIT", 3: "SELL_LIMIT", 4: "BUY_STOP", 5: "SELL_STOP",
                    6: "BUY_STOP_LIMIT", 7: "SELL_STOP_LIMIT", 8: "CLOSE_BY"}
ORDER_STATE_NAMES = {0: "STARTED", 1: "PLACED", 2: "CANCELED", 3: "PARTIAL", 4: "FILLED", 5: "REJECTED",
                     6: "EXPIRED", 7: "REQUEST_ADD", 8: "REQUEST_MODIFY", 9: "REQUEST_CANCEL"}
ORDER_TIME_NAMES = {0: "GTC", 1: "DAY", 2: "SPECIFIED", 3: "SPECIFIED_DAY"}
DEAL_TYPE_NAMES = {0: "BUY", 1: "SELL", 2: "BALANCE", 3: "CREDIT"}
DEAL_ENTRY_NAMES = {0: "IN", 1: "OUT", 2: "INOUT", 3: "OUT_BY"}
DEAL_REASON_NAMES = {0: "CLIENT", 1: "MOBILE", 2: "WEB", 3: "EXPERT", 4: "SL", 5: "TP", 6: "SO", 7: "ROLLOVER",
                     8: "VMARGIN", 9: "SPLIT"}
ST_CANCELED, ST_PARTIAL, ST_FILLED, ST_REJECTED, ST_EXPIRED = 2, 3, 4, 5, 6

SEAL_INFO = b"signalmesh-tt-seal-v1"


# --- errors -----------------------------------------------------------------------------------------------------------
class Unauthorized(Exception):
    """HTTP 401: the token is unknown or revoked. Every worker stops and every password is forgotten."""


class ModuleOff(Exception):
    """HTTP 404: the module is switched off on the platform. Keep what we have, send nothing, ask again later."""


class PlatformError(Exception):
    """The platform could not be reached or answered something that is not the contract."""


class SealError(Exception):
    """A sealed credential could not be opened, or is not for this account. The text never holds a secret."""


class PathRefused(Exception):
    """A terminal path outside `terminals_dir`. This box also runs MetaTrader installs that are not ours."""


# --- small helpers ----------------------------------------------------------------------------------------------------
def _f(v: Any) -> float | None:
    """A JSON-safe float, or None. numpy scalars and NaN arrive here from MetaTrader."""
    if v is None or isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _i(v: Any) -> int | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _nz(v: Any) -> Any:
    """MetaTrader writes 0 for "there is none" in a trade result (no deal, no order, no price). 0 → None."""
    return v if v else None


def _tick_pace(v: Any) -> float | None:
    """The platform's pace for the chart's small messages, held inside this file's own bounds; None = send none."""
    x = _f(v)
    return None if x is None or x <= 0 else max(TICK_MIN_S, min(TICK_MAX_S, x))


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def tag_matches(comment: Any, tag: str) -> bool:
    """True when an order comment begins with the tag AS A WHOLE: `SM12` must not claim `SM123 ...`."""
    if not tag or not isinstance(comment, str) or not comment.startswith(tag):
        return False
    rest = comment[len(tag):]
    return rest == "" or not rest[0].isdigit()


def ensure_inside(path: str | os.PathLike, base: str | os.PathLike) -> Path:
    """The resolved `path`, or PathRefused unless it is `terminal64.exe` strictly inside `base`.

    WHY SO STRICT. The Windows box holds other MetaTrader installs, one of which trades real money. `initialize`
    attaches to whatever executable it is given, so the only safe rule is positional: the bridge touches terminals
    inside its own folder and nothing else. `resolve()` follows links and junctions first, so a link placed inside
    the folder that points outside it is refused too.
    """
    try:
        real = Path(path).resolve()
        root = Path(base).resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        raise PathRefused(f"the terminal path cannot be resolved ({type(exc).__name__})") from None
    a, b = os.path.normcase(str(real)), os.path.normcase(str(root))
    try:
        inside = os.path.commonpath([a, b]) == b and a != b
    except ValueError:                      # different drives
        inside = False
    if not inside:
        raise PathRefused(f"{real} is outside {root}: this bridge only starts terminals in its own folder")
    if real.name.lower() != TERMINAL_EXE:
        raise PathRefused(f"{real.name} is not {TERMINAL_EXE}")
    return real


class SecretFilter(logging.Filter):
    """Last line of defence: a known secret that reaches a log record is replaced before it is written.

    The code never formats a password into a message. This filter exists because "never" is a claim about every
    line written from now on, and a filter is a fact about every line.
    """

    def __init__(self) -> None:
        super().__init__()
        self._secrets: set[str] = set()

    def add(self, secret: str | None) -> None:
        if secret and len(secret) >= 4:
            self._secrets.add(secret)

    def discard(self, secret: str | None) -> None:
        if secret:
            self._secrets.discard(secret)

    def clear(self) -> None:
        self._secrets.clear()

    def scrub(self, text: str) -> str:
        for s in self._secrets:
            text = text.replace(s, "***")
        return text

    def filter(self, record: logging.LogRecord) -> bool:
        if self._secrets:
            msg = record.getMessage()
            clean = self.scrub(msg)
            if clean != msg:
                record.msg, record.args = clean, ()
        return True


SECRETS = SecretFilter()


# --- the seal (contract §1) -------------------------------------------------------------------------------------------
def _b64d(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"), validate=True)


def public_key_raw(private_key: Any) -> bytes:
    """The 65-byte uncompressed point `04 || X || Y`."""
    from cryptography.hazmat.primitives import serialization
    return private_key.public_key().public_bytes(serialization.Encoding.X962,
                                                 serialization.PublicFormat.UncompressedPoint)


def public_key_b64(private_key: Any) -> str:
    return base64.b64encode(public_key_raw(private_key)).decode("ascii")


def fingerprint(private_key: Any) -> str:
    """Lowercase hex SHA-256 of the 65 raw bytes (64 characters)."""
    return hashlib.sha256(public_key_raw(private_key)).hexdigest()


def fingerprint_display(fp: str) -> str:
    """What the platform shows an admin: the first 32 characters in groups of 4."""
    return " ".join(fp[i:i + 4] for i in range(0, 32, 4))


def open_seal(private_key: Any, sealed: str, login: str, server: str) -> dict:
    """Open a credential sealed in the user's browser; return `{"login", "server", "password"}`.

    Refused (SealError) unless the login and server INSIDE equal the account's own: the platform stores the blob and
    could hand the wrong one to the wrong account by mistake or by attack, and then a password would be tried on a
    login it was never meant for. The account's login and server are also the AAD, so a blob moved to another
    account fails the tag before its inside is read. No error text here ever carries part of the plaintext.
    """
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    if not isinstance(sealed, str) or not sealed:
        raise SealError("no sealed credential")
    parts = sealed.split(".")
    if len(parts) != 4 or parts[0] != "tt1":
        raise SealError("not a tt1 seal")
    try:
        e_pub, nonce, ct = _b64d(parts[1]), _b64d(parts[2]), _b64d(parts[3])
    except Exception:
        raise SealError("the seal is not valid base64") from None
    if len(e_pub) != 65 or len(nonce) != 12 or len(ct) < 17:
        raise SealError("the seal has the wrong shape")
    try:
        peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), e_pub)
        shared = private_key.exchange(ec.ECDH(), peer)
    except Exception:
        raise SealError("the seal's key is not a P-256 point") from None
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=e_pub + public_key_raw(private_key),
               info=SEAL_INFO).derive(shared)
    aad = f"tt1|{login}|{server}".encode("utf-8")
    try:
        plain = AESGCM(key).decrypt(nonce, ct, aad)
    except InvalidTag:
        raise SealError("the seal does not open: changed in transit, sealed to another key, or made for another "
                        "login / server") from None
    try:
        inner = json.loads(plain.decode("utf-8"))
        ok = isinstance(inner, dict) and isinstance(inner.get("password"), str)
    except Exception:
        ok = False
    if not ok:
        raise SealError("the seal opened but does not hold a credential")
    if str(inner.get("login")) != str(login) or str(inner.get("server")) != str(server):
        raise SealError("the credential inside is for another login / server")
    return {"login": str(inner["login"]), "server": str(inner["server"]), "password": inner["password"]}


# --- the journal ------------------------------------------------------------------------------------------------------
class Journal:
    """One append-only file per account: which command ids were handed to the broker, and what came back.

    WHY ON DISK, AND WHY BEFORE THE SEND. The platform hands a command out once, but a reply can be lost on the way
    and the worker can die between `order_send` and its answer. Memory survives neither. The line `sending` is
    written and fsynced BEFORE the broker is called, so after any crash the file says "this id may have reached the
    broker" — and such an id is looked up at the broker, never sent again.

    Never delete this folder while commands are open: with it goes the proof of what was sent.
    """

    def __init__(self, path: str | os.PathLike) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._sending: dict[str, dict] = {}
        self._final: dict[str, dict] = {}
        self._interim: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        with open(self.path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    # A torn last line means the write did not finish — and the send comes only after the write.
                    continue
                cid = str(row.get("id"))
                if row.get("state") == "sending":
                    self._sending[cid] = row
                elif row.get("state") == "result":
                    self._final[cid] = row.get("result") or {}
                elif row.get("state") == "interim":
                    self._interim[cid] = row.get("result") or {}

    def _append(self, row: dict) -> None:
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, separators=(",", ":"), default=str) + "\n")
            fh.flush()
            os.fsync(fh.fileno())

    @staticmethod
    def _at() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def sending(self, cid: Any, kind: str, tag: str, ticket: Any, request: dict) -> None:
        row = {"id": cid, "state": "sending", "at": self._at(), "kind": kind, "tag": tag, "ticket": ticket,
               "request": request}
        self._append(row)
        self._sending[str(cid)] = row

    def result(self, cid: Any, result: dict, *, final: bool) -> None:
        if not final and str(cid) in self._interim:
            return                              # one `unknown` line per command is enough
        self._append({"id": cid, "state": "result" if final else "interim", "at": self._at(), "result": result})
        (self._final if final else self._interim)[str(cid)] = result

    def final(self, cid: Any) -> dict | None:
        return self._final.get(str(cid))

    def sent(self, cid: Any) -> dict | None:
        return self._sending.get(str(cid))


# --- the worker -------------------------------------------------------------------------------------------------------
class Worker:
    """Everything done for one broker account: log in, push state, run commands, report what the BROKER said.

    `step()` is one cycle and returns how long to wait before the next one, or `None` when the worker has ended
    (the platform no longer wants the account connected, or the credential changed). `run()` loops it.
    """

    def __init__(self, *, mt5: Any, post: Callable[[str, dict], dict], account_id: Any, login: str, server: str,
                 password: str, cred_revision: int, terminal_path: str | os.PathLike,
                 terminals_dir: str | os.PathLike, journal: Journal, max_lot: float = 1.0,
                 stop_file: str | os.PathLike | None = None, clock: Callable[[], float] = time.monotonic,
                 wall: Callable[[], float] = time.time, stat: Callable[[Any], Any] = os.stat,
                 log: logging.Logger | None = None, on_status: Callable[[str, str], None] | None = None,
                 seq_start: int | None = None, sleep: Callable[[float], None] = time.sleep) -> None:
        self.mt5 = mt5
        self.post = post
        self.account_id = account_id
        self.login = str(login).strip()
        try:
            self._login_no: int | None = int(self.login)
        except ValueError:
            self._login_no = None
        self.server = str(server)
        self._password: str | None = password
        self.cred_revision = cred_revision
        self.terminal_path = terminal_path
        self.terminals_dir = terminals_dir
        self.journal = journal
        self.max_lot = float(max_lot)
        self.stop_file = stop_file
        self.clock = clock
        self.wall = wall
        self._stat = stat
        self.sleep = sleep
        self.account_reads = 0        # how often account_info was asked in the last start, until it matched
        self.account_wait_s = 0.0     # ... and how long that took (0.0 = it matched at the first read)
        self.log = log or logging.getLogger("tt_bridge.worker")
        self.on_status = on_status
        SECRETS.add(password)
        # `seq` must keep rising across a restart of this process; wall-clock milliseconds at start do that
        # (one cycle adds 1, one second of real time adds 1000).
        self.seq = int(wall() * 1000) if seq_start is None else int(seq_start)

        self.status = "connecting"
        self.detail = ""
        self.initialized = False
        self.ended = False
        self._path_refused = False
        self._silent_cycles = 0
        self._connect_failures = 0
        self._next_connect_at = 0.0
        self._need_full = True
        self._last_full_at = 0.0
        self._need_symbols = True
        self._last_symbols_at = 0.0
        self._sent_all_symbols = False
        self._history_due = True
        self._last_history_at = 0.0
        self.watch: list[str] = []
        self.chart: dict | None = None
        self.fast = False
        self.tick_s: float | None = None         # 1.1.0: the pace of the chart's small messages; None = none are sent
        self._last_state_at = -1e9               # clock() when the last state message was done (its answer handled)
        self._tick_hold_until = -1e9             # no small message before this clock() (one failed, or was slow)
        self._tick_n = 0
        self.book_wanted = False                 # the page has the depth-of-market panel open (the state answer says so)
        self._book_sym: str | None = None        # the symbol whose depth of market this terminal is subscribed to
        self._book_none: str | None = None       # the symbol for which the terminal refused a subscription
        self.history_from = 0
        self._quotes: dict[str, dict] = {}       # symbol -> {"key": (time_msc, bid, ask), "changed_at": mono | None}
        self._points: dict[str, float] = {}      # symbol -> point, for spread_points
        self._server_seen: int | None = None     # newest broker server second seen in any quote
        self._send_mono: dict[str, float] = {}   # command id -> clock() of the send attempt (this process)
        self._first_seen: dict[str, float] = {}  # command id -> clock() when first asked to reconcile it
        self._last_asked: dict[str, float] = {}
        self._unsent_results: list[tuple[dict, int]] = []   # results whose POST failed; tried again next cycle

    # -- status ------------------------------------------------------------------------------------------------------
    def _set_status(self, status: str, detail: str = "") -> None:
        detail = SECRETS.scrub(detail)[:300]
        if (status, detail) != (self.status, self.detail):
            self.log.info("account %s: %s%s", self.account_id, status, f" - {detail}" if detail else "")
            self.status, self.detail = status, detail
            if self.on_status:
                try:
                    self.on_status(status, detail)
                except Exception:
                    pass

    def _safe(self, name: str, *args: Any, **kwargs: Any) -> Any:
        """Call one MetaTrader read. A read that raises is a read that failed: None, never a default.

        No keywords dictionary is handed over when there are no named arguments (5.310): the package's `order_check`
        and `order_send` take the request unnamed OR by names, and answer (-2, 'Unnamed arguments not allowed') to an
        unnamed request that comes with a keywords dictionary, an EMPTY one too. `fn(*args, **{})` hands one over.
        """
        try:
            fn = getattr(self.mt5, name)
            return fn(*args, **kwargs) if kwargs else fn(*args)
        except Exception as exc:
            self.log.warning("account %s: %s raised %s", self.account_id, name, type(exc).__name__)
            return None

    def _last_error(self) -> str:
        err = self._safe("last_error")
        return SECRETS.scrub(str(err)) if err is not None else "no error text"

    # -- connect / end -----------------------------------------------------------------------------------------------
    def _connect(self) -> None:
        """One login attempt. A failure schedules the next one with a growing wait."""
        try:
            exe = ensure_inside(self.terminal_path, self.terminals_dir)
        except PathRefused as exc:
            # Never retried: the path will not become ours by waiting.
            self._path_refused = True
            self._set_status("error", f"terminal refused: {exc}")
            return
        login = self._login_no
        if login is None:
            self._path_refused = True
            self._set_status("error", "the account login is not a number")
            return
        self._set_status("connecting", "")
        ok = False
        try:
            # portable=True keeps the terminal's data inside its own folder, so two accounts never share one.
            ok = bool(self.mt5.initialize(path=str(exe), login=login, password=self._password, server=self.server,
                                          portable=True, timeout=INIT_TIMEOUT_MS))
        except Exception as exc:
            self.log.warning("account %s: initialize raised %s", self.account_id, type(exc).__name__)
        if ok:
            why_not = self._account_is_ours(login)
            if why_not:
                # No answer, or an answer for somebody else. Nothing is read or traded through it.
                self._safe("shutdown")
                self._fail("error", f"the terminal did not answer as this login: {why_not}")
                return
            why = self._not_our_terminal(exe)
            if why:
                # The login matched, but the program that answered is not the one in OUR folder (or it cannot be
                # told). On a box that also runs other MetaTrader installs this is the one mistake that must never
                # happen, so nothing is read and nothing is sent through it.
                self._safe("shutdown")
                self._fail("error", why)
                return
            self.initialized = True
            self._connect_failures = 0
            self._need_full = self._need_symbols = self._history_due = True
            self._sent_all_symbols = False
            self._quotes.clear()
            self._points.clear()
            self._set_status("connected", "")
            return
        err = self._safe("last_error")
        code = err[0] if isinstance(err, (tuple, list)) and err else None
        self._safe("shutdown")
        self._fail("login_failed" if code == -6 else "error", f"initialize failed: {self._last_error_text(err)}")

    def _account_is_ours(self, login: int) -> str | None:
        """None when `account_info()` answers as `login`; otherwise why not, in words that keep the cases apart.

        WHY A WAIT. The first real run in which MetaTrader accepted the start (29 Dec 2026, 20:32 UTC: `initialize`
        returned TRUE after 12.4 s) failed on the very next line: the one read of the account did not match, and the
        message could not say whether there was NO ANSWER or ANOTHER LOGIN. Those are different faults. A terminal
        that has only just logged in may need a moment before it can be read; so the account is asked again for a
        BOUNDED time (`ACCOUNT_WAIT_S`), and `account_reads` / `account_wait_s` keep what it took, so that a start
        that needed the wait says so. Whether a real terminal ever needs it is NOT KNOWN: the report of the next
        real run is the witness.

        WHAT DOES NOT CHANGE. Until the answer is this login, nothing but `account_info` is read and nothing is
        sent. After the time is up the terminal is left exactly as before: shut down, with the growing wait. The
        other login's number is never written anywhere.
        """
        started = self.clock()
        limit = int(ACCOUNT_WAIT_S / ACCOUNT_POLL_S) + 2      # also a bound in reads: a clock that stands still
        self.account_reads, self.account_wait_s = 0, 0.0
        info, got = None, None
        while True:
            info = self._safe("account_info")
            got = None if info is None else _i(getattr(info, "login", None))
            self.account_reads += 1
            self.account_wait_s = max(0.0, self.clock() - started)
            if info is not None and got == login:
                if self.account_reads > 1:
                    self.log.info("account %s: the account answered as this login at read %d, %.1f s after the start",
                                  self.account_id, self.account_reads, self.account_wait_s)
                return None
            if self.account_wait_s >= ACCOUNT_WAIT_S or self.account_reads >= limit:
                break
            self.sleep(ACCOUNT_POLL_S)
        took = f"{self.account_reads} reads over {self.account_wait_s:.0f} s"
        if info is None:
            return f"account_info gave no answer in {took} (last_error {self._last_error()})"
        if got is None:
            return f"account_info answered without a login number in {took}"
        if got == 0:
            return f"no account is logged in (login 0) after {took}"
        return f"the terminal answers as another account after {took}"

    def _not_our_terminal(self, exe: Path) -> str | None:
        """None when the terminal that answered IS the one this worker started; otherwise the reason, in words.

        `initialize(path=...)` is given our executable, and the login is checked. This is the second witness: the
        terminal itself says which folder it runs from (`terminal_info().path`), and that must be the folder of the
        executable we started. NOT KNOWN (no answer, no path) refuses exactly as a wrong folder does.
        """
        ti = self._safe("terminal_info")
        said = getattr(ti, "path", None) if ti is not None else None
        if not isinstance(said, str) or not said.strip():
            return "the terminal did not say which folder it runs from: cannot tell that it is ours"
        try:
            a = os.path.normcase(str(Path(said).resolve())).rstrip("\\/")
            b = os.path.normcase(str(Path(exe).resolve().parent)).rstrip("\\/")
        except (OSError, RuntimeError, ValueError):
            return "the folder the terminal named cannot be resolved: cannot tell that it is ours"
        if a != b:
            return "another terminal answered (not the one in this account's own folder): disconnected, nothing sent"
        return None

    @staticmethod
    def _last_error_text(err: Any) -> str:
        return SECRETS.scrub(str(err)) if err is not None else "no error text"

    def _fail(self, status: str, detail: str) -> None:
        wait = LOGIN_BACKOFF_S[min(self._connect_failures, len(LOGIN_BACKOFF_S) - 1)]
        self._connect_failures += 1
        self._next_connect_at = self.clock() + wait
        self._set_status(status, f"{detail} (next try in {int(wait)} s)")

    def end(self, why: str) -> None:
        """Log out and forget the password. Called for `desired != connected`, a new credential, and HTTP 401."""
        if self.ended:
            return
        self.ended = True
        self._safe("shutdown")
        self.initialized = False
        SECRETS.discard(self._password)
        self._password = None      # Python cannot wipe a string in place; the reference is dropped, the process ends
        self.log.info("account %s: worker ends - %s", self.account_id, why)

    # -- one cycle ---------------------------------------------------------------------------------------------------
    def step(self) -> float | None:
        if self.ended:
            return None
        now = self.clock()
        if self._tick_due(now):
            return self._tick(now)               # 1.1.0: a small message for the chart; the state keeps its own pace
        self._last_state_at = now
        if not self.initialized and not self._path_refused and now >= self._next_connect_at:
            self._connect()
        msg = self._build_state()
        self._flush_results()
        try:
            reply = self.post("state", msg)
        except Unauthorized:
            self.end("the platform answered 401")
            raise
        except ModuleOff:
            return 60.0                         # keep the link, send nothing, ask again later
        except Exception as exc:
            self.log.warning("account %s: state not delivered (%s)", self.account_id, type(exc).__name__)
            return FAST_S if self.fast else SLOW_S
        arrived = self.clock()                  # the stopwatch for every command's ttl_s starts here
        if not isinstance(reply, dict):
            return SLOW_S
        if reply.get("desired") != "connected" or reply.get("cred_revision") != self.cred_revision:
            self.end("the platform no longer wants this login" if reply.get("desired") != "connected"
                     else "the credential changed")
            return None
        self._take_reply(reply)
        did = False
        for cmd in reply.get("commands") or []:
            res = self.handle_command(cmd, arrived)
            if res is not None:
                self._send_result(res)
                did = True
        for item in reply.get("unresolved") or []:
            res = self.resolve_unresolved(item)
            if res is not None:
                self._send_result(res)
        if did:
            # Right after a command the platform wants the broker's own books: positions, orders, history.
            self._history_due = True
            self._last_state_at = -1e9           # 1.1.0: the next step is a state message, not a chart message
            return 0.0
        if not self.initialized:
            return max(1.0, min(SLOW_S, self._next_connect_at - self.clock()))
        if self._ticking():
            # The state message waits FAST_S from here, exactly as in 1.0.1; the small messages go INTO that wait.
            self._last_state_at = self.clock()
            return min(self.tick_s, FAST_S)      # the first small message; `_tick` then counts down to the next state
        return FAST_S if self.fast else SLOW_S

    # -- 1.1.0: the chart's small messages ---------------------------------------------------------------------------
    # Between two state messages, while a browser has a chart open and the platform named a pace, the two newest bars
    # of that chart and the quote read beside them go to the door `tick`. Nothing else changes: the state message is
    # built and sent as before, FAST_S after the one before it was done, and commands arrive only in ITS answer. A
    # small message that is refused stops them until a state answer offers the pace again; one that fails or takes
    # longer than its own pace stops them for TICK_HOLD_S, so a slow door can hold a state message back once in that
    # time and no more. What a failure MEANS (401, 404, a lost link) stays the state message's business.
    def _ticking(self) -> bool:
        return (self.tick_s is not None and self.fast and self.chart is not None and self.initialized
                and self.status == "connected" and not self._unsent_results)

    def _tick_due(self, now: float) -> bool:
        return self._ticking() and 0.0 <= now - self._last_state_at < FAST_S

    def _tick(self, now: float) -> float:
        chart = self.chart or {}
        left = max(0.0, FAST_S - (now - self._last_state_at))       # until the next state message is due
        ti = self._safe("terminal_info")
        if ti is None or not getattr(ti, "connected", False):
            # Without a link to the broker the terminal still answers reads, from its memory. Old numbers are not sent.
            self.tick_s = None
            return left
        tf_const = getattr(self.mt5, f"TIMEFRAME_{chart.get('tf')}", None)
        rates = self._safe("copy_rates_from_pos", chart.get("symbol"), tf_const, 0, 2) if tf_const is not None else None
        tick = self._safe("symbol_info_tick", chart.get("symbol"))
        rows: list = []
        try:
            # Bar times are the broker's server seconds and leave here exactly as MetaTrader gave them.
            rows = [[int(r["time"]), float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]),
                     int(r["tick_volume"])] for r in (rates if rates is not None else [])]
        except Exception:
            rows = []
        bid, ask = (_f(getattr(tick, "bid", None)), _f(getattr(tick, "ask", None))) if tick is not None else (None, None)
        if not rows or not bid or not ask:
            self.tick_s = None                   # nothing true to say: wait for the state message
            return left
        self._tick_n += 1
        msg: dict[str, Any] = {"account_id": self.account_id, "cred_revision": self.cred_revision, "n": self._tick_n,
                               "symbol": chart["symbol"], "tf": chart["tf"], "bars": rows,
                               "tick": {"bid": bid, "ask": ask, "last": _f(getattr(tick, "last", None)),
                                        "time": _i(getattr(tick, "time", None)), "time_msc": _i(getattr(tick, "time_msc", None))}}
        if self.book_wanted:
            book = self._read_book(chart["symbol"])
            if book is not None:
                msg["book"] = book
            elif self._book_none == chart["symbol"]:
                msg["book_state"] = "none"       # the terminal gave no depth of market for this symbol
        pace = self.tick_s
        try:
            reply = self.post("tick", msg)
        except Exception as exc:
            self.log.info("account %s: chart message not delivered (%s); none is sent for %d s",
                          self.account_id, type(exc).__name__, TICK_HOLD_S)
            self.tick_s = None
            self._tick_hold_until = self.clock() + TICK_HOLD_S
            return max(0.0, FAST_S - (self.clock() - self._last_state_at))
        self.tick_s = _tick_pace(reply.get("tick_s") if isinstance(reply, dict) else None)
        done = self.clock()
        if done - now > pace:                    # slower than its own pace: it would only push the state message back
            self.tick_s = None
            self._tick_hold_until = done + TICK_HOLD_S
        left = max(0.0, FAST_S - (done - self._last_state_at))
        return left if self.tick_s is None else min(self.tick_s, left)

    def _read_book(self, sym: str) -> list | None:
        """The broker's depth of market for one symbol: [[side, price, volume], ...] as the terminal orders it, or
        None. The terminal needs a subscription first; one that it refuses is not asked again for that symbol."""
        if self._book_sym != sym:
            self._book_release()
            if self._book_none == sym:
                return None
            if self._safe("market_book_add", sym):
                self._book_sym = sym
            else:
                self._book_none = sym
                return None
        try:
            rows = getattr(self.mt5, "market_book_get")(sym)
            if rows is None:
                return None
            sells, buys = [], []
            for r in rows:
                side = {1: "SELL", 2: "BUY", 3: "SELL", 4: "BUY"}.get(_i(getattr(r, "type", None)))
                price, vol = _f(getattr(r, "price", None)), _f(getattr(r, "volume_dbl", None))
                if vol is None:
                    vol = _f(getattr(r, "volume", None))
                if side and price and vol is not None:
                    (sells if side == "SELL" else buys).append([side, price, vol])
            # The rows nearest to the spread are kept when the book is deeper than one message carries.
            sells.sort(key=lambda r: r[1])
            buys.sort(key=lambda r: -r[1])
            half = BOOK_ROWS // 2
            return sells[:half][::-1] + buys[:half]          # asks from the farthest down to the best, then bids
        except Exception:
            return None

    def _book_release(self) -> None:
        if self._book_sym is not None:
            self._safe("market_book_release", self._book_sym)
            self._book_sym = None

    def run(self, sleep: Callable[[float], None] = time.sleep) -> None:
        while True:
            wait = self.step()
            if wait is None:
                return
            if wait > 0:
                sleep(wait)

    def _take_reply(self, reply: dict) -> None:
        watch = [s for s in (reply.get("watch") or []) if isinstance(s, str) and s]
        if watch != self.watch:
            self.watch = watch
            self._need_symbols = True
            if self.initialized:
                for s in watch:
                    self._safe("symbol_select", s, True)
            for gone in set(self._quotes) - set(watch):
                self._quotes.pop(gone, None)
        chart = reply.get("chart")
        self.chart = chart if isinstance(chart, dict) and chart.get("symbol") and chart.get("tf") in TIMEFRAMES else None
        self.fast = bool(reply.get("fast"))
        self.tick_s = (_tick_pace(reply.get("tick_s"))
                       if self.chart is not None and self.clock() >= self._tick_hold_until else None)
        self.book_wanted = self.chart is not None and reply.get("book") is True
        if self._book_sym is not None and not (self.book_wanted and self.chart.get("symbol") == self._book_sym):
            self._book_release()                 # the depth panel was closed, or the chart went to another symbol
        if not self.book_wanted:
            self._book_none = None               # asked again when the panel is opened again
        hf = _i(reply.get("history_from"))
        self.history_from = hf if hf and hf > 0 else 0

    # -- the state message -------------------------------------------------------------------------------------------
    def _build_state(self) -> dict:
        self.seq += 1
        now = self.clock()
        msg: dict[str, Any] = {"account_id": self.account_id, "cred_revision": self.cred_revision, "seq": self.seq,
                               "full": False}
        ti = self._safe("terminal_info") if self.initialized else None
        term_connected = bool(getattr(ti, "connected", False)) if ti is not None else None
        if self.initialized:
            if term_connected:
                self._silent_cycles = 0
                if self.status != "connected":
                    self._need_full = True       # the link is back: the platform waits for one whole picture
                    self._set_status("connected", "")
            elif ti is not None:
                self._silent_cycles = 0
                self._set_status("lost", "the terminal has no link to the broker")   # MetaTrader reconnects itself
            else:
                # The terminal process itself is silent. After three cycles the link is rebuilt — with the same
                # growing wait as a failed login, so a dead terminal is not restarted in a loop.
                self._silent_cycles += 1
                self._set_status("lost", "the terminal does not answer")
                if self._silent_cycles >= 3:
                    self._silent_cycles = 0
                    self._safe("shutdown")
                    self.initialized = False
                    self._fail("lost", "the terminal stopped answering")
        ping = _f(getattr(ti, "ping_last", None)) if ti is not None else None
        msg["conn"] = {"status": self.status, "detail": self.detail, "terminal_connected": term_connected,
                       "trade_allowed": (bool(ti.trade_allowed) if ti is not None and hasattr(ti, "trade_allowed") else None),
                       "ping_ms": round(ping / 1000.0, 1) if ping is not None else None}
        if not (self.initialized and term_connected):
            # While the link is down the terminal still answers reads — from its memory. Old numbers are not sent.
            return msg

        # Contract rules first: a quote's spread_points needs the symbol's point.
        if self.watch and (self._need_symbols or now - self._last_symbols_at >= SYMBOLS_EVERY_S):
            rules = {s: r for s in self.watch if (r := self._symbol_rules(s)) is not None}
            if rules:
                msg["symbols"] = rules
                self._need_symbols = False
                self._last_symbols_at = now
        quotes, server_now = self._read_quotes(now)
        if quotes:
            msg["quotes"] = quotes
        msg["server_now"] = server_now

        account = self._read_account()
        positions = self._read_positions()
        orders = self._read_orders()
        if account is not None:
            msg["account"] = account
        if positions is not None:
            msg["positions"] = positions
        if orders is not None:
            msg["orders"] = orders
        if (self._need_full or now - self._last_full_at >= FULL_EVERY_S) \
                and account is not None and positions is not None and orders is not None:
            msg["full"] = True
            self._need_full = False
            self._last_full_at = now

        if not self._sent_all_symbols:
            every = self._safe("symbols_get")
            if every is not None:
                msg["all_symbols"] = [str(s.name) for s in every]
                self._sent_all_symbols = True
        if self.chart is not None:
            bars = self._read_bars(self.chart)
            if bars is not None:
                msg["bars"] = [bars]
        if self._history_due or now - self._last_history_at >= HISTORY_EVERY_S:
            deals, hist = self._read_history(self.history_from)
            if deals is not None:
                msg["deals"] = deals
            if hist is not None:
                msg["hist_orders"] = hist
            if deals is not None and hist is not None:
                self._history_due = False
                self._last_history_at = now
        return msg

    def _read_quotes(self, now: float) -> tuple[dict, int | None]:
        quotes: dict[str, dict] = {}
        newest: int | None = None
        for sym in self.watch:
            tick = self._safe("symbol_info_tick", sym)
            if tick is None:
                continue
            t, msc = _i(getattr(tick, "time", None)), _i(getattr(tick, "time_msc", None))
            bid, ask = _f(getattr(tick, "bid", None)), _f(getattr(tick, "ask", None))
            key = (msc, bid, ask)
            seen = self._quotes.get(sym)
            if seen is None:
                # The first look after connect proves nothing about freshness: this quote may be hours old.
                seen = self._quotes[sym] = {"key": key, "changed_at": None}
            elif key != seen["key"]:
                seen["key"], seen["changed_at"] = key, now
            age = None if seen["changed_at"] is None else round(max(0.0, now - seen["changed_at"]), 1)
            point = self._points.get(sym)
            spread = round((ask - bid) / point, 1) if point and bid is not None and ask is not None else None
            quotes[sym] = {"bid": bid, "ask": ask, "last": _f(getattr(tick, "last", None)), "time": t,
                           "time_msc": msc, "age_s": age, "spread_points": spread}
            if t and (newest is None or t > newest):
                newest = t
        if newest is not None and (self._server_seen is None or newest > self._server_seen):
            self._server_seen = newest
        return quotes, newest

    def _read_account(self) -> dict | None:
        a = self._safe("account_info")
        if a is None:
            return None
        g = lambda n: getattr(a, n, None)                                    # noqa: E731
        return {"login": _i(g("login")), "trade_mode": _i(g("trade_mode")), "name": g("name"), "server": g("server"),
                "company": g("company"), "currency": g("currency"), "leverage": _i(g("leverage")),
                "balance": _f(g("balance")), "equity": _f(g("equity")), "margin": _f(g("margin")),
                "margin_free": _f(g("margin_free")), "margin_level": _f(g("margin_level")), "profit": _f(g("profit")),
                "credit": _f(g("credit")),
                "trade_allowed": None if g("trade_allowed") is None else bool(g("trade_allowed")),
                "trade_expert": None if g("trade_expert") is None else bool(g("trade_expert"))}

    def _read_positions(self) -> list | None:
        rows = self._safe("positions_get")
        if rows is None:
            return None                         # NOT an empty list: "could not read" is not "holds nothing"
        out = []
        for p in rows:
            g = lambda n, p=p: getattr(p, n, None)                           # noqa: E731
            out.append({"ticket": _i(g("ticket")), "identifier": _i(g("identifier")), "symbol": g("symbol"),
                        "type": {0: "BUY", 1: "SELL"}.get(_i(g("type"))), "volume": _f(g("volume")),
                        "price_open": _f(g("price_open")), "sl": _f(g("sl")), "tp": _f(g("tp")),
                        "price_current": _f(g("price_current")), "profit": _f(g("profit")), "swap": _f(g("swap")),
                        "time": _i(g("time")), "time_msc": _i(g("time_msc")), "magic": _i(g("magic")),
                        "comment": g("comment")})
        return out

    @staticmethod
    def _order_row(o: Any) -> dict:
        g = lambda n: getattr(o, n, None)                                    # noqa: E731
        return {"ticket": _i(g("ticket")), "symbol": g("symbol"), "type": ORDER_TYPE_NAMES.get(_i(g("type")), "OTHER"),
                "state": ORDER_STATE_NAMES.get(_i(g("state")), str(g("state"))),
                "volume_initial": _f(g("volume_initial")), "volume_current": _f(g("volume_current")),
                "price_open": _f(g("price_open")), "price_stoplimit": _f(g("price_stoplimit")), "sl": _f(g("sl")),
                "tp": _f(g("tp")), "price_current": _f(g("price_current")), "time_setup": _i(g("time_setup")),
                "time_expiration": _i(g("time_expiration")),
                "type_time": ORDER_TIME_NAMES.get(_i(g("type_time")), str(g("type_time"))), "magic": _i(g("magic")),
                "comment": g("comment")}

    def _read_orders(self) -> list | None:
        rows = self._safe("orders_get")
        return None if rows is None else [self._order_row(o) for o in rows]

    def _symbol_rules(self, sym: str) -> dict | None:
        self._safe("symbol_select", sym, True)
        s = self._safe("symbol_info", sym)
        if s is None:
            return None
        g = lambda n: getattr(s, n, None)                                    # noqa: E731
        point = _f(g("point"))
        if point:
            self._points[sym] = point
        tick = self._safe("symbol_info_tick", sym)
        buy = sell = None
        if tick is not None:
            ask, bid = _f(getattr(tick, "ask", None)), _f(getattr(tick, "bid", None))
            # None when the broker gives no margin figure; it is sent as null, never estimated here.
            if ask:
                buy = _f(self._safe("order_calc_margin", self.mt5.ORDER_TYPE_BUY, sym, 1.0, ask))
            if bid:
                sell = _f(self._safe("order_calc_margin", self.mt5.ORDER_TYPE_SELL, sym, 1.0, bid))
        return {"digits": _i(g("digits")), "point": point, "tick_size": _f(g("trade_tick_size")),
                "tick_value": _f(g("trade_tick_value")), "tick_value_loss": _f(g("trade_tick_value_loss")),
                "tick_value_profit": _f(g("trade_tick_value_profit")), "contract_size": _f(g("trade_contract_size")),
                "volume_min": _f(g("volume_min")), "volume_max": _f(g("volume_max")), "volume_step": _f(g("volume_step")),
                "stops_level": _i(g("trade_stops_level")), "freeze_level": _i(g("trade_freeze_level")),
                "filling_mode": _i(g("filling_mode")), "expiration_mode": _i(g("expiration_mode")),
                "order_mode": _i(g("order_mode")), "trade_mode": _i(g("trade_mode")),
                "currency_profit": g("currency_profit"), "currency_margin": g("currency_margin"),
                "margin_1lot_buy": buy, "margin_1lot_sell": sell, "description": g("description"), "path": g("path")}

    def _read_bars(self, chart: dict) -> dict | None:
        tf_const = getattr(self.mt5, f"TIMEFRAME_{chart['tf']}", None)
        count = _i(chart.get("count")) or 300
        count = max(1, min(MAX_BARS, count))
        if tf_const is None:
            return None
        self._safe("symbol_select", chart["symbol"], True)
        rates = self._safe("copy_rates_from_pos", chart["symbol"], tf_const, 0, count)
        if rates is None or len(rates) == 0:
            return None
        try:
            # Bar times are the broker's server seconds and leave here exactly as MetaTrader gave them.
            rows = [[int(r["time"]), float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]),
                     int(r["tick_volume"])] for r in rates]
        except Exception as exc:
            self.log.warning("account %s: bars unreadable (%s)", self.account_id, type(exc).__name__)
            return None
        return {"symbol": chart["symbol"], "tf": chart["tf"], "bars": rows}

    def _history_range(self, seconds_back: int | None, since: int = 0) -> tuple[datetime, datetime]:
        """The [from, to] for a history read.

        MT5 history times are the BROKER'S SERVER wall-clock seconds. They are passed through untouched: a server
        second goes in as `datetime.fromtimestamp(x, tz=utc)` — which the package turns back into the same number —
        and nothing here ever shifts it by an offset. The PC clock appears only as a loose outer bound (three days
        of slack on the far side), never as a time that is stored, sent or compared.
        """
        base = max(int(self.wall()), self._server_seen or 0)
        frm = since if since > 0 else base - (seconds_back or 0)
        return (datetime.fromtimestamp(max(0, frm), tz=timezone.utc),
                datetime.fromtimestamp(base + 3 * 86400, tz=timezone.utc))

    @staticmethod
    def _deal_row(d: Any) -> dict:
        g = lambda n: getattr(d, n, None)                                    # noqa: E731
        dtype = _i(g("type"))
        return {"ticket": _i(g("ticket")), "order": _i(g("order")), "position_id": _i(g("position_id")),
                "time": _i(g("time")), "time_msc": _i(g("time_msc")), "type": DEAL_TYPE_NAMES.get(dtype, "OTHER"),
                "entry": DEAL_ENTRY_NAMES.get(_i(g("entry")), "") if dtype in (0, 1) else "", "symbol": g("symbol"),
                "volume": _f(g("volume")), "price": _f(g("price")), "profit": _f(g("profit")),
                "commission": _f(g("commission")), "swap": _f(g("swap")), "fee": _f(g("fee")), "magic": _i(g("magic")),
                "comment": g("comment"), "reason": DEAL_REASON_NAMES.get(_i(g("reason")), str(g("reason")))}

    @staticmethod
    def _hist_row(o: Any) -> dict:
        g = lambda n: getattr(o, n, None)                                    # noqa: E731
        return {"ticket": _i(g("ticket")), "position_id": _i(g("position_id")), "time_setup": _i(g("time_setup")),
                "time_done": _i(g("time_done")), "type": ORDER_TYPE_NAMES.get(_i(g("type")), "OTHER"),
                "state": ORDER_STATE_NAMES.get(_i(g("state")), str(g("state"))), "symbol": g("symbol"),
                "volume_initial": _f(g("volume_initial")), "volume_current": _f(g("volume_current")),
                "price_open": _f(g("price_open")), "price_stoplimit": _f(g("price_stoplimit")), "sl": _f(g("sl")),
                "tp": _f(g("tp")), "magic": _i(g("magic")), "comment": g("comment")}

    def _read_history(self, history_from: int) -> tuple[list | None, list | None]:
        frm, to = self._history_range(HISTORY_DEFAULT_DAYS * 86400, since=history_from)
        deals = self._safe("history_deals_get", frm, to)
        hist = self._safe("history_orders_get", frm, to)
        return (None if deals is None else [self._deal_row(d) for d in deals],
                None if hist is None else [self._hist_row(o) for o in hist])

    # -- results -----------------------------------------------------------------------------------------------------
    def _result(self, cid: Any, outcome: str, *, guard: str | None = None, retcode: int | None = None,
                comment: str | None = None, order: Any = None, deal: Any = None, price: Any = None,
                volume: Any = None, bid: Any = None, ask: Any = None, latency_ms: int | None = None,
                request: dict | None = None) -> dict:
        return {"account_id": self.account_id, "command_id": cid, "outcome": outcome, "retcode": retcode,
                "retcode_name": (RETCODE_NAMES.get(retcode, f"RETCODE_{retcode}") if retcode is not None else None),
                "comment": SECRETS.scrub(str(comment))[:300] if comment is not None else None,
                "order": _nz(_i(order)), "deal": _nz(_i(deal)), "price": _nz(_f(price)), "volume": _nz(_f(volume)),
                "bid": _nz(_f(bid)), "ask": _nz(_f(ask)), "guard": guard, "latency_ms": latency_ms, "request": request}

    def _refuse(self, cmd: dict, guard: str, why: str) -> dict:
        """A command that never reaches the broker. It is final: the same id is not tried again later."""
        res = self._result(cmd.get("id"), "not_executed", guard=guard, comment=why)
        self.journal.result(cmd.get("id"), res, final=True)
        self._log_command(cmd, res)
        return res

    def _log_command(self, cmd: dict, res: dict) -> None:
        self.log.info("command id=%s kind=%s symbol=%s volume=%s outcome=%s retcode=%s guard=%s order=%s",
                      cmd.get("id"), cmd.get("kind"), cmd.get("symbol") or "-", cmd.get("volume"), res.get("outcome"),
                      res.get("retcode"), res.get("guard") or "-", res.get("order") or "-")

    def _send_result(self, res: dict, tries: int = 0) -> None:
        try:
            self.post("result", res)
        except Unauthorized:
            self.end("the platform answered 401")
            raise
        except Exception as exc:
            # The journal already holds it. It is offered again for a few cycles; after that it waits in the
            # journal until the platform lists the command as `unresolved` — a result is never lost by this,
            # and a door that keeps saying no is not knocked on for ever.
            self.log.warning("account %s: result for %s not delivered (%s)%s", self.account_id,
                             res.get("command_id"), type(exc).__name__,
                             "" if tries + 1 < RESULT_RETRIES else " - kept in the journal, no more retries")
            if tries + 1 < RESULT_RETRIES:
                self._unsent_results.append((res, tries + 1))

    def _flush_results(self) -> None:
        waiting, self._unsent_results = self._unsent_results, []
        for res, tries in waiting:
            self._send_result(res, tries)

    # -- guards ------------------------------------------------------------------------------------------------------
    def _stop_engaged(self) -> tuple[bool, str]:
        """(True, why) when the stop file is there OR its presence cannot be determined.

        `os.path.exists` answers False for "access denied" and for "the drive is gone" — which is how an older
        executor read an unreadable stop file as "clear". Only a plain "no such file" means clear here.
        """
        if not self.stop_file:
            return True, "no stop file is configured, so its state cannot be known"
        try:
            self._stat(self.stop_file)
        except FileNotFoundError:
            return False, ""
        except Exception as exc:
            return True, f"the stop file cannot be read ({type(exc).__name__})"
        return True, "the stop file is present"

    def _account_guard(self) -> tuple[str, str] | None:
        """Read the account NOW and refuse unless it is this login and the broker calls it DEMO.

        Called immediately before every trade request. There is no setting that lets a live order through in this
        version, and none may be added here: the broker's own word (`trade_mode`) is the only witness, and what the
        user said the account is decides nothing.
        """
        info = self._safe("account_info")
        if info is None:
            return "TRADE_MODE_UNKNOWN", "the account cannot be read, so it is not known to be a demo account"
        if self._login_no is None or _i(getattr(info, "login", None)) != self._login_no:
            return "LOGIN_MISMATCH", "the terminal is logged in to a different account"
        raw = getattr(info, "trade_mode", None)
        mode = None if isinstance(raw, (str, bool, float)) else _i(raw)     # only a whole number is the broker's word
        if mode is None:
            return "TRADE_MODE_UNKNOWN", "the broker did not say whether this account is demo or real"
        if mode != DEMO:
            return "LIVE_ACCOUNT", f"the broker says this account is not DEMO (trade_mode {mode}); no order is sent"
        return None

    @staticmethod
    def _validate(cmd: Any) -> str | None:
        """Why a command is malformed, or None. Nothing absent is ever filled in — least of all a lot size."""
        if not isinstance(cmd, dict):
            return "the command is not an object"
        kind = cmd.get("kind")
        if kind not in KINDS:
            return f"unknown kind {kind!r}"
        if not isinstance(cmd.get("tag"), str) or not cmd["tag"]:
            return "no tag"
        comment = cmd.get("comment")
        if comment not in (None, "") and not (isinstance(comment, str) and tag_matches(comment, cmd["tag"])):
            return "the comment does not begin with the tag"
        if not _is_num(cmd.get("ttl_s")) or cmd["ttl_s"] <= 0:
            return "no ttl_s"
        for name in ("sl", "tp", "price", "stoplimit", "volume"):
            v = cmd.get(name)
            if v is not None and (not _is_num(v) or v < 0):
                return f"{name} is not a number"
        for name in ("deviation", "magic", "expire_minutes", "ticket"):
            v = cmd.get(name)
            if v is not None and (not _is_int(v) or v < 0):
                return f"{name} is not a whole number"
        if kind in ("open", "pending"):
            if not isinstance(cmd.get("symbol"), str) or not cmd["symbol"]:
                return "no symbol"
            if not cmd.get("volume"):
                return "no volume"                  # an older executor put 0.01 here. This one refuses.
        if kind == "open" and cmd.get("side") not in ("BUY", "SELL"):
            return "side is not BUY or SELL"
        if kind == "pending":
            if cmd.get("order_type") not in PENDING_TYPES:
                return "order_type is not a pending type"
            if not cmd.get("price"):
                return "no price"
            if cmd["order_type"].endswith("STOP_LIMIT") and not cmd.get("stoplimit"):
                return "a stop-limit order needs stoplimit"
        if kind in ("pending", "modify_order") and cmd.get("expire_minutes") == 0:
            return "expire_minutes is 0"
        if kind in ("modify", "close", "cancel", "modify_order") and not cmd.get("ticket"):
            return "no ticket"
        if kind == "close" and cmd.get("volume") == 0:
            return "volume is 0"
        return None

    # -- commands ----------------------------------------------------------------------------------------------------
    def handle_command(self, cmd: Any, arrived: float) -> dict | None:
        """Run one command and return its result (already journaled). `arrived` = clock() of the reply it came in."""
        cid = cmd.get("id") if isinstance(cmd, dict) else None
        if cid is None:
            self.log.error("account %s: a command without an id was dropped", self.account_id)
            return None
        done = self.journal.final(cid)
        if done is not None:
            # Seen before and settled: the stored answer is repeated. Nothing goes to the broker.
            self.log.info("command id=%s already settled (%s): reported again, not sent", cid, done.get("outcome"))
            return done
        sent = self.journal.sent(cid)
        if sent is not None:
            # Seen before and NOT settled (a crash, or a lost answer): look at the broker, never send again.
            return self._settle(cid, sent.get("tag") or "", sent.get("kind") or "", sent.get("ticket"),
                                sent.get("request"), was_sent=True)
        bad = self._validate(cmd)
        if bad is not None:
            return self._refuse(cmd, "BAD_COMMAND", bad)
        return self._execute(cmd, arrived)

    def _too_old(self, cmd: dict, arrived: float) -> bool:
        return self.clock() - arrived > float(cmd["ttl_s"])

    def _execute(self, cmd: dict, arrived: float) -> dict:
        kind = cmd["kind"]
        if self._too_old(cmd, arrived):
            return self._refuse(cmd, "TOO_OLD", f"more than {cmd['ttl_s']} s passed before it could be sent")
        ti = self._safe("terminal_info") if self.initialized else None
        if ti is None or not getattr(ti, "connected", False):
            return self._refuse(cmd, "NOT_CONNECTED", "the terminal has no link to the broker")
        blocked = self._account_guard()
        if blocked is not None:
            return self._refuse(cmd, *blocked)
        if kind in ADDS_EXPOSURE:
            engaged, why = self._stop_engaged()
            if engaged:
                return self._refuse(cmd, "GLOBAL_STOP", why)
        if kind in ("open", "pending") and float(cmd["volume"]) > self.max_lot + 1e-9:
            return self._refuse(cmd, "MAX_LOT", f"volume {cmd['volume']} is above this bridge's limit {self.max_lot}")

        built = self._build_request(cmd)
        if isinstance(built, tuple):
            return self._refuse(cmd, *built)
        request: dict = built

        check_note = None
        check = self._safe("order_check", request)
        check_rc = _i(getattr(check, "retcode", None)) if check is not None else None
        if check is None or check_rc not in (0, RC_DONE):
            text = (f"order_check: {getattr(check, 'comment', '')}" if check is not None
                    else f"order_check gave no answer: {self._last_error()}")
            if kind in ADDS_EXPOSURE:
                res = self._result(cmd["id"], "not_executed", guard="ORDER_CHECK", retcode=check_rc, comment=text,
                                   request=request)
                self.journal.result(cmd["id"], res, final=True)
                self._log_command(cmd, res)
                return res
            # close / cancel / modify: the check is a note, never a gate. A pre-flight that will not let a
            # position be closed is the kill-switch-that-blocks-closes defect again. The broker decides.
            check_note = text
            self.log.warning("command id=%s kind=%s: %s - sent anyway, the broker decides", cmd["id"], kind, text)

        blocked = self._account_guard()             # again: this is the read "immediately before" the send
        if blocked is not None:
            return self._refuse(cmd, *blocked)
        if self._too_old(cmd, arrived):
            return self._refuse(cmd, "TOO_OLD", f"more than {cmd['ttl_s']} s passed before it could be sent")

        self.journal.sending(cmd["id"], kind, cmd["tag"], cmd.get("ticket"), request)   # on disk BEFORE the broker
        started = self.clock()
        self._send_mono[str(cmd["id"])] = started
        answer = None
        failure = None
        try:
            answer = self.mt5.order_send(request)
        except Exception as exc:
            failure = f"order_send raised {type(exc).__name__}"
        latency = int(round((self.clock() - started) * 1000))

        if answer is None:
            # No answer is not "no order". Ask the broker's books at once; if they do not show it yet it is UNKNOWN.
            why = failure or f"order_send gave no answer: {self._last_error()}"
            self.log.error("command id=%s kind=%s: %s - looking it up at the broker", cmd["id"], kind, why)
            res = self._settle(cmd["id"], cmd["tag"], kind, cmd.get("ticket"), request, was_sent=True, note=why)
            res["latency_ms"] = latency
            return res

        rc = _i(getattr(answer, "retcode", None))
        g = lambda n: getattr(answer, n, None)                               # noqa: E731
        fields = dict(retcode=rc, comment=g("comment"), order=g("order"), deal=g("deal"), price=g("price"),
                      volume=g("volume"), bid=g("bid"), ask=g("ask"), latency_ms=latency, request=request)
        if check_note:
            fields["comment"] = f"{g('comment') or ''} [{check_note}]".strip()
        if rc == RC_DONE or (rc == RC_PLACED and kind in ("pending", "modify_order", "cancel")):
            res = self._result(cmd["id"], "done", **fields)
        elif rc == RC_PARTIAL:
            res = self._result(cmd["id"], "partial", **fields)     # `volume` is what the broker filled
        elif rc == RC_PLACED:
            # A market order "placed" but not yet dealt: only the broker's books can say how it ended.
            res = self._settle(cmd["id"], cmd["tag"], kind, cmd.get("ticket"), request, was_sent=True,
                               note="the broker answered PLACED for a market order")
            res["latency_ms"] = latency
            return res
        else:
            res = self._result(cmd["id"], "rejected", **fields)
        self.journal.result(cmd["id"], res, final=True)
        self._log_command(cmd, res)
        return res

    def _filling(self, info: Any) -> int:
        """FOK when the symbol allows it, else IOC, else RETURN — read from the broker's own bitmask."""
        mask = _i(getattr(info, "filling_mode", None)) or 0
        if mask & 1:
            return self.mt5.ORDER_FILLING_FOK
        if mask & 2:
            return self.mt5.ORDER_FILLING_IOC
        return self.mt5.ORDER_FILLING_RETURN

    def _symbol(self, symbol: str) -> tuple[Any, Any]:
        self._safe("symbol_select", symbol, True)
        info = self._safe("symbol_info", symbol)
        tick = self._safe("symbol_info_tick", symbol) if info is not None else None
        return info, tick

    def _expiry(self, request: dict, minutes: int | None, tick: Any) -> str | None:
        """Good-till-cancelled, or a time on the BROKER'S clock. The PC clock is never used for an expiry."""
        if minutes is None:
            request["type_time"] = self.mt5.ORDER_TIME_GTC
            return None
        t = _i(getattr(tick, "time", None)) if tick is not None else None
        # The newest server second seen in ANY quote: a symbol in its daily break has an old tick time, and an
        # expiry counted from it would come early.
        now_server = max(t or 0, self._server_seen or 0)
        if now_server <= 0:
            return "the broker's time is not known, so an expiry cannot be set"
        request["type_time"] = self.mt5.ORDER_TIME_SPECIFIED
        request["expiration"] = int(now_server) + int(minutes) * 60
        return None

    def _build_request(self, cmd: dict) -> dict | tuple[str, str]:
        """The MqlTradeRequest for a command, or (guard, why). Volumes go out exactly as given: never rounded up."""
        m, kind = self.mt5, cmd["kind"]
        comment = (cmd.get("comment") or cmd["tag"])[:31]
        extra: dict[str, Any] = {"comment": comment}
        if cmd.get("magic") is not None:
            extra["magic"] = int(cmd["magic"])

        if kind == "open":
            info, tick = self._symbol(cmd["symbol"])
            if info is None:
                return "SYMBOL_UNKNOWN", f"the broker does not know {cmd['symbol']}"
            buy = cmd["side"] == "BUY"
            price = _f(getattr(tick, "ask" if buy else "bid", None)) if tick is not None else None
            if not price:
                return "SYMBOL_UNKNOWN", f"the broker gives no price for {cmd['symbol']}"
            req = {"action": m.TRADE_ACTION_DEAL, "symbol": cmd["symbol"], "volume": float(cmd["volume"]),
                   "type": m.ORDER_TYPE_BUY if buy else m.ORDER_TYPE_SELL, "price": price,
                   "type_time": m.ORDER_TIME_GTC, "type_filling": self._filling(info), **extra}
            for k in ("sl", "tp"):
                if cmd.get(k):
                    req[k] = float(cmd[k])
            if cmd.get("deviation") is not None:
                req["deviation"] = int(cmd["deviation"])
            return req

        if kind == "pending":
            info, tick = self._symbol(cmd["symbol"])
            if info is None:
                return "SYMBOL_UNKNOWN", f"the broker does not know {cmd['symbol']}"
            req = {"action": m.TRADE_ACTION_PENDING, "symbol": cmd["symbol"], "volume": float(cmd["volume"]),
                   "type": getattr(m, f"ORDER_TYPE_{cmd['order_type']}"), "price": float(cmd["price"]),
                   "type_filling": m.ORDER_FILLING_RETURN, **extra}
            if cmd["order_type"].endswith("STOP_LIMIT"):
                req["stoplimit"] = float(cmd["stoplimit"])     # `price` is the trigger, `stoplimit` the limit price
            for k in ("sl", "tp"):
                if cmd.get(k):
                    req[k] = float(cmd[k])
            bad = self._expiry(req, cmd.get("expire_minutes"), tick)
            return ("NOT_CONNECTED", bad) if bad else req

        if kind in ("modify", "close"):
            rows = self._safe("positions_get", ticket=int(cmd["ticket"]))
            if rows is None:
                return "NOT_CONNECTED", "the broker's positions cannot be read"
            if len(rows) == 0:
                return "BAD_COMMAND", f"position {cmd['ticket']} is not open at the broker"
            pos = rows[0]
            if cmd.get("symbol") and cmd["symbol"] != pos.symbol:
                return "BAD_COMMAND", f"position {cmd['ticket']} is {pos.symbol}, not {cmd['symbol']}"
            if kind == "modify":
                # In MetaTrader 0 means "none": a null SL or TP removes it.
                return {"action": m.TRADE_ACTION_SLTP, "position": int(cmd["ticket"]), "symbol": pos.symbol,
                        "sl": float(cmd.get("sl") or 0.0), "tp": float(cmd.get("tp") or 0.0), **extra}
            info, tick = self._symbol(pos.symbol)
            if info is None:
                return "SYMBOL_UNKNOWN", f"the broker does not know {pos.symbol}"
            is_buy = _i(pos.type) == 0
            price = _f(getattr(tick, "bid" if is_buy else "ask", None)) if tick is not None else None
            if not price:
                return "SYMBOL_UNKNOWN", f"the broker gives no price for {pos.symbol}"
            volume = float(cmd["volume"]) if cmd.get("volume") is not None else float(pos.volume)
            req = {"action": m.TRADE_ACTION_DEAL, "position": int(cmd["ticket"]), "symbol": pos.symbol,
                   "volume": volume, "type": m.ORDER_TYPE_SELL if is_buy else m.ORDER_TYPE_BUY, "price": price,
                   "type_time": m.ORDER_TIME_GTC, "type_filling": self._filling(info), **extra}
            if cmd.get("deviation") is not None:
                req["deviation"] = int(cmd["deviation"])
            return req

        rows = self._safe("orders_get", ticket=int(cmd["ticket"]))                     # cancel / modify_order
        if rows is None:
            return "NOT_CONNECTED", "the broker's orders cannot be read"
        if len(rows) == 0:
            return "BAD_COMMAND", f"order {cmd['ticket']} is not pending at the broker"
        order = rows[0]
        if kind == "cancel":
            return {"action": m.TRADE_ACTION_REMOVE, "order": int(cmd["ticket"]), **extra}
        # modify_order: a null price / stoplimit keeps the order's own; a null SL / TP means none, as in `modify`.
        req = {"action": m.TRADE_ACTION_MODIFY, "order": int(cmd["ticket"]), "symbol": order.symbol,
               "price": float(cmd["price"]) if cmd.get("price") else float(order.price_open),
               "sl": float(cmd.get("sl") or 0.0), "tp": float(cmd.get("tp") or 0.0), **extra}
        if _i(order.type) in (6, 7):
            req["stoplimit"] = float(cmd["stoplimit"]) if cmd.get("stoplimit") else float(order.price_stoplimit)
        _, tick = self._symbol(order.symbol)
        bad = self._expiry(req, cmd.get("expire_minutes"), tick)
        return ("NOT_CONNECTED", bad) if bad else req

    # -- never assumed: settle a send by the broker's own books ------------------------------------------------------
    def resolve_unresolved(self, item: Any) -> dict | None:
        """The platform says: you took this command and never answered. Find out what the broker shows."""
        if not isinstance(item, dict) or item.get("id") is None:
            return None
        cid = item["id"]
        done = self.journal.final(cid)
        if done is not None:
            return done
        key = str(cid)
        now = self.clock()
        if now - self._last_asked.get(key, -1e9) < UNRESOLVED_EVERY_S:
            return None
        self._last_asked[key] = now
        sent = self.journal.sent(cid)
        if sent is not None:
            return self._settle(cid, sent.get("tag") or item.get("tag") or "", sent.get("kind") or "",
                                sent.get("ticket"), sent.get("request"), was_sent=True)
        # Not in the journal: this bridge never called the broker for it (the reply that carried it was lost).
        # The broker is searched all the same, in case the journal is not the one that was there at the time.
        return self._settle(cid, item.get("tag") or "", item.get("kind") or "", item.get("ticket"), None,
                            was_sent=False)

    def _settle(self, cid: Any, tag: str, kind: str, ticket: Any, request: dict | None, *, was_sent: bool,
                note: str | None = None) -> dict:
        key = str(cid)
        since = self._send_mono.get(key)
        if since is None:
            # A send made by an earlier process: this clock did not see it, so the wait starts at the first look.
            since = self._first_seen.setdefault(key, self.clock())
        found = self._look_up(cid, tag, kind, ticket, request, was_sent)
        cmd_for_log = {"id": cid, "kind": kind, "symbol": (request or {}).get("symbol"),
                       "volume": (request or {}).get("volume")}
        if found is not None and found["outcome"] != "unknown":
            found["request"] = request
            self.journal.result(cid, found, final=True)
            self._log_command(cmd_for_log, found)
            return found
        waited = self.clock() - since
        if found is None and waited >= ABSENT_AFTER_S:
            if not was_sent:
                why = "this bridge's journal holds no send for it, and the broker does not show it"
            elif kind in ("open", "pending", "close"):
                why = ("sent, never answered, and after %d s it is in none of the broker's orders, positions or "
                       "history" % int(waited))
            else:
                why = "sent, never answered, and after %d s the broker does not show the change" % int(waited)
            res = self._result(cid, "not_executed", guard="NOT_FOUND_AT_BROKER", comment=why, request=request)
            self.journal.result(cid, res, final=True)
            self._log_command(cmd_for_log, res)
            return res
        res = found or self._result(cid, "unknown", comment=note or "sent; no answer; not found at the broker yet",
                                    request=request)
        res["request"] = request
        self.journal.result(cid, res, final=False)
        self._log_command(cmd_for_log, res)
        return res

    def _look_up(self, cid: Any, tag: str, kind: str, ticket: Any, request: dict | None, was_sent: bool) -> dict | None:
        """What the broker shows for this command.

        Returns a result (done / partial / rejected), or a result with outcome `unknown` when the books could not be
        read or have not settled, or None when every book WAS read and none of them shows it. "Could not read" is
        never allowed to mean "is not there".
        """
        ti = self._safe("terminal_info") if self.initialized else None
        if ti is None or not getattr(ti, "connected", False):
            return self._result(cid, "unknown", comment="the broker cannot be asked: no link")
        point_like = 1e-9                      # "more than nothing" for a volume
        if kind in ("open", "pending", "close"):
            if not tag:
                return self._result(cid, "unknown", comment="no tag to search the broker's books by")
            frm, to = self._history_range(RECONCILE_DAYS * 86400)
            orders, positions = self._safe("orders_get"), self._safe("positions_get")
            hist, deals = self._safe("history_orders_get", frm, to), self._safe("history_deals_get", frm, to)
            if orders is None or positions is None or hist is None or deals is None:
                return self._result(cid, "unknown", comment="the broker's books could not all be read")
            live = [o for o in orders if tag_matches(getattr(o, "comment", ""), tag)]
            held = [p for p in positions if tag_matches(getattr(p, "comment", ""), tag)]
            old = [o for o in hist if tag_matches(getattr(o, "comment", ""), tag)]
            dealt = [d for d in deals if tag_matches(getattr(d, "comment", ""), tag)]
            if not (live or held or old or dealt):
                return None
            order_ticket = (live or old or [None])[0]
            order_ticket = getattr(order_ticket, "ticket", None) if order_ticket is not None else None
            if kind == "pending":
                if old and not live and not held and all(_i(o.state) == ST_REJECTED for o in old):
                    return self._result(cid, "rejected", comment="the broker's history shows the order REJECTED",
                                        order=order_ticket)
                shown = (live or old or [None])[0]
                return self._result(cid, "done", comment="found at the broker by its tag", order=order_ticket,
                                    volume=getattr(shown, "volume_initial", None))
            filled = sum(float(d.volume) for d in dealt)
            if filled <= point_like and held and kind == "open":
                filled = sum(float(p.volume) for p in held)
            if filled > point_like:
                asked = _f((request or {}).get("volume"))
                if asked is None and old:
                    asked = _f(old[0].volume_initial)
                last = dealt[-1] if dealt else None
                whole = asked is None or filled >= asked - 1e-9
                if whole and old and any(_i(o.state) == ST_PARTIAL for o in old):
                    whole = False
                return self._result(cid, "done" if whole else "partial", comment="found at the broker by its tag",
                                    order=order_ticket or getattr(last, "order", None),
                                    deal=getattr(last, "ticket", None), price=getattr(last, "price", None),
                                    volume=filled)
            if old and all(_i(o.state) in (ST_CANCELED, ST_REJECTED, ST_EXPIRED) for o in old):
                state = ORDER_STATE_NAMES.get(_i(old[0].state), "?")
                return self._result(cid, "rejected", order=order_ticket,
                                    comment=f"the broker's history shows the order {state} with nothing filled")
            return self._result(cid, "unknown", order=order_ticket,
                                comment="the broker has the order but shows no deal for it yet")

        if not was_sent or request is None:
            return None            # nothing was sent from here, and these kinds leave no tag to search by
        want = lambda k: float(request.get(k) or 0.0)                        # noqa: E731
        near = lambda a, b: abs(float(a or 0.0) - float(b or 0.0)) <= 1e-9 * max(1.0, abs(float(b or 0.0)))  # noqa: E731
        if kind == "modify":
            rows = self._safe("positions_get", ticket=int(ticket or 0))
            if rows is None:
                return self._result(cid, "unknown", comment="the broker's positions could not be read")
            if len(rows) and near(rows[0].sl, want("sl")) and near(rows[0].tp, want("tp")):
                return self._result(cid, "done", comment="the position carries the SL / TP that were asked")
            return None
        rows = self._safe("orders_get", ticket=int(ticket or 0))
        if rows is None:
            return self._result(cid, "unknown", comment="the broker's orders could not be read")
        if kind == "cancel":
            if len(rows):
                return None                          # still pending: the cancel did not happen
            past = self._safe("history_orders_get", ticket=int(ticket or 0))
            if past is None:
                return self._result(cid, "unknown", comment="the broker's order history could not be read")
            if len(past) and _i(past[0].state) == ST_CANCELED:
                return self._result(cid, "done", order=ticket, comment="the broker's history shows the order CANCELED")
            return None
        if kind == "modify_order":
            if len(rows) and near(rows[0].price_open, want("price")) and near(rows[0].sl, want("sl")) \
                    and near(rows[0].tp, want("tp")):
                return self._result(cid, "done", order=ticket, comment="the order carries the values that were asked")
            return None
        return None

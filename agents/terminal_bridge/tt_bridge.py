"""SignalMesh Trading Terminal bridge — the Windows service beside MetaTrader 5.

WHAT IT IS. The only program that speaks to a broker for the Trading Terminal. It asks the platform for work over
HTTPS (it never listens on a port), logs MetaTrader accounts in, pushes what the broker shows, runs order commands
and reports what the BROKER answered. Wire: `docs/TRADING_TERMINAL_CONTRACT.md` §1-2. Decisions: `tt_bridge_core.py`.

HOW IT RUNS. One SUPERVISOR process and one WORKER process per account — the MetaTrader5 package binds one terminal
per process. The supervisor says `hello` and `sync`, opens the sealed password with the bridge's private key and
hands it to the worker over the worker's STDIN pipe as one JSON line. A password is never an argument, never an
environment variable, never a file and never a log line.

WHAT IT WILL NOT DO, whatever the platform sends: place anything on an account the broker does not call DEMO; start a
terminal outside its own `terminals_dir`; send the same command id twice; call an unanswered send a success.

    python tt_bridge.py init --platform https://app.example --name desk-1
    python tt_bridge.py fingerprint
    python tt_bridge.py run

`TT_BRIDGE_FAKE=1` swaps MetaTrader for `fake_mt5` (a made-up broker) and says so in `hello` (`simulated: true`).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import logging
import logging.handlers
import os
import platform as _platform
import shutil
import socket
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from tt_bridge_core import (  # noqa: E402
    SECRETS, TERMINAL_EXE, VERSION, Journal, ModuleOff, PathRefused, PlatformError, SealError, Unauthorized,
    Worker, ensure_inside, fingerprint, fingerprint_display, open_seal, public_key_b64)

log = logging.getLogger("tt_bridge")

HELLO_EVERY_S = 60.0
DEFAULT_POLL_S = 5.0
RESPAWN_MIN_S = 30.0          # a worker that keeps dying is not restarted faster than this (broker lockout)
STOP_GRACE_S = 25.0           # a worker asked to stop gets this long to log out by itself
HALTED_RETRY_S = 300.0        # after a 401: how often the token is read again
MODULE_OFF_RETRY_S = 60.0
PARENT_POLL_S = 0.5           # Windows: how often a worker asks whether its supervisor's pipe is still open
EXIT_UNAUTHORIZED = 41
EXIT_REFUSED = 42
MARKER = ".signalmesh_tt_account"   # written into every terminal folder this bridge made; only those are ever removed
DPAPI_HEADER = b"SMTT-DPAPI1\n"
# The programs a terminal starts from ITS OWN folder, beside terminal64.exe. They are ended with it, each by its whole
# path (the environment variable that carries the path, the file name). A process whose path Windows does not tell
# (`$_.Path` empty) is never matched.
STOP_BESIDE = (("TT_BRIDGE_KILL_EDITOR", "MetaEditor64.exe"), ("TT_BRIDGE_KILL_TESTER", "metatester64.exe"))
STOP_SCRIPT = ("Get-Process -Name terminal64,MetaEditor64,metatester64 -ErrorAction SilentlyContinue | "
               "Where-Object { $_.Path -and (($_.Path -eq $env:TT_BRIDGE_KILL_PATH) -or "
               "($_.Path -eq $env:TT_BRIDGE_KILL_EDITOR) -or ($_.Path -eq $env:TT_BRIDGE_KILL_TESTER)) } | "
               "Stop-Process -Force")
REMOVING = "removing"               # written into the marker when a wipe begins: what is left is not a terminal
LOCAL_HOSTS = ("127.0.0.1", "localhost")

DEFAULTS: dict[str, Any] = {
    "platform": "",
    "name": "",
    "terminals_dir": r"C:\SignalMeshTerminal\accounts",
    "template_dir": r"C:\SignalMeshTerminal\mt5_template",
    "max_lot": 1.0,
    "global_stop_file": r"C:\brotherbot\GLOBAL_STOP",
    "wipe_terminal_on_disconnect": True,
}


class ConfigError(Exception):
    """The configuration is missing or unsafe. The service does not start on a guess."""


class NoTerminal(Exception):
    """There is no MetaTrader folder for an account and none can be made."""


# --- configuration ----------------------------------------------------------------------------------------------------
def check_platform_url(url: str) -> str:
    """The URL without a trailing slash, or ConfigError unless it is https (http only for this machine itself).

    The bearer token and the sealed credentials travel on this link. Plain http to another machine would show both
    to anyone on the path, so it is refused rather than warned about.
    """
    parsed = urlparse(url or "")
    host = (parsed.hostname or "").lower()
    if parsed.scheme == "https" and host:
        return url.rstrip("/")
    if parsed.scheme == "http" and host in LOCAL_HOSTS:
        return url.rstrip("/")
    raise ConfigError("the platform URL must be https:// (http:// is accepted only for 127.0.0.1 / localhost)")


@dataclass
class Config:
    path: Path
    platform: str
    name: str
    terminals_dir: Path
    template_dir: Path
    max_lot: float
    global_stop_file: str
    wipe_terminal_on_disconnect: bool

    @property
    def dir(self) -> Path:
        return self.path.parent

    @property
    def key_path(self) -> Path:
        return self.dir / "bridge_key.pem"

    @property
    def log_dir(self) -> Path:
        return self.dir / "logs"

    @property
    def journal_dir(self) -> Path:
        return self.dir / "journal"


def load_config(path: str | os.PathLike) -> Config:
    p = Path(path).resolve()
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError(f"no config at {p}: run `tt_bridge.py init` first") from None
    except ValueError:
        raise ConfigError(f"{p} is not valid JSON") from None
    data = {**DEFAULTS, **raw}
    max_lot = data["max_lot"]
    if not isinstance(max_lot, (int, float)) or isinstance(max_lot, bool) or max_lot <= 0:
        raise ConfigError("max_lot must be a number above 0")
    if not data["global_stop_file"]:
        raise ConfigError("global_stop_file must be set: without it no new order is ever allowed")
    return Config(path=p, platform=check_platform_url(data["platform"]), name=str(data["name"]),
                  terminals_dir=Path(data["terminals_dir"]), template_dir=Path(data["template_dir"]),
                  max_lot=float(max_lot), global_stop_file=str(data["global_stop_file"]),
                  wipe_terminal_on_disconnect=bool(data["wipe_terminal_on_disconnect"]))


def read_token(cfg_dir: Path) -> str:
    """The bridge token: environment `TT_BRIDGE_TOKEN`, else `token.txt` beside the config. Never logged."""
    token = os.environ.get("TT_BRIDGE_TOKEN", "").strip()
    if not token:
        try:
            token = (cfg_dir / "token.txt").read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            token = ""
    if not token:
        raise ConfigError("no bridge token: set TT_BRIDGE_TOKEN or put it in token.txt beside config.json")
    SECRETS.add(token)
    return token


def simulated() -> bool:
    return os.environ.get("TT_BRIDGE_FAKE", "") == "1"


def import_mt5() -> Any:
    """`MetaTrader5`, or the made-up broker when TT_BRIDGE_FAKE=1. Imported only inside a worker process."""
    if simulated():
        import fake_mt5
        return fake_mt5
    try:
        import MetaTrader5  # type: ignore[import-not-found]
    except ImportError:
        raise ConfigError("pip install MetaTrader5  (the bridge runs on the Windows box beside the terminals)") from None
    return MetaTrader5


def mt5_package_version() -> str | None:
    if simulated():
        return "SIMULATED"
    try:
        from importlib.metadata import version
        return version("MetaTrader5")
    except Exception:
        return None


# --- the private key --------------------------------------------------------------------------------------------------
def _dpapi() -> Any:
    try:
        import win32crypt  # type: ignore[import-not-found]
        return win32crypt
    except ImportError:
        return None


def save_key(path: Path, private_key: Any) -> str:
    """Write the bridge's private key and return, in words, how it is protected.

    With pywin32 the PEM is wrapped by Windows DPAPI for the CURRENT USER of this machine: the file is useless when
    copied elsewhere or read by another Windows account. Without pywin32 it is plain PEM whose permissions are
    narrowed to this user (`icacls`, best effort) — then the file itself IS the key, and the README says so.
    """
    from cryptography.hazmat.primitives import serialization
    pem = private_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption())
    crypt = _dpapi()
    path.parent.mkdir(parents=True, exist_ok=True)
    if crypt is not None:
        blob = crypt.CryptProtectData(pem, "SignalMesh TT bridge key", None, None, None, 0)
        path.write_bytes(DPAPI_HEADER + base64.b64encode(blob))
        return "protected by Windows DPAPI for this Windows user on this machine"
    path.write_bytes(pem)
    if os.name == "nt":
        user = os.environ.get("USERNAME", "")
        try:
            subprocess.run(["icacls", str(path), "/inheritance:r", "/grant:r", f"{user}:F"], check=True,
                           capture_output=True, timeout=20)
            return f"plain PEM; file permissions narrowed to {user} with icacls (pywin32 is not installed, so no DPAPI)"
        except Exception:
            return "plain PEM; icacls could NOT narrow its permissions - restrict the file by hand"
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return "plain PEM, mode 600 (not Windows: no DPAPI)"


def load_key(path: Path) -> Any:
    from cryptography.hazmat.primitives import serialization
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        raise ConfigError(f"no bridge key at {path}: run `tt_bridge.py init` first") from None
    if data.startswith(DPAPI_HEADER):
        crypt = _dpapi()
        if crypt is None:
            raise ConfigError("the bridge key is DPAPI-protected but pywin32 is not installed here")
        try:
            _, data = crypt.CryptUnprotectData(base64.b64decode(data[len(DPAPI_HEADER):]), None, None, None, 0)
        except Exception:
            raise ConfigError("Windows will not open the bridge key: it was made by another Windows user or on "
                              "another machine") from None
    return serialization.load_pem_private_key(data, password=None)


def generate_key() -> Any:
    from cryptography.hazmat.primitives.asymmetric import ec
    return ec.generate_private_key(ec.SECP256R1())


# --- the platform -----------------------------------------------------------------------------------------------------
class PlatformClient:
    """POST one bridge door. 401 and 404 have their own meaning in the contract and their own exception."""

    def __init__(self, base_url: str, token: str, session: Any = None, timeout: tuple[float, float] = (5.0, 25.0)) -> None:
        self.base = check_platform_url(base_url)
        self.timeout = timeout
        if session is None:
            import requests
            session = requests.Session()
        self.session = session
        self._headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    def post(self, door: str, body: dict) -> dict:
        url = f"{self.base}/webhooks/tt/bridge/{door}"
        try:
            # No redirects: a redirect would carry the bearer token to wherever it points.
            resp = self.session.post(url, data=json.dumps(body), headers=self._headers, timeout=self.timeout,
                                     allow_redirects=False)
        except Exception as exc:
            raise PlatformError(f"{door}: {type(exc).__name__}") from None
        if resp.status_code == 401:
            raise Unauthorized(door)
        if resp.status_code == 404:
            raise ModuleOff(door)
        if resp.status_code != 200:
            raise PlatformError(f"{door}: HTTP {resp.status_code}")
        try:
            data = resp.json()
        except ValueError:
            raise PlatformError(f"{door}: the answer is not JSON") from None
        if not isinstance(data, dict):
            raise PlatformError(f"{door}: the answer is not an object")
        return data


# --- terminals on disk ------------------------------------------------------------------------------------------------
def account_key(account_id: Any) -> str:
    """The account id as a folder name. Only digits: an id is never allowed to walk out of the folder."""
    text = str(account_id)
    if not text.isdigit():
        raise NoTerminal(f"account id {text!r} is not a number")
    return str(int(text))


def stop_terminal_process(exe: Path, terminals_dir: Path, run: Callable[..., Any] = subprocess.run,
                          windows: bool | None = None) -> None:
    """Best effort (Windows only): end the programs of ONE terminal folder of ours, each by its whole path.

    `mt5.shutdown()` closes the Python link; it does not close the terminal, which would stay logged in. A terminal
    also starts `MetaEditor64.exe` from its own folder, and that one keeps the folder locked after the terminal is
    gone (seen 29 Dec 2026: the wipe could not finish). So three programs are ended: `terminal64.exe` at EXACTLY
    `exe`, and the editor and the tester that lie beside it in the same folder. The match is on the full executable
    path, never on a name alone, so another MetaTrader on this box cannot be touched by it. The paths travel in
    environment variables: nothing of a path is ever part of the script text.
    """
    if not (os.name == "nt" if windows is None else windows):
        return
    try:
        real = ensure_inside(exe, terminals_dir)
    except PathRefused:
        return
    env = {**os.environ, "TT_BRIDGE_KILL_PATH": str(real)}
    for variable, program in STOP_BESIDE:
        env[variable] = str(real.parent / program)
    try:
        run(["powershell", "-NoProfile", "-NonInteractive", "-Command", STOP_SCRIPT], env=env, capture_output=True,
            timeout=30)
    except Exception as exc:
        log.warning("could not stop the terminal at %s (%s)", real, type(exc).__name__)


# --- workers as processes ---------------------------------------------------------------------------------------------
class ProcessHandle:
    """A worker subprocess. Its credentials go down its STDIN as one JSON line; closing that pipe asks it to stop."""

    def __init__(self, config_path: Path, payload: dict) -> None:
        env = {k: v for k, v in os.environ.items() if k != "TT_BRIDGE_TOKEN"}    # the token goes by the pipe too
        self.proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "worker", "--config",
                                      str(config_path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env,
                                     text=True, encoding="utf-8")
        self._status: tuple[str, str] = ("connecting", "")
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            try:
                row = json.loads(line)
                self._status = (str(row.get("status", "")), str(row.get("detail", "")))
            except ValueError:
                continue

    def alive(self) -> bool:
        return self.proc.poll() is None

    def exit_code(self) -> int | None:
        return self.proc.poll()

    def status(self) -> tuple[str, str]:
        return self._status

    def stop(self) -> None:
        """Ask politely: the worker sees its STDIN close, logs out of MetaTrader and ends."""
        try:
            if self.proc.stdin and not self.proc.stdin.closed:
                self.proc.stdin.close()
        except OSError:
            pass

    def kill(self) -> None:
        try:
            self.proc.kill()
        except OSError:
            pass


# --- the supervisor ---------------------------------------------------------------------------------------------------
@dataclass
class _Slot:
    handle: Any
    cred_revision: Any
    exe: Path
    stop_at: float | None = None


@dataclass
class _Note:
    """Why an account that is wanted has no worker (`no_terminal`, `seal_failed`)."""
    status: str
    detail: str
    cred_revision: Any
    seal_digest: str


class Supervisor:
    """Keeps the set of worker processes equal to what the platform's `sync` asks for.

    It holds the private key and opens each sealed credential only to hand it to a new worker; it keeps no password
    after that (a respawn opens the seal again — the platform sends it with every `sync`).
    """

    def __init__(self, *, cfg: Config, private_key: Any, post: Callable[[str, dict], dict],
                 spawn: Callable[[dict, dict, Path], Any], clock: Callable[[], float] = time.monotonic,
                 stop_terminal: Callable[[Path, Path], None] = stop_terminal_process,
                 is_simulated: bool | None = None) -> None:
        self.cfg = cfg
        self.key = private_key
        self.post = post
        self.spawn = spawn
        self.clock = clock
        self.stop_terminal = stop_terminal
        self.simulated = simulated() if is_simulated is None else is_simulated
        self.slots: dict[str, _Slot] = {}
        self.notes: dict[str, _Note] = {}
        self._last_spawn: dict[str, float] = {}
        self.poll_s = DEFAULT_POLL_S
        self.key_status = ""

    # -- hello -------------------------------------------------------------------------------------------------------
    def hello(self) -> dict:
        reply = self.post("hello", {"version": VERSION, "host": socket.gethostname(),
                                    "public_key": public_key_b64(self.key), "simulated": self.simulated,
                                    "python": _platform.python_version(), "mt5_package": mt5_package_version()})
        poll = reply.get("poll_s")
        if isinstance(poll, (int, float)) and not isinstance(poll, bool):
            self.poll_s = min(60.0, max(1.0, float(poll)))
        status = str(reply.get("key_status", ""))
        if status != self.key_status:
            self.key_status = status
            mine = fingerprint(self.key)
            if status == "confirmed" and reply.get("fingerprint") == mine:
                log.info("hello: bridge %s, key confirmed", reply.get("name") or reply.get("bridge_id"))
            elif status == "confirmed":
                log.warning("hello: the platform says a key is confirmed, but the fingerprint it holds is not this "
                            "key's (%s). Passwords sealed to the other key will not open here.",
                            fingerprint_display(mine))
            else:
                # Two witnesses: the admin compares what the platform shows with what THIS screen prints.
                log.warning("hello: key status is %r. No password is sealed to this bridge until an admin has "
                            "compared this fingerprint on the Account Manager page:  %s", status,
                            fingerprint_display(mine))
        return reply

    # -- terminal folders --------------------------------------------------------------------------------------------
    def prepare_terminal(self, account_id: Any) -> Path:
        """The account's own terminal64.exe, copying the clean template the first time. NoTerminal when impossible."""
        aid = account_key(account_id)
        folder = self.cfg.terminals_dir / aid
        exe = folder / TERMINAL_EXE
        if self._half_removed(folder, aid):
            # A wipe began here and could not finish (a file was in use). What is left is not a terminal, even when
            # terminal64.exe is still in it: the wipe is finished first and the copy is made new, or nothing starts.
            self._wipe(aid)
            if folder.exists():
                raise NoTerminal("the terminal folder of an earlier login is still being removed (files in use); "
                                 "it is tried again")
        if not folder.exists():
            template_exe = self.cfg.template_dir / TERMINAL_EXE
            if not self.simulated and not template_exe.exists():
                raise NoTerminal(f"no MetaTrader template: {template_exe} does not exist. Install a clean MT5 into "
                                 f"{self.cfg.template_dir} once, by hand (see the README)")
            self.cfg.terminals_dir.mkdir(parents=True, exist_ok=True)
            staging = self.cfg.terminals_dir / f"{aid}.copying"
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            try:
                if self.simulated:
                    staging.mkdir()
                else:
                    shutil.copytree(self.cfg.template_dir, staging)
                (staging / MARKER).write_text(aid, encoding="utf-8")
                os.replace(staging, folder)       # a half-copied folder is never the one a terminal starts from
            except OSError as exc:
                shutil.rmtree(staging, ignore_errors=True)
                raise NoTerminal(f"the template could not be copied ({type(exc).__name__})") from None
            log.info("account %s: terminal folder made from the template", aid)
        if not self.simulated and not exe.exists():
            raise NoTerminal(f"{exe} does not exist")
        try:
            return ensure_inside(exe, self.cfg.terminals_dir)     # the positional rule, simulated or not
        except PathRefused as exc:
            raise NoTerminal(str(exc)) from None

    @staticmethod
    def _half_removed(folder: Path, aid: str) -> bool:
        """True when the folder carries this bridge's marker and the marker does not say "whole".

        `prepare_terminal` writes the account id into the marker; `_wipe` writes REMOVING beside it before it removes
        the first file. A marker that cannot be read is NOT KNOWN, and NOT KNOWN is not "whole".
        """
        marker = folder / MARKER
        if not marker.is_file():
            return False
        try:
            return marker.read_text(encoding="utf-8", errors="replace").strip() != aid
        except OSError:
            return True

    @staticmethod
    def _mark_removing(marker: Path, aid: str) -> None:
        """Say in the marker that a wipe has begun. Never through a link: a write must stay inside our folder."""
        if marker.is_symlink():
            return
        try:
            marker.write_text(f"{aid} {REMOVING}", encoding="utf-8")
        except OSError:
            pass                                 # the wipe still runs: a saved login must not stay for this

    @staticmethod
    def _remove_all_but_marker(folder: Path) -> list[str]:
        """Remove everything in `folder` except the marker. Returns the names that are still there (the marker not
        counted); an empty list means only the marker is left. A link is removed as a link, never followed."""
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            return ["(the folder cannot be listed)"]
        for name in names:
            if name == MARKER:
                continue
            path = os.path.join(folder, name)
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path, ignore_errors=True)
            if os.path.lexists(path):
                try:
                    os.unlink(path)              # a file, a link, or what rmtree would not take as a tree
                except OSError:
                    pass
        try:
            return [name for name in sorted(os.listdir(folder)) if name != MARKER]
        except OSError:
            return ["(the folder cannot be listed)"]

    def _wipe(self, aid: str) -> None:
        """Remove a terminal folder THIS bridge made (it carries the marker). MetaTrader keeps the login it was
        given inside its own data folder; a disconnected or revoked account must not leave that behind.

        THE MARKER GOES LAST. A file that is still in use cannot be removed on Windows. If the marker went with the
        rest, the folder that is left would no longer be ours to remove: no later wipe would touch it, and it would
        be taken for somebody else's or for a terminal (29 Dec 2026). So everything else is removed first; only when
        nothing but the marker is left do the marker and the folder go. Until then the marker stays and says
        REMOVING, and the next wipe goes on where this one stopped.
        """
        folder = self.cfg.terminals_dir / aid
        marker = folder / MARKER
        if not aid.isdigit() or not marker.is_file():
            return
        try:
            ensure_inside(folder / TERMINAL_EXE, self.cfg.terminals_dir)
        except PathRefused:
            return
        self.stop_terminal(folder / TERMINAL_EXE, self.cfg.terminals_dir)
        self._mark_removing(marker, aid)
        left = self._remove_all_but_marker(folder)
        if not left:
            try:
                marker.unlink()
                folder.rmdir()
            except OSError:
                pass
            if folder.exists() and not os.path.lexists(marker):
                # The folder itself is still held (or something new appeared in it). It stays ours to remove.
                self._mark_removing(marker, aid)
        if folder.exists():
            # Names only, of what lies directly in OUR folder: which program holds it is the first thing asked.
            still = ", ".join(left[:3]) + (" ..." if len(left) > 3 else "") if left else "the folder itself"
            log.warning("account %s: the terminal folder could not be removed yet (files in use); tried again later"
                        " - still there: %s", aid, still)
        else:
            log.info("account %s: terminal folder removed", aid)

    def _sweep_folders(self, keep: set[str]) -> None:
        if not self.cfg.wipe_terminal_on_disconnect:
            return
        try:
            names = [p.name for p in self.cfg.terminals_dir.iterdir() if p.is_dir()]
        except OSError:
            return
        for name in names:
            if name.isdigit() and name not in keep and name not in self.slots:
                self._wipe(name)

    # -- sync --------------------------------------------------------------------------------------------------------
    def _report(self) -> dict:
        workers: dict[str, dict] = {}
        for aid, slot in self.slots.items():
            status, detail = slot.handle.status()
            workers[aid] = {"alive": bool(slot.handle.alive()), "cred_revision": slot.cred_revision,
                            "status": status, "detail": detail}
        for aid, note in self.notes.items():
            workers.setdefault(aid, {"alive": False, "cred_revision": note.cred_revision, "status": note.status,
                                     "detail": note.detail})
        return workers

    def sync(self) -> None:
        reply = self.post("sync", {"workers": self._report()})
        accounts = reply.get("accounts")
        if not isinstance(accounts, list):
            # Not the contract. Nothing is stopped or started on an answer that cannot be read.
            raise PlatformError("sync: no accounts list in the answer")
        now = self.clock()
        wanted: dict[str, dict] = {}
        unsealed: dict[str, _Note] = {}
        for acc in accounts:
            try:
                aid = account_key(acc.get("id"))
            except (NoTerminal, AttributeError):
                continue
            if acc.get("desired") == "connected":
                if acc.get("sealed"):
                    wanted[aid] = acc
                else:
                    unsealed[aid] = _Note("seal_failed", "the platform holds no credential sealed to this bridge's "
                                          "confirmed key", acc.get("cred_revision"), "")
        # A note lives only while its account is still wanted; it is said again in the next `sync` report.
        self.notes = {aid: n for aid, n in self.notes.items() if aid in wanted}
        self.notes.update(unsealed)

        for aid, slot in list(self.slots.items()):
            acc = wanted.get(aid)
            if not slot.handle.alive():
                code = slot.handle.exit_code()
                del self.slots[aid]
                self.stop_terminal(slot.exe, self.cfg.terminals_dir)
                if code == EXIT_UNAUTHORIZED:
                    raise Unauthorized("a worker was answered 401")
                log.info("account %s: worker ended (exit %s)", aid, code)
                continue
            if acc is None or acc.get("cred_revision") != slot.cred_revision:
                if slot.stop_at is None:
                    slot.stop_at = now
                    slot.handle.stop()
                elif now - slot.stop_at > STOP_GRACE_S:
                    slot.handle.kill()

        for aid, acc in wanted.items():
            if aid in self.slots or now - self._last_spawn.get(aid, -1e9) < RESPAWN_MIN_S:
                continue
            digest = hashlib.sha256(str(acc["sealed"]).encode("utf-8")).hexdigest()
            note = self.notes.get(aid)
            if note and note.status == "seal_failed" and (note.cred_revision, note.seal_digest) == (acc.get("cred_revision"), digest):
                continue                          # the same blob will not open the second time either
            try:
                creds = open_seal(self.key, acc["sealed"], str(acc.get("login", "")), str(acc.get("server", "")))
            except SealError as exc:
                self.notes[aid] = _Note("seal_failed", str(exc), acc.get("cred_revision"), digest)
                log.warning("account %s: seal_failed - %s", aid, exc)
                continue
            try:
                exe = self.prepare_terminal(aid)
            except NoTerminal as exc:
                del creds
                self.notes[aid] = _Note("no_terminal", str(exc)[:300], acc.get("cred_revision"), digest)
                log.warning("account %s: no_terminal - %s", aid, exc)
                continue
            self.notes.pop(aid, None)
            self._last_spawn[aid] = now
            self.slots[aid] = _Slot(handle=self.spawn(acc, creds, exe), cred_revision=acc.get("cred_revision"), exe=exe)
            del creds
            log.info("account %s: worker started (credential revision %s)", aid, acc.get("cred_revision"))

        self._sweep_folders(set(wanted))

    # -- 401, and going down -----------------------------------------------------------------------------------------
    def drop_everything(self, why: str) -> None:
        """Stop every worker now and forget every password (HTTP 401: the token is unknown or revoked)."""
        log.error("dropping every worker and credential: %s", why)
        slots, self.slots = self.slots, {}
        for slot in slots.values():
            slot.handle.kill()
        for slot in slots.values():
            self.stop_terminal(slot.exe, self.cfg.terminals_dir)
        self.notes.clear()
        self._last_spawn.clear()
        SECRETS.clear()
        self._sweep_folders(set())

    def shutdown(self) -> None:
        """The service is stopping: workers log out; terminal folders stay (the accounts are still wanted)."""
        for slot in self.slots.values():
            slot.handle.stop()
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline and any(s.handle.alive() for s in self.slots.values()):
            time.sleep(0.2)
        for slot in self.slots.values():
            if slot.handle.alive():
                slot.handle.kill()
            self.stop_terminal(slot.exe, self.cfg.terminals_dir)
        self.slots.clear()


def run_supervisor(cfg: Config) -> int:
    """The service loop. It never exits on a platform error: it waits and asks again."""
    key = load_key(cfg.key_path)
    log.info("SignalMesh TT bridge %s starting%s. Key fingerprint: %s", VERSION,
             " in SIMULATED mode (made-up broker)" if simulated() else "", fingerprint_display(fingerprint(key)))

    def spawn(acc: dict, creds: dict, exe: Path) -> ProcessHandle:
        return ProcessHandle(cfg.path, {"account_id": acc["id"], "login": creds["login"], "server": creds["server"],
                                        "password": creds["password"], "cred_revision": acc.get("cred_revision"),
                                        "terminal_path": str(exe), "token": read_token(cfg.dir)})

    sup: Supervisor | None = None
    next_hello = 0.0
    module_off_said = False
    try:
        while True:
            try:
                if sup is None:
                    client = PlatformClient(cfg.platform, read_token(cfg.dir))
                    sup = Supervisor(cfg=cfg, private_key=key, post=client.post, spawn=spawn)
                    next_hello = 0.0
                if time.monotonic() >= next_hello:
                    sup.hello()
                    next_hello = time.monotonic() + HELLO_EVERY_S
                sup.sync()
                module_off_said = False
                wait = sup.poll_s
            except Unauthorized:
                if sup is not None:
                    sup.drop_everything("the platform answered 401 (token unknown or revoked)")
                sup = None                       # the token is read again before the next try
                wait = HALTED_RETRY_S
            except ModuleOff:
                if not module_off_said:
                    log.warning("the Trading Terminal module is off on the platform (404): keeping what is running, "
                                "sending nothing, asking again every %d s", int(MODULE_OFF_RETRY_S))
                    module_off_said = True
                wait = MODULE_OFF_RETRY_S
            except (PlatformError, ConfigError) as exc:
                log.warning("platform: %s", exc)
                wait = sup.poll_s if sup is not None else HALTED_RETRY_S
            time.sleep(wait)
    except KeyboardInterrupt:
        log.info("stopping")
    finally:
        if sup is not None:
            sup.shutdown()
    return 0


# --- the worker process -----------------------------------------------------------------------------------------------
def _lock_account(journal_dir: Path, account_id: str) -> Any:
    """One worker per account on this machine: a second one would share the terminal and the journal."""
    journal_dir.mkdir(parents=True, exist_ok=True)
    fh = open(journal_dir / f"{account_id}.lock", "a+")
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    return fh


def _pipe_peek(stdin: Any) -> Callable[[], Any]:
    """Ask Windows about the pipe WITHOUT reading it: PeekNamedPipe returns at once and leaves nothing pending."""
    import _winapi
    import msvcrt
    handle = msvcrt.get_osfhandle(stdin.fileno())
    return lambda: _winapi.PeekNamedPipe(handle, 0)


def watch_supervisor(stop: threading.Event, stdin: Any, *, windows: bool | None = None,
                     peek: Callable[[], Any] | None = None, poll_s: float = PARENT_POLL_S,
                     on_error: Callable[[BaseException], None] | None = None) -> None:
    """Set `stop` when the supervisor closes this worker's STDIN - or dies: the pipe closes by itself then, so a
    worker never outlives the process that is responsible for it.

    On Windows NO thread may wait in a read on STDIN. While a read is pending on that pipe, every other call on the
    same handle waits behind it, and a package that sets up its own C runtime as it loads asks about the standard
    handles: `import numpy` never returned (the Windows box, 30 Dec 2026: a worker alive for 15 minutes, its log
    empty, MetaTrader never started). So Windows is ASKED about the pipe twice a second instead. A pipe that cannot
    be asked about ends the worker: one that cannot see its supervisor go must not run.
    """
    if windows is None:
        windows = os.name == "nt"
    if not windows:
        try:
            stdin.read()
        except Exception:
            pass
        stop.set()
        return
    try:
        if peek is None:
            peek = _pipe_peek(stdin)
        while not stop.is_set():
            peek()
            stop.wait(poll_s)
    except BrokenPipeError:
        pass                                    # the supervisor closed its end, or is gone
    except Exception as exc:
        if getattr(exc, "winerror", None) != 109 and on_error is not None:     # 109 = ERROR_BROKEN_PIPE
            on_error(exc)
    stop.set()


def run_worker(cfg: Config) -> int:
    """Body of a worker subprocess. Reads its credentials from STDIN, then loops `Worker.step()`."""
    line = sys.stdin.readline()
    try:
        data = json.loads(line)
        password, token = data["password"], data["token"]
        aid = account_key(data["account_id"])
    except Exception:
        return EXIT_REFUSED
    finally:
        del line
    SECRETS.add(password)
    SECRETS.add(token)
    setup_logging(cfg.log_dir, f"worker_{aid}", console=sys.stderr)
    wlog = logging.getLogger("tt_bridge.worker")
    lock = _lock_account(cfg.journal_dir, aid)
    if lock is None:
        wlog.error("account %s: another worker already holds this account on this machine", aid)
        return EXIT_REFUSED

    stop = threading.Event()

    # The supervisor closes this pipe to say "log out". How that is noticed differs on Windows: `watch_supervisor`.
    threading.Thread(target=watch_supervisor, args=(stop, sys.stdin), daemon=True, kwargs={
        "on_error": lambda exc: wlog.error("account %s: the supervisor's pipe cannot be watched (%s): this worker "
                                           "ends", aid, type(exc).__name__)}).start()

    def on_status(status: str, detail: str) -> None:
        sys.stdout.write(json.dumps({"status": status, "detail": detail}) + "\n")
        sys.stdout.flush()

    try:
        mt5 = import_mt5()
        client = PlatformClient(cfg.platform, token)
    except ConfigError as exc:
        on_status("error", str(exc))
        wlog.error("account %s: %s", aid, exc)
        return EXIT_REFUSED
    worker = Worker(mt5=mt5, post=client.post, account_id=data["account_id"], login=str(data["login"]),
                    server=str(data["server"]), password=password, cred_revision=data.get("cred_revision"),
                    terminal_path=data["terminal_path"], terminals_dir=cfg.terminals_dir,
                    journal=Journal(cfg.journal_dir / f"{aid}.jsonl"), max_lot=cfg.max_lot,
                    stop_file=cfg.global_stop_file, log=wlog, on_status=on_status)
    del password, data
    try:
        while not stop.is_set():
            wait = worker.step()
            if wait is None:
                return 0
            if wait > 0:
                stop.wait(wait)
        worker.end("asked to stop by the supervisor")
        return 0
    except Unauthorized:
        return EXIT_UNAUTHORIZED
    except KeyboardInterrupt:
        return 0
    finally:
        worker.end("the worker process ends")


# --- logging and the command line -------------------------------------------------------------------------------------
def setup_logging(log_dir: Path, name: str, console: Any = None) -> None:
    """A rotating file and the console, both behind the secret filter. One line per command; no credentials."""
    log_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    root = logging.getLogger("tt_bridge")
    root.setLevel(logging.INFO)
    root.handlers.clear()
    root.propagate = False
    stream = console or sys.stdout
    try:
        stream.reconfigure(errors="backslashreplace")       # an old Windows console must not choke on a character
    except Exception:
        pass
    handlers: list[logging.Handler] = [
        logging.handlers.RotatingFileHandler(log_dir / f"{name}.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8"),
        logging.StreamHandler(stream)]
    for h in handlers:
        h.setFormatter(fmt)
        h.addFilter(SECRETS)
        root.addHandler(h)


def cmd_init(args: argparse.Namespace) -> int:
    path = Path(args.config).resolve()
    url = check_platform_url(args.platform)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not args.force:
        print(f"{path} already exists - kept as it is (use --force to write it again).")
    else:
        data = {**DEFAULTS, "platform": url, "name": args.name}
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {path}")
    cfg = load_config(path)
    for folder in (cfg.log_dir, cfg.journal_dir):
        folder.mkdir(parents=True, exist_ok=True)
    if cfg.key_path.exists():
        # A new key would make every password sealed so far unopenable, so an existing key is never replaced here.
        key = load_key(cfg.key_path)
        print(f"{cfg.key_path} already exists - kept.")
    else:
        key = generate_key()
        print(f"wrote {cfg.key_path}: {save_key(cfg.key_path, key)}")
    print("Bridge key fingerprint (compare with the Account Manager page before confirming):")
    print("  " + fingerprint_display(fingerprint(key)))
    print("Token: set the environment variable TT_BRIDGE_TOKEN, or put the token alone in "
          f"{cfg.dir / 'token.txt'}")
    return 0


def cmd_fingerprint(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    fp = fingerprint(load_key(cfg.key_path))
    print(fingerprint_display(fp))
    print(f"(full: {fp})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tt_bridge.py", description="SignalMesh Trading Terminal bridge")
    parser.add_argument("--config", default=str(_HERE / "config.json"), help="path of config.json")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_init = sub.add_parser("init", help="write config.json and make the bridge key")
    p_init.add_argument("--platform", required=True)
    p_init.add_argument("--name", required=True)
    p_init.add_argument("--force", action="store_true")
    for name in ("fingerprint", "run", "worker"):
        sp = sub.add_parser(name)
        sp.add_argument("--config", default=argparse.SUPPRESS)
    p_init.add_argument("--config", default=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "init":
            return cmd_init(args)
        if args.cmd == "fingerprint":
            return cmd_fingerprint(args)
        cfg = load_config(args.config)
        if args.cmd == "worker":
            return run_worker(cfg)
        setup_logging(cfg.log_dir, "supervisor")
        return run_supervisor(cfg)
    except ConfigError as exc:
        print(f"tt_bridge: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

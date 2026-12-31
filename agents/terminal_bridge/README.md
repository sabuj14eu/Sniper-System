# SignalMesh Trading Terminal bridge

The Windows service that sits beside MetaTrader 5 and is the ONLY program that speaks to a broker for the Trading
Terminal. It asks the platform for work over HTTPS (it opens no port), logs accounts in, pushes what the broker
shows, runs order commands and reports what the BROKER answered. Wire: `docs/TRADING_TERMINAL_CONTRACT.md` §1-2.

**State of this code (v1.1.0 since 5.317; v1.0.1 since 5.310; written at v1.0.0, 5.306). v1.0.1 runs beside a real
MetaTrader on the Windows box since 30 Dec 2026 (`docs/TRADING_TERMINAL_GUARD.md`). What v1.1.0 adds — the chart's
small messages (door `tick`) and the depth of market (`market_book_add`, `market_book_get`, `market_book_release`) —
has NEVER run beside a real MetaTrader.** Every test ran against `fake_mt5.py`, a
made-up broker. The list "NOT SEEN on a real terminal" at the end is what the first DEMO run has to witness.
Nothing here is installed anywhere until Shyam says so, and the box's live state is read before any command is given.

## What it refuses, whatever the platform sends

| guard | refuses |
|---|---|
| `LIVE_ACCOUNT` / `TRADE_MODE_UNKNOWN` | every kind, unless `account_info().trade_mode` reads DEMO (0) immediately before the request. There is no setting that allows a live order. |
| `LOGIN_MISMATCH` | every kind, when the terminal answers for another login |
| `GLOBAL_STOP` | `open`, `pending`, `modify_order` when the stop file exists OR cannot be read. Never `close`, `cancel`, `modify`. |
| `MAX_LOT` | `open` / `pending` above `max_lot` |
| `TOO_OLD` | a command older than its `ttl_s`, by the bridge's own stopwatch |
| `NOT_CONNECTED`, `SYMBOL_UNKNOWN`, `BAD_COMMAND` | no broker link, unknown symbol / no price, malformed command (a missing volume is refused, never replaced) |
| `ORDER_CHECK` | `open`, `pending`, `modify_order` that fail `order_check`. For `close` / `cancel` / `modify` a failed check is written into the result and the request is sent anyway: a pre-flight must not block a way out. |

A terminal is started only from `terminals_dir\<account id>\terminal64.exe` (resolved path; links pointing outside
are refused). Other MetaTrader installs on the box are out of reach by position.
And by a second witness: after every login the worker asks the terminal which folder it runs from
(`terminal_info().path`). Any folder but this account's own, or no answer, and it disconnects at once: nothing of that
terminal is read, nothing is sent through it (status `error`, "another terminal answered").

A command id is written to `journal\<account id>.jsonl` (fsync) BEFORE `order_send` and is never sent twice. A send
with no answer is looked up at the broker by its tag (the order comment); it is `unknown` until found, and
`not_executed / NOT_FOUND_AT_BROKER` only when every book was read, none shows it and 20 s have passed.
**Never delete the `journal` folder while commands are open.**

## Install (PowerShell 5.1, as the Windows user that will run the service)

```powershell
New-Item -ItemType Directory -Force C:\SignalMeshTerminal\bridge | Out-Null;
Copy-Item .\tt_bridge.py, .\tt_bridge_core.py, .\fake_mt5.py, .\requirements.txt C:\SignalMeshTerminal\bridge\;
Set-Location C:\SignalMeshTerminal\bridge;
python -m pip install -r requirements.txt;
python -m pip install pywin32;
```

`pywin32` is optional. With it the private key file is wrapped by Windows DPAPI for THIS Windows user on THIS
machine (so `init` and the service must run as the same user). Without it the key is plain PEM whose permissions
are narrowed with `icacls` (best effort): then the file itself is the key.

**The template (once, by hand).** Install a clean MetaTrader 5 from the broker's installer into
`C:\SignalMeshTerminal\mt5_template`. Start it once as `terminal64.exe /portable`, do NOT log in to any account,
switch on Tools > Options > Expert Advisors > "Allow algorithmic trading" (without it the broker's answer to every
order is 10027), close it. Each account gets its own copy in `C:\SignalMeshTerminal\accounts\<account id>\`.

```powershell
python tt_bridge.py init --platform https://YOUR-PLATFORM --name windows-box-1;
python tt_bridge.py fingerprint;
```

`init` writes `config.json` and `bridge_key.pem` beside the script and prints the key fingerprint. An admin creates
the bridge on the Account Manager page (the token is shown once), compares the fingerprint shown there with the one
printed here, and confirms it. Until then no password is sealed to this bridge.

The token is read from the environment variable `TT_BRIDGE_TOKEN`, or from `token.txt` beside `config.json`
(one line; restrict the file to the service user). It is never in `config.json` and never in a log.

```powershell
$env:TT_BRIDGE_TOKEN = Read-Host "bridge token";
python tt_bridge.py run;
```

As a service (NSSM, like the other agents on the box; same Windows user as `init`):

```powershell
nssm install SignalMeshTTBridge "C:\Path\To\python.exe" C:\SignalMeshTerminal\bridge\tt_bridge.py run;
nssm set SignalMeshTTBridge AppDirectory C:\SignalMeshTerminal\bridge;
nssm start SignalMeshTTBridge;
```

A service made by NSSM runs as LocalSystem unless changed. Set its log-on account to the user that ran `init`
(services.msc > the service > Log On) BEFORE the first start, or a DPAPI-protected key will not open. For a service,
put the token in `token.txt`.

## `config.json`

| key | default | meaning |
|---|---|---|
| `platform` | (from `init`) | must be `https://`; `http://` only for `127.0.0.1` / `localhost` |
| `terminals_dir` | `C:\SignalMeshTerminal\accounts` | the only place a terminal is ever started from |
| `template_dir` | `C:\SignalMeshTerminal\mt5_template` | the clean install that is copied per account |
| `max_lot` | `1.0` | largest volume of one `open` / `pending` |
| `global_stop_file` | `C:\brotherbot\GLOBAL_STOP` | present or unreadable = no new exposure |
| `wipe_terminal_on_disconnect` | `true` | see below |

## Operation

- One supervisor process, one worker process per account. The supervisor opens the sealed password and gives it to
  the worker over the worker's STDIN pipe. It is never an argument, an environment variable, a file or a log line.
  Python cannot erase a string in memory; a password is gone when its worker process ends.
- Logs: `logs\supervisor.log`, `logs\worker_<id>.log` (rotating, 5 x 5 MB). One line per command: id, kind, symbol,
  volume, outcome, retcode.
- Disconnect / revoke / account removed: the worker logs out and ends; the supervisor ends that account's
  `terminal64.exe` (matched by its exact path) and, with `wipe_terminal_on_disconnect`, deletes the account's
  terminal folder, because MetaTrader keeps the login it was given inside its own data folder. Only folders this
  bridge made (they hold the file `.signalmesh_tt_account`) are ever deleted. The next connect copies the template again.
- HTTP 401 (token unknown or revoked): every worker is stopped, every credential dropped, the folders wiped; the
  supervisor stays up and reads the token again every 5 minutes. HTTP 404 (module off): it keeps what runs, sends
  nothing, asks again every minute.
- Wrong password: `login_failed`, next tries after 30 s, 60 s, 120 s, 240 s, then every 5 minutes.

## Simulated mode (a developer's desk, and the tests)

```powershell
$env:TT_BRIDGE_FAKE = "1";
python tt_bridge.py run;
```

`fake_mt5` replaces MetaTrader: one made-up demo account, nine symbols, prices that are a seeded function of the
clock. Nothing in it is market data. The account's company reads `SIMULATED BROKER — NOT REAL`, its server
`SIMULATED`, and `hello` carries `simulated: true`. Tests: `python -m pytest tests/test_tt_bridge_5306.py -q`.

## Acceptance run on a real MetaTrader 5 (before anything is switched on)

`tt_accept.py` is run by hand on the Windows box, in a console, by the Windows user that will run the service. It
needs no platform and no token. It copies the template into its own folder (`<work>\accounts\1`), starts THAT
terminal, drives the production `Worker` with a stand-in for the platform, prints an EVIDENCE REPORT and writes it
to `<work>\accept_report_<UTC time>.txt`. The login is asked with `input()`, the password with `getpass`; neither
is ever an argument, a variable or a file. At the end the terminal copy is removed. It needs `tt_bridge.py` and
`tt_bridge_core.py` beside it, the `MetaTrader5` package and the template (both under Install, above).

```powershell
Copy-Item .\tt_accept.py C:\SignalMeshTerminal\bridge\;  Set-Location C:\SignalMeshTerminal\bridge;
python tt_accept.py --server ICMarketsEU-Demo;                    # 1  read-only (any demo account, also a bot's)
python tt_accept.py --server ICMarketsEU-Demo --orders;           # 2  the DEMO order lifecycle
python tt_accept.py --server <the live server name> --live-monitor;   # 3  a live account: monitoring only
```

1. **Read-only** (R1-R5, R8): our own terminal starts and says which folder it runs from, the login, what the
   BROKER calls the account, quotes / symbol rules / bars for the nine names, the terminal is ended and the Worker
   logs in again by itself, the password is in no file. Add `--wrong-password` for ONE login with a random password.
2. **`--orders`** (R6) needs a demo account OF ITS OWN: refused on 52834417 / 52901228 (the bots trade them), on any
   account the broker does not call DEMO (NOT KNOWN is not DEMO), while `C:\brotherbot\GLOBAL_STOP` exists, and
   until the words `DEMO ORDERS` are typed. It opens 2 x the symbol's minimum volume of `--symbol` (default ETHUSD,
   never above 0.10 lots), modifies, proves that a stop file refuses a new order and never a close, closes, places
   / modifies / cancels a far pending order, and reads the broker's books and the journal. Whatever fails, it
   closes what IT opened (by the tickets the broker gave it) and says in capitals what is left.
3. **`--live-monitor`** (R7): reads a live account and hands the Worker one `open` command; PASS is the Worker's own
   refusal (`LIVE_ACCOUNT`) with 0 `order_send` calls. It is never combined with `--orders`.

**Read-only by construction.** The MetaTrader module reaches the Worker inside a wall (`OrderWall`): `order_send`
raises unless it is an `--orders` run, the broker calls the account DEMO at that moment, and the request is the
test's own (its symbol, its volume, its own tickets). The report always ends with
`order_send calls that reached the terminal: N`. `--work` must be an empty folder (or one this tool made), never
the template, and no path may name `mt5_real`; the only program ever given to `initialize` is the copy in `--work`.

**What PASS means.** Each step is PASS (seen and correct), FAIL (seen and wrong), NOT RUN (not tried, with the
reason) or NOT KNOWN (tried, could not be told — a closed market, for example). The first and the last line say
`REAL MT5` or `SIMULATED BROKER — NOT REAL`; the exit code is 0 only with 0 FAIL. A report made with `--simulated`
(or `TT_BRIDGE_FAKE=1`) is evidence of the tool and of nothing else.

**It replaces nothing in the list below until its report has been read.** A PASS covers what the report shows and
no more; items 3, 9, 12 and 13 (the key file, stop-limit and expiry, the worker's STDIN, running as a service) and
two accounts side by side are not in it. Tests: `python -m pytest tests/test_tt_accept_5306.py -q`.

## NOT SEEN on a real terminal (first DEMO run must witness each)

1. `initialize(path, login, password, server, portable=True, timeout=60000)` on a COPIED template: that it starts
   without a dialog (first-run wizard, LiveUpdate), logs in, and that two accounts run side by side.
2. That "Allow algorithmic trading" survives the copy of the template (`conn.trade_allowed` in the state shows it).
3. DPAPI protection of the key (`win32crypt`), the `icacls` fallback, the per-account lock (`msvcrt.locking`).
4. Ending `terminal64.exe` by exact path through PowerShell, and deleting a terminal folder right after it.
5. Filling modes at IC Markets (the symbol's `filling_mode` bitmask -> FOK / IOC / RETURN), and RETURN for pendings.
6. `order_check` on each action; its answer for SLTP / REMOVE / MODIFY requests is not known.
7. `order_calc_margin` availability per symbol (null is sent when it gives none).
8. That the broker keeps the order comment (`SM<id>`) on orders, positions and deals: the lookup of a lost answer
   depends on it. A broker that rewrites comments leaves such commands `unknown`, never falsely `done`.
9. Stop-limit orders, `ORDER_TIME_SPECIFIED` expiry on the broker's clock, `expiration_mode` limits.
10. Retcode 10008 for a market order on this broker's execution mode (handled by a lookup, never seen).
11. `terminal_info().ping_last` units, history reads of 90 days every 10 s under load, 1000 bars per second.
12. A service stop under NSSM. (The worker noticing its supervisor's pipe close on Windows: the first form, a thread
    reading STDIN, made every worker stand still for ever in `import numpy`; since 5.309 it asks with
    `PeekNamedPipe`. Seen on the box, 30 Dec 2026: the watcher alone, then a worker that connected in 14 s. Its stop: NOT SEEN.)
13. Running as a service at all: a terminal started from a service has no desktop. Run it in a console first.
    (On his box since 30 Dec 2026: a scheduled task at logon, `powershell -WindowStyle Hidden` in front of
    `python tt_bridge.py run`; seen to connect. `pythonw.exe` is NOT a way: the worker's log would go into its status pipe.)
14. An order passing `order_check`. The first order ever tried on a real MetaTrader (30 Dec 2026) was refused by
    the check itself: (-2, 'Unnamed arguments not allowed'). The package takes the request unnamed OR by names, and
    refuses an unnamed request that comes with a keywords dictionary, an EMPTY one too; `_safe` handed one over.
    Fixed in v1.0.1 (5.310), tested against a real built-in function that refuses the same way. What the broker
    answers AFTER the check has never been seen: R6 is NOT RUN.
15. (v1.1.0, 5.317) The chart's small messages: `copy_rates_from_pos(symbol, tf, 0, 2)`, `symbol_info_tick` and
    `terminal_info` about four times a second beside the state message's own reads. On the made-up broker a round of
    state plus three small messages was measured; what the real package costs per call, and whether the state
    message keeps its second under that load, is NOT SEEN.
16. (v1.1.0) The depth of market: `market_book_add` / `market_book_get` / `market_book_release`. The made-up broker
    has no book functions at all (the service then says "none"). Whether this broker's MetaTrader gives a book for
    any symbol, what `type` and `volume_dbl` hold there, and whether an unreleased subscription survives the
    service's end: NOT KNOWN. The page says "this broker's terminal gave no depth of market" when none comes.

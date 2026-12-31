# Trading Terminal — acceptance record

Shyam's checks of 29 Dec 2026, point by point. Two kinds of proof are kept APART on purpose:

- **SIMULATED BROKER TESTS** — the real platform code and the real execution service, against `fake_mt5.py`, a
  made-up broker. They prove the logic. They prove NOTHING about MetaTrader 5, IC Markets or the Windows box.
- **REAL MT5 TESTS** — `agents/terminal_bridge/tt_accept.py` run on the Windows box against a real terminal. Its
  report is the only thing that may be called broker evidence.

**State on 29 Dec 2026, 22:11 UTC: the FIRST real run passed for login and reading (R1 to R5, R8); R6 (orders) and
R7 (a live account, read-only) are NOT RUN.** Nothing real has been reached from the build container: section 3 is
filled from his pasted reports only. Nobody may write "verified with the broker" for a step whose row reads NOT RUN.

## 1. The stops, exactly (check C)

| Control | Who | From the moment it is used | What it NEVER does | Released by |
|---|---|---|---|---|
| **Algo OFF** (per account) | the account's owner, one click | No strategy order is accepted for this account. Manual trading is unchanged. | Close a position, cancel a pending order, change SL or TP, change a balance, delete a setting, stop the chart or the indicators, delete history. It sends nothing to the broker. | Algo ON, through a confirm dialog |
| **EMERGENCY STOP** (per account) | the account's owner; a reason is asked | No NEW order by hand or by a strategy: market order, pending order, and moving a pending order's price are refused (`EMERGENCY_STOP`). An order that was clicked but not yet taken by the service is dropped unsent. | Close, cancel or change anything. It sends nothing to the broker. **A pending order already at the broker STAYS there and can still fill** — "Cancel all pending" is the button for that. | the same button, through a confirm dialog |
| **Cancel all pending / Close all positions** | the account's owner; the words `CANCEL ALL` / `CLOSE ALL` are typed | One cancel per pending order / one close per position, each confirmed by the broker on its own row. | They are never pressed by Algo OFF or by the emergency stop: a test fails when anything else calls them. | — |
| **Switch `trading_terminal_execution` OFF** | an admin | No order of ANY kind leaves the platform, a close included. Waiting orders are dropped unsent. Reading goes on. | Close or cancel anything. Positions are then closed in MetaTrader itself. | an admin, ON |
| **Switch `trading_terminal` OFF** | an admin | The pages answer 404 and the service is told to wait. Implies the switch above. | Close or cancel anything; delete any row. | an admin, ON |
| **The stop file on the Windows box** (`global_stop_file`, by default the box's existing `GLOBAL_STOP`) | whoever can create a file there | The service refuses open, pending and moving a pending order, for every account. A file that cannot be read counts as present. | Refuse a close, a cancel or a stop change. | deleting the file |

What still works under the EMERGENCY STOP: close, partial close, cancel a pending order, change SL / TP of a position,
"Cancel all pending", "Close all positions". Every press is in the account's journal and in the audit log with its actor.

Both switches are OFF after an update and OFF in a new database. No strategy is connected to order sending: the one
gate a strategy would pass (`algo.propose`) has no caller, and `test_nothing_in_the_application_calls_propose` fails
when one appears.

## 2. SIMULATED BROKER TESTS (run in the build container)

| His point | What was shown | Where |
|---|---|---|
| B live blocked | The broker's `trade_mode` decides, not what the user said. On an account the broker calls REAL every kind is refused, a close included; "not known" refuses too. Twice: on the platform (`LIVE_NOT_BUILT`, `MODE_NOT_KNOWN`) and again in the service right before each request (`LIVE_ACCOUNT`, `TRADE_MODE_UNKNOWN`). No setting changes this. | `test_demo_or_real_is_the_brokers_word_not_the_users`; bridge tests §guards |
| B live watch-only | A REAL account connects, shows balance, positions and quotes, and says why it cannot trade. | same test; Accounts page run |
| B which terminal | After login the service asks the terminal which folder it runs from. Any folder but the account's own, or no answer: disconnect, read nothing, send nothing. | `test_a_terminal_in_another_folder_is_never_read_and_never_traded` (+2) |
| C switches | OFF by default, admin only, each change audited with its actor; execution follows the module switch. | `test_the_module_is_off_until_an_admin_turns_it_on` (+2) |
| C no automatic order | Nothing calls the strategy gate; a new user's strategies are examples with nothing permitted. | `test_nothing_in_the_application_calls_propose`, `test_a_new_users_strategies_are_examples_with_nothing_permitted` |
| C Algo OFF | Changes one flag; no command, no position, no order, no setting changes; manual trading stays. | `test_algo_off_changes_one_flag_and_nothing_else`; browser run |
| C emergency stop | Table above, each cell. | `test_the_emergency_stop_blocks_new_orders_and_never_a_way_out`, `test_an_order_waiting_when_the_emergency_stop_is_pressed_…`, `test_the_only_callers_of_bulk_are_the_two_buttons` |
| D browser-side lock | A real browser locked a password (with non-ASCII letters) and the real service opened it. The request that adds the account contains no password; a plain password is refused by the platform. A lock made for another login or server does not open. | browser run on the Accounts page; `test_a_plain_password_is_refused_and_the_locked_one_is_in_no_answer`; bridge tests §1 |
| D not in logs | The password and the service's token were searched for in every file of a full run (database, platform log, service log, journal): 0 hits. The service scrubs its own log lines. | wire run; `test_the_password_is_in_no_log_no_journal_and_no_message` |
| D server-side access | The locked text is read out in ONE place (the service's `sync` door), only to the bridge whose confirmed key it was locked to; another bridge and a made-up token get nothing; no page, JSON, journal or audit row carries it. Revoke deletes it and makes the service forget. | `test_the_locked_password_leaves_the_platform_by_one_door_and_to_one_bridge`, `test_revoking_deletes_the_credential_and_makes_the_bridge_forget` |
| E order lifecycle | Market order → the broker's confirmation with slippage → change SL/TP → partial close → close; buy limit → cancel; a lost answer is looked up, never sent twice; a late order is never sent. Through the browser and over the wire. | wire run and browser run (18 checks); tests §orders |
| E the same, from a PHONE page (5.312, 30 Dec) | New market order, new pending order, modify SL / TP, modify a pending order, cancel, close, partial close, each from the phone page's own buttons and confirmed by the MADE-UP broker; three presses of Send made one order; emergency stop and the order-sending switch on each of the four views; the link lost and back. Chromium given four phone screens: NOT a phone, NOT Safari. | browser run on the stand-in, recorded in the blocks file (30 Dec); `tests/test_tt_phone_5312.py` |
| G the ticket follows the chart; a level as a distance; ZigZag, Fibonacci, a news click, groups (5.314, 30 Dec) | His fault (the ticket on gold, the chart on silver) reproduced in a browser and gone after the fix; distances on BUY, SELL and a pending order; the two studies, the news dialog by click and by tap, the groups; 0 console errors. A MADE-UP broker: NOT his MetaTrader's bars or folders, NOT a real phone. | browser runs on the stand-in, recorded in the blocks file (30 Dec); `tests/test_tt_ticket_5314.py` |
| H a setup for every study, the ZigZag's forming leg, multiples per symbol (5.315, 30 Dec) | Six lines for five studies with state, entry, stop and targets; "Show"; a symbol's own stop multiple; "Ticket" fills a LIMIT ticket and sends nothing; desktop and an iPhone 13 profile, 0 console errors. A MADE-UP broker: NOT his MetaTrader's bars, NOT a phone, and NO result of any setup: every rule is UNTESTED. | browser runs on the stand-in, recorded in the blocks file (30 Dec); `tests/test_tt_setups_5315.py` |
| I the indicator named SignalMesh (5.316, 31 Dec) | A with-trend pullback shown as a LIMIT plan (rule `signalmesh-pb-v1`): no line before it is switched on; M5 and H4 say where it is shown; on M15 a WAITING plan with entry, stop, two targets and "needs 62 % wins", four price lines, its line first in the Setups tab; "Ticket" fills a LIMIT ticket and sends nothing; desktop and an iPhone 13 profile, 0 console errors. A MADE-UP broker: NOT his MetaTrader's bars, NOT a phone, and NO result of the rule: UNTESTED. | browser runs on the stand-in, recorded in the blocks file (31 Dec); `tests/test_tt_signalmesh_5316.py` |
| F the PLAN study, the note, the news circles (5.313, 30 Dec) | The plan line, its price lines, the note and the calendar circles on a MADE-UP broker's bars, Chromium desktop and an iPhone 13 profile, 0 console errors; the plan's rules by node tests bar by bar. NOT his MetaTrader's bars, NOT a phone, and NO result of any plan: the study is UNTESTED. | browser run on the stand-in, recorded in the blocks file (30 Dec); `tests/test_tt_plan_5313.py` |
| J the chart moves with the price; a side panel (5.317, 31 Dec) | MEASURED in Chromium on a made-up price that changed 4 to 10 times a second. Before (5.316): the forming candle changed once in 2.0 s, once in 4.0 s when a reading fell between two service messages. After, the real service code 1.1.0 on the MADE-UP broker: once in 0.25 s (longest 0.74 s in 60 s; 1.00 s in 150 s with every study on), 0 whole-series redraws, 0 long tasks, 0 page errors. After, with a service that sends no small message (as 1.0.1): once in 1.25 s. Every bar drawn is a bar the service read; nothing is built from quotes. The side panel (prices, depth of market, calendar) at desk width; hidden on a phone and behind the ticket. **On his MetaTrader, his browser and his network: NOT SEEN. The depth of market on a real terminal: NEVER RUN.** | `tests/test_tt_live_5317.py`; the measurements in `docs/CHANGELOG.md` 5.317 |

A SIMULATED account says SIMULATED on every page, and a production platform refuses a simulated service
(`test_a_simulated_bridge_is_refused_by_a_production_platform`).

## 3. REAL MT5 TESTS (Windows box) — 29 Dec, 22:09 UTC: THE FIRST REAL LOGIN — R1 to R5 and R8 PASS on 52901228 (read-only); R6 and R7 NOT RUN

Filled only from the report `tt_accept.py` prints. The tool is read-only by construction unless the broker itself
reports a DEMO account AND the words `DEMO ORDERS` are typed; it refuses the two bot accounts for orders.

| Step | His point | Result | Report (UTC) |
|---|---|---|---|
| R1 environment (Python, MetaTrader5 package) | A | PASS | 2026-12-29 22:09 UTC |
| R2 our own terminal starts; the folder it names is ours | A, B | PASS | 2026-12-29 22:09 UTC |
| R3 IC Markets EU: login accepted; server, company and DEMO/REAL as the broker says | A, B | PASS | 2026-12-29 22:09 UTC |
| R4 market data: nine symbols, quote age, bars on six timeframes, the broker's clock | A | PASS | 2026-12-29 22:09 UTC |
| R5 disconnect and automatic reconnection | A | PASS | 2026-12-29 22:09 UTC |
| R6 the complete DEMO order lifecycle on a demo account of its own | B, E | NOT RUN | — |
| R7 a live account: read only, an order refused, 0 sends | B | NOT RUN | — |
| R8 the password in no file of the run | D | PASS | 2026-12-29 22:09 UTC |

**The first real run (report `accept_report_20261229-171315.txt`, read-only, a new demo account, login *****532):**
the command was run with the placeholder `SERVER-NAME` this window had handed him as written, so the broker was asked
for a server that does not exist. R1 PASS (Python 3.11.9, package 5.0.5735). R2 NOT KNOWN: the copy was made by the
supervisor's own code (581 files, 51.8 s), the path guard passed, the first `initialize` gave `IPC timeout`, the
second answered in 40.6 s. R3 FAIL: `(-6, 'Terminal: Authorization failed')`. R8 PASS: the password in 0 files.
2 `initialize` calls, both for the copy; 0 `order_check`, 0 `order_send`. The copy was NOT REMOVED (files in use).
**This FAIL says nothing about the broker and nothing about the tool's login path: the question was wrong.**

**The second real run (report `accept_report_20261229-172429.txt`, 10 seconds, the right server name):** R2 FAIL:
"the folder <work>\accounts\1 exists and was not made by this tool: nothing was touched". 0 `initialize` calls, 0
orders; R8 PASS. **A fault of the tool, found by this run:** `Supervisor._wipe` stops the terminal and removes the
folder at once; a file was still locked, everything else went — the marker with it — and every later try
returned at "no marker". What was left (2 files) is then a folder the tool rightly refuses. The same code is the
service's. **What was locked (W-TT5 paste, 17:30 UTC): `MetaEditor64.exe` and its log** — a fresh terminal starts
MetaEditor from its own folder, and the stop ends `terminal64.exe` only. **It is fixed before the service is installed**
(the marker goes last; MetaEditor of our folder is ended too, and the stop is waited for). Until then
the leftover is removed by block W-TT5 before a run. The table above holds the latest run of each step.

**The third real run (report `accept_report_20261229-173357.txt`, server `ICMarketsEU-Demo`, nothing typed into the
MetaTrader window):** the copy was made in 6.1 s, ONE `initialize`, FALSE in 8.5 s: `(-6, 'Terminal: Authorization
failed')`. R3 FAIL. 0 orders; R8 PASS. **Why it was refused is NOT KNOWN: the report cannot tell these apart** —
(a) the password did not arrive as typed: Python's hidden prompt on Windows reads key by key, and Ctrl+V does not
paste into it; (b) the login, the password or the server name is not the one of this account; (c) a fresh copy does
not know this server yet. MetaTrader's own journal says which, and the tool deletes it with the copy. **Owed in the
tool: on a refused login, the copy's journal lines go into the report (masked) before the copy is removed; and a
password holding a control character is asked for again.**

**Runs 4 and 5 (17:51:20 and 17:54:19; read from the reports by block W-TT6):** run 4 refused the login a third time
in 9.2 s; run 5 stopped on the leftover of run 4. R3 in the table is run 4's (the last run that reached it); R1, R2 and
R8 are run 5's. **From outside the tool (his word, 18:00 UTC):** his own MetaTrader does not show this account's
balance either. Two places failing on one account points at the account; likely, not proven. Next: a new demo
account, seen working in his own MetaTrader first.

**The run of 18:44:51 (login 52901228, his word; read-only):** stopped in R2 on the leftover of a run not seen by
this window; the login was NOT tried. Whether the fault is the other demo account or the copy is still open.

**The run of 18:50:56 (login 52901228, read-only):** REFUSED in 8.9 s, `(-6, 'Terminal: Authorization failed')`, as
the other account was. An account the v18 bot trades daily is refused by the tool's fresh copy: the account is no
longer the suspect, the copy is (never started before; portable; the installer's `servers.dat`), or the password
entry. NOT KNOWN which. 5.307 reads MetaTrader's journal for it and asks the terminal to close first.

**The run of 19:49:08 (the 5.307 tool, read-only):** R3 FAIL again; ONE `initialize`; 0 orders; R8 PASS; and for the
first time `the terminal copy after the run: removed` (the 5.307 wipe, once, on the real thing). His paste holds the
summary only: R3's body — MetaTrader's journal lines — is NOT SEEN and is in `accept_report_20261229-194908.txt` on
the Windows box (block W-TT9 reads it). Which login was typed: NOT SEEN.
**Read at 19:56 UTC (W-TT9):** the login was 52901228, and MetaTrader's journal says twice
`authorization on ICMarketsEU-Demo failed (Service is not available)`. Not the wording of a wrong password. The
terminal did not close when asked (a dialog was open). What the broker means by it: NOT KNOWN. Nothing is fixed.

**The run of 20:32:11 (block W-TT10: the template got the server list of the install that works; the 5.307 tool;
login 52901228; read-only; report `accept_report_20261229-203211.txt`):** R1 PASS. **`initialize` returned TRUE in
12.4 s — the first time in six runs.** R2 FAIL all the same: the Worker read the account once, the answer was not
this login, and its one sentence ("the terminal did not answer as this login") does not say whether there was NO
answer or ANOTHER login. **NOT KNOWN which; the journal was not read (it was read only after a refusal) and went
with the copy.** R3 NOT RUN in this run: the row above keeps the last run that reached R3 (19:50, FAIL). R8 PASS;
0 `order_send`; the copy removed. **No login is proven: `initialize` TRUE is not R3.** Both gaps are the tool's;
5.308 closes them (a bounded wait for the account, the two cases said apart, the whole journal in R2). NOT RUN on
Windows.

**THE RUN OF 22:09:04 (block W-TT11: the 5.308 tool, fetched by hash; login 52901228; read-only; report
`accept_report_20261229-220904.txt`; his paste is in the blocks record word for word): 6 PASS, 0 FAIL, 2 NOT RUN.**
R2: our copy started in 9.2 s (build 6410), names our own folder, `trade_allowed yes`; the account answered at the
first read. R3: the login ACCEPTED; server `ICMarketsEU-Demo`; company IC Markets (EU) Ltd; **the broker says DEMO**.
R4: account, positions, pending orders and balance read; 8 of 9 symbols found; 300 of 300 bars on six timeframes.
R5: the terminal was ended and the Worker was connected again by itself after 38.0 s. R8: the password in 0 files.
0 `order_send`; the copy removed. **What it does NOT prove: an order (R6) and a live account (R7).**
Open after it, none fixed: `US100` is not a name at this broker (no mapping yet); `ping_last` read ten million
(not a ping); the broker's clock offset has ONE witness (NOT KNOWN by the tool's own rule); why the account did not
answer at 20:32 is NOT KNOWN (it answered at once here, with the same template).

MetaTrader gives a program no list of a broker's servers. "Discovery" is therefore: the server name typed is accepted
by the terminal, and the broker's own name comes back. The tool says so and guesses nothing.

## 4. The order of things

1. Merge and update the Linux box (both switches stay OFF; nothing is installed on Windows; nothing can trade).
   Only then can the Windows box fetch the files, because it gets them from the platform's `/downloads/` by sha256.
2. Windows, read-only block: what is on the box.
3. A clean MetaTrader 5 in its OWN folder. Never `C:\MT5_real`, never the bots' folders. (Done 29 Dec by block W-TT4:
   a copy of the untouched install in Program Files, checked for an account file and for Expert Advisor charts.)
4. `tt_accept.py`, read-only run → the report is pasted → section 3 is filled.
5. `tt_accept.py --orders` on a NEW demo account → section 3, R6.
6. Only after that: the service, an admin switches the module on, and — as a separate decision — order sending.

Steps 1 to 3 are done (his pastes of 29 Dec 2026, in the blocks record). Steps 4 to 6 are not.
`docs/TRADING_TERMINAL_GUARD.md` says where it stands for the next window.

**30 Dec 2026, the SERVICE (not this tool), on his word that the page switch may be ON for watching:** set up
and started by hand (blocks W-TT12 to W-TT14), its key confirmed, account 52901228 added on the page. **No state
arrived: the service's worker stood still before MetaTrader was started** (W-TT15). The cause was proven on the box
(W-TT16): a thread waiting in a read on the worker's STDIN blocks `import numpy` on Windows. This tool has no such
thread, so R1 to R5 and R8 above stand as they are and say nothing about the service's worker. 5.309 replaces the
read by a question (`PeekNamedPipe`); the watcher alone passed on the box (W-TT17). **The whole worker beside a
real MetaTrader: NOT RUN.** It is seen when the account shows its state on the page.

**30 Dec 2026 01:40 UTC, the service with the 5.309 file (W-TT18):** the worker said `account 1: connected` 14
seconds after it was started, and the page showed him the balance. That is the whole worker beside a real
MetaTrader, once. At 10:09 UTC it was still connected (TT-L1): 8.5 hours beside the v18 bot, one login. **The
account's history comes EMPTY through our copy (W-TT19: 0 deals since 2015); why is NOT KNOWN.** NOT SEEN: its
polite stop, a reconnect. No order was sent: order sending is OFF.

**30 Dec 2026, about 10:55 UTC, his test by hand:** old history does not come in our MetaTrader's own History tab
either, so the empty lists of W-TT19 were the terminal's true answer (why the broker gives this new copy none: NOT
KNOWN). A trade he made by hand that hour DID arrive on the page (net +3.48, balance 5,311.98): the history read works.

**30 Dec 2026, the FIRST ORDER from the page, by him, after he switched order sending ON himself (R6 NOT RUN):**
`NOT EXECUTED · guard ORDER_CHECK · order_check gave no answer: (-2, 'Unnamed arguments not allowed')`. Nothing was
placed. This is a REAL-MetaTrader finding and a fault of the service: it handed the package an empty keywords
dictionary beside the request, and the package refuses that (read from its own program file). Fixed in 5.310
(`tt_bridge_core.py` v1.0.1), **proved against a stand-in only (a real built-in function that refuses the same way);
on his MetaTrader: NOT RUN.** R6 stays NOT RUN: one order from the page is not the complete lifecycle on an account
of its own.

**30 Dec 2026, 21:37:34 UTC (server 23:37:34), THE FIRST ORDER FROM THE PAGE CONFIRMED BY THE BROKER, by him:**
BUY 0.01 XAGUSD at 40.474, Stop Loss 38.000, Take Profit 43.000, the page's order #37 (the broker's ticket and
deal numbers are in his paste, not on this page: its test allows no number but the two bots' logins),
"no slippage against the price you saw". **Seen in his paste of the PAGE** (the Positions row and the ticket's
line), word for word in the blocks file; MetaTrader's own window and the service's journal: NOT SEEN. It shows the
fix of 5.310 works on his MetaTrader for a market order with a stop and a target. **It is not R6**: no modify, no
partial close, no close, no pending order, no cancel was seen, and the account is the v18 bot's, not one of its own.

**30 Dec 2026, 15:42 UTC, the service v1.0.1 (the fix) on the box, started by its task behind a hidden window
(W-TT22):** `SignalMesh TT bridge 1.0.1 starting`, `key confirmed`, `account 1: connected` 20 seconds later, read from
its log files. **Auto start SEEN that day:** Windows restarted by itself (up again 13:37:34 UTC; he did not restart
it) and the task brought the service back at 13:45:53 UTC. Which logon started it, the automatic one or his
remote-desktop login: NOT KNOWN. NOT SEEN: an order passing the check; a polite stop without a window (NOT BUILT:
Task Scheduler's End stops it hard).

**5.307** holds the fixes named above (the marker last, MetaEditor ended, the journal in R3, a control character in a
password). They are tested on simulated locks and a simulated journal only; on Windows they are NOT RUN.

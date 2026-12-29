# HANDOFF — the window of 28-29 Dec 2026 (the Trading Terminal, 5.306)

Written 2026-12-29 00:27 UTC. A document: it says what was true then. Only the box says what is true now.

## 1. What he asked, in his words

He sent the specification "SIGNALMESH TRADING TERMINAL — MT5-inspired integrated trading workspace" (14 sections),
then: "this information for your understand only. i expect better. do not worry about old rules sir", then: "after
finish give update command for server for firster work you can use agent maybe."

## 2. How it was read — the one thing to confirm with him

"Do not worry about old rules" was read as: Iron Rule 1 (nothing here dispatches) does not stop THIS module. The window
did not ask first; it built, wrote the exception into `CLAUDE.md` with its borders, and left the merge to his word.
If he meant something narrower, the answer is to not merge: nothing of 5.306 is on any box.

## 3. What exists (all in one DRAFT pull request of `claude/gallant-newton-vv70jn` against the box's branch)

- Platform: `app/models/tt.py` (nine tables), `app/services/tt/` (risk, orders, the service's door, history, algo
  gate), `app/routers/trade_terminal.py`, `app/templates/dash/tt/`. Three menu entries under EXECUTION.
- Windows service: `agents/terminal_bridge/` (`tt_bridge.py`, `tt_bridge_core.py`, `fake_mt5.py`, README).
- Documents: `docs/TRADING_TERMINAL_FEASIBILITY.md` (why this way; what is and is not built; rollback),
  `docs/TRADING_TERMINAL_CONTRACT.md` (the wire), CHANGELOG 5.306, block U17 in
  `docs/BLOCKS_2026-12-17_RADAR_WINDOW.md`.
- Tests: `tests/test_tt_terminal_5306.py`, `tests/test_tt_bridge_5306.py`.

## 4. What was SEEN, and what was NOT

SEEN in the build container: both test files; the real app with the real service in SIMULATED mode (a made-up broker):
enrol, fingerprint refused when wrong and accepted when right, a password sealed in a real browser and opened by the
service, login, LIVE, market order CONFIRMED, modify, partial close, pending, cancel, the emergency stop refusing an open
and letting a close and a cancel through, history, numbers; the password and the token searched for in every file of
the run and not found; block U17 on a stand-in. The full suite: see the CHANGELOG entry.
**NOT SEEN: any real MetaTrader 5, any broker, the Windows box, the Linux box.** The README of the service lists 13
things the first DEMO run must witness. Until then every sentence about a real terminal is from documentation.

## 5. The order of the next steps (each needs its own word from him)

1. His "merge". Then a fresh S0 paste, read back; then block U17 (Linux box). After it both switches are OFF.
2. An admin switches `trading_terminal` on (Terminal Accounts page) and enrols an execution service (token shown once).
3. The Windows service. **That box runs `C:\MT5_real` with real money.** Witness the box first (read-only), then the
   README's steps one block at a time: a clean MT5 as the template, the service in a console first, the fingerprint.
4. One DEMO account, watch only. Then `trading_terminal_execution` on and the smallest order by hand.

## 6. Mistakes of this window and things a next window will trip on

- This platform's database sessions do NOT autoflush. An expired command was handed out because the change was not
  flushed before the next query; a test caught it. In `app/services/tt/` flush before a query that must see a change.
- On the service's wire 404 means "module off, ask again later". A door that answers 404 for anything else makes the
  service wait for ever. The result door answers 200 with `final: true` for a command that is not that service's.
- The simulated broker knows ONE login (90001234). Any other login reads "login failed" — that is the stand-in being
  honest, not a fault.
- `docs/START_HERE.md` has 14 bytes of room and "OPEN TODAY" 23. Replace text; measure before writing.
- Nothing calls `algo.propose`. Connecting a strategy to it is a NEW decision of his (and never an LLM).
- Sub-agents were used for the three screens and the service; each one's work was run again here before it was kept.

## 7. The second pass, same day (written 2026-12-29 12:01 UTC) — READ THIS BEFORE SECTION 5

He answered with an approval and a list. His words: "I approve the small Trade button in the main SignalMesh
Terminal", then "IMPORTANT — Before merging:" A broker connectivity, B DEMO safety, C Algo controls, D security,
E testing ("Investigate the existing test_platform_5128 failure. Do not hide or silently skip it."), F acceptance
("Clearly separate SIMULATED BROKER TESTS from REAL MT5 TESTS"), "Do not enable live trading. After these checks,
provide your merge recommendation. you think better sir." With it an S0 paste (box clock 29 Dec 11:03:41 UTC): branch
`claude/quirky-davinci-8wvfxd`, head `2466bf0`, app and sweeper 5.305, 18 of 20 watchers GREEN
(`mt5_outside_witness` RED: 3 of 310 series, 10 bars; `shared_signal_ids` AMBER), the backup and its receipt agree,
**Traceback lines: app 14** (every earlier paste read 0; NOT READ what they are: block L1).

What was done: section "Added on 29 Dec" of the CHANGELOG entry, and `docs/TRADING_TERMINAL_ACCEPTANCE.md`.

**The one thing that could not be done: A.** The build container reaches no Windows machine, so no real MetaTrader
was tested. `tt_accept.py` is the test, and it has run only on the made-up broker. The Windows box gets files only
from the platform's `/downloads/`, so the real test cannot start before the Linux box runs 5.306. That is why the
recommendation given to him was: merge and update FIRST (dark: both switches OFF, nothing installed, nothing can
trade), real-MetaTrader acceptance SECOND, switching anything on LAST. **If he does not agree, nothing is merged.**

The steps after his "merge", one block each, each against a paste of the same hour:
1. L1 (Linux, read-only) — the 14 Traceback lines, before the update takes that log away.
2. U17 (Linux, restarts app and sweeper).
3. W-TT0 (Windows, read-only). **W-TT1 is NOT written**: the block that fetches the five files into
   `C:\SignalMeshTerminal\bridge` by sha256. Write it against the W-TT0 paste (which python, is `cryptography` there).
   Do NOT `pip install` into the python the reporter runs without his word; `tt_accept.py` needs only `MetaTrader5`.
4. By hand, by him: a clean MetaTrader 5 from IC Markets' installer into `C:\SignalMeshTerminal\mt5_template`, started
   once as `terminal64.exe /portable`, NOT logged in, "Allow algorithmic trading" on, closed.
5. `python tt_accept.py --server <name>` read-only → he pastes the report → section 3 of the acceptance record.
6. `--orders` on a NEW demo account (never 52834417 or 52901228: the tool refuses them). `--live-monitor` is his choice.
7. The main Terminal's TRADE button: DESKTOPINTERFACE draft pull request 83 (2.43.0, base
   `claude/vibrant-albattani-kxhfwv`). It belongs after the Trading Terminal is switched on; before that the button
   lands on a 404. Its box has its own update pair (T-blocks in that repository's `docs/BLOCKS_2026-12-17_RADAR.md`).

More things a next window will trip on:
- `requirements.txt` pins no web framework and every update builds `--no-cache`: the box takes the newest FastAPI each
  time. That is how `scripts/page_timing.py` went blind. Pinning is his decision; U17 now prints the version.
- A sub-agent's worktree folder (`.claude/worktrees/…`) was once staged as an embedded repository. Check
  `git status` for `.claude/` before `git add -A`.
- The stand-in broker's login is 90001234; no made-up login in tests may look like a real account (5xxxxxxx).
- The emergency stop does NOT cancel pending orders at the broker; they can still fill. The page and the record say so.

## 8. The third pass, same day (written 2026-12-29 12:52 UTC) — his L1 paste, and "half work not good"

His words: "Sir half work not good. please finish professionally without errors." With them the L1 paste (box clock
12:18:09 UTC): 9 errors in 36 hours, all `duplicate key … "ix_signals_signal_id"`.
- **Cause:** two posts under one NEW signal id at the same moment on two of the four web workers. The loser was
  answered 500 and its payload was kept nowhere. Reproduced on a scratch PostgreSQL with four workers, fixed in
  `webhooks.brain_signal` (the loser reads again and is stored), proven by the same run: CHANGELOG, and
  `tests/test_signal_race_5306.py`.
- **Block L1 had a fault of its own** ("(no file of ours)": wrong folder). Said to him, written in the blocks file.
- **Block L2** (read-only) is filed and was handed to him: which posts were refused, does each have a row today.
  It must run BEFORE U17. A signal with NO ROW is the bot side's to send again, on his word. Not this window's.
- **The order now:** L2 → his "merge" → U17 → W-TT0 → (W-TT1, still not written) → template terminal → `tt_accept.py`.
- **Lesson kept:** a "Traceback" count that is not zero is read the same hour, before any recommendation is written.
  The first report of this day recommended a merge with 14 unread error lines on the box.
- A scratch PostgreSQL can be run here: `initdb` as the `postgres` user in a folder under `/var/lib/postgresql`, with
  `-E UTF8` (the default encoding makes psycopg return bytes), then the app with `--workers 4`. Remove it afterwards.
- **His L2 paste (2026-12-29 13:20 UTC written; box clock 13:11:06):** 11 refused, all NQ-EA, all have their row. No signal missing.
  His words with it: "if done then give final update for box thanks". **That is NOT the word** (START_HERE, mistake 2:
  "if all done then" is not "merge"). He was asked for the word in one line, with S0 beside it; U17 only after both.

## 9. Where it stands (2026-12-29 13:37 UTC)

- He wrote **"merge"**. Pull request 233 merged 13:27 UTC (`8f02938`). His U17 paste: **5.306 is on the box**, both
  switches OFF, rows 0 0 0, Traceback 0 and 0. Read back in the blocks file.
- Handed to him: **W-TT0** (Windows, read-only). NEXT, against its paste: write **W-TT1** (fetch the five files by
  sha256 into `C:\SignalMeshTerminal\bridge`; the hashes are in his U17 paste), then the template terminal by hand,
  then `tt_accept.py`. Nothing is switched on before its report passes.
- NOT done: every REAL MetaTrader test; the main Terminal's TRADE button (draft 83, its own box); the two watchers
  that are not GREEN (`mt5_outside_witness` RED 3 series: which two are new is NOT SEEN); why NQ-EA posts an id twice.
- This record is on `claude/gallant-newton-vv70jn` as a new DRAFT pull request (documents only). Merge on his word.
- **2026-12-29 13:47 UTC: his W-TT0 paste read back; W-TT1 written against it, tried on a stand-in, handed to him.** The Windows
  python already holds what the tool needs: install nothing. After his W-TT1 paste: the template terminal (by hand,
  his), then `python tt_accept.py --server <name>` in a console window of his (it asks for the login and the
  password itself: never in chat, never in a block).
- **2026-12-29 16:08 UTC: his W-TT1 paste read back (five files MATCH, the simulated run 6 PASS on the Windows box).** Handed to him:
  the hand steps for the template and block W-TT2 (read-only check of it). AFTER his W-TT2 paste: the real run, in
  HIS console window: `cd C:\SignalMeshTerminal\bridge` then `python tt_accept.py --server <the name his demo account
  shows>`; he pastes the report (login masked by the tool). `--orders` only on a NEW demo account of its own.
  The danger named to him: the broker's installer proposes the folder of a terminal that is RUNNING.
- **2026-12-29 16:14 UTC: his W-TT2 paste: the template does not exist** (pasted without a word; the hand steps were not done, why
  is NOT KNOWN). Given to him: the choice — the six hand steps, or block W-TT3 (read-only, names only) so that a
  COPY block can be written on facts. A copy must never take `Profiles` (charts with Expert Advisors) or an
  account's `Config` along. Nothing is written until his W-TT3 paste is read.
- **2026-12-29 16:19 UTC: his W-TT3 paste + "i want completed sir."** The Program Files install is the installer's untouched output
  (no account, no settings, no MQL5): block **W-TT4** copies it to the template and seeds `[Experts]` from that
  install's own settings; handed to him. AFTER its paste: the real run in HIS console (`cd C:\SignalMeshTerminal\bridge`,
  `python tt_accept.py --server <name>`), read-only first. What only he can do: type a demo login and password into
  that window; open a NEW demo account for `--orders`. Say it plainly each time: "completed" cannot mean that.
- **2026-12-29 16:25 UTC: his W-TT4 paste: the template is made** (579 files, no account file, 0 Expert Advisor charts, 4 terminals
  untouched). His word with it: "make guard that another window not make mistake" → `docs/TRADING_TERMINAL_GUARD.md`
  (one page, named in `CLAUDE.md` and START_HERE) + `tests/test_tt_guard_5306.py` (8 tests). NEXT: he runs
  `python tt_accept.py --server <name>` in his own window, read-only, and pastes the report. NOT all done.
- **2026-12-29 17:20 UTC: the first REAL report: R1 PASS, R8 PASS, R3 FAIL, R2 NOT KNOWN, 0 orders.** He ran the command with the
  placeholder `SERVER-NAME` as this window had handed it: the FAIL is ours. Section 3 of the acceptance record and the
  guard are filled from the report. NEXT: the same run with `--server "ICMarketsEU-Demo"` (his word for the name).
  He expects a Connect button, not a command: it exists (Account Manager page) and waits for the proof and the service.
- **2026-12-29 17:29 UTC: the second REAL report: R2 FAIL on the leftover folder of run 1.** This window had said the tool would
  clean it: wrong. FOUND: `Supervisor._wipe` loses its marker when `terminal64.exe` is still locked — the service's
  code too, **owed before the service is installed** (a release: marker last, wait for the stop; new hashes, U-block,
  W-TT1 again). Handed: block W-TT5 (removes the leftover only when no terminal of ours runs), then run 3.
- **2026-12-29 17:31 UTC: his W-TT5 paste: leftover removed** (2 files: `MetaEditor64.exe` and its log — THAT was the locked file, not
  `terminal64.exe`; the fix owed must end the copy's MetaEditor too). NEXT: run 3 in his window.
- **2026-12-29 17:39 UTC: the third REAL report: login REFUSED in 8.5 s (`-6 Authorization failed`), why NOT KNOWN.** He wrote "crazy
  sir". Three causes fit (password paste with Ctrl+V into `getpass`; the account's data; a fresh copy not knowing the
  server). Asked him how the password was entered and what the broker's message says. OWED IN THE TOOL (a release):
  journal lines of the copy in the report on a refused login; control characters in a password; `_wipe`.
- **2026-12-29 17:54 UTC: 5.307 cut on the work branch (draft 234, NOT merged):** the three tool fixes (CHANGELOG 5.307). New hashes
  of `tt_accept.py` and `tt_bridge.py`. To reach Windows: his "merge", a U-block for the Linux box after a fresh S0,
  then a fetch block like W-TT1 with the NEW hashes (W-TT1 itself pins the 5.306 ones: do not reuse it).
- **2026-12-29 17:57 UTC: his fourth report (SUMMARY only): R2 FAIL, 0 `initialize` — the leftover again; a run he did not paste lies
  before it.** Handed W-TT6 (the R2 and R3 lines of every report on the box + the clean-up). The way out of the loop
  is 5.307 on the Windows box; that needs his "merge", a U-block and a fetch block with the new hashes.
- **2026-12-29 18:01 UTC: his W-TT6 paste: five reports, three refused logins (17:16, 17:34, 17:51), leftover cleared.** HIS finding:
  his own MetaTrader shows no balance for that account either → the account is the suspect; he opens a NEW demo
  account, checks it in his own MetaTrader, then one run. This window spoiled its own full-suite run of 5.307 by
  starting a second pytest beside it (one database file): stopped, run again ALONE. 5.307 is committed only after it.
- **2026-12-29 18:24 UTC: his word: the read-only run may use 52901228** (v18's demo account; known to work, so the run separates
  "the account" from "the copy"). Never `--orders` there. 5.307: full suite alone 3758 passed; `41a14c2` pushed.

## 10. IF ANOTHER WINDOW TAKES OVER (rewritten 2026-12-29 19:53 UTC; his words: "ok handsoff sir")

- **Where the work is:** 5.307 is MERGED (234, `01bce24`) and runs on the Linux box (U18); the Windows box holds
  its five tool files (W-TT8). Records after the merge: branch `claude/gallant-newton-vv70jn`, draft pull request
  235, documents only, merged on his word ("merge for new window sir"). Read `docs/TRADING_TERMINAL_GUARD.md`
  first; it is one page.
- **Where the test stands:** no REAL MetaTrader login has been accepted: five refusals (`-6`, about 9 s), three on a
  new demo account, two on 52901228 (the v18 bot trades it daily). The last run (19:49 UTC, the 5.307 tool) has the
  reason in MetaTrader's own words (W-TT9 paste, 19:56 UTC): **`authorization on ICMarketsEU-Demo failed (Service is
  not available)`**, twice. That is not a wrong password's wording, so stop asking him to type it again.
  **Nothing is owed by him. Propose the next step and wait for his word; no blind rerun.**
- **What is suspected, none of it proven:** the tool starts a FRESH portable copy of a terminal that was never
  started (block W-TT4 made the template by copy and skipped "start it once by hand"); his first run showed a
  MetaTrader window asking for a server; the installer's `servers.dat` is of April. Or the password did not arrive.
- **Why he is tired, so that it is not repeated:** a placeholder in a command; a wrong promise that the tool cleans
  up; six runs of which three stopped on the tool's own leftover. One paste per step, the value in the command,
  nothing promised that was not read to the end.
- **After a PASS of R1 to R5 and R8:** `--orders` needs a demo account of its OWN that works (not a bot account);
  5.307 to both boxes on his "merge"; then the service, then the switches, each on his word. Pull request 83 last.
- **2026-12-29 18:59 UTC: 52901228 REFUSED TOO (18:51 UTC, 8.9 s, `-6`).** The suspect is now the tool's fresh terminal copy (never
  started, portable, April `servers.dat`) — or the password entry; NOT KNOWN. 5.307 gained a fourth change: the
  terminal is asked to close before the journal is read. `tt_accept.py` has a new hash (CHANGELOG). Next is his
  "merge", U-block, ONE Windows paste (fetch + run). No guess-fix before the journal lines are read.
- **2026-12-29 19:30 UTC: 234 MERGED on his word ("if done then merge sir", after the question "do you write merge"): `01bce24`.**
  S0 of 19:27 UTC clean (5.306, head `8f02938`, Traceback 0 and 0). Block U18 filed and handed. The box is on 5.306
  until U18's paste says 5.307. After it: ONE Windows block (fetch by the new hashes + the read-only run).
- **2026-12-29 19:41 UTC: 5.307 IS ON THE LINUX BOX (his U18 paste: head `01bce24`, switches OFF, the five hashes right, Traceback
  0 and 0; fastapi 0.170.3 / starlette 1.11.2 taken by the build).** Block W-TT8 filed and handed: fetch 5.307 on
  Windows, clear the old leftover, start the read-only run with 52901228. Its report decides the next step.
- **2026-12-29 19:53 UTC: W-TT8 ran (19:49 to 19:50 UTC): R3 FAIL, the copy REMOVED by the tool itself; the paste is the summary
  only.** Block W-TT9 (read R2 and R3 of that report) is filed. He asked for the handoff; section 10 is rewritten.
- **2026-12-29 19:57 UTC: THE REASON IS READ (W-TT9): "Service is not available", twice, for 52901228; a dialog was open in the
  copy.** Proposed and NOT done: the tool prints all new journal lines; the template gets a working install's
  `servers.dat`; one read-only run after each. His word for 235: "merge for new window sir".


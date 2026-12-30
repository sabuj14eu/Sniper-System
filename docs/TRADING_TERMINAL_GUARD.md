# TRADING TERMINAL — THE GUARD FOR THE NEXT WINDOW (one page; `tests/test_tt_guard_5306.py` keeps it true)

His words, 29 Dec 2026: "If all done them make guard that another window not make mistake."
Rewritten 2026-12-30 01:26 UTC. It is NOT all done: section 2. Read this page before you touch anything of the Trading Terminal.
A document says what was true when it was written; only a paste of the same hour says what is true now.

## 1. Where it stands (each line has its witness in `docs/BLOCKS_2026-12-17_RADAR_WINDOW.md`)

- Linux box: 5.309 runs (U20). `trading_terminal` ON since 29 Dec 23:04 UTC (his click);
  `trading_terminal_execution` OFF. One service enrolled, key confirmed; one account (52901228).
- Windows box: `C:\SignalMeshTerminal\bridge` holds the five files of 5.308 by sha256, `config.json`, the key
  (a plain file, no DPAPI) and `token.txt`. The service runs BY HAND in a window (W-TT14), not as a service.
- Windows box: `C:\SignalMeshTerminal\mt5_template` is a copy of the untouched install in
  `C:\Program Files\MetaTrader 5 IC Markets EU` (W-TT4 paste: 579 files, no account file, no Expert Advisor chart).
  Its `[Experts]` lines were written from that install's settings; whether MetaTrader takes them is NOT KNOWN.
- **REAL runs, 29 Dec (read-only):** W-TT10 put the working install's `servers.dat` into the template (the old
  one is in `kept`). **22:09 UTC, W-TT11: THE FIRST REAL LOGIN, on 52901228 — R1 to R5 and R8 PASS**: DEMO by
  the broker's word, our own folder, quotes and bars read, reconnected by itself, 0 orders sent.
- **30 Dec: the account shows NO state.** The service's worker stood still in `import numpy` (a thread
  reading STDIN blocks it on Windows: W-TT16). 5.309 fixes it; the watcher alone is proven (W-TT17).

## 2. What is NOT done

- **R6 (orders) and R7 (a live account, read-only) are NOT RUN: no order has ever been sent.** Section 3 of
  `docs/TRADING_TERMINAL_ACCEPTANCE.md` is the record; a row that reads NOT RUN, FAIL or NOT KNOWN is not done.
- **Found by the real run, not fixed:** `US100` is `USTEC` at this broker (his word: do not touch it now);
  `ping_last` is not a ping; the clock offset has one witness.
- The main Terminal's TRADE button: DESKTOPINTERFACE draft pull request 83. Not merged, not on its box.
- Pull requests 234 to 237 are merged on his word. Later work: a new draft.
- Not GREEN on the box and not made by 5.306: `mt5_outside_witness` RED, `shared_signal_ids` AMBER.
- NOT KNOWN: why the NQ-EA sender posts one id twice at once (bot / Windows side).

## 3. The next step, and the order after it

1. DONE 29 Dec 22:09 UTC: the read-only run (W-TT11). `trade_allowed yes`: no tick by hand was needed.
2. NOW: block W-TT18 (after his Ctrl+C in the old service's window): the Windows box fetches
   `tt_bridge.py`, the service is started again by hand, the account shows state. Then auto start (his word): a Windows
   service; a terminal started from one was never tried. Order sending stays OFF. No real-money account
   before R7.
3. `--orders`, on a NEW demo account of its own. The tool refuses the two bot accounts and anything not DEMO.
4. Only then, on his word each time: order sending ON, the TRADE button (pull request 83). His goal: the
   account inside the main Terminal, his REAL account, strategies with Algo ON/OFF each. NOT BUILT.

## 4. NEVER — each line was paid for

- **Never say "verified with the broker", "tested on MT5" or "done"** for a step whose row in section 3 reads NOT RUN.
  SIMULATED is a different word from REAL and stays on its own line.
- **Never switch order sending (`trading_terminal_execution`) on** before R6 has passed, and then only on his
  word. The page switch is his since 29 Dec ("change rule"). Never enable live trading: it is NOT BUILT.
- **Never touch `C:\MT5_real` (real money), `C:\MT5_sensor`, `C:\MT5_v18`** or the terminal in Program Files: no copy
  FROM them except the one in W-TT4, no write, no stop, no restart. A copy that takes `Profiles` takes charts with
  their Expert Advisors along; a copy that takes `Config` takes a remembered account along.
- **Never `pip install`** on the Windows box without his word: its python is the one the reporter service runs. It
  already holds what the tool needs (W-TT0 paste).
- **Never ask for a login, a password or a token in chat, and never put one in a block.** The tool asks in his window.
  The only account numbers ever written are 52834417 and 52901228.
- **A file reaches the Windows box only from the platform's `/downloads/` and only when three hashes agree** (the file,
  the platform, the block). A changed file means a new release, a new update block and new hashes.
- **Every Windows block is filed in the blocks record under `## BLOCK W-TT<n>`, one line, tried on a stand-in first,**
  with what it hides. The test reads them: no stop, no kill, no service command, no install, no bot folder;
  it removes only `_incoming` or the test run's own leftover, and that only when no terminal runs from our folder.
- **"If done then" is not "merge".** The word is "merge". One block per step. Read every paste back before the next.
- **Rule 1 stands for the rest of the repository.** Order code lives only where `CLAUDE.md` says.

## 5. Mistakes this window made (do not repeat them)

1. It recommended a merge while 14 error lines on the box were unread. They were a real fault (the mirror refused a
   post under one new id sent twice). A count that is not zero is read the same hour.
2. Its block L1 printed "(no file of ours)": it looked under `/app/`; the container keeps the code under
   `/srv/brotherbot/`. A block that prints a judgement must have been tried against the real layout.
3. It pushed a record 26 bytes over a size limit because its command joined steps with `;`. Join with `&&`.
4. It handed six hand steps and a check block in one message; he ran the block. One step per message.
5. It wrote "he only has to make the template by hand" before looking: one read-only block (W-TT3) showed a clean
   install to copy. Look first, then say what he must do.
6. It handed a command with the placeholder `SERVER-NAME`; he ran it as written and the first real run failed on
   it. Never a placeholder in a command: ask for the value first, then hand the command whole.
7. It told him "the next run removes its own copy by itself" after reading half of `_wipe`. Read to the end.

## 6. What holds this page

`tests/test_tt_guard_5306.py`: this page is one page and is named in `CLAUDE.md`, `docs/START_HERE.md` and the
acceptance record; no row of section 3 leaves NOT RUN without the report's own time beside it; every `W-TT` block is
one line, ends with its done line and keeps its hands off; the template block copies from one folder only; no account
number but the two bots' is in these pages. A test cannot stop a false sentence in chat: that part is yours.
When a step of section 3 is filled, sections 1 to 3 of this page are rewritten in place the same hour.

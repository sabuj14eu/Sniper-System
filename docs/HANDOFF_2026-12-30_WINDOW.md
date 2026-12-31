# HANDOFF — the window of 29-30 Dec 2026 (Trading Terminal: 5.309, 5.310, the first account, the first order attempt)

Written 2026-12-30 16:19 UTC. His words: "Ok then make handsoff sir and write for new window."
Read first: `docs/START_HERE.md`, the first section of `docs/OPEN_ITEMS.md`, `docs/TRADING_TERMINAL_GUARD.md`. Then
this page. Every line here has its paste in `docs/BLOCKS_2026-12-17_RADAR_WINDOW.md` (search the block's name).
A document says what was true when it was written: begin with the read-only block S0 and read the paste back.

## 0. WHERE IT STANDS NOW (written 2026-12-31 10:00 UTC, on his word "so all done now handsoff is it sir")

Everything below this section is the order it happened. This section is the state at the end.

- **Linux box `vmi3221804`: 5.316**, head `47c0ec4`, branch `claude/quirky-davinci-8wvfxd` (U27, his paste of 31 Dec).
  Both Trading Terminal switches ON (his own clicks). Windows box: service v1.0.1, `tt_bridge_core.py` `024bb9ae973f`,
  unchanged since 30 Dec. One account: 52901228, DEMO, the v18 bot's own.
- **Built in this window, each merged on his word and on the box:** 5.309 to 5.316. The page shows the account, the
  Market Watch by the broker's folders, the chart with studies, the PLAN, news circles, the Setups tab, and the
  indicator named SignalMesh. He trades from the page; his first order was confirmed by the broker on 30 Dec 21:37 UTC.
- **Every rule on the page is DISPLAY and UNTESTED** (the Plan, the setups, SignalMesh). Nothing is connected to Algo,
  to the strategy gate or to an order. The reading behind SignalMesh is section 1 of the 5.316 entry in the changelog.
- **NOT SEEN:** the SignalMesh indicator on his broker's bars (it is OFF until he switches it on); a real phone;
  an order from a setup's ticket. R6 and R7 of the acceptance page: NOT RUN.
- **Not GREEN on 31 Dec 09:16 UTC:** `candle_freshness` RED (no GER40 15m candles for 5 h; why NOT KNOWN);
  `mt5_outside_witness` RED (3 of 310 series differ; which: NOT SEEN); `shared_signal_ids` AMBER.
- **Asked or noted, NOT built, each needs his word:** Algo ON/OFF per setup (and `CLAUDE.md` does not allow it yet);
  the account inside the MAIN Terminal; his REAL account (live is NOT BUILT); the look of his sample picture; a softer
  wording of the ticket's refusal on an unfinished ticket. A results counter: he said no.
- **His rule until 6 Jan 2027:** no platform update except read-only blocks, a fix for a fault that stops the system,
  or a build he orders by name.
- Pull request 245 (records and this section, documents only) is merged on his word of 31 Dec ("Merge and write for
  new window. thanks make good") once the full suite passed on it: if you read this on the production branch, it was.
- **For the new window:** sections 4 and 5 of `docs/START_HERE.md` were rewritten to this state the same hour (they
  had stood at 24 Dec). Start there, give block S0, read the paste back. Then `docs/TRADING_TERMINAL_GUARD.md`.

## 1. What he asked in this window, in his words

- "then show all account information to signalmash and then can trade from signalmash." His reason: he watches
  SignalMesh all day and his own computer's MetaTrader sometimes freezes.
- "I do not know so make what is better professional and no error sir."
- "if windows vps restarts then this service will auto start next time this also need to solve"
- "if you update USTEC then can update. before i think automatic come all signalmash asset here."
- "need to fix this cmd will run inside system do not need to cmd screen in deshktop."
- Direction, NOT built, each needs his word: the account inside the MAIN Terminal ("that is our target"); his REAL
  account; a menu of strategies with Algo ON/OFF each; chart candles from the platform's own candle store.

## 2. Where it stands (30 Dec 2026, 16:00 UTC)

- **Linux box `vmi3221804`: 5.310**, head `45ee8f7` (U21, his paste of about 14:35 UTC). Page switch
  `trading_terminal` ON. **Order sending `trading_terminal_execution` ON, by HIS OWN click of 30 Dec**, before R6.
  `CLAUDE.md` still says it stays OFF until R6: the law and the box disagree, and both are his. Touch neither.
- **Windows box `VMI3230873`:** `C:\SignalMeshTerminal\bridge` holds `tt_bridge_core.py` of 5.310 (service v1.0.1,
  sha256 `024bb9ae973f…`), `tt_bridge.py` of 5.309 (`01aad078bee7…`), three files of 5.308. **The service runs from
  the scheduled task `SignalMesh TT Bridge` (at logon of Administrator, 30 s wait), behind a hidden window**
  (W-TT22). Its words are in `logs\supervisor.log` and `logs\worker_1.log`. One account: 52901228, DEMO, the v18
  bot's own. Connected 15:42:42 UTC.
- **The page** shows balance, quotes, chart bars, and deals from 30 Dec on. The Market Watch follows the platform's
  assets by the broker's names (28 names; `USTEC` for `US100`). Five assets have no known name at this broker:
  DXY, US02Y, US10Y, UST10Y, VIX.
- **Pull requests:** 237 (5.309) and 238 (5.310) merged on his word. **239 (the record after 5.310, this
  page, and 5.311) merged 17:20 UTC on his word "Merge 5.311"**; the box takes it by block U22 (section 6b).

## 3. What was SEEN, and what was NOT

SEEN on his boxes: the first real login (29 Dec, R1 to R5 and R8); the service connected for 8.5 hours beside the
v18 bot on one login; a trade made by hand arrived on the page with the right numbers; the service coming back by
its task after a restart nobody planned; the service starting hidden and connecting in 20 s.

NOT SEEN, and nobody may call it done:
- **An order passing the check on a real MetaTrader.** His first try (30 Dec) was refused by our own service:
  `(-2, 'Unnamed arguments not allowed')`. Fixed in 5.310 and proven against a stand-in only. Four attempts are in
  `tt_commands`, all from before the fix reached the Windows box. What the broker answers after the check
  (filling mode, stops, volume) has never been seen.
- **R6** (`tt_accept.py --orders` on a demo account of its own) and **R7** (a live account, read-only): NOT RUN.
- Whether a black window is really gone from his desktop: he wrote "open suceccfully maybe".
- Which logon started the task after the restart: the automatic one, or his remote-desktop login. If it was his,
  the service waits for a person after every restart. A read-only look at the task's history would tell.
- A polite stop of the hidden service. NOT BUILT: Task Scheduler's End stops it hard.
- History from before our MetaTrader copy's first login: the broker gives that copy none. Why: NOT KNOWN.

## 4. The next steps (each needs his own word)

1. His first order from the page that reaches the broker: read the page's words and the service's log. Smallest
   volume. It is the v18 bot's account: a hand order there mixes with the bot's trades.
2. R6 on a NEW demo account of its own. Never ask for its login or password in chat: the tool asks in his window.
3. Then, on his word: the TRADE button of the main Terminal (DESKTOPINTERFACE draft 83, another window's).
4. Later, his decisions: pin `fastapi` (each build takes a newer one: 0.170.6 on 30 Dec, the suite ran on
   0.170.3); a stop for the hidden service; names for the five assets; the worker's false word "pip install
   MetaTrader5" on any failed import; `ping_last`; the clock offset's second witness.

## 5. Things that happened on 30 Dec and are NOT explained

- **Both machines stopped by themselves.** Linux at about 12:17 UTC, a minute into U21's build: the system log
  simply ends, no shutdown record, no memory-killer or kernel line (S2). Windows was up again at 13:37:34 UTC
  and he did not restart it. Both have host names of the form `vmi...`. It points to the provider; that is a
  pointer, not a finding. Only he can read the provider's panel.
- **The Linux machine holds everything:** this platform, the v18 brain, the v7 bot, the main Terminal, `care`,
  `taksunuspa`, `lokaldowoz`, `balispa`. A build there is not free, and a stop there stops all of it. An hour
  after the stop it stood at load 6 on 6 processors; why was not found.

## 6. Mistakes of this window, and what a next window will trip on

- **Two faults reached his box because the made-up MetaTrader is too kind.** The worker stood still for ever in
  `import numpy` (a thread reading STDIN on Windows; 5.309). Every order was refused by the check (an EMPTY
  keywords dictionary handed to `order_check`; 5.310). Both passed every test. A fake written in Python cannot
  show what a real built-in function or a real Windows pipe does: the tests of 5.309 and 5.310 use the real thing
  (`PeekNamedPipe` by injection; a built-in made with `ctypes`). Expect a third of this kind at the first order.
- The first draft of 5.310 imported the module that reads the live chart feed (a guard test caught it) and
  dropped a default symbol in silence (found on re-reading). Read your own diff before the long suite.
- W-TT22 was handed before it was filed, and S1, S2 and four pastes were filed two hours late. He was told.
- A number in a filed paste was once typed wrong (TT-L1; put right before the commit). Take a paste from the
  session's transcript by a script; never type it again.
- "About half an hour" was said for 5.310; it took more than an hour. Do not promise a time.
- **The service has no window now.** A block of the form of W-TT18 or W-TT21 (`python tt_bridge.py run` in the
  window) would start a SECOND service beside the task's. Start it only with its task. Every block refuses
  while a service process runs; keep that.
- **`pythonw.exe` is not a way to hide it:** the worker's log lines would go into the pipe that carries its
  status. A Windows service is not a way either until a MetaTrader without a desktop has been tried.
- A file for the Windows box changes only with a release, and reaches it only from `/downloads/` when three
  hashes agree. To put one in place the service must be stopped first, by him, in Task Scheduler.
- Both boxes' clocks are UTC+1. The service's log lines and `journalctl` are in that clock; blocks print UTC.
- The three state pages are full to the byte (START_HERE 16000, OPEN TODAY 70000, the guard 7000). To add a
  sentence, take one out.
- The full suite takes 10 to 11 minutes, one process, before every commit. The harness subscribes to each new
  pull request by itself: unsubscribe after every push. GitHub Actions do not run (billing, his side).
- The stand-ins were in this window's scratch folder and are gone: fake `docker`, `git`, `sleep`, `df` on the
  PATH with the real app on a sqlite file for U blocks; PowerShell 7 with made-up cmdlets (process list, fetch,
  scheduled task) for W-TT blocks. Each block's own section in the record says what was tried and what was not.

## 6b. After this page was written, the same day: 5.311 (the page only; merged 17:20 UTC; on the box by U22 only)

He sent a list (times, BOS / CHoCH, swings, gaps, sweeps, timeframes, live price), "here not show supoort registent
indicator" and "screen sometime dancing", with a screenshot of the Trading Terminal page. Done in 5.311:
the passing notices no longer push the page (reproduced in a browser, then 0 shifts); a Support / Resistance study;
three clocks under the chart; the studies checked on real candles of another market (no repainting in 35,652 chart
states). **TT-L2 (read-only) ran on his box at 17:05 UTC:** the broker's clock is UTC + 2 h (26 quotes; and 3992 of 3992
bars equal the platform's candles at that shift only); timeframes agree, 1333 of 1333. Not seen: the live quote
against MetaTrader's window; 5.311 on his box. CHANGELOG 5.311 says what the studies do not have.
**Merged on his word "Merge 5.311" (pull request 239, merge `05114d5`). S0 of 17:23 UTC: branch right, head
`45ee8f7`, 5.310, all Up, Traceback 0. Block U22 (in the blocks record, tried on a stand-in) updates the box: read
its paste before calling 5.311 "on the box".**
**U22 ran (his paste after 17:39 UTC): app and sweeper 5.311, head `05114d5`, the three page checks True, Traceback
0. The build took fastapi 0.170.7 with starlette 1.11.2 (tested here: 0.170.3 with 1.7.0).**

## 6c. Then: 5.312 (a draft when written; merged and on the box the same evening, see 6d) — the phone

His words with the U22 paste: "this terminal not good for mobile sir. not show like tradingview stule." On a phone
the toolbar took the screen (chart 150 px high) and a position's Close button stood 500 px off the screen. 5.312: four
views on a phone chosen by a bar at the bottom (watchlist, chart, trade, account); mode, link and EMERGENCY STOP on
every view; positions and pending orders as cards with their buttons. A desktop is not changed. Tried in a browser on
the stand-in only; his phone: NOT SEEN. Draft pull request 240; merge on his word, then S0 and an update block.

## 6d. Then his seven points on 5.312 (still the draft, pull request 240)

He asked for seven things "before merging". What is true of each is the table in CHANGELOG 5.312, section 9. Short:
- **Done:** fastapi and starlette pinned, `requirements.lock` (40 packages, hashes), the image and CI install it, and
  a test fails when the tests run on other versions (run the suite in an environment made from the lock: system
  Python here is NOT that); the broker's bid and ask on Sell and Buy (dimmed with the word `stale` when old); every
  list as cards on a phone; the stop is named E-STOP on a phone's top row (he asked about "ES").
- **Simulated only:** the order workflows from the phone page, the safety controls on the four views, reconnection,
  duplicates, position sync: the stand-in's made-up broker. The script is not in the repository (it needs the
  stand-in); what it checked is in the blocks record.
- **NOT done, and a window cannot do them:** his real Android Chrome and iPhone Safari (list P1 to P10 in the blocks
  record), and orders on a real MetaTrader (R6: a demo account of its own).
- His condition "if all ok then Merge" was NOT met and nothing was merged on it. Told so, he wrote "thanks sir
  Merge": merged 19:22 UTC (`18e6022`), S0, then U23: **5.312 is on the box**, 40 of 40 packages equal the lock.
  STILL OWED: his two phones (P1 to P10), and orders on a real MetaTrader (R6).
- **Asked the same evening, NOT built, his word needed by name:** a written market reading in the main Terminal
  (structure by timeframe, levels, two conditional set-ups, "wait for a 15-minute close above …" shown as a state).
  No LLM may write it (law): fixed rules over numbers the Terminal already computes. Filed in the blocks record.

## 6e. After 5.312 was on the box: 5.313 (a DRAFT when this was written; filed 2026-12-30 20:25 UTC)

He sent a picture of his iPhone (the page of 5.312 on real Safari, upright: SEEN) and asked, in one message, for the
broker's names `DXY_H7` / `VIX_F7`, for the "helping note", and for "one SMC indicator buy or sell all time show
with sl , tp and entry"; then for news circles. His words and the read-back are at the end of
`docs/BLOCKS_2026-12-17_RADAR_WINDOW.md`; what was built is the 5.313 entry of `docs/CHANGELOG.md`.
- **The PLAN study does not say buy or sell at every moment**: with no confirmed break it says WAIT. He was told.
  If he asks again for "always a side", the answer is the same: it would be false.
- **The plan is UNTESTED and is DISPLAY.** Do not connect it to Algo, the strategy gate or an order. Counting its
  results (does it win?) is a study of its own and needs his word.
- Dated contracts come from the broker's OWN list; "the 15th" as the day to prefer the next month is a rule of
  thumb. What his broker's list holds: NOT SEEN until U24's contract line is pasted.
- News circles are drawn only for a server whose name starts with `ICMarkets` (the clock rule's own broker).
- Merged on his word 21:06 UTC (pull request 241, `0090e61`); **on the box by U24 before 21:18 UTC**. His broker
  lists 7682 names, `DXY_H7`, `DXY_Z6` and `VIX_F7` among them. The page in his browser: NOT SEEN.
- His sample picture (big E / SL / TP tags, a shaded risk box, a trend badge, the previous day's high and low):
  filed, NOT built; a small release of its own after he has seen the plan on his bars.

## 6f. After 5.313 was on the box: his first confirmed order, and 5.314 (a DRAFT; filed 2026-12-30 21:47 UTC)

- He saw the page of 5.313 ("yes all ok") and asked how to set SL and TP, for Fib, ZigZag, "elite wave", a click on
  the news circle and Market Watch groups. Then he pasted a refused ticket and named the cause himself: **the ticket
  said gold while the chart was on silver.** A fault of the page, reproduced, fixed in 5.314 (the ticket follows
  the chart). Read the 5.314 entry of `docs/CHANGELOG.md`.
- **30 Dec 21:37 UTC: his order #37 from the page was CONFIRMED by the broker** (BUY 0.01 XAGUSD, SL 38.000,
  TP 43.000), seen in his paste of the page. It stands on 52901228, the v18 bot's DEMO account. R6 and R7 stay NOT RUN.
- NOT built, said to him: an automatic Elliott wave count (no one rule gives one count); a rejection mark at
  Support / Resistance (needs a written rule).
- Merged on his word 22:11 UTC (pull request 242, `154154a`). **On the box by U25, started 23:00 UTC**
  (his paste). His broker's folders for the groups: `Commodities\Metals`, `Forex\Majors`, `Crypto` and more.
- **His next ask (5.315):** an entry with a state (valid, waiting), SL and TP for every selected
  indicator, and a ZigZag that marks each line confirmed. Each entry is a rule of this window, UNTESTED; display only.

## 6h. 5.316: ONE indicator named SignalMesh (merged 31 Dec 06:56 UTC, pull request 244, `47c0ec4`; ON THE BOX by U27)

- His order of 31 Dec, word for word in the blocks file: no counter; read how every app's indicators performed, then make ONE
  indicator named SignalMesh.
- What the record says is section 1 of the 5.316 entry in `docs/CHANGELOG.md`. Short: nothing is proven; the SMC parts
  (order block, sweep, break-and-retest) were NOT ROBUST in the only tests; the PULLBACK with the trend was right in
  direction and entered late.
- So the indicator is the sensor's PULLBACK rule shown as a LIMIT plan (`TA.signalmesh`, rule `signalmesh-pb-v1`, frozen;
  a change is a NEW version, never an edit). UNTESTED. OFF until switched on. M15, M30, H1. Never wire it to Algo.
- It needs the broker's clock per bar: `news.json` gives `offsets`. No clock, no plan.
- On the box: U27 ran after his S0 of 09:18 UTC (app 5.316, sweeper 5.316, clock known 1 of 1).
- NOT tried: his broker's bars, a real phone, a real order from its ticket.

## 6g. 5.315: the Setups tab (merged 23:52 UTC, pull request 243, `4239e59`; ON THE BOX by U26; filed 2026-12-30 23:29 UTC)

- Built on his "yes sir" to "merge 5.314 now ... and then build 5.315". A tab "Setups": one line for each
  switched-on study that can give an entry (Plan, Fair Value Gaps, Order Blocks, Liquidity Sweeps, Fibonacci) with
  WAITING / VALID / TP1 / TP2 / STOPPED, entry, stop, two targets. One rule shape, the Plan's own walk
  (`TA.walk`); the ZigZag marks confirmed points and draws its forming leg dashed. Read the 5.315 entry of
  `docs/CHANGELOG.md`.
- **VALID means the rule's condition is met, never that the trade wins. Every rule is UNTESTED (n = 0).** Do not
  connect a setup to Algo, the strategy gate or an order; "Ticket" only fills the ordinary ticket.
- His remark "rule should different as different asset": the distances are each asset's own ATR, and the three
  multiples can be a symbol's own (kept in the browser). Numbers or rules chosen per asset by a window: NOT
  built; that needs a study per asset and his word.
- Merged on his word "Merge 5.315". On the box by U26 against his S0 of 30 Dec 23:56 UTC (his paste: app 5.315,
  sweeper 5.315, head `4239e59`). Tonight's backup and its off-server receipt: SEEN in that S0. The page in his
  browser: NOT SEEN.
- **His question after it, answered, NOT built:** a list where each setup has its own Algo ON / OFF. Said to him:
  possible and the right design, but CLAUDE.md does not allow it yet (his word), every setup has n = 0, Algo needs
  a demo account of its own with R6 passed, and the brain (language models in its council) stays out of the
  Terminal's gate. Recommended first: a counter of each setup's results with no orders. It needs his word; his
  "Merge 5.315" was a merge word and is not read as that word.

## 7. How he works (the short form; `docs/START_HERE.md` has his words)

One paste per step. Name the box. One physical line. Say what correct output looks like and what the command
hides. Read every paste back. NOT SEEN and NOT KNOWN are answers. Short messages: "why write lot here sir". Merge
only when he writes "merge". No subscription, no check-in. Never a password, a token or the Windows box's
address in chat or in a file. Nothing restarts, stops or deletes without his word.

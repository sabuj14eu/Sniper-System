# WHAT THE WINDOW OF 26-27 DEC 2026 DID — and how the next update is done (Stock Hunter included)

Written 2026-12-27 12:35 UTC at repo 5.305, on Shyam's word: "write what you did here so next time if i need to update stock
hunter then i will do." This page is HISTORY from the day it is written. Read `docs/START_HERE.md` and the first
section of `docs/OPEN_ITEMS.md` first; where they disagree with this page, they win; where the box disagrees, the box wins.

## 1. What was released (each has its entry in `docs/CHANGELOG.md` and its block in `docs/BLOCKS_2026-12-17_RADAR_WINDOW.md`)

| Version | What | On the box |
|---|---|---|
| 5.299 | Crypto Hunter Terminal as a trading screen (studies, drawings, Details, Performance) | YES, his U11 paste, 26 Dec |
| 5.300 | Volume Profile, Anchored VWAP; research P1c: 0 ROBUST again | YES, with 5.301 |
| 5.301 | alerts on a drawing, Tester tab, ZigZag study recorded live (paper), market overview | YES, his U12 paste, 26 Dec |
| 5.302 | **Stock Hunter keeping rules** (`stockhunter/retention.py`); research P1d: NEGATIVE | YES, his U13 paste, 26 Dec |
| 5.303 | keeping rules for Crypto Hunter's candidates / heartbeats and the webhook log's telemetry receipts | YES, his U15 paste, 27 Dec |
| 5.304 | Any Asset Chart (`/crypto-hunter/viewer`): any Binance SPOT pair, display only, nothing stored | YES, his U15 paste, 27 Dec |
| 5.305 | chart page: price scale back on automatic, Auto button, buttons to and from the terminal; ZigZag lines stay 48 h | merged on his word; **the U16 paste decides** |

Also done by him on the box: C1 (docker build cache cleared, about 100G free of 193G) and K7 (7 nightly dumps kept instead of 14).

## 2. How an update reaches the box — the routine that worked every time

1. Work on `claude/happy-bohr-jzt3jy`. **The box runs `claude/quirky-davinci-8wvfxd`**; every pull request is a DRAFT against it.
2. A release moves five lines together: `app/version.py`, the first heading of `docs/CHANGELOG.md` (with a MIGRATION
   NOTE), the version line of `tests/test_crypto_hunter_5185_investment_replay.py`, lines 3-4 of `docs/START_HERE.md`
   (the file stays under 16,000 bytes) and "OPEN TODAY" in `docs/OPEN_ITEMS.md` (that section stays under 70,000 bytes:
   measure before writing, REPLACE text, never append).
3. `rm -f .env test_brotherbot.db`, then the FULL suite in ONE process (about 10-15 minutes). The standing failure is
   `tests/test_platform_5128.py::test_every_page_is_measured_where_the_data_is`; two tests of `test_audit_se01_5240.py`
   failed on Saturday 26 Dec and passed on Sunday 27 Dec (they depend on the weekday).
4. Merge only when he writes "merge". Then ask for a fresh S0 paste (section 6 of START_HERE) and read it back.
5. Give ONE update block, one physical line, tried first on a stand-in (fake `docker` / `git`): branch guard -> running
   version guard -> `git pull --ff-only` -> the pulled version -> build -> `up -d` of the services that changed ->
   a wait -> the versions -> read-only parts -> Traceback counts -> `== Uxx done ==`. U15 and U16 are the newest examples.
6. Write his paste into the record. Unsubscribe from the pull request each time the harness subscribes; schedule nothing.

## 3. Updating STOCK HUNTER

- Code: the package `stockhunter/`; its pages are served by `app` (`app/routers/stocks.py`); tables `sh_*`.
  Read `docs/STOCK_HUNTER_HANDOFF.md` and `docs/STOCK_HUNTER_FREEZE.md` before changing anything in it.
- It runs as its OWN compose service `stockhunter` (the same image, `python -m stockhunter.run`). **A block that does
  not name it does not update it:** U15 and U16 restart app, sweeper and cryptohunter only, so the stockhunter container
  still runs the code of 5.302 — nothing of Stock Hunter changed since.
- The block that updated it last is **U13** (26 Dec). Its middle is the pattern to copy:
  `docker compose build --no-cache app && docker compose build sweeper stockhunter && docker compose up -d app sweeper stockhunter`
  and its version line: `docker compose exec -T stockhunter python -c 'import app; print(app.__version__)'`.
- Its keeping rule (5.302): once a day at the first loop turn after 21:00 New York, `sh_candidates` rows older than
  60 days that never became a signal and `sh_heartbeats` older than 30 days (never a job's newest). Signals, events,
  outcomes, bars and the research tables are never deleted. **Its first run on the box is NOT SEEN**; block D1 (26 Dec)
  is the read-only block that shows Stock Hunter's stored data. A one-time `VACUUM FULL` of `sh_candidates` (to give
  the disk space back) was NOT done and needs his word.
- It never places, routes or instructs an order. A change to its scanner rules is a NEW versioned engine, after research.

## 4. What is true of the things built here, so nobody reads more into them

- **The scanner's levels are not a tested signal.** Research P1: 0 ROBUST of 246 combinations; P1c (twelve more pairs): 0 ROBUST; P1d
  (five-year replay): NEGATIVE; the final holdout was NOT read. The Any Asset Chart shows a plan only when every
  condition of a rule is met on fresh closed bars, and says UNTESTED.
- **Any Asset Chart is SPOT only.** A rule of 5.185 / 5.298 says this server never calls Binance's futures addresses.
  Silver and plain gold exist on Binance only as futures, so they are not on the page; gold on spot is PAXG and XAUT.
- **ZigZag** (`zigzag-live-v1`, paper, NOT ROBUST in research): a plan is written only for an HH after an HL or an LL
  after an LH, confirmed after the recorder's first run. Replayed on 41 days of real bars: about 1.2 plans a day on
  BTCUSDT, 2.9 on ETHUSDT, 1.6 on SOLUSDT; the longest wait between two was 74 hours. Since 5.305 the terminal keeps the
  newest ENDED plan's lines on the chart, grey, for 48 hours when no plan is open.

## 5. Open, each needs his word (the list that counts is "OPEN TODAY")

- Reading Binance FUTURES from the server for the Any Asset Chart (silver, plain gold).
- An FVG-retest study: never tested; the order-block retest (two versions) and break-retest were — 0 ROBUST. Research
  first; a paper plan only if the study says ROBUST.
- **The long-term investment page** (where a price stands in its own history over months and years; no top or bottom
  is forecast): his word of 27 Dec — "investment plan may do next window in future".
- For the year without hands: the 15 hand-made `pre-*` backup files (list first), a read-only check of the Windows
  box, the sweeper's memory over days, the first removal of old nightly dumps (NOT SEEN).

## 6. Mistakes made in this window, so they are not made again

- An update-block draft piped `crontab -l | sed | crontab -`: a failed read would have emptied the crontab. Found on
  the stand-in before it was given. Build the new file, check it, then install.
- The first build of the Any Asset Chart read Binance futures from the server and lived inside `cryptohunter/`. Four
  older guard tests stopped it; they were right. The full suite is run BEFORE the release is called ready.
- The chart page reset the time range for a new pair and not the price scale: after a hand-moved axis the next pair
  was an empty chart. It was reproduced in a browser before it was fixed. A page is tried the way a thumb uses it.
- "OPEN TODAY" was overrun three times by a few bytes. Measure with the test's own pattern first; nothing is written
  when it is over.

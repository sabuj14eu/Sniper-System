# START HERE — the platform window (one page; `tests/test_start_here.py` keeps it true)

Repo version when this page was last checked: 5.308
Last checked: 2026-12-29 20:42 UTC. Box 5.307 (U18); 5.308 DRAFT. FIRST docs/TRADING_TERMINAL_GUARD.md. Last window: docs/HANDOFF_2026-12-29_WINDOW.md. P1, P1c 0 ROBUST; P1d NEGATIVE; holdout NOT read.

This page is a document. It says what Shyam's pastes showed THEN. Only the box says what is true NOW
(CLAUDE.md, LIVE BEFORE COMMAND). That is why your first act is block S0 below and nothing else.

## 0. Why this page exists

The history files are too long to be trusted from their first lines:

- `docs/OPEN_ITEMS.md` (about 950 KB): its FIRST section, "OPEN TODAY", is the checked list of everything open. Read
  that section. Below it is history, newest entry first; search it, never read it whole.
- `docs/HANDOFF_PLATFORM_SESSION.md` (200 KB): history. Only its section 2 (how Shyam works) is read.
- `docs/BLOCKS_2026-12-17_RADAR_WINDOW.md` (newest blocks and pastes, newest LAST) and
  `docs/BLOCKS_2026-12-08_WINDOW_S.md` (580 KB, older). Every block given and every paste. Search them.

When this page and an older section disagree, this page wins. When this page and the box disagree, the box wins,
and you correct this page in the same commit.

## 1. Your first reply, exactly

1. Build nothing, open no pull request, subscribe to nothing, schedule nothing.
2. Read: this page, then "OPEN TODAY" (the first section of `docs/OPEN_ITEMS.md`), then section 2 of the handoff.
3. Answer Shyam in at most six lines: the production branch, the version this page names, the freeze date, what
   is open first (section 5), and that you will not merge, restart, delete or subscribe without his word.
4. Give block S0 (section 6) word for word, name the box, say what correct output looks like, ask for the result.
5. Read his paste back line by line against section 4. Every difference is a finding: say it, do not explain it away.

## 2. Shyam's rules, word for word (they outrank your habits)

- "How I work: one paste per step, name the box, every Linux block starts with cd /srv/brotherbot, ONE physical
  line, say what correct output looks like, and give me the tested file word for word. Witness the live state
  before any command. Nothing false: say NOT SEEN or NOT KNOWN when that is the truth, read every time from the
  clock, and name anything your own command hides. Never ask for a password or key in chat. Merge only when I say
  merge. Anything that deletes or moves real rows, restarts a service, or touches the bot or Terminal side needs
  my word first."
- "Please no auto subscription. when i write then check sir."
- "why write lot here sir. please only write massage what i need to know and command."
- "I do not want anything false sir." · "Do not fabricate data or use fallback values that look like real market
  data. Keep all changes isolated until tested. No production deployment without approval."
- "we do not want more develop now. we want system performance and stability" (9 Dec: no platform update until
  6 Jan 2027, except read-only blocks, a fix for a fault that stops the system, or a build he orders by name).

## 3. The mistakes already made here, so that you do not make them

1. **Subscribing.** The harness subscribes every new pull request by itself. Unsubscribe right after opening it AND
   again when the `subscription.created` notice arrives. No check-ins, no timers.
2. **Merging on a guess.** "if all done then" is not the word. The word is "merge". Ask in one line.
3. **A time from memory.** Run `date -u` every time a time is written. Never round forward.
4. **A long answer.** A few lines and ONE block. Tables and reasoning go into the blocks file.
5. **A block that was never run.** Run it in a stand-in first (fake `docker`/`git`, local Postgres, the stand-in
   PowerShell), with the failure cases. Then say what the stand-in could NOT test and what the block HIDES
   (`cut -c`, `tail`, `grep`, a count instead of the lines). What a block hid is NOT SEEN, not "fine".
6. **Linux habits on Windows.** The Windows box runs PowerShell 5.1: no `&&`, statements end with `;`, variables
   are not case-sensitive (`$T` IS `$t`). An MT5 tool is started through the scheduled task `BBRepair`, so that it
   runs in the terminal's own Windows session.
7. **A secret in chat or in the repo.** Never: `.env`, tokens, passwords, API keys, the Windows box's address, the
   account registry. The only logins that may be written are 52834417 and 52901228.
8. **A subset of the tests before a commit.** `rm -f .env test_brotherbot.db`, then the FULL `pytest -q`, one
   process at a time, about 19 minutes here. Last count: 3316 passed, 50 skipped (TA-Lib, not installed), 0 failed (Thu 24 Dec 13:06 UTC, 10 min, the merged tree). On a Saturday 2 FAIL
   ("OPEN TODAY" 2.4); in the first 90 minutes of a UTC day one fewer passes and one more is skipped. A lower
   count is a finding.
9. **Half a release.** A release moves FIVE lines together: `app/version.py`, the heading in `docs/CHANGELOG.md`,
   line 225 of `tests/test_crypto_hunter_5185_investment_replay.py`, the version line of this page, and the
   heading of "OPEN TODAY" (after re-checking that section). `tests/test_docs_current_5294.py` holds the fifth.
10. **The wrong base.** Develop on the `claude/...` branch the harness names. Every pull request is a DRAFT against
    `claude/quirky-davinci-8wvfxd`, which is what the box runs. Not the default branch. Never `git checkout`
    another branch on the box.
11. **`gh pr ...`.** Only `gh api` (REST) works. Merge = both `test` checks green on the head, then
    `POST pulls/N/ccr/ready_for_review`, then `PUT pulls/N/merge` with `merge_method=merge` and the full `sha`.
12. **Touching another side.** The bot (v7, the brain) and the Terminal (`DESKTOPINTERFACE`) belong to other
    windows. You answer them with a paste-ready note that starts "FROM THE PLATFORM WINDOW" and ends "Nothing asked
    of you." Shyam carries it.
13. **A tool that sets where the order was to add.** `mt5_repair.py` overwrites and removes inside a window;
    `mt5_fill.py` only adds where nothing is held. Any write to candles: dry run, fresh backup, his word.
14. **A number without a prediction.** Before a dry run write down what you expect. The difference is what you
    did not understand; record it, including when you were wrong.
15. **Appending to this page.** It has a size limit on purpose. Replace a line; history goes to the other files.

## 4. The state when this page was last checked (fact · who saw it, when)

- Linux box `vmi3221804`, `/srv/brotherbot`, branch `claude/quirky-davinci-8wvfxd`: app AND sweeper 5.296, head
  `d014c3b`, 20 watchers, `snapshot_writers` GREEN, Traceback 0 and 0 · his U8 paste, 24 Dec about 13:27 UTC.
  cryptohunter and stockhunter images: NOT READ since 17 Dec (then 5.289).
- The RED alert DELIVERS: no admin has a bot, so it goes to Stock Hunter's Telegram channel from `.env` (5.295).
  He pasted the real message, 23 Dec 23:18 UTC. `alert_delivery` GREEN. 5.296 (the message says where a RED is going,
  words only) runs on the box (U8): `UPDATE SENT`; the outlook of the witness reads NOT KNOWN. No reminder or recovery seen.
- 24 Dec: the box also runs Care (`/srv/care/app`, compose project `care`, 127.0.0.1:5300, nginx site
  `care.signalmesh.dev`): its own private repository and window; deployed from here by blocks K1 to K8; the
  platform was only read. Platform mail goes by the admin form's DATABASE key (Brevo accepts it, K8); the
  `BB_BREVO_API_KEY` line in `.env` is dead and unused.
- This repository is PRIVATE since 24 Dec and GitHub's checks do not start (its billing message). "Checks
  green" (mistake 11) cannot be met: 5.296 was merged on the full local run, by his word. Billing is his.
- **app and sweeper are restarted TOGETHER on every update, also when no sweeper code changed.** U3 of 19 Dec
  restarted `app` only: three days on two versions. `tests/test_update_blocks_5293.py` refuses such a block.
- Watchers · A1 paste, 22 Dec 22:44 UTC: 16 GREEN; RED `mt5_outside_witness` (1 of 310 series, 8 bars differ,
  INC-0073 open since 9 Dec); AMBER `shared_signal_ids`. Both are standing rows. U8 paste: a SECOND RED,
  `candle_freshness` (GER40 without 15m bars since 24 Dec 02:48 UTC, INC-0107); cause NOT KNOWN, my reading the
  exchange's holiday (no holiday calendar here); a fault if still RED after GER40 trades on 28 Dec. A1 paste: 6 containers,
  0 restarts; database 11 GB; certificate ends 21 Feb 2027.
- Disk 112 of 193 GB · D1 paste, 22 Dec 23:50 UTC: 21 GB is reclaimable Docker build cache and 11.6 GB is 33
  hand-made dumps. Deleting either needs his word. NOT done.
- Windows box `VMI3230873`, `C:\brotherbot` · W1 paste, 22 Dec 22:46 UTC: services `BrotherBotReporter`,
  `BrotherBotReporterV18`, `SniperExecutorV18`, `SniperExecutorV7` Running. It had restarted by itself at 22:42
  UTC: cause NOT KNOWN, CPU in a normal hour NOT READ. `mt5_reporter.py` 1.13.0, `mt5_compare.py` 1.1.3,
  `mt5_fill.py` 1.0.0 are F1 and F2 pastes of 16 Dec, not read again since that restart.
- Task `BBCompareDaily` (02:10 UTC: fill, then comparison): its comparisons arrive (43, 27, 7, now 1 series
  differing); `fill_daily.txt` itself was never read.
- Backup: the nightly dump was seen for 19 to 22 Dec (1.4 GB, verified, 14 kept). Off-server copy: the script
  printed "off-site: NOT CONFIGURED" on 22 Dec; the Windows pull task failed 16 Dec, was run by hand 17 Dec and
  is NOT READ since. Restore drill: PASSED once (16 Dec), not scheduled.
- Terminal: 2.42.0 on its box, 4470 checks, 0 FAIL · his T16 paste, 22 Dec 23:48 UTC.
- v18 (52901228) and v7 (52834417) are DEMO. `C:\MT5_real` is REAL money, its EAs trade alone: his word of 8 Dec
  (brain `OPEN_ITEMS`). Nothing in this repo sends an order. Acceptance of 5.293: `docs/ACCEPTANCE_5293.md`
  (READY WITH KNOWN LIMITATIONS). Go-live status: `docs/GO_LIVE_STATUS_2026-12-16.md` (NOT READY).

## 5. Open, in this order (all of it, with evidence lines: "OPEN TODAY" in `docs/OPEN_ITEMS.md`)

1. His ruling: `C:\MT5_real` trades real money while the acceptance text says "DEMO ONLY". Nothing was touched.
2. `candle_freshness` RED (GER40, above): read it again on 28 Dec. `mt5_outside_witness` RED is VIX 1h, 8 bars of 9 Dec (his W3
   paste): a roll seam by my reading; it leaves the compared range about 30 Dec. No candle is written without
   his word.
3. A read-only block for the off-server backup copy (the receipt and the Windows task). Owed by this window.
4. Disk, each on his word: build cache, the hand-made dumps, keeping rules for `sh_candidates`, `ch_candidates`,
   `webhook_logs`. Then pinned dependencies (nothing is pinned).
5. NOT SEEN: a real AI turn; the radar on a weekend (26 and 27 Dec) and on 25 Dec and 1 Jan (no holiday
   calendar: it will read "not measured"); which series is RED in the outside witness; whether the v7 webhook
   secret was rotated (the record says both; only the fingerprint block on both boxes decides).
6. Audit items still open here: MD-03 / RM-02, PF-03, PF-04, PF-05, PINE-01 (part). Platform audit items no longer
   need an item-by-item ask (his word of 1 Dec); deleting or moving real rows and anything bot-side still do.
7. Known and not fixed: `tests/test_control_page_5257.py` has one test that fails in a 22-file subset and passes
   alone and in the full suite; two tests fail on Saturdays. TradingView (Pine) runs to 10 January by his word.

## 6. Block S0 — Linux box `vmi3221804`, READ-ONLY, one physical line

Tested 16 Dec in a stand-in (fake `docker` and `git`, local Postgres): empty tables; seeded rows; database down;
a receipt naming another dump. Run on the box: his paste of 17 Dec 17:21 UTC. It hides: lines are cut at 120 to 300 characters; Traceback is a count, not the text; only watchers that are
not GREEN are listed.

```
cd /srv/brotherbot && echo "== S0: the live state a new window starts from (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)" ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)" ; echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 2 the platform's watchers that are not GREEN --" ; w="$(P -Atc "select name || ' · ' || status || ' · ' || coalesce(to_char(last_run_at at time zone 'UTC','MM-DD HH24:MI'),'never') || ' UTC · ' || left(coalesce(detail,''), 200) from engineering_checks where status <> 'GREEN' order by status, name" 2>&1 | cut -c1-300)" ; echo "${w:-no row that is not GREEN (read the count on the next line before believing it)}" ; echo "watcher rows: $(P -Atc "select count(*) || '   GREEN ' || count(*) filter (where status='GREEN') || '   newest run ' || coalesce(to_char(max(last_run_at) at time zone 'UTC','MM-DD HH24:MI'),'none') || ' UTC' from engineering_checks" 2>&1 | cut -c1-160)" ; echo "-- 3 the newest three comparisons of MT5 against the platform --" ; echo "received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock" ; c="$(P -Atc "select to_char(received_at at time zone 'UTC','MM-DD HH24:MI') || ' | ' || mt5_login || ' | ' || series || ' | ' || n_differences || ' | ' || bars_compared || ' | ' || missing || ' | ' || extra || ' | ' || different || ' | ' || shifted || ' | ' || clock_status from compare_reports order by received_at desc limit 3" 2>&1 | cut -c1-200)" ; echo "${c:-NO ROWS in compare_reports}" ; echo "-- 4 the nightly backup and its off-server receipt --" ; /usr/bin/python3 -c $'import json,os\nr="backups/nightly"\ntry:\n    L=json.load(open(r+"/LAST.json"))\nexcept Exception as e:\n    print("LAST.json NOT READABLE:", type(e).__name__, str(e)[:120]); raise SystemExit(0)\nprint("last backup: file", os.path.basename(str(L.get("file"))), " bytes", L.get("bytes"), " ok", L.get("ok"), " finished", L.get("finished"), " reason", str(L.get("reason"))[:80])\ntry:\n    O=json.load(open(r+"/OFFSITE.json"))\nexcept Exception as e:\n    print("OFFSITE.json NOT READABLE:", type(e).__name__, str(e)[:120]); raise SystemExit(0)\nprint("off-server receipt: file", O.get("file"), " host", O.get("host"), " at", O.get("at"))\nprint("  the receipt names the last backup:", O.get("file")==os.path.basename(str(L.get("file"))), "  same sha256:", O.get("sha256")==L.get("sha256"))' 2>&1 | cut -c1-220 ; echo "-- 5 the last 24 hours --" ; echo "Traceback lines: app $(docker compose logs --since 24h app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 24h sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== S0 done =="
```

Correct output: branch `claude/quirky-davinci-8wvfxd`; app and sweeper print the same version as each other;
every container "Up"; part 2 lists the standing rows `mt5_outside_witness` RED and `shared_signal_ids` AMBER
(any other row is a finding, and so is `alert_delivery` RED: read its words); part 3's newest row has `missing`
no higher than the row before it; part 4 says whether the off-server receipt names last night's dump (on 22 Dec
it was NOT KNOWN: say what it prints); Traceback 0 and 0; the last line is `== S0 done ==`.

## 7. What Shyam pastes as the first message of a new window

> You are the platform window for SignalMesh (sabuj14eu/Sniper-System). Read docs/START_HERE.md and do exactly
> what its section 1 says. Short answers, one block per step.

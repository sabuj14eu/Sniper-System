# START HERE — the platform window (one page; `tests/test_start_here.py` keeps it true)

Repo version when this page was last checked: 5.293
Last checked: 2026-12-22 21:55 UTC, by the radar window (section 4's first line only; the rest is window S's of 16 Dec).

This page is a document. It says what Shyam's pastes showed THEN. Only the box says what is true NOW
(CLAUDE.md, LIVE BEFORE COMMAND). That is why your first act is block S0 below and nothing else.

## 0. Why this page exists

The history files are too long to be trusted from their first lines:

- `docs/HANDOFF_PLATFORM_SESSION.md` (190 KB): its opening lines describe September; its section 16 is from
  November and tells you to subscribe to pull requests, which Shyam has forbidden since 9 Dec. The newest state is
  in the LAST paragraphs before section 16.
- `docs/OPEN_ITEMS.md` (850 KB): the newest entry is FIRST. Read the first `## ` entry; older ones only by search.
- `docs/BLOCKS_2026-12-08_WINDOW_S.md` (470 KB): the newest section is LAST. Every block given and every paste,
  word for word. Search it; never read it whole.

When this page and an older section disagree, this page wins. When this page and the box disagree, the box wins,
and you correct this page in the same commit.

## 1. Your first reply, exactly

1. Build nothing, open no pull request, subscribe to nothing, schedule nothing.
2. Read: this page, then the first entry of `docs/OPEN_ITEMS.md`, then section 2 of the handoff.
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
   process at a time, about 7.5 minutes. Last count: 3193 passed, 50 skipped (all TA-Lib, not installed), 0 failed (Tue 22 Dec, 19 min here); on a Saturday 2 FAIL (OPEN_ITEMS 19 Dec, OPEN 5) (in the first 90 minutes of a UTC day
   one fewer passes and one more is skipped). A lower count is a finding.
9. **Half a release.** A release moves FOUR lines together: `app/version.py`, the heading in `docs/CHANGELOG.md`,
   line 225 of `tests/test_crypto_hunter_5185_investment_replay.py`, and the version line of this page.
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

- 17 Dec about 14:15 UTC (his read-only paste in the academy window): checkout `claude/quirky-davinci-8wvfxd`
  at `e6302ed`, app 5.286, academy folder updated to book commit `a1937cd` (PDF build `134eabc42b8c`, DRAFT).
  Later the same afternoon his paste showed app and sweeper 5.287 (Practice tab, 500 questions read), and the
  owner's RELEASE_STATUS = FINAL with tasks 3 and 4 waived (academy commit `c6dd4cf`). 5.289 IS on the box (Asset
  Radar: strip on every page, `/early-move`, Telegram event `early_move`): app, sweeper and cryptohunter 5.289,
  head `f4a147a`, radar LIVE with 29 measured · his U1 and R3 pastes, 17 Dec 18:37 and 18:45 UTC.
  5.290 IS on the box (the radar strip stands still; stage and direction colours; early stages first): app and
  sweeper 5.290, head `f1943cd` · his U2 paste, 17 Dec about 20:45 UTC. cryptohunter and stockhunter: 5.289 image.
  5.291 IS on the box (admin "Server status" lists the Service Map's rows, not the five seed rows): app 5.291,
  head `991cd13`, panel 8 live · 5 no signal · 0 bad of 13 · his U3 paste, 19 Dec between 23:16 and 23:43 UTC.
  sweeper still runs the 5.290 image: U3 restarted `app` only, AND THAT WAS A FAULT — a snapshot row written by
  another version is never served, so for three days the web workers computed their own copies (CHANGELOG 5.292).
  **app and sweeper are restarted TOGETHER on every update, also when no sweeper code changed.**
  5.292 IS on the box (radar "market closed"; the sweeper refreshes the desk cells): app AND sweeper 5.292, head
  `ff3d491` · his U4 paste, 22 Dec about 21:05 UTC. Repo 5.293 (source cards refreshed by the sweeper; watcher
  `snapshot_writers` and VERSION SPLIT on Server status; a test on every update block) is NOT on the box.
- Linux box `vmi3221804`, `/srv/brotherbot`, branch `claude/quirky-davinci-8wvfxd`, app 5.284, sweeper 5.284,
  head `b1d011f` · his D13 paste, 16 Dec about 13:27 UTC. Since R2 (16:58 UTC) the checkout is at `3d742ab`
  (documents, tests, one script); the running image is still 5.284. Repo 5.285 and 5.286 (the plan table; the
  AI report rules, plan arithmetic and answer limit; built 16 Dec on his word) are NOT on the box.
- Windows box `VMI3230873`, `C:\brotherbot`: `mt5_reporter.py` 1.13.0, `mt5_compare.py` 1.1.3, `mt5_fill.py`
  1.0.0 (the served files, by sha256); service `BrotherBotReporter`, account 52834417, 31 symbols on 5 timeframes ·
  his F1 and F2 pastes, 16 Dec.
- Task `BBCompareDaily`, 03:10 Windows time (02:10 UTC): `mt5_fill.py --apply --yes`, then the comparison · F4
  paste, 16 Dec 13:58 UTC. A real night: NOT SEEN.
- Candles: 11,484 missing bars added on 16 Dec, none changed. The comparison of 14:08 UTC: 27 of 310 series
  differ, MISSING 1,180 (VIX 1m), for reasons written in the first entries of OPEN_ITEMS. A NEW missing count is
  a new fault.
- Backup: nightly dump about 22:22 UTC on the Linux box; the Windows box pulls a copy (task "SignalMesh off-server
  backup pull", 23:10 UTC) · K5 to K7 pastes, 16 Dec. A real night of the pull: NOT SEEN.
- Terminal: 2.36.0 on the box; 2.36.1 merged, not on the box · the Terminal window's note of 16 Dec, not our paste.
- v18 (52901228) and v7 (52834417) are DEMO. `C:\MT5_real` is REAL money, its EAs trade alone: his word of 8 Dec
  (brain `OPEN_ITEMS`). Nothing in this repo sends an order. Acceptance of 5.293: `docs/ACCEPTANCE_5293.md`.

## 5. Open, in this order (the detail is in the first entries of `docs/OPEN_ITEMS.md`)

1. Witness the first night: the backup pull (receipt names last night's dump, watcher `backup_freshness`) and the
   nightly fill (`fill_daily.txt`, then the comparison's counts). S0 shows the Linux half.
2. His decisions, none acted on: the 19 single 1m bars that differ; VIX 1m's 1,180 missing bars; `BACKUP_KEEP`
   14 to 7 after the backup night; the repo is public.
3. Repo 5.285 + 5.286 wait for the deploy on the box (live read first). Then his acceptance: Ask AI with
   `claude-sonnet-5-5` answers; the answer has the report parts; each plan shows `math`. NOT SEEN until then.
4. One-year items, each on his word: build-cache prune, the hand-made `pre-*` backup files, keeping rules for
   `sh_candidates`, `ch_candidates`, `webhook_logs`.
5. He asked for a 15-point go-live audit (16 Dec). Given as a status, verdict NOT READY:
   `docs/GO_LIVE_STATUS_2026-12-16.md`. He chose to solve its blockers one at a time. Done: the restore drill PASSED on
   the box (16 Dec 17:19 UTC, 1,248 s); SSH password and root login are OFF (16 Dec 18:14 UTC; he logs in with
   his own key, never ask him for a password); the Linux box rebooted and came back by itself (16 Dec 18:55 UTC). Next in his order: the RED-watcher alert, pinned dependencies,
   disk keeping rules. One at a time, each on his word.
6. Known and not fixed: one test in `tests/test_control_page_5257.py` fails when run in a 22-file subset and
   passes alone and in the full suite (test order; cause not looked for).

## 6. Block S0 — Linux box `vmi3221804`, READ-ONLY, one physical line

Tested 16 Dec in a stand-in (fake `docker` and `git`, local Postgres): empty tables; seeded rows; database down;
a receipt naming another dump. NOT run on the box yet. Its parts are from blocks that did run there (D13, C1, C2,
K6). It hides: lines are cut at 120 to 300 characters; Traceback is a count, not the text; only watchers that are
not GREEN are listed.

```
cd /srv/brotherbot && echo "== S0: the live state a new window starts from (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)" ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)" ; echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 2 the platform's watchers that are not GREEN --" ; w="$(P -Atc "select name || ' · ' || status || ' · ' || coalesce(to_char(last_run_at at time zone 'UTC','MM-DD HH24:MI'),'never') || ' UTC · ' || left(coalesce(detail,''), 200) from engineering_checks where status <> 'GREEN' order by status, name" 2>&1 | cut -c1-300)" ; echo "${w:-no row that is not GREEN (read the count on the next line before believing it)}" ; echo "watcher rows: $(P -Atc "select count(*) || '   GREEN ' || count(*) filter (where status='GREEN') || '   newest run ' || coalesce(to_char(max(last_run_at) at time zone 'UTC','MM-DD HH24:MI'),'none') || ' UTC' from engineering_checks" 2>&1 | cut -c1-160)" ; echo "-- 3 the newest three comparisons of MT5 against the platform --" ; echo "received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock" ; c="$(P -Atc "select to_char(received_at at time zone 'UTC','MM-DD HH24:MI') || ' | ' || mt5_login || ' | ' || series || ' | ' || n_differences || ' | ' || bars_compared || ' | ' || missing || ' | ' || extra || ' | ' || different || ' | ' || shifted || ' | ' || clock_status from compare_reports order by received_at desc limit 3" 2>&1 | cut -c1-200)" ; echo "${c:-NO ROWS in compare_reports}" ; echo "-- 4 the nightly backup and its off-server receipt --" ; /usr/bin/python3 -c $'import json,os\nr="backups/nightly"\ntry:\n    L=json.load(open(r+"/LAST.json"))\nexcept Exception as e:\n    print("LAST.json NOT READABLE:", type(e).__name__, str(e)[:120]); raise SystemExit(0)\nprint("last backup: file", os.path.basename(str(L.get("file"))), " bytes", L.get("bytes"), " ok", L.get("ok"), " finished", L.get("finished"), " reason", str(L.get("reason"))[:80])\ntry:\n    O=json.load(open(r+"/OFFSITE.json"))\nexcept Exception as e:\n    print("OFFSITE.json NOT READABLE:", type(e).__name__, str(e)[:120]); raise SystemExit(0)\nprint("off-server receipt: file", O.get("file"), " host", O.get("host"), " at", O.get("at"))\nprint("  the receipt names the last backup:", O.get("file")==os.path.basename(str(L.get("file"))), "  same sha256:", O.get("sha256")==L.get("sha256"))' 2>&1 | cut -c1-220 ; echo "-- 5 the last 24 hours --" ; echo "Traceback lines: app $(docker compose logs --since 24h app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 24h sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== S0 done =="
```

Correct output: branch `claude/quirky-davinci-8wvfxd`; app and sweeper print the same version as each other;
every container "Up"; part 2 lists `mt5_outside_witness` RED until the comparison's windows pass 15 Dec (any
other row is a finding); part 3's newest row has `missing` no higher than the row before it; part 4 says
`ok True` and both `True`; Traceback 0 and 0; the last line is `== S0 done ==`.

## 7. What Shyam pastes as the first message of a new window

> You are the platform window for SignalMesh (sabuj14eu/Sniper-System). Read docs/START_HERE.md and do exactly
> what its section 1 says. Short answers, one block per step.

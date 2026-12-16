# SIGNALMESH — GO-LIVE STATUS AGAINST THE 15-POINT AUDIT (short) — 16 Dec 2026, first given 15:59 UTC, **updated 19:05 UTC**, platform window S

**Verdict: NOT READY FOR PRODUCTION APPROVAL.** This is a status from evidence already held (Shyam's pastes from the
boxes, the repo's files, the test run of today). It is NOT the full audit: most sections were not independently
re-checked today and say so. Since 15:59 UTC three blockers were worked on the box, each on Shyam's word and each with his paste as
proof: the restore drill, SSH, the reboot. No app code was deployed or changed. Everything runs on DEMO accounts; this repo
(the platform) never sends an order. Trading logic lives in Pine, the v7 bot and the brain, which are other
windows' repos and are not judged here.

Statuses: PASS = seen with evidence · FAIL = a known problem · NOT TESTED = no evidence · BLOCKED = needs someone else.

| # | Section | Status | Evidence, or what is missing |
|---|---|---|---|
| 1 | Architecture | PARTIAL | The audit of Nov 2026 (`sabuj14eu/brother-developer`, `docs/audit_2026-11/`) found 1 CRITICAL and about 30 HIGH across all sides. On the platform: the CRITICAL (DB-17, seed rows in the journal) was closed on the box 1 Dec (rows archived, his paste); SE-01, TG-01, UI-02/03, RM-05, DB-06 were fixed in 5.240. Still open at the last record (1 Dec): MD-03/RM-02 (which source may write), PF-03/04/05 (holdout), PINE-01 (two alerts can share one signal id), REC-01 (restore drill). Not re-checked today. Dead code, unused dependencies, every endpoint: NOT TESTED. |
| 2 | Database | FAIL | No migration tool and no rollback procedure (tables by `create_all` plus a schema guard, `app/main.py`). Restoration: PASS on the box 16 Dec (row 9). PINE-01 open: the platform keeps one row per signal id and a later alert with the same id overwrites it, so that history can change. PASS: an account that holds trades cannot be deleted (5.240, test); candle writes by the tools are archived and audited; race tests in the suite pass. |
| 3 | Market data | PARTIAL | PASS for MT5 candles: 16 Dec 14:08 UTC, 297,327 of 304,544 bars identical to MT5, clock AGREE, 31 of 31 symbols in real time (12:24 UTC). Known: 27 of 310 series differ (contract rename of 15 Dec, VIX 1m 1,180 bars missing). NOT TESTED today: calendar, actual releases, news, bid/ask, spreads. DXY, UST10Y and VIX are dated contracts that roll; a roll handled end to end has not been seen. |
| 4 | AI and MCP | NOT TESTED | No real model turn has been witnessed (no model key stored; acceptance point 1 of 5.282 open). By law no LLM is in the decision path. Timeouts, retries, malformed replies: unit tests only. |
| 5 | Trading logic | BLOCKED | Not in this repo (Pine sensor, v7, brain). No win rate or profitability is claimed. Platform law: n<20 is luck, about 100 to judge. |
| 6 | Security | PARTIAL | **PASS: SSH password login and root login are OFF on the Linux box** — 16 Dec 18:14 UTC, the running server answers `Permission denied (publickey)`, a fresh key login witnessed 18:16 UTC, no sign of a break-in in 7 days of logins (blocks file, section of 17:36 to 18:18 UTC). fail2ban, ufw and unattended upgrades active (H1). **PASS: kernel updates in force** — rebooted 16 Dec 18:55 UTC onto 6.8.0-155, SSH settings held (Q3). Port 8443 is his own brain service and the firewall's default denies it from outside (Q1). The repo is public. The v7 webhook secret is not rotated (deferred by decision while DEMO). `requirements.txt` has no pinned versions and no vulnerability scan has been run. PASS on record: `security_verify` 66 PASS, 0 FAIL on 5.226 (24 Nov), not re-run on 5.284. |
| 7 | Infrastructure | PARTIAL | PASS by file: every service has `restart: unless-stopped`. PASS by paste: log limit on app and sweeper (D13, 16 Dec). FAIL: on a straight line the disk is full in about 8 months unless keep rules are decided. Sweeper memory grows, cause not known. **PASS: a reboot** — 16 Dec 18:55 UTC: 13 of 13 containers, all 14 ports and every service of his came back by themselves, the database stopped cleanly and was ready 61 s after the call, candles arriving again (Q3; blocks file, last section). NOT TESTED: a database restart alone, a network cut, a worker crash, a reboot of the Windows box. |
| 8 | Monitoring, alerts | FAIL | Watchers exist and are shown on a page. Alerts found in code only for a failed backup and an offline bot. No alert when a watcher turns RED, no outside uptime monitor found. On 24 Nov no admin had Telegram connected (not re-read). |
| 9 | Backup, recovery | PARTIAL | PASS: nightly dump, verified by its table of contents (K pastes, 16 Dec). PASS once by hand: off-server copy, 1.3 GB, sha256 equal (16 Dec 11:58 UTC); its first scheduled night is NOT SEEN. **PASS: a real restore** — 16 Dec 17:19 UTC the nightly dump of 15 Dec restored on the box in 1,248 s without an error, in its own container; eight tables counted beside live (R3 paste, `docs/BLOCKS_2026-12-08_WINDOW_S.md`, last section). NOT TESTED: a recovery onto a new box and its total time; the app starting on a restored database; a backup of `.env`. RPO is up to 24 hours by design. |
| 10 | 12 months unattended | FAIL | Certificate: renewal timer present, current one ends 21 Feb 2027, a renewal not yet witnessed. Needs a human today: disk keep rules, contract rolls (about monthly for VIX, quarterly for DXY and UST10Y), demo-account and provider expiry (not monitored), dependency updates, the Windows box. |
| 11 | Load | NOT TESTED | No load test on record. One 504 incident (1 Dec) was fixed in 5.236/5.237. |
| 12 | Frontend | NOT TESTED | Route smoke tests pass in the suite. No browser, mobile or broken-link pass was run. |
| 13 | Legal | NOT TESTED | One legal page with a disclaimer is in the templates. Privacy policy, terms, cookies, data-retention and market-data licence (broker data shown to users) are not verified. Needs a qualified person. |
| 14 | Acceptance tests | PARTIAL | Full suite today 19:10 UTC: 3,132 run, 3,082 passed, 0 failed, 50 skipped. Known: one test fails when run in a 22-file subset (test order), passes alone and in the full suite. Not run: end-to-end browser, failure injection, restore, security scan, signal replay. |
| 15 | Final | NOT READY | See blockers. |

## Blockers before any approval

- **P0** None open as of 16 Dec 19:01 UTC. · (Closed 16 Dec 17:19 UTC: "a restore has never been proven" — it
  passed on the box.) · (Closed 16 Dec 18:14 UTC: SSH password and root login — both OFF, witnessed on the box.)
- **P1** No alert when a watcher turns RED; no outside monitor. · Disk full in about 8 months. · No migration or
  rollback procedure. · Dependencies not pinned. · Contract rolls need a hand. · Nov audit items still open on the
  platform (MD-03/RM-02, PF-03/04/05, PINE-01; REC-01 closed 16 Dec). · (Closed 16 Dec 19:00 UTC: the
  reboot wanted by kernel updates — done, everything came back. Port 8443 — his own brain, firewalled.)
- **P2** Sweeper memory growth unexplained. · 27 of 310 candle series differ from MT5 (known reasons). · No load
  test. · Legal pages not verified. · One order-dependent test.

## What the full audit still needs (each is work, none is done)

A recovery rehearsal onto a new box · a dependency scan · failure tests in a quiet hour (database restart,
network cut, worker crash; the reboot is done) · a load test with numbers · a browser pass of every page · a legal review ·
Shyam's item-by-item decisions on the open Nov audit items.

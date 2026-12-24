# ACCEPTANCE — 5.294, Telegram alert when a watcher turns RED (23 Dec 2026)

His order, 23 Dec: "APPROVED: Build Telegram RED-alert notifications … DEMO ONLY. No live trading changes." and
"i like auto engineering update problem … not only send massage and sleep."

**Verdict: BUILT AND TESTED HERE. ON THE BOX: RUNNING (his U6 paste, 23 Dec about 10:07 UTC: app and sweeper
5.294, 20 watchers, two alerts open, Traceback 0 and 0), AND IT HAS TOLD NOBODY: 0 of 1 admin has a verified
Telegram bot. A REAL TELEGRAM MESSAGE: NOT SEEN.** No real Telegram message was sent from this workshop
(it cannot reach Telegram). Every "delivery" below is the platform's own send function answering as Telegram
would. The real delivery is seen on the box with block U6 and one button; that part is his.

Full suite, 23 Dec 00:44 to 01:01 UTC: **3267 passed, 51 skipped, 0 failed** (5.293: 3193 passed, 50 skipped,
0 failed). +68 tests of the alert, +7 of the documents; one test is skipped in the first 90 minutes of a UTC day
(known). No existing test was changed, skipped or removed. Tests: `tests/test_watcher_alerts_5294.py`.

## His eight requirements

| # | He asked | What was built | Proven here by |
|---|---|---|---|
| 1 | RED → immediate Telegram | read in the same sweep (about a minute) that wrote the RED | `test_a_red_watcher_is_told_once_…`, `test_the_sweep_runs_the_real_alert_step_after_the_watchers` |
| 2 | watcher, component, reason, UTC + local time, still running, action | all six in every message, plus the incident id and the page | the same test; summer and winter time; `test_what_the_platform_cannot_see_is_said_as_not_known_…` |
| 3 | no repeats; again only on a material change or a reminder interval | one message per RED episode; reminder every 24 h (`BB_ALERT_REMIND_H`) until **Acknowledge**; a changed number in the reason is not a change | `test_the_same_red_over_many_passes_…`, `test_a_reminder_exactly_once_…`, `test_an_acknowledged_alert_gets_no_reminder_…` |
| 4 | recovery message | after TWO non-RED reads in a row (one flapping minute does not ring twice); RED → AMBER says "not healthy yet"; UNKNOWN is never a recovery | `test_recovery_is_told_on_the_second_green_read_not_the_first`, `test_unknown_is_not_a_recovery_…` |
| 5 | failure logged, bounded retries | 5 tries at most, 1-2-4-8 minutes apart, each failure in the log and on the page; no answer after the request left = ONE marked repeat only | `test_a_refused_send_is_retried_…`, `test_no_answer_after_the_request_left_…` |
| 6 | the alert system is itself watched | watcher `alert_delivery`: RED for no recipient, a failed message, a silent alert step, or the layer switched off; a daily "still alive" message at 06:00 UTC | section 5 of the test file (8 tests), section 7 (3 tests) |
| 7 | no restart, no signal change, no trade | the module imports the two senders and nothing that trades, restarts or reaches a box | `test_the_module_reports_and_notifies_and_imports_nothing_…` |
| 8 | watcher logic preserved | `engineering.py` gained one `CHECKS.update` block; every watcher says the same with the layer on, running and off | `test_the_watchers_say_the_same_…`, `test_engineering_py_gained_one_checks_update_block_and_nothing_else` |

"Not only send message and sleep": the episode is a row that is FOLLOWED — on `/admin/engineering` the panel
"RED alerts (Telegram)" shows who can be told, every open alert with its incident, how often it was reminded,
what happened to each message, an **Acknowledge** button and a **Send test message to my Telegram** button.

## His six acceptance tests

| His test | Here | On the box |
|---|---|---|
| Simulate a RED watcher and verify Telegram delivery | PASS (simulated answer) | NOT SEEN — the RED was found and its alert opened (alert 2, INC-0073), and nobody could be told: no recipient. He saves a bot on `/telegram`, then **Send test** |
| Verify duplicate suppression | PASS | NOT SEEN |
| Verify recovery notification | PASS | NOT SEEN (needs a RED that ends) |
| Simulate Telegram delivery failure | PASS (refusal, no connection, no answer) | not to be simulated on the box |
| Verify timestamps and incident details | PASS (UTC + CET in winter, CEST in summer; incident id and age) | NOT SEEN |
| Confirm existing monitoring remains operational | PASS (full suite; watchers identical on / off) | SEEN in the U6 paste: 20 watchers ran (16 GREEN, 1 AMBER, 2 RED, 1 UNKNOWN); the standing rows are unchanged |

Mutations (the code broken on purpose; a test must catch it): no dedupe 29 failed · UNKNOWN counted as recovery
2 · the self-alert's failures counted 1 · a timeout retried like a refusal 7 · no escaping 3 · recovery on the
first GREEN 5. Each restored.

## What he must do once, and what is known and NOT closed

1. **A Telegram bot saved and tested under his ADMIN account** (page `/telegram`, never in chat). On 24 Nov no
   admin had one; not read since. Without it nothing can be sent, and `alert_delivery` is RED and says so.
2. Expect after U6: one message "Already RED when alerts were switched on" for `mt5_outside_witness`; press
   **Acknowledge** on the page to stop its daily reminder. One "still alive" message a day at 06:00 UTC
   (`BB_ALERT_DAILY=false` switches it off; then silence means nothing).
3. NOT closed: if the whole box or the sweeper is dead, nothing inside it can send — the daily message not
   arriving is the only sign; a monitor outside the box is not built. An episode whose watcher went UNKNOWN stays
   open and silent (no close-by-hand button). A message that ended FAILED is told again only by the reminder.
4. The schema: two NEW tables (`watcher_alerts`, `alert_messages`), made at start. No ALTER.

## 5.295 — the server's own channel (added 2026-12-23 22:14 UTC)

His words, 23 Dec, under the panel that read NOBODY TOLD: "you can take telegram env and can read automatic".

| What | Here | On the box |
|---|---|---|
| No admin bot, a channel in the environment: a RED watcher, its reminder and its recovery reach that chat | PASS (simulated answer) | The RED message: SEEN on his Telegram, 23 Dec 23:18 UTC (his paste). Reminder, recovery: NOT SEEN |
| The two alerts already open are told once when the channel is found | PASS | SEEN for `mt5_outside_witness` ("RED since … nobody could be told then"). `alert_delivery` had turned GREEN first, so it was not told: as built |
| An admin's own bot comes first; the same alert never arrives twice | PASS | — |
| Half a pair, or inherit switched off: no channel, `alert_delivery` RED | PASS | — |
| A channel that refuses: 5 tries, FAILED, one e-mail to the admins | PASS (simulated) | NOT SEEN |
| The token and the chat id are printed nowhere (detail, log, error, page, state row) | PASS | U7 prints the source name only |
| Whether the box's `.env` holds a channel at all | cannot be known here | SEEN — D2, 23 Dec 22:37 UTC: Stock Hunter's pair SET in app and sweeper; the alert's own pair EMPTY |

New tests: `tests/test_alert_channel_5295.py`, 23. Mutations, each caught: the channel added beside an admin's
bot (2 fail) · half a pair completed from the other pair (2) · the inherit switch ignored (2) · the notice written
to account 0 (1) · the source carrying the chat id (5) · no e-mail for a failed channel message (1).
Full suite on 5.295, one process, 23 Dec 22:15:55 → 22:27:45 UTC: **3291 passed, 50 skipped (TA-Lib), 0 failed**,
704 s (5.294: 3267 passed, 51 skipped; 23 new tests, and the test that is skipped by the hour ran this time).
During the run the proxy refused 11 connections to `api.telegram.org`: the EXISTING tests of OPEN TODAY 2.47.
Every test of the new file that sends has the recorder in Telegram's place; the spy run of 5.294 was NOT repeated.
Blocks D2 and U7 were tried on a stand-in only (fake `docker` and `git`, SQLite): NOT on Postgres, no real
restart, no real Telegram.

## 5.296 — the outlook (added 2026-12-23 23:39 UTC)

His words, 23 Dec, choosing among three kinds of "automatic solve": "Automatic, no risk because again i see then
check then ask you that too much".

| What | Here | On the box |
|---|---|---|
| A RED `mt5_outside_witness` says MAY CLEAR BY ITSELF / NEEDS A PERSON / NOT KNOWN from the stored reports | PASS | NOT SEEN — U8 |
| A watcher with no diagnoser gets no outlook line | PASS | — |
| New evidence is told once, in place of the reminder; the same counts are not told again | PASS | NOT SEEN |
| An acknowledged alert is told only when it now needs a person | PASS | NOT SEEN |
| An outlook changes no verdict, no alert state, no report row | PASS | — |

New tests: `tests/test_alert_outlook_5296.py`, 25. Mutations, each caught (13): missing bars ignored · two falls
enough · a rising count not noticed · the same evidence told every sweep (two forms) · acknowledged alerts told
every report (two forms) · the update not resetting the reminder · a non-admin key's reports read · the outlook
acknowledging the alert · a failing diagnoser raising · every new report number being news · a change of outlook
alone not being news.
Full suite on 5.296, one process, 23 Dec 23:40:34 → 23:51:43 UTC: **3316 passed, 50 skipped (TA-Lib), 0 failed**,
662 s (5.295: 3291 passed; 25 new tests). During the run the proxy refused 11 connections to `api.telegram.org`
and 2 to `api.brevo.com`: the EXISTING tests of OPEN TODAY 2.47; the new file's tests all have the recorder in
Telegram's place. Block U8 was tried on a stand-in only: NOT on Postgres, no real restart, no real Telegram.


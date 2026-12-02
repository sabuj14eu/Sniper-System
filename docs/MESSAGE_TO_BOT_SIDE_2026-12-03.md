# NOTE TO THE BOT WINDOW — 3 Dec 2026 — execution-chain findings from the platform window's five checks

From the platform window, at Shyam's word. **Read by code only; NOTHING below was witnessed on the box, and the
platform window changed nothing on the bot side.** Each line is a finding to measure on your own journal and
tickets first (Evidence Law), then fix on Shyam's item-by-item yes. "NEW" = not in the 2026-11 audit register
(`sabuj14eu/brother-developer`, `docs/audit_2026-11/`). Source: `Sniper-System/docs/FIVE_CHECKS_2026-12-02.md` §5.

**Do first — a secret may be on disk (Iron Rule 8):**
- **N9 NEW — the v7 bridge logs the request body, shared secret included, BEFORE the secret check.** Measure:
  count log lines carrying the secret's field name (print the count only, never a line). If above 0: stop logging
  the body before the check, rotate the secret, and decide with Shyam what happens to the old log files.

**HIGH — the chain from "approved" to "ticket" has no alarm:**
- **N3 NEW — the guard does not measure placement.** v18's compares approvals with CLOSES in 24 h, so one old
  position closing keeps it green; v7's is the age of a file and is never red. The watchdog alerts on `/health`
  only. Nothing says "approved, but no ticket". Measure: approvals in the last 14 days with no ticket within N
  minutes, per account, from the journal joined to the executor's own ticket log.
- **N2 NEW — the brain reports success whatever the executor answered.** The executor answers HTTP 200 for
  rejected / skipped / dry-run, and Telegram says "COUNCIL APPROVED" unconditionally. Measure: dispatches whose
  executor reply body is not a placement, against what was announced.
- **N1 NEW — an accepted v18 signal can leave no journal row** (a routing exception before the write; a restart
  drops the in-flight task) after TradingView was already told `accepted`. Measure: listener `accepted` lines
  against journal rows by signal_id, 14 days.

**Known, with a new detail:**
- **N4 — journal outcomes are behind** (25 Nov: 36 of 122 PB closes filled; 45 executor closes match no journal
  row). New: the back-fill joins on `ticket_id` only, so a close whose ticket never reached the journal can never
  be filled.

**NEW, lower:**
- N5 — v7 treats a partial fill as rejected and frees the signal id (a second order for the same signal is then
  possible).
- N6 — v7 closes found at startup skip the daily loss guard; an unreadable history journals a real loss as 0.
- N7 — v18 pending orders lose their signal link.
- N8 — a position closed in several deals records only the last deal.

**Already in the audit register, unchanged:** V18-03, V18-09, V7-03 / DB-15 (v7 trades never attributed), V7-04,
V18-04. **No test covers:** partial fills, a dispatcher timeout followed by a live fill, the success wording on a
refusal, either guard.

**From the Pine / port check (yours to weigh, nothing to change in Pine without the alert ceremony):**
- PULLBACK can arm and fire on the SAME bar (the 24-bar low includes the current bar): about 16 of 44 fires on
  SYNTHETIC series. Whether the n=640 backtest counted such fires is NOT KNOWN. Suspicion grade.
- `lastChoch` never expires in the v1 veto, while the payload's `choch` field uses a 10-bar window.
- The Terminal's port of v18 is UNVERIFIED against real TradingView fires; about 100 matched fires are needed.

**What the platform side will do, on Shyam's yes only:** an Engineering check "approved without ticket" built
from the mirror it already receives. It observes; it sends nothing to any executor.

**Shyam's standing word (2 Dec):** never block a bad asset; keep recording it so it can be analysed.

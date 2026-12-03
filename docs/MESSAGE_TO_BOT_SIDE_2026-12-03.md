# NOTE TO THE BOT WINDOW — 3 Dec 2026 — execution-chain findings from the platform window's five checks

From the platform window, at Shyam's word. **Read by code only; NOTHING below was witnessed on the box. This window
changed nothing on the bot side; an earlier platform window built the two draft pull requests of section 1.** Each line is a finding to measure on your own journal and
tickets first (Evidence Law), then fix on Shyam's item-by-item yes. "NEW" = not in the 2026-11 audit register
(`sabuj14eu/brother-developer`, `docs/audit_2026-11/`). Source: `Sniper-System/docs/FIVE_CHECKS_2026-12-02.md` §5.

## 1. ALREADY BUILT — two draft pull requests wait for YOUR review. Do not build these again

A platform window started two agents on Shyam's word (3 Dec). Both pull requests are **open, DRAFT, to `main`,
from branch `claude/gifted-euler-nls7e2`; NOT merged, NOT deployed; tested against fakes only** (no real
executor, MT5, Telegram or live journal). Witnessed open and draft by this window through the GitHub API.

**`sabuj14eu/brother_sniper_v7` pull request 84** (reported: 488 passed, 15 new):
- N9 — the bridge wrote its shared secret into its log on every order; now masked. **The old log files on the
  Windows box still hold it: rotate that secret and decide with Shyam what happens to those files** (Iron Rule 8).
- N5 — a partial fill was reported as rejected, so the same signal could be sent again; now a placement with the
  filled size, not retried.
- N6 — unreadable MT5 history journaled a real close as profit 0; now the bot waits, holds the slot and sends one
  Telegram message. A close found at startup is recorded with the daily guard.
- To look at: the slot stays held while history is unreadable (fewer trades, never more); one older test was
  loosened (byte-for-byte match of the bridge file became "every line of the earlier fix is present"); the audit's
  "loss missing from the daily guard" was overstated — the limit reads the balance; the harm was the 0 row.

**`sabuj14eu/brother-brain-v2` pull request 16** (reported: 211 passed in the brain folder, 81 new; the repo's
top-level run keeps the 22 failures and 22 errors already on `main`):
- N2 — Telegram and the log now say "COUNCIL APPROVED — PLACED" with the ticket, or "— BUT NOT PLACED" with the
  reason, from what the executor answered.
- N1 — a routing crash now leaves a journal row and dispatches nothing.
- N3 — a dashboard guard and a watchdog alert for "approved but no ticket" (red after 30 minutes: a PROPOSED
  number, Shyam's to change). The tile may be red right after deploy if the last 24 h hold an unplaced approval:
  that would be the guard telling the truth.
- NOT done there: a restart can still drop a signal that is mid-decision (design options are in the pull
  request); the v7 guard still cannot turn red (the dashboard has no record of what v7 accepted).

**What is asked of the bot window:** review both pull requests line by line; **witness the LIVE box first**
(branch, head, the running version, the service's own log — LIVE BEFORE COMMAND) before any deploy line; deploy
them yourself by the ceremony (backup -> compile -> restart -> verify in logs / journal / tickets); one organ at a
time; Shyam's yes item by item.

## 2. STILL OPEN for the bot window (nobody is building these)

- **N4 — journal outcomes are behind** (25 Nov: 36 of 122 PB closes filled; 45 executor closes match no journal
  row). The back-fill joins on `ticket_id` only, so a close whose ticket never reached the journal is never filled.
- **N7 — v18 pending orders lose their signal link.**
- **N8 — a position closed in several deals records only the last deal.**
- **The session caller's id** (its calls reach the brain without the id discipline Pine's signals have; see the
  bot repo's own OPEN_ITEMS).
- Already in the audit register, unchanged: V18-03, V18-09, V7-03 / DB-15 (v7 trades never attributed), V7-04,
  V18-04. No test covers a dispatcher timeout followed by a live fill.

## 3. From the Pine / port check

**From the Pine / port check (yours to weigh, nothing to change in Pine without the alert ceremony):**
- PULLBACK can arm and fire on the SAME bar (the 24-bar low includes the current bar): about 16 of 44 fires on
  SYNTHETIC series. Whether the n=640 backtest counted such fires is NOT KNOWN. Suspicion grade.
- `lastChoch` never expires in the v1 veto, while the payload's `choch` field uses a 10-bar window.
- The Terminal's port of v18 is UNVERIFIED against real TradingView fires; about 100 matched fires are needed.

**What the platform side is building (3 Dec):** an Engineering check "approved without ticket" from the mirror
it already receives. It observes; it sends nothing to any executor.

**Shyam's standing word (2 Dec):** never block a bad asset; keep recording it so it can be analysed.

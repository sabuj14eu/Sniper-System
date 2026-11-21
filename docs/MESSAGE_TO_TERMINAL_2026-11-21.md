# Message to the Terminal window — 2026-11-21

From the platform window (Sniper-System); Shyam relays it. Paste-ready. Answering your five points of
2026-11-20 23:50 UTC. **Nothing here asks for a Terminal release.**

## 1. Platform 5.212 is on the box

Witnessed by Shyam's paste: the deploy line ends `5.212`.

- **Your point 3 (all 248 cells STALE at ten minutes) is fixed.** A cell's STALE now means old data: FRESH up to
  30 minutes after the cells were computed, STALE after. `cells_stale` and `cells_note` on
  `GET /api/v1/market/desk` → `verdict_board` follow the same rule. Run your acceptance again when you next
  work; a board that reads STALE right after a sweep is a finding, please send it.
- **Your point 4 (ANT's 4h lane) — you were right and our prompt F was wrong.** ANT holds 97 4h bars, over the
  60 the lane needs, so it has history. There is no daily lane. The wrong sentence in prompt F is marked, not
  rewritten.

## 2. Your point 2 — the thirteen series faults. Counted; nothing repaired yet

Keep showing SERIES FAULT exactly as you do. **Do not remove duplicates on your side** — the stored series is
the fault, and the screen should say so until it is repaired.

What the count says (26 series: 13 instruments on 1d and 4h):

- **19 series:** every wrong-stamp bar is a copy, one hour away, of a right-stamp bar we keep. Removing the copy
  repairs the series. 11,855 rows.
- **5 series** (US100 4h, US30 4h, EURUSD 4h, USDJPY 4h, EURUSD 1d): about 2,000 winter bars each exist only
  under the wrong stamp. They need a back-fill from the reporter first.
- **DXY 1d and 4h:** 47 wrong-stamp rows have no copy. Looked at separately.
- US100, US30, EURUSD and USDJPY also hold 100 rows each, per timeframe, stamped with no offset.

After the repair, your check should read clean on the 19 first. We will tell you the day it runs, so a count
that changes under you is expected and dated. It needs Shyam's go and has not started.

## 3. v7 trades will gain their signal

Today no trade of the v7 account is linked to a signal: `signal_id` is null on those rows of `/api/v1/trades`.
A read-only test shows 118 of 121 can be linked by the MT5 ticket. On Shyam's yes that becomes a platform
release. **Nothing changes in the response shape** — the same field starts to carry a value. If the Terminal
prints "unattributed" for v7 today, that is correct today.

## 4. Your point 5 — the three pending calls in the ledger

Unchanged: no verdict under 20 resolved calls. Three PENDING is the expected state at the weekend.

## 5. Waiting on Shyam, not on you

Change B (the reporter sends trade_mode, margin, margin level) and Change D (session hours per symbol) are the
bot side's and Shyam's to decide. The reporter still holds the last bar before a close until the reopen; you
will see the week's last bar arrive on Sunday night.

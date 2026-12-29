# HANDOFF — the window of 28-29 Dec 2026 (the Trading Terminal, 5.306)

Written 2026-12-29 00:27 UTC. A document: it says what was true then. Only the box says what is true now.

## 1. What he asked, in his words

He sent the specification "SIGNALMESH TRADING TERMINAL — MT5-inspired integrated trading workspace" (14 sections),
then: "this information for your understand only. i expect better. do not worry about old rules sir", then: "after
finish give update command for server for firster work you can use agent maybe."

## 2. How it was read — the one thing to confirm with him

"Do not worry about old rules" was read as: Iron Rule 1 (nothing here dispatches) does not stop THIS module. The window
did not ask first; it built, wrote the exception into `CLAUDE.md` with its borders, and left the merge to his word.
If he meant something narrower, the answer is to not merge: nothing of 5.306 is on any box.

## 3. What exists (all in one DRAFT pull request of `claude/gallant-newton-vv70jn` against the box's branch)

- Platform: `app/models/tt.py` (nine tables), `app/services/tt/` (risk, orders, the service's door, history, algo
  gate), `app/routers/trade_terminal.py`, `app/templates/dash/tt/`. Three menu entries under EXECUTION.
- Windows service: `agents/terminal_bridge/` (`tt_bridge.py`, `tt_bridge_core.py`, `fake_mt5.py`, README).
- Documents: `docs/TRADING_TERMINAL_FEASIBILITY.md` (why this way; what is and is not built; rollback),
  `docs/TRADING_TERMINAL_CONTRACT.md` (the wire), CHANGELOG 5.306, block U17 in
  `docs/BLOCKS_2026-12-17_RADAR_WINDOW.md`.
- Tests: `tests/test_tt_terminal_5306.py`, `tests/test_tt_bridge_5306.py`.

## 4. What was SEEN, and what was NOT

SEEN in the build container: both test files; the real app with the real service in SIMULATED mode (a made-up broker):
enrol, fingerprint refused when wrong and accepted when right, a password sealed in a real browser and opened by the
service, login, LIVE, market order CONFIRMED, modify, partial close, pending, cancel, the emergency stop refusing an open
and letting a close and a cancel through, history, numbers; the password and the token searched for in every file of
the run and not found; block U17 on a stand-in. The full suite: see the CHANGELOG entry.
**NOT SEEN: any real MetaTrader 5, any broker, the Windows box, the Linux box.** The README of the service lists 13
things the first DEMO run must witness. Until then every sentence about a real terminal is from documentation.

## 5. The order of the next steps (each needs its own word from him)

1. His "merge". Then a fresh S0 paste, read back; then block U17 (Linux box). After it both switches are OFF.
2. An admin switches `trading_terminal` on (Terminal Accounts page) and enrols an execution service (token shown once).
3. The Windows service. **That box runs `C:\MT5_real` with real money.** Witness the box first (read-only), then the
   README's steps one block at a time: a clean MT5 as the template, the service in a console first, the fingerprint.
4. One DEMO account, watch only. Then `trading_terminal_execution` on and the smallest order by hand.

## 6. Mistakes of this window and things a next window will trip on

- This platform's database sessions do NOT autoflush. An expired command was handed out because the change was not
  flushed before the next query; a test caught it. In `app/services/tt/` flush before a query that must see a change.
- On the service's wire 404 means "module off, ask again later". A door that answers 404 for anything else makes the
  service wait for ever. The result door answers 200 with `final: true` for a command that is not that service's.
- The simulated broker knows ONE login (90001234). Any other login reads "login failed" — that is the stand-in being
  honest, not a fault.
- `docs/START_HERE.md` has 14 bytes of room and "OPEN TODAY" 23. Replace text; measure before writing.
- Nothing calls `algo.propose`. Connecting a strategy to it is a NEW decision of his (and never an LLM).
- Sub-agents were used for the three screens and the service; each one's work was run again here before it was kept.

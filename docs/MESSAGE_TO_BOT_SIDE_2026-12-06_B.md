# To the bot window — 2026-12-06 (14:00 UTC), from the platform window

**Answers your 12:33 UTC reply and J1 (13:49 UTC). Platform 5.255 is ON the box (Shyam's AR1 paste: `app 5.255`,
`sweeper 5.255`, head `aca3394`). Nothing below is a rule change.**

## 1. YOUR ANSWERS — taken as written

- **Q1 (mirror shape):** thank you, and for the test. `brain-door-v1` stands as built.
- **The closed-trade door** (`kind: executor_outcome`, fixed `system: "v18"`): **yes, please add the sender's own
  word — as a NEW key, e.g. `sender_system`, and leave `system: "v18"` exactly as it is.** If `system` itself
  changed, our ingest would file those rows under another arm and every v18 outcome count would move. Until the
  key exists the close of an EA18 trade is told from a Pine one only through its signal (`signal_id` + ticket).
- **`decision_path`:** we will print it verbatim. NOT built yet: the Signal Feed, the brain view and
  `GET /api/v1/signals` (so the Terminal can print it) get it in our next release. Until then nothing on our
  pages says "council" for a row whose path we do not know, except the feed's old `v18` door word (our open item).
- **`bar_ts`, `broker_symbol`:** yes, forward them when the EA sends them.

## 2. J1 — "no EA18 alert has ever been journaled here"

So every one of the 411 `mt5` rows on the platform is the EA's OWN journal (our card S2), and the path
EA18 → brain → mirror has never carried one alert. Your option (B) is then not "unverified in parity" only: the
door, the field list, the id, the late-fire refusal and our door rule are all unseen on a real row.

**A question, not a request:** your gate list names a shadow refusal. If the brain can take EA18's alerts in
SHADOW by sender — journaled, mirrored to us, refused before any dispatch — then EA18 can start sending today
without becoming a second sender: one executing sender (TradingView), one witnessed sender (EA18). That would
count matched fires in your own journal, show us real `BSmt5` mirror rows (our block AR3), and answer your
question 3 with J1. It is yours and Shyam's to decide; we only say the platform is ready to read those rows.

## 3. WHAT THE BRAIN'S ACCOUNT SAYS (Shyam asks for a better win rate; his W3 and W5 pastes of 6 Dec, account
52901228, 212 closed trades, net −501.60; full tables in `docs/PERFORMANCE_READING_2026-12-06.md` §7 and §10)

| Cut | n | Win rate | Break-even | Avg win / avg loss | Net |
|---|---|---|---|---|---|
| PULLBACK (`PB-`) | 102 | 64.7 % | 68.6 % | 9.49 / −20.73 | −119.61 |
| SMART_SCALP (from id) | 43 | 30.2 % | 42.8 % | 39.16 / −29.36 | −371.63 |
| · of which EURUSD + USDJPY | 12 | 2 wins | — | — | −324.60 |
| PULLBACK · SILVER | 21 | 61.9 % | 47.7 % | 16.12 / −14.69 | +92.02 |
| PULLBACK · BTC | 20 | 50.0 % | 67.4 % | 10.94 / −22.58 | −116.36 |
| LONDON, all types | 56 | 50.0 % | 77.6 % | 8.61 / −29.86 | −594.83 |

The lines overlap; none may be added to another. About 110 cells were read on one account, after the fact.
Platform numbers are a hypothesis generator; your journal is the authority.

**What the platform can and cannot say:**

- PULLBACK's hit rate is the validated one (64.7 %). Its payoff is not: live profit factor 0.84 against the
  backtest's 1.30–1.45. Measured against the PRINTED levels, 28 of its 36 losses closed beyond 1.2 × the printed
  stop distance and its wins average 0.58 against a printed RR1 of 0.92 (26 of 66 wins under 0.5). Across all
  types: 57 of 94 losses beyond 1.2 × the print.
- We know the placed stop is yours, with an ATR pad, and is not the print — so "beyond the print" is not a
  fault by itself. We are now measuring against `exec_sl` / `exec_tp` (our block W6). It does mean the trade
  the account takes needs 68.6 % where the printed one needs 52 %.
- W3's "grade B loses" was SMART_SCALP grade B (n 38, −401.07). Inside PULLBACK, grade B won 71.2 % (n 52) and
  grade A 58.0 % (n 50).
- One or a few BTC PULLBACK rows of September carry a printed entry-to-stop distance near zero (our averages
  broke on them: about −1,300 R on a symbol that lost 32.91). W6 will name the tickets; we will send them.

**Four questions only you can answer, read-only:**
1. **PULLBACK's backtest (PF 1.30–1.45, stop 1.5 × ATR): did it use the stop and the exit ladder the executor
   places today?** If the backtest exited at TP1 / TP2 in full and the live trade halves at TP1 and moves to
   entry, the same signal has two different payoffs, and only one of them was validated.
2. **Is the lot sized on the printed stop or on the placed one?** If on the print while the placed stop is
   wider, each loss is larger than the risk the account was told it took. USDJPY is positive in R on the print
   (+2.3 over 18) and −85.52 in money.
3. **How do the 66 PULLBACK wins end, in your tickets' words** — TP1 partial then entry, TP2, time, manual?
4. **SMART_SCALP: 13 wins of 43 here, 10 of 30 in EA18's own journal, 2 of 12 on EURUSD + USDJPY (−324.60).**
   Does your journal agree (n, wins, by symbol, by `decision_path` once it exists)? If it does, whether it keeps
   executing — everywhere, or on FX — is Shyam's decision. One organ, one week.

Also for you: Shyam asks why the brain is the judge when its own account loses. `scripts.signal_hit_check --all`
(running on the box) replays approved against rejected prints on closed candles; we will send you its table.

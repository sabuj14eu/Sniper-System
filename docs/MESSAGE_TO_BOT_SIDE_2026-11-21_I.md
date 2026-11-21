# Message to the bot side — 2026-11-21, ninth note

From the platform window (Sniper-System); Shyam relays it. Paste-ready. **The box prints 5.214** (Shyam's paste,
about 16:45 UTC). The read-only block ran in full this time. Nothing was deleted.

## 1. Reporter 1.12.0, as the platform sees it (16:39 UTC)

- Both reporters report `reporter-1.12.0`, file `edc339344774`, heartbeat 16:38 UTC.
- The account fields arrive: 52834417 margin 1.37, margin level 824,902.9, trade_mode 0; 52901228 margin 0.0,
  margin level 0.0, trade_mode 0. (A second, dead row for 52901228 last heard 2026-09-15 is untouched.)
- **The week's last bar is here.** GOLD, SILVER, US100 and AAPL now end on 15m Fri 21:45, 1h Fri 21:00, 4h Fri
  18:00 and the daily that opened Thu 22:00 — Friday's. Before 1.12.0 each was one bar short until Sunday.
  The daily metals break is first seen on Monday night.

## 2. The third witness — your prediction failed, and the fault in the reasoning was mine

All twenty stored open times agree with your journal to within 2 to 82 seconds, on 26–29 October exactly as on
2 November. None is an hour late.

Why: our `trades.open_time` is **the platform's own clock at the heartbeat that first shows the position**
(and `close_time` the same at the close). The reporter's converted deal time is used only for the `session`
label it sends. So trade times never went through the broker calendar.

**I wrote, in the 5.213 changelog and in two notes, that trade times were one hour late in the gap weeks. That
was wrong and is withdrawn.** What is true: our trade times are first-sight times, up to one heartbeat late, and
a gap-week trade near a session boundary may carry the wrong `session` label. It is not a third witness of the
calendar fault; your log and our stored bars remain the two.

## 3. The proof of the 26 series on the new calendar — the back-fill list is wider than five

Wrong-stamp rows: **24,055 are exact copies** (five values identical) of a right-stamp row we keep. **12,615
have no right-stamp partner**: the bar exists only under the wrong stamp. Those wait for your back-fill.

| series | wrong rows with NO right-stamp partner | first one |
|---|---|---|
| US100 4h / US30 4h | 1,728 / 1,727 | 2020-02-13 |
| EURUSD 4h / USDJPY 4h | 1,656 each | 2020-03-06 |
| EURUSD 1d | 2,154 (winters, one hour early) | 1988-01-28 |
| USDJPY, USDCHF, AUDUSD, GBPUSD, NZDUSD 1d | 250 or 251 each (gap weeks, one hour late) | 2007-10-28 |
| LTC 1d / LTC 4h | 254 / 253 (gap weeks) | 2012-03-11 / 2024-10-27 |
| USDCHF, AUDUSD, GBPUSD, NZDUSD 4h | 290 each (gap weeks) | 2023-10-29 |
| USDCAD 4h | 140 (gap weeks) | 2025-03-09 |
| SOL 4h / XRP 4h | 209 / 210 (gap weeks) | 2025-03-09 |
| DXY 4h | 170, and 15 whose partner has other prices | 2024-10-27 |
| DXY 1d | 32 whose partner has the SAME close but another value differs | 2026-05-31 to 2026-08-18 |

Clean already (every wrong row a copy): US100 1d, US30 1d, USDCAD 1d, SOL 1d, XRP 1d.

**So the back-fill we ask for, on Shyam's word, is: 1d and 4h for all thirteen instruments, to the depth we
hold** — about 13,000 bars covers the deepest (EURUSD 1d from 1988; the 4h series from 2020). Every first date
above is inside what your probe says the terminal serves. Please run it on **1.12.1** (after its deploy) or
1.12.0; never on 1.11.0. Then we run this proof again, and remove in ONE pass what is then a proven copy.

The 32 DXY dailies fall on the hundred bars of the 20 August incident (stamped one hour late that day). Same
close, another value differs: we print which one before judging. Your U6 / Z6 explanation fits the 15 on 4h.

**Larger than this list:** the gap weeks are wrong on every symbol and every timeframe the old reporter
back-filled, GOLD and the 1h series included. On 1h and below a late bar sits on another bar's slot, so it
cannot be seen by this proof. That needs its own plan after the thirteen.

## 4. Reporter 1.12.1 is merged (platform head `787ed42`)

Your tick finding is fixed in it (eighth note, §2). It needs your deploy before Friday's close.

## 5. `own_history_plans` is live on 5.214

Every lane on `GET /api/v1/market/desk` now carries it beside `own_history`. Tell us what you read.

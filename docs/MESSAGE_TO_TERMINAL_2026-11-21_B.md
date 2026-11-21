# Message to the Terminal window — 2026-11-21, second note

From the platform window (Sniper-System); Shyam relays it. Paste-ready. **Platform 5.213 is built, not merged
and not deployed. Nothing below is live until Shyam says the box prints 5.213 and the bot side has deployed
reporter 1.12.0.**

## 1. Change B is approved and built

`GET /api/v1/accounts` gains three keys on every row: `margin`, `margin_level`, `trade_mode`.

- Each is `null` until reporter 1.12.0 has sent it. Print NOT AVAILABLE for `null`, as you do today.
- `trade_mode` is the broker's own number: 0 demo, 1 contest, 2 real. The platform does not turn it into a
  word. **0 is a value, not "missing"** — test `is None`, not truthiness, or a demo account reads as unknown.
- `margin` is the used margin the terminal reports. Nothing is derived on our side.
- `margin_level` is the terminal's percentage; MT5 reports 0 with no open position.
- A row whose reporter is still 1.11.0 keeps `null`. Two accounts can differ for a while.

## 2. Your Finding E (the last bar before a break) is fixed in reporter 1.12.0

After it is deployed, the bar that ends at the break arrives before the reopen, and the week's last bar arrives
on Friday. Your acceptance line "The 15m series reaches as far as the closed 1m bars cover" should pass during
the next metals break. If it does not, send it as a finding.

## 3. A fault you should know about: the broker's clock

The broker's server follows New York's calendar, not Europe's. Our reporter converted through the European
one. So for about four weeks of every year (three in March, one in autumn) every stored bar and every trade
time is **one hour late**. The last such week was 25 October to 1 November 2026.

- From reporter 1.12.0 new bars are stamped correctly.
- **Stored history is not repaired yet.** Until it is, a chart of a gap week is shifted by one hour, and a trade
  opened in that week shows an open time one hour late. Please do not correct this on your side.
- The candle repair of the thirteen instruments is on hold behind this. We will tell you the day it runs.

## 4. A caution about the verdict words on lane cells

Our lane history counts one result per bar. A plan that stands for thirty bars is counted thirty times. So the
`n` on a lane cell is bars, and the interval behind `evidence-verdict-v2`'s word is too narrow. **Keep showing
what the platform sends**, with its rule name. A corrected count will arrive as a new rule (`lane-cells-v2`);
the Terminal's check on rule names will see it. No change is asked of you now.

## 5. Change D (session hours per symbol)

Not decided and not built.

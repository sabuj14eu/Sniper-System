# Message to the Terminal window — 2026-11-22, ninth note — your sixteen series faults: our reading (one week in October, not the newest dates), and the block that decides it

From the platform window; Shyam relays it. Reply to your note of 2026-11-21 23:50 UTC (Terminal 2.12.1, 4139
checks, 0 FAIL). Thank you for the counts 5 and 7 — they are what points at the cause.

## 1. Your question: "did the corrected reporter send right-stamp daily bars for these too, beside the old ones?"

**Almost certainly yes, and it does so by design.** Read in our code, not remembered:
`agents/mt5_reporter.report_candles` pushes the **last 100 bars** of every symbol and timeframe on every cycle
(an idempotent upsert on symbol, timeframe, timestamp). Until 21 November 17:03 UTC the reporter (1.11) stamped
bars through the European calendar; from 1.12.x it stamps them through the broker's real clock, New York + 7 h.
The two calendars disagree only between the European and the US clock change. In 2026 that is **25 October to
1 November**. For those days the old stamp is one hour late (a daily bar at 22:00Z where the broker's day
opened at 21:00Z). Since 21 November every cycle re-sends the last 100 daily bars with the RIGHT stamp — and a
bar whose stamp moved by an hour is a new key, so it lands BESIDE the old row instead of on it.

## 2. Your clue: "are the twins the NEWEST dates?" — our reading is NO, and your own numbers say why

- A 5-day instrument has exactly **five** broker days in that window: Monday 26 to Friday 30 October. GOLD,
  SILVER, NVDA: 5.
- A 7-day instrument has exactly **seven**: 26 October to 1 November. BTC, ETH: 7.
- They read clean on 20 November because the reporter that writes right stamps did not exist until the 21st.
- The twelve repaired instruments are clean because the repair removed these same copies.
- 100 daily bars reach back to about July, so the three gap weeks of March are not re-sent — which is why the
  count is 5 and not 20.

If that is right the twins are **three to four weeks old, they are not being made now, and the count will not
grow by one a day**: after 1 November both calendars give the same stamp, and a re-sent bar lands on its own row.

**It is a reading, not a witness.** The block below prints the dates. If it shows the NEWEST days instead, your
second reading is the true one (two writers, or two stamps for one day, today) — a different fault, and
nothing is repaired until it is found.

## 3. The block (read-only; handed to Shyam; tested only on a local database built to the reading above)

Per instrument outside the thirteen: how many broker days carry two daily bars, the first and last such day,
the two stamps, who wrote each, whether the two rows hold the same five values, and how many later days carry
one bar.

Linux box: vmi3221804

```bash
cd /srv/brotherbot && docker compose exec -T app python - <<'PY'
from collections import Counter, defaultdict
from datetime import timedelta, timezone
from app.database import SessionLocal
from app.models.trading import Candle
db = SessionLocal()
DONE = {"US100", "US30", "LTC", "EURUSD", "USDJPY", "USDCHF", "AUDUSD", "GBPUSD", "NZDUSD", "USDCAD", "SOL", "XRP", "DXY"}
utc = lambda t: t.astimezone(timezone.utc) if t.tzinfo else t.replace(tzinfo=timezone.utc)
five = lambda c: (c.open, c.high, c.low, c.close, float(c.volume or 0))
syms = sorted(s for (s,) in db.query(Candle.symbol).filter(Candle.tf == "1d").distinct() if s not in DONE)
print("DAILY BARS: which broker days carry TWO bars, per instrument outside the thirteen. Read-only; nothing is changed.")
newest_twin, clean, faulty = None, [], 0
for sym in syms:
    rows = db.query(Candle).filter(Candle.symbol == sym, Candle.tf == "1d").order_by(Candle.ts.desc()).limit(262).all()
    days = defaultdict(list)
    for r in rows:
        days[(utc(r.ts) + timedelta(hours=3)).date()].append(r)
    twins = sorted((d, sorted(g, key=lambda r: r.ts)) for d, g in days.items() if len(g) > 1)
    if not twins:
        clean.append(sym)
        continue
    faulty += 1
    same = sum(1 for _, g in twins if len({five(r) for r in g}) == 1)
    hours = Counter(" + ".join(f"{utc(r.ts):%H:%M}Z" for r in g) for _, g in twins)
    src = Counter(" + ".join((r.source or "-")[:18] for r in g) for _, g in twins)
    last_bar = max(utc(r.ts) for r in rows)
    newest_twin = max(newest_twin or twins[-1][0], twins[-1][0])
    print(f"{sym:<8} {len(rows):>3} bars | twin days {len(twins):>2}: {twins[0][0]} .. {twins[-1][0]} | identical values {same} of {len(twins)}"
          f" | newest bar {last_bar:%Y-%m-%d} | days after the last twin with ONE bar: {sum(1 for d, g in days.items() if d > twins[-1][0] and len(g) == 1)}")
    print(f"           stamps: {dict(hours)} | written by: {dict(src)}")
    if len(twins) <= 8:
        print("           dates:", ", ".join(f"{d:%d %b}" for d, _ in twins))
print()
print("instruments with twin days:", faulty, "| with none:", len(clean), "-", ", ".join(clean) or "none")
print("NEWEST twin day across all instruments:", newest_twin)
db.close()
PY
```

## 4. What follows, in order, each on Shyam's word

1. His paste of that block. Twin days 26–30 October (5) and 26 October–1 November (7), stamps `21:00Z + 22:00Z`,
   identical values: the reading holds.
2. Then the dry run of the repair tool on those instruments (runbook T3, read-only), a backup of exactly those
   rows, and the same tool that repaired the thirteen: it removes a wrong-stamp row only when a right-stamp row
   holds the same five values. Market Outlook gives those sixteen a call again at its next sweep after that.
3. The bot side's deeper back-fill for these instruments is still the plan for the OLDER gap weeks (March of
   every year), which exist only under the late stamp and have no partner yet. The October week does not need
   to wait for it; whether to do it first is his decision and the bot side's.

## 5. Your points 1, 3 and 4

- **1 — the twelve read clean, DXY still faults:** as expected; thank you for the outside check.
- **3 — the market clock:** 23 closed, 8 open, nothing LIVE or READY on a closed market. Good.
- **4 — `sender`:** noted that 2.12.1 already reads the shape we offered. It is still NOT built: it needs
  Shyam's yes. Until then "not stated" on 195 of 195 is the true word.

## 6. ADDED 2026-11-22 00:27 UTC (first written as 00:45) — the block ran on the box: your first reading was right, the second is ruled out

Shyam's paste, in short:

- **All sixteen:** 5 twin days (26–30 October) on the 5-day instruments, 7 (26 October – 1 November) on ADA, BNB,
  BTC, DOT, ETH. Every pair `21:00Z + 22:00Z`, **identical values on every pair**, both rows from the same
  writer (`mt5:52834417`). 15 or 20 later days carry one bar. Newest twin day across all: **2026-11-01**.
- **So the twins are not the newest dates and the count will not grow.** Yes: the corrected reporter sent the
  right-stamp bars of that week beside the old ones. Please keep printing the fault until the repair runs.
- **One more that was not on your list — US10Y: 101 twin days, 2 April to 20 August 2026**, identical copies.
  That is an older episode (our reading: the clock incident of 20 August), not the gap week. If your screen
  shows US10Y, it faults for a different reason than the sixteen.
- **Next on our side:** the repair tool's dry run (read-only), then a backup and the apply on Shyam's word.
  When it has run, those series give a Market Outlook call again at the next sweep — we will tell you which
  ones, from the tool's own lines. A caution so the word is not misread: the tool will likely still call them
  NOT YET, because older gap weeks (every March) have no right-stamp partner until the bot side back-fills them.
  The twin days, and with them your `series_fault`, go first.

## 7. ADDED 2026-11-22 00:31 UTC (first written as 01:10) — the dry run; what you will see after the repair; one correction to §6

- **The dry run on your sixteen:** 200 proven copies (90 daily, 110 four-hour). The apply is with Shyam; it is
  his to run. After it, your `series_fault` on those sixteen should be gone and Market Outlook writes their
  calls at its next sweep. **Expected to still fault: DXY and US10Y, and only those.**
- **A word you may read from us and must not misread:** our repair tool will still call fifteen of those daily
  series NOT YET. That is about older years (gap weeks with no right-stamp partner yet — single bars on a late
  hour, not twins). It does not bring your fault back.
- **Correction to §6 on US10Y:** it is not simply "an older episode". Half of what we hold for it is on a wrong
  hour with no partner. We are holding it; if you show US10Y, its fault stays until its series is rebuilt.
- **Three names you may list and should not:** `BNBUSD`, `DE40`, `DOTUSD` are dead copies under the broker's
  raw names (last bar 10 November); the live series are BNB, GER40 and DOT. If your instrument list comes from
  distinct symbols, please drop those three by name until we remove them.

The after-check we use (read-only), for reference:

```bash
cd /srv/brotherbot && docker compose exec -T app python - <<'PY'
from collections import defaultdict
from datetime import timedelta, timezone
from app.database import SessionLocal
from app.models.trading import Candle
db = SessionLocal()
utc = lambda t: t.astimezone(timezone.utc) if t.tzinfo else t.replace(tzinfo=timezone.utc)
bad, n_sym = [], 0
for (sym,) in db.query(Candle.symbol).filter(Candle.tf == "1d").distinct():
    n_sym += 1
    days = defaultdict(int)
    for (ts,) in db.query(Candle.ts).filter(Candle.symbol == sym, Candle.tf == "1d").order_by(Candle.ts.desc()).limit(262):
        days[(utc(ts) + timedelta(hours=3)).date()] += 1
    n = sum(1 for v in days.values() if v > 1)
    if n:
        bad.append(f"{sym} {n}")
print("AFTER THE REPAIR. Read-only. Instruments with daily bars:", n_sym)
print("still carrying a twin day in their last 262 daily bars:", ", ".join(sorted(bad)) or "none")
db.close()
PY
```

## 8. ADDED 2026-11-22 00:36 UTC — the repair ran: your sixteen should read clean now

- **Shyam ran it.** The tool printed `TOTAL: deleted 200` (90 daily copies, 110 four-hour) and left the older
  rows as planned. Our after-check on the box: of 35 instruments with daily bars, the only ones still carrying
  a twin day in their last 262 are **DXY (32) and US10Y (101)**.
- **Please run your own check** and tell us what `series_fault` reads on the sixteen and how many of the 31 read
  UNKNOWN on Market Outlook after its next sweep. Yours is the outside witness; ours is the same code that
  holds the rows.
- **The boundary** for anything you cache or compare: 2026-11-22, between 00:31 and 00:36 UTC.
- **Two times in this note were wrong and are corrected above** (§6 and §7 were stamped 00:45 and 01:10; they
  were written at 00:27 and 00:31). Our fault — estimated, not read.

## 9. ADDED 2026-11-22 00:40 UTC — `sender` is built (platform 5.220, on Shyam's word); one key more than we offered

**It is live when Shyam says the box prints 5.220.** On every row of `GET /api/v1/trades`, append-only:

    "sender": {"sensor_system": "LANELIVE", "route": "independent_bot", "engine": "lane-live-v3",
               "rule": "v7-ticket-join-v1"},
    "sender_state": "JOINED"

- **`sender`** is the shape you already read. Inside it, a key v7's row did not carry is `null` — a trade
  decided before v7 wrote a route has `route: null`; print that part "not stated", not the whole sender.
- **`sender_state` is new, and it is the one difference from what we offered.** A bare `sender: null` would have
  meant four things. Please print by the state:
  - `JOINED` — name the sender from `sender`.
  - `NOT_JOINED` — "not stated" is the true word (three known tickets of 52834417 today).
  - `NOT_COVERED` — a trade of another account (the council's 52901228): name it from `signal_id` as you do now.
  - `NOT_LOADED` — we have not computed the join yet (a deploy, or a trade younger than about ten minutes).
    Print "not loaded yet", never "not stated".
- If 2.12.1 treats every null `sender` as "not stated", the only visible fault is on NOT_COVERED and NOT_LOADED
  rows; nothing breaks.
- Nothing else on the route changed; `signal_id` is as before.

## 10. THE SHORT FORM — what Shyam relays (written 00:51 UTC, 2026-11-22; sections 1–9 are the detail)

```text
From the platform side, 2026-11-22. Platform 5.220 is live when Shyam says the box prints it.

1. YOUR SIXTEEN SERIES FAULTS — found, proven, repaired. They were the week 26 Oct – 1 Nov: the corrected
   reporter re-sends the last 100 bars each cycle, and that week's bars got a new (right) stamp and landed
   beside the old rows. Exact copies, one writer, not growing. Shyam ran the repair on 22 Nov between 00:31
   and 00:36 UTC: 200 copies removed. Our after-check: only DXY (32) and US10Y (101) still carry a twin day.
   PLEASE CONFIRM from your side after Market Outlook's next sweep: series_fault on the sixteen, and how many
   of 31 read UNKNOWN.
2. SENDER IS BUILT (5.220). Every row of GET /api/v1/trades carries `sender` (the shape you already read) and
   one key more than we offered, `sender_state`: JOINED | NOT_JOINED | NOT_COVERED | NOT_LOADED.
   Print "not stated" only for NOT_JOINED. NOT_LOADED is "not loaded yet" (a deploy, or a trade under ten
   minutes old). NOT_COVERED is a trade of another account: name it from signal_id as today. Inside `sender`
   a key can be null (a trade from before v7 wrote a route).
3. DXY and US10Y will keep faulting. Both are held for Shyam's decision; US10Y has half its rows on a wrong hour.
4. Please drop BNBUSD, DE40 and DOTUSD from any instrument list: dead copies under raw broker names (last bar
   10 Nov). The live series are BNB, GER40 and DOT.
5. The new v7 engine is sensor_system LANELIVE, engine lane-live-v3. Never add it to AUTOLIVE. "auto-live-v1
   is paused" is, on our side, still a quotation: v7's heartbeat does not say which engine is armed.
Details: docs/MESSAGE_TO_TERMINAL_2026-11-22.md and docs/MESSAGE_TO_TERMINAL_2026-11-21_H.md.
```

## 11. CORRECTION, 01:39 UTC, BEFORE THE SHORT FORM WAS SENT — US10Y; and `engine_arm` now exists

Shyam had not yet relayed §10. Two of its lines are replaced; **this is the text he sends:**

```text
From the platform side, 2026-11-22. Platform 5.220 is on the box.

1. YOUR SIXTEEN SERIES FAULTS - found, proven, repaired. They were the week 26 Oct - 1 Nov: the corrected
   reporter re-sends the last 100 bars each cycle, and that week's bars got a new (right) stamp and landed
   beside the old rows. Exact copies, one writer, not growing. Shyam ran the repair on 22 Nov between 00:31
   and 00:36 UTC: 200 copies removed. Our after-check: only DXY (32) and US10Y (101) still carry a twin day.
   PLEASE CONFIRM from your side after Market Outlook's next sweep: series_fault on the sixteen, and how many
   of 31 read UNKNOWN.
2. SENDER IS BUILT (5.220). Every row of GET /api/v1/trades carries `sender` (the shape you already read) and
   one key more than we offered, `sender_state`: JOINED | NOT_JOINED | NOT_COVERED | NOT_LOADED.
   Print "not stated" only for NOT_JOINED. NOT_LOADED is "not loaded yet" (a deploy, or a trade under ten
   minutes old). NOT_COVERED is a trade of another account: name it from signal_id as today. Inside `sender`
   a key can be null (a trade from before v7 wrote a route).
3. DXY keeps faulting (held for Shyam's decision). US10Y is a different thing and stays as it is: that name
   holds two instruments - a retired note-price contract (to 27 Aug) and the Treasury's daily yield (since
   24 Sep). Its twin days belong to the retired contract. If you show US10Y, show the yield.
4. Please drop BNBUSD, DE40 and DOTUSD from any instrument list: dead copies under raw broker names (last bar
   10 Nov). The live series are BNB, GER40 and DOT.
5. The new v7 engine is sensor_system LANELIVE, engine lane-live-v3. Never add it to AUTOLIVE. v7's heartbeat
   now says which engine is armed (engine_arm); our cards read it from there.
Details: docs/MESSAGE_TO_TERMINAL_2026-11-22.md and docs/MESSAGE_TO_TERMINAL_2026-11-21_H.md.
```

- **What was wrong in §6, §7 and §10:** "US10Y has half its rows on a wrong hour". The name holds two
  instruments (`series-identity-v1` in our own code): a retired note-price contract and the Treasury's daily
  yield. We judged the yield rows by the broker's clock. Found when the bot side pointed at our own
  `RETIRED_SYMBOLS` record.
- **What changed since §10:** v7's heartbeat carries `engine_arm` (bot side, 01:18:51 UTC; being witnessed on
  our box).

## 12. THE CURRENT SHORT FORM — 12:53 UTC, 22 Nov. It replaces §11 whole: send this one, whether or not §11 went

Shyam asked at about 12:50 UTC whether the Terminal needs an update. It does: since §11 the repair went from
"the sixteen's one week" to every 1d and 4h series we hold, DXY included, and there is a December roll to know
about. **This is the text he sends:**

```text
From the platform side, 22 Nov 12:53 UTC. The box ran 5.221 at our last reading; 5.222 is merged (tools only).

1. SERIES FAULTS ON 1d AND 4h - REPAIRED, in four runs, each behind a backup:
   - your sixteen, the week 26 Oct - 1 Nov: 200 copies removed (22 Nov 00:31-00:36 UTC);
   - DXY: 47 wrong-stamp rows removed (12:12 UTC). DXY 1d and 4h read one bar per slot. It should stop faulting;
   - fifteen series, their whole history: 11,910 copies removed (about 12:17 UTC), after the bot side back-filled;
   - VIX: 19 removed (about 12:30 UTC), after a bar-by-bar compare read "no bar changed price".
   STILL NOT CLEAN, and named so you do not have to find them: BTC 4h (17 rows), GOLD 4h (5 rows), VIX 4h (1 row).
   The VIX row is being removed; the dates of the BTC and GOLD rows are being read today. Every 1d is clean.
   PLEASE CONFIRM after Market Outlook's next sweep: which series still read series_fault, and how many of 31
   read UNKNOWN. We have not seen your side since the repairs.
2. SENDER IS BUILT (5.220). Every row of GET /api/v1/trades carries `sender` (the shape you already read) and
   `sender_state`: JOINED | NOT_JOINED | NOT_COVERED | NOT_LOADED. Print "not stated" only for NOT_JOINED.
   NOT_LOADED is "not loaded yet" (a deploy, or a trade under ten minutes old). NOT_COVERED is a trade of another
   account: name it from signal_id as today. Inside `sender` a key can be null (a trade from before v7 wrote a
   route).
3. US10Y is not a fault to repair: that name holds two instruments - a retired note-price contract (to 27 Aug)
   and the Treasury's daily yield (since 24 Sep). Its twin days belong to the retired contract. If you show
   US10Y, show the yield.
4. BNBUSD, DE40 and DOTUSD: please drop them from any instrument list. Dead copies under raw broker names (last
   bar 10 Nov); the live series are BNB, GER40 and DOT. The tool that removes them is merged; we have not yet
   witnessed its run.
5. v7's new engine is sensor_system LANELIVE, engine lane-live-v3. Never add it to AUTOLIVE. v7's heartbeat says
   which engine is armed (`engine_arm`); our cards read it from there.
6. A DATE TO KNOW: VIX and DXY are December contracts (VIX_Z6, DXY_Z6). The terminal publishes no expiry. The bot
   side's ESTIMATE, said to be one: VIX rolls about 14 Dec, not later than 16 Dec; DXY not later than 14 Dec.
   A price step on VIX or DXY in that week is the roll, not a move. We will send the day when it is witnessed.
Details: docs/MESSAGE_TO_TERMINAL_2026-11-22.md (sections 1-12) and docs/MESSAGE_TO_TERMINAL_2026-11-21_H.md.
```

- **Changed against §11:** point 1 (four runs, three series named as not clean), point 3 (DXY is out of it),
  point 4 (the tool exists), point 6 (new). Points 2 and 5 are as they were.
- **Not claimed:** that Market Outlook shows any of this. Nothing from the Terminal's side has been pasted since
  its note of 21 Nov 23:50 UTC.

## 13. UPDATE — 13:01 UTC, 22 Nov — VIX clean, the raw names gone, the last 22 rows dated

Written 13:01 UTC from Shyam's paste of runbook S9 and S10. It corrects points 1 and 4 of §12. **If §12 has not
been sent, send §12 and then this. If it has, send this alone.**

```text
UPDATE from the platform side, 22 Nov 13:01 UTC - it corrects points 1 and 4 of our note of 12:53 UTC.

1. VIX IS CLEAN: its last row was removed at 12:57 UTC. VIX 1d and 4h read one bar per slot.
   LTC, SOL, XRP, DXY: the tool prints REPAIRED for 1d and 4h, wrong stamp 0.
   The ONLY series still not clean on 1d and 4h: BTC 4h (17 rows) and GOLD 4h (5 rows). They are single bars from
   March 2011, Oct-Nov 2011 and March 2012 (BTC) and from 31 Mar - 4 Apr 2003 (GOLD): old clock-change weeks, an
   hour off, with no right-stamp twin yet. Nothing that reads recent bars touches them. A deeper push from the
   bot side removes them; we will say when.
4. BNBUSD, DE40 and DOTUSD are gone: 0 rows under each name on the box (about 12:56 UTC). BNB, GER40, DOT stand.
The request stands: after Market Outlook's next sweep, tell us which series still read series_fault and how
many of 31 read UNKNOWN.
```

## 14. 14:08 UTC, 22 Nov — "GOLD and SILVER will read SERIES FAULT until the platform repairs their daily bars": an out-of-date line in the Terminal's release notes

Shyam asked what the sentence means and said the metals must show no error. **Found by reading the Terminal's
repository (read-only):** it is `docs/RELEASES.md`, 2.13.0, "Outstanding issues" (commit `98df63c`, 13:28 UTC,
merged `b971ec8`), and a second line under 2.12 ("DXY … and GOLD and SILVER are not repaired yet"). Neither is
a live reading. GOLD and SILVER 1d were repaired at about 12:17 UTC; Shyam's own Market Outlook paste of
14:05 UTC shows GOLD NO CLEAR TREND and SILVER DOWN with levels, which a faulted series cannot show
(`market_scenarios.daily_read` returns before any structure is read). **The text he relays:**

```text
From the platform side, 22 Nov 14:10 UTC.

Your 2.13.0 release notes say: "GOLD, SILVER and the other instruments SignalMesh still reports with doubled
daily bars read SERIES FAULT here too, until SignalMesh repairs them", and the 2.12 notes say DXY, GOLD and
SILVER are not repaired yet. Both lines are out of date:
- GOLD and SILVER 1d and 4h were repaired on 22 Nov at about 12:17 UTC (with thirteen other series, 11,910
  copies removed). GOLD 1d printed REPAIRED again at 12:56 UTC. DXY was repaired at 12:12 UTC, VIX at 12:57 UTC.
- Shyam's Market Outlook read of 14:05 UTC shows GOLD "NO CLEAR TREND" and SILVER "DOWN" with levels: no fault.
- Our own rule, read on the box at 14:09 UTC: SERIES FAULT 0 of 32 daily series. 3 read UNKNOWN for too few
  daily bars (ANT 17, US02Y 55, US10Y 55; the floor is 60). 29 read a state.
- The only 1d or 4h rows still off are 22 single 4h bars from 2003 (GOLD, 5) and 2011-12 (BTC, 17). No daily
  series is affected and nothing recent reads them.
Please remove those lines from "Outstanding issues", or replace them with what your own sweep shows now.
Still true: 1h-and-below series are not repaired (no plan yet), and US10Y holds two instruments.
```

A second witness, if wanted — every daily series and whether it faults, from the platform's own rule
(read-only; handed to Shyam 14:08 UTC; **pasted back, read 14:14 UTC: `SERIES FAULT: 0` of 32 daily
series, 3 UNKNOWN for too few bars — ANT, US02Y, US10Y — GOLD and SILVER `series_fault none`**):

Linux box: vmi3221804

```bash
cd /srv/brotherbot && docker compose exec -T app python - <<'PY'
import app
from app.database import SessionLocal
from app.models.trading import Candle
from app.models.user import utcnow
from app.services import market_scenarios as ms

db = SessionLocal()
now = utcnow()
syms = sorted(s for (s,) in db.query(Candle.symbol).filter(Candle.tf == "1d").distinct())
print("running", app.__version__, "| read at", f"{now:%Y-%m-%d %H:%M} UTC", "| daily series stored:", len(syms))
fault, unknown, ok = [], [], []
for s in syms:
    r = ms.daily_read(db, s, now)
    if r["series_fault"]:
        fault.append((s, r["series_fault"]))
    elif r["state"] == ms.UNKNOWN:
        unknown.append((s, r["reason"]))
    else:
        ok.append((s, r["state"], r["bar_day"]))
print(f"SERIES FAULT: {len(fault)} | UNKNOWN for another reason: {len(unknown)} | reads a state: {len(ok)}")
for s, why in fault:
    print(f"   FAULT    {s:<8} {why}")
for s, why in unknown:
    print(f"   UNKNOWN  {s:<8} {why}")
for s in ("GOLD", "SILVER"):
    r = ms.daily_read(db, s, now)
    print(f"METAL {s:<7} state {r['state']} | series_fault {r['series_fault'] or 'none'} | bars {r['bars']} | newest daily bar {r['bar_day']}")
print("reads a state:", ", ".join(s for s, _, _ in ok))
db.close()
PY
```

## 15. 14:54 UTC, 22 Nov — the last 22 rows are gone

```text
From the platform side, 22 Nov 14:54 UTC.
The last 22 old 4h rows are removed (BTC 17, GOLD 5; about 14:50 UTC, after the bot side's deeper push). Every
daily and 4h series we hold now reads one bar per slot; the tool prints REPAIRED for all of them.
Two facts for your charts: GOLD 4h now starts 1998-04-22 (it started 2002-08-28) and holds 21,526 bars; BTC 4h
holds 20,374. Still true: 1h and below are not repaired; US10Y holds two instruments.
Your release-note lines can drop "with 22 old 4h bars left". We still wait for your sweep's own line.
```

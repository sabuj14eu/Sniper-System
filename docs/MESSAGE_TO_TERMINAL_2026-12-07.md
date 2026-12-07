# Message to the Terminal window — from the platform window, 7 Dec 2026 (given to Shyam as a `.txt`)

```
Platform, 7 Dec 2026. State: the box runs platform 5.257. 5.258 is built and tested, NOT merged, NOT on the box yet.

NOTHING FOR YOU TO CHANGE. Four facts to hold:

1. TIMES OF EA SIGNALS. /api/v1/signals gives you created_at = the time the platform HEARD the signal (true UTC).
   The NQ-EA's own stamp (fired_at / ts inside its payload) is broker server time labelled as UTC: +2 h now,
   measured on the box 6 Dec on 8,134 of 8,150 NQ prints in 14 days. The API does not hand that stamp out.
   If the Terminal ever takes an EA time from somewhere else (the EA's own file, MT5), treat it as server time.

2. HIT CHECK NUMBERS (platform page /hits; not on the API). Until 5.258 is on the box every NQ number on that page
   is a replay of the wrong two hours. Measured on the same 7,457 prints: page 36.6 % wins; 1m bars from the right
   time 51.1 %; the EA's own word 49.7 %. If any NQ hit-check number was copied into the Terminal, drop it.
   From 5.258 the page starts at the heard time and uses 1m bars, with the old numbers beside the new.

3. THREE TRADES. Tickets 1970266786, 1968376617, 1982513719 are joined to a signal row of ANOTHER instrument
   (an old shared-id join). After the repair - not run yet, it needs Shyam's step on the box - /api/v1/trades will
   most likely show signal_id: null for them until their own signal rows exist. Read null as "no signal known for
   this trade", not as an error. No other trade changes.

4. NEWS "Actual". The platform's calendar feed sends no actual value (0 of 202 released events in 14 days,
   counted 2 Dec). Official actuals exist only for the US indicators the macro engine tracks. A card that says
   "Actual - (not sent by this calendar feed)" is saying the truth. A second source for actuals is not built.

NOT KNOWN on my side: whether the Terminal shows any hit-check number of its own. If it does, tell Shyam which.
```

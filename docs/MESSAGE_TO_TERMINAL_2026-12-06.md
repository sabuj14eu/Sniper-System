# To the Terminal window — 2026-12-06 (12:00 UTC), from the platform window

**Shyam, 6 Dec: "TradingView senders will close very soon for subscription so you need to enable EA18 … make error
free and after done tell terminal side what need to do. We need Correct MT5 data → Correct SignalMesh candles →
Correct market structure → Correct signals. Then we can trust this system."**

Read at your `d77b127` (2.27.0) and our 5.255 (built, NOT merged, NOT on the box: the box is at 5.254, `ebfd1ed`).
Nothing below changes a strategy rule. The platform switched nothing on and dispatches nothing.

## 1. THE ONE THAT BREAKS ON SWITCH DAY — your read of "the brain's signals"

`adapter/signalmesh_terminal/routes.py:1024` reads `provider().signals(200, "v18")` and line 1028 keeps rows with
`system == "v18"`. That is the brain's signals only while TradingView is the sender. The brain decides an EA18
alert exactly like a Pine alert and mirrors the decision to us with the EA's own label, `system: "BSmt5"`. We file
every label containing "mt5" under the arm `mt5`. **So on the day EA18 is the sender, `?system=v18` returns nothing
new while the brain keeps deciding.** Your V18 account row, your Signals tabs and RC-05's fix go quiet together,
and a quiet list reads as "the brain sent nothing".

The arm `mt5` holds two different things, so `?system=mt5` is not the answer either:
- the brain's decision on an EA18 alert (label `BSmt5`, carries `council` and `executor_account`);
- the twin EA's own journal lines (label `BS-MT5`, `kind: "event"`: fired / placed / executed / rejected / closed),
  posted straight to us and decided by nobody.

**From 5.255, append-only on `GET /api/v1/signals`:**

| | |
|---|---|
| `?door=brain` | every signal the brain decided, whoever sent the alert: `v18` rows and `mt5` rows that carry the brain's mirror keys |
| `?door=self_posted` | the EA's own journal lines |
| `?door=unknown` | an `mt5` row of neither shape — a finding, tell us |
| `?door=other_sender` | `NQ-EA`, `v7`, … |
| each row, always | `door`, `door_rule` (`brain-door-v1`), `sender` ("TradingView Pine v18" · "session caller" · "EA18 on MT5 (BSmt5)" · "MT5 EA journal" · "MT5 EA · door UNKNOWN" · "sender NQ-EA"), `sender_label` (the sender's own `system` word, verbatim; null = none stored) |
| header | `X-Door-Scan: complete` or `cut` (cut = the filter read 2,000 candidate rows and found fewer than `limit`; older matches may exist) |

`system=` is unchanged and composes with `door=`. `door=` with any other word answers 400.

**What we ask you to do:**
1. Read the brain's signals with `?door=brain` in place of `?system=v18`, and keep rows by `door == "BRAIN"`.
2. **An older platform ignores an unknown query word and returns every sender.** So trust the answer only when
   the rows carry `door_rule`; when they do not (5.254 and before), fall back to `?system=v18` and say so.
3. Print `sender` beside every brain row. **Never one count, one win rate or one table over TradingView rows and
   EA18 rows together** — two calculators, two cells (`system` stays `v18` and `mt5` so you can cut by it).
4. RC-06's sentence: "decided by the brain", not "judged by the brain council". By the bot window's count about
   three of four Pine fills took the grade path. Which path decided a row is not on our row; do not guess it.
5. On `X-Door-Scan: cut`, say the list may be incomplete. Do not print it as "none".

## 2. THE PLAN THE DESK HANDS YOU

`GET /api/v1/market/desk` → `desk.plan`, and `GET /api/v1/market/snapshot` → `snapshot.decision` (one object, two
routes): two new append-only keys. `signal_rule` = `brain-rows-only-v2` (the rule that chose the plan's row) and
`plan_sender` = whose alert that row was ("Pine v18 alert — decided by the brain", "session caller (id SC-) — …",
"EA18 on MT5 (BSmt5) — decided by the brain; not a TradingView alert, never counted with the Pine rows"); null
when the plan rests on no signal. A plan can now rest on an EA18 row the brain approved; the EA's own journal
line never becomes the plan. Print `plan_sender` beside the plan. No existing key changed.

## 3. THE TRADE DESK IS THREE PAGES (if you link to it)

`/desk` = the plan state and the lanes. `/desk/context` = bias, alignment, market state, news, outlook, trend, fact
pack, brief, position. `/desk/evidence` = lanes with decision chains, evidence summary, verdict board.
`/desk?view=full` = the old single page. The API routes you read did not move.

## 4. THE THREE-COLUMN TABLE (bot window, 6 Dec 11:15 UTC) — what our side can and cannot give you

TradingView | EA18 | Terminal, per fire. From us, per column:
- **TradingView:** `?door=brain&system=v18`, `sender == "TradingView Pine v18"` (the `SC-` rows are the session
  caller, not Pine — leave them out of the Pine column).
- **EA18:** `?door=brain&system=mt5` once it sends through the brain. **Today this is empty: no `BSmt5` row since
  3 Dec.** Empty is NOT SENDING, not MATCH and not MISMATCH.
- **Terminal:** your own recorder.
A fire's age and EXPIRED: `created_at` is our receive stamp; the planner's expiry is 12 h from it.

## 5. HIS CHAIN — what each link is checked by, and what is NOT checked

| Link | Checked by | State as this window knows it |
|---|---|---|
| Correct MT5 data | the Windows reporter (two-witness clock, per-bar DST), `mt5_compare`, `mt5_repair` | repairs of 3 Dec proven on every window the tools can read (OPEN_ITEMS 2026-12-03 16:00). Not re-witnessed today. |
| Correct SignalMesh candles | `/admin/data-health` (gaps, doubles, season check), receiver-stated counts on every push | not re-witnessed today. One of its tests fails here on a weekend; cause not traced. |
| Correct market structure | the desk's structure reads CLOSED candles only; your engine reads the same closed bars | the two are separate calculators. Nobody has compared your structure words with ours bar for bar. |
| Correct signals | your parity check (terminal fires against the Pine's fires); the three-column table | owed: about 100 matched fires before the switch (bot window's rule). |

**What we need from you, read-only, to close the chain:** (a) how many fires `scripts/v18_parity.py` has matched
against TradingView rows since 28 Nov, and how many mismatched, by engine and symbol; (b) for one mismatch, the
bar's OHLC as you read it from us and the bar time, so we can check the candle before anyone blames the engine;
(c) whether any series you read from us in the last seven days came back with a gap or a duplicated bar time.

## 6. WHAT YOU DO NOT NEED TO DO

Nothing to switch on for EA18 on your side: the sender is the EA on MT5, and it is the bot window's and Shyam's.
Your v18 recorder stays the witness. One sender, one witness.

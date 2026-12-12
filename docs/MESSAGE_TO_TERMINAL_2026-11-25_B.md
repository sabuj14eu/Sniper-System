# Message to the Terminal window — 2026-11-25, the second (written 12:50 UTC by this window's clock)

From the platform window (Sniper-System); Shyam relays it. Paste-ready. **Shyam's word of today: both are approved** —
the sender cards on a read route for your Performance tab, and your 60-second cache for the desk. He also asked for
a card per asset under your Indicator tab; its route is below. All three routes are in platform **5.233**, merged
today; **they are not on the box until his update line has run** — until `GET /api/v1/market/positions` answers,
show nothing for them rather than a guess.

Every route takes the key or read secret you already use, is read-only, and adds no key to any existing answer
except `retired` (below).

## 1. `GET /api/v1/sources/senders` — for the Performance tab (replaces the pooled win rate)

```
{ "rule": "signal-senders-v1", "loaded": true|false, "fault": "", "computed": "4 min", "snap_state": "FRESH",
  "evidence_law": "...", "reading": "...", "read_only": true,
  "cards": [ { "id": "S1", "name": "Pine v18 (sensor BSv18)", "state": "POSTED" | "NEVER POSTED",
               "technical": "...", "born": "...", "judged_by": "...", "outcome_is": "...", "record": "...", "see": "...",
               "sent": 741, "days": 130, "with_outcome": 31, "without_outcome": 710,
               "first": "...", "last": "...", "statuses": [["rejected", 469], ["approved", 272]],
               "tables": [ { "title": "by signal type — each line its own sample", "kind": "brain" | "ea",
                             "rows": [ { "label": "PB- (id prefix)", "sent": 0, "n": 0, "wins": 0, "losses": 0, "flat": 0,
                                         "win_rate": null, "ci": [lo, hi] | null, "avg_rr": null, "planned_be": null,
                                         "evidence": "UNPROVEN" | "EARLY" | "JUDGEABLE", "reading": "...",
                                         "filled": null, "no_fill": null, "running": null, "false_break": null } ] } ] } ] }
```

Three rules for quoting it, which are the page's own:
- **There is no rate per sender.** Quote a LINE of a table, with its `n` and its `evidence` word beside it. Do not
  add lines together, rank them or colour them.
- **`planned_be` is the PLANNED break-even** (from the signals' own reward-to-risk), never a measured one. Print the
  word "planned". `null` is UNKNOWN, never 0.
- **`loaded: false` is "still being counted"**, and a non-empty `fault` is "could not be read". Neither is "no
  sender has posted".

## 2. `GET /api/v1/market/positions` and `GET /api/v1/market/position?symbol=` — for the Indicator tab

```
{ "rule": "position-card-v1", "not_a_forecast": "NOT A FORECAST. ...", "one_witness": "...", "read_only": true,
  "cards": [ { "symbol": "BTC", "state": "OK" | "UNKNOWN" | "STALE" | "FAULT", "as_of": "...", "close": 0.0,
               "bars": 8960, "history_from": "2011-...", "age_days": 0.4, "note": "",
               "rows": [ { "key": "mayer" | "w200" | "rsi_w" | "range52" | "drawdown" | "days_since_high",
                           "name": "Price ÷ 200-day average", "value": 0.83 | null, "text": "0.83×" | "UNKNOWN",
                           "what": "...", "history": "on 12 % of the 8,761 days ..." } ] } ] }
```

The single-symbol route returns the usual market block with `"position": { one card }`.

**This card is context, not a forecast, and it must stay that on your screen too.** Please print `not_a_forecast`
with it, show each row as it is, and add nothing: no score, no count of rows that "agree", no BUY or SELL word, no
colour for good or bad. The rows are all computed from one price series; several of them agreeing is one fact
seen several ways. `state` other than `OK` means there are no rows to show — print the `note`.

## 3. `retired` on every `/api/v1/market/*` answer

`null`, or `{"since": "2026-08-27 20:58 UTC", "reason": "..."}`. Always present from 5.232 on. US10Y will carry it.

## 4. Your 60-second desk cache — approved by Shyam, and by us

As we wrote this morning: count the 60 s from when the answer arrived, and keep our `as_of` on the screen so a
cached desk shows its own age.

# The macro USD call — how it works, and how it will be judged

`macro-prediction-v1`, added in v5.48. Lives in
`app/services/macro_scorecard.py`; shown on `/macro` (Macro & News).

**It decides nothing.** No engine reads it, it gates nothing, it reaches no
executor, and it may not become a filter until the Evidence Law is satisfied
out of sample. It is display and evidence, on the same footing as
`EventReaction` — a hypothesis being written down so it can be tested, not a
conclusion being acted on.

---

## 1. What it predicts

One thing: **the direction of the US dollar over the next 7 days**, as
`USD_UP` · `USD_DOWN` · `NEUTRAL` · `UNKNOWN`.

Not gold, not an entry, not a level. The scorecard is a board of US
macroeconomic releases, so the only claim it can honestly support is one
about the dollar. Anything narrower would be a number with no evidence
behind it.

## 2. The rule, in full

1. **Each CATEGORY votes once** — not each indicator. There are five
   categories (consumer, labour, inflation, housing, manufacturing &
   services). Counting *rows* instead would let whichever category the feed
   happens to carry most of decide the answer: five housing prints would
   outvote one payrolls print.
2. A category votes only if it has **at least one released comparison**
   (`n >= 1`). A scheduled release has no figure and never votes.
3. `score = (bullish categories − bearish categories) ÷ voting categories`
4. `|score| >= 0.33` → `USD_UP` / `USD_DOWN`. Below it → `NEUTRAL`.
5. Fewer than **3** voting categories → **`UNKNOWN`**.

### Why 0.33

Chosen against the cases, not by feel:

| voting | split | score | result |
|---|---|---|---|
| 3 | 2–1 | 0.333 | fires |
| 5 | 3–2 | 0.200 | NEUTRAL |
| 5 | 4–1 | 0.600 | fires |
| 3 | 2–1 + 2 neutral | 0.200 | NEUTRAL |

The first value tried was 0.34, and a clean 2–1 majority landed just under
it — the rule could then only ever speak on a unanimous board, which is a
rule that says NEUTRAL forever and looks careful while being useless. A test
pins each row of that table.

A **NEUTRAL** category votes and dilutes, deliberately: a reading of
"unchanged" is evidence of no move, so a 2–1 lean beside two flat categories
is a mixed picture, not a trend.

### Why UNKNOWN is not NEUTRAL

This is the distinction the whole rule turns on. **NEUTRAL is a reading;
UNKNOWN is the absence of one.** A board with two categories in it cannot
tell "the data says nothing is moving" from "we do not have the data", and
collapsing them would let a silent feed read as a calm market. Same law as
`MISSING NEWS ≠ low risk`.

## 3. Confidence is evidence completeness, never certainty

`confidence = voting categories ÷ total categories`.

It moves only when coverage moves. A unanimous board and a perfectly split
board with the same coverage report the **same** confidence, because a
lopsided board is not a better-evidenced one — it is a more one-sided one.
A confidence number that rose because the rule felt surer is exactly the
failure this field exists to prevent, and a test asserts it cannot happen.

## 4. How it is recorded

`MacroPrediction`, one row, written **before** the horizon closes:

| field | meaning |
|---|---|
| `made_at` / `resolves_at` | when the call was made, and when it is judged |
| `direction` / `confidence` | the call, and its evidence completeness |
| `basis` | the sentence that explains this specific call |
| `inputs` | the board as it stood, so the call can be re-derived |
| `ref_price` | DXY's last closed daily bar at the moment of the call |

**At most one call per horizon.** A rule that re-predicted on every page load
would fill the table with the same call and turn its accuracy into a count of
page views.

Inputs are written once. Only the outcome fields fill in later — history is
never rewritten when the answer arrives.

## 5. How it is scored

After `resolves_at`, against **DXY's own stored daily candles**:

| outcome | when |
|---|---|
| `HIT` | DXY moved beyond ±0.15% in the direction called |
| `MISS` | it moved beyond ±0.15% the other way |
| `FLAT` | it moved less than ±0.15% — neither right nor wrong |
| `UNSCORABLE` | no stored DXY candle, **or** the call was NEUTRAL/UNKNOWN |
| `PENDING` | the horizon has not closed |

Three refusals are built in, and each one is the point:

- **No DXY candle → `UNSCORABLE`, never a guess.** Scoring against an
  inferred price would mean inventing the evidence that judges us.
- **A move inside the noise band is `FLAT`, not a hit.** Scoring noise as a
  hit is how an accuracy figure becomes a lie.
- **A non-directional call is never scored.** `UNKNOWN` and `NEUTRAL` have
  nothing to be right or wrong about, and counting them either way would let
  the rule earn credit for declining to speak.

`FLAT`, `UNSCORABLE` and `PENDING` are excluded from the hit rate entirely.
**Refusing to score is not a gap in the record; it is the record.**

## 6. How to read the track record

`hit_rate` is `HIT ÷ (HIT + MISS)`, and it is shown with its `n` and a
verdict on what that `n` is worth:

- **n < 20 → "NOT ENOUGH EVIDENCE — n<20 is luck, not a result."** 100% of
  three is a coin. The label is not decoration; a test asserts it appears.
- n ≥ 20 → "enough to look at; ~100 before it settles anything."

The last 20 calls are listed with their outcomes, misses included. Being
wrong has to be as visible as being right, or the hit rate is a count of the
calls somebody chose to remember.

## 7. What would have to be true before this could ever gate

Nothing here is on the path to a gate today, and it should not be put there
casually. The bar is the one the V7 plan already sets:

1. `n >= 100` scored calls, not 20.
2. An out-of-sample split, with the **validate** column deciding.
3. A hit rate that beats the base rate of simply calling the dollar's
   prevailing drift — a rule that is right 55% of the time in a year the
   dollar rose 60% of the weeks has discovered nothing.
4. An explicit human decision, recorded, with its rationale.

Until all four, this is a number on a page.

## 8. Changing it

If the rule changes, **bump `PREDICTION_RULE`** (`macro-prediction-v2`, …).
`accuracy()` filters by rule, so old calls stay in the table with their own
version and are not silently pooled with a rule that made them differently.
A track record that mixes two rules measures neither.

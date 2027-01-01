# Investment Plan — the card and its Telegram message (5.322): design

**His word (1 Jan 2027):** "run the full history tool for crypto sir it should do everything and when he did got
confirmation then should make card entry, sl, tp duration time maybe. also send this invetment entry to Telegram
massage sir. super intelegent system sir". The reading was written to him; his answer: "Do erything best from your side sir".

**Intent.** He wants a plan he can read in five seconds and find again on his phone: where he buys, where he is wrong,
where he takes profit, for how long.

**Goals.** A card of four lines on the page (before saving and on every saved plan); the same card in his own Telegram
when he saves a plan; a TP that is either a fact of the asset's stored history or his own price; a saved plan that says
TARGET REACHED when a later daily bar reached it.

**Non-goals.** A message when a saved plan changes state (needs a sweeper job; not before his word). Deeper stock or
MetaTrader history.

**Anti-goals.** A system that picks assets and sends entries by itself (QUANT LAB LAW: out-of-sample proof first). A TP
that reads as a forecast. A made-up TP when history is too short. A message that anything but its owner receives. A
"sent" that is assumed instead of answered.

**Approaches considered.**
1. *TP as a fixed multiple of the risk (2R, 3R).* Simple, familiar. Refused: the record of this system says fixed-R
   targets failed validation, and a multiple of his own stop says nothing about the asset.
2. *TP from the asset's own history — the largest rise that at least half of the independent windows of his holding
   time reached; or his own price, with the count of windows that reached it printed beside it.* Chosen: it is a count,
   it has an n and a label, and it refuses (NOT KNOWN) under 20 windows and when that rise is not above the price.
3. *TP from a model.* Refused: no model here has out-of-sample proof, and no LLM may sit in a decision path.

For sending: (a) a job in the sweeper that watches plans — refused for now (stability until 6 Jan; his word needed);
(b) send at the moment he saves, through the platform's own per-user sender — chosen; (c) a new bot or channel —
refused: the platform already sends to each user's own verified bot, and no key is needed from him.

**Decisions.**
- `investplan/history.py`: each window carries `rise`; `table()["target"]`; `reach_share`. Rule `target_reach_share`
  0.5; rules version `ip-v2`.
- `investplan/plan.py` `build(..., target=)`: a target at or under the last close makes no plan.
- `investplan/judge.py`: TARGET REACHED at the first later daily high at or above the target (forming bar: its close);
  the same day closing under the wrong-below price reads PROVEN WRONG.
- `investplan/card.py` (pure): the card, its text and its escaped message form.
- `app/services/investplan_message.py`: the one file that calls `notify_user`; returns what came back.
- The router saves first, then sends (in the thread pool), then appends a `SEND` row and an audit row;
  `POST /investment/plan/{id}/send` sends again, owner only, not inside one minute, with the time and today's state.
- No schema change (JSON columns; a new value of `kind`). `investment_plan` is appended to `TELEGRAM_EVENTS`.

**Left to the builder.** Wording of the lines; layout of the card on the page.

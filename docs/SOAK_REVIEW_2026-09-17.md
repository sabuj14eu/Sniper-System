# THE 7-DAY SHADOW SOAK — the review reading (10 Sep 15:47 → 17 Sep 15:47 UTC)

Ten records on `/admin/soak-history` (#1 … #10, the last one COMPLETE).
This document is the platform session's READING of them for the human
review. It computes no verdict about real money; the board never says
GO and neither does this page. The bot side's own verdict stands:
**REAL MONEY NO-GO** on its four reasons. Every number below is from a
record; every conclusion names its record.

## 1. What the week measured, dimension by dimension

| dim | day 1 (#1) | day 6 (#8) | COMPLETE (#10) | reading |
|---|---|---|---|---|
| 1 agreement | attribution ABSENT (no join existed) | 12 of 16 approved with a broker row | 17 of 23 with a broker row · 5 refused · 7 orphans | the join was built during the soak (v5.34) and the second reporter landed on day 6; ONE WITNESS became two for v18 |
| 2 identity | CLEAN | 1 flapping (INC-0013) | CLEAN · 45 rows checked · 0 flapping | the two-writer incident opened and closed inside the window |
| 3 rejects | gates working | 13 cost refusals · 2 HIGH incidents | 67 gate refusals · 13 cost refusals · 6 incidents, all RESOLVED | refusals are the gates working; the 13 cost refusals are decisions NOT made |
| 4 duplicates | 9 reconstruction twins | 103 "duplicate" outcomes (ruler fault) | 0 duplicated outcomes · 103 exec_update rows counted apart · 1 real double evaluation | idempotent ingest (v5.38) + decision_id (v5.44); one v7 alert evaluated twice from two deliveries |
| 5 stops | 4 historical stop-throughs | 20 twin tickets + 1 widened stop | same 20 twins (stored history) + 1 widened vs PRINT | no stop was widened by a hand; exec_sl lands at placement after the brain restart |
| 6 freshness | AMBER | RED (identity flapping) | CLEAN, 9 watchers GREEN, bias_coverage AMBER | every incident of the week auto-resolved when its cause was fixed; the news alarm (INC-0016) fired and cleared on day 7 |
| 7 unexplained | — | 134 | 30 | 20 of the 30 are the twin rows, one decision; 7 are orphans, one cause |

## 2. The three items a real-money review reads FIRST

1. **EXEC02 — three council approvals refused by the broker (retcode 10016, invalid stops)**, ETH 12 Sep 07:00 and 23:00, BTC 13 Sep 13:30, plus **two OIL approvals refused as sizing_failed** (14 and 17 Sep; the executor has no oil entry — Shyam's decision 2 is now costing approvals). The council said yes and no order exists. The executor's error path drops the stops it sent, so the cause per row is UNKNOWN until that path carries evidence. Bot side, after-soak item 3.
2. **V7ATTR01 — seven broker rows on 52834417 with no signal join**, two of them (BTC 1937493065, US30 1936499520) AFTER `broker_comment` went live on 16 Sep. Either the rows carry no comment or the mapping never reaches the platform. One paste decides (in the reply of 17 Sep). Until it does, v7's own fills cannot be scored, and the two-population standard (Evidence Authority) cannot be met.
3. **The twenty twin tickets of INC-0013** — rows written under two users during the two-writer window, closed on both sides on 16 Sep. They are history and stay findings until the across-users dedupe, which is Shyam's decision (user 14 owns 52901228), logged, with every removed row in audit_log.

## 3. What the week proved, and what it could not

- **Proved:** the platform can name every mismatch without explaining one away; every incident opened and closed on its cause; the join by ticket works on 52901228; the executor's word and the broker's row agree where both exist (dimension 2 CLEAN on 45 rows); the news feed fails closed and the alarm fires before the cost is silent.
- **Could not separate:** which SS trait the council should see (SS prints 5 TP1 vs 26 SL on the sensor's own levels, approved SS 0 of 5 — n<20 per cell); whether the 10016 rows were stop distance or price side (no evidence on the error path); whether the two orphan fills after 16 Sep carry comments (paste pending).
- **Changed mid-measurement:** day 7 ran a different v7 (NEWS01 live, decision_id, broker_comment) and a restarted brain. Day 7 is the first day of the new gate, not the seventh of the old one.

## 4. Open items by owner

**Shyam (decisions, each logged when made):** AI weekly budget; v18 trades OIL or not; DXY roll basis gap acknowledged; WIN01 one launcher; across-users dedupe of the twenty twins; the burned AI Helper key rotated; the Fed-day stop.
**Bot side (after-soak list, each one paste at Shyam's gate):** EXEC02 evidence path → normalise-and-refuse; EXEC01 USOIL→XTIUSD if OIL is yes; position_ticket append; UST10Y_U6 out; V7ATTR01 cause.
**Platform (after the review, one organ each):** exec_order_type in the hit check; `dedupe_trade_twins --across-users`; a per-class daily-break table for the market clock; BB_GIT_COMMIT.

## 5. The verdict is not here

The 7 days are evidence, not an approval. The bot side's four reasons for NO-GO stand, and items 1–3 above are the platform's reasons. What a human decides with this is the human's.

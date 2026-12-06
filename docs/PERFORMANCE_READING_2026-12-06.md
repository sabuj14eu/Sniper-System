# Performance reading — 2026-12-06 (13:00 UTC), platform window

**Shyam, 6 Dec: "our system win rate not even cross 48%. Please also write for performance improvement."**

Read from his two pastes of 6 Dec 12:27 UTC (box at 5.254): block W1 (`source_cards.compute`) and
`scripts.senders_check`. Nothing here changes a rule. Every line below is a reading or a hypothesis; a rule
change is Shyam's decision with the bot window, under the Evidence Law (n < 20 is luck, about 100 to judge).

## 1. THE FINDING THAT OUTRANKS THE REST

**A win rate is read against its own break-even, never alone.** Break-even = average loss / (average win +
average loss). **No trade source on the box has a win rate above its break-even on a judgeable sample.** Two
are below it with the whole interval; the rest cannot be separated from zero.

| Source | n closed | Win rate (95 % interval) | Break-even | Net | Reading |
|---|---|---|---|---|---|
| A1 Brain council, main cell (demo 52901228) | 191 | 52.4 % (45.3–59.3) | 59.9 % | −509.11 | whole interval BELOW break-even |
| A1 Brain council, second cell | 17 | 82.4 % (59.0–93.8) | 65.0 % | +26.60 | under 20: counts only |
| A3 v7 own engine `auto-live-v1` | 61 | 27.9 % (18.2–40.2) | 41.9 % | −480.88 | whole interval below; EARLY (under 100) |
| A5 v7, route not recorded | 58 | 34.5 % (23.6–47.3) | 31.6 % | +84.99 | cannot separate; EARLY |
| A7 v7 lane engine `lane-live-v3` | 37 | 29.7 % (17.5–45.8) | 33.7 % | −112.58 | cannot separate; EARLY |
| B1 paper Scalp lane (R, gross, NO costs) | 25,913 | 28.1 % (27.6–28.7) | 26.6 % | +1,449.99 R | above, before costs; +0.056 R a plan |
| B2 paper Intraday lane | 8,315 | 19.3 % (18.5–20.2) | 19.0 % | +122.44 R | cannot separate |
| B3 paper Session lane | 3,724 | 22.1 % (20.8–23.4) | 24.3 % | −344.02 R | whole interval BELOW |
| B4 paper Swing lane | 365 | 32.6 % (28.0–37.6) | 32.8 % | −0.82 R | cannot separate |

Which sensor the second A1 cell is (session caller or EA18) was not printed by W1; W3 below says.

## 2. THE BRAIN'S ACCOUNT LOSES ON PAYOFF, NOT ON WIN RATE

A1: average win 14.21, average loss −21.21. **14.21 / 21.21 = 0.67 — the ladder's own first step (TP1 1.0 ATR
against a 1.5 ATR stop).** So in money the wins end at about TP1 and the losses at the full stop; the second
target adds almost nothing to the average. At that payoff the account needs 59.9 % and gets 52.4 %.
100 × 14.21 − 91 × 21.21 = −509.1 (the card's own net).

To earn nothing at today's 52.4 %, ONE of these has to hold: the average win rises from 14.21 to 19.30
(+36 %), or the average loss falls from 21.21 to 15.62 (−26 %), or the win rate rises to 59.9 %.

The backtest that validated PULLBACK reported 60–73 % wins. Live, all types together, it is 52.4 %.
**NOT KNOWN: which signal type, symbol, side or session carries the gap.** `Signal.outcome` is empty on all 768
Pine rows (S1: "with an outcome 0"), so the sender card cannot say. W3 reads it through the trade link instead.

## 3. THE NRTR EAs (card S4 — the EA's own label says REAL account; 61 days, 18,762 closed plans)

A "win" here is the EA's own word: price reached TP1 before the stop. It is a record of levels, not of money
(the order's target is TP2 and the stop moves at +0.7R). Read with that limit.

| Plan kind | n | Win rate (interval) | Planned break-even | Wins − losses at the planned R:R |
|---|---|---|---|---|
| RADAR | 2,752 | 32.2 % (30.5–34.0) | 50.0 % | −980 R |
| QML | 2,465 | 47.2 % (45.3–49.2) | 50.0 % | −137 R |
| SCALP | 9,746 | 60.9 % (59.9–61.8) | 60.6 % | +42 R (+0.004 R a plan, before spread) |
| PULLBACK | 2,150 | 49.9 % (47.7–52.0) | 50.0 % | −6 R |
| SWING QML | 793 | 48.7 % (45.2–52.2) | 50.0 % | −21 R |
| SWING PB | 670 | 50.9 % (47.1–54.7) | 50.0 % | +12 R |
| NY TRAP | 186 | 45.7 % (38.7–52.9) | 50.0 % | −16 R |

**RADAR is the clearest loss in every table Shyam pasted: 886 wins, 1,866 losses.** It is about nine tenths of
the EAs' planned loss. QML is below its break-even with the whole interval. SCALP sits exactly on its
break-even before costs, so after spread it is below. By instrument (all kinds pooled, so a hint only):
USDJPY 43.1 % (39.3–47.0) against 53.5 %, n 624.

## 4. EA18's OWN RECORD (card S2) — the sender-to-be

PULLBACK 17 wins of 55 (30.9 %, 20.3–44.0); SMART_SCALP 10 of 30 (33.3 %). GOLD 7 of 27, SILVER 8 of 27.
EARLY samples; the planned R:R on those rows is UNKNOWN, and what a "win" is on them is the EA's journal word,
not the brain's account. **The 100-matched-fires gate proves EA18 fires what Pine fires. It does not prove that
either of them wins.** Those are two questions.

## 5. WHAT TO TEST FIRST — hypotheses, in the order the evidence is strongest

1. **NRTR RADAR plans off** (and QML next). Evidence: n 2,752 and 2,465, whole interval below. Before the
   decision, ONE check: the MT5 statement of that account by magic number and comment, in money — the card is
   levels. If money agrees, this is the largest single gain on the table. Owner: Shyam, with the EA's author.
2. **The brain's payoff.** Not a wider target: fixed 2R targets FAILED validation. The candidates are the ones
   the platform can replay without touching a rule: an earlier exit on a losing trade (`scripts.exit_replay`:
   regime-flip close and time stop, counterfactual), and dropping the cells W3 shows below break-even with
   n ≥ 20. Owner: bot window; harness first, the VALIDATE column decides.
3. **Does the council's filter pay?** It rejected 502 of 768 Pine signals. `scripts.signal_hit_check --all`
   replays approved and rejected prints over closed candles, by family. If rejected prints reach TP1 as often
   as approved ones, the filter removes trades without removing losers. Owner: bot window.
4. **v7 `auto-live-v1`**: −480.88 over 61, interval wholly below. Under 100, so not judged by the law; pausing
   it meanwhile is a risk decision, Shyam's.
5. **The outcome word on Pine signal rows** (bot window): 0 of 768. CLAUDE.md records BOT-P0-1 as closed on
   19 Aug. Either the word arrives where the card does not read it, or it stopped. Until it is there, no page
   can say PULLBACK against SMART_SCALP without the trade link.

**NOT to do on this evidence:** hand-reweight grades (anti-predictive, on trial by journal); raise targets;
read the A7 line "WITH-TREND 4 of 23" as "trend trades lose" (n 23, interval contains its break-even, and
there is no AGAINST-BIAS row beside it to compare with).

## 6. THE NEXT TWO READ-ONLY BLOCKS (Linux box: vmi3221804; work on 5.254 and 5.255; write nothing)

**W3 — the brain account's closed trades by signal type, side, symbol, session, grade, month:**

```
cd /srv/brotherbot && docker compose exec -T app python -c "from datetime import datetime;from collections import Counter;from app.database import SessionLocal as S;from app.models.trading import Signal as G;from app.services.source_cards import _account_trades as at,dedupe_by_ticket as dd,outcome_stats as st,V18_LOGIN as L;from app.services.signal_senders import family as fam;from app.services.market_time import session_of as so;db=S();tr=dd(at(db,L)[0])[0];cl=[t for t in tr if t['status']=='closed'];sg={s.id:s for s in db.query(G).filter(G.id.in_([t['signal_row'] for t in cl if t['signal_row']]))};g=lambda t:sg.get(t['signal_row']);rp=lambda t:(g(t).raw_payload if g(t) is not None and isinstance(g(t).raw_payload,dict) else {});typ=lambda t:'NO LINK TO A SIGNAL' if g(t) is None else fam(rp(t).get('type'),rp(t).get('signal'),g(t).signal_id.split('-')[0] if '-' in (g(t).signal_id or '') else None);ses=lambda t:so(datetime.fromisoformat(t['opened'])) if t.get('opened') else 'UNKNOWN';grp=lambda key:(lambda d:([d.setdefault(str(key(t)),[]).append(t['net']) for t in cl],d)[1])({});p=lambda title,key:(print('--',title),[print('   ',k[:34].ljust(34),'n',str(s['n']).rjust(4),'W',str(s['wins']).rjust(3),'L',str(s['losses']).rjust(3),'WR',str(s['win_rate']).rjust(5),'CI',s['ci'],'BE',s['break_even'],'avgW',s['avg_win'],'avgL',s['avg_loss'],'net',s['net']) for k,s in sorted(((k,st(v,'money')) for k,v in grp(key).items()),key=lambda x:-x[1]['n'])]);print('== W3 · account',L,'· closed trades',len(cl),'of',len(tr),'· money, net of commission and swap');p('by signal type',typ);p('by signal type x side',lambda t:typ(t)+' · '+str(t['direction']));p('by symbol',lambda t:t['symbol']);p('by side',lambda t:t['direction']);p('by session at open (UTC clock rule v2)',ses);p('by signal type x session',lambda t:typ(t)+' · '+ses(t));p('by grade on the signal',lambda t:(g(t).grade or '(none)') if g(t) is not None else 'NO LINK');p('by month of open',lambda t:(t.get('opened') or '')[:7] or 'UNKNOWN');p('by pine_ver on the signal',lambda t:str(rp(t).get('pine_ver') or '(none)'));print('-- v18 signal rows by status and outcome word');[print('   ',str(k[0]).ljust(12),str(k[1] or '(no outcome word)').ljust(20),n) for k,n in Counter(db.query(G.status,G.outcome).filter(G.system=='v18').all()).most_common()];print('== W3 done ==')"
```

Correct: a header line with the account and the count (about 208), nine tables of lines with n, W, L, WR, CI,
BE, average win and loss, net; then the v18 signal rows by status and outcome word; `== W3 done ==`.
**What it hides:** trades with no stored link to a signal are one line, `NO LINK TO A SIGNAL`. A cell under 20
is counts only. Sessions are by the trade's OPEN time.

**W4 — approved against rejected prints, replayed on closed candles (some minutes):**

```
cd /srv/brotherbot && docker compose exec -T app python -m scripts.signal_hit_check --days 120 --all
```

Correct: per family, an `approved` cell and a `rejected` cell with their counts. Research evidence, no costs.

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
5. **The S1 card reads the wrong place (platform's own item, corrected 6 Dec 14:00 UTC).** 0 of 768 Pine rows
   carry `Signal.outcome`. The brain's closed-trade rows arrive at the DECISION door (`kind: executor_outcome`),
   not on the signal row, so the card shows nothing where an answer exists. Not a bot-side fault. W3 reads the
   same answer through the trade link.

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

## 7. W3 READ (Shyam's paste, 6 Dec ~13:50 UTC, box at 5.255): WHERE THE BRAIN ACCOUNT'S LOSS IS

212 closed trades on 52901228, net −501.60. **These cuts overlap — the same trades are in several lines. Never
add two lines.** About sixty cells were read and the worst are quoted here: that is a "best of N" reading, a
hypothesis generator, and the money figures mix symbols with different lot sizes (W5 removes that).

| Cut | n | Wins | Win rate (interval) | Break-even | Avg win / avg loss | Net |
|---|---|---|---|---|---|---|
| PULLBACK (`PB-`) | 102 | 66 | 64.7 % (55.1–73.3) | 68.6 % | 9.49 / −20.73 | −119.61 |
| SMART_SCALP (from id) | 43 | 13 | 30.2 % (18.6–45.1) | 42.8 % | 39.16 / −29.36 | −371.63 |
| type UNKNOWN (August, no `pine_ver`) | 44 | 19 | 43.2 % (29.7–57.8) | 44.8 % | 14.98 / −12.14 | −18.84 |
| session caller | 19 | 16 | 84.2 % | 67.6 % | 2.83 / −5.90 | +27.57 |
| LONDON session, all types | 56 | 28 | 50.0 % (37.3–62.7) | 77.6 % | 8.61 / −29.86 | −594.83 |
| NEW YORK, all types | 79 | 42 | 53.2 % | 51.3 % | 19.89 / −20.96 | +59.94 |
| ASIA, all types | 47 | 31 | 66.0 % | 56.7 % | 6.00 / −7.85 | +60.61 |
| PULLBACK · LONDON | 30 | 19 | 63.3 % (45.5–78.1) | 80.0 % | 7.37 / −29.47 | −184.27 |
| PULLBACK · NEW YORK | 37 | 24 | 64.9 % | 58.5 % | 13.79 / −19.46 | +77.92 |
| PULLBACK · ASIA | 23 | 17 | 73.9 % | 50.5 % | 5.97 / −6.08 | +65.02 |
| EURUSD | 19 | 9 | 47.4 % | 85.2 % | 5.68 / −32.58 | −274.63 |
| USDJPY | 20 | 13 | 65.0 % | 74.8 % | 11.06 / −32.75 | −85.52 |
| ETH | 33 | 15 | 45.5 % | 61.5 % | 11.38 / −18.15 | −156.09 |
| grade B | 118 | 59 | 50.0 % (41.1–58.9) | 58.8 % | 18.72 / −26.69 | −470.56 |
| grade A | 87 | 53 | 60.9 % | 62.0 % | 6.32 / −10.31 | −15.48 |

**What this says, in order of how sure it is:**

1. **PULLBACK's hit rate is what the backtest said it would be (64.7 % live; 60–73 % validated; Asia best, as
   validated).** It still loses, because its average win is 0.46 of its average loss. The ladder's first step
   alone is 0.67. So wins are, on average, SMALLER than a full TP1. To earn nothing at 64.7 % the average win
   has to be 11.31 (it is 9.49), or the average loss 17.40 (it is 20.73). **The signal is not the problem; what
   happens to the trade after entry is.** A partial close at TP1 with the rest stopped at entry would produce
   exactly this shape; that is a HYPOTHESIS until W5 prints each trade in R.
2. **SMART_SCALP is one fifth of the trades and three quarters of the loss** (13 wins of 43, −371.63 of −501.60).
   Its interval still touches its break-even (45.1 against 42.8), so on this account alone it is not judged.
   **A second, separate population agrees:** EA18's own journal, SMART_SCALP 10 wins of 30 (card S2). And the
   constitution already holds it "on trial by journal" with anti-predictive grades. Two populations agreeing is
   the standard this repository set for proposing a change.
3. **London and the two FX pairs lose three to six times what they win per trade.** London, EURUSD, USDJPY and
   SMART_SCALP overlap, so which one is the cause is NOT KNOWN: W5 cuts symbol × session and symbol × type.
   An average loss of −32 on EURUSD beside an average win of 5.68 is not a strategy result, it is a sizing or
   an exit result — to be read in R before anyone blames the pair.
4. **Grade B carries −470.56, grade A −15.48.** Confounded with signal type (W5: type × grade). Not to be
   acted on alone; the constitution found grades anti-predictive on SMART_SCALP.

**What would have happened is not evidence:** "without SMART_SCALP the account is at about −130" and "without
London it is at about +93" are in-sample subtractions after looking. They say where to test, not what to expect.

## 8. HIS QUESTIONS OF 6 DEC, ANSWERED PLAINLY

- **"On X they write 75 % win rate."** His own table has an 84 % line (the session caller) that earned 27.57,
  and a 64.7 % line that lost 119.61. A win rate with no payoff beside it says nothing; anyone can show 90 %
  with a far stop and a near target. This system prints the break-even beside every rate. That is why it looks
  worse than a screenshot, and why it can be fixed.
- **"The brain's own performance is not good, so how can it judge others?"** A fair question with a measurable
  answer: W4 replays APPROVED and REJECTED prints on closed candles. If rejected prints do as well as approved
  ones, the filter removes trades without removing losers. The bot window's new `decision_path` key will then
  split council decisions from grade-path decisions.
- **"I never see a trade plan for any asset."** Two facts. Until 5.254 (on the box since about 4–6 Dec) another
  sender's newer row hid the brain's plan on every symbol the NRTR EAs journal — that WAS an error and is
  fixed. Since then a plan is READY only inside 12 h of an APPROVED brain signal that is not against the
  current bias, with fresh candles, no high-impact news and its stop untouched; the brain approved 325 signals
  in about 115 days over a dozen symbols, so most symbols read WAIT most of the time. Whether READY was EVER
  recorded is the last table of W5.
- **"V3 new engine, 20/50 moving averages."** `lane-live-v3`: 37 trades, −112.58, November −111.70 and
  December −0.88. Too few to judge either way.

## 9. W5 — THE NEXT READ-ONLY BLOCK (Linux box: vmi3221804; needs nothing but 5.254 or later; writes nothing)

Each trade's result in units of its own planned risk (R), so symbols and lot sizes stop mixing; the confounder
cuts; and how often any recorded round ever saw READY.

```
cd /srv/brotherbot && docker compose exec -T app python -c "from collections import Counter;from datetime import datetime;from app.database import SessionLocal as S;from app.models.trading import Signal as G,Trade as T,DecisionRecord as D;from app.services.source_cards import _account_trades as at,dedupe_by_ticket as dd,outcome_stats as st,V18_LOGIN as L;from app.services.signal_senders import family as fam;from app.services.market_time import session_of as so;db=S();cl=[t for t in dd(at(db,L)[0])[0] if t['status']=='closed'];sg={s.id:s for s in db.query(G).filter(G.id.in_([t['signal_row'] for t in cl if t['signal_row']]))};tr={x.id:x for x in db.query(T).filter(T.id.in_([t['id'] for t in cl]))};g=lambda t:sg.get(t['signal_row']);rp=lambda t:(g(t).raw_payload if g(t) is not None and isinstance(g(t).raw_payload,dict) else {});typ=lambda t:'NO LINK' if g(t) is None else fam(rp(t).get('type'),rp(t).get('signal'),g(t).signal_id.split('-')[0] if '-' in (g(t).signal_id or '') else None)[:14];ses=lambda t:so(datetime.fromisoformat(t['opened'])) if t.get('opened') else 'UNKNOWN';R=lambda t:(lambda s,x:None if (s is None or x is None or not s.entry or not s.sl or x.exit_price is None or not x.entry_price or s.entry==s.sl) else (1 if str(t['direction']).upper()=='BUY' else -1)*(x.exit_price-x.entry_price)/abs(s.entry-s.sl))(g(t),tr.get(t['id']));P=lambda t:(lambda s:None if (s is None or not s.entry or not s.sl or not s.tp1 or s.entry==s.sl) else abs(s.tp1-s.entry)/abs(s.entry-s.sl))(g(t));m=lambda v:round(sum(v)/len(v),2) if v else None;grp=lambda key:(lambda d:([d.setdefault(str(key(t)),[]).append(t) for t in cl],d)[1])({});q=lambda title,key:(print('--',title),[print('   ',k[:30].ljust(30),'n',str(len(v)).rjust(4),'withR',str(len([1 for t in v if R(t) is not None])).rjust(4),'| WIN avgR',m([R(t) for t in v if t['net']>0 and R(t) is not None]),'LOSS avgR',m([R(t) for t in v if t['net']<0 and R(t) is not None]),'| planned RR1',m([P(t) for t in v if P(t) is not None]),'| wins under 0.5R',len([1 for t in v if t['net']>0 and R(t) is not None and R(t)<0.5]),'| losses beyond -1.2R',len([1 for t in v if t['net']<0 and R(t) is not None and R(t)<-1.2]),'| sumR',m([R(t) for t in v if R(t) is not None]) and round(sum([R(t) for t in v if R(t) is not None]),1),'| avg lots',m([tr[t['id']].lots or 0 for t in v if t['id'] in tr]),'| net',round(sum(t['net'] for t in v),2)) for k,v in sorted(grp(key).items(),key=lambda x:-len(x[1])) if len(v)>=5]);p=lambda title,key:(print('--',title),[print('   ',k[:34].ljust(34),'n',str(s['n']).rjust(4),'W',str(s['wins']).rjust(3),'L',str(s['losses']).rjust(3),'WR',str(s['win_rate']).rjust(5),'BE',s['break_even'],'avgW',s['avg_win'],'avgL',s['avg_loss'],'net',s['net']) for k,s in sorted(((k,st([t['net'] for t in v],'money')) for k,v in grp(key).items()),key=lambda x:-x[1]['n']) if s['n']>=5]);print('== W5 · account',L,'· closed',len(cl),'· R = (exit - entry) in units of the signal entry-to-stop distance; lines with 5 or more trades');q('R by signal type',typ);q('R by symbol',lambda t:t['symbol']);q('R by session at open',ses);q('R by month',lambda t:(t.get('opened') or '')[:7]);p('money: signal type x grade',lambda t:typ(t)+' · grade '+str((g(t).grade or '-') if g(t) is not None else '-'));p('money: symbol x signal type',lambda t:t['symbol']+' · '+typ(t));p('money: symbol x session',lambda t:t['symbol']+' · '+ses(t));print('-- plan status stored by each recorded round (decision_records.bot_call), by month');c=Counter(((r[1].isoformat()[:7] if r[1] else '?'),str((r[0] or {}).get('status'))) for r in db.query(D.bot_call,D.created_at).all());[print('   ',k[0],str(k[1]).ljust(12),n) for k,n in sorted(c.items())];lr=[r[1] for r in db.query(D.bot_call,D.created_at).all() if (r[0] or {}).get('status')=='READY'];print('    rounds that recorded READY:',len(lr),'| newest:',max(lr).isoformat()[:16] if lr else 'none ever');print('== W5 done ==')"
```

Correct: four R tables (by type, symbol, session, month) with `WIN avgR`, `LOSS avgR`, `planned RR1`, `wins
under 0.5R`, `losses beyond -1.2R`; three money tables; the plan-status table by month; `== W5 done ==`.
**How to read it:** `WIN avgR` well under `planned RR1` = wins are closed before TP1 (management). `LOSS avgR`
well beyond −1 or many `losses beyond -1.2R` = losses run past the planned stop (slippage, gap or a wider
stop than the signal's). **What it hides:** lines under 5 trades; trades whose signal has no entry or stop
(`withR` is the count that could be measured); R uses the SIGNAL's entry-to-stop distance, not the order's.
Tested here on demo data only.

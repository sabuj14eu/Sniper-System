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

## 10. W5 READ (Shyam's paste, 6 Dec ~14:30 UTC) — AND WHAT W5 GOT WRONG

**W5's own fault first.** Its R columns are AVERAGES, and four of them are broken: PULLBACK `LOSS avgR −36.91`
(sum −1290.5), BTC `−63.65` (sum −1308.8), NEW YORK `−36.7`, September `−53.53`. BTC lost 32.91 in money, so no
trade lost 1,300 times its risk: one or a few BTC PULLBACK rows of September have a PRINTED entry-to-stop
distance near zero (or on another price scale), and one such row moves an average by any amount. Those four
averages are not readable. The COUNTS in the same lines are. W6 uses medians and lists the broken rows.

**And a caveat this repository already knew and W5 did not use:** on the v18 arm the stop the executor PLACES is
not the stop the signal PRINTS — "v18 stops are computed with an ATR pad and never equal Pine's print"
(`services/soak.py`), "the council may widen it (ISO-19 review: 7 of 12 widened)" (`services/exit_replay.py`).
W5 measured every trade against the PRINT. So "losses beyond −1.2R" below means beyond 1.2 times the printed
stop — expected when the placed stop is wider, and not, by itself, slippage or a fault.

**What W5 does establish (counts and money; n in every cell):**

1. **Losses are larger than the printed risk in every signal type: 57 of 94 losses closed beyond 1.2 × the
   printed stop distance** (PULLBACK 28 of 36, SMART_SCALP 18 of 30, type UNKNOWN 10 of 25, session caller 1 of
   3). **Wins are smaller than the printed first target:** PULLBACK wins average 0.58 against a printed RR1 of
   0.92, and 26 of its 66 wins are under 0.5. Together: the trade the account takes is a different trade from
   the one the chart prints — wider stop, nearer exit. The printed PULLBACK needs 52 % to break even
   (1 / 1.92); the traded one needs 68.6 %. It wins 64.7 %.
2. **PULLBACK live against its own backtest.** Live profit factor 0.84 (66 × 9.49 against 36 × 20.73). The
   validated backtest said 1.30–1.45 out of sample. IF the backtest's hit rate was like the live one, PF 1.30
   needs an average win of about 0.71 of the average loss; live it is 0.46. Hit rate reproduced; payoff did not.
   Whether the backtest used the placed stop and the live exit ladder is the question for the bot window.
3. **The "grade B" loss of W3 was SMART_SCALP in disguise.** SMART_SCALP grade B: n 38, 10 wins, −401.07.
   PULLBACK grade B: n 52, 71.2 % wins, −48.36; PULLBACK grade A: n 50, 58.0 % wins, −71.25. Inside PULLBACK
   grade B wins MORE often than grade A (intervals overlap; not separated). Grade is not what loses.
4. **Where PULLBACK earns and where it does not (money, by symbol):** SILVER n 21 **+92.02** (61.9 % against a
   47.7 % break-even), XRP n 20 **+31.59**, USDJPY n 8 +92.69 (8 wins of 8 — counts only); BTC n 20 **−116.36**
   (10 of 20 against 67.4 %), ETH n 16 −72.42, EURUSD n 7 −46.71, US30 n 7 −33.51. Only SILVER, XRP and BTC
   reach the floor of 20, and only just.
5. **Where SMART_SCALP's loss is:** EURUSD n 7 (1 win) −232.60, USDJPY n 5 (1 win) −92.00, ETH n 9 −77.68, BTC
   n 9 **+87.06**, US30 n 7 +0.28. On the two FX pairs: 2 wins of 12, −324.60 — that is 87 % of SMART_SCALP's
   loss and 65 % of the account's, from TWELVE trades. Twelve is luck by the Evidence Law. It is a flag, and
   EURUSD's whole −274.63 is this cell plus a small PULLBACK loss.
6. **London is broad, not one symbol.** EURUSD −227.74 (n 7), SILVER −156.50 (n 9, 2 wins), US30 −80.52 (n 9),
   USDJPY −64.31 (n 7), ETH −43.48 (n 7), BTC +13.54 (n 8): five of six symbols lose in London, every cell
   under 10. SILVER earns +182.82 in New York (11 of 14) and loses 156.50 in London (2 of 9).
7. **USDJPY is positive in R (+2.3 over 18 measured) and negative in money (−85.52).** Its losers were larger
   positions than its winners, or the two unmeasured rows carry it. A sizing question, not a signal question.
8. **November is the only month near zero** (n 69, −5.14, +4.3 R on the print). December's five trades lost
   96.53 — five trades.

**"I never see any trade plan" — measured.** The recorder's rounds stored READY **134 times**: August 32 of
172, September 69 of 249, October 21 of 198, **November 8 of 180**, December 4 of 36 (newest 4 Dec 08:00 UTC).
So plans existed, and in November almost none did: about one round in twenty-three. He is describing what the
record shows. The fall from 28 % to 4 % is in step with the masking error fixed in 5.254 (another sender's
newer row hid the brain's plan), but WHY it fell is not proven by a count — the brain approving fewer signals
would look the same.

**Selection, disclosed:** about 110 cells have now been read on this one account. Everything above says where
to look. None of it is a rule.

## 11. W6 — R AGAINST THE STOP ACTUALLY PLACED (Linux box: vmi3221804; read-only; needs 5.254 or later)

Uses the executor's own mirrored levels (`exec_sl`, `exec_tp`, on the mirror since 15 Sep 19:17 UTC) and its
`exit_reason`. Medians throughout. Section A lists the rows that broke W5.

```
cd /srv/brotherbot && docker compose exec -T app python -c "from statistics import median as md;from datetime import datetime;from app.database import SessionLocal as S;from app.models.trading import Signal as G,Trade as T;from app.services.source_cards import _account_trades as at,dedupe_by_ticket as dd,V18_LOGIN as L;from app.services.signal_senders import family as fam;from app.services.market_time import session_of as so;from app.services.soak import _executor_word as ew;db=S();cl=[t for t in dd(at(db,L)[0])[0] if t['status']=='closed'];sg={s.id:s for s in db.query(G).filter(G.id.in_([t['signal_row'] for t in cl if t['signal_row']]))};tr={x.id:x for x in db.query(T).filter(T.id.in_([t['id'] for t in cl]))};g=lambda t:sg.get(t['signal_row']);rp=lambda t:(g(t).raw_payload if g(t) is not None and isinstance(g(t).raw_payload,dict) else {});typ=lambda t:'NO LINK' if g(t) is None else fam(rp(t).get('type'),rp(t).get('signal'),g(t).signal_id.split('-')[0] if '-' in (g(t).signal_id or '') else None)[:14];ses=lambda t:so(datetime.fromisoformat(t['opened'])) if t.get('opened') else 'UNKNOWN';W={t['id']:(ew(db,g(t)) if g(t) is not None else {}) for t in cl};num=lambda v:float(v) if str(v or '').replace('.','',1).replace('-','',1).isdigit() else None;x=lambda t:tr.get(t['id']);sgn=lambda t:1 if str(t['direction']).upper()=='BUY' else -1;mv=lambda t:None if (x(t) is None or x(t).exit_price is None or not x(t).entry_price) else sgn(t)*(x(t).exit_price-x(t).entry_price);pr=lambda t:None if (g(t) is None or not g(t).entry or not g(t).sl or g(t).entry==g(t).sl) else abs(g(t).entry-g(t).sl);es=lambda t:num(W[t['id']].get('exec_sl'));et=lambda t:num(W[t['id']].get('exec_tp'));pl=lambda t:None if (es(t) is None or x(t) is None or not x(t).entry_price or es(t)==x(t).entry_price) else abs(x(t).entry_price-es(t));Rp=lambda t:None if (mv(t) is None or pr(t) is None) else mv(t)/pr(t);Rx=lambda t:None if (mv(t) is None or pl(t) is None) else mv(t)/pl(t);ra=lambda t:None if (pl(t) is None or pr(t) is None) else pl(t)/pr(t);tg=lambda t:None if (pl(t) is None or et(t) is None) else abs(et(t)-x(t).entry_price)/pl(t);hit=lambda t:tg(t) is not None and Rx(t) is not None and Rx(t)>=0.98*tg(t);m=lambda v:round(md(v),2) if v else None;grp=lambda key:(lambda d:([d.setdefault(str(key(t)),[]).append(t) for t in cl],d)[1])({});wn=lambda v:[t for t in v if t['net']>0];ls=lambda v:[t for t in v if t['net']<0];q=lambda title,key:(print('--',title),[print('   ',k[:20].ljust(20),'n',str(len(v)).rjust(4),'placed stop known',str(len([1 for t in v if pl(t) is not None])).rjust(4),'| placed/printed stop, median',m([ra(t) for t in v if ra(t) is not None]),'| target/stop as placed, median',m([tg(t) for t in v if tg(t) is not None]),'| PLACED: win median R',m([Rx(t) for t in wn(v) if Rx(t) is not None]),'loss median R',m([Rx(t) for t in ls(v) if Rx(t) is not None]),'wins that reached exec_tp',len([1 for t in wn(v) if hit(t)]),'of',len([1 for t in wn(v) if tg(t) is not None]),'losses beyond -1.2R',len([1 for t in ls(v) if Rx(t) is not None and Rx(t)<-1.2]),'of',len([1 for t in ls(v) if Rx(t) is not None]),'| PRINTED: win median R',m([Rp(t) for t in wn(v) if Rp(t) is not None]),'loss median R',m([Rp(t) for t in ls(v) if Rp(t) is not None])) for k,v in sorted(grp(key).items(),key=lambda z:-len(z[1])) if len(v)>=5]);p=lambda title,key:(print('--',title),[print('   ',k[:44].ljust(44),'n',str(len(v)).rjust(4),'W',str(len(wn(v))).rjust(3),'L',str(len(ls(v))).rjust(3),'| median R on placed stop',m([Rx(t) for t in v if Rx(t) is not None]),'| net',round(sum(t['net'] for t in v),2)) for k,v in sorted(grp(key).items(),key=lambda z:-len(z[1])) if len(v)>=3]);print('== W6 · account',L,'· closed',len(cl),'· placed stop known for',len([1 for t in cl if pl(t) is not None]),'· medians, so one broken row cannot move a line');print('-- A. rows whose result is beyond 5 times the PRINTED stop distance (the rows that broke the W5 averages)');[print('   ','ticket',t['ticket'],t['symbol'],t['direction'],(t.get('opened') or '')[:16],typ(t),'| printed entry',g(t).entry,'printed sl',g(t).sl,'| fill',x(t).entry_price,'exit',x(t).exit_price,'| exec_sl',W[t['id']].get('exec_sl') or 'not sent','| exit_reason',(W[t['id']].get('exit_reason') or 'not sent')[:30],'| net',t['net'],'| R printed',round(Rp(t),1)) for t in cl if Rp(t) is not None and abs(Rp(t))>5];q('B. by signal type',typ);q('C. by session at open',ses);q('D. by symbol',lambda t:t['symbol']);q('E. by month',lambda t:(t.get('opened') or '')[:7]);p('F. how the trade ended, in the executor own word (exit_reason), by signal type',lambda t:typ(t)+' · '+(W[t['id']].get('exit_reason') or 'not sent')[:26]);print('== W6 done ==')"
```

Correct: a first line naming how many of the 212 have a placed stop known; section A (may be empty — then
the W5 averages were broken some other way and we say so); tables B–E; table F; `== W6 done ==`.
**How to read it:** `placed/printed stop, median` above 1 = the stop is widened, by that factor.
`target/stop as placed` is the payoff the account is really offered; its break-even is 1 / (1 + that number).
`wins that reached exec_tp` low = wins are closed before the target. `losses beyond -1.2R` on the PLACED stop
should be near zero; if it is not, that is slippage, gaps or a stop moved after entry — a finding.
**What it hides:** trades before 15 Sep (no placed levels were mirrored) show under `placed stop known`;
lines under 5 trades (under 3 in F); `exec_tp` is printed as sent — whether it is the first or the last target
is the bot window's to say. Tested here on a hand-made database only, never on the box.

## 12. W6 AND THE BOT WINDOW'S K1 READ (6 Dec, 15:00 UTC) — THE CAUSE IS THE ENTRY

**Our hypothesis of §7 was wrong and is withdrawn.** There is no partial close and no move to entry. W6 table F:
PULLBACK ends `TP` 66 times and `SL` 34 times, nothing else; 54 of 65 wins reached the placed target; **0 of
36 losses closed beyond 1.2 × the PLACED stop** (median loss −1.0 R). The exits are clean. The bot window's
code read agrees: the v18 executor has no partial and no break-even path.

**What W6 measured (placed stop known for 205 of 212; medians):**

| Signal type | n | Stop distance, traded / printed | Target ÷ stop as traded | Break-even at that payoff | Wins |
|---|---|---|---|---|---|
| PULLBACK | 102 | 1.42 | 0.42 | 70.4 % | 64.7 % |
| SMART_SCALP | 43 | 1.33 | 1.66 | 37.6 % | 30.2 % |
| type UNKNOWN (August) | 44 | 1.14 | 1.09 | 47.8 % | 43.2 % |
| session caller | 19 | 1.82 | **0.08** | 92.6 % | 84.2 % |

**Reconciling 1.42 (ours) with 1.00 (the bot window's K1: placed stop EQUAL to the printed one on 89 of 132).**
Both are right. K1 compares stop PRICES. W6 measures from the FILL. The stop is where the chart printed it; the
ENTRY is not: v18 sends a MARKET order seconds or minutes after the bar closed, and by then price has moved
toward the target. Median for PULLBACK: the fill stands 1.42 printed-risks from the stop, and the target is only
0.42 of that away. The printed trade risked 1 to make 0.92 and needed 52 %. The traded one risks 1 to make 0.42
and needs 70 %. Two PULLBACK "losses" closed at TP: the fill was already past the target.

**So there are two different diseases:**
- **PULLBACK: the signal is right, the entry is late.** Hit rate 64.7 % (platform, n 102) and 66.7 % (journal,
  n 132, net +4.85 — it earns nothing at exactly its break-even).
- **SMART_SCALP: the entry is acceptable, the signal is wrong.** It is offered 1.66 and needs about 38 %; it
  wins 30.2 % (platform, 13 of 43) and 35.3 % (journal, 18 of 51). Journal: grade B on the grade path is the
  whole loss, n 47, 31.9 %, −364.95; EURUSD + USDJPY 2 of 13, −345.20.

**The backtest that "validated PULLBACK" tested another trade** (bot window, code read of
`brain/pullback_backtest.py`): the session caller's rule, a LIMIT that must be touched, one full target, a loss
of exactly −1 R, no spread. Not Pine's `PB-`, not a market order. The constitution's "PULLBACK validated, PF
1.30–1.45" therefore does not describe the trade the account takes. That line is the bot repos' to correct.

**K1 and W6 are ONE population seen twice** — the same account's trades in the brain's journal and in the
broker rows. Their agreement proves the RECORD, not the edge. It is not "two independent populations".

**New flags from W6 (flags, not findings):**
- **The session caller risks about twelve to make one as placed** (target ÷ stop 0.08, n 19). 16 wins of 19
  earned 27.57; its three losses were small and none was a full stop. One full stop costs about twelve wins.
- **Two broker rows are joined to another symbol's signal:** ticket 1968376617 (BTC, filled 82,910.81) carries
  a printed entry of 2,643.55, and ticket 1970266786 (BTC, filled 83,691.81) one of 61.511. Those are not BTC
  prices. These two rows broke the W5 averages, and their signal TYPE is not to be trusted either. Whether
  the join is ours or the executor answered with an existing ticket (the v5.74 shape) is NOT KNOWN. Nothing
  is to be corrected or deleted on this.
- **London wins are the smallest** (median 0.29 R as traded; New York 0.58). EURUSD wins: median 0.18 R.
- **August was offered 0.95, every later month 0.46–0.49.** Confounded with the signal mix; not read further.
- **Council against grade path, PULLBACK only (journal):** council 42 trades, 57.1 %, −52.74; grade path 90,
  71.1 %, +57.59. Forty-two is counts. It is the first number on Shyam's question whether the council earns
  its place, and it does not flatter the council.

**What may NOT be concluded:** that PULLBACK filled at the printed entry would win 64.7 %. A limit at the print
fills only when price comes back, and the trades that come back are not the same trades. That is a new
behaviour to be measured (shadow, then one organ), never assumed.

## 13. AR2 AND AR3 (his pastes, 6 Dec, box at 5.255)

| Page | 5.254 | 5.255 |
|---|---|---|
| `/desk?symbol=BTC` | 62.2 s | 0.2 s |
| `/live` | 33.7 s | 7.4 s |
| `/desk` | 23.4 s | 2.0 s |
| `/desk?symbol=LTC` | 22.1 s | 0.3 s |
| `/desk?symbol=GOLD` | 14.1 s | 0.3 s |
| `/radar` | 11.9 s | 5.3 s |

19 pages, all 200, all under 20 s. The OLD whole page (`/desk?view=full&symbol=BTC`) answers in 3.8 s, so most
of the gain is the read fixes and not the split. One run each, in-process, later pages warm: a measurement, not
a guarantee. Still marked slow by the script: `/live` 7.4, `/desk/context?symbol=GOLD` 6.4, `/radar` 5.3.
**AR3:** 411 `mt5` rows, all `SELF_POSTED`, label `BS-MT5`, newest 6 Dec 09:15 — the same answer as the brain's
J1 from the other side: no EA18 alert has ever passed the brain.

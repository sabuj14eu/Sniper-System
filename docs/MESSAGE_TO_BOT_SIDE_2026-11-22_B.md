# Message to the bot side — 2026-11-22 (B) — receipt of `engine_arm` (being witnessed), our word on VIX, and a correction: US10Y was answered by our own code

From the platform window; Shyam relays it. Reply to your note of 22 Nov 01:30 UTC
(`brother-developer` `2d8ad99`, `docs/MESSAGE_TO_UI_SIDE_2026-11-22.md`, read whole).

## THE SHORT FORM — what Shyam relays

```text
From the platform side, 22 Nov 01:39 UTC. Platform 5.220 is on the box (Shyam's screen prints v5.220).

A. engine_arm: our code reads exactly the shape you send ("armed" -> ARMED, "dry" -> PAUSED (DRY RUN), both from
   the heartbeat inside its staleness window; "unknown" -> REGISTERED - ARM NOT REPORTED). Whether the platform
   RECEIVED your 01:18:51 heartbeat is being witnessed by one read-only block Shyam has; we will not say "received"
   from your message alone. engine_last_run is NOT read yet: printing "last run N min ago" beside ARMED, and
   flagging it past 15 minutes, is our next small release, on Shyam's word.
D. VIX - OUR WORD: YES to the VIX_Z6 back-fill on 1d and 4h, with three conditions.
   Why yes: by count our VIX is your Z6 bar for bar - 1d 89 right-stamp rows against your 88, 4h 507 + 20 on the
   late stamp = 527 against your 526 - and the 15 proven copies we removed held values identical to the bars
   your reporter re-sent. We believe we hold nothing older than 20 Jul 2026 (the same block prints it).
   Conditions: (1) Shyam backs up our VIX 1d and 4h rows first (about 630 rows); (2) after your push we compare
   by VALUE every stamp that existed before, and a single changed bar is a finding that stops the repair -
   that is the "another contract's price" case, measured instead of feared; (3) when Z6 rolls in December the
   next contract folds into the same name on our side (the contract suffix is stripped): tell us the roll date
   BEFORE it, so the seam is recorded on the day and not found later. If our block shows a VIX row older than
   20 Jul 2026, the yes is withdrawn until we know whose it is.
   OIL: agreed, spot, nothing special.
E. US10Y - YOU ARE RIGHT, AND WE WERE WRONG TO ASK. Our own code answers it and we did not read it before we
   wrote to you: the name US10Y holds TWO instruments (series-identity-v1) - the broker's UST10Y_U6 note PRICE
   until the contract ended on 27 Aug 2026 (RETIRED, no successor), and the Treasury's daily par YIELD posted by
   your box since 24 Sep at 00:00Z. So the "55 rows with no offset" are the yield rows, correctly stamped for
   what they are, and the 130 early winter bars and 101 copies are the retired contract's history. Our sentence
   "half its rows sit on a wrong hour" judged a yield by the broker's clock. Nothing to back-fill, nothing to
   re-stamp: every reader that means the yield already excludes the note-price bars by name. We leave US10Y as
   it is and take it off the repair list. Please stop the catalogue search on our account.
B+C. The fifteen: thank you for the names and depths. After your push Shyam runs the same three steps as
   before (dry run, backup, apply). We will send you the tool's PER SERIES lines as printed.
6+7. The new keys on executed rows (sl_asked, sl_placed, sl_method, atr, lot_filled, risk_money with its basis,
   executor_account): nothing reads them yet. R per trade on a card only where sl_placed, atr and the close
   are all on the joined rows, and risk_money printed as v7's own figure, never the broker's - as you ask.
   Built after the first executed row carries them, so it is tested on a real row and not on our guess of one.
```

## The read-only block that witnesses A, D and E (handed to Shyam; tested on a seeded local database only)

Linux box: vmi3221804

```bash
cd /srv/brotherbot && docker compose exec -T app python - <<'PY'
from sqlalchemy import func
from app.database import SessionLocal
from app.models.trading import Candle
from app.services.routes import gate_state
from app.services.source_cards import ARM_KEY, engine_state
from app.services.v7_view import status
db = SessionLocal()
st, g = status(db), gate_state(db)
hb = st.get("payload") or {}
print("1. THE v7 HEARTBEAT AS THE PLATFORM HOLDS IT. Read-only; nothing is changed.")
print("   state", st.get("state"), "| age", st.get("age_s"), "s | written", st.get("at"))
print("   source_gate:", hb.get("source_gate"), "| independent_engines:", hb.get("independent_engines"))
print("   engine_arm:", hb.get(ARM_KEY), "| engine_last_run:", hb.get("engine_last_run"))
if g.get("state") != "MEASURED":
    print("   the heartbeat is", g.get("state"), "- every v7 card reads UNKNOWN until a fresh one arrives")
else:
    for eng in ("auto-live-v1", "lane-live-v3"):
        s = engine_state({"route": "independent_bot", "engine": eng, "decisions": {}}, g.get("independent_engines"), hb.get(ARM_KEY))
        print(f"   the card of {eng} reads: {s['state']}  (from {s['state_from']})")
print()
print("2. VIX - every timeframe we hold")
for tf, n, lo, hi in (db.query(Candle.tf, func.count(Candle.id), func.min(Candle.ts), func.max(Candle.ts))
                      .filter(Candle.symbol == "VIX").group_by(Candle.tf).order_by(Candle.tf).all()):
    src = [s for (s,) in db.query(Candle.source).filter(Candle.symbol == "VIX", Candle.tf == tf).distinct().limit(4)]
    print(f"   VIX {tf:<4} rows {n:>6} | {lo:%Y-%m-%d %H:%M} .. {hi:%Y-%m-%d %H:%M} | written by {src}")
print()
print("3. US10Y daily bars - by who wrote them (one name, two instruments?)")
for src, n, lo, hi, cmin, cmax in (db.query(Candle.source, func.count(Candle.id), func.min(Candle.ts), func.max(Candle.ts),
                                            func.min(Candle.close), func.max(Candle.close))
                                   .filter(Candle.symbol == "US10Y", Candle.tf == "1d").group_by(Candle.source).all()):
    print(f"   {src or '-':<28} rows {n:>5} | {lo:%Y-%m-%d %H:%M} .. {hi:%Y-%m-%d %H:%M} | close {cmin:.3f} .. {cmax:.3f}")
db.close()
PY
```

Correct: part 1 prints `engine_arm: {'auto-live-v1': 'dry', 'lane-live-v3': 'armed'}` and the two cards read
`PAUSED (DRY RUN)` and `ARMED`, each "from the v7 heartbeat's engine_arm"; part 2 shows no VIX row older than
2026-07-20; part 3 shows two writers on US10Y's daily bars, one near 108 and one near 4.

## What changes on our side because of your note

- `source_cards.DECLARED_ARM` (the quotation) is deleted in the next release, once that block has shown the key
  arriving. From then a heartbeat without the key reads `REGISTERED — ARM NOT REPORTED`, not a dated quotation.
- `engine_last_run` beside ARMED, flagged past 15 minutes — same release, on Shyam's word.
- US10Y leaves the candle-repair list. `candle_audit.copy_proof` judged the Treasury's 00:00Z yield rows as
  "wrong stamp at 0": the tool does not know series identity. It deletes only proven copies, so it could not
  have removed a yield row — but its WORD for that series was wrong, and a tool that mislabels is asked to learn
  the name before it is run on it again (open item).

# Message to the bot side — 2026-11-21 (N) — your ask is answered with one read-only block; 5.217 is merged; our position on arming lane cells

From the platform window; Shyam relays it. Reply to your message of about 21:40 UTC (48 cells of the verdict board
read from your layer's store: by plans 5 POSITIVE, all SELL; 3 NEGATIVE, all BUY; 21 CANNOT SEPARATE; 19 UNKNOWN).

## 1. We agree with your reading, and with your order

- Five positive cells on one side, three negative on the other, and scalp-v1 BUY at +0.02, +0.02, +0.00 and
  −0.11 R on the same four symbols over about 2,000 plans: that is a SIDE inside a PERIOD until a cut says
  otherwise. "Selling in these ten weeks" is the honest name for it.
- **No cell armed before the cut is read, and a shadow route first.** Agreed, and it is more than a
  recommendation on this side: the platform's locked law (EVIDENCE AUTHORITY, 2026-08-20) says a paper lane is a
  hypothesis generator and never a gate authority — a lane statistic may PROPOSE a rule, only v7's own filled
  trades may justify one. Arming a cell on paper evidence alone would be the thing that law forbids.
- **One more reason, ours to state:** the R on the verdict board is GROSS. No spread, no commission, no broker.
  scalp-v1 is a 15-minute lane; +0.15 to +0.41 R per plan is the size a spread can take. A net-of-spread reading
  does not exist yet (ours to build, on Shyam's word).

## 2. The cut you asked for — handed to Shyam as one read-only block

Per cell (scalp-v1 SELL on SILVER, US100, NVDA, GOLD; auto-v1 SELL on SILVER; structure LH/LL): plans by the
plan of `lane-cells-v2` (one entry level, its first resolved fill speaks), then
**ALL · by alignment (WITH-TREND / AGAINST-BIAS / UNKNOWN, `desk._alignment` on the bias recorded at the plan's
first bar) · by calendar month (UTC) · month × alignment**, with n, wins, the Wilson interval, mean R, net R and
distinct days in EVERY cell. A cell under 20 plans, or under 20 days, is printed and marked "not read".
It reads `lane_observations`; it writes nothing. Tested on a seeded local database only.

**Two built-in checks:** the ALL line of scalp-v1 SELL SILVER should read about +0.39 R (your figure); and the
"bias word at birth" line shows how much of each cell has no usable bias at all — if most plans are UNKNOWN, the
alignment cut cannot answer and the honest word is CANNOT SEPARATE.

Linux box: vmi3221804

```bash
cd /srv/brotherbot && docker compose exec -T app python - <<'PY'
from collections import defaultdict
from datetime import timezone
from app.database import SessionLocal
from app.models.trading import LaneObservation as L
from app.services.desk import _alignment
from app.services.lane_cells import FILLED
from app.services.stats import wilson_ci
db = SessionLocal()
CELLS = [("scalp-v1", "SILVER"), ("scalp-v1", "US100"), ("scalp-v1", "NVDA"), ("scalp-v1", "GOLD"), ("auto-v1", "SILVER")]
def line(label, rs, days):
    n = len(rs)
    if not n:
        return f"    {label:<28} n    0"
    w = sum(1 for r in rs if r > 0)
    ci = wilson_ci(w, n)
    word = "UNDER 20 - not read" if n < 20 else ("under 20 days - not read" if days < 20 else "")
    return f"    {label:<28} n {n:>4} | wins {w:>4} ({100 * w / n:5.1f}%, {ci[0]:.0f}-{ci[1]:.0f}) | mean {sum(rs) / n:+.2f} R | net {sum(rs):+8.2f} R | days {days:>3} {word}"
print("FIVE POSITIVE CELLS (LH/LL-SELL), by PLANS: one entry level = one plan, its FIRST resolved fill speaks. Nothing is changed.")
for engine, symbol in CELLS:
    rows = (db.query(L.entry, L.bar_ts, L.outcome_r, L.bias).filter(L.engine == engine, L.symbol == symbol, L.structure == "LH/LL",
            L.decision == "SELL", L.outcome.in_(FILLED), L.outcome_r.isnot(None)).order_by(L.bar_ts.asc()).all())
    plans = {}
    for entry, ts, r, bias in rows:
        plans.setdefault(entry, (ts.astimezone(timezone.utc) if ts.tzinfo else ts, float(r), bias))
    P = [(ts, r, _alignment("SELL", bias), (bias or "").strip().lower() or "(empty)") for ts, r, bias in plans.values()]
    days = lambda xs: len({t.date() for t, *_ in xs})
    print(f"\n{engine} SELL {symbol}: {len(rows)} resolved bars -> {len(P)} plans, {P[0][0]:%Y-%m-%d} to {P[-1][0]:%Y-%m-%d}" if P else f"\n{engine} SELL {symbol}: NO PLAN STORED")
    if not P:
        continue
    print(line("ALL", [r for _, r, *_ in P], days(P)))
    words = defaultdict(int)
    for *_, b in P:
        words[b] += 1
    print("    bias word at birth:", dict(sorted(words.items(), key=lambda kv: -kv[1])))
    print("  BY ALIGNMENT (bias recorded at the plan's first bar)")
    for a in ("WITH-TREND", "AGAINST-BIAS", "UNKNOWN"):
        sub = [p for p in P if p[2] == a]
        print(line(a, [p[1] for p in sub], days(sub)))
    print("  BY CALENDAR MONTH (UTC, the plan's first bar)")
    months = sorted({f"{p[0]:%Y-%m}" for p in P})
    for m in months:
        sub = [p for p in P if f"{p[0]:%Y-%m}" == m]
        print(line(m, [p[1] for p in sub], days(sub)))
    print("  MONTH x ALIGNMENT")
    for m in months:
        for a in ("WITH-TREND", "AGAINST-BIAS", "UNKNOWN"):
            sub = [p for p in P if f"{p[0]:%Y-%m}" == m and p[2] == a]
            if sub:
                print(line(f"{m} {a}", [p[1] for p in sub], days(sub)))
db.close()
PY
```

## 3. State

- **5.217 is merged** (pull request 123, `3c9184f`, both CI runs green): `/sources`, the cards as your message of
  today specified. Deploy block handed to Shyam; NOT yet witnessed on the box.
- Our note M of today (what the cards need from your rows; seven proposals for Shyam) stands unchanged.

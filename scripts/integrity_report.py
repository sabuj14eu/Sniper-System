"""🔎 READ-ONLY: the trade and signal rows `scripts/integrity_readonly.sql` counts but cannot list or judge.

The SQL file compares stored names; the alias map (XAUUSD is GOLD) and the read-time signal flags live in Python.
This prints, and writes NOTHING (the session is rolled back at the end; there is no --apply):

  1. trades linked to a signal of ANOTHER instrument, on canonical names — each row named. The links are NOT
     rewritten: since the symbol guard (services/link_guard) no NEW such link is made; these are history.
  2. trades whose close time is before their open time. Both are PLATFORM RECEIPT times (the reporter sends no
     broker time), so this is an ordering of posts, not of the market.
  3. account-linked trades with a blank ticket (they escape the unique index), and closed trades with a ticket
     and no signal, per account.
  4. signals by integrity flag (services/signal_integrity), with the newest examples.

    cd /srv/brotherbot && docker compose exec -T app python -m scripts.integrity_report
"""
from __future__ import annotations

import argparse
from collections import Counter

from app.database import SessionLocal
from app.models.trading import MT5Account, Signal, Trade
from app.models.user import utcnow
from app.routers.webhooks import canonical_symbol
from app.services.link_guard import same_instrument
from app.services.signal_integrity import flags


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=40, help="rows printed per list (the counts are always whole)")
    args = ap.parse_args(argv)
    db = SessionLocal()
    try:
        now = utcnow()
        print(f"INTEGRITY REPORT — READ-ONLY · {now:%Y-%m-%d %H:%M} UTC · nothing is written")
        login = dict(db.query(MT5Account.id, MT5Account.login).all())

        linked = (db.query(Trade, Signal).join(Signal, Signal.id == Trade.signal_id).order_by(Trade.id).all())
        wrong = [(t, s) for t, s in linked if not same_instrument(t.symbol, s.symbol)]
        alias = [(t, s) for t, s in linked if same_instrument(t.symbol, s.symbol)
                 and (t.symbol or "").upper() != (s.symbol or "").upper() and t.symbol and s.symbol]
        print(f"\n1. trades linked to a signal of ANOTHER instrument (canonical names): {len(wrong)} of {len(linked)} linked")
        for t, s in wrong[:args.limit]:
            print(f"   trades.id {t.id} ticket {t.ticket or '(blank)'} account row #{t.account_id} "
                  f"{t.symbol} ({canonical_symbol(t.symbol or '')}) {t.direction} {t.status} -> signal {s.signal_id!r} "
                  f"{s.system} {s.symbol} {s.direction}")
        print(f"   same instrument under another stored name (NOT a fault; the SQL's Q05f counts them): {len(alias)}")

        back = (db.query(Trade).filter(Trade.close_time.isnot(None), Trade.close_time < Trade.open_time)
                .order_by(Trade.id).all())
        print(f"\n2. trades with close before open (close_time < open_time, STRICTLY; a row with open = close is not "
              f"in this list) (platform receipt times): {len(back)}")
        for t in back[:args.limit]:
            print(f"   trades.id {t.id} ticket {t.ticket or '(blank)'} account row #{t.account_id} {t.symbol} "
                  f"open {t.open_time:%Y-%m-%d %H:%M:%S} close {t.close_time:%Y-%m-%d %H:%M:%S}")

        same = db.query(Trade).filter(Trade.close_time.isnot(None), Trade.close_time == Trade.open_time).count()
        print(f"   INFO: trades with close_time EQUAL to open_time (not 'before'; listed in neither): {same}")

        blank = db.query(Trade).filter(Trade.account_id.isnot(None), Trade.ticket == "").count()
        print(f"\n3. account-linked trades with a blank ticket: {blank}")
        loose = Counter(a for (a,) in db.query(Trade.account_id).filter(Trade.status == "closed", Trade.ticket != "",
                                                                         Trade.signal_id.is_(None)))
        print(f"   closed with a ticket and no signal: {sum(loose.values())}")
        for acc_id, n in sorted(loose.items(), key=lambda kv: (kv[0] is None, kv[0])):
            print(f"     account row #{acc_id} login {login.get(acc_id, '?')}: {n}")

        counts, examples, total = Counter(), {}, 0
        q = db.query(Signal).order_by(Signal.id.desc()).yield_per(2000)
        for s in q:
            total += 1
            for f in flags(s, now):
                counts[f] += 1
                examples.setdefault(f, [])
                if len(examples[f]) < 5:
                    examples[f].append(f"{s.signal_id!r} {s.system} {s.symbol or '(blank)'}")
        print(f"\n4. signals by integrity flag (read-time; {total} signals read; a row can carry several):")
        for f in ("FUTURE_DATED", "SENDER_CLOCK_SKEW", "STOP_WRONG_SIDE", "BLANK_SYMBOL", "BLANK_DIRECTION"):
            print(f"   {f:<18} {counts[f]:>7}" + (f"   newest: {'; '.join(examples[f])}" if counts[f] else ""))
        print("\nNothing was changed.")
        return 0
    finally:
        db.rollback()
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())

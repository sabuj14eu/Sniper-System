"""v5.136 — pull the official macro series (FRED) by hand and print the receipt.

Linux box: cd /srv/brotherbot && docker compose exec -T app python -m scripts.macro_pull --all

v5.272 — a bare run takes the CHUNK least-recently-read series (10 of 31), which is the sweeper's
rotation and not "everything": on the day of a release the series that mattered could be in the
other 21. `--all` takes every registered series in one run; `--only CPIAUCSL,CPILFESL` the named
ones. Every line ends with the newest period the STORE holds for that series — the receiver's
word, not the sender's ("a push is not delivered until the receiver says what it stored").
"""
from __future__ import annotations

import argparse

from app.database import SessionLocal
from app.services.macro_sources import all_fred_ids, newest_period, pull_all


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scripts.macro_pull")
    ap.add_argument("--all", action="store_true", help="every registered series, not the rotation's chunk")
    ap.add_argument("--only", default="", help="comma-separated FRED ids")
    args = ap.parse_args(argv)
    only = [x.strip().upper() for x in args.only.split(",") if x.strip()] or None
    known = {f for f, _fr, _lb in all_fred_ids()}
    if only and not set(only) <= known:
        print(f"not registered: {', '.join(sorted(set(only) - known))}")
        return 2
    db = SessionLocal()
    try:
        res = pull_all(db, only=only, chunk=len(known) if (args.all and not only) else None)
        rc = res["receipt"]
        print(f"macro sources: {rc['ok']}/{rc['series']} series OK (of {rc['registered']} registered) · "
              f"{rc['new']} new observations · {rc['revised']} revisions")
        for k, v in sorted(res["results"].items()):
            print(f"  {k:16s} {v['state']:18s} {v.get('label', '')} — {v['note']} · newest stored {newest_period(db, k)}")
    finally:
        db.close()
    return 0 if rc["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

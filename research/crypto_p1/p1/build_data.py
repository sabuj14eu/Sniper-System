"""Build the .npy grids from verified zips. Usage: python -I -m p1.build_data spot|um"""
from __future__ import annotations

import json
import os
import sys
import time

from .common import NPY, RAW, SYMBOLS
from .data import build_symbol
from .download import month_list


def main(market: str) -> int:
    with open(os.path.join(RAW, market, "verify.json")) as f:
        ver = json.load(f)
    bad = [r for r in ver["files"] if r["status"] != "OK"]
    if bad:
        print(f"REFUSED: {len(bad)} file(s) of {market} did not verify against their checksum; nothing is built")
        return 2
    have = {(r["symbol"], r["month"]) for r in ver["files"]}
    out = {}
    for sym in SYMBOLS:
        months = [(y, m) for (y, m) in month_list() if (sym, f"{y:04d}-{m:02d}") in have]
        t0 = time.time()
        facts = build_symbol(market, sym, months)
        print(sym, market, "bars", facts["bars"], "missing", facts["missing_between_first_and_last"], "holes", len(facts["holes"]), f"{time.time() - t0:.0f}s", flush=True)
        out[sym] = facts
    with open(os.path.join(NPY, market, "build.json"), "w") as f:
        json.dump(out, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))

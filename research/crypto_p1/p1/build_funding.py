"""USD-M funding-rate history -> numpy (data task only; nothing in P1 analyses it). Usage: python -I -m p1.build_funding"""
from __future__ import annotations

import io
import json
import os
import sys
import zipfile

import numpy as np

from .common import NPY, RAW, SEARCH_START, SYMBOLS, guard_no_holdout
from .download import month_list


def parse_funding_csv(raw: bytes, allow_holdout: bool = False) -> dict:
    """calc_time (ms; microseconds would be detected by magnitude), funding_interval_hours, last_funding_rate. Header row optional.
    calc_time carries a few milliseconds of jitter, so it is floored to the second."""
    skip = 0 if raw[:1].isdigit() else 1
    arr = np.loadtxt(io.StringIO(raw.decode("ascii")), delimiter=",", skiprows=skip, usecols=(0, 1, 2), dtype=np.float64, ndmin=2)
    t = arr[:, 0]
    sec = np.where(t >= 1e14, t // 1_000_000, t // 1000).astype(np.int64)
    guard_no_holdout(sec, allow_holdout)
    return {"t": sec, "interval_h": arr[:, 1], "rate": arr[:, 2]}


def main() -> int:
    with open(os.path.join(RAW, "funding", "verify.json")) as f:
        ver = json.load(f)
    if any(r["status"] != "OK" for r in ver["files"]):
        print("REFUSED: a funding file did not verify")
        return 2
    out = {}
    for sym in SYMBOLS:
        parts = []
        for (y, m) in month_list():
            p = os.path.join(RAW, "funding", sym, f"{sym}-fundingRate-{y:04d}-{m:02d}.zip")
            with zipfile.ZipFile(p) as z:
                names = z.namelist()
                if len(names) != 1:
                    raise ValueError(p)
                parts.append(parse_funding_csv(z.read(names[0])))
        s = {k: np.concatenate([q[k] for q in parts]) for k in ("t", "interval_h", "rate")}
        if np.any(np.diff(s["t"]) <= 0) or s["t"][0] < SEARCH_START:
            raise ValueError(f"{sym}: funding times not strictly increasing or before the search period")
        d = os.path.join(NPY, "funding", sym)
        os.makedirs(d, exist_ok=True)
        for k, v in s.items():
            np.save(os.path.join(d, f"{k}.npy"), v)
        gaps = np.diff(s["t"])
        iv, cnt = np.unique(s["interval_h"], return_counts=True)
        facts = {"symbol": sym, "rows": int(s["t"].size), "first": int(s["t"][0]), "last": int(s["t"][-1]),
                 "interval_hours_counts": {str(float(a)): int(b) for a, b in zip(iv, cnt)},
                 "gap_seconds_counts": {str(int(a)): int(b) for a, b in zip(*np.unique((gaps + 30) // 60 * 60, return_counts=True))},
                 "rate_min": float(s["rate"].min()), "rate_max": float(s["rate"].max())}
        with open(os.path.join(d, "meta.json"), "w") as f:
            json.dump(facts, f)
        out[sym] = facts
        print(sym, facts["rows"], facts["interval_hours_counts"], flush=True)
    with open(os.path.join(NPY, "funding", "build.json"), "w") as f:
        json.dump(out, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Download Binance public-archive monthly zips for the SEARCH period only and verify sha256.

HOLDOUT GUARD: the month list is built from SEARCH_FIRST..SEARCH_LAST (2020-09..2025-08) and
nothing else can be requested: `month_list` raises on any month after 2025-08.

Usage:  python -I p1/download.py spot|um|funding [--copy-from DIR]
Writes data/raw/<market>/<SYM>/<file>.zip, <file>.zip.CHECKSUM and data/raw/<market>/verify.json
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

BASE = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/"
SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
SEARCH_FIRST = (2020, 9)
SEARCH_LAST = (2025, 8)          # last month of the SEARCH period. 2025-09 onward is the FINAL HOLDOUT.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")

PREFIX = {
    "spot": "data/spot/monthly/klines/{sym}/1m/{sym}-1m-{y:04d}-{m:02d}.zip",
    "um": "data/futures/um/monthly/klines/{sym}/1m/{sym}-1m-{y:04d}-{m:02d}.zip",
    "funding": "data/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{y:04d}-{m:02d}.zip",
}


def month_list(first=SEARCH_FIRST, last=SEARCH_LAST, allow_holdout: bool = False):
    if (last > SEARCH_LAST or first > SEARCH_LAST) and not allow_holdout:
        raise RuntimeError("HOLDOUT GUARD: months after 2025-08 are never downloaded unless the one-shot holdout runner asks (allow_holdout=True)")
    out = []
    y, m = first
    while (y, m) <= last:
        out.append((y, m))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def curl(url: str, dest: str, tries: int = 4) -> tuple[bool, str]:
    err = ""
    for k in range(tries):
        tmp = dest + ".part"
        p = subprocess.run(["curl", "-sS", "-f", "-m", "300", "--retry", "2", "-o", tmp, url], capture_output=True, text=True)
        if p.returncode == 0 and os.path.exists(tmp):
            os.replace(tmp, dest)
            return True, ""
        err = (p.stderr or "").strip()[:200]
        if os.path.exists(tmp):
            os.remove(tmp)
        if "404" in err:
            return False, err
        time.sleep(2 + 3 * k)
    return False, err


def fetch_one(market: str, sym: str, y: int, m: int, copy_from: str | None, raw_root: str | None = None, allow_holdout: bool = False) -> dict:
    if (y, m) > SEARCH_LAST and not allow_holdout:
        raise RuntimeError("HOLDOUT GUARD: a month after 2025-08 was requested without allow_holdout=True")
    key = PREFIX[market].format(sym=sym, y=y, m=m)
    name = os.path.basename(key)
    d = os.path.join(raw_root or RAW, market, sym)
    os.makedirs(d, exist_ok=True)
    zpath = os.path.join(d, name)
    cpath = zpath + ".CHECKSUM"
    rec = {"market": market, "symbol": sym, "month": f"{y:04d}-{m:02d}", "file": name, "status": "", "bytes": None, "sha256": None, "expected": None}
    # the checksum is ALWAYS freshly downloaded
    ok, err = curl(BASE + key + ".CHECKSUM", cpath)
    if not ok:
        rec["status"] = "CHECKSUM_DOWNLOAD_FAILED: " + err
        return rec
    with open(cpath) as f:
        parts = f.read().split()
    rec["expected"] = parts[0].lower() if parts else None
    if not os.path.exists(zpath):
        src = os.path.join(copy_from, name) if copy_from else None
        if src and os.path.exists(src) and market == "spot":
            shutil.copyfile(src, zpath)
            rec["copied"] = True
        else:
            ok, err = curl(BASE + key, zpath)
            if not ok:
                rec["status"] = "ZIP_DOWNLOAD_FAILED: " + err
                return rec
    got = sha256_file(zpath)
    if got != rec["expected"] and rec.get("copied"):
        # a copied file that does not match is replaced by a fresh download, once
        os.remove(zpath)
        ok, err = curl(BASE + key, zpath)
        if not ok:
            rec["status"] = "ZIP_DOWNLOAD_FAILED: " + err
            return rec
        rec["copied"] = "mismatch-redownloaded"
        got = sha256_file(zpath)
    rec["sha256"] = got
    rec["bytes"] = os.path.getsize(zpath)
    rec["status"] = "OK" if got == rec["expected"] else "CHECKSUM_MISMATCH"
    return rec


def main(argv):
    market = argv[1]
    copy_from = argv[argv.index("--copy-from") + 1] if "--copy-from" in argv else None
    # P1c (2026-12-26): `--symbols A,B,C` downloads other pairs; their receipt goes to verify_<name>.json (`--verify-name`), so
    # the receipt of the three P1 pairs is never overwritten. The month list and the holdout guard are the same.
    symbols = tuple(argv[argv.index("--symbols") + 1].split(",")) if "--symbols" in argv else SYMBOLS
    vname = ("verify_" + argv[argv.index("--verify-name") + 1] + ".json") if "--verify-name" in argv else "verify.json"
    if symbols != SYMBOLS and vname == "verify.json":
        raise SystemExit("--symbols needs --verify-name: the receipt of the P1 pairs is not overwritten")
    jobs = [(market, s, y, m, copy_from) for s in symbols for (y, m) in month_list()]
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=6) as ex:
        recs = list(ex.map(lambda a: fetch_one(*a), jobs))
    out = os.path.join(RAW, market, vname)
    with open(out, "w") as f:
        json.dump({"market": market, "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "files": recs}, f, indent=1)
    n_ok = sum(r["status"] == "OK" for r in recs)
    bad = [r for r in recs if r["status"] != "OK"]
    print(f"{market}: {n_ok} ok / {len(bad)} not ok of {len(recs)} in {time.time() - t0:.0f}s")
    for r in bad:
        print("  NOT OK", r["symbol"], r["month"], r["status"])
    return 0 if not bad else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))

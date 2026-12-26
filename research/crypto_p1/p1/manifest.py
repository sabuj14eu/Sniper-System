"""Write DATA_MANIFEST.md from the verify.json / build.json files the download and build steps wrote. Usage: python -I -m p1.manifest"""
from __future__ import annotations

import json
import os
import time

from .common import NPY, RAW, ROOT, SYMBOLS, iso


def _load(p):
    with open(p) as f:
        return json.load(f)


def main() -> int:
    L = ["# DATA MANIFEST — P1 offline crypto harness\n",
         f"Written {time.strftime('%Y-%m-%d %H:%M:%SZ', time.gmtime())} by `p1/manifest.py` from the download logs (`data/raw/<market>/verify.json`) and the build logs (`data/npy/<market>/build.json`).",
         "Source: Binance public archive `data.binance.vision`, read through `https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/`. "
         "Every zip was checked against its own freshly downloaded `.CHECKSUM` (sha256).",
         "**Period on disk: months 2020-09 .. 2025-08 only (the SEARCH period). No file of 2025-09 or later was downloaded, opened or computed on. FINAL HOLDOUT 2025-09..2026-11 NOT READ.**\n",
         "A missing minute is listed here and is NaN in the stored grid; it is never filled. \"Expected\" = minutes from 2020-09-01 00:00 UTC to 2025-08-31 23:59 UTC = 2,629,440.\n"]
    L.append("## Checksums\n")
    L.append("| market | files | checksum OK | checksum BAD / failed | total bytes | copied from the local 2024 cache (then verified) |\n|---|---|---|---|---|---|")
    ver = {}
    for market in ("spot", "um", "funding"):
        v = _load(os.path.join(RAW, market, "verify.json"))
        ver[market] = v
        ok = sum(r["status"] == "OK" for r in v["files"])
        L.append(f"| {market} | {len(v['files'])} | {ok} | {len(v['files']) - ok} | {sum(r['bytes'] or 0 for r in v['files']):,} | {sum(1 for r in v['files'] if r.get('copied'))} |")
    L.append("")
    L.append("spot = `data/spot/monthly/klines/<SYM>/1m/`, um = `data/futures/um/monthly/klines/<SYM>/1m/` (USD-M perpetual), funding = `data/futures/um/monthly/fundingRate/<SYM>/`. `metrics` was skipped as instructed.\n")
    for market, title in (("spot", "SPOT 1m klines (used by the P1 studies)"), ("um", "USD-M PERPETUAL 1m klines (used by the PERP pass of every study, reports `*_perp`)")):
        b = _load(os.path.join(NPY, market, "build.json"))
        L.append(f"## {title}\n")
        L.append("| symbol | files | bytes | checksum ok / bad | first bar (UTC) | last bar (UTC) | bars | expected (full period) | missing between first and last | minutes before the first bar | holes |\n|---|---|---|---|---|---|---|---|---|---|---|")
        for sym in SYMBOLS:
            f = b[sym]
            fs = [r for r in ver[market]["files"] if r["symbol"] == sym]
            ok = sum(r["status"] == "OK" for r in fs)
            L.append(f"| {sym} | {len(fs)} | {sum(r['bytes'] or 0 for r in fs):,} | {ok} / {len(fs) - ok} | {iso(f['first_bar'])} | {iso(f['last_bar'])} | {f['bars']:,} | {f['expected_full_search_period']:,} | "
                     f"{f['missing_between_first_and_last']:,} | {f['minutes_before_first_bar']:,} | {len(f['holes'])} |")
        L.append("")
        L.append("Hole list (start UTC, length in minutes):\n")
        for sym in SYMBOLS:
            hs = b[sym]["holes"]
            L.append(f"- **{sym}** ({len(hs)} holes, {sum(n for _, n in hs):,} minutes): " + ("; ".join(f"{iso(a)} × {n}" for a, n in hs) if hs else "none"))
        L.append("")
        if market == "spot":
            common = set(map(tuple, b[SYMBOLS[0]]["holes"]))
            starts = [set(a for a, _ in b[s]["holes"]) for s in SYMBOLS]
            same_start = set.intersection(*[set((a // 3600) for a in st) for st in starts])
            L.append(f"All three pairs have a hole starting in the same hour {len(same_start)} times (the exchange itself was not trading); "
                     f"SOLUSDT has one extra single missing minute (2023-02-14 16:39). The plan (section 3) named seven holes from hourly bars of 2021–2023; "
                     "the 1m files show three more in 2020-11 / 2020-12 (before the plan's sample began).\n")
        else:
            L.append("SOLUSDT perpetual: the first bar is 2020-09-14 07:00 (the contract's first archive minute; the minutes before it are \"not listed yet\", not holes). "
                     "Its two holes are whole UTC days absent from the monthly archive files. WHY they are absent (exchange outage or an archive defect) is NOT KNOWN.\n")
    fb = _load(os.path.join(NPY, "funding", "build.json"))
    L.append("## USD-M funding rate (charged at these timestamps in the PERP pass)\n")
    L.append("| symbol | files | bytes | checksum ok / bad | rows | first (UTC) | last (UTC) | interval hours: rows | spacing seconds: count | rate min | rate max |\n|---|---|---|---|---|---|---|---|---|---|---|")
    for sym in SYMBOLS:
        f = fb[sym]
        fs = [r for r in ver["funding"]["files"] if r["symbol"] == sym]
        ok = sum(r["status"] == "OK" for r in fs)
        L.append(f"| {sym} | {len(fs)} | {sum(r['bytes'] or 0 for r in fs):,} | {ok} / {len(fs) - ok} | {f['rows']:,} | {iso(f['first'])} | {iso(f['last'])} | "
                 f"{', '.join(f'{k}: {v}' for k, v in f['interval_hours_counts'].items())} | {', '.join(f'{k}: {v}' for k, v in f['gap_seconds_counts'].items())} | {f['rate_min']:.6f} | {f['rate_max']:.6f} |")
    L.append("")
    L.append("Funding `calc_time` carries a few milliseconds of jitter in the files; it is floored to the second. Expected rows at 8 h spacing over the period: 5,478 (1,826 days × 3).\n")
    agg = os.path.join(ROOT, "data", "raw", "aggtrades", "verify.json")
    if os.path.exists(agg):
        with open(agg) as f:
            av = json.load(f)
        files = av["files"]
        L.append("## SPOT aggTrades, a small declared sample (volume study, `reports/volume.md`)\n")
        L.append(f"Downloaded {av['generated_utc']} by `p1/volume_study.py vp-download` from `data/spot/daily/aggTrades/<SYM>/`. The days were declared in `p1/config.json` (`volume_study.sample_days`) "
                 f"and in `RUNLOG.md` BEFORE any of them was read: the 15th of January and of July, 2021 to 2025, for each of the three pairs. "
                 f"**{len(files)} files, {sum(1 for x in files if x['status'] == 'OK')} checksum OK, {sum(1 for x in files if x['status'] != 'OK')} bad, {av['total_bytes']:,} bytes** "
                 f"(declared cap {av['cap_bytes']:,}). Used ONLY to measure the error of the 1m-bar volume profile; no study trades on them. Every day lies inside the SEARCH period.\n")
        L.append("| pair | days | bytes |\n|---|---|---|")
        for sym in sorted({x["symbol"] for x in files}):
            fs = [x for x in files if x["symbol"] == sym]
            L.append(f"| {sym} | {', '.join(x['day'] for x in fs)} | {sum(x['bytes'] for x in fs):,} |")
        L.append("")
    p1c_v, p1c_b = os.path.join(RAW, "spot", "verify_p1c.json"), os.path.join(NPY, "spot", "build_p1c.json")
    if os.path.exists(p1c_v) and os.path.exists(p1c_b):
        pv, pb = _load(p1c_v), _load(p1c_b)
        files = pv["files"]
        L.append("## P1c — SPOT 1m klines of the twelve replication assets (`P1C_PROTOCOL.md`, reports `p1c_*`)\n")
        L.append(f"Downloaded {pv['generated_utc']} by `python -m p1.download spot --symbols … --verify-name p1c` from `data/spot/monthly/klines/<SYM>/1m/`, the same months as above "
                 f"(2020-09 .. 2025-08, the downloader cannot ask for a later one). The assets were fixed in the protocol (written {pb['protocol']}) BEFORE any of these files was downloaded. "
                 f"**{len(files)} files, {sum(1 for x in files if x['status'] == 'OK')} checksum OK, {sum(1 for x in files if x['status'] != 'OK')} bad, "
                 f"{sum(x['bytes'] or 0 for x in files):,} bytes.** Grids built {pb['generated_utc']}. Dropped: "
                 + ("; ".join(f"{k} — {v}" for k, v in pb["dropped"].items()) or "none") + ".\n")
        L.append("| symbol | files | bytes | checksum ok / bad | first bar (UTC) | last bar (UTC) | bars | expected (full period) | missing between first and last | minutes before the first bar | holes |\n|---|---|---|---|---|---|---|---|---|---|---|")
        for sym, b in pb["built"].items():
            fs = [r for r in files if r["symbol"] == sym]
            ok = sum(r["status"] == "OK" for r in fs)
            L.append(f"| {sym} | {len(fs)} | {sum(r['bytes'] or 0 for r in fs):,} | {ok} / {len(fs) - ok} | {iso(b['first_bar'])} | {iso(b['last_bar'])} | {b['bars']:,} | "
                     f"{b['expected_full_search_period']:,} | {b['missing_between_first_and_last']:,} | {b['minutes_before_first_bar']:,} | {len(b['holes'])} |")
        L.append("")
        L.append("Hole list (start UTC, length in minutes):\n")
        for sym, b in pb["built"].items():
            L.append(f"- **{sym}** ({len(b['holes'])} holes, {sum(n for _, n in b['holes']):,} minutes): " + "; ".join(f"{iso(a)} × {n}" for a, n in b["holes"]))
        L.append("")
        L.append("Per-file sha256, size and status: `data/raw/spot/verify_p1c.json`; build facts: `data/npy/spot/build_p1c.json`. No PERP, funding or trade-level file was downloaded for these assets.\n")
    L.append("## Format notes (asserted at load)\n")
    L.append("- kline columns: open_time, open, high, low, close, volume, close_time, quote_volume, n_trades, taker_buy_base, taker_buy_quote, ignore.")
    L.append("- open_time is milliseconds, and MICROSECONDS in the spot files from 2025-01 on: detected by magnitude and normalised to seconds; a header row (present in the futures files) is detected and skipped.")
    L.append("- asserted for every symbol: timestamps strictly increasing, on the 60 s grid, high ≥ max(open, close), low ≤ min(open, close), low > 0.")
    L.append("- stored as float64 `.npy` per column on a dense minute grid (`data/npy/<market>/<SYM>/{o,h,l,c,v,qv,nt,tbb,tbq}.npy` + `meta.json`).")
    L.append("- per-file sha256, size and status: `data/raw/<market>/verify.json`.\n")
    with open(os.path.join(ROOT, "DATA_MANIFEST.md"), "w") as f:
        f.write("\n".join(L))
    print("manifest written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Studies 5.3 (Anchored VWAP) and 5.4 (Volume Profile) — MEASUREMENTS on exchange volume. No entry, no plan, no verdict on
an edge: both are levels. SPOT and PERP are two markets and are never mixed.

Fixed before the first run (RUNLOG 2026-12-26, config.json `volume_study`):
  ANCHORED VWAP, calendar anchors (UTC day, week from Monday 00:00 UTC, month), periods without a missing minute only.
    exact       = sum of quote volume / sum of base volume from the anchor, minute by minute (the exchange's own sums).
    terminal    = the Terminal's method (studies._avwap): typical price (h + l + c) / 3 of each M15 bar x its volume.
    measured    : |terminal − exact| in bps of price and in band sigmas, at every M15 close; the share of 1m closes inside the
                  ±1 and ±2 sigma bands (minutes 60.. of the period). sigma here is volume-weighted over MINUTES (each minute at
                  its own average price); the spread of trades inside a minute is not in klines, so the band is slightly narrow.
    NOT DONE    : structure anchors (a confirmed swing), event anchors (halvings, the platform's EconomicEvent table: P1 reads
                  no database; no dated list with a source is in the repository), outage anchors, clicked anchors.
  VOLUME PROFILE, the UTC day, 40 rows over the day's range, traded QUOTE volume:
    approx 1m   = each 1m bar's quote volume spread evenly over that bar's range (plan 5.4), POC / value area 70 % / nodes by
                  the Terminal's own rules (ported; a test compares them with studies.volume_profile).
    exact       = every aggregated trade (archive daily aggTrades) put in the row of its own price.
    measured    : on the sample days declared in config BEFORE any of them was read: the share of the day's volume the
                  approximation puts in the right row, the POC / value-area differences in rows and bps; the same for profiles
                  built from M15 and H1 bars (what a coarser store would give).
Usage: python -m p1.volume_study avwap | vp-download | vp | report
"""
from __future__ import annotations

import calendar
import io
import json
import os
import sys
import time
import zipfile

import numpy as np

from .common import HOLDOUT_START, REPORTS, SEARCH_START, SYMBOLS, TRAIN_END, load_config
from .data import load_1m

VP_ROWS, VP_VALUE_AREA, HVN_F, LVN_F = 40, 70.0, 0.6, 0.35
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGG_RAW = os.path.join(ROOT, "data", "raw", "aggtrades")
BASE = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/"
AGG_KEY = "data/spot/daily/aggTrades/{sym}/{sym}-aggTrades-{d}.zip"


# ------------------------------------------------------------------------------------------------ the profile (ported)
def spread_profile(lo: float, hi: float, bar_l, bar_h, bar_v, rows: int = VP_ROWS) -> np.ndarray:
    """studies.volume_profile's spread: a bar's volume goes evenly over its range; a bar without range goes to one row."""
    h = (hi - lo) / rows
    vol = np.zeros(rows)
    for l_, h_, v in zip(bar_l, bar_h, bar_v):
        if not (v > 0):
            continue
        a, z = min(int((l_ - lo) / h), rows - 1), min(int((h_ - lo) / h), rows - 1)
        rng = h_ - l_
        for r in range(a, z + 1):
            part = 1.0 if rng <= 0 else max(0.0, min(h_, lo + (r + 1) * h) - max(l_, lo + r * h)) / rng
            vol[r] += v * part
    return vol


def exact_profile(lo: float, hi: float, price, quote, rows: int = VP_ROWS) -> np.ndarray:
    h = (hi - lo) / rows
    idx = np.minimum(((price - lo) / h).astype(np.int64), rows - 1)
    return np.bincount(idx, weights=quote, minlength=rows)[:rows]


def profile_stats(vol: np.ndarray) -> dict:
    """POC (largest row, the lower one on a tie), 70 % value area grown from the POC towards the larger neighbour (up on a
    tie), high / low volume nodes — the Terminal's rules."""
    rows = len(vol)
    total = float(vol.sum())
    poc = max(range(rows), key=lambda r: (vol[r], -r))
    a = z = poc
    inside = float(vol[poc])
    while inside < total * VP_VALUE_AREA / 100 and (a > 0 or z < rows - 1):
        up, dn = (vol[z + 1] if z < rows - 1 else -1), (vol[a - 1] if a > 0 else -1)
        if up >= dn:
            z += 1
            inside += float(vol[z])
        else:
            a -= 1
            inside += float(vol[a])
    mx = vol[poc]
    hvn = [r for r in range(1, rows - 1) if r != poc and vol[r] > vol[r - 1] and vol[r] >= vol[r + 1] and vol[r] >= HVN_F * mx]
    lvn = [r for r in range(a + 1, z) if vol[r] < vol[r - 1] and vol[r] <= vol[r + 1] and vol[r] <= LVN_F * mx]
    return {"poc": poc, "val_row": a, "vah_row": z, "hvn": hvn, "lvn": lvn, "total": total}


# ------------------------------------------------------------------------------------------------ anchored VWAP
def avwap_exact(v, qv):
    """(vwap, sigma) minute by minute from the anchor (index 0). NaN until the first traded minute."""
    cv, cq = np.cumsum(v), np.cumsum(qv)
    with np.errstate(all="ignore"):
        p = np.where(v > 0, qv / v, 0.0)
        vw = np.where(cv > 0, cq / cv, np.nan)
        sd = np.sqrt(np.maximum(np.cumsum(v * p * p) / cv - vw * vw, 0.0))
    return vw, sd


def avwap_terminal(h, l, c, v):
    """studies._avwap on bars: typical price x volume."""
    tp = (h + l + c) / 3.0
    cv = np.cumsum(v)
    with np.errstate(all="ignore"):
        return np.where(cv > 0, np.cumsum(tp * v) / cv, np.nan)


def _periods(kind: str, t0: int, n: int) -> list[tuple[int, int]]:
    """[(first minute, one past the last)] of every whole period inside the grid."""
    out = []
    if kind == "day":
        return [(a, a + 1440) for a in range(0, n - 1439, 1440)]
    if kind == "week":
        first = ((345600 - t0) // 60) % 10080                # 1970-01-05 was a Monday
        return [(a, a + 10080) for a in range(first, n - 10079, 10080)]
    y, m = time.gmtime(t0)[:2]
    while True:
        a = (calendar.timegm((y, m, 1, 0, 0, 0)) - t0) // 60
        y2, m2 = (y + 1, 1) if m == 12 else (y, m + 1)
        b = (calendar.timegm((y2, m2, 1, 0, 0, 0)) - t0) // 60
        if b > n:
            return out
        if a >= 0:
            out.append((a, b))
        y, m = y2, m2


def avwap_measure(market: str) -> dict:
    res = {}
    K = 15
    for s in SYMBOLS:
        m1 = load_1m(s, market)
        res[s] = {}
        for kind in ("day", "week", "month"):
            seg = {"TRAIN": {"e": [], "es": [], "in1": 0, "in2": 0, "nmin": 0, "periods": 0}, "VALIDATE": {"e": [], "es": [], "in1": 0, "in2": 0, "nmin": 0, "periods": 0}}
            skipped = 0
            for a, b in _periods(kind, m1.t0, m1.n):
                if not m1.present[a:b].all():
                    skipped += 1
                    continue
                S = seg["TRAIN" if m1.t0 + 60 * a < TRAIN_END else "VALIDATE"]
                v, qv = m1.v[a:b], m1.qv[a:b]
                vw, sd = avwap_exact(v, qv)
                nb = (b - a) // K
                H = m1.h[a:b].reshape(nb, K).max(axis=1)
                L = m1.l[a:b].reshape(nb, K).min(axis=1)
                C = m1.c[a:b].reshape(nb, K)[:, -1]
                V = v.reshape(nb, K).sum(axis=1)
                tv = avwap_terminal(H, L, C, V)
                ex, sx = vw[K - 1::K], sd[K - 1::K]
                ok = np.isfinite(tv) & np.isfinite(ex)
                err = np.abs(tv[ok] - ex[ok]) / ex[ok] * 1e4
                S["e"].append(err)
                with np.errstate(all="ignore"):
                    es = np.abs(tv[ok] - ex[ok]) / sx[ok]
                S["es"].append(es[np.isfinite(es)])
                c = m1.c[a + 60:b]
                w, d = vw[60:], sd[60:]
                good = np.isfinite(w) & (d > 0)
                S["in1"] += int((np.abs(c - w)[good] <= d[good]).sum())
                S["in2"] += int((np.abs(c - w)[good] <= 2 * d[good]).sum())
                S["nmin"] += int(good.sum())
                S["periods"] += 1
            out = {"periods_skipped_for_a_missing_minute": skipped}
            for name, S in seg.items():
                e = np.concatenate(S["e"]) if S["e"] else np.array([])
                es = np.concatenate(S["es"]) if S["es"] else np.array([])
                out[name] = {"periods": S["periods"], "m15_closes": int(e.size),
                             "abs_err_bps": {"median": float(np.median(e)), "p95": float(np.percentile(e, 95)), "max": float(e.max())} if e.size else None,
                             "abs_err_sigmas": {"median": float(np.median(es)), "p95": float(np.percentile(es, 95))} if es.size else None,
                             "minutes": S["nmin"], "inside_1_sigma": S["in1"] / S["nmin"] if S["nmin"] else None, "inside_2_sigma": S["in2"] / S["nmin"] if S["nmin"] else None}
            res[s][kind] = out
    return res


# ------------------------------------------------------------------------------------------------ aggTrades (sample days)
def _day_bounds(d: str) -> tuple[int, int]:
    a = calendar.timegm(time.strptime(d, "%Y-%m-%d"))
    if not (SEARCH_START <= a and a + 86400 <= HOLDOUT_START):
        raise RuntimeError("HOLDOUT GUARD: a sample day outside the SEARCH period (2020-09-01 .. 2025-08-31) is never read")
    return a, a + 86400


def vp_download() -> int:
    from .download import curl, sha256_file
    cfg = load_config()["volume_study"]
    cap = int(cfg["aggtrades_cap_bytes"])
    recs, total = [], 0
    for d in cfg["sample_days"]:
        _day_bounds(d)
        for s in SYMBOLS:
            key = AGG_KEY.format(sym=s, d=d)
            dest = os.path.join(AGG_RAW, s)
            os.makedirs(dest, exist_ok=True)
            z = os.path.join(dest, os.path.basename(key))
            rec = {"symbol": s, "day": d, "file": os.path.basename(key)}
            if total >= cap:
                rec["status"] = "NOT DOWNLOADED: the declared byte cap was reached"
                recs.append(rec)
                continue
            ok, err = curl(BASE + key + ".CHECKSUM", z + ".CHECKSUM")
            if not ok:
                rec["status"] = "CHECKSUM_DOWNLOAD_FAILED: " + err
                recs.append(rec)
                continue
            exp = open(z + ".CHECKSUM").read().split()[0].lower()
            if not os.path.exists(z):
                ok, err = curl(BASE + key, z)
                if not ok:
                    rec["status"] = "ZIP_DOWNLOAD_FAILED: " + err
                    recs.append(rec)
                    continue
            got = sha256_file(z)
            rec.update(bytes=os.path.getsize(z), sha256=got, expected=exp, status="OK" if got == exp else "CHECKSUM_MISMATCH")
            total += rec["bytes"]
            recs.append(rec)
            print(s, d, rec["status"], rec["bytes"], flush=True)
    with open(os.path.join(AGG_RAW, "verify.json"), "w") as f:
        json.dump({"generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "total_bytes": total, "cap_bytes": cap, "files": recs}, f, indent=1)
    bad = [r for r in recs if r["status"] != "OK"]
    print(f"aggTrades: {len(recs) - len(bad)} ok / {len(bad)} not ok, {total / 1e9:.2f} GB")
    return 0 if not bad else 2


def read_aggtrades(zpath: str, day: str):
    """(price, quantity) of every aggregated trade of the file; the timestamps are checked to lie inside the UTC day."""
    a, b = _day_bounds(day)
    with zipfile.ZipFile(zpath) as zf:
        names = zf.namelist()
        if len(names) != 1:
            raise ValueError("one CSV expected in " + zpath)
        raw = zf.read(names[0])
    skip = 0 if raw[:1].isdigit() else 1                     # futures files carry a header line, spot files do not
    arr = np.loadtxt(io.BytesIO(raw), delimiter=",", usecols=(1, 2, 5), skiprows=skip, dtype=np.float64)
    ts = arr[:, 2]
    ts = ts / (1e6 if ts[0] > 1e14 else 1e3)                 # microseconds since 2025 on SPOT, milliseconds before
    if ts.min() < a or ts.max() >= b:
        raise ValueError(f"{zpath}: a trade outside its UTC day")
    return arr[:, 0], arr[:, 1]


def _agg(m1, a: int, k: int):
    n = 1440 // k
    H = m1.h[a:a + 1440].reshape(n, k).max(axis=1)
    L = m1.l[a:a + 1440].reshape(n, k).min(axis=1)
    Q = m1.qv[a:a + 1440].reshape(n, k).sum(axis=1)
    return L, H, Q


def vp_measure() -> dict:
    cfg = load_config()["volume_study"]
    ver = {(r["symbol"], r["day"]): r for r in json.load(open(os.path.join(AGG_RAW, "verify.json")))["files"]}
    rows = []
    for s in SYMBOLS:
        m1 = load_1m(s, "spot")
        for d in cfg["sample_days"]:
            v = ver.get((s, d))
            row = {"symbol": s, "day": d}
            if not v or v["status"] != "OK":
                row["state"] = "NOT AVAILABLE: " + (v["status"] if v else "not downloaded")
                rows.append(row)
                continue
            t_a, _ = _day_bounds(d)
            a = (t_a - m1.t0) // 60
            if not m1.present[a:a + 1440].all():
                row["state"] = "NOT AVAILABLE: the day has a missing minute in the 1m store"
                rows.append(row)
                continue
            price, qty = read_aggtrades(os.path.join(AGG_RAW, s, v["file"]), d)
            quote = price * qty
            lo, hi = float(m1.l[a:a + 1440].min()), float(m1.h[a:a + 1440].max())
            ex = exact_profile(lo, hi, price, quote)
            se = profile_stats(ex)
            hrow = (hi - lo) / VP_ROWS
            row.update(state="OK", trades=int(price.size), low=lo, high=hi, row_height_bps=1e4 * hrow / ((lo + hi) / 2),
                       kline_quote_volume=float(m1.qv[a:a + 1440].sum()), trades_quote_volume=float(quote.sum()),
                       range_matches=bool(abs(price.min() - lo) < 1e-9 * lo and abs(price.max() - hi) < 1e-9 * hi),
                       exact={"poc": se["poc"], "val_row": se["val_row"], "vah_row": se["vah_row"], "hvn": se["hvn"], "lvn": se["lvn"]}, methods={})
            pe = ex / ex.sum()
            for name, k in (("1m", 1), ("M15", 15), ("H1", 60)):
                L, H, Q = _agg(m1, a, k)
                ap = spread_profile(lo, hi, L, H, Q)
                sa = profile_stats(ap)
                pa = ap / ap.sum()
                row["methods"][name] = {"volume_in_the_right_row": float(1 - 0.5 * np.abs(pe - pa).sum()), "poc_rows_off": int(abs(sa["poc"] - se["poc"])),
                                        "vah_rows_off": int(abs(sa["vah_row"] - se["vah_row"])), "val_rows_off": int(abs(sa["val_row"] - se["val_row"])),
                                        "exact_volume_inside_its_value_area": float(pe[sa["val_row"]:sa["vah_row"] + 1].sum()),
                                        "hvn": sa["hvn"], "lvn": sa["lvn"], "hvn_same": sorted(sa["hvn"]) == sorted(se["hvn"]), "lvn_same": sorted(sa["lvn"]) == sorted(se["lvn"])}
            rows.append(row)
            print(s, d, "ok", price.size, "trades", flush=True)
    return {"sample_days": cfg["sample_days"], "rows": rows}


def main(argv) -> int:
    cmd = argv[0] if argv else ""
    out = os.path.join(REPORTS, "volume.json")
    rep = json.load(open(out)) if os.path.exists(out) else {"study": "volume", "version": "p1-volume-v1", "holdout": "FINAL HOLDOUT 2025-09..2026-11 NOT READ"}
    if cmd == "vp-download":
        return vp_download()
    if cmd == "avwap":
        rep["avwap"] = {"SPOT": avwap_measure("spot"), "PERP": avwap_measure("um")}
    elif cmd == "vp":
        rep["vp"] = vp_measure()
        rep["vp"]["aggtrades_verify"] = json.load(open(os.path.join(AGG_RAW, "verify.json")))
    elif cmd != "report":
        raise SystemExit("avwap | vp-download | vp | report")
    rep["generated_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    os.makedirs(REPORTS, exist_ok=True)
    with open(out, "w") as f:
        json.dump(rep, f, indent=1)
    write_md(rep, os.path.join(REPORTS, "volume.md"))
    print("volume:", cmd, "written")
    return 0


def write_md(rep: dict, path: str) -> None:
    L = []
    A = L.append
    pc = lambda x: "—" if x is None else f"{100 * x:.1f} %"        # noqa: E731
    A("# Anchored VWAP (plan 5.3) and Volume Profile (plan 5.4) — P1 offline report\n")
    A(f"Generated {rep['generated_utc']} · version `{rep['version']}` · venue Binance · source data.binance.vision 1m klines (SPOT and USD-M PERP, apart) and SPOT daily aggTrades (sample days). **{rep['holdout']}.**")
    A("RESEARCH — NON-EXECUTABLE. MEASUREMENTS: both studies are levels, not setups. No entry, no R, no verdict on an edge. Every number is read from `reports/volume.json`.\n")
    A("## 1. Suitable for crypto?\n")
    A("**Yes, on exchange volume only.** Binance klines carry traded base and quote volume, so the anchored VWAP is the exchange's own sum (not an estimate from tick counts) and a profile is traded volume. CFD tick volume is not volume: refused, as in the plan.\n")
    A("## 2. Required data source\n")
    A("1m klines with base and quote volume (in the store). For the profile's exact reference: trade-level data (daily aggTrades), read here on the declared sample days only.\n")
    if "avwap" in rep:
        A("## 3. Anchored VWAP: what the Terminal's method costs against the exact one\n")
        A("**exact** = quote volume / base volume summed from the anchor, per minute. **Terminal method** = typical price (h + l + c) / 3 of each M15 bar x its volume. "
          "Error at every M15 close, in bps of price and in band sigmas. Band coverage = the share of 1m closes inside the ±1 / ±2 sigma bands from minute 60 of the period "
          "(sigma is volume-weighted over minutes; the spread of trades inside a minute is not in klines, so the band is slightly narrow). Periods with a missing minute are left out.\n")
        for mk in ("SPOT", "PERP"):
            A(f"### {mk}\n")
            A("| asset | anchor | segment | periods | left out (missing minute) | \\|error\\| bps median / p95 / max | \\|error\\| in sigmas median / p95 | closes inside ±1 sigma | inside ±2 sigma |\n|---|---|---|---|---|---|---|---|---|")
            for s in SYMBOLS:
                for kind in ("day", "week", "month"):
                    x = rep["avwap"][mk][s][kind]
                    for seg in ("TRAIN", "VALIDATE"):
                        r = x[seg]
                        e, es = r["abs_err_bps"], r["abs_err_sigmas"]
                        A(f"| {s[:3]} | UTC {kind} | {seg} | {r['periods']} | {x['periods_skipped_for_a_missing_minute']} | "
                          + (f"{e['median']:.2f} / {e['p95']:.2f} / {e['max']:.1f}" if e else "—") + " | " + (f"{es['median']:.3f} / {es['p95']:.3f}" if es else "—")
                          + f" | {pc(r['inside_1_sigma'])} | {pc(r['inside_2_sigma'])} |")
            A("")
        A("**NOT DONE:** structure anchors (a confirmed swing), event anchors (halvings; the platform's economic calendar is a database P1 does not read, and no dated list with a source is in the repository), outage anchors, clicked anchors. "
          "An anchor older than the stored candles stays NOT AVAILABLE.\n")
    if "vp" in rep:
        vp = rep["vp"]
        ver = vp.get("aggtrades_verify", {})
        A("## 4. Volume Profile: the 1m-bar spread method against trade-level data\n")
        A(f"UTC-day profile, {VP_ROWS} rows over the day's range, traded QUOTE volume (USDT), SPOT. **exact** = every aggregated trade in the row of its own price. "
          "**approximation** = each bar's quote volume spread evenly over that bar's range. Sample days declared before any was read: " + ", ".join(vp["sample_days"])
          + f" (x 3 pairs; {ver.get('total_bytes', 0) / 1e9:.2f} GB of aggTrades, every zip verified against the archive's sha256; cap declared {ver.get('cap_bytes', 0) / 1e9:.0f} GB).\n")
        ok = [r for r in vp["rows"] if r["state"] == "OK"]
        A("### 4.1 Summary over the sample days\n")
        A("| built from | days | volume in the right row: median / worst | POC same row | POC off by > 1 row | value-area high off (rows) median / max | value-area low off median / max | exact volume inside the approximated value area: median | HVN list identical | LVN list identical |\n|---|---|---|---|---|---|---|---|---|---|")
        for name in ("1m", "M15", "H1"):
            m = [r["methods"][name] for r in ok]
            if not m:
                continue
            ov = np.array([x["volume_in_the_right_row"] for x in m])
            po = np.array([x["poc_rows_off"] for x in m])
            vh = np.array([x["vah_rows_off"] for x in m])
            vl = np.array([x["val_rows_off"] for x in m])
            ins = np.array([x["exact_volume_inside_its_value_area"] for x in m])
            A(f"| {name} bars | {len(m)} | {pc(float(np.median(ov)))} / {pc(float(ov.min()))} | {int((po == 0).sum())} of {len(m)} | {int((po > 1).sum())} | {np.median(vh):.0f} / {vh.max()} | {np.median(vl):.0f} / {vl.max()} | "
              f"{pc(float(np.median(ins)))} | {sum(x['hvn_same'] for x in m)} of {len(m)} | {sum(x['lvn_same'] for x in m)} of {len(m)} |")
        A("")
        A("### 4.2 Every sample day (built from 1m bars)\n")
        A("| asset | day | trades | row height (bps) | klines' and trades' quote volume agree | day range agrees | volume in the right row | POC rows off | VAH rows off | VAL rows off |\n|---|---|---|---|---|---|---|---|---|---|")
        for r in vp["rows"]:
            if r["state"] != "OK":
                A(f"| {r['symbol'][:3]} | {r['day']} | {r['state']} | | | | | | | |")
                continue
            m = r["methods"]["1m"]
            same = abs(r["kline_quote_volume"] - r["trades_quote_volume"]) <= 1e-6 * r["kline_quote_volume"]
            A(f"| {r['symbol'][:3]} | {r['day']} | {r['trades']} | {r['row_height_bps']:.1f} | {'yes' if same else 'NO: ' + format(r['trades_quote_volume'] / r['kline_quote_volume'] - 1, '+.2e')} | {'yes' if r['range_matches'] else 'NO'} | "
              f"{pc(m['volume_in_the_right_row'])} | {m['poc_rows_off']} | {m['vah_rows_off']} | {m['val_rows_off']} |")
        A("")
    A("## 5. Known limits\n")
    A("- One venue; SPOT and PERP are separate (the profile comparison was made on SPOT only).\n"
      "- The sample is " + (str(len([r for r in rep.get('vp', {}).get('rows', []) if r['state'] == 'OK'])) if "vp" in rep else "0") + " pair-days, chosen by the calendar before reading (the 15th of January and July); it is not a random sample and says nothing certain about the most violent days.\n"
      "- A profile row here is 1/40 of the day's range; a finer grid would show a larger approximation error.\n"
      "- **The POC is the single largest row.** When two rows are nearly equal, a few per cent of misplaced volume moves it across the profile (the worst day in 4.2), and the value area, grown from the POC, moves with it. "
      "Volume in the right row stays high on such a day: the profile is nearly right and its headline level is not.\n"
      "- The VWAP band uses per-minute average prices; the true trade-level band is a little wider.\n- 2025-09 onward was not read.\n")
    A("## 6. Verdict\n")
    A("**MEASUREMENT — no verdict on an edge.** Both are levels with no entry; whether a level is worth drawing is a display decision, and the numbers above say how exact it would be.\n")
    A(f"**{rep['holdout']}**\n")
    with open(path, "w") as fh:
        fh.write("\n".join(L))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

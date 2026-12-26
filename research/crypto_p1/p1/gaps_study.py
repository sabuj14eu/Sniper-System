"""Study 5.8 — GAPS as a HOLE CLASSIFIER (plan 5.8). A MEASUREMENT: no entry, no plan, no verdict on an edge.

Fixed before the first run (RUNLOG 2026-12-26):
  * a HOLE = a run of minutes with no bar in the archive, between a pair's first and last bar of the SEARCH period.
  * EXCHANGE HALT   : every minute of the hole is missing on ALL THREE pairs of that market (the hole is cut to the common part).
  * PAIR HOLE       : missing on this pair while at least one other pair has a bar. Cause NOT KNOWN from klines alone
                      (the pair was halted, nobody traded in that minute, or the archive lacks the bar).
  * NOT LISTED YET  : minutes before the pair's first bar in the grid.
  * OUR MISSING DATA cannot occur here: this store IS the archive (every zip checksum-verified). In production it is the
                      difference between the exchange's bars and the platform's table, which P1 does not read.
  * across every hole: the price STEP = open after / close before - 1, and that step in units of the median 1m range of the
    1440 minutes before the hole (the only genuine gap this market has).
  * GAP POPULATION between neighbouring minutes (no hole): |open - previous close| against the median 1m range of the
    PREVIOUS UTC day; counted above 1x, 3x, 10x.
SPOT and PERP are two markets and are classified apart; a last table says which SPOT halts the PERP shared.
Usage: python -m p1.gaps_study  -> reports/gaps.json + gaps.md
"""
from __future__ import annotations

import json
import os
import time

import numpy as np

from .bars import segments
from .common import REPORTS, SYMBOLS, iso
from .data import load_1m

MARKETS = (("spot", "SPOT"), ("um", "PERP"))


def holes_of(m1) -> tuple[list[tuple[int, int]], int]:
    """([(start_idx, length)] between first and last bar, minutes before the first bar)."""
    idx = np.nonzero(m1.present)[0]
    if idx.size == 0:
        return [], m1.n
    first, last = int(idx[0]), int(idx[-1])
    return [(a + first, b - a) for a, b in segments(~m1.present[first:last + 1])], first


def step_across(m1, a: int, n: int) -> dict:
    before, after = a - 1, a + n
    if before < 0 or after >= m1.n or not m1.present[before] or not m1.present[after]:
        return {"step_pct": None, "step_in_median_ranges": None}
    lo = max(0, before - 1439)
    rng = (m1.h[lo:before + 1] - m1.l[lo:before + 1])
    med = float(np.nanmedian(rng)) if np.isfinite(rng).any() else float("nan")
    step = float(m1.o[after] - m1.c[before])
    return {"close_before": float(m1.c[before]), "open_after": float(m1.o[after]), "step_pct": 100.0 * step / float(m1.c[before]),
            "step_in_median_ranges": (abs(step) / med) if med > 0 else None}


def gap_population(m1) -> dict:
    """Neighbouring minutes, both present: |open - previous close| against the median 1m range of the previous UTC day."""
    nd = m1.n // 1440
    rng = (m1.h - m1.l)[:nd * 1440].reshape(nd, 1440)
    with np.errstate(all="ignore"):
        med = np.nanmedian(rng, axis=1)                     # NaN for a day with no bar
    prev_med = np.concatenate(([np.nan], med[:-1]))
    ref = np.repeat(prev_med, 1440)
    o, c, p = m1.o[:nd * 1440], m1.c[:nd * 1440], m1.present[:nd * 1440]
    ok = p[1:] & p[:-1] & np.isfinite(ref[1:]) & (ref[1:] > 0)
    x = np.abs(o[1:] - c[:-1])[ok] / ref[1:][ok]
    # by calendar year of the minute (a thin early market has a tiny median range, so the same step is many "ranges")
    yr = (1970 + (m1.t0 + 60 * (np.nonzero(ok)[0] + 1)) / 31556952.0).astype(int)
    by_year = {}
    for y in np.unique(yr):
        k = yr == y
        by_year[str(int(y))] = {"pairs_compared": int(k.sum()), "above_1x": int((x[k] > 1).sum()), "above_3x": int((x[k] > 3).sum()),
                                "median_range_pct_of_price": float(np.nanmedian(ref[1:][ok][k] / c[:-1][ok][k]) * 100)}
    return {"pairs_compared": int(ok.sum()), "above_1x": int((x > 1).sum()), "above_3x": int((x > 3).sum()), "above_10x": int((x > 10).sum()),
            "largest_in_median_ranges": float(x.max()) if x.size else None, "share_above_1x": float((x > 1).mean()) if x.size else None, "by_year": by_year}


def classify(market: str) -> dict:
    ms = {s: load_1m(s, market) for s in SYMBOLS}
    n = min(m.n for m in ms.values())
    t0 = ms[SYMBOLS[0]].t0
    miss = np.stack([~ms[s].present[:n] for s in SYMBOLS])
    all_missing = miss.all(axis=0)
    out = {"market": market, "pairs": {}, "halts": []}
    for a, b in segments(all_missing):
        row = {"start_utc": iso(t0 + 60 * a), "minutes": b - a, "step": {s: step_across(ms[s], a, b - a) for s in SYMBOLS}}
        # the hole of each pair may be longer than the common part; the step is then not measurable from the common edges
        out["halts"].append(row)
    for si, s in enumerate(SYMBOLS):
        m1 = ms[s]
        holes, lead = holes_of(m1)
        rows = []
        for a, ln in holes:
            common = int(all_missing[a:a + ln].sum())
            kind = "EXCHANGE HALT" if common == ln else ("EXCHANGE HALT + PAIR HOLE" if common else "PAIR HOLE — cause NOT KNOWN")
            rows.append({"start_utc": iso(t0 + 60 * a), "minutes": ln, "minutes_missing_on_all_pairs": common, "class": kind, **step_across(m1, a, ln)})
        kinds = {}
        for r in rows:
            k = kinds.setdefault(r["class"], {"holes": 0, "minutes": 0})
            k["holes"] += 1
            k["minutes"] += r["minutes"]
        out["pairs"][s] = {"not_listed_yet_minutes": lead, "first_bar_utc": iso(t0 + 60 * lead) if lead < m1.n else None, "holes": rows, "by_class": kinds,
                           "missing_minutes": int(sum(r["minutes"] for r in rows)), "gap_population": gap_population(m1)}
    return out


def main() -> int:
    t = time.time()
    res = {"study": "gaps", "version": "p1-gaps-v1", "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "search_period": "2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC", "holdout": "FINAL HOLDOUT 2025-09..2026-11 NOT READ",
           "markets": {label: classify(m) for m, label in MARKETS}}
    # which SPOT halts the PERP shared (minute by minute)
    sp, pp = res["markets"]["SPOT"], res["markets"]["PERP"]
    um = {s: load_1m(s, "um") for s in SYMBOLS}
    t0 = um[SYMBOLS[0]].t0
    import calendar
    shared = []
    for h in sp["halts"]:
        a = (calendar.timegm(time.strptime(h["start_utc"], "%Y-%m-%d %H:%M")) - t0) // 60
        n = h["minutes"]
        shared.append({"start_utc": h["start_utc"], "minutes": n, "perp_minutes_missing": {s: int((~um[s].present[a:a + n]).sum()) for s in SYMBOLS}})
    res["spot_halts_on_perp"] = shared
    res["seconds"] = round(time.time() - t, 1)
    os.makedirs(REPORTS, exist_ok=True)
    with open(os.path.join(REPORTS, "gaps.json"), "w") as f:
        json.dump(res, f, indent=1)
    write_md(res, os.path.join(REPORTS, "gaps.md"))
    print("gaps: written", res["seconds"], "s")
    return 0


def write_md(res: dict, path: str) -> None:
    L = []
    A = L.append
    A("# Gaps as a hole classifier (plan 5.8) — P1 offline report\n")
    A(f"Generated {res['generated_utc']} · version `{res['version']}` · Binance SPOT and USD-M PERP 1m klines, data.binance.vision · search period {res['search_period']}. **{res['holdout']}.**")
    A("RESEARCH — NON-EXECUTABLE. A MEASUREMENT: no entry, no plan. Every number is read from `reports/gaps.json`.\n")
    A("## 1. Suitable for crypto?\n")
    A("**As a \"gap fill\" study: NOT APPLICABLE** — section 4 counts the population: between neighbouring minutes there is no gap to fill. "
      "**As a hole classifier: yes.** It says, for every missing minute, whether every pair lacks it (the exchange) or one pair does.\n")
    A("## 2. Required data source\n")
    A("1m klines of BTC, ETH and SOL, SPOT and PERP apart, each monthly zip verified against the archive's sha256. No volume is used.\n")
    A("## 3. Method\n")
    A("- **EXCHANGE HALT:** a run of minutes missing on all three pairs of the market.\n- **PAIR HOLE:** missing on one pair while another has a bar; the cause is NOT KNOWN from klines "
      "(pair halted, no trade in that minute, or the archive lacks the bar).\n- **NOT LISTED YET:** minutes before the pair's first bar.\n"
      "- **OUR MISSING DATA** cannot occur in this store (it is the archive itself); on the platform it is the exchange's bars minus the platform's table, which P1 does not read.\n"
      "- **Step across a hole:** open after against close before, in % and in median 1m ranges of the 1440 minutes before.\n")
    for label in ("SPOT", "PERP"):
        mk = res["markets"][label]
        A(f"## 4{'a' if label == 'SPOT' else 'b'}. {label}: holes by class\n")
        A("| pair | first bar | not listed yet (min) | missing minutes | EXCHANGE HALT holes / min | PAIR HOLE holes / min | mixed holes / min |\n|---|---|---|---|---|---|---|")
        for s in SYMBOLS:
            p = mk["pairs"][s]
            bc = p["by_class"]
            g = lambda k: f"{bc[k]['holes']} / {bc[k]['minutes']}" if k in bc else "0 / 0"       # noqa: E731
            A(f"| {s[:3]} | {p['first_bar_utc']} | {p['not_listed_yet_minutes']} | {p['missing_minutes']} | {g('EXCHANGE HALT')} | {g('PAIR HOLE — cause NOT KNOWN')} | {g('EXCHANGE HALT + PAIR HOLE')} |")
        A("")
        A(f"### {label}: every exchange halt (missing on all three pairs) and the price step across it\n")
        A("| start (UTC) | minutes | BTC step % (median ranges) | ETH step % (median ranges) | SOL step % (median ranges) |\n|---|---|---|---|---|")
        for h in mk["halts"]:
            def st(s):
                x = h["step"][s]
                return "— (the pair's own hole is longer)" if x["step_pct"] is None else f"{x['step_pct']:+.2f} ({x['step_in_median_ranges']:.1f})" if x["step_in_median_ranges"] is not None else f"{x['step_pct']:+.2f}"
            A(f"| {h['start_utc']} | {h['minutes']} | {st('BTCUSDT')} | {st('ETHUSDT')} | {st('SOLUSDT')} |")
        if not mk["halts"]:
            A("| none | | | | |")
        A("")
        A(f"### {label}: pair holes (not shared by all three)\n")
        A("| pair | start (UTC) | minutes | of them missing on all pairs | step % | step in median ranges |\n|---|---|---|---|---|---|")
        k = 0
        for s in SYMBOLS:
            for r in mk["pairs"][s]["holes"]:
                if r["class"] != "EXCHANGE HALT":
                    k += 1
                    if k <= 40:
                        sp_ = "—" if r.get("step_pct") is None else f"{r['step_pct']:+.2f}"
                        sm = "—" if r.get("step_in_median_ranges") is None else f"{r['step_in_median_ranges']:.1f}"
                        A(f"| {s[:3]} | {r['start_utc']} | {r['minutes']} | {r['minutes_missing_on_all_pairs']} | {sp_} | {sm} |")
        if k == 0:
            A("| none | | | | | |")
        if k > 40:
            A(f"\n{k - 40} more rows are in the JSON.")
        A("")
        A(f"### {label}: is there a gap population between neighbouring minutes?\n")
        A("| pair | minute pairs compared | open off the previous close by > 1 median range | > 3 | > 10 | largest | share > 1 |\n|---|---|---|---|---|---|---|")
        for s in SYMBOLS:
            g = mk["pairs"][s]["gap_population"]
            A(f"| {s[:3]} | {g['pairs_compared']} | {g['above_1x']} | {g['above_3x']} | {g['above_10x']} | {g['largest_in_median_ranges']:.1f} | {100 * g['share_above_1x']:.4f} % |")
        A("")
        A(f"By calendar year (count above 1 median range / above 3; the previous day's median 1m range in % of price). A thin market has a tiny median range, so the same small step counts as many ranges:\n")
        years = sorted({y for s in SYMBOLS for y in mk["pairs"][s]["gap_population"]["by_year"]})
        A("| pair | " + " | ".join(years) + " |\n|---|" + "---|" * len(years))
        for s in SYMBOLS:
            by = mk["pairs"][s]["gap_population"]["by_year"]
            A(f"| {s[:3]} | " + " | ".join((f"{by[y]['above_1x']} / {by[y]['above_3x']} ({by[y]['median_range_pct_of_price']:.3f} %)" if y in by else "—") for y in years) + " |")
        A("")
    A("## 5. SPOT halts on the PERP\n")
    A("| SPOT halt start (UTC) | minutes | PERP minutes missing BTC | ETH | SOL |\n|---|---|---|---|---|")
    for h in res["spot_halts_on_perp"]:
        m = h["perp_minutes_missing"]
        A(f"| {h['start_utc']} | {h['minutes']} | {m['BTCUSDT']} | {m['ETHUSDT']} | {m['SOLUSDT']} |")
    A("")
    A("## 6. Known limits\n")
    A("- One venue. A halt here is Binance's, not \"the market's\".\n- Three pairs decide \"every pair\": a halt of exactly these three and no other would read EXCHANGE HALT.\n"
      "- A minute in which nobody traded and a minute the archive lacks look the same in klines; that is why a pair hole's cause is NOT KNOWN.\n"
      "- The \"CME gap\" belongs to CME futures, a source nobody here reads: NOT AVAILABLE.\n- 2025-09 onward was not read.\n")
    A("## 7. Verdict\n")
    A("**Gap-fill setup: NOT APPLICABLE** (no population to test; see the last table of each market). **Hole classifier: a measurement, no verdict on an edge.**\n")
    A(f"**{res['holdout']}**\n")
    with open(path, "w") as fh:
        fh.write("\n".join(L))


if __name__ == "__main__":
    raise SystemExit(main())

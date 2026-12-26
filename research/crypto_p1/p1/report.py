"""Markdown report of one study from its JSON. Every number printed here is read from the JSON a run wrote; the text
blocks describe the method and never state a result."""
from __future__ import annotations

from . import detectors as D

HOLDOUT_SENTENCE = "FINAL HOLDOUT 2025-09..2026-11 NOT READ"

TITLE = {"zigzag": "ZigZag pullback plan (plan 5.1)", "fib": "Fibonacci extension + Fibonacci plan (plan 5.2)", "swing": "Swing setups (plan 5.7)"}

METHOD = {
    "zigzag": f"""Ported from the SignalMesh Terminal `zigzag.py` (zigzag-v2, commit ae89d33); a test compares the port with the Terminal's own code bar for bar.

- **Pivot:** a high is a pivot when it is above the {D.ZZ_LOOKBACK} bars before it and price then falls `reversal` x ATR below it before trading above it (a low: the mirror). ATR here is the Terminal's own: the plain 14-bar mean of true range. The pivot EXISTS only from the bar that confirmed it; the search for that bar stops after {D.ZZ_MAX_SCAN} bars.
- **Confirmed vs developing:** confirmed pivots go into an append-only log. The newest leg (from the last confirmed pivot to the extreme since) is returned apart as `UNCONFIRMED — can move` and makes no plan.
- **Labels:** HH / LH against the previous confirmed high, HL / LL against the previous confirmed low.
- **Plan:** after a confirmed HH whose leg started at a HL: BUY LIMIT in the zone {D.ZZ_ZONE[0]:.0%}–{D.ZZ_ZONE[1]:.1%} of the leg back from the HH; SL = that HL − {D.ZZ_SL_ATR} ATR; TP1 = the HH; TP2 = HL + {D.ZZ_TP2_EXT} x leg. Mirror for a LL from a LH. Not made when the confirming bar already closed beyond the far edge of the zone. Not recorded in the first {D.ZZ_WARMUP} bars of a continuous run or before {D.ZZ_MIN_PIVOTS_BEFORE} pivots.
- **Entry price judged here:** ONE limit at the NEAR edge of the zone (50 % back). That is the price the Terminal's own scorer fills at when price comes into the zone; here it must be traded THROUGH.
- **Cancelled before entry:** a close of the study timeframe beyond the SL (the Terminal's rule). **Horizon:** {D.ZZ_HORIZON} bars of the study timeframe from the confirming bar, for entry and result together.
- **Tested family:** reversal 2.0 (start value), 1.5, 2.5, 3.0 ATR.""",
    "fib": f"""Ported from the SignalMesh Terminal `fibplan.py` (fib-plan-v1) on the A-B-C of `studies.fib_extension` (commit ae89d33); a test compares the port with the Terminal's own code.

- **Swings:** confirmed pivots of strength L (a high strictly above the L bars before it and at or above the L bars after it; known L bars later). Alternating list: a more extreme pivot of the same kind replaces the newest.
- **A-B-C:** the three newest pivots, C strictly between A and B (a pullback that holds inside the first leg). Direction = the A→B leg.
- **Extension levels (the study):** C + ratio x (B − A), ratios {", ".join(str(r) for r in D.FIB_RATIOS)} — FIXED, never searched.
- **Plan:** made at the close of the bar that confirms C. STOP entry at B; SL = C; TP1 = C + {D.FIB_TP1} x leg; TP2 = C + {D.FIB_TP2} x leg. Not recorded when price already traded at or through B between C and the confirming bar ("entry already passed"), nor before the pivot list has settled (the Terminal's `settled` rule).
- **Cancelled before entry:** a close of the study timeframe beyond C. **Horizon:** {D.FIB_HORIZON} bars from the confirming bar.
- **Tested family:** pivot strength 5 (start value), 3, 8.""",
    "swing": f"""Ported from the SignalMesh Terminal `swingsetups.py` (swing-setups-v1, commit ae89d33); a test compares the port with the Terminal's own code.

- **Swing:** confirmed pivot of strength {D.SW_L}, known {D.SW_L} bars later; HH / LH / HL / LL against the previous confirmed swing of its kind.
- **Pattern, on the swing bar itself:** at a swing low: hammer (lower wick > body, upper wick < body), inverted hammer, bullish engulfing → BUY; at a swing high: shooting star, hanging man, bearish engulfing → SELL.
- **Plan:** entry = the close of the confirming bar; SL = swing extreme ∓ {D.SW_SL_ATR} ATR(14, Wilder); TP1 = 1R; TP2 = the newest confirmed opposite swing when it lies beyond TP1, else 2R. Recorded only past the first {D.SW_WARMUP} bars of a continuous run and when the previous same-kind and opposite swings are within {D.SW_NEAR} bars (the Terminal's `trusted` rule). Horizon {D.SW_HORIZON} bars.
- **Entry judged here:** a MARKET fill at the OPEN of the first 1m bar after the confirming bar closed (the brief: no entry on the bar that made the setup). Levels stay as planned from the close; R = |close − SL|.
- **One variant only** (strength {D.SW_L}): plan 5.7 declares no family.""",
}

DATA_SRC = ("Binance SPOT 1m klines, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), "
            "2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, "
            "so every timeframe is the same trades. One venue: a result here is Binance spot's, not \"the market's\". See `DATA_MANIFEST.md` for files, checksums and holes.")

COMMON_LIMITS = [
    "**Spread is an ASSUMPTION** (BTC 1 bp, ETH 1 bp, SOL 2 bps), not a measurement: the kline archive holds no order book. Fees are the published standard 0.10 % maker / 0.10 % taker; the owner's real tier is NOT KNOWN. Slippage 5 bps per round trip is an assumption too.",
    "**Fills are simulated from 1m OHLC.** A LIMIT needs a trade strictly through it (the scanner asks for one tick; no historical tick table exists here); a STOP fills on a touch, at the open when the minute opened beyond it. Queue position, partial fills and the real book are NOT modelled.",
    "**Exit rule = the scanner's own (cryptohunter/signals.py):** TP1 is a marker only; the whole position leaves at TP2 or at the stop; the stop is never moved; a trade still open at the horizon is marked to the last 1m close (EXPIRED, counted in R). No half-off at TP1.",
    "**AMBIGUOUS** (the entry bar also reached the stop; or stop and a target inside one 1m bar) is counted and excluded from R, as the scanner does. In the bar that fills a LIMIT / STOP a target does not count.",
    "**Intervals are a CLUSTER bootstrap by UTC week** of the setup (2000 resamples, seeded), chosen because plans overlap in time; this is the stricter reading of \"bootstrap 95 % interval\". Dependence longer than a week (H4 horizons run for days) is NOT removed, so H4 intervals are still too narrow by an unknown amount.",
    "**Baseline:** 20 random bars per real trade from the same asset, timeframe, segment (TRAIN or VALIDATE) and regime cell, same direction / entry type / horizon, same distances in ATR(14, Wilder) units. Random plans that do not fill are dropped, as unfilled real plans are. The baseline does not hold the HOUR of day fixed.",
    "**\"real − baseline\" in net R is not purely directional.** The random twin's stop is scaled by the ATR at its own bar; setups that cluster at high-ATR moments pay fewer R of cost than their twins. Table 5.3b shows the difference before costs. The selection statistic (declared before any result) is the NET difference and was not changed after this was seen.",
    "**The fill model itself moves gross R a little** on the smallest timeframes: an order is filled at exactly its trigger price although price has already stepped past it. `reports/fill_engine_null_check.md` runs the same code on a synthetic random walk (no edge by construction) and shows the sign: positive for STOP entries, negative for LIMIT entries. A gross R that the random twins share is that, not an edge.",
    "**Segment rule (stricter than the brief):** a plan whose horizon runs past the end of its segment is CENSORED — no TRAIN result uses VALIDATE prices and no VALIDATE result needs the holdout.",
    "**Volatility regime is UNKNOWN for the first 378 days** (2020-09-01 .. 2021-09-13: a year of daily ATR % does not exist yet) and trend for the first 31 days; those trades are their own cell. Daily bars for the regime labels use the minutes that exist on days with an exchange halt (labels only; no study bar is built across a missing minute).",
    "**Holes:** a timeframe bar containing a missing minute is incomplete; detectors restart after it (with their warm-up) and a plan alive across a missing minute is a BREAK (no result).",
    "**n under 100 is THIN** (Evidence Law); under 20 is CANNOT SEPARATE. A PROVISIONAL verdict is from VALIDATE only and is not a statement about the holdout.",
]

STUDY_LIMITS = {
    "zigzag": ["A pivot is always known late (the lag table below is measured on TRAIN). In a fast move price has left the zone before the plan exists: those plans are skipped, not chased.",
               "The Terminal's zone is 50–61.8 %; this harness judges a single limit at the 50 % edge. A deeper limit (61.8 %) is a different plan and was NOT tested.",
               "The zigzag's own ATR is the Terminal's 14-bar mean of true range; the baseline distances use Wilder ATR(14). Both are stated; neither was tuned."],
    "fib": ["The stop at C can be far from B: R is large in price, so cost in R is small on big legs and large on small ones.",
            "An outside bar can be both a pivot high and a pivot low; the Terminal's list then takes the low first and the high second, so two of A, B, C can be ONE bar whose inner order is unknown. Such plans are kept (the Terminal makes them) and counted in the JSON (`same_bar_pivots`).",
            "Only TP1 = 1.0 and TP2 = 1.618 are scored as a plan. The other four fixed ratios are levels of the study, not targets of a tested plan."],
    "swing": ["Entry is at the close: there is no waiting state, so every recordable setup becomes a trade.",
              "With-structure (BUY at HL, SELL at LH) and against-structure setups are shown apart below; the verdict is for all setups together, as the Terminal records them.",
              "1R on M1–M5 is often smaller than the round-trip cost; see `median cost in R`."],
}


def f(x, nd=3):
    return "—" if x is None else f"{x:+.{nd}f}"


def ci(t, nd=3):
    if not t or t[0] is None:
        return "—"
    if t[1] is None:
        return f"{t[0]:+.{nd}f} [no interval]"
    return f"{t[0]:+.{nd}f} [{t[1]:+.{nd}f}, {t[2]:+.{nd}f}]"


def pct(x):
    return "—" if x is None else f"{100 * x:.1f} %"


def _row(sym, tf, val, r, extra=""):
    amb = r["status_counts"]["AMBIGUOUS"]
    b = r["baseline"]
    t = r.get("t_diff1")
    return (f"| {sym[:3]} | {tf} | {val} | {r['n']} | {amb} | {pct(r['tp1_rate'])} | {ci(r['gross'])} | {ci(r['net1'])} | {ci(r['net2'])} | "
            f"{f(b.get('mean_net1_matched'))} | {ci(r['diff1'])} | {'—' if t is None else f'{t:+.2f}'} |{extra}")


HEAD = ("| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |\n"
        "|---|---|---|---|---|---|---|---|---|---|---|---|")


def write_report(rep: dict, path: str) -> None:
    study = rep["study"]
    cfg = rep["config"]
    combos = [c for c in rep["combos"] if not c.get("error")]
    failed = [c for c in rep["combos"] if c.get("error")]
    values = cfg["variants"][study]["values"]
    param = cfg["variants"][study]["param"]
    n_combo = len(rep["combos"])
    L = []
    A = L.append
    A(f"# {TITLE[study]} — P1 offline report\n")
    A(f"Generated {rep['generated_utc']} · version `{rep['version']}` · run wall-clock {rep['wall_seconds']} s · market SPOT · venue Binance · source data.binance.vision 1m klines.")
    A(f"Search period {rep['search_period']}. TRAIN {rep['train']} · VALIDATE {rep['validate']}. **{HOLDOUT_SENTENCE}.**")
    A("RESEARCH — NON-EXECUTABLE. Every number below was read from `" + f"reports/{study}.json" + "`, written by the run named above.\n")
    verd = {}
    for c in combos:
        verd[c["verdict"]["verdict"]] = verd.get(c["verdict"]["verdict"], 0) + 1
    A("## 1. Suitable for crypto?\n")
    A("**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike "
      "(no symbol table, no session, no broker hours).")
    A(f"**As a plan to trade: decided by the test, not by this sentence.** Of {n_combo} asset x timeframe combinations the PROVISIONAL verdicts are: "
      + (", ".join(f"{k}: {v}" for k, v in sorted(verd.items())) or "none") + (f"; FAILED TO RUN: {len(failed)}" if failed else "") + ". See section 7.\n")
    A("## 2. Required data source\n")
    A(DATA_SRC + "\n")
    A("## 3. Calculation method\n")
    A(METHOD[study] + "\n")
    A("**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch "
      "(at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. "
      "Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. "
      f"R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL|; cost = fee in ({cfg['maker_fee_bps']} bps maker for a limit, {cfg['taker_fee_bps']} bps taker for a stop / market) "
      f"+ fee out (maker at the target, taker at the stop or at expiry) + {cfg['slippage_bps_round_trip']} bps slippage + the ASSUMED spread ({', '.join(f'{k[:3]} {v} bp' for k, v in cfg['spread_bps'].items())}) "
      f"per market-order crossing; everything again at cost x{cfg['cost_multipliers'][1]}. "
      f"Baseline K = {cfg['baseline_k']}, base RNG seed {cfg['base_seed']} (the full seed of every cell is in the JSON), bootstrap {cfg['bootstrap_resamples']} resamples.\n")
    A("## 4. Recommended starting values (from TRAIN selection only)\n")
    A("\"Start value\" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); "
      "never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.\n")
    A(f"| asset | tf | selected `{param}` | why |\n|---|---|---|---|")
    for c in combos:
        A(f"| {c['symbol'][:3]} | {c['tf']} | {c['selected_value']} | {c['selection_reason']} |")
    A("")
    A("## 5. Historical results\n")
    tot_var = sum(len(c["variants"]) for c in combos)
    A(f"**Selection bias disclosed:** variants tried per combination: {len(values)} ({', '.join(str(v) for v in values)}); combinations (asset x timeframe) tested: {n_combo}; "
      f"variant runs in total: {tot_var}. If nothing here had any edge, a 5 % test over {n_combo} combinations would still pass about **{0.05 * n_combo:.2f}** of them by chance alone.\n")
    A("### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant\n")
    A(HEAD)
    for c in combos:
        for i, v in enumerate(c["variants"]):
            mark = " **selected**" if i == c["selected_index"] else ""
            A(_row(c["symbol"], c["tf"], f"{v['value']}{mark}", v["TRAIN"]))
    A("")
    A("### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)\n")
    A(HEAD)
    for c in combos:
        A(_row(c["symbol"], c["tf"], c["selected_value"], c["VALIDATE"]))
    A("")
    A("### 5.3 What happened to every plan (selected variant)\n")
    A("| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in combos:
        for seg, r in (("TRAIN", c["variants"][c["selected_index"]]["TRAIN"]), ("VALIDATE", c["VALIDATE"])):
            s = r["status_counts"]
            mc, mr = r.get("median_cost_r1"), r.get("median_risk_atr")
            A(f"| {c['symbol'][:3]} | {c['tf']} | {seg} | {r['n_plans_judged']} | {s['UNFILLED']} | {s['INVALIDATED']} | {s['AMBIGUOUS']} | {s['SL']} | {s['TP2']} | {s['EXPIRED']} | {s['BREAK']} | {s['CENSORED']} | "
              f"{'—' if mc is None else f'{mc:.3f}'} | {'—' if mr is None else f'{mr:.2f}'} |")
    A("")
    A("### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)\n")
    A("A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in "
      "price and the same fee is fewer R: \"real − baseline\" in NET R then contains a cost term that is not a directional edge. The gross column removes it.\n")
    A("| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |\n|---|---|---|---|---|---|---|---|")
    for c in combos:
        for seg, r in (("TRAIN", c["variants"][c["selected_index"]]["TRAIN"]), ("VALIDATE", c["VALIDATE"])):
            bb = r["baseline"]
            A(f"| {c['symbol'][:3]} | {c['tf']} | {seg} | {f(r['gross'][0])} | {f(bb.get('mean_gross_matched'))} | {ci(r.get('diff_gross'))} | {f(r.get('mean_cost_r1'))} | {f(bb.get('mean_cost_r1_matched'))} |")
    A("")
    if study == "zigzag":
        A("### 5.4 How late a pivot is confirmed (TRAIN, bars of the timeframe) and pivot stability on real bars\n")
        A("| asset | tf | variant | pivots | median lag | mean lag | 90th pct | max |\n|---|---|---|---|---|---|---|---|")
        for c in combos:
            for v in c["variants"]:
                g = v.get("pivot_lag_bars_TRAIN")
                if g:
                    A(f"| {c['symbol'][:3]} | {c['tf']} | {v['value']} | {g['n_pivots']} | {g['median']:.0f} | {g['mean']:.1f} | {g['p90']:.0f} | {g['max']:.0f} |")
        A("")
    if study == "swing":
        A("### 5.4 With the structure / against it (descriptive split of the same trades; no verdict)\n")
        A("| asset | tf | segment | with: n | with: net R x1 | with: real − baseline | against: n | against: net R x1 | against: real − baseline |\n|---|---|---|---|---|---|---|---|---|")
        for c in combos:
            for seg, r in (("TRAIN", c["variants"][c["selected_index"]]["TRAIN"]), ("VALIDATE", c["VALIDATE"])):
                sp = r.get("structure_split")
                if sp:
                    w, a = sp["with_structure"], sp["against_structure"]
                    A(f"| {c['symbol'][:3]} | {c['tf']} | {seg} | {w['n']} | {f(w['mean_net1'])} | {f(w['mean_diff1'])} | {a['n']} | {f(a['mean_net1'])} | {f(a['mean_diff1'])} |")
        A("")
    A("### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)\n")
    A("| asset | tf | prefix N | added M | plans compared | plans that differ |" + (" pivots compared | pivots that differ |" if study == "zigzag" else "") + "\n|---|---|---|---|---|---|" + ("---|---|" if study == "zigzag" else ""))
    for c in combos:
        p = c["prefix_check_real_bars"]
        A(f"| {c['symbol'][:3]} | {c['tf']} | {p['N']} | {p['M']} | {p['plans_compared']} | {p['plans_differ']} |" + (f" {p['pivots_compared']} | {p['pivots_differ']} |" if study == "zigzag" else ""))
    A("")
    A("### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)\n")
    A("Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.\n")
    A("| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |\n|---|---|---|---|---|---|---|---|---|")
    for c in combos:
        for name, r in sorted(c["VALIDATE"]["cells"].items()):
            iv = r.get("net1_ci")
            A(f"| {c['symbol'][:3]} | {c['tf']} | {name} | {r['n']} | {f(r['mean_gross'])} | {f(r['mean_net1'])} | "
              f"{'—' if not iv or iv[0] is None else f'[{iv[0]:+.3f}, {iv[1]:+.3f}]'} | {f(r['mean_diff1'])} | {r['read']} |")
    A("")
    A("## 6. Known limits\n")
    for x in STUDY_LIMITS[study] + COMMON_LIMITS:
        A(f"- {x}")
    if failed:
        A("- **FAILED TO RUN (NOT DONE):** " + "; ".join(f"{c['symbol']} {c['tf']}: {c['error']}" for c in failed))
    A("")
    A("## 7. PROVISIONAL verdict per asset × timeframe\n")
    A("From VALIDATE only, for the TRAIN-selected variant. ROBUST (provisional) needs ALL of: net mean R > 0 with its 95 % lower bound > 0 at cost x1; net mean R > 0 at cost x2; "
      "real − baseline lower bound > 0. NOT WORTH THE COST: gross lower bound > 0 but net x1 ≤ 0. n < 20: CANNOT SEPARATE. 20 ≤ n < 100: THIN — under 100, not enough to judge.\n")
    A(f"| asset | tf | `{param}` | n (VALIDATE) | verdict | flag | why | gross R: real vs random twins (diagnostic) |\n|---|---|---|---|---|---|---|---|")
    n_nwc_shared = 0
    for c in combos:
        v = c["verdict"]
        dg = c["VALIDATE"].get("diff_gross") or [None, None, None]
        if dg[0] is None or dg[1] is None:
            note = "—"
        elif dg[1] > 0:
            note = f"real gross above the twins' ({dg[0]:+.3f}, lower bound {dg[1]:+.3f})"
        elif dg[2] < 0:
            note = f"real gross BELOW the twins' ({dg[0]:+.3f}, upper bound {dg[2]:+.3f})"
        else:
            note = f"not different from the twins' ({dg[0]:+.3f} [{dg[1]:+.3f}, {dg[2]:+.3f}])"
        if v["verdict"] == "NOT WORTH THE COST" and not dg[1] > 0:
            n_nwc_shared += 1
        A(f"| {c['symbol'][:3]} | {c['tf']} | {c['selected_value']} | {c['VALIDATE']['n']} | **{v['verdict']}** | {'THIN: under 100, not enough to judge' if v['thin'] else ''} | {v['why']} | {note} |")
    for c in failed:
        A(f"| {c['symbol'][:3]} | {c['tf']} | — | — | **NOT DONE** | | {c['error']} | |")
    n_nwc = sum(1 for c in combos if c["verdict"]["verdict"] == "NOT WORTH THE COST")
    if n_nwc:
        A("")
        A(f"**Read NOT WORTH THE COST with the last column.** The label is the rule fixed beforehand (gross lower bound > 0, net ≤ 0). In {n_nwc_shared} of the {n_nwc} such rows the real gross R "
          "is NOT above the gross R of the random twins: there the positive gross is shared by random plans of the same order type (the fill model: an order filled at exactly its trigger price; "
          "see `reports/fill_engine_null_check.md`) and is not an edge of the pattern. "
          f"In the other {n_nwc - n_nwc_shared} it is above the twins' by the amount shown; compare that amount with the mean cost in R in table 5.3b.")
    A("")
    A(f"Chance alone at 5 % over {n_combo} combinations: about {0.05 * n_combo:.2f} passes. A \"no edge\" row is a valid result.\n")
    A(f"**{HOLDOUT_SENTENCE}**\n")
    with open(path, "w") as fh:
        fh.write("\n".join(L))


if __name__ == "__main__":                 # re-write a report's markdown from its JSON (no computation): python -I -m p1.report <study>
    import json
    import os
    import sys

    from .common import REPORTS
    for _study in sys.argv[1:]:
        with open(os.path.join(REPORTS, f"{_study}.json")) as _f:
            write_report(json.load(_f), os.path.join(REPORTS, f"{_study}.md"))
        print("written", _study)

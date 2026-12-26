"""P1d step 3 (P1D_PROTOCOL.md, sections 5-7): the per-plan files of the replay -> the declared tables and the three answers.

Reads results/p1d/piece_*.json (written by p1d_replay) and, for the liquidity groups only, the stored one-minute quote volume.
Every rule here is the protocol's: what a RESOLVED plan is, net = gross - cost, the UTC-week cluster interval, the labels, the
tables and the answer cells. Nothing is chosen from a result.
"""
from __future__ import annotations

import calendar
import glob
import json
import os
import zlib
from datetime import datetime, timezone

import numpy as np

from .common import REPORTS, ROOT, TRAIN_END
from .stats import boot_mean_ci_cluster

BASE_SEED = 20261226
B = 2000
PAIRS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
MAJORS = ("BTCUSDT", "ETHUSDT")
FAMILIES = ("PULLBACK_LIMIT", "BREAKOUT_STOP", "RANGE_EDGE_LIMIT")
SIDES = ("BUY", "SELL")
REGIMES = ("TRENDING_UP", "RANGE", "TRENDING_DOWN")
SESSIONS = ("ASIA", "LONDON", "NEW_YORK", "LATE")
GROUPS = (("under 50M", 0.0, 50e6), ("50M-100M", 50e6, 100e6), ("100M-500M", 100e6, 500e6), ("500M and more", 500e6, float("inf")))
RESULTS = os.path.join(ROOT, "results", "p1d")
SAMPLE_STEP = 2


def epoch(iso: str) -> int:
    return calendar.timegm(datetime.fromisoformat(iso).astimezone(timezone.utc).timetuple())


def week_of(t: int) -> int:
    """UTC week number, weeks starting Monday 00:00 (1970-01-01 was a Thursday)."""
    return (int(t) // 86400 + 3) // 7


def is_resolved(p: dict) -> bool:
    return p.get("state") == "TRIGGERED" and p.get("status") in ("COMPLETED", "EXPIRED") and p.get("result_r") is not None


def liquidity_group(qv) -> str | None:
    if qv is None:
        return None
    for name, lo, hi in GROUPS:
        if lo <= qv < hi:
            return name
    return None


def label(n: int, lo, hi) -> str:
    if n < 20:
        return "LUCK — not read"
    thin = " · THIN" if n < 100 else ""
    if lo is None or hi is None:
        return "CANNOT SEPARATE" + thin
    if lo > 0:
        return "POSITIVE" + thin
    if hi < 0:
        return "NEGATIVE" + thin
    return "CANNOT SEPARATE" + thin


def max_drawdown(xs) -> float:
    """The deepest fall of the running sum from its own earlier high (0 or negative), in the order given."""
    xs = np.asarray(xs, dtype=np.float64)
    if xs.size == 0:
        return 0.0
    cum = np.cumsum(xs)
    peak = np.maximum.accumulate(np.concatenate(([0.0], cum)))[1:]
    return float(min(0.0, (cum - peak).min()))


def cell(name: str, rows: list[dict]) -> dict:
    """rows: resolved plans (dicts with gross, cost, net, t). Sorted by time here."""
    rows = sorted(rows, key=lambda r: r["t"])
    n = len(rows)
    out = {"cell": name, "n": n}
    if n == 0:
        out.update({"label": "LUCK — not read", "mean_net": None})
        return out
    g = np.array([r["gross"] for r in rows])
    c = np.array([r["cost"] for r in rows])
    x = g - c
    wk = np.array([week_of(r["t"]) for r in rows])
    seed = [BASE_SEED, zlib.crc32(name.encode())]
    m, lo, hi = boot_mean_ci_cluster(x, wk, seed, B)
    tr = np.array([r["t"] < TRAIN_END for r in rows])
    out.update({"mean_gross": float(g.mean()), "mean_cost": float(c.mean()), "mean_net": float(m), "net_lo": lo, "net_hi": hi,
                "median_net": float(np.median(x)), "win_share": float((g > 0.05).mean()), "total_net": float(x.sum()),
                "max_drawdown_net": max_drawdown(x), "weeks": int(np.unique(wk).size),
                "train_n": int(tr.sum()), "train_net": float(x[tr].mean()) if tr.any() else None,
                "validate_n": int((~tr).sum()), "validate_net": float(x[~tr].mean()) if (~tr).any() else None,
                "label": label(n, lo, hi), "seed": seed})
    return out


def load(results_dir: str = RESULTS, step: int = SAMPLE_STEP) -> dict:
    """Every piece file of the sample. Returns the plans the pieces OWN and the accounting of the calls."""
    plans, calls, pieces = [], [], []
    for path in sorted(glob.glob(os.path.join(results_dir, "piece_*.json"))):
        with open(path) as f:
            d = json.load(f)
        if d["i"] % step:
            raise ValueError(f"{os.path.basename(path)} is not a piece of this sample (every {step}th)")
        pieces.append({k: d[k] for k in ("i", "own_from", "own_to", "start", "end", "refused", "coverage", "seconds")})
        for c in d["calls"]:
            calls.append({"i": d["i"], "own_from": d["own_from"], **{k: c.get(k) for k in ("symbols", "run_status", "reason", "steps", "watch_agrees", "split", "assumptions")},
                          "function_search": c.get("function_search")})
        plans += d["plans"]
    return {"plans": plans, "calls": calls, "pieces": pieces}


def attach_volume(plans: list[dict], roller=None) -> None:
    """The rolling 24h quote volume at the plan's time, from the stored minutes (None when the window holds a missing minute)."""
    if roller is None:
        from .p1d_bars import rolling_quote_volume as roller
    by: dict[str, list[dict]] = {}
    for p in plans:
        by.setdefault(p["symbol"], []).append(p)
    for sym, ps in by.items():
        got = roller(sym, [epoch(p["created"]) for p in ps])
        for p, (qv, miss) in zip(ps, got):
            p["qv24"], p["qv24_missing_minutes"] = qv, miss
            p["group"] = liquidity_group(qv)


def rows_of(plans: list[dict]) -> list[dict]:
    return [{"gross": p["result_r"], "cost": p["cost_r"], "net": p["result_r"] - p["cost_r"], "t": epoch(p["created"]), "p": p}
            for p in plans if is_resolved(p) and p.get("cost_r") is not None]


def worst_case(name: str, rows: list[dict], ambiguous: list[dict]) -> dict:
    """The same cell with every AMBIGUOUS plan counted as a full stop (-1 R minus its cost)."""
    extra = [{"gross": -1.0, "cost": p["cost_r"], "net": -1.0 - p["cost_r"], "t": epoch(p["created"]), "p": p} for p in ambiguous if p.get("cost_r") is not None]
    c = cell(name + " | AMBIGUOUS as full stops", rows + extra)
    c["ambiguous_added"] = len(extra)
    return c


def tables(plans: list[dict]) -> dict:
    owned = [p for p in plans if p.get("owned")]
    R = rows_of(owned)
    amb = [p for p in owned if p.get("status") == "AMBIGUOUS"]

    def pick(rows, **kw):
        out = rows
        for k, v in kw.items():
            if k == "pairs":
                out = [r for r in out if r["p"]["symbol"] in v]
            elif k == "year":
                out = [r for r in out if r["p"]["created"][:4] == v]
            else:
                out = [r for r in out if r["p"].get(k) == v]
        return out

    def pick_p(ps, **kw):
        return [r["p"] for r in pick([{"p": p} for p in ps], **kw)]

    T: dict[str, list] = {f"T{i}": [] for i in range(1, 7)}
    for fam in FAMILIES:
        for side in SIDES:
            for pair in PAIRS:
                T["T1"].append(cell(f"{pair} | {fam} | {side}", pick(R, symbol=pair, family=fam, direction=side)))
            T["T1"].append(cell(f"BTC+ETH+SOL | {fam} | {side}", pick(R, family=fam, direction=side)))
            T["T1"].append(cell(f"BTC+ETH | {fam} | {side}", pick(R, pairs=MAJORS, family=fam, direction=side)))
    for fam in FAMILIES:
        for side in SIDES:
            for reg in REGIMES:
                T["T2"].append(cell(f"BTC+ETH+SOL | {fam} | {side} | {reg}", pick(R, family=fam, direction=side, regime=reg)))
    for side in SIDES:
        for reg in REGIMES:
            T["T2"].append(cell(f"BTC+ETH | PULLBACK_LIMIT | {side} | {reg}", pick(R, pairs=MAJORS, family="PULLBACK_LIMIT", direction=side, regime=reg)))
            for pair in PAIRS:
                T["T2"].append(cell(f"{pair} | PULLBACK_LIMIT | {side} | {reg}", pick(R, symbol=pair, family="PULLBACK_LIMIT", direction=side, regime=reg)))
    for fam in FAMILIES:
        for side in SIDES:
            for year in ("2020", "2021", "2022", "2023", "2024", "2025"):
                T["T3"].append(cell(f"BTC+ETH+SOL | {fam} | {side} | {year}", pick(R, family=fam, direction=side, year=year)))
    for name, _, _ in GROUPS:
        T["T4"].append(cell(f"{name} | all", pick(R, group=name)))
    for name, _, _ in GROUPS:
        for fam in FAMILIES:
            for side in SIDES:
                T["T4"].append(cell(f"{name} | {fam} | {side}", pick(R, group=name, family=fam, direction=side)))
    for side in SIDES:
        for ses in SESSIONS:
            T["T5"].append(cell(f"BTC+ETH | PULLBACK_LIMIT | {side} | {ses}", pick(R, pairs=MAJORS, family="PULLBACK_LIMIT", direction=side, session=ses)))
    T["T6"].append(cell("BTC+ETH+SOL | all", R))
    T["T6"].append(cell("BTC+ETH | all", pick(R, pairs=MAJORS)))
    for pair in PAIRS:
        T["T6"].append(cell(f"{pair} | all", pick(R, symbol=pair)))

    a1_rows = pick(R, pairs=MAJORS, family="PULLBACK_LIMIT", direction="SELL")
    a2_rows = pick(R, family="PULLBACK_LIMIT", direction="BUY", regime="TRENDING_UP")
    answers = {
        "A1": {"cell": cell("BTC+ETH | PULLBACK_LIMIT | SELL", a1_rows),
               "worst_case": worst_case("BTC+ETH | PULLBACK_LIMIT | SELL", a1_rows, pick_p(amb, pairs=MAJORS, family="PULLBACK_LIMIT", direction="SELL"))},
        "A2": {"cell": cell("BTC+ETH+SOL | PULLBACK_LIMIT | BUY | TRENDING_UP", a2_rows),
               "worst_case": worst_case("BTC+ETH+SOL | PULLBACK_LIMIT | BUY | TRENDING_UP", a2_rows, pick_p(amb, family="PULLBACK_LIMIT", direction="BUY", regime="TRENDING_UP"))},
        "A3": {"cell": cell("BTC+ETH+SOL | all", R), "worst_case": worst_case("BTC+ETH+SOL | all", R, amb)},
    }
    by_status: dict[str, int] = {}
    for p in owned:
        k = "RESOLVED" if is_resolved(p) else p["status"] if p["status"] != "ACTIVE" else "OPEN AT THE END OF THE PIECE"
        by_status[k] = by_status.get(k, 0) + 1
    lc = {"POSITIVE": 0, "NEGATIVE": 0, "CANNOT SEPARATE": 0, "LUCK": 0, "EMPTY": 0}
    for v in T.values():
        for c in v:
            lc["LUCK" if c["label"].startswith("LUCK") else c["label"].split(" · ")[0]] += 1
            lc["EMPTY"] += c["n"] == 0
    return {"tables": T, "answers": answers, "label_counts": lc, "owned_plans": len(owned), "not_owned_plans": len(plans) - len(owned), "by_status": by_status,
            "resolved": len(R), "group_unknown": sum(1 for r in R if r["p"].get("group") is None),
            "cells": sum(len(v) for v in T.values())}


def accounting(loaded: dict) -> dict:
    calls, pieces = loaded["calls"], loaded["pieces"]
    per_pair = {s: {"complete_pieces": 0, "not_runnable": []} for s in PAIRS}
    for c in calls:
        for s in c["symbols"]:
            if c["run_status"] == "COMPLETE":
                per_pair[s]["complete_pieces"] += 1
            else:
                per_pair[s]["not_runnable"].append({"own_from": c["own_from"][:10], "reason": c["reason"]})
    refused: dict[str, int] = {}
    for p in pieces:
        for k, v in (p["refused"] or {}).items():
            refused[k] = refused.get(k, 0) + v["n"]
    done = [c for c in calls if c["run_status"] == "COMPLETE"]
    n4 = [p["n"].get("4h") for p in loaded["plans"] if p.get("owned") and p.get("n")]
    return {"pieces": len(pieces), "calls": len(calls), "complete_calls": len(done),
            "watch_agrees_in_every_complete_call": all(c.get("watch_agrees") is True for c in done),
            "holdout_flag_spent_in_any_call": any((c.get("split") or {}).get("holdout_spent") for c in calls),
            "walk_is_80_percent_of_range_in_every_call": all(_walk_ok(c) for c in done),
            "per_pair": {s: {"complete_pieces": v["complete_pieces"], "owned_days": v["complete_pieces"] * 5, "not_runnable_pieces": len(v["not_runnable"]),
                             "not_runnable": v["not_runnable"]} for s, v in per_pair.items()},
            "candles_refused_by_the_engine": refused, "assumptions_written_by_the_function": (done[0]["assumptions"] if done else None),
            "context_and_metrics_were_of_the_plan_step": all(p.get("ctx_at_step") and p.get("metrics_at_step") for p in loaded["plans"]),
            "as_of_4h_candles_at_owned_plans": [min(n4), max(n4)] if n4 else None,
            "seconds_total": round(sum(p["seconds"] for p in pieces))}


def _walk_ok(c: dict) -> bool:
    s = c.get("split") or {}
    try:
        a, b, e = (datetime.fromisoformat(s[k]) for k in ("search_from", "search_to", "holdout_to"))
    except (KeyError, ValueError):
        return False
    return (b - a).total_seconds() == 7 * 86400 and (e - a).total_seconds() == 8.75 * 86400


# ── the report ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def f(x, nd=3, sign=True):
    if x is None:
        return "—"
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


def row_md(c: dict) -> str:
    c = {**c, "cell": c["cell"].replace(" | ", " · ")}          # a pipe inside a name would split the table row
    if c["n"] == 0:
        return f"| {c['cell']} | 0 | — | — | — | — | — | — | — | — | — | — | {c['label']} |"
    ci = f"{f(c['net_lo'])} .. {f(c['net_hi'])}" if c["n"] >= 20 and c["net_lo"] is not None else "—"
    return (f"| {c['cell']} | {c['n']} | {f(c['mean_gross'])} | {f(c['mean_cost'], sign=False)} | **{f(c['mean_net'])}** | {ci} | {f(c['median_net'])} | "
            f"{c['win_share'] * 100:.0f} % | {f(c['total_net'], 1)} | {f(c['max_drawdown_net'], 1)} | {c['train_n']} / {f(c['train_net'])} | "
            f"{c['validate_n']} / {f(c['validate_net'])} | {c['label']} |")


HEAD = ("| cell | n | gross R | cost R | net R | 95 % interval of net | median net | wins | total net R | max drawdown | TRAIN n / net | VALIDATE n / net | label |\n"
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|")
TITLES = {"T1": "T1 — pair × family × side", "T2": "T2 — the engine's own market regime at the plan", "T3": "T3 — calendar year",
          "T4": "T4 — liquidity group (rolling 24h quote volume at the plan, from the stored minutes)",
          "T5": "T5 — session, PULLBACK_LIMIT, BTC + ETH", "T6": "T6 — everything pooled, and per pair"}


def answer_line(key: str, a: dict) -> str:
    c, w = a["cell"], a["worst_case"]
    if c["n"] == 0:
        return f"**{key}** {c['cell']}: no resolved plan."
    ci = f"[{f(c['net_lo'])} .. {f(c['net_hi'])}]" if c.get("net_lo") is not None else "[—]"
    return (f"**{key}** `{c['cell']}`: n {c['n']}, gross {f(c['mean_gross'])} R, cost {f(c['mean_cost'], sign=False)} R, **net {f(c['mean_net'])} R** {ci} → "
            f"**{c['label']}** (TRAIN {c['train_n']} / {f(c['train_net'])}, VALIDATE {c['validate_n']} / {f(c['validate_net'])}; with the "
            f"{w['ambiguous_added']} AMBIGUOUS plans as full stops: net {f(w['mean_net'])} R [{f(w.get('net_lo'))} .. {f(w.get('net_hi'))}], {w['label']})")


def write_md(rep: dict, path: str) -> None:
    acc, tb = rep["accounting"], rep["results"]
    L = ["# P1d — the scanner's own frozen engine on BTC / ETH / SOL, 2020-09 .. 2025-08 (sample: every second 5-day block)", "",
         f"Protocol: `P1D_PROTOCOL.md` (written {rep['protocol_written']}, sha256 {rep['protocol_sha256'][:16]}…). First real piece started {rep['run'].get('started', '—')}. "
         f"Report written {rep['written']}.",
         "BACKTEST of the platform's own engine, closed candles only, spread ASSUMED 5 bps, no order book. A hypothesis generator, never a gate authority. "
         "**FINAL HOLDOUT 2025-09 .. 2026-11 NOT READ.** Nothing was tuned; nothing is approved by this.", "",
         "## The answer", ""]
    for k in ("A1", "A2", "A3"):
        L.append("- " + answer_line(k, tb["answers"][k]))
    by = {c["cell"]: c for v in tb["tables"].values() for c in v}
    L += ["", "Beside A1, as the protocol said (its two regime halves), and beside A3 (the four liquidity groups):", ""]
    for name in ("BTC+ETH | PULLBACK_LIMIT | SELL | TRENDING_DOWN", "BTC+ETH | PULLBACK_LIMIT | SELL | RANGE") + tuple(f"{g[0]} | all" for g in GROUPS):
        c = by[name]
        ci = f" [{f(c['net_lo'])} .. {f(c['net_hi'])}]" if c["n"] >= 20 and c.get("net_lo") is not None else ""
        L.append(f"- `{name.replace(' | ', ' · ')}`: n {c['n']}" + (f", gross {f(c['mean_gross'])} R, net {f(c['mean_net'])} R{ci} → {c['label']}" if c["n"] else " → no resolved plan"))
    lc = tb["label_counts"]
    L += ["", f"Of the {tb['cells']} declared cells: POSITIVE **{lc['POSITIVE']}**, NEGATIVE **{lc['NEGATIVE']}**, CANNOT SEPARATE **{lc['CANNOT SEPARATE']}**, "
              f"under 20 plans and not read **{lc['LUCK']}** (of which {lc['EMPTY']} have no plan at all, most of them cells against the engine's own market regime, where it writes no plan)."]
    L += ["", "## What ran", "",
          f"- Pieces run: {acc['pieces']} (even-numbered of 362; the odd ones NOT RUN). Calls of the engine's replay: {acc['calls']}, COMPLETE {acc['complete_calls']}. "
          f"Process seconds {acc['seconds_total']}.",
          f"- The watched plans gave the function's own summary in every complete call: **{acc['watch_agrees_in_every_complete_call']}**. "
          f"The function's holdout flag spent in any call: **{acc['holdout_flag_spent_in_any_call']}**. Walked window = 80 % of the range in every call: "
          f"**{acc['walk_is_80_percent_of_range_in_every_call']}**. Market context and metrics were those of the plan's own step: **{acc['context_and_metrics_were_of_the_plan_step']}**.",
          f"- Engine files unchanged between the first and the last piece: **{rep['run'].get('engine_files_unchanged_during_run')}**"
          + (f" (changed on disk meanwhile, not in the loaded engine: {', '.join(rep['run'].get('engine_files_changed') or [])})" if rep['run'].get('engine_files_changed') else "") + ".",
          f"- 4h candles the function had as-of at an owned plan: {acc['as_of_4h_candles_at_owned_plans']} (live reads 90)."]
    for s in PAIRS:
        v = acc["per_pair"][s]
        L.append(f"- {s}: {v['complete_pieces']} pieces COMPLETE = {v['owned_days']} owned days; NOT RUNNABLE by the engine's own coverage rule: {v['not_runnable_pieces']} pieces"
                 + (f" (owned days starting {', '.join(x['own_from'] for x in v['not_runnable'])})" if v["not_runnable"] else "") + ".")
    L.append(f"- Candles the engine refused at ingest (summed over pieces, a candle can be counted in several): {acc['candles_refused_by_the_engine'] or 'none'}.")
    L.append(f"- Owned plans: {tb['owned_plans']} — " + ", ".join(f"{k} {v}" for k, v in sorted(tb["by_status"].items())) + f". Plans of lead-in / run-out not counted: {tb['not_owned_plans']}. "
             f"Resolved plans whose 24h window held a missing minute or began before the data (no liquidity group): {tb['group_unknown']}.")
    L.append(f"- Cells declared and computed: {tb['cells']}. A single cell is a note; n under 20 is LUCK and is not read; under 100 is THIN.")
    for k in ("T6", "T1", "T2", "T3", "T4", "T5"):
        L += ["", f"## {TITLES[k]}", "", HEAD] + [row_md(c) for c in tb["tables"][k]]
    L += ["", "## What was NOT run", ""] + [f"- {x}" for x in rep["not_run"]]
    L += ["", "## Assumptions (the function's own words, then the protocol's list)", "", f"`{json.dumps(acc['assumptions_written_by_the_function'])}`", "",
          "See `P1D_PROTOCOL.md` section 8 for the twelve places where this replay is not the live scanner."]
    with open(path, "w") as fh:
        fh.write("\n".join(L) + "\n")


NOT_RUN = [
    "The ODD-numbered pieces (181 of 362): every second 5-day block. Cost only (about 68 s a piece); decided in the protocol before any real piece ran.",
    "2020-09-01..09-11 and 2025-08-27..08-31: needed as the function's warm-up and as the unwalked end of the last range.",
    "Pieces the engine itself called NOT RUNNABLE (a gap or a refused candle inside the loaded days) — listed above, not patched.",
    "The FINAL HOLDOUT 2025-09 .. 2026-11: not read, no file of it on disk.",
    "Pairs other than BTC / ETH / SOL; the perpetual market; any other spread, fee or threshold; any change to a family or gate.",
    "The live gates the replay does not have (book, depth, the 5m confirmation candle, room to TP1, the score).",
]


def build_report(results_dir: str = RESULTS) -> dict:
    import hashlib

    loaded = load(results_dir)
    attach_volume(loaded["plans"])
    run_path = os.path.join(results_dir, "run.json")
    run = {}
    if os.path.exists(run_path):
        with open(run_path) as fh:
            run = json.load(fh)
    with open(os.path.join(ROOT, "P1D_PROTOCOL.md"), "rb") as fh:
        sha = hashlib.sha256(fh.read()).hexdigest()
    return {"study": "p1d", "written": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "protocol_written": "2026-12-26 20:34 UTC",
            "protocol_sha256": sha, "run": run, "sample": "even-numbered pieces of 362 (every second 5-day block)", "bootstrap_resamples": B,
            "base_seed": BASE_SEED, "accounting": accounting(loaded), "results": tables(loaded["plans"]), "not_run": NOT_RUN}


def main() -> int:
    rep = build_report()
    if not rep["run"].get("finished"):
        raise SystemExit("the replay has not finished (results/p1d/run.json has no 'finished') — no report is written from a part of the sample")
    os.makedirs(REPORTS, exist_ok=True)
    with open(os.path.join(REPORTS, "p1d_summary.json"), "w") as fh:
        json.dump(rep, fh, indent=1, default=float)
    write_md(rep, os.path.join(REPORTS, "p1d_summary.md"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

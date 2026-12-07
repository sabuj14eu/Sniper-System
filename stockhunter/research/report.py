"""The run as the results template reads it: a traceability header, the populations, B0, the variants, the
diagnostics and the disclosure — every number beside its n; never the word "edge" unless a verdict says it."""
from __future__ import annotations

import json


def _c(c: dict) -> str:
    ci = f"[{c.get('ci_lo')}, {c.get('ci_hi')}]" if c.get("ci_lo") is not None else "[—]"
    pf = c.get("profit_factor") if c.get("profit_factor") is not None else "— (n<20)"
    dd = c.get("max_drawdown_r") if c.get("max_drawdown_r") is not None else "— (n<20)"
    ex = " ".join(f"{k} {v}" for k, v in (c.get("by_exit") or {}).items()) or "—"
    return (f"n={c.get('n')} | W/L/BE {c.get('wins')}/{c.get('losses')}/{c.get('breakeven')} | win {c.get('win_rate_pct')}% | "
            f"mean {c.get('mean_r')} R {ci} | median {c.get('median_r')} | PF {pf} | maxDD {dd} | total {c.get('gross_total_r')} R | "
            f"exits {ex} | {c.get('label')}")


def markdown(res: dict) -> str:
    L = []
    L.append(f"# STOCK HUNTER research run `{res['run_id']}` — regime {res['regime']}, cost pass {res['cost_pass']}")
    L.append("")
    L.append("## 0. Traceability")
    L.append("| Field | Value |\n|---|---|")
    L.append(f"| rule | {res['rule']} · registry hash `{res['registry_hash']}` · registry total {res['registry_total']} |")
    L.append(f"| git commit | `{res['git_commit']}` |")
    L.append(f"| production config_version | `{res['config_version']}` |")
    L.append(f"| as_of | {res['as_of']} |")
    fp = res["data_fingerprint"]
    L.append(f"| data fingerprint | `{fp['hash']}` · 5m bars {fp['bars_5m']['n']} ({fp['bars_5m']['min_ts']} → {fp['bars_5m']['max_ts']}) · "
             f"1d bars {fp['bars_1d']['n']} · signals {fp['signals']['n']} ({fp['signals']['from']} → {fp['signals']['to']}) · universe rows {fp['universe_rows']} |")
    L.append(f"| sessions · splits · embargo | {res['sessions']} · train {res['splits']['train']} · validation {res['splits']['validation']} · "
             f"holdout {res['splits']['holdout']} · embargo {res['embargo_sessions']} session |")
    L.append(f"| holdout spent in this run | {', '.join(res['holdout_spent']) or 'none'} |")
    L.append("")
    L.append("## 1. Populations (ledger, whole window)")
    L.append(" · ".join(f"{k} {v}" for k, v in res["populations"].items()))
    L.append("")
    L.append("## 2. Baseline B0 (resolved trades, net of the cost pass)")
    L.append("| Slice | Dir | cell |\n|---|---|---|")
    for sl in ("train", "validation"):
        for d in ("ALL", "BUY", "SELL"):
            L.append(f"| {sl} | {d} | {_c(res['B0'][sl][d])} |")
    L.append("| holdout | — | not spent |")
    L.append("")
    dg = res.get("diagnostics") or {}
    L.append("## 3. Where B0's result comes from (descriptive; a cell under n=20 is CANNOT SEPARATE)")
    cs = dg.get("cost_share") or {}
    L.append(f"- cost share: mean gross {cs.get('mean_gross_r')} R → mean net {cs.get('mean_net_r')} R; mean cost {cs.get('mean_cost_r')} R per trade")
    la = dg.get("ledger_agreement") or {}
    L.append(f"- replay agrees with the ledger on {la.get('agree')} of {la.get('judged')} judged signals ({la.get('note')})")
    for key in ("by_time_of_day", "by_distance_to_entry_atr5m", "by_bars_to_entry", "by_family_direction", "by_order_kind", "by_exit_kind"):
        L.append(f"- **{key.replace('_', ' ')}**:")
        for k, c in (dg.get(key) or {}).items():
            L.append(f"  - {k}: {_c(c)}")
    L.append("")
    if res["variants"]:
        L.append("## 4. Variants (Δ = variant − B0 on the same slice; Holm over the full registry)")
        L.append("| Variant | Slice | Dir | kept % | cell | Δ mean R | Δ n | Holm p | verdict |\n|---|---|---|---|---|---|---|---|---|")
        for vid, v in res["variants"].items():
            for sl in ("train", "validation"):
                for d in ("ALL", "BUY", "SELL"):
                    c, dl = v["cells"][sl][d], v["delta_vs_B0"][sl][d]
                    vw = v["verdict"][d]
                    L.append(f"| {vid} | {sl} | {d} | {c.get('kept_pct')} | {_c(c)} | {dl['mean_r']} | {dl['n']} | {v['holm_adjusted_p'][d]} | "
                             f"{vw['word'] if sl == 'validation' else ''} |")
            L.append(f"| {vid} | — | — | — | excluded: {v['excluded_by_reason']} | — | — | — | {v['verdict']['ALL']['why']} |")
            if v.get("holdout"):
                h = v["holdout"]
                L.append(f"| {vid} | holdout | ALL | — | {_c(h['cells']['ALL']) if h.get('spent') else h.get('refused')} | — | — | — | {h.get('verdict', '')} {h.get('why', '')} |")
        L.append("")
    L.append("## 5. Disclosure")
    L.append(f"- variants registered: {res['registry_total']} · run here: {len(res['variants'])} · Holm family size: {res['registry_total']} × 3 directions")
    L.append("- regime L: the live ledger, true point in time including the 15-minute delay; small (weeks)")
    L.append("- replay fills are simulated from closed 5-minute bars; a bar with stop and target is AMBIGUOUS; spread is an ESTIMATE by price tier")
    L.append("- INVALIDATED_MTM / EXPIRED_MTM exits are marked to the bar close, counted apart from SL / TP2")
    L.append("- nothing here is a signal, an order, or an instruction to trade; no edge is claimed by this file")
    return "\n".join(L)


def to_json(res: dict) -> str:
    return json.dumps(res, indent=1, default=str)


def markdown_h(res: dict) -> str:
    """Regime H (R2): Group D standalone daily plans beside the control H0 — same ruler, same splits."""
    L = []
    L.append(f"# STOCK HUNTER research run `{res['run_id']}` — regime H (daily history), cost pass {res['cost_pass']}")
    L.append("")
    L.append("## 0. Traceability")
    L.append("| Field | Value |\n|---|---|")
    L.append(f"| rule | {res['rule']} · registry hash `{res['registry_hash']}` · registry total {res['registry_total']} |")
    L.append(f"| git commit | `{res['git_commit']}` · production config_version `{res['config_version']}` |")
    fp = res["data_fingerprint"]
    L.append(f"| data fingerprint | `{fp['hash']}` · 1d bars {fp['bars_1d']['n']} ({fp['bars_1d']['min_ts']} → {fp['bars_1d']['max_ts']}) · "
             f"calendar {fp['calendar']['sessions']} sessions ({fp['calendar']['from']} → {fp['calendar']['to']}) · symbols read {fp['symbols_read']}, "
             f"with ≥ warm-up history {fp['symbols_with_history']} · admitted name-days {fp['eligible_name_days']} |")
    L.append(f"| sample sessions · splits · embargo | {res['sessions']} (after a {res['warmup_sessions']}-session warm-up) · train {res['splits']['train']} · "
             f"validation {res['splits']['validation']} · holdout {res['splits']['holdout']} · embargo {res['embargo_sessions']} session |")
    L.append(f"| holdout spent in this run | {', '.join(res['holdout_spent']) or 'none'} |")
    L.append(f"| last session read | {fp.get('last_session_read')}{' — CAPPED before the 23/5 start (2026-12-06): the new daily bars are not witnessed' if fp.get('capped_before_23x5') else ''} |")
    L.append(f"| exchange days with no benchmark bar | {fp.get('calendar_holes_n')} {fp.get('calendar_holes') or ''} |")
    L.append("")
    L.append("## 1. Control H0 — the same plan on every admitted name-day (1-in-10 deterministic sample), no scan")
    L.append("| Slice | cell |\n|---|---|")
    for sl in ("train", "validation"):
        c = res["H0"][sl]["ALL"]
        L.append(f"| {sl} | {_c(c)} · plans {c.get('plans')} filled {c.get('filled')} · mean cost {c.get('mean_cost_r')} R |")
    for sl in ("train", "validation"):
        for k, c in (res.get("H0_by_regime") or {}).get(sl, {}).items():
            L.append(f"| {sl} · SPY {k} | {_c(c)} |")
    L.append("")
    L.append("## 2. Group D standalone (BUY STOP above the scan day's high, stop at its low, target 2 R, next session only, 5-session time stop)")
    L.append("| Variant | Slice | cell | plans / filled | vs H0 mean R | stop+target same bar | Holm p | verdict |\n|---|---|---|---|---|---|---|---|")
    for vid, v in res["variants"].items():
        for sl in ("train", "validation"):
            c = v["cells"][sl]["ALL"]
            L.append(f"| {vid} | {sl} | {_c(c)} | {c.get('plans')} / {c.get('filled')} | {v['vs_H0'][sl]['ALL']['mean_r']} | "
                     f"{c.get('stop_and_target_same_bar')} | {v['holm_adjusted_p']['ALL'] if sl == 'validation' else ''} | "
                     f"{v['verdict']['ALL']['word'] if sl == 'validation' else ''} |")
        L.append(f"| {vid} | — | blocked by overlap: {v['blocked_overlap']} | — | — | — | — | {v['verdict']['ALL']['why']} |")
        for k, c in (v.get("by_regime") or {}).get("validation", {}).items():
            L.append(f"| {vid} | validation · SPY {k} | {_c(c)} | — | — | — | — | descriptive |")
        if v.get("holdout"):
            h = v["holdout"]
            L.append(f"| {vid} | holdout | {_c(h['cells']['ALL']) if h.get('spent') else h.get('refused')} | — | — | — | — | {h.get('verdict', '')} {h.get('why', '')} |")
    L.append("")
    L.append("## 3. Disclosure")
    L.append(f"- variants registered: {res['registry_total']} · run here: {len(res['variants'])} · Holm family size {res['registry_total']} × 3 directions")
    L.append(f"- {res['survivorship']} — long-only momentum scans are flattered by it; H0 carries the same bias, so read the scan AGAINST H0")
    L.append("- daily bars cannot order stop and target inside one bar: the STOP is taken first (conservative), counted in 'stop+target same bar'")
    L.append("- gaps: fill at the open when it opens past the entry; a gap through the stop or target exits at the open")
    L.append("- a CANDIDATE must also clear the control: its validation interval must sit above H0's mean")
    L.append("- the B0 drawdown criterion of design §7 is NOT applied in regime H (no B0 exists here; drawdowns in R are not comparable across populations of different size) — the drawdown is printed, not judged")
    L.append("- a plan whose symbol has no bar on its time-stop session is OPEN (excluded), never marked to an earlier close")
    L.append("- costs are ESTIMATES by price tier (no quotes on the free plan); EXPIRED_MTM exits are marked to the close")
    L.append("- nothing here is a signal, an order, or an instruction to trade; no edge is claimed by this file")
    return "\n".join(L)

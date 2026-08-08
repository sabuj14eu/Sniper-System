"""Strategy Factory — automated strategy discovery engine.

PRIMARY OBJECTIVE (constitutional): find statistically robust, reproducible,
OUT-OF-SAMPLE edges, with the ability to conclude that NO ROBUST EDGE EXISTS.
"No robust strategy" is a first-class, successful outcome — not a failure.

Discipline baked in, not bolted on:
- Variant families are PREDEFINED (declared before looking at results) and
  hard-capped — no free-form data dredging.
- Search runs ONLY on the SEARCH SLICE (chronologically first 80% of the
  dataset). The most recent 20% is the FINAL HOLDOUT: never touched during
  search, spent EXACTLY ONCE to confirm or kill the champion. A used holdout
  never re-arms for that experiment.
- Every variant gets the full honest treatment: engine v2 backtest,
  walk-forward, Monte Carlo. Verdicts come from OUT-OF-SAMPLE segments.
- Selection bias is disclosed: "best of N" is printed on every report.
- Deduplication by strategy hash; rejection reasons are explicit strings.
- The Factory is research-only. Nothing here can dispatch, execute, or gate
  a live trade (no such code path exists in this repository).
"""
from __future__ import annotations

from app.models.trading import Candle, Experiment
from app.services import backtest
from app.services.market_time import closed_only

MAX_VARIANTS = 24                # hard search limit per experiment
HOLDOUT_FRACTION = 0.2           # most recent 20%: final judge, one shot
MIN_EXPERIMENT_CANDLES = 1500    # so every walk-forward segment clears 200
MIN_VARIANT_TRADES = 30          # below this a variant can't pass gates
CHAMPION_OOS_PF = 1.05           # entry bar for "passing" — modest on purpose
MC_P5_FLOOR = -35.0              # tail-risk gate (5th percentile return %)

SESSION_FAMILY = [
    ("All sessions", None),
    ("No weekend", {"field": "session", "op": "in", "value": ["ASIA", "LONDON", "NEW YORK"]}),
    ("Asia only", {"field": "session", "op": "in", "value": ["ASIA"]}),
    ("London only", {"field": "session", "op": "in", "value": ["LONDON"]}),
    ("New York only", {"field": "session", "op": "in", "value": ["NEW YORK"]}),
    ("Asia + London", {"field": "session", "op": "in", "value": ["ASIA", "LONDON"]}),
    ("Weekend only", {"field": "session", "op": "in", "value": ["WEEKEND"]}),
]

EXIT_GRID = [(sl, tp) for sl in (1.0, 1.5, 2.0) for tp in (1.5, 2.0, 3.0)]

SIBLING_MARKETS = {"BTC": "ETH", "ETH": "BTC", "GOLD": "SILVER", "SILVER": "GOLD",
                   "US100": "US30", "US30": "US100", "EURUSD": "USDJPY", "USDJPY": "EURUSD"}


def _load_closed(db, symbol: str, tf: str):
    rows = (db.query(Candle).filter_by(symbol=symbol, tf=tf)
            .order_by(Candle.ts.asc()).all())
    return closed_only(rows, tf)


def split_search_holdout(candles: list) -> tuple[list, list]:
    cut = int(len(candles) * (1 - HOLDOUT_FRACTION))
    return candles[:cut], candles[cut:]


def build_variants(family: str, conditions: list[dict], params: dict) -> list[dict]:
    """Predefined families only. Declared before looking — never grown after."""
    out = []
    if family == "sessions":
        base = [c for c in conditions if c.get("field") != "session"]
        for label, extra in SESSION_FAMILY:
            conds = base + ([extra] if extra else [])
            out.append({"label": label, "conditions": conds, "params": dict(params)})
    elif family == "exits":
        for sl, tp in EXIT_GRID:
            p = {**params, "sl_atr": sl, "tp_atr": tp}
            out.append({"label": f"SL {sl} / TP {tp} ATR", "conditions": list(conditions),
                        "params": p})
    else:  # scan_seed: the scan's own conditions + the session family around them
        base = [c for c in conditions if c.get("field") != "session"]
        for label, extra in SESSION_FAMILY:
            conds = base + ([extra] if extra else [])
            out.append({"label": label, "conditions": conds, "params": dict(params)})
    return out[:MAX_VARIANTS]


def _grid_neighbors(idx: int) -> list[int]:
    """Exit-grid adjacency (3x3): parameter-stability check needs neighbors."""
    r, c = divmod(idx, 3)
    out = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = r + dr, c + dc
        if 0 <= nr < 3 and 0 <= nc < 3:
            out.append(nr * 3 + nc)
    return out


def _summarize(res: dict, wf: dict, mc: dict) -> dict:
    segs = {s.get("label"): s for s in (wf or {}).get("segments", [])}
    oos = segs.get("OUT-OF-SAMPLE", {})
    return {
        "trades": res.get("trades"), "pf": res.get("profit_factor"),
        "win_rate": res.get("win_rate"), "net_return_pct": res.get("net_return_pct"),
        "max_dd": res.get("max_dd_pct"), "avg_r": res.get("avg_r"),
        "oos_pf": oos.get("profit_factor"), "oos_wr": oos.get("win_rate"),
        "oos_trades": oos.get("trades"),
        "overfit": bool((wf or {}).get("overfit_warning")),
        "mc_p5": (mc or {}).get("p5_return_pct") if (mc or {}).get("ok") else None,
        "by_session": {k: {"n": v.get("n"), "pf": v.get("pf"), "total_r": v.get("total_r")}
                       for k, v in (res.get("by_session") or {}).items()},
    }


def robustness(summary: dict) -> dict:
    """Documented score. Gates first (reasons are explicit), then:
    score = OOS_PF − 0.01·maxDD − 0.005·max(0, 100−trades).
    OOS decides; drawdown and small samples subtract; raw return is absent
    from the formula ON PURPOSE."""
    reasons = []
    pf, oos_pf = summary.get("pf"), summary.get("oos_pf")
    trades = summary.get("trades") or 0
    if oos_pf is None or (isinstance(oos_pf, float) and oos_pf != oos_pf):
        reasons.append("no out-of-sample result (segment too thin)")
    elif oos_pf < CHAMPION_OOS_PF:
        reasons.append(f"OOS PF {oos_pf} below the {CHAMPION_OOS_PF} gate")
    if trades < MIN_VARIANT_TRADES:
        reasons.append(f"{trades} trades < {MIN_VARIANT_TRADES} (luck not excludable)")
    if summary.get("overfit"):
        reasons.append("walk-forward flags possible overfitting")
    mc_p5 = summary.get("mc_p5")
    if mc_p5 is not None and mc_p5 < MC_P5_FLOOR:
        reasons.append(f"Monte Carlo p5 {mc_p5}% breaches {MC_P5_FLOOR}% tail floor")
    if reasons:
        return {"passed": False, "score": None, "reasons": reasons}
    dd = summary.get("max_dd") or 0.0
    score = round(oos_pf - 0.01 * dd - 0.005 * max(0, 100 - trades), 3)
    return {"passed": True, "score": score, "reasons": []}


def run_experiment(db, user_id: int, name: str, family: str, symbol: str, tf: str,
                   conditions: list[dict], params: dict, evidence: dict | None = None) -> Experiment:
    """Sequential in-process queue: each variant is a full engine-v2 run on
    the SEARCH SLICE only. The holdout stays untouched here — always."""
    exp = Experiment(user_id=user_id, name=name[:160], family=family, symbol=symbol,
                     tf=tf, base_conditions=conditions, base_params=params,
                     status="running", evidence=evidence or {})
    db.add(exp)
    db.flush()

    candles = _load_closed(db, symbol, tf)
    if len(candles) < MIN_EXPERIMENT_CANDLES:
        exp.status = "failed"
        exp.verdict = "INSUFFICIENT DATA"
        exp.dataset = {"count": len(candles),
                       "error": f"need ≥{MIN_EXPERIMENT_CANDLES} closed candles, have {len(candles)}"}
        db.commit()
        return exp

    search, holdout = split_search_holdout(candles)
    validation = backtest.validate_candles(search, tf, symbol)
    exp.dataset = {"count": len(candles), "search": len(search), "holdout": len(holdout),
                   "start": validation.get("start"), "end": validation.get("end"),
                   "engine_version": backtest.ENGINE_VERSION,
                   "validation_status": validation.get("status")}

    variants = build_variants(family, conditions, params)
    seen_hashes: set[str] = set()
    rows = []
    for v in variants:
        h = backtest.strategy_hash(symbol, tf, v["conditions"], v["params"])
        if h in seen_hashes:
            rows.append({**v, "hash": h, "summary": None, "robustness":
                         {"passed": False, "score": None,
                          "reasons": ["duplicate of an earlier variant (same hash)"]}})
            continue
        seen_hashes.add(h)
        res = backtest.run_backtest(search, v["conditions"], **v["params"])
        if not res.get("ok"):
            rows.append({**v, "hash": h, "summary": None, "robustness":
                         {"passed": False, "score": None, "reasons": [res.get("error", "run failed")]}})
            continue
        wf = backtest.walk_forward(search, v["conditions"], **v["params"])
        mc = backtest.monte_carlo(res["trade_list"], risk_pct=v["params"].get("risk_pct", 1.0))
        summary = _summarize(res, wf, mc)
        rows.append({**v, "hash": h, "summary": summary, "robustness": robustness(summary)})

    # Parameter stability (exit grid only): an isolated peak — much better
    # than every neighbor — is curve-fitting's signature, not an edge.
    if family == "exits":
        for i, row in enumerate(rows):
            rb = row["robustness"]
            if not rb["passed"]:
                continue
            neigh = [rows[j]["summary"].get("oos_pf") for j in _grid_neighbors(i)
                     if rows[j].get("summary") and rows[j]["summary"].get("oos_pf") is not None]
            mine = row["summary"].get("oos_pf")
            if neigh and mine is not None:
                avg = sum(neigh) / len(neigh)
                if avg <= 0 or mine > 1.35 * max(avg, 0.01):
                    rb["score"] = round(rb["score"] - 0.15, 3)
                    rb["reasons"].append("isolated parameter peak vs neighbors (-0.15 stability penalty)")

    passing = [r for r in rows if r["robustness"]["passed"]]
    passing.sort(key=lambda r: -r["robustness"]["score"])
    exp.variants = rows
    if passing:
        exp.verdict = "CHAMPION (holdout pending)"
        exp.champion = {
            "label": passing[0]["label"], "hash": passing[0]["hash"],
            "conditions": passing[0]["conditions"], "params": passing[0]["params"],
            "score": passing[0]["robustness"]["score"], "summary": passing[0]["summary"],
            "challenger": {"label": passing[1]["label"], "hash": passing[1]["hash"],
                           "score": passing[1]["robustness"]["score"]} if len(passing) > 1 else None,
            "selection_note": f"best of {len(rows)} predefined variants — "
                              "selection bias expected; the holdout is the referee",
        }
    else:
        exp.verdict = "NO ROBUST STRATEGY"
        exp.champion = {}
    exp.holdout = {"used": False}
    exp.status = "done"
    db.commit()
    return exp


def confirm_holdout(db, exp: Experiment) -> dict:
    """THE one shot. Runs the champion on the final holdout slice exactly
    once; the flag never resets, pass or fail."""
    if exp.holdout.get("used"):
        return {"error": "Holdout already spent — one shot per experiment, no re-arms."}
    if not exp.champion:
        return {"error": "No champion to confirm — verdict was NO ROBUST STRATEGY."}
    candles = _load_closed(db, exp.symbol, exp.tf)
    _, holdout = split_search_holdout(candles)
    res = backtest.run_backtest(holdout, exp.champion["conditions"], **exp.champion["params"])
    if not res.get("ok"):
        result = {"used": True, "confirmed": False, "error": res.get("error"),
                  "note": "holdout run failed — champion unconfirmed; holdout spent"}
    else:
        pf, trades = res.get("profit_factor"), res.get("trades") or 0
        confirmed = pf is not None and pf >= 1.0 and trades >= 10
        result = {"used": True, "confirmed": bool(confirmed),
                  "pf": pf, "trades": trades, "win_rate": res.get("win_rate"),
                  "net_return_pct": res.get("net_return_pct"),
                  "note": ("champion CONFIRMED on unseen data" if confirmed else
                           f"champion FAILED the holdout (PF {pf}, {trades} trades) — "
                           "discard it; this is the system working, not failing")}
    exp.holdout = result
    exp.verdict = ("CHAMPION CONFIRMED" if result.get("confirmed")
                   else "CHAMPION FAILED HOLDOUT" if not result.get("error")
                   else exp.verdict)
    db.commit()
    return result


def cross_market(db, exp: Experiment) -> dict:
    """Does the champion survive on the sibling market? A real edge should
    not catastrophically invert on a correlated instrument."""
    if not exp.champion:
        return {"error": "No champion — nothing to cross-validate."}
    sibling = SIBLING_MARKETS.get(exp.symbol)
    if not sibling:
        return {"error": f"No sibling market defined for {exp.symbol}."}
    candles = _load_closed(db, sibling, exp.tf)
    if len(candles) < backtest.MIN_CANDLES:
        return {"error": f"{sibling} {exp.tf}: insufficient data ({len(candles)} candles)."}
    search, _ = split_search_holdout(candles)  # sibling holdout stays virgin too
    res = backtest.run_backtest(search, exp.champion["conditions"], **exp.champion["params"])
    if not res.get("ok"):
        result = {"sibling": sibling, "error": res.get("error")}
    else:
        pf = res.get("profit_factor")
        result = {"sibling": sibling, "pf": pf, "trades": res.get("trades"),
                  "win_rate": res.get("win_rate"),
                  "survives": pf is not None and pf >= 0.9,
                  "note": ("edge does not catastrophically fail on the sibling"
                           if pf is not None and pf >= 0.9 else
                           "edge collapses on the sibling — treat the champion with suspicion")}
    exp.crossmarket = result
    db.commit()
    return result


def ablation(db, exp: Experiment) -> dict:
    """Honest pre-ML feature importance: re-run the champion with each
    condition removed. contribution = champion OOS PF − ablated OOS PF.
    ≤ 0 means the condition adds nothing out-of-sample."""
    if not exp.champion:
        return {"error": "No champion — nothing to ablate."}
    conds = exp.champion["conditions"]
    if len(conds) < 2:
        return {"error": "Champion has fewer than 2 conditions — ablation is meaningless."}
    candles = _load_closed(db, exp.symbol, exp.tf)
    search, _ = split_search_holdout(candles)
    base_oos = (exp.champion.get("summary") or {}).get("oos_pf")
    rows = []
    for i, c in enumerate(conds):
        rest = conds[:i] + conds[i + 1:]
        wf = backtest.walk_forward(search, rest, **exp.champion["params"])
        segs = {s.get("label"): s for s in wf.get("segments", [])}
        ab_oos = segs.get("OUT-OF-SAMPLE", {}).get("profit_factor")
        contribution = (round(base_oos - ab_oos, 3)
                        if base_oos is not None and ab_oos is not None else None)
        rows.append({"condition": c, "ablated_oos_pf": ab_oos, "contribution": contribution,
                     "verdict": ("adds edge" if contribution is not None and contribution > 0.03
                                 else "adds nothing out-of-sample — removal candidate"
                                 if contribution is not None else "not measurable")})
    result = {"base_oos_pf": base_oos, "conditions": rows}
    exp.ablation = result
    db.commit()
    return result

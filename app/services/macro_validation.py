"""📏 MACRO VALIDATION — walk-forward, baselines, a sealed final holdout
(v5.152, Shyam's review P1 items 5–9).

Laws, enforced here:
- the weights are the fixed baseline; nothing here tunes them, and nothing
  here reads the FINAL holdout until a human SPENDS it, once, with the
  actor and time written to the audit log (`spend_holdout`);
- observations are grouped by independent EVENT: one engine board per
  day is one event (the four asset calls made from it are correlated and
  never counted as four independent trials); one release instant is one
  event in the reaction tables, whatever the number of assets;
- walk-forward: calendar-month folds in time order; every fold's rows are
  scored by the fixed rule only — there is nothing to fit, so the folds
  show STABILITY, not optimisation;
- every number carries its n and a Wilson interval; net return is the
  signed horizon move minus a round-trip spread cost named per asset;
  MAE/MFE are read from stored 1d candles over the horizon;
- baselines: persistence (the previous scored call's direction),
  always-UP, always-DOWN, and each component's own sign; the engine's
  VALUE ADDED is its accuracy minus the best baseline's, with both
  intervals shown — "better" is never said when the intervals overlap;
- the ladder word is reproducible from the stored rows alone:
  RECORDED (<20 scored events) → PRELIMINARY (≥20) → VALIDATED (≥50
  walk-forward events, Wilson low >50 %, above every baseline's upper
  bound) → TRADING-USEFUL (validated AND net return after cost >0 with
  Wilson low >50 % AND the FINAL holdout, spent once, agrees in sign).
Read-only: nothing here imports an order path, a broker connection or a flag.
"""
from __future__ import annotations

import json
import logging
import math
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import mean

from sqlalchemy.orm import Session

from app.models.platform import SystemSetting
from app.models.trading import Candle, MacroPrediction
from app.models.user import utcnow
from app.services.market_time import aware

log = logging.getLogger("brotherbot.macro_validation")

RULE = "macro-validation-v1"
RECORDED_N, PRELIM_N, VALIDATED_N = 1, 20, 50
HOLDOUT_SHARE = 0.2
SEAL_PREFIX = "macro:holdout_spent:"       # SystemSetting key per experiment (family or asset)
ASSETS = ("USD", "GOLD", "SILVER", "US100")
SYMBOL_OF = {"USD": "DXY", "GOLD": "GOLD", "SILVER": "SILVER", "US100": "US100"}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    if n == 0:
        return None, None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return round((centre - half) * 100, 1), round((centre + half) * 100, 1)


# ── the FINAL holdout seal ────────────────────────────────────────────────
def holdout_spent(db: Session, experiment: str) -> dict | None:
    row = db.query(SystemSetting).filter_by(key=SEAL_PREFIX + experiment).first()
    if row is None or not row.value:
        return None
    try:
        return json.loads(row.value)
    except ValueError:
        return None


def spend_holdout(db: Session, experiment: str, actor: str, keys: list[str], note: str = "") -> dict:
    """Reveal the FINAL holdout of one experiment ONCE. The keys revealed
    (release instants or event days) are frozen in the record: rows that
    arrive later form a NEW sealed holdout; a spent seal is never re-armed
    and never un-spent. Written to the audit log with its actor."""
    from app.services.audit import audit

    existing = holdout_spent(db, experiment)
    if existing:
        return existing                              # spent once; the second spend changes nothing
    rec = {"experiment": experiment, "actor": actor, "at": utcnow().isoformat(),
           "keys": sorted(str(k) for k in keys), "note": note[:200]}
    row = db.query(SystemSetting).filter_by(key=SEAL_PREFIX + experiment).first()
    if row is None:
        row = SystemSetting(key=SEAL_PREFIX + experiment)
        db.add(row)
    row.value = json.dumps(rec)
    audit(db, "macro_holdout_spend", f"{experiment}: {len(rec['keys'])} key(s) revealed — {note[:120]}",
          actor=actor, commit=False)
    db.commit()
    return rec


def experiment_keys(db: Session, experiment: str) -> list[str]:
    """The chronological keys of one experiment: board-days for
    `calls:<ASSET>`, release instants for `reactions:<FAMILY>`."""
    kind, _, name = experiment.partition(":")
    if kind == "calls" and name in ASSETS:
        rows = (db.query(MacroPrediction).filter(MacroPrediction.rule == f"macro-engine-v1:{name}").all())
        return sorted({aware(r.made_at).date().isoformat() for r in rows})
    if kind == "reactions" and name:
        from app.models.trading import MacroReaction
        from app.services.macro_reactions import RULE as RRULE

        rows = (db.query(MacroReaction).filter(MacroReaction.ruleset == RRULE, MacroReaction.family == name,
                                               MacroReaction.overlap_n == 0).all())
        return sorted({aware(r.release_at).isoformat() for r in rows})
    raise ValueError(f"unknown experiment {experiment!r}: calls:<ASSET> or reactions:<FAMILY>")


def split_holdout(keys: list, spent: dict | None) -> dict:
    """Chronological keys → search / final; the final is REVEALED only for
    the keys a spend named; later keys stay SEALED."""
    keys = sorted(keys)
    k = max(1, int(round(len(keys) * HOLDOUT_SHARE))) if len(keys) >= 5 else 0
    final = set(keys[-k:]) if k else set()
    revealed = {x for x in final if spent and str(x) in set(spent.get("keys", []))}
    return {"search": [x for x in keys if x not in final], "final": sorted(final),
            "revealed": sorted(revealed), "sealed": sorted(final - revealed),
            "spent": spent}


# ── the engine's recorded calls: walk-forward with baselines ─────────────
def _cost_pct(db: Session, symbol: str) -> tuple[float | None, str]:
    """Round-trip spread cost in % of price from the newest stored 1m
    candles (points × point size ÷ price, ×2), named; None when unknown."""
    from app.services.macro_reactions import point_size

    rows = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == "1m", Candle.spread.isnot(None))
            .order_by(Candle.ts.desc()).limit(200).all())
    if not rows:
        return None, "no stored 1m candle carries a spread — cost UNKNOWN, net return not computed"
    point, src = point_size(db, symbol)
    if point is None:
        return None, f"{src} — cost UNKNOWN, net return not computed"
    px = mean(c.close for c in rows if c.close) or 0
    if not px:
        return None, "no price"
    pts = mean(float(c.spread) for c in rows)
    return round(2 * pts * point / px * 100, 5), f"round trip = 2 × {pts:.1f} pts × {point} ÷ {px:.4g} ({src}); commission not in the data"


def _excursions(db: Session, symbol: str, made_at: datetime, resolves_at: datetime, ref: float | None, direction: str):
    if ref in (None, 0) or direction not in ("UP", "DOWN"):
        return None, None
    bars = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == "1d",
                                    Candle.ts > made_at, Candle.ts <= resolves_at).all())
    if not bars:
        return None, None
    hi = max(b.high for b in bars) / ref * 100 - 100
    lo = min(b.low for b in bars) / ref * 100 - 100
    return (round(hi, 3), round(lo, 3)) if direction == "UP" else (round(-lo, 3), round(-hi, 3))


def _rows(db: Session, rule_prefix: str) -> list[MacroPrediction]:
    return (db.query(MacroPrediction)
            .filter(MacroPrediction.rule.like(f"{rule_prefix}:%"),
                    MacroPrediction.outcome.in_(("HIT", "MISS", "FLAT")))
            .order_by(MacroPrediction.made_at.asc()).all())


def _acc(rows: list) -> dict:
    dec = [r for r in rows if r.outcome in ("HIT", "MISS")]
    k = sum(1 for r in dec if r.outcome == "HIT")
    lo, hi = wilson(k, len(dec))
    return {"n": len(rows), "decided": len(dec), "hits": k, "flat": len(rows) - len(dec),
            "accuracy": round(k / len(dec) * 100, 1) if dec else None, "wilson_low": lo, "wilson_high": hi}


def _move(r: MacroPrediction) -> float | None:
    if r.ref_price in (None, 0) or r.settle_price is None:
        return None
    return (r.settle_price - r.ref_price) / r.ref_price * 100


def _signed(r: MacroPrediction, direction: str | None = None) -> float | None:
    m = _move(r)
    d = direction or r.direction
    if m is None or d not in ("UP", "DOWN"):
        return None
    return m if d == "UP" else -m


def walk_forward(db: Session, rule_prefix: str = "macro-engine-v1", now: datetime | None = None) -> dict:
    """Per asset: event-grouped, month-folded, baselines beside, final
    holdout sealed until spent. Every number carries its n."""
    now = aware(now) if now else datetime.now(timezone.utc)
    rows = _rows(db, rule_prefix)
    out = {"rule": RULE, "as_of": now, "assets": {}, "events": 0,
           "promotion": {"RECORDED": f"≥{RECORDED_N} scored event", "PRELIMINARY": f"≥{PRELIM_N} scored events",
                         "VALIDATED": (f"≥{VALIDATED_N} walk-forward events, Wilson low >50 %, accuracy above every "
                                       "baseline's Wilson HIGH"),
                         "TRADING-USEFUL": ("VALIDATED and net return after round-trip spread cost >0 with Wilson low "
                                            ">50 % on positive-return events, and the FINAL holdout spent once agrees")},
           "note": ("the weights are the fixed baseline — nothing here tunes them; one board-day is one event; "
                    "folds are calendar months in time order; the FINAL holdout (newest 20 % of event-days) is "
                    "sealed until a human spends it once, with the actor in the audit log")}
    by_asset: dict[str, list] = defaultdict(list)
    for r in rows:
        by_asset[r.rule.split(":")[-1]].append(r)
    all_days = sorted({aware(r.made_at).date().isoformat() for r in rows})
    out["events"] = len(all_days)
    for asset in ASSETS:
        ars = by_asset.get(asset, [])
        days = sorted({aware(r.made_at).date().isoformat() for r in ars})
        spent = holdout_spent(db, f"calls:{asset}")
        split = split_holdout(days, spent)
        search = [r for r in ars if aware(r.made_at).date().isoformat() in set(split["search"])]
        revealed = [r for r in ars if aware(r.made_at).date().isoformat() in set(split["revealed"])]
        sealed_n = sum(1 for r in ars if aware(r.made_at).date().isoformat() in set(split["sealed"]))
        # folds
        folds = defaultdict(list)
        for r in search:
            folds[aware(r.made_at).strftime("%Y-%m")].append(r)
        fold_rows = [{"fold": m, **_acc(v)} for m, v in sorted(folds.items())]
        # baselines on the same search rows
        decided = [r for r in search if r.outcome in ("HIT", "MISS")]
        up_k = sum(1 for r in decided if (_move(r) or 0) > 0)
        base = {"always_UP": _acc_from(up_k, len(decided)), "always_DOWN": _acc_from(len(decided) - up_k, len(decided))}
        prev_dir, pk, pn = None, 0, 0
        for r in sorted(ars, key=lambda x: x.made_at):
            if r.outcome in ("HIT", "MISS") and prev_dir in ("UP", "DOWN"):
                m = _move(r)
                if m is not None:
                    pn += 1
                    pk += 1 if (m > 0) == (prev_dir == "UP") else 0
            if r.direction in ("UP", "DOWN"):
                prev_dir = r.direction
        base["persistence"] = _acc_from(pk, pn)
        # component value: the sign of each component alone
        comp: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for r in decided:
            m = _move(r)
            for name, score in ((r.inputs or {}).get("components") or {}).items():
                if score in (None, 0) or m is None:
                    continue
                comp[name][1] += 1
                comp[name][0] += 1 if (m > 0) == (score > 0) else 0
        components = {k: _acc_from(v[0], v[1]) for k, v in comp.items()}
        engine = _acc(search)
        cost, cost_note = _cost_pct(db, SYMBOL_OF[asset])
        signed = [s for s in (_signed(r) for r in search) if s is not None]
        net = None
        if signed and cost is not None:
            nets = [s - cost for s in signed]
            pos = sum(1 for x in nets if x > 0)
            lo, hi = wilson(pos, len(nets))
            net = {"n": len(nets), "mean_gross": round(mean(signed), 3), "mean_net": round(mean(nets), 3),
                   "positive": pos, "positive_wilson_low": lo, "positive_wilson_high": hi}
        exc = [e for e in (_excursions(db, SYMBOL_OF[asset], aware(r.made_at), aware(r.resolves_at), r.ref_price, r.direction)
                           for r in search) if e != (None, None)]
        mfe = round(mean(e[0] for e in exc), 3) if exc else None
        mae = round(mean(e[1] for e in exc), 3) if exc else None
        # calibration by completeness bins
        bins: dict[str, list] = defaultdict(list)
        for r in decided:
            c = float(r.confidence or 0)
            c = c * 100 if 0 < c <= 1 else c       # engine calls store completeness as a 0–1 fraction
            bins["≤60%" if c <= 60 else "60–85%" if c <= 85 else ">85%"].append(r)
        calibration = {b: _acc(v) for b, v in bins.items()}
        best_base = max((v for v in base.values() if v.get("wilson_high") is not None),
                        key=lambda v: v["accuracy"] or 0, default=None)
        value_added = None
        if engine["accuracy"] is not None and best_base and best_base["accuracy"] is not None:
            value_added = {"vs": [k for k, v in base.items() if v is best_base][0],
                           "delta_pct": round(engine["accuracy"] - best_base["accuracy"], 1),
                           "separated": bool(engine["wilson_low"] is not None and best_base["wilson_high"] is not None
                                             and engine["wilson_low"] > best_base["wilson_high"])}
        ladder, why = _ladder(engine, value_added, net, revealed, len(search), sealed_n, spent)
        out["assets"][asset] = {
            "events_search": len(set(split["search"])), "events_final": len(split["final"]),
            "events_revealed": len(split["revealed"]), "events_sealed": len(split["sealed"]),
            "spent": spent, "engine": engine, "folds": fold_rows, "baselines": base, "components": components,
            "value_added": value_added, "cost_pct_round_trip": cost, "cost_note": cost_note, "net": net,
            "mfe_mean_pct": mfe, "mae_mean_pct": mae, "calibration": calibration,
            "final_holdout": (_acc(revealed) if revealed else {"n": 0, "sealed": True}),
            "ladder": ladder, "why": why}
    return out


def _acc_from(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"n": n, "hits": k, "accuracy": round(k / n * 100, 1) if n else None, "wilson_low": lo, "wilson_high": hi}


def _ladder(engine: dict, value_added: dict | None, net: dict | None, revealed: list, n_search: int,
            sealed_n: int, spent: dict | None) -> tuple[str, str]:
    n_ev = engine["decided"]
    if n_ev < RECORDED_N:
        return "NO RECORD", "no scored call yet — the horizon has not closed on any"
    if n_ev < PRELIM_N:
        return "RECORDED", f"{n_ev} scored event(s) — under the {PRELIM_N} floor, luck not a result"
    status, why = "PRELIMINARY", f"{n_ev} scored events; a pattern may be looked at, not relied on"
    if (n_ev >= VALIDATED_N and engine.get("wilson_low") is not None and engine["wilson_low"] > 50
            and value_added and value_added.get("separated")):
        status = "VALIDATED"
        why = (f"{n_ev} walk-forward events, accuracy {engine['accuracy']}% (Wilson low {engine['wilson_low']}%) "
               f"above the best baseline's upper bound")
        if net and net.get("positive_wilson_low") and net["positive_wilson_low"] > 50 and net["mean_net"] > 0:
            if spent and revealed:
                rv = _acc(revealed)
                if rv["accuracy"] is not None and rv["accuracy"] > 50:
                    status = "TRADING-USEFUL"
                    why += f"; net after cost {net['mean_net']:+.3f}% and the spent FINAL holdout agrees (n={rv['decided']})"
                else:
                    why += "; the spent FINAL holdout does NOT agree — stays VALIDATED"
            else:
                why += f"; net after cost positive — FINAL holdout SEALED ({sealed_n} rows), a human must spend it once"
    elif n_ev < VALIDATED_N:
        why += f"; {VALIDATED_N - n_ev} more events to the VALIDATED floor"
    return status, why

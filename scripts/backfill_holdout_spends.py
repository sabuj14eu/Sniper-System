"""v5.27 (PLAT-HOLDOUT-1) — record the holdout looks that ALREADY HAPPENED.

Before v5.27 the Model Lab evaluated its test slice on every training
run. Those looks happened; a label cannot un-happen them. This script
inserts ONE `holdout_spends` row per experiment key for the FIRST legacy
model that carried test metrics, so the key reads SPENT from here on and
no retrain of that hypothesis gets a second look. Nothing on the model
rows is rewritten (their stored test metrics stay as measured).

Dry-run by default. `--apply` writes.

Linux box: cd /srv/brotherbot && docker compose exec app python -m scripts.backfill_holdout_spends
"""
from __future__ import annotations

import sys

from app.database import SessionLocal
from app.models.trading import HoldoutSpend, MLModel
from app.models.user import utcnow
from app.services.modellab import LEGACY, features_hash, holdout_state


def run(db, apply: bool = False) -> dict:
    out = {"apply": apply, "recorded": [], "already": [], "skipped": 0}
    seen: set[str] = set()
    for m in db.query(MLModel).order_by(MLModel.id.asc()).all():
        st = holdout_state(db, m)
        if st["state"] != LEGACY:
            out["skipped"] += 1
            continue
        key = st["experiment_key"]
        if key in seen or db.query(HoldoutSpend).filter_by(experiment_key=key).first():
            out["already"].append({"model_id": m.id, "experiment_key": key[:12]})
            continue
        seen.add(key)
        out["recorded"].append({"model_id": m.id, "symbol": m.symbol, "tf": m.tf,
                                "horizon": m.horizon_bars, "experiment_key": key[:12]})
        if apply:
            db.add(HoldoutSpend(
                experiment_key=key, user_id=m.user_id, model_id=m.id,
                symbol=m.symbol, tf=m.tf, horizon_bars=m.horizon_bars,
                engine_version=m.engine_version,
                features_hash=features_hash(m.features or None),
                actor="backfill-v5.27",
                result={**(m.metrics or {}).get("test", {}), "state": "SPENT",
                        "note": "evaluated at training under pre-v5.27 code — "
                                "recorded after the fact; that look happened"},
                spent_at=m.created_at or utcnow()))
    if apply:
        db.commit()
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    apply = "--apply" in argv
    db = SessionLocal()
    try:
        out = run(db, apply=apply)
    finally:
        db.close()
    tag = "APPLIED" if apply else "DRY RUN"
    print(f"{tag}: {len(out['recorded'])} experiment(s) recorded as spent, "
          f"{len(out['already'])} already recorded, {out['skipped']} model(s) not legacy")
    for r in out["recorded"]:
        print(f"  model #{r['model_id']} {r['symbol']} {r['tf']} +{r['horizon']} "
              f"experiment {r['experiment_key']}…")
    if not apply and out["recorded"]:
        print("re-run with --apply to write")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

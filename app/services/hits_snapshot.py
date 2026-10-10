"""The hit check as a snapshot (v5.128). scripts.signal_hit_check.run is
the computation; this names it for the snapshot store. The 14-day default
is warmed by the sweeper; any other `days` is made on first ask and served
from then on. Research evidence; it gates nothing and sends nothing."""
from __future__ import annotations

from app.services import snapshots as S

HITS_DEFAULT_DAYS = 14
HITS_TTL_S = 600


def _compute(days: int):
    def _run(db):
        from scripts.signal_hit_check import run

        return run(db, days=days, include_all=True)
    return _run


def hits_snapshot(days: int = HITS_DEFAULT_DAYS) -> S.Snapshot:
    days = max(1, min(int(days), 60))
    return S.get_or_create(f"hits-{days}", _compute(days), ttl_s=HITS_TTL_S,
                           warm_in_sweep=(days == HITS_DEFAULT_DAYS))


HITS = hits_snapshot(HITS_DEFAULT_DAYS)          # registered at import so the sweeper warms it

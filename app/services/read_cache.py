"""60-second TTL cache for evidence read models (v4.82, bot-session perf
order #1 — "they full-scan lane_observations per page view").

These are PURE read models over the lane tables. The underlying data
changes at most once per closed 15m bar (the sweeper writes once a
minute), yet every /desk view recomputed all of them from full scans —
measured on the box as request queuing at 0.35% CPU. A 60-second
per-process cache can never show a verdict older than one sweep cycle,
so no Freshness Law property changes: the *data* the models read was
already at-most-a-minute old.

Bypassed under pytest, where tests write-then-read within one second.
"""
from __future__ import annotations

import os
import time


def ttl_cache(seconds: int = 60):
    """Cache by (args-after-db, kwargs); the Session argument is
    deliberately NOT part of the key — every session reads the same
    committed rows, and a Session is unhashable anyway."""
    def deco(fn):
        store: dict = {}

        def wrapper(db, *a, **kw):
            if "PYTEST_CURRENT_TEST" in os.environ:
                return fn(db, *a, **kw)
            key = (a, tuple(sorted(kw.items())))
            hit = store.get(key)
            now = time.monotonic()
            if hit is not None and now - hit[0] < seconds:
                return hit[1]
            val = fn(db, *a, **kw)
            store[key] = (now, val)
            return val

        wrapper.__name__ = fn.__name__
        wrapper.__doc__ = fn.__doc__
        wrapper.__wrapped__ = fn
        return wrapper
    return deco

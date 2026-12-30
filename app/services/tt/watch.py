"""Trading Terminal — which names the Market Watch holds (5.310). No order is built, checked or sent here.

Seen on the real account on 30 Dec 2026: the default list held `US100`, IC Markets calls that index `USTEC`, and the
row stood without a quote for ever. Shyam: "if you update USTEC then can update. before i think automatic come all
signalmash asset here."

Two rules, and nothing is invented in either:

1. **The Market Watch speaks the BROKER'S names**, because that is what the service asks the broker for and what an
   order names. A watched name the broker does not offer is replaced by the broker's own name for the same asset,
   when one is known here AND the broker's own symbol list (which the service reports once per login) holds it. A
   name with no such match stays as it is and shows that it has no quote.
2. **A list nobody has edited follows the platform**: the old default, then every asset the platform holds candles
   for (`desk.tracked_symbols`, the list the desk itself offers), each by the broker's name. An asset this broker
   does not offer under a known name is NOT quoted and is NAMED on the page, never dropped in silence (a name of the
   old default too). The first
   edit on the page stores the list as it then stands, and from there it is the user's.

Before the broker has said what it offers, nothing is changed: the list goes out as stored.

Where the names come from: `webhooks.SYMBOL_ALIASES` read backwards (broker name -> platform asset, the map every
ingest already uses; it holds `USTEC` -> `US100`). No second list is kept here, and the module that reads the live
chart feed is not imported (`tests/test_chart_bridge.py`: only its one owner may).
"""
from __future__ import annotations

import time
from typing import Any, Callable, Iterable

from app.services.tt import core

MAX_WATCH = 40            # what `POST .../watch` accepts
AUTO_MAX = 32             # an automatic list stays under it, so a symbol can still be added on the page
ASSETS_TTL_S = 600.0      # the service asks every second; the platform's asset list is walked once in ten minutes
ASSETS_RETRY_S = 60.0     # after a read that failed

_ASSETS: dict[str, Any] = {"at": None, "names": []}
_REVERSE: dict[str, list[str]] = {}


def _reverse() -> dict[str, list[str]]:
    """platform asset -> the broker names that fold onto it, in the order `SYMBOL_ALIASES` declares them."""
    if not _REVERSE:
        from app.routers.webhooks import SYMBOL_ALIASES
        for broker, asset in SYMBOL_ALIASES.items():
            _REVERSE.setdefault(asset, []).append(broker)
    return _REVERSE


def candidates(name: str) -> list[str]:
    """The names one asset may carry at a broker: itself first, then the known aliases in their declared order."""
    name = (name or "").strip()
    if not name:
        return []
    out = [name]
    for c in _reverse().get(name.upper(), []):
        if c not in out:
            out.append(c)
    return out


def broker_name(name: str, offered: Iterable[str]) -> str | None:
    """The name THIS broker offers for `name`, or None. A name the broker offers is never replaced."""
    have = offered if isinstance(offered, (set, frozenset)) else set(offered or ())
    for c in candidates(name):
        if c in have:
            return c
    return None


def resolve(names: Iterable[str] | None, offered: Iterable[str]) -> list[str]:
    """A stored list by the broker's names: order kept, each name once, an unmatched name left as it is."""
    have = offered if isinstance(offered, (set, frozenset)) else set(offered or ())
    out: list[str] = []
    for n in names or []:
        n = str(n)
        b = broker_name(n, have) or n
        if b not in out:
            out.append(b)
    return out


def platform_assets(db: Any, clock: Callable[[], float] = time.monotonic) -> list[str]:
    """Every asset the platform holds candles for, kept for ten minutes. Unreadable is no assets, never a crash.

    It is read through a session of its OWN: the caller's session is in the middle of the service's state push, and a
    read that fails there would spoil that transaction. `db` is not used for it.
    """
    now = clock()
    if _ASSETS["at"] is not None and 0 <= now - _ASSETS["at"] < ASSETS_TTL_S:
        return list(_ASSETS["names"])
    own = None
    try:
        from app.database import SessionLocal
        from app.services import desk
        own = SessionLocal()
        names = sorted(str(s) for s in desk.tracked_symbols(own))
    except Exception:                       # noqa: BLE001 - a Market Watch must not fail because a list could not be read
        _ASSETS["at"] = now - ASSETS_TTL_S + ASSETS_RETRY_S      # what was last read, or nothing; asked again in a minute
        return list(_ASSETS["names"])
    finally:
        if own is not None:
            own.close()
    _ASSETS.update(at=now, names=names)
    return list(names)


def watch_for(db: Any, acc: Any, st: Any) -> dict:
    """{"watch": names, "auto": the list is not the user's own, "not_offered": platform assets this broker has no
    known name for, "known": the broker has said what it offers}."""
    stored = [str(s) for s in (getattr(acc, "watch", None) or [])]
    auto = not stored or stored == list(core.DEFAULT_WATCH)
    every = getattr(st, "all_symbols", None) if st is not None else None
    if not every:
        return {"watch": stored or list(core.DEFAULT_WATCH), "auto": auto, "not_offered": [], "known": False}
    have = set(every)
    if not auto:
        return {"watch": resolve(stored, have), "auto": False, "not_offered": [], "known": True}
    watch: list[str] = []
    missing: list[str] = []
    for n in list(core.DEFAULT_WATCH) + platform_assets(db):
        b = broker_name(n, have)
        if b is None:
            if n not in missing:
                missing.append(n)
        elif b not in watch and len(watch) < AUTO_MAX:
            watch.append(b)
    return {"watch": watch, "auto": True, "not_offered": missing, "known": True}

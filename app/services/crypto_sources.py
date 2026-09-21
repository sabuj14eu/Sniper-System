"""🏷️ SOURCE TIERS — the loader, which names no domain (v5.67).

Every publisher and every tier lives in `config/crypto_sources.yaml`.
**This module names none of them**, and a test asserts it: adding a
source must be an edit to a data file and a test, never a change to
Python, or the registry slowly becomes a pile of conditionals nobody can
audit.

A TIER SAYS WHO WROTE IT, NOT WHETHER IT IS TRUE. Tier 1 buys ordering
and provenance; it buys no shortcut past validation, and a tier-1 item is
still `direction: UNKNOWN`.

UNLISTED IS NOT TIER 5. A publisher absent from the file is tier UNKNOWN
— "we do not know who this is" — and may carry evidence as ordinary
press. Defaulting it to social would silently bar every unlisted wire
service, and the first draft of this lookup did exactly that by matching
the stem "t" (from t.me) inside the word "Times".
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml

RULE = "crypto-source-tiers-v1"
CONFIG = Path(__file__).resolve().parents[2] / "config" / "crypto_sources.yaml"

TIER_SOCIAL = 5
SENTIMENT_ONLY_NOTE = (
    "social post — collected as SENTIMENT ONLY. It cannot raise confidence "
    "in an event and cannot corroborate one: five influencers repeating a "
    "claim are one unverified claim, not five sources")


@lru_cache(maxsize=1)
def _registry() -> dict:
    """{domain: tier}, {tier: label}, floor. Cached; data, not code."""
    try:
        raw = yaml.safe_load(CONFIG.read_text()) or {}
    except FileNotFoundError:
        return {"domains": {}, "labels": {}, "floor": 4,
                "fault": f"source-tier registry not found at {CONFIG} — it is "
                         f"probably missing from the container image"}
    except Exception as exc:                     # noqa: BLE001 — state, not crash
        return {"domains": {}, "labels": {}, "floor": 4,
                "fault": f"source-tier registry unreadable: {type(exc).__name__}"}
    domains, labels = {}, {}
    for tier, block in (raw.get("tiers") or {}).items():
        tier = int(tier)
        labels[tier] = str((block or {}).get("label") or "")
        for domain in ((block or {}).get("domains") or []):
            domains[str(domain).lower()] = tier
    return {"domains": domains, "labels": labels,
            "floor": int(raw.get("evidence_tier_floor", 4)), "fault": ""}


def tier_for(source: str = "", url: str = "") -> int | None:
    """1…5, or None when the publisher is not in the registry."""
    reg = _registry()["domains"]
    hay = f"{source or ''} {url or ''}".lower()
    best: int | None = None
    for domain, tier in reg.items():
        if domain in hay:
            best = tier if best is None else min(best, tier)
    if best is not None:
        return best
    # A publisher NAME with no URL: whole words only, stems of three
    # characters or more. `stem in name` on a one-letter stem turns
    # every unlisted publisher into an influencer.
    words = set(re.findall(r"[a-z0-9]+", (source or "").lower()))
    for domain, tier in reg.items():
        stem = domain.split(".")[0]
        if len(stem) >= 3 and stem in words:
            best = tier if best is None else min(best, tier)
    return best


def label_for(tier: int | None) -> str:
    return _registry()["labels"].get(tier, "UNKNOWN") if tier else "UNKNOWN"


def registry_fault() -> str:
    """Why the registry could not be read, or "" when it was."""
    return _registry().get("fault", "")


def may_carry_evidence(tier: int | None) -> bool:
    """May an item of this tier raise confidence or corroborate?

    Unknown tiers MAY: they are treated as ordinary press until the
    registry says otherwise.

    **BUT A MISSING REGISTRY FAILS CLOSED.** This repository's rule is
    that a quality gate fails open and a SAFETY gate fails closed, and
    barring social posts from corroboration is a safety gate: it exists
    to stop a coordinated social push manufacturing HIGH confidence in
    an event nobody reported. With no registry every publisher reads
    UNKNOWN, so failing open here would switch that protection off
    entirely — which is exactly what happened when `config/` was left
    out of the image, silently, for a release.

    Nothing corroborates while the registry is unreadable. News still
    displays; only the confidence RAISE is withheld, and the fault is
    surfaced rather than swallowed.
    """
    if registry_fault():
        return False
    return tier is None or tier <= _registry()["floor"]


def is_sentiment_only(tier: int | None) -> bool:
    return tier is not None and tier >= TIER_SOCIAL

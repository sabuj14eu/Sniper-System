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
    except Exception:                            # noqa: BLE001 — state, not crash
        # A missing or broken registry means every publisher is UNKNOWN,
        # which is the safe direction: unknown may carry evidence as
        # ordinary press, and nothing is silently promoted or demoted.
        return {"domains": {}, "labels": {}, "floor": 4, "fault": "registry unreadable"}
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


def may_carry_evidence(tier: int | None) -> bool:
    """May an item of this tier raise confidence or corroborate?

    Unknown tiers MAY: they are treated as ordinary press until the
    registry says otherwise.
    """
    return tier is None or tier <= _registry()["floor"]


def is_sentiment_only(tier: int | None) -> bool:
    return tier is not None and tier >= TIER_SOCIAL

"""The pre-registered registry: loaded, counted against its caps, hashed into every run."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / "config" / "stock_hunter_research.yaml"
EXPECTED_TOTAL = 40


class RegistryError(Exception):
    pass


def load_registry(path: str | Path | None = None) -> dict:
    p = Path(path or DEFAULT_PATH)
    if not p.exists():
        raise RegistryError(f"registry not found: {p}")
    reg = yaml.safe_load(p.read_text()) or {}
    if not isinstance(reg, dict) or reg.get("rule") != "research-v1":
        raise RegistryError("registry must be a mapping with rule: research-v1")
    assert_caps(reg)
    reg["hash"] = registry_hash(reg)
    return reg


def registry_hash(reg: dict) -> str:
    payload = {k: v for k, v in reg.items() if k != "hash"}
    return hashlib.sha1(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()[:12]


def all_variants(reg: dict) -> list[tuple[str, dict]]:
    out = []
    for g, spec in (reg.get("groups") or {}).items():
        for v in spec.get("variants") or []:
            out.append((g, v))
    return out


def assert_caps(reg: dict) -> None:
    """A group over its cap, a duplicate id, or a total other than 40 is a registry fault — the count
    is what the Holm correction divides by, so it is checked at load, not trusted."""
    seen = set()
    total = 0
    for g, spec in (reg.get("groups") or {}).items():
        vs = spec.get("variants") or []
        cap = int(spec.get("cap", 0))
        if len(vs) > cap:
            raise RegistryError(f"group {g}: {len(vs)} variants over its cap {cap}")
        for v in vs:
            vid = v.get("id")
            if not vid or vid in seen:
                raise RegistryError(f"group {g}: missing or duplicate variant id {vid!r}")
            seen.add(vid)
        total += len(vs)
    if total != EXPECTED_TOTAL:
        raise RegistryError(f"registry holds {total} variants; the design registered {EXPECTED_TOTAL}")


def find_variant(reg: dict, variant_id: str) -> tuple[str, dict]:
    for g, v in all_variants(reg):
        if v["id"] == variant_id:
            return g, v
    raise RegistryError(f"variant {variant_id!r} is not in the registry — nothing outside it is ever run")

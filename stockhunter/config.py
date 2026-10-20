"""The thresholds and the universe rule — loaded from tracked YAML,
hashed, and recorded so every run and signal names the version it ran
under.

A `validated: true` with no run id behind it is refused at load: the
flag is the harness's to flip, not a hand's.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

from stockhunter.settings import get_sh_settings


class ConfigError(Exception):
    pass


def _hash(payload: dict) -> str:
    return hashlib.sha1(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()[:12]


def load_yaml(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"config not found: {p} — probably missing from the image")
    data = yaml.safe_load(p.read_text()) or {}
    if not isinstance(data, dict):
        raise ConfigError(f"config is not a mapping: {p}")
    return data


def load_thresholds(path: str | None = None) -> dict:
    cfg = load_yaml(path or get_sh_settings().config_path)
    if cfg.get("validated") and not cfg.get("validated_by_run"):
        raise ConfigError("validated: true without validated_by_run — only the harness flips this flag")
    for name, fam in (cfg.get("families") or {}).items():
        if fam.get("validated") and not (fam.get("validated_by_run") or cfg.get("validated_by_run")):
            raise ConfigError(f"family {name} says validated without a run id — refused")
    cfg["version"] = _hash(cfg)
    return cfg


def load_universe_rule(path: str | None = None) -> dict:
    cfg = load_yaml(path or get_sh_settings().universe_path)
    cfg["version"] = _hash(cfg)
    return cfg


def ensure_config_version(db, cfg: dict, note: str = "") -> str:
    from stockhunter.models import ShConfigVersion

    row = db.query(ShConfigVersion).filter_by(version=cfg["version"]).first()
    if row is None:
        payload = {k: v for k, v in cfg.items() if k != "version"}
        db.add(ShConfigVersion(version=cfg["version"], payload=payload,
                               validated_by_run=str(cfg.get("validated_by_run") or ""), note=note))
        db.commit()
    return cfg["version"]


def family_label(cfg: dict, family: str) -> str:
    fam = (cfg.get("families") or {}).get(family) or {}
    run = fam.get("validated_by_run") or cfg.get("validated_by_run")
    if fam.get("validated") and run:
        return f"VALIDATED by run {run}"
    return "UNTESTED — thresholds are starting values, no harness verdict yet"

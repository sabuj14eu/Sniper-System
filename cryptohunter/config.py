"""Thresholds and the universe rule — loaded from tracked YAML, hashed,
recorded so every run and signal names the version it ran under, and
every change to the active version is a logged row (timestamp, previous
value, new value, reason, actor). Nothing self-optimises: no code path
writes a threshold from an outcome.

A `validated: true` with no run id behind it is refused at load.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml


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
    from cryptohunter.settings import get_ch_settings

    cfg = load_yaml(path or get_ch_settings().config_path)
    if cfg.get("validated") and not cfg.get("validated_by_run"):
        raise ConfigError("validated: true without validated_by_run — only the harness flips this flag")
    for name, fam in (cfg.get("families") or {}).items():
        if fam.get("validated") and not (fam.get("validated_by_run") or cfg.get("validated_by_run")):
            raise ConfigError(f"family {name} says validated without a run id — refused")
    costs = (cfg.get("costs") or {})
    for key in ("taker_fee_bps", "maker_fee_bps", "slippage_bps"):
        if costs.get(key) is None:
            raise ConfigError(f"costs.{key} missing — a fee is never assumed zero; set the estimate explicitly")
    cfg["version"] = _hash(cfg)
    return cfg


def load_universe_rule(path: str | None = None) -> dict:
    from cryptohunter.settings import get_ch_settings

    cfg = load_yaml(path or get_ch_settings().universe_path)
    cfg["version"] = _hash(cfg)
    return cfg


def flatten(d: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in (d or {}).items():
        key = f"{prefix}.{k}" if prefix else str(k)
        if isinstance(v, dict):
            out.update(flatten(v, key))
        else:
            out[key] = v
    return out


KIND_THRESHOLDS, KIND_UNIVERSE = "thresholds", "universe-rule"


def _kind_of(row) -> str:
    note = row.note or ""
    return note[1:note.index("]")] if note.startswith("[") and "]" in note else KIND_THRESHOLDS


def ensure_config_version(db, cfg: dict, note: str = "", actor: str = "service", reason: str = "", kind: str = KIND_THRESHOLDS) -> str:
    """Record the version; when it differs from the previously active one OF THE SAME KIND (thresholds or the universe
    rule), write one change row per key that moved (old → new, previous and new hash, timestamp, reason, actor) so
    the settings page can show what changed, when and why. No schema is added: the kind rides in the note."""
    from cryptohunter.models import ChConfigChange, ChConfigVersion
    from app.models.user import utcnow

    row = db.query(ChConfigVersion).filter_by(version=cfg["version"]).first()
    if row is None:
        prev = next((r for r in db.query(ChConfigVersion).order_by(ChConfigVersion.loaded_at.desc()).all() if _kind_of(r) == kind), None)
        payload = {k: v for k, v in cfg.items() if k != "version"}
        db.add(ChConfigVersion(version=cfg["version"], payload=payload, validated_by_run=str(cfg.get("validated_by_run") or ""),
                               note=(f"[{kind}] {note}".strip() if kind != KIND_THRESHOLDS or note else note)))
        if prev is not None:
            old, new = flatten(prev.payload), flatten(payload)
            prefix = "" if kind == KIND_THRESHOLDS else f"{kind}."
            for key in sorted(set(old) | set(new)):
                if old.get(key) != new.get(key):
                    db.add(ChConfigChange(key=prefix + key, old_value=json.dumps(old.get(key), default=str),
                                          new_value=json.dumps(new.get(key), default=str), actor=actor,
                                          reason=reason or note or "tracked YAML changed",
                                          from_version=prev.version, to_version=cfg["version"], created_at=utcnow()))
        elif kind == KIND_UNIVERSE:
            # the first versioned universe rule on a box that already built snapshots: the previous rule's payload was
            # never stored, but its HASH is on every snapshot row — record previous → new hash and the timestamp anyway
            from cryptohunter.models import ChUniverse

            last = db.query(ChUniverse.rule_version).filter(ChUniverse.rule_version != "").order_by(ChUniverse.id.desc()).first()
            if last and last[0] and last[0] != cfg["version"]:
                db.add(ChConfigChange(key=f"{kind}.version", old_value=json.dumps(last[0]), new_value=json.dumps(cfg["version"]), actor=actor,
                                      reason=(reason or note or "tracked YAML changed") + " — previous rule payload not stored; hash taken from its snapshot rows",
                                      from_version=last[0], to_version=cfg["version"], created_at=utcnow()))
        db.commit()
    return cfg["version"]


def family_label(cfg: dict, family: str) -> str:
    fam = (cfg.get("families") or {}).get(family) or {}
    run = fam.get("validated_by_run") or cfg.get("validated_by_run")
    if fam.get("validated") and run:
        return f"VALIDATED by run {run}"
    return "UNTESTED — thresholds are starting values, no harness verdict yet"

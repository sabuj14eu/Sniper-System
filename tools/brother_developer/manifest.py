"""Governance manifest (spec §2.2): what exactly was investigated, on
what code, with what tools — reproducible later."""
from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPOS = ("Sniper-System", "brother-brain-v2", "brother_sniper_v7")


def _git(repo: Path, *args) -> str:
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                              text=True, timeout=20).stdout.strip()
    except Exception as exc:                        # noqa: BLE001
        return f"UNKNOWN ({type(exc).__name__})"


def repo_state(repo: Path) -> dict:
    if not (repo / ".git").exists():
        return {"path": str(repo), "state": "NOT_A_CHECKOUT"}
    dirty = _git(repo, "status", "--porcelain")
    return {"path": str(repo), "state": "OK", "commit": _git(repo, "rev-parse", "HEAD"),
            "branch": _git(repo, "rev-parse", "--abbrev-ref", "HEAD"),
            "dirty": bool(dirty), "dirty_files": len(dirty.splitlines())}


def packages() -> dict:
    try:
        from importlib.metadata import distributions

        return {d.metadata["Name"]: d.version for d in distributions()
                if d.metadata["Name"] in ("fastapi", "sqlalchemy", "pytest", "jinja2",
                                           "pydantic", "httpx")}
    except Exception:                               # noqa: BLE001
        return {"state": "UNKNOWN"}


def build(root: Path, task: str, tools: list[str] | None = None,
          files: list[str] | None = None, tests: dict | None = None,
          diff_text: str = "", sources: list[str] | None = None,
          agent: str = "unstated") -> dict:
    m = {"run_id": f"BD-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}",
         "ts": datetime.now(timezone.utc).isoformat(), "task": task,
         "repos": {r: repo_state(root / r) for r in REPOS},
         "tools": tools or [], "files": files or [], "tests": tests or {},
         "python": sys.version.split()[0], "platform": platform.platform(),
         "packages": packages(),
         "patch_hash": hashlib.sha256(diff_text.encode()).hexdigest() if diff_text else None,
         "research_sources": sources or [], "agent": agent}
    m["config_fingerprint"] = hashlib.sha256(
        json.dumps({k: m[k] for k in ("repos", "python", "packages")},
                   sort_keys=True, default=str).encode()).hexdigest()[:16]
    return m

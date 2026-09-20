"""SYSTEM MAP (spec §6) + change-risk class (spec §7) from static scan.
Heuristic and honest: a class here is a floor for review, never a
verdict — P0 paths are named by keyword, the reviewer confirms."""
from __future__ import annotations

import ast
from pathlib import Path

P0 = ("execut", "order", "mt5", "position", "emergency", "daily_loss", "margin",
      "lot", "sl_engine", "sltp", "dispatch", "sign", "nonce", "ticket", "account")
P1 = ("signal", "regime", "score", "evidence", "entry", "news", "fresh", "structure",
      "session_state", "planner", "autonomous", "desk", "council", "risk")
P2 = ("candle", "reporter", "ingest", "webhook", "timestamp", "dedupe", "candle_audit")
P3 = ("template", "chart", "dashboard", "radar", "router", "ui")


def risk_class(path: str) -> str:
    p = path.lower()
    for cls, keys in (("P0", P0), ("P1", P1), ("P2", P2), ("P3", P3)):
        if any(k in p for k in keys):
            return cls
    return "P4"


def scan_file(path: Path) -> dict:
    try:
        tree = ast.parse(path.read_text(errors="replace"))
    except (SyntaxError, ValueError):
        return {"file": str(path), "state": "NOT_PARSED"}
    funcs, classes, imports, net = [], [], set(), False
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.append(n.name)
        elif isinstance(n, ast.ClassDef):
            classes.append(n.name)
        elif isinstance(n, ast.Import):
            imports.update(a.name.split(".")[0] for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module:
            imports.add(n.module.split(".")[0])
    net = bool(imports & {"httpx", "requests", "aiohttp", "MetaTrader5", "socket"})
    db = bool(imports & {"sqlalchemy", "psycopg", "sqlite3"})
    return {"file": str(path), "state": "OK", "functions": funcs, "classes": classes,
            "imports": sorted(imports), "network": net, "database": db,
            "risk": risk_class(str(path))}


def scan_repo(root: Path, limit: int = 4000) -> dict:
    files = [p for p in root.rglob("*.py")
             if ".venv" not in p.parts and "node_modules" not in p.parts][:limit]
    entries = [scan_file(p) for p in files]
    by_risk: dict[str, int] = {}
    for e in entries:
        by_risk[e.get("risk", "P4")] = by_risk.get(e.get("risk", "P4"), 0) + 1
    return {"repo": root.name, "files": len(entries), "by_risk": by_risk,
            "network_files": [e["file"] for e in entries if e.get("network")],
            "entries": entries}


def callers_of(root: Path, name: str) -> list[str]:
    """Dependency awareness (spec §36): which files name this symbol."""
    out = []
    for p in root.rglob("*.py"):
        if ".venv" in p.parts:
            continue
        try:
            if name in p.read_text(errors="replace"):
                out.append(str(p))
        except OSError:
            continue
    return out

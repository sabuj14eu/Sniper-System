"""Test engine (spec §2.1): PASS / FAIL / NOT RUNNABLE / UNKNOWN /
NOT TESTED. UNKNOWN is never converted into PASS."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

VERDICTS = ("PASS", "FAIL", "NOT RUNNABLE", "UNKNOWN", "NOT TESTED")


def classify(returncode: int | None, output: str) -> dict:
    tail = output[-4000:]
    m = re.search(r"(\d+) passed", tail)
    f = re.search(r"(\d+) failed", tail)
    e = re.search(r"(\d+) error", tail)
    if returncode is None:
        return {"verdict": "UNKNOWN", "why": "no exit code (timeout or killed)"}
    if "No module named" in tail or "ModuleNotFoundError" in tail or "no tests ran" in tail \
            or "ERROR: file or directory not found" in tail or "ImportError" in tail:
        return {"verdict": "NOT RUNNABLE", "why": "missing dependency, fixture or path"}
    if returncode == 0 and m:
        return {"verdict": "PASS", "passed": int(m.group(1)), "failed": 0}
    if f or e or returncode != 0:
        return {"verdict": "FAIL", "passed": int(m.group(1)) if m else 0,
                "failed": int(f.group(1)) if f else 0, "errors": int(e.group(1)) if e else 0}
    return {"verdict": "UNKNOWN", "why": "no pytest summary found"}


def run(repo: Path, python: str = "python3", args: tuple[str, ...] = ("-q", "-p", "no:cacheprovider"),
        timeout: int = 1200) -> dict:
    if not (repo / "tests").exists():
        return {"verdict": "NOT TESTED", "why": f"{repo} has no tests/ directory", "cmd": None}
    cmd = [python, "-m", "pytest", *args]
    try:
        proc = subprocess.run(cmd, cwd=str(repo), capture_output=True, text=True, timeout=timeout)
        out = proc.stdout + proc.stderr
        return {**classify(proc.returncode, out), "cmd": " ".join(cmd), "tail": out[-1500:]}
    except subprocess.TimeoutExpired:
        return {"verdict": "UNKNOWN", "why": f"timeout after {timeout}s", "cmd": " ".join(cmd)}
    except FileNotFoundError as exc:
        return {"verdict": "NOT RUNNABLE", "why": str(exc), "cmd": " ".join(cmd)}

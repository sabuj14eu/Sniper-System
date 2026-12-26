"""The holdout LEDGER logic, with a stub reader. No holdout data is downloaded, opened or computed on by any test."""
import ast
import glob
import json
import os

import pytest

from p1 import holdout
from p1.common import ROOT


def test_second_read_of_the_same_study_version_is_refused(tmp_path):
    led = str(tmp_path / "ledger.jsonl")
    calls = []
    reader = lambda s, v, f: calls.append((s, v)) or {"ok": True}          # noqa: E731
    ok = holdout.confirmation_sentence("zigzag", "p1-v1")
    with pytest.raises(holdout.HoldoutNotConfirmed):
        holdout.run_holdout("zigzag", "p1-v1", "yes", reader, led, frozen={})
    assert calls == [] and not os.path.exists(led)                          # nothing read, nothing spent
    assert holdout.run_holdout("zigzag", "p1-v1", ok, reader, led, frozen={"BTCUSDT|H1": {"index": 0, "value": 2.0}}) == {"ok": True}
    assert calls == [("zigzag", "p1-v1")]
    with pytest.raises(holdout.HoldoutAlreadyRead):
        holdout.run_holdout("zigzag", "p1-v1", ok, reader, led, frozen={})
    with pytest.raises(holdout.HoldoutAlreadyRead):
        holdout.spend("zigzag", "p1-v1", led)
    assert calls == [("zigzag", "p1-v1")]                                   # the reader was NOT called a second time
    # another study, or a new declared version, has its own single read
    holdout.run_holdout("fib", "p1-v1", holdout.confirmation_sentence("fib", "p1-v1"), reader, led, frozen={})
    holdout.run_holdout("zigzag", "p1-v2", holdout.confirmation_sentence("zigzag", "p1-v2"), reader, led, frozen={})
    lines = [json.loads(x) for x in open(led).read().splitlines()]
    assert [(e["study"], e["version"]) for e in lines] == [("zigzag", "p1-v1"), ("fib", "p1-v1"), ("zigzag", "p1-v2")]
    assert lines[0]["frozen"] == {"BTCUSDT|H1": {"index": 0, "value": 2.0}}


def test_the_ledger_line_is_written_before_the_reader_runs_even_if_it_crashes(tmp_path):
    led = str(tmp_path / "ledger.jsonl")
    seen = {}

    def reader(s, v, f):
        seen["entries_when_reader_started"] = len(holdout.ledger_entries(led))
        raise RuntimeError("crash while reading")
    with pytest.raises(RuntimeError):
        holdout.run_holdout("swing", "p1-v1", holdout.confirmation_sentence("swing", "p1-v1"), reader, led, frozen={})
    assert seen["entries_when_reader_started"] == 1
    with pytest.raises(holdout.HoldoutAlreadyRead):                         # a crashed read is still a read
        holdout.run_holdout("swing", "p1-v1", holdout.confirmation_sentence("swing", "p1-v1"), reader, led, frozen={})


def test_ledger_file_is_only_ever_appended_or_read():
    src = open(os.path.join(ROOT, "p1", "holdout.py")).read()
    modes = [n.args[1].value for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "open" and len(n.args) > 1]
    assert set(modes) <= {"a", "r", "w"} and modes.count("w") == 1          # the single "w" writes the HOLDOUT report json, not the ledger
    assert 'open(path, "a")' in src and 'open(path, "w")' not in src


def test_allow_holdout_true_is_passed_only_inside_the_holdout_runner():
    """Static check of the package: no call anywhere but p1/holdout.py passes allow_holdout=True, and nothing calls run_holdout."""
    offenders, callers = [], []
    for path in glob.glob(os.path.join(ROOT, "p1", "*.py")):
        tree = ast.parse(open(path).read())
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                for kw in n.keywords:
                    if kw.arg == "allow_holdout" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        offenders.append(os.path.basename(path))
                name = getattr(n.func, "id", getattr(n.func, "attr", ""))
                if name in ("run_holdout", "_read_holdout"):
                    callers.append(os.path.basename(path))
    assert set(offenders) <= {"holdout.py"}
    assert set(callers) <= {"holdout.py"}


def test_p1_never_ran_the_holdout():
    assert holdout.ledger_entries() == []                                   # the real ledger has no line
    assert not os.path.exists(os.path.join(ROOT, "data", "raw_holdout")) and not os.path.exists(os.path.join(ROOT, "data", "npy_holdout"))

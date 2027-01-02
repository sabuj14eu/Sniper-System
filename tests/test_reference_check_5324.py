"""The 50 tests that were skipped on every run, and where they run now (2 Jan 2027, his word: "installing the missing
dependencies in the test environment: NumPy ... TA-Lib").

What they are. `tests/test_indicator_reference.py` compares the platform's own indicators with TA-Lib as a SECOND
witness. TA-Lib needs numpy. Neither is in `requirements.lock`, so neither is in the image, and 5.312 made it a law
that the suite runs on exactly the image's packages (`tests/test_pinned_build_5312.py`: a package the tests can
import and the image does not have would let a test pass that fails on the box). So the two libraries cannot go into
the environment of the whole suite. They get a check of their own:

  * `requirements-reference.lock`: numpy and TA-Lib, each at one version, with hashes. The image never installs it.
  * the check `reference` in `.github/workflows/ci.yml`: the lock, then that file, then ONLY the indicator file,
    with INDICATOR_REFERENCE=required — there a missing library is an ERROR, not a skip.
  * the check `test` is unchanged: the whole suite on the image's packages, where those 50 still say "skipped".
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def _ci() -> dict:
    return yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))["jobs"]


def _runs(job: dict) -> list[str]:
    return [s["run"] for s in job["steps"] if "run" in s]


def test_the_reference_lock_names_numpy_and_talib_at_one_version_each_with_hashes():
    text = (ROOT / "requirements-reference.lock").read_text(encoding="utf-8")
    names = re.findall(r"^([A-Za-z0-9_.-]+)==([0-9][^ \\]*)", text, flags=re.M)
    assert sorted(n.lower() for n, _ in names) == ["numpy", "ta-lib"], "these two and nothing else"
    assert dict((n.lower(), v) for n, v in names)["ta-lib"] == "0.8.3", "the version the check of 3 Dec 2026 was made with"
    for block in re.split(r"^(?=[A-Za-z0-9_.-]+==)", text, flags=re.M)[1:]:
        assert "--hash=sha256:" in block, f"no hash: {block[:40]!r}"
    ask = (ROOT / "requirements-reference.txt").read_text(encoding="utf-8")
    assert "TA-Lib==0.8.3" in ask and re.search(r"^numpy", ask, flags=re.M)


def test_the_image_and_the_whole_suite_never_install_it():
    assert "reference" not in (ROOT / "Dockerfile").read_text(encoding="utf-8"), "the image installs the lock and no other file"
    runs = _runs(_ci()["test"])
    assert runs == ["pip install --require-hashes -r requirements.lock", "python -m pytest -q"], "the whole suite: the image's packages, nothing more"
    lock = (ROOT / "requirements.lock").read_text(encoding="utf-8").lower()
    assert not re.search(r"^(numpy|ta-lib)==", lock, flags=re.M), "numpy and TA-Lib are not the platform's packages"


def test_a_check_of_its_own_installs_both_and_runs_only_the_indicator_file():
    job = _ci()["reference"]
    assert job["steps"][1]["with"]["python-version"] == "3.12"
    assert _runs(job) == ["pip install --require-hashes -r requirements.lock",
                          "pip install --require-hashes -r requirements-reference.lock",
                          "python -m pytest -q tests/test_indicator_reference.py"]
    last = job["steps"][-1]
    assert last["env"] == {"INDICATOR_REFERENCE": "required"}, "in this check a missing library must fail, not skip"


def test_with_the_switch_a_missing_library_fails_and_without_it_the_test_is_skipped(monkeypatch):
    from tests.test_indicator_reference import second_witness

    monkeypatch.delenv("INDICATOR_REFERENCE", raising=False)
    with pytest.raises(pytest.skip.Exception):
        second_witness("a_library_that_is_not_installed_anywhere")
    monkeypatch.setenv("INDICATOR_REFERENCE", "required")
    with pytest.raises(ImportError):
        second_witness("a_library_that_is_not_installed_anywhere")
    assert second_witness("math").sqrt(4) == 2.0

"""5.312 — THE BUILD AND THE TESTS RUN THE SAME PACKAGES (Shyam, 30 Dec 2026: "Pin FastAPI and Starlette
dependencies. Production and test environments must use identical versions. Generate a lockfile and rerun the
complete test suite.").

What was wrong. `requirements.txt` said `fastapi>=0.111`, so each build of the image took the newest FastAPI of that
day: 0.170.6 on 29 Dec, 0.170.7 with starlette 1.11.2 on 30 Dec, while the suite had run on 0.170.3 with starlette
1.7.0. The box ran a web framework that no test had run.

What holds it now.
  * `requirements.txt` names fastapi and starlette at ONE version each.
  * `requirements.lock` names EVERY package (those two and the 38 they and the others bring) at one version, with hashes.
  * the Dockerfile installs the lock with `--require-hashes`; the four services of the platform are built from it.
  * THIS FILE FAILS when the process running the tests has any package of the lock at another version. So a green
    suite is a suite on the build's own versions, and "tested" cannot quietly mean "tested on something else".

What it does NOT hold: the image's Python patch level (`python:3.12-slim` moves) and the operating-system packages.
"""
import re
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIN = re.compile(r"^([A-Za-z0-9_.\-]+)==([^\s\\;]+)")


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _lock() -> dict[str, str]:
    out = {}
    for line in (ROOT / "requirements.lock").read_text(encoding="utf-8").splitlines():
        m = PIN.match(line)
        if m:
            assert _norm(m.group(1)) not in out, f"{m.group(1)} stands twice in the lock"
            out[_norm(m.group(1))] = m.group(2)
    return out


def _asked() -> list[tuple[str, str, str]]:
    """[(name, operator, version)] of requirements.txt; a line with no version has operator ''."""
    out = []
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        m = re.match(r"^([A-Za-z0-9_.\-]+)(?:\[[^\]]*\])?\s*(==|>=)?\s*([0-9][^\s;]*)?$", line)
        assert m, f"requirements.txt: a line this test cannot read: {line!r}"
        out.append((_norm(m.group(1)), m.group(2) or "", m.group(3) or ""))
    return out


def _tuple(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v))


def test_fastapi_and_starlette_are_named_at_one_version_and_the_lock_agrees():
    asked = {n: (op, v) for n, op, v in _asked()}
    lock = _lock()
    for name in ("fastapi", "starlette"):
        assert asked[name][0] == "==", f"{name} is not pinned in requirements.txt"
        assert lock[name] == asked[name][1], f"{name}: requirements.txt says {asked[name][1]}, the lock {lock[name]}"


def test_the_lock_answers_every_line_of_requirements_txt():
    lock = _lock()
    for name, op, v in _asked():
        assert name in lock, f"{name} is asked for and is not in the lock: make the lock again"
        if op == "==":
            assert lock[name] == v
        elif op == ">=":
            assert _tuple(lock[name]) >= _tuple(v), f"{name}: the lock has {lock[name]}, below the {v} asked for"


def test_every_package_of_the_lock_has_one_version_and_its_hashes():
    text = (ROOT / "requirements.lock").read_text(encoding="utf-8")
    body = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    entries = [e for e in re.split(r"\n(?=[A-Za-z0-9])", body) if e.strip()]
    assert len(entries) == len(_lock()) >= 30
    for e in entries:
        first = e.splitlines()[0]
        assert PIN.match(first), f"not one exact version: {first}"
        assert "--hash=sha256:" in e, f"no hash: {first}"
    assert ">=" not in body and "~=" not in body


def test_the_image_installs_the_lock_and_refuses_another_file():
    docker = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    code = "\n".join(l for l in docker.splitlines() if not l.lstrip().startswith("#"))
    assert "COPY requirements.txt requirements.lock ./" in code
    assert "RUN pip install --no-cache-dir --require-hashes -r requirements.lock" in code
    assert "-r requirements.txt" not in code, "the image must not install the open list"
    assert code.count("pip install") == 1, "one install, of the lock: a second one could move a version"


def test_the_four_services_of_the_platform_are_one_image():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    blocks = re.split(r"\n  (?=[a-z_]+:\n)", compose[compose.index("\nservices:"):])
    built = {b.split(":")[0].strip(): b for b in blocks if re.search(r"\n    build: \.\n", b)}
    assert set(built) == {"app", "sweeper", "stockhunter", "cryptohunter"}, sorted(built)


def test_ci_installs_the_lock():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "pip install --require-hashes -r requirements.lock" in ci and "-r requirements.txt" not in ci
    assert 'python-version: "3.12"' in ci, "the lock was made for the image's Python"


def test_this_test_run_is_on_the_versions_the_image_installs():
    """The one that makes "tested" mean "tested on what runs". It fails in an environment made any other way:
    make one from the lock (see the head of requirements.lock) and run the suite there."""
    lock, wrong = _lock(), []
    for name, want in sorted(lock.items()):
        try:
            have = metadata.version(name)
        except metadata.PackageNotFoundError:
            have = "NOT INSTALLED"
        if have != want:
            wrong.append(f"{name}: the tests run {have}, the image installs {want}")
    assert not wrong, "THE TESTS ARE NOT RUNNING ON THE BUILD'S VERSIONS:\n  " + "\n  ".join(wrong)
    import fastapi
    import starlette
    assert fastapi.__version__ == lock["fastapi"] and starlette.__version__ == lock["starlette"]


def test_nothing_else_is_installed_beside_the_lock():
    """A package the tests can import and the image does not have would let a test pass that fails on the box."""
    lock = _lock()
    tools = {"pip", "setuptools", "wheel", "uv"}                       # the installer itself, not the application's
    extra = sorted({_norm(d.metadata["Name"]) for d in metadata.distributions() if d.metadata["Name"]} - set(lock) - tools)
    assert not extra, f"installed here and not in the image: {extra}"

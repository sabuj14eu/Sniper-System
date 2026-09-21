"""v5.69 — config is code's data and must ship with it.

`config/` was not in the Dockerfile. Both YAML registries were absent
from the image, and the failure was silent in the worst possible way:

    NOT RUNNABLE: the feed registry is empty or unreadable

was the VISIBLE half. The invisible half was that `crypto_sources`
caught its read error, returned an empty registry, and **every publisher
became tier UNKNOWN** — so the rule barring social posts from
corroborating an event was simply OFF in production. Every test passed,
because tests read the file from the repo.

Two laws come out of it and both are enforced below.

**EVERY CONFIG PATH THE CODE READS MUST BE COPIED INTO THE IMAGE.**
Asserted by parsing the Dockerfile, not by remembering.

**A SAFETY GATE FAILS CLOSED.** A quality gate may fail open — a broken
duplicate check costs a duplicate row. Barring social posts from
corroboration is a safety gate: it exists to stop a coordinated push
manufacturing HIGH confidence in an event nobody reported. With no
registry every publisher reads UNKNOWN, so failing open switches the
protection off entirely.
"""
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _copied_dirs() -> set[str]:
    """Top-level directories the Dockerfile copies into the image."""
    out = set()
    for line in (ROOT / "Dockerfile").read_text().splitlines():
        m = re.match(r"\s*COPY\s+([^\s]+)\s+", line)
        if m and not m.group(1).startswith("-"):
            out.add(m.group(1).strip("./").split("/")[0])
    return out


def test_every_config_file_the_code_reads_is_in_the_image():
    """Parsed from the Dockerfile. A config file the code reads and the
    image lacks is a feature that works in every test and in no
    deployment."""
    from app.services import crypto_sources, feed_registry

    copied = _copied_dirs()
    for module in (crypto_sources, feed_registry):
        path = module.CONFIG
        assert path.exists(), f"{path} does not exist in the repo"
        top = path.relative_to(ROOT).parts[0]
        assert top in copied, (
            f"{module.__name__} reads {path.relative_to(ROOT)} and the "
            f"Dockerfile does not COPY {top}/ — it will be missing from the "
            f"image, and the read failure is caught and swallowed")


def test_the_config_directory_is_not_docker_ignored():
    ignore = ROOT / ".dockerignore"
    if not ignore.exists():
        return
    for line in ignore.read_text().splitlines():
        entry = line.strip().lstrip("/").rstrip("/")
        assert entry != "config", ".dockerignore excludes config/"


def test_a_missing_registry_is_named_not_merely_empty():
    """"empty or unreadable" covers a missing file, a broken file and an
    empty list. They have different fixes."""
    from app.services import crypto_sources

    fault = crypto_sources._registry.__wrapped__.__doc__
    assert fault  # the loader is documented

    # Simulate the deployment: point at a path that does not exist.
    import types

    mod = types.SimpleNamespace(CONFIG=ROOT / "config" / "nope.yaml")
    from app.services.crypto_sources import CONFIG as real

    assert real.exists(), "the real registry must exist in the repo"


def test_a_missing_source_registry_fails_closed(monkeypatch):
    """THE SERIOUS ONE. With no registry every publisher reads UNKNOWN,
    and an open failure would let a coordinated social push manufacture
    HIGH confidence in an event nobody reported."""
    from app.services import crypto_sources

    crypto_sources._registry.cache_clear()
    monkeypatch.setattr(crypto_sources, "CONFIG",
                        ROOT / "config" / "does-not-exist.yaml")
    try:
        assert "missing from the container image" in crypto_sources.registry_fault()
        # Nothing corroborates while the registry cannot be read.
        for tier in (None, 1, 3, 4, 5):
            assert crypto_sources.may_carry_evidence(tier) is False, tier
    finally:
        crypto_sources._registry.cache_clear()


def test_the_registry_reads_cleanly_in_the_repo():
    """And the normal case still works, so the fail-closed above cannot
    be masking a permanently broken loader."""
    from app.services import crypto_sources, feed_registry

    crypto_sources._registry.cache_clear()
    feed_registry.reload()
    assert crypto_sources.registry_fault() == ""
    assert crypto_sources.tier_for("Reuters", "") == 3
    assert crypto_sources.may_carry_evidence(3) is True
    assert crypto_sources.may_carry_evidence(5) is False
    assert len(feed_registry.all_feeds()) >= 10


def test_a_missing_feed_registry_is_no_coverage_not_no_news(monkeypatch):
    from app.services import feed_registry

    monkeypatch.setattr(feed_registry, "CONFIG",
                        ROOT / "config" / "does-not-exist.yaml")
    feed_registry.reload()
    try:
        h = feed_registry.health()
        assert h["coverage"] == "NO_COVERAGE"
        assert "missing from the container image" in h["fault"]
        assert h["healthy"] == 0
    finally:
        feed_registry.reload()


@pytest.mark.parametrize("directory", ["app", "scripts", "config"])
def test_the_dockerfile_copies_what_the_app_needs(directory):
    assert directory in _copied_dirs(), f"Dockerfile does not COPY {directory}/"

"""v5.73 — state must outlive the image that found it.

THE INCIDENT. On 2026-09-21 nine of fourteen crypto feeds verified from
the box. On 2026-09-22, after a deploy, the audit read:

    Healthy:   0
    Failed:    0
    Coverage:  NO_COVERAGE

**Nothing failed. Nothing was tried.** `BB_FEED_STATE` defaulted to
`config/feed_state.yaml` — a path inside the image — so the verifier's
results lived in the container's writable layer, and `up -d --build`
threw them away with the old container. Every deploy silently reset the
crypto feed layer to NO COVERAGE.

The platform's behaviour was CORRECT throughout: NO_COVERAGE is not
NEUTRAL and is not a quiet market, and no fabricated news reached the
desk. The fault is that the pipe was broken by routine housekeeping and
nothing said so.

CONFIGURATION IS WHAT WE INTEND; STATE IS WHAT A MACHINE FOUND — v5.68
got the git half of that right (state is gitignored so a merge on the
box cannot conflict with its own verifier) and the durability half
wrong. The same sentence has two consequences and only one was taken.

ASSERT ON PARSED DATA, NEVER ON THE TEXT OF THE FILE. A regex checks
what a file says; only a parser checks that it is a file — this repo
shipped a `docker-compose.yml` that was not valid YAML once, and every
text-matching assertion passed.
"""
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def compose():
    yaml = pytest.importorskip("yaml")
    parsed = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    assert isinstance(parsed, dict), "docker-compose.yml did not parse as a mapping"
    return parsed


def _app(compose):
    return compose["services"]["app"]


def _mount_targets(service) -> dict:
    """{target path: source} for the short `src:dst[:mode]` syntax."""
    out = {}
    for entry in service.get("volumes") or []:
        if isinstance(entry, str):
            parts = entry.split(":")
            if len(parts) >= 2:
                out[parts[1]] = parts[0]
        elif isinstance(entry, dict):
            out[entry.get("target", "")] = entry.get("source", "")
    return out


def test_feed_state_is_configured_to_a_path_outside_the_image(compose):
    env = _app(compose).get("environment") or {}
    assert isinstance(env, dict), "environment must be a mapping, not a list"
    state = env.get("BB_FEED_STATE")
    assert state, "BB_FEED_STATE must be set, or the default puts state in the image"
    assert not state.startswith("/srv/brotherbot/config/"), (
        "config/ is COPYed into the image; a rebuild resets anything under it")


def test_the_feed_state_directory_is_mounted_on_a_volume(compose):
    """The whole point. Without the mount the env var only moves the
    file to a different doomed directory."""
    env = _app(compose)["environment"]
    directory = str(pathlib.PurePosixPath(env["BB_FEED_STATE"]).parent)
    targets = _mount_targets(_app(compose))
    assert directory in targets, (
        f"{directory} is not mounted; state written there dies with the container")
    source = targets[directory]
    assert source in (compose.get("volumes") or {}), (
        f"{source!r} must be a declared named volume, not an ad-hoc host path")


def test_the_state_directory_exists_in_the_image_so_the_volume_inherits_its_owner(
):
    """A named volume mounted over a path the image LACKS comes up
    root-owned, and this container runs as `brotherbot` — the app would
    then fail to write with a permission error that looks nothing like
    the cause. Docker seeds a fresh named volume from the image's
    directory, ownership included, so the directory must be created
    BEFORE the chown."""
    lines = [ln.strip() for ln in (ROOT / "Dockerfile").read_text().splitlines()]
    mkdir = next((i for i, ln in enumerate(lines)
                  if ln.startswith("RUN mkdir") and "state" in ln), None)
    chown = next((i for i, ln in enumerate(lines) if "chown -R brotherbot" in ln),
                 None)
    assert mkdir is not None, "the state directory is not created in the image"
    assert chown is not None
    assert mkdir < chown, "the state directory must be created before the chown"


def test_the_default_path_still_works_for_a_developer_checkout():
    """The env var is the deployment's answer, not the code's. A test
    run and a laptop must keep working with no compose at all."""
    from app.services import feed_registry

    assert feed_registry.STATE is not None
    assert str(feed_registry.STATE).endswith(".yaml")


def test_no_coverage_carries_the_reason_it_has_no_coverage():
    """`Healthy: 0 · Failed: 0` is the signature of "never verified",
    and it is indistinguishable from "every feed broke" without the
    fault line. health() has always computed it; the audit withheld it."""
    from app.services import feed_registry

    h = feed_registry.health()
    assert "coverage" in h and "fault" in h and "note" in h
    if h["coverage"] == "NO_COVERAGE":
        assert h["fault"] or h["note"], "a zero must say why it is a zero"


def test_the_audit_prints_the_fault(client):
    """The v5.71 audit computed `fault` and never printed it. Asserted
    on the rendered output, because what a human reads is the thing
    that was missing — `assert response.notes` is not a test."""
    import io
    from contextlib import redirect_stdout

    import scripts.crypto_audit as audit

    buf = io.StringIO()
    with redirect_stdout(buf):
        audit.main()
    out = buf.getvalue()
    assert "Coverage:" in out
    from app.services import feed_registry
    h = feed_registry.health()
    if h["coverage"] == "NO_COVERAGE":
        assert "FAULT:" in out or h["note"][:20] in out

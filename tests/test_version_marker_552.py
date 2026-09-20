"""v5.52 — the version marker, and the test that stops it lying.

**Why this file exists.** After a deploy, Shyam ran

    docker compose exec -T app python -c "import app; print(app.__version__)"

and got `AttributeError: module 'app' has no attribute '__version__'`. The
command came from AI Helper, where that law was learned.

The first fix was wrong and is worth recording. I grepped `app/__init__.py`,
`app/main.py` and `app/config.py`, found nothing, and concluded the platform
had no version marker — then wrote one. It had had `app/version.py` since
v4.33, rendered into every page as `app_version`. **Three files is not a
search**, and the failure mode of that mistake is the one `version.py`
itself warns about: two version strings, one of which is stale.

So `app.__version__` is now an ALIAS of `app.version.VERSION`, and the real
defect was never a missing marker — it was that nobody bumped the existing
one. Releases 5.48 through 5.52 all shipped with it reading "5.47", which
is how Shyam's desk showed v5.47 while running 5.52. `main.py` also carried
its own hardcoded "1.1.0", unmoved in fifty releases.

The law it serves: **a failed `--build` is silent afterwards.** The old
container keeps running, and every symbol the new code added then raises an
error that reads exactly like a bug in the code. Reading the version inside
the container separates "the code is wrong" from "the code is not there".

That only works if the number moves. A marker nobody updates answers
confidently and wrongly, which is worse than not answering — so the test
below ties it to the newest CHANGELOG heading, the one thing a release
cannot skip.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _newest_changelog_version() -> str:
    text = (ROOT / "docs" / "CHANGELOG.md").read_text()
    m = re.search(r"^##\s*(\d+\.\d+)\b", text, re.M)
    assert m, "docs/CHANGELOG.md has no '## <version>' heading"
    return m.group(1)


def test_version_matches_the_newest_changelog_entry():
    import app

    assert app.__version__ == _newest_changelog_version(), (
        f"app.__version__ is {app.__version__} but the newest CHANGELOG "
        f"entry is {_newest_changelog_version()}. A version that does not "
        f"move cannot tell a stale image from a code bug — which is the "
        f"only question it is ever asked."
    )


def test_there_is_exactly_one_version_string(client):
    """Every name for the version resolves to the same one.

    `main.py` held its own literal for fifty releases, and v5.52 briefly
    added a third in `app/__init__.py`. Two places to update means one of
    them is stale, and the stale one is whichever a human is reading at
    the time — which is exactly how a desk showed v5.47 while running 5.52.
    """
    import app
    from app.main import app as fastapi_app
    from app.templating import templates
    from app.version import VERSION

    del client  # depended on only so the app is imported by the fixture first

    assert app.__version__ is VERSION, "app.__version__ must ALIAS app.version.VERSION"
    assert fastapi_app.version == VERSION
    assert templates.env.globals["app_version"] == VERSION, \
        "the version rendered on every page must be the same string"
    assert "1.1.0" not in (ROOT / "app" / "main.py").read_text(), \
        "the hardcoded version literal is back in main.py"


def test_the_version_on_the_page_is_the_version_that_shipped(user_client):
    """The number a human reads aloud is the number under test.

    This is the whole point of the file: Shyam read "v5.47" off the desk
    and reported it, correctly, as wrong. A marker only answers "is it
    deployed?" if what is rendered is what is asserted.
    """
    from app.version import VERSION

    page = user_client.get("/desk")
    assert page.status_code == 200
    assert f"v{VERSION}" in page.text, \
        f"the desk does not render v{VERSION} — it is rendering something else"


def test_the_marker_is_importable_without_the_app_starting():
    """`import app` must stay cheap.

    The check runs on a box where something is already broken, so it may
    not depend on settings, a database, or a router importing cleanly —
    the whole point is to answer when those are exactly what is failing.
    """
    import subprocess
    import sys

    out = subprocess.run(
        [sys.executable, "-c", "import app; print(app.__version__)"],
        cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, f"import app failed: {out.stderr[-2000:]}"
    assert out.stdout.strip() == _newest_changelog_version()

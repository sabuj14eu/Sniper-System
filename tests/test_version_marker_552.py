"""v5.52 — the version marker, and the test that stops it lying.

**Why this file exists.** After a deploy, Shyam ran

    docker compose exec -T app python -c "import app; print(app.__version__)"

and got `AttributeError: module 'app' has no attribute '__version__'`. The
command came from AI Helper, where that law was learned; this platform had
no marker at all. `main.py` carried a hardcoded "1.1.0" that had not moved
in fifty releases.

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


def test_the_app_reports_that_same_version():
    """No second copy of the number.

    `main.py` held its own literal for fifty releases. Two places to update
    means one of them is stale, and the stale one is whichever a human is
    reading at the time.
    """
    import app
    from app.main import app as fastapi_app

    assert fastapi_app.version == app.__version__
    assert "1.1.0" not in (ROOT / "app" / "main.py").read_text(), \
        "the hardcoded version literal is back in main.py"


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

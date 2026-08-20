"""v4.40 Agent downloads — the file, its hash, and honest absences.

The updater contract: fetch `/downloads/<name>` and
`/downloads/<name>.sha256`, compare, REFUSE on mismatch. The hash is
computed from the file at request time, so it can never describe a
different build than the download beside it (the GitHub-page-save and
stale-container failures were both 'two sources believed to be one').
"""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_reporter_download_and_hash_agree(client):
    r = client.get("/downloads/mt5-reporter.py")
    assert r.status_code == 200
    assert "mt5_reporter.py" in r.headers.get("content-disposition", "")
    assert b"Brother Bot MT5 Reporter" in r.content

    h = client.get("/downloads/mt5-reporter.py.sha256")
    assert h.status_code == 200
    served_hash = h.text.strip()
    assert served_hash == hashlib.sha256(r.content).hexdigest()
    # And both match the repo file — one source, three views.
    repo_bytes = (ROOT / "agents" / "mt5_reporter" / "mt5_reporter.py").read_bytes()
    assert served_hash == hashlib.sha256(repo_bytes).hexdigest()


def test_executor_absence_is_named_not_blank(client):
    """Until the bot box's file is committed under agents/, the URL says
    exactly what is missing and how it arrives — never a bare 404."""
    if (ROOT / "agents" / "sniper_executor" / "sniper_executor.py").exists():
        r = client.get("/downloads/sniper-executor.py")
        assert r.status_code == 200
        h = client.get("/downloads/sniper-executor.py.sha256")
        assert h.text.strip() == hashlib.sha256(r.content).hexdigest()
    else:
        r = client.get("/downloads/sniper-executor.py")
        assert r.status_code == 404
        # PLAIN TEXT, never the styled HTML error page: the consumer is a
        # script, and an HTML body saved as .py is the failure this
        # endpoint family exists to end.
        assert r.headers["content-type"].startswith("text/plain")
        assert "not bundled" in r.text and "committed" in r.text
        assert "<html" not in r.text.lower()
        h = client.get("/downloads/sniper-executor.py.sha256")
        assert h.status_code == 404
        assert h.headers["content-type"].startswith("text/plain")

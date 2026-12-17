"""v5.128 — the snapshot store is generic; /hits is a snapshot; every page
is measured where the data is (scripts/page_timing.py); a slow page is
logged with its name.
"""
import threading
import time


def _drop(db, key):
    from app.models.platform import SystemSetting

    db.query(SystemSetting).filter_by(key=key).delete(synchronize_session=False)
    db.commit()


def test_hits_is_a_shared_snapshot_with_the_one_vocabulary(user_client, client, monkeypatch):
    from app.database import SessionLocal
    from app.services import evidence_lab  # noqa: F401 — registers evidence-lab
    from app.services import macro_engine_snapshot  # noqa: F401 — registers macro-engine (v5.136)
    from app.services import snapshots as S
    from app.services.hits_snapshot import HITS, hits_snapshot

    # inline under pytest: the page renders with the age line and the service-formatted span
    page = user_client.get("/hits").text
    assert 'id="snapshot-age"' in page and "snapshot computed 0 min ago" in page and "→" in page
    assert hits_snapshot(14) is HITS and HITS.warm_in_sweep and not hits_snapshot(30).warm_in_sweep
    assert HITS in S.registered() and S.get("evidence-lab") is not None
    assert S.warm_all() == {"evidence-lab": "inline", "hits-14": "inline",
                            "macro-engine": "inline",      # hits-30 is not sweep-warmed; macro-engine is (v5.136)
                            "lane-cells": "inline",        # v5.206: the desk's history cells, off the request path
                            "lane-cells-v2": "inline",     # v5.214: the same cells counted by plans, beside v1
                            "source-cards": "inline",      # v5.217: the source cards' figures, off the request path
                            "early-move": "inline"}        # v5.289: the Asset Radar, off the request path
    # outside pytest: cold everywhere -> COMPUTING page, thread started; a stored row -> served by a cold worker
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    HITS.reset()
    db = SessionLocal()
    try:
        _drop(db, HITS.key)
        page = user_client.get("/hits")
        assert page.status_code == 200 and 'data-snapshot-state="COMPUTING"' in page.text
        for t in [x for x in threading.enumerate() if x.name == "hits-14"]:
            t.join(timeout=120)
            assert not t.is_alive()
        at, value = HITS.load(db)
        assert "since_label" in value and time.time() - at < 120
        HITS.reset()
        page = user_client.get("/hits")
        assert 'id="snapshot-age"' in page.text and "one snapshot for every worker" in page.text
        # a failed compute is said, never COMPUTING forever
        HITS.reset()
        _drop(db, HITS.key)
        with HITS.lock:
            HITS.state.update({"error": "OperationalError: statement timeout", "failed_at": time.time() - 100})
        page = user_client.get("/hits").text                      # inside the backoff: FAILED is said, no restart
        assert 'data-snapshot-state="FAILED"' in page and "statement timeout" in page and "1 min ago" in page
        assert not HITS.state["running"]
        with HITS.lock:
            HITS.state["failed_at"] = time.time() - S.FAIL_BACKOFF_S - 1
        user_client.get("/hits")                                  # past the backoff: a request may try again
        for t in [x for x in threading.enumerate() if x.name == "hits-14"]:
            t.join(timeout=120)
    finally:
        _drop(db, HITS.key)
        db.close()
        HITS.reset()


def test_the_admin_system_page_hides_every_snapshot_row(client, admin_client):
    from app.database import SessionLocal
    from app.services.hits_snapshot import HITS

    db = SessionLocal()
    try:
        HITS.store(db, {"marker": "NOT-A-SETTING-5128"}, time.time())
        page = admin_client.get("/admin/system")
        assert page.status_code == 200 and "NOT-A-SETTING-5128" not in page.text
    finally:
        _drop(db, HITS.key)
        db.close()


def test_every_page_is_measured_where_the_data_is(client, capsys):
    from scripts.page_timing import main, pages
    from app.main import app

    ps = pages(app)
    assert "/evidence" in ps and "/hits" in ps and "/desk?symbol=GOLD" in ps
    assert not any(p.startswith("/api/") or p.startswith("/webhooks") for p in ps)
    assert main(["--only", "/evidence,/hits,/soak"]) == 0
    out = capsys.readouterr().out
    assert "SLOWEST FIRST" in out and "/evidence" in out and "/hits" in out and "page(s) need attention" in out


def test_a_slow_page_is_logged_with_its_name_and_every_page_says_its_ms(user_client, monkeypatch, caplog):
    import logging

    from app import main as M

    r = user_client.get("/dashboard")
    assert r.status_code == 200 and int(r.headers["X-Page-Ms"]) >= 0
    monkeypatch.setattr(M, "SLOW_PAGE_S", 0.0)
    with caplog.at_level(logging.WARNING, logger="brotherbot.slow_page"):
        user_client.get("/dashboard")
    assert any("SLOW PAGE" in rec.message and "/dashboard" in rec.message for rec in caplog.records)

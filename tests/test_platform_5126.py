"""v5.126 — a lab compute that threw says FAILED on the page, with its error,
never COMPUTING forever. A page that cannot be wrong is a page that lies.
"""


def test_a_failed_lab_compute_is_said_on_the_page_not_hidden_behind_computing(user_client, monkeypatch):
    from app.routers import intel
    from app.services import evidence_lab as EL

    with EL._LAB_LOCK:
        EL._LAB.update({"at": None, "value": None, "running": False,
                        "error": "OperationalError: canceling statement due to statement timeout", "failed_at": 1.0})
    try:
        st = EL.lab_status()
        assert st["state"] == "FAILED" and "statement timeout" in st["error"]
        # the page: lab_cached would compute inline under pytest, so the cold read is forced
        monkeypatch.setattr(EL, "lab_cached", lambda db, max_age_s=EL.LAB_TTL_S: None)
        page = user_client.get("/evidence")
        assert page.status_code == 200 and 'data-lab-state="FAILED"' in page.text
        assert "statement timeout" in page.text and 'data-lab-state="COMPUTING"' not in page.text
        # a thread running with no error yet is COMPUTING, said as such
        with EL._LAB_LOCK:
            EL._LAB.update({"error": "", "running": True})
        assert EL.lab_status()["state"] == "COMPUTING"
        page = user_client.get("/evidence")
        assert 'data-lab-state="COMPUTING"' in page.text and 'data-lab-state="FAILED"' not in page.text
        # with a snapshot in hand the status is FRESH whatever an old error said
        with EL._LAB_LOCK:
            EL._LAB.update({"running": False, "at": 1.0, "value": {}, "error": "stale words"})
        assert EL.lab_status()["state"] == "FRESH"
    finally:
        with EL._LAB_LOCK:
            EL._LAB.update({"at": None, "value": None, "running": False, "error": ""})
            EL._LAB.pop("failed_at", None)
    assert intel is not None

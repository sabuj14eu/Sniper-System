"""v4.20 — the bot box publishes specs; the platform makes them readable.

Two things, both from the same relay: work orders now arrive as
`kind:"doc"` artifacts (so a spec never has to be pasted into chat), and
a symbol-less orphan close must stop becoming a market called "NONE".
"""
H = {"X-Brain-Secret": "test-brain-secret"}


def _push_doc(client, **payload):
    from app.models.user import utcnow

    body = {"kind": "doc", "format": "markdown",
            "generated_at": utcnow().isoformat(), **payload}
    assert client.post("/webhooks/brain/artifact", headers=H,
                       json=body).status_code == 200


def test_a_pushed_doc_is_readable_with_its_provenance(user_client, client):
    _push_doc(client, doc_id="TRADE_DESK_LIVE_MGMT", title="Trade Desk live mgmt",
              repo="brother_sniper_v7", path="docs/TRADE_DESK_LIVE_MGMT_WORK_ORDER.md",
              commit="abc1234def5678", bytes=11600,
              markdown="# Work order\n\nchart, NY column, position panel.\n")
    body = user_client.get("/brain-docs").text
    assert "Trade Desk live mgmt" in body
    assert "brother_sniper_v7/docs/TRADE_DESK_LIVE_MGMT_WORK_ORDER.md" in body
    assert "abc1234d" in body                       # commit, so it is traceable
    assert "chart, NY column, position panel." in body


def test_a_doc_cannot_inject_markup_into_the_dashboard(user_client, client):
    """Rendered as plain text: no markdown library (no new dependency
    before Phase 3) and no HTML interpretation. A document is data."""
    _push_doc(client, doc_id="EVIL", title="evil",
              markdown="<script>alert('x')</script>\n<b>bold</b>")
    body = user_client.get("/brain-docs?doc=EVIL").text
    assert "<script>alert" not in body              # escaped, never executed
    assert "&lt;script&gt;" in body
    assert "&lt;b&gt;bold&lt;/b&gt;" in body        # shown verbatim, not bolded


def test_a_re_pushed_doc_supersedes_rather_than_duplicating(user_client, client):
    _push_doc(client, doc_id="REV", title="Work order rev 1", markdown="one")
    _push_doc(client, doc_id="REV", title="Work order rev 2", markdown="two")
    body = user_client.get("/brain-docs?doc=REV").text
    assert "Work order rev 2" in body and "two" in body
    assert "superseded by a newer push" in body     # rev 1 kept, marked
    assert user_client.get("/brain-docs").status_code == 200


def test_the_docs_page_is_in_the_sidebar(user_client):
    body = user_client.get("/desk").text
    assert 'href="/brain-docs"' in body and "Brain Docs" in body


# --- the orphan close ------------------------------------------------------

def test_a_symbol_less_orphan_close_is_stored_empty_and_flagged(client):
    """The bot box guessed we DECLINE a row with no symbol. We didn't —
    `str(None)` made it the literal string "NONE", which is exactly the
    phantom market v4.15 filtered off the v7 desk. Cause fixed here: the
    row is still accepted (their sender halts on any non-2xx, so refusing
    one row would stop a whole backfill), stored with an EMPTY symbol,
    and flagged on the timeline. The platform never invents a symbol."""
    from app.database import SessionLocal
    from app.models.trading import Signal, SignalEvent

    db = SessionLocal()
    db.query(Signal).filter(Signal.signal_id == "v7-ORPHAN-1").delete()
    db.commit()
    db.close()

    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": "v7-ORPHAN-1", "system": "BSv7", "symbol": None,
        "direction": "BUY", "status": "closed", "orphan_close": True})
    assert r.status_code == 200                     # accepted, never refused

    db = SessionLocal()
    sig = db.query(Signal).filter_by(signal_id="v7-ORPHAN-1").one()
    assert sig.symbol == ""                         # NOT the string "NONE"
    assert sig.status == "closed"
    assert sig.raw_payload["orphan_close"] is True  # verbatim
    ev = (db.query(SignalEvent)
          .filter_by(signal_id=sig.id, stage="symbol_missing").one())
    assert "never as a market named 'NONE'" in ev.detail
    db.query(SignalEvent).filter_by(signal_id=sig.id).delete()
    db.query(Signal).filter(Signal.signal_id == "v7-ORPHAN-1").delete()
    db.commit()
    db.close()

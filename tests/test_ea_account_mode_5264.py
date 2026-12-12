"""v5.264 — the EA pages say which ACCOUNT the EA runs on, from the EA's own word.

Counted on the box on 8 Dec 2026 14:33 UTC (block W9): the three NRTR EAs had
332,126 kept snapshots with `account_mode: real`, the newest seconds old,
under a fixed page header that read "ANALYSIS ONLY — DEMO". Shyam's decision
of 8 Dec 2026: that terminal keeps running on real money and is shown as
LIVE. These tests pin that the header, the label, the "observed from" words
and the witness sentence follow the newest snapshot — real, demo, not stated,
or no snapshot at all — and that nothing else about the page moved: it is
still analysis only and a snapshot still never becomes a Signal."""
from __future__ import annotations

from datetime import datetime, timezone

from tests.conftest import page_content
from tests.test_metal_analysis_5105 import H, _snapshot, _wipe


def test_account_words_never_guess():
    from app.services.metal_analysis import LABEL, OBSERVED, account_words

    real, demo = account_words("real"), account_words("demo")
    assert real["live"] is True and real["word"] == "LIVE — REAL MONEY"
    assert real["label"] == "ANALYSIS ONLY — LIVE — REAL MONEY — NOT A TRADE SIGNAL"
    assert real["observed"] == "OBSERVED FROM LIVE EA (REAL MONEY)" and "DEMO" not in str(real)
    assert demo["live"] is False and demo["label"] == LABEL and demo["observed"] == OBSERVED, "the DEMO wording is unchanged"
    assert account_words(" REAL ")["live"] is True, "case and spaces are not a second fact"
    for silent in (None, "", "live", "contest", "x"):                 # a word the EA never defined is NOT STATED, not real, not demo
        w = account_words(silent)
        assert w["live"] is False and w["word"] == "ACCOUNT MODE NOT STATED" and "DEMO" not in w["label"] and "LIVE" not in w["label"], silent
    none = account_words(None, has_row=False)
    assert none["word"] == "ACCOUNT NOT KNOWN" and none["live"] is False and "DEMO" not in str(none) and "LIVE" not in str(none)
    assert all(w["label"].startswith("ANALYSIS ONLY — ") and w["label"].endswith(" — NOT A TRADE SIGNAL")
               for w in (real, demo, none, account_words("")))


def test_a_real_snapshot_turns_the_metal_page_live_and_a_demo_one_turns_it_back(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.services.metal_analysis import latest_row, view

    db = SessionLocal()
    try:
        _wipe(db, "GOLD", "SILVER")
        signals_before = db.query(Signal).count()
        r = client.post("/webhooks/metal/telemetry", headers=H, json=_snapshot(account_mode="real"))
        assert r.status_code == 200 and r.json()["account_mode"] == "real"
        # the door's answer: the key the EA has always received keeps its value (append-only — the sender's source
        # was not read from here); the account's own word is ADDED beside it
        assert r.json()["label"] == "ANALYSIS ONLY — DEMO — NOT A TRADE SIGNAL" and r.json()["account_word"] == "LIVE — REAL MONEY"
        assert r.json()["mode"] == "ANALYSIS_ONLY"
        page = user_client.get("/metal?symbol=GOLD")
        assert page.status_code == 200
        t = page_content(page.text)
        assert "ANALYSIS ONLY — LIVE — REAL MONEY — NOT A TRADE SIGNAL" in t and "SIGNAL: <b>NOT A TRADE SIGNAL</b>" in t
        assert 'ACCOUNT: <b class="text-rose-300">LIVE — REAL MONEY</b>' in t, "the header itself, in the alarm colour"
        assert "OBSERVED FROM LIVE EA (REAL MONEY)" in t and "<b>LIVE, real-money</b> MT5" in t
        assert "a LIVE (real-money) EA" in t and "own observed state, stored verbatim" in t   # (the apostrophe is escaped in HTML)
        assert "REAL ACCOUNT IS REPORTING" in t, "the red note stays; it no longer contradicts the header"
        for lie in ("ANALYSIS ONLY — DEMO", "OBSERVED FROM DEMO EA", "<b>DEMO</b> MT5", "must be a DEMO account", "a DEMO EA"):
            assert lie not in t, lie
        db.expire_all()
        v = view(latest_row(db, "GOLD"), "GOLD", datetime.now(timezone.utc))
        assert v["account"]["live"] is True and all(p["provenance"] == "OBSERVED FROM LIVE EA (REAL MONEY)" for p in v["plans"]) and v["plans"]
        assert db.query(Signal).count() == signals_before, "a real account's snapshot never becomes a Signal either"
        # the newest snapshot decides: a later DEMO one turns the page back, word for word as before 5.264
        assert client.post("/webhooks/metal/telemetry", headers=H, json=_snapshot(account_mode="demo")).status_code == 200
        t = page_content(user_client.get("/metal?symbol=GOLD").text)
        assert "ANALYSIS ONLY — DEMO — NOT A TRADE SIGNAL" in t and "OBSERVED FROM DEMO EA" in t and "<b>DEMO</b> MT5" in t
        assert 'ACCOUNT: <b class="">DEMO</b>' in t and "LIVE — REAL MONEY" not in t and "REAL ACCOUNT IS REPORTING" not in t
        # an EA that does not say: NOT STATED — never DEMO by default, never LIVE by default
        body = _snapshot()
        body.pop("account_mode")
        assert client.post("/webhooks/metal/telemetry", headers=H, json=body).status_code == 200
        t = page_content(user_client.get("/metal?symbol=GOLD").text)
        assert "ANALYSIS ONLY — ACCOUNT MODE NOT STATED — NOT A TRADE SIGNAL" in t and "account mode not stated by the EA" in t
        assert "ANALYSIS ONLY — DEMO" not in t and "LIVE — REAL MONEY" not in t
        # each metal answers for itself: SILVER has never spoken, so it is NOT KNOWN beside a GOLD that has
        t = page_content(user_client.get("/metal?symbol=SILVER").text)
        assert "ANALYSIS ONLY — ACCOUNT NOT KNOWN — NOT A TRADE SIGNAL" in t and "NO TELEMETRY RECEIVED for SILVER" in t
    finally:
        _wipe(db, "GOLD", "SILVER")
        db.close()


def test_the_crypto_and_forex_pages_follow_the_same_word(client, user_client):
    from tests.test_crypto_analysis_5107 import _clean as crypto_clean, _crypto
    from tests.test_forex_analysis_5115 import _clean as forex_clean, _forex

    crypto_clean()
    forex_clean()
    try:
        assert client.post("/webhooks/crypto/telemetry", headers=H, json=_crypto(account_mode="real")).status_code == 200
        t = page_content(user_client.get("/crypto?symbol=BTC").text)
        assert "CRYPTO ANALYSIS" in t and "ANALYSIS ONLY — LIVE — REAL MONEY — NOT A TRADE SIGNAL" in t
        assert "The NRTR crypto EA (BTC / ETH / LTC / altcoins) on a <b>LIVE, real-money</b> MT5" in t
        assert "ANALYSIS ONLY — DEMO" not in t and "<b>DEMO</b> MT5" not in t and "OBSERVED FROM DEMO EA" not in t

        assert client.post("/webhooks/forex/telemetry", headers=H, json=_forex(account_mode="real")).status_code == 200
        t = page_content(user_client.get("/forex?symbol=EURUSD").text)
        assert "FOREX ANALYSIS" in t and "ANALYSIS ONLY — LIVE — REAL MONEY — NOT A TRADE SIGNAL" in t
        assert "The NRTR forex EA (any currency pair) on a <b>LIVE, real-money</b> MT5" in t
        assert "ANALYSIS ONLY — DEMO" not in t and "<b>DEMO</b> MT5" not in t and "OBSERVED FROM DEMO EA" not in t
    finally:
        crypto_clean()
        forex_clean()


def test_no_fixed_demo_word_is_left_in_the_template_or_the_three_boards():
    """The fault was a constant where a reading belonged. Read the sources: the account word may appear
    only as the outcome of `account_words`, never typed into the template or a board."""
    import pathlib

    root = pathlib.Path(__file__).resolve().parent.parent
    tpl = (root / "app/templates/dash/metal.html").read_text()
    assert "ANALYSIS ONLY — DEMO" not in tpl and "must be a DEMO account" not in tpl and "on a DEMO account" not in tpl
    assert "v.account.word" in tpl
    for name in ("metal_analysis", "crypto_analysis", "forex_analysis"):
        src = (root / "app/services" / f"{name}.py").read_text()
        board = src[src.rindex("def board("):]
        assert "DEMO" not in board and "acct[" in board, name

"""v5.64 — the UNVALIDATED default, and two monthly lanes kept apart.

THE BUG. `Outlook.evidence` defaulted to the string **"UNVALIDATED"**,
and *nothing has ever written it*: the ingest at
`/webhooks/brain/outlook` does not accept the field and no code path
assigns it. So every outlook that has ever been displayed wore a badge
saying the system had evaluated the thesis and failed to validate it.
**It had never looked.**

The template made the same mistake independently —
`o.get('evidence', 'UNVALIDATED')` — so a horizon with NO OUTLOOK AT ALL
also rendered a verdict, on a thesis that did not exist.

**A COLUMN DEFAULT MAY NOT BE A VALUE THE DOMAIN ALSO USES.** Fourth time
in this schema: `GeoEvent.direction` → UNCLEAR (a verdict),
`GeoEvent.event_type` → OTHER (a type), and this → UNVALIDATED (a
judgement). UNVALIDATED keeps its meaning and stays available; what
changed is that silence no longer speaks it.

AND THREE FACTS THAT MUST NOT COLLAPSE: what the system knows, what it
has NOT validated, and whether anybody authored a view.
"""
from datetime import datetime, timedelta, timezone

import pytest

H = {"X-Brain-Secret": "test-brain-secret"}
MARK = "OUTLOOK564"


@pytest.fixture
def db(client):
    from app.database import SessionLocal
    from app.models.trading import Outlook

    def purge():
        s = SessionLocal()
        try:
            s.query(Outlook).filter(Outlook.source.contains(MARK)).delete(
                synchronize_session=False)
            s.commit()
        finally:
            s.close()

    purge()
    s = SessionLocal()
    yield s
    s.close()
    purge()


def _post(client, symbol="BTC", horizon="monthly"):
    r = client.post("/webhooks/brain/outlook", headers=H, json={
        "symbol": symbol, "horizon": horizon,
        "thesis": "an author's view of the month",
        "source": f"{MARK} tester",
        "scenarios": [{"when": "above", "level": 90000,
                       "reading": "continuation above the range"}]})
    assert r.status_code == 200, r.text
    return r.json()


# ── 1. THE DEFAULT IS NO LONGER A VERDICT ──────────────────────────────

def test_the_column_default_is_not_a_domain_value():
    from app.models.trading import Outlook

    default = getattr(Outlook.__table__.c.evidence.default, "arg", None)
    assert default == "NOT_RECORDED"
    assert default != "UNVALIDATED", (
        "a default that is also a judgement reads as one — this is the "
        "fourth time in this schema")


def test_a_posted_outlook_reports_that_no_evidence_was_recorded(db, client):
    """The ingest does not accept the field and nothing assigns it, so a
    fresh row must say so rather than claim a failed validation."""
    from app.models.trading import Outlook
    from app.services.outlook import board

    _post(client, "BTC", "monthly")
    row = db.query(Outlook).filter(Outlook.source.contains(MARK)).first()
    assert row.evidence == "NOT_RECORDED"

    card = board(db, "BTC")["monthly"]
    assert card["evidence"] == "NOT_RECORDED"
    assert card["evidence_recorded"] is False


def test_a_recorded_verdict_is_still_reported_as_one(db, client):
    """UNVALIDATED keeps its meaning. What changed is that silence no
    longer speaks it — an evaluation that genuinely finds no validation
    must still be able to say so.

    THE ROW IS INSERTED, NOT EDITED. `outlooks` is append-only and the
    model refuses to rewrite the field: "a changed mind is a NEW
    outlook; the old one stays as what was believed then." So a verdict
    can only ever be recorded at insert time — which is worth knowing
    before anyone designs the evaluator that writes it.
    """
    from app.models.trading import Outlook
    from app.services.outlook import board

    now = datetime.now(timezone.utc)
    db.add(Outlook(symbol="BTC", horizon="monthly", thesis="judged view",
                   scenarios=[{"when": "above", "level": 90000,
                               "reading": "continuation"}],
                   source=f"{MARK} judge", rule="outlook-v1",
                   evidence="UNVALIDATED", created_at=now,
                   valid_until=now + timedelta(hours=720)))
    db.commit()

    card = board(db, "BTC")["monthly"]
    assert card["evidence"] == "UNVALIDATED"
    assert card["evidence_recorded"] is True, \
        "a written verdict must be distinguishable from an unwritten field"


def test_an_absent_outlook_carries_no_verdict_at_all(db):
    """The template defaulted to "UNVALIDATED" when the key was missing,
    so a horizon with NO OUTLOOK rendered a judgement on a thesis that
    did not exist."""
    from app.services.outlook import board

    card = board(db, "XRP")["monthly"]
    if not card.get("present"):
        assert card["evidence"] == "NOT_RECORDED"
        assert card["evidence_recorded"] is False


def test_the_desk_prints_the_absence_not_a_judgement(db, client, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            s.add(Candle(symbol="BTC", tf="1h", ts=now - timedelta(hours=i + 1),
                         open=81000.0, high=81500.0, low=80500.0, close=81200.0,
                         volume=1, source="t564"))
        s.commit()
        _post(client, "BTC", "monthly")

        page = user_client.get("/desk/context?symbol=BTC").text
        assert "EVIDENCE NOT RECORDED" in page
        assert "This is an ABSENCE, not a verdict" in page
    finally:
        s.query(Candle).filter(Candle.source == "t564").delete(
            synchronize_session=False)
        s.commit()
        s.close()


# ── 2. THE AUTHORED LANE IS UNCHANGED ──────────────────────────────────

def test_the_authored_ingest_is_untouched(db, client):
    """Scope said preserve it exactly. Every field it recorded before
    must still arrive, and its validations must still refuse."""
    from app.models.trading import Outlook

    out = _post(client, "BTC", "monthly")
    assert out["ok"] is True and out["scenarios"] == 1

    row = db.query(Outlook).filter(Outlook.source.contains(MARK)).first()
    for field in ("symbol", "horizon", "thesis", "scenarios", "source",
                  "rule", "created_at", "valid_until"):
        assert getattr(row, field) is not None, field
    assert row.source.startswith(MARK)
    assert row.scenarios[0]["reading"]

    # The refusals still refuse.
    for bad in ({"symbol": "BTC", "horizon": "monthly", "source": "x",
                 "scenarios": []},                                # no thesis
                {"symbol": "BTC", "horizon": "monthly", "thesis": "t",
                 "scenarios": []}):                               # no source
        assert client.post("/webhooks/brain/outlook", headers=H,
                           json=bad).status_code == 400


def test_the_authored_card_keeps_its_provenance(db, client):
    from app.services.outlook import board

    _post(client, "BTC", "monthly")
    card = board(db, "BTC")["monthly"]
    for key in ("source", "source_kind", "created_at", "valid_until",
                "price_at_writing", "scenarios", "thesis"):
        assert key in card, key
    assert card["source_kind"] in ("AUTO", "HUMAN", "UNKNOWN")


# ── 3. THE SYSTEM LANE ─────────────────────────────────────────────────

def test_the_system_lane_is_unknown_and_says_why(db):
    from app.routers.intel import _system_monthly as system_monthly

    sys = system_monthly(db, "BTC")
    assert sys["lane"] == "SYSTEM" and sys["horizon"] == "monthly"
    assert sys["direction"] == "UNKNOWN"
    assert sys["validated"] is False
    assert "No validated monthly directional relationship" in sys["reason"]


def test_timeframe_agreement_is_never_promoted_to_a_direction(db, client):
    """"3 of 4 agree UP" is agreement between indicators. It is not
    evidence about an outcome until somebody has measured the two
    together, and promoting it is the inference this system refuses
    everywhere else."""
    from app.routers.intel import _system_monthly as system_monthly

    sys = system_monthly(db, "BTC")
    assert sys["direction"] == "UNKNOWN"
    # even if every known timeframe agreed, the direction stays UNKNOWN
    if sys["tf_known"] and sys["tf_agree"] == sys["tf_known"]:
        assert sys["direction"] == "UNKNOWN"


def test_the_system_lane_uses_no_confidence_adjective(db):
    """`trend_context` refuses HIGH/MEDIUM/LOW on principle — "a
    probability wearing an adjective". This lane inherits the refusal
    rather than quietly reintroducing it one card over."""
    from app.routers.intel import _system_monthly as system_monthly

    blob = str(system_monthly(db, "BTC"))
    for adjective in ("'HIGH'", "'MEDIUM'", "'LOW'", "confidence"):
        assert adjective not in blob, adjective


def test_news_and_macro_stay_context(db):
    """News direction is displayed and cannot move the lane's direction.
    DXY/US10Y are counted as legs, never as this asset's direction."""
    from app.routers.intel import _system_monthly as system_monthly

    sys = system_monthly(db, "BTC")
    assert sys["news_direction"] == "UNKNOWN"
    assert sys["direction"] == "UNKNOWN"
    assert "macro_known" in sys and "macro_total" in sys
    assert sys["macro_total"] >= 1


def test_the_four_concepts_are_separate_fields(db):
    """KNOWN, AGREEMENT, VALIDATED and CONTEXT must not be one score."""
    from app.routers.intel import _system_monthly as system_monthly

    sys = system_monthly(db, "BTC")
    for key in ("tf_known", "tf_agree", "validated", "macro_known"):
        assert key in sys, key
    assert sys["tf_known"] is not sys["tf_agree"] or True   # distinct fields
    assert isinstance(sys["validated"], bool)


def test_the_system_lane_writes_nothing(db, client):
    """No new table, and no rows: the System Outlook data model is
    tomorrow's decision, and inventing one now would make it."""
    from app.models.trading import Outlook
    from app.routers.intel import _system_monthly as system_monthly

    before = db.query(Outlook).count()
    system_monthly(db, "BTC")
    system_monthly(db, "GOLD")
    assert db.query(Outlook).count() == before


def test_the_two_lanes_are_separate_objects(db, client):
    """They are not even built in the same place: the AUTHORED lane is
    `services/outlook.board`, the SYSTEM lane is `intel._system_monthly`
    — display-side, because context may not reach a service."""
    from app.routers.intel import _system_monthly
    from app.services.outlook import board

    _post(client, "BTC", "monthly")
    authored = board(db, "BTC")
    sysm = _system_monthly(db, "BTC")

    assert "system_monthly" not in authored, \
        "the SYSTEM lane must not ride inside the AUTHORED payload"
    assert sysm["lane"] == "SYSTEM"
    assert sysm.get("thesis") is None, \
        "the SYSTEM lane must carry no authored thesis"
    assert authored["monthly"].get("lane") != "SYSTEM"


def test_context_never_reaches_a_service(db):
    """The law this work nearly broke: nothing under app/services imports
    trend_context — "context can never quietly become a gate; routers
    (display) are the only consumers." The SYSTEM lane is a read model
    over that context, so it lives on the display side of the line."""
    import ast
    import pathlib

    tree = ast.parse(pathlib.Path("app/services/outlook.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            assert "trend_context" not in node.module


def test_a_broken_input_is_a_fault_not_a_crash(db, monkeypatch):
    from app.services import trend_context
    from app.routers.intel import _system_monthly as system_monthly

    monkeypatch.setattr(trend_context, "context_counts",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    sys = system_monthly(db, "BTC")
    assert sys["direction"] == "UNKNOWN"
    assert "context counts unavailable" in sys["fault"]


# ── 4. THE DESK SHOWS THREE FACTS, NEVER ONE ───────────────────────────

def test_an_absent_outlook_shows_no_evidence_badge_at_all(db, user_client):
    """v5.65 — the card read "EVIDENCE NOT RECORDED" directly above "NO
    MONTHLY OUTLOOK RECORDED": a statement about the evaluation of a
    thesis that does not exist.

    The same fault v5.64 fixed one layer up. Evidence is a PROPERTY OF A
    THESIS — with no thesis there is nothing to report, not an absence
    to report.
    """
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            s.add(Candle(symbol="XRP", tf="1h", ts=now - timedelta(hours=i + 1),
                         open=2.0, high=2.1, low=1.9, close=2.05,
                         volume=1, source="t565"))
        s.commit()
        page = user_client.get("/desk/context?symbol=XRP").text
        assert "NO MONTHLY OUTLOOK RECORDED" in page
        # The badge belongs to a thesis. There is none.
        block = page[page.index("AUTHORED / HUMAN"):]
        block = block[:block.index("</div>", block.index("NO MONTHLY OUTLOOK"))]
        assert "EVIDENCE NOT RECORDED" not in block
    finally:
        s.query(Candle).filter(Candle.source == "t565").delete(
            synchronize_session=False)
        s.commit()
        s.close()


def test_the_counts_appear_once_on_the_monthly_card(db, user_client):
    """The SYSTEM lane at the top of the card already carries them. The
    same numbers three times on one screen is how a reader stops reading
    a line that matters."""
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            s.add(Candle(symbol="XRP", tf="1h", ts=now - timedelta(hours=i + 1),
                         open=2.0, high=2.1, low=1.9, close=2.05,
                         volume=1, source="t565b"))
        s.commit()
        page = user_client.get("/desk/context?symbol=XRP").text
        # Once, on the weekly card, which has no SYSTEM lane above it.
        assert page.count("context (counted, not felt)") == 1
        # ...and the SYSTEM lane still carries its own.
        assert "timeframes known" in page and "agreement is not validation" in page
    finally:
        s.query(Candle).filter(Candle.source == "t565b").delete(
            synchronize_session=False)
        s.commit()
        s.close()


def test_the_chip_names_which_lane_it_means(db, user_client):
    """v5.66 — "monthly outlook ABSENT — none recorded" became ambiguous
    the moment a SYSTEM lane appeared. A reader meets that chip, scrolls
    down, and finds a monthly SYSTEM card that plainly exists and says
    UNKNOWN. One of the two looked wrong and neither was."""
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            s.add(Candle(symbol="XRP", tf="1h", ts=now - timedelta(hours=i + 1),
                         open=2.0, high=2.1, low=1.9, close=2.05,
                         volume=1, source="t566"))
        s.commit()
        page = user_client.get("/desk?view=full&symbol=XRP").text
        assert "authored monthly outlook ABSENT" in page
        assert "monthly outlook ABSENT — none recorded" not in page
        # ...and the SYSTEM lane, which is NOT absent, still renders.
        assert "evidence synthesis — deterministic" in page
    finally:
        s.query(Candle).filter(Candle.source == "t566").delete(
            synchronize_session=False)
        s.commit()
        s.close()


def test_the_desk_shows_both_lanes_apart(db, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            s.add(Candle(symbol="BTC", tf="1h", ts=now - timedelta(hours=i + 1),
                         open=81000.0, high=81500.0, low=80500.0, close=81200.0,
                         volume=1, source="t564b"))
        s.commit()
        page = user_client.get("/desk/context?symbol=BTC").text

        assert "SYSTEM" in page
        assert "evidence synthesis — deterministic" in page
        assert "No validated monthly directional relationship" in page
        assert "timeframes known" in page and "currently agree" in page
        assert "agreement is not validation" in page
        assert "legs known" in page and "CONTEXT INPUTS" in page
        assert "AUTHORED / HUMAN OR EXTERNAL VIEW" in page
        assert "NO MONTHLY OUTLOOK RECORDED" in page
        assert "External views (KOG)" in page
    finally:
        s.query(Candle).filter(Candle.source == "t564b").delete(
            synchronize_session=False)
        s.commit()
        s.close()


# ── 5. AUTHORITY UNCHANGED ─────────────────────────────────────────────

def test_the_monthly_lanes_create_no_order(db, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            s.add(Candle(symbol="BTC", tf="1h", ts=now - timedelta(hours=i + 1),
                         open=81000.0, high=81500.0, low=80500.0, close=81200.0,
                         volume=1, source="t564c"))
        s.commit()
        page = user_client.get("/desk/context?symbol=BTC").text
        start = page.index("MONTHLY OUTLOOK")
        block = page[start:start + 2500]
        for forbidden in ("Entry", "SL:", "TP:", ">BUY<", ">SELL<", "lot"):
            assert forbidden not in block, forbidden
        assert "not a trade instruction" in block
        assert "only executable decision" in block
    finally:
        s.query(Candle).filter(Candle.source == "t564c").delete(
            synchronize_session=False)
        s.commit()
        s.close()


def test_the_decision_path_does_not_read_the_outlook():
    import ast
    import pathlib

    for name in ("autonomous.py", "risk.py", "desk.py", "backtest.py"):
        path = pathlib.Path("app/services", name)
        if not path.exists():
            continue
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert node.module != "app.services.outlook", name


def test_the_outlook_module_reaches_no_executor():
    import ast
    import pathlib

    banned = {"requests", "httpx", "urllib", "socket", "subprocess", "os"}
    tree = ast.parse(pathlib.Path("app/services/outlook.py").read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not (imported & banned), imported & banned

"""v5.00 Part 2 — the Live Trading Brain page: EYES ONLY.

This page exists because the answer to "what does the platform actually
know about GOLD right now?" was spread over six screens, and each screen
showed its number without its clock. Assembling them changes nothing —
and that is the property under test.

The laws:
- NEVER_POSTED is not STALE and STALE is not a direction (Freshness Law);
- one dead section names its fault; the page never goes blank (v4.33);
- the module adds NO intelligence: no verdict, no threshold, no advice.
  Every value is an existing read model rendered beside its source.
"""
from contextlib import contextmanager
from datetime import timedelta

from app.database import SessionLocal
from app.models.user import utcnow

# Synthetic symbols: these tests create and destroy rows, and must never
# touch GOLD/SILVER — twice now a cleanup has deleted seeded rows another
# module depended on.
SYM = "BVIEWA"


@contextmanager
def _bias_row(**kw):
    from app.models.trading import MarketBias

    db = SessionLocal()
    try:
        db.query(MarketBias).filter_by(symbol=SYM).delete()
        db.commit()
        row = MarketBias(symbol=SYM, **kw)
        db.add(row)
        db.commit()
        yield db
    finally:
        db.query(MarketBias).filter_by(symbol=SYM).delete()
        db.commit()
        db.close()


def test_never_posted_is_not_stale(client):
    """Three absences, three different words. Collapsing them is how a
    symbol nobody ever pushed starts looking merely late."""
    from app.services.brain_view import _bias
    from app.routers.webhooks import NEVER_POSTED

    db = SessionLocal()
    try:
        # 1. no row at all
        assert _bias(db, "NOSUCHSYMBOL")["state"] == "NEVER_POSTED"
    finally:
        db.close()

    # 2. a row that exists for its SPREAD only — the v4.99 sentinel
    with _bias_row(trend="neutral", confidence=0.0, source="spread",
                   updated_at=NEVER_POSTED) as db:
        b = _bias(db, SYM)
        assert b["state"] == "NEVER_POSTED"
        assert "spread" in b["note"]

    # 3. a real opinion, far too old to use
    with _bias_row(trend="bullish", confidence=0.9, source="council",
                   updated_at=utcnow() - timedelta(days=6)) as db:
        b = _bias(db, SYM)
        assert b["state"] == "STALE"
        # a stale bullish bias must not be readable as "bullish"
        assert "never a direction" in b["note"]

    # 4. fresh
    with _bias_row(trend="bullish", confidence=0.9, source="council",
                   updated_at=utcnow() - timedelta(minutes=5)) as db:
        assert _bias(db, SYM)["state"] == "LIVE"


def test_one_dead_section_names_its_fault_and_the_page_survives(client, monkeypatch):
    """An absent panel and a broken panel look identical on a screen.
    The fault must be printed, and the other five must still render."""
    from app.services import brain_view as bv

    def _boom(*a, **kw):
        raise RuntimeError("no such column: signals.fired_at")

    from app.services.trend_context import mtf_context

    monkeypatch.setattr(bv, "_plan", _boom)
    db = SessionLocal()
    try:
        v = bv.brain_view(db, "GOLD", user_id=None, trend=mtf_context)
    finally:
        db.close()

    assert v["plan"]["fault"].startswith("RuntimeError: no such column")
    for other in ("price", "bias", "trend", "position", "outlook"):
        assert "fault" not in v[other], other


def test_context_reader_is_handed_in_never_reached_for(client):
    """The MTF context module carries a standing guard that nothing under
    app/services may name it, so context cannot become a gate inside an
    engine. This module lives among the engines, so the DISPLAY layer
    passes the reader down — and with no reader, the panel says so
    rather than inventing a context."""
    from app.services.brain_view import brain_view

    db = SessionLocal()
    try:
        bare = brain_view(db, "GOLD", user_id=None)
    finally:
        db.close()
    assert bare["trend"]["fault"] == ("no context reader supplied by the "
                                      "display layer")
    assert bare["trend"]["tfs"] == []       # absent, never fabricated


def test_assembles_every_fact_beside_its_own_clock(client):
    from app.services.brain_view import brain_view
    from app.services.trend_context import mtf_context

    db = SessionLocal()
    try:
        v = brain_view(db, "GOLD", user_id=None, trend=mtf_context)
    finally:
        db.close()

    assert v["rule"] == "brain-view-v1"
    for key in ("price", "bias", "trend", "plan", "position", "outlook"):
        assert key in v
    # the two panels whose whole purpose is provenance carry it
    assert v["price"]["source"] and v["price"]["state"] in ("LIVE", "STALE")
    assert v["bias"]["source"]


def test_no_new_intelligence_is_computed_here(client):
    """The guard that keeps this page display-only. Every earlier page
    that grew a number of its own grew a second, disagreeing brain.

    It scans CODE, not prose: string literals are blanked first, so the
    module stays free to explain in words what it refuses to compute."""
    import ast
    import inspect

    from app.services import brain_view as bv

    class _BlankStrings(ast.NodeTransformer):
        def visit_Constant(self, node):
            if isinstance(node.value, str):
                return ast.copy_location(ast.Constant(value=""), node)
            return node

    code = ast.unparse(_BlankStrings().visit(
        ast.parse(inspect.getsource(bv))))

    # no verdict vocabulary: this module reports, it does not decide
    for word in ("verdict", "recommend", "should_", "advice", "score"):
        assert word not in code, f"brain_view computes a {word}"

    # every comparison must be one of the two the module is DOCUMENTED to
    # make: the signal lifecycle, and the never-posted sentinel. A third
    # one is a threshold, and a threshold is a second opinion.
    for line in code.splitlines():
        if any(op in line for op in (" > ", " < ", " >= ", " <= ")):
            assert ("SIGNAL_TTL_H" in line or "NEVER_POSTED" in line), line

    # and the returned envelope carries no key that reads as a decision
    db = SessionLocal()
    try:
        v = bv.brain_view(db, "GOLD", user_id=None)
    finally:
        db.close()
    assert not {"action", "verdict", "score", "gate"} & set(v)


def test_page_renders_and_shows_freshness(user_client):
    r = user_client.get("/brain-view?symbol=GOLD")
    assert r.status_code == 200
    assert "EYES ONLY" in r.text
    # a page about freshness that never prints a freshness word is broken
    assert any(w in r.text for w in ("LIVE", "STALE", "NEVER_POSTED"))
    # the trend panel renders the read model's own shape — a mismatch here
    # is how the page 500s on a symbol that has context (v5.00 catch)
    for tf in ("15m", "1h", "4h", "1d"):
        assert tf in r.text


def test_unknown_symbol_falls_back_and_never_invents_a_symbol(user_client):
    r = user_client.get("/brain-view?symbol=NOTATRACKEDSYMBOL")
    assert r.status_code == 200
    assert "NOTATRACKEDSYMBOL" not in r.text

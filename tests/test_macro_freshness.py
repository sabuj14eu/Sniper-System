"""v4.72 — the Macro & News page under the Freshness Law.

Shyam pasted /macro on a big news day: SILVER and US100 (whose bias the
radar showed as brain-silent for days) rendered "NEUTRAL 41%" with no
age, and the economic calendar read "No events loaded" with NO risk
banner anywhere. Two gaps, both the same law:

- /macro was the last page reading MarketBias RAW — no bias_freshness
  pass, so a days-old opinion rendered as current, and the alignment
  number let stale rows vote;
- news_risk's empty-table guard was blind to a DEAD feed: a table with
  only old rows read LOW forever, and the dashboard strip said
  "No high-impact news scheduled" — a claim nobody could stand behind.
"""
from contextlib import contextmanager
from datetime import timedelta

from app.database import SessionLocal
from app.models.trading import EconomicEvent, MarketBias
from app.models.user import utcnow

from tests.test_bias_coverage import borrowed_bias


@contextmanager
def _clean_events(db):
    saved = db.query(EconomicEvent).all()
    rows = [{c.name: getattr(e, c.name) for c in EconomicEvent.__table__.columns
             if c.name != "id"} for e in saved]
    db.query(EconomicEvent).delete()
    db.commit()
    try:
        yield
    finally:
        db.query(EconomicEvent).delete()
        for r in rows:
            db.add(EconomicEvent(**r))
        db.commit()


def test_stale_bias_renders_stale_on_macro_and_does_not_vote_in_alignment(user_client):
    db = SessionLocal()
    try:
        with borrowed_bias(db, "SILVER", 24 * 4, trend="bullish") as row:
            r = user_client.get("/macro")
            assert r.status_code == 200
            # the stale row says STALE with its age and its LAST opinion,
            # never a bare current-looking badge. The expected day count
            # comes from the SAME market clock the page uses — on a
            # weekend the clock freezes at Friday 22:00 (v4.82), so a
            # wall-clock "4d" fixture honestly reads 3d on Saturday.
            from app.services.scanner import bias_freshness

            _, stale_h = bias_freshness(row, "SILVER")
            assert stale_h and stale_h >= 24
            assert f"STALE {round(stale_h / 24)}d" in r.text
            assert "was BULLISH" in r.text
            assert "stale bias row(s) excluded" in r.text
    finally:
        db.close()


def test_dead_calendar_is_unknown_not_low_and_the_pages_say_so(user_client):
    from app.routers.workspace import news_risk

    db = SessionLocal()
    try:
        with _clean_events(db):
            # empty table — UNKNOWN (pre-existing law, still holds)
            assert news_risk(db)[0] == "UNKNOWN"
            # a feed that DIED: rows exist, newest is 5 days old → still
            # UNKNOWN, never LOW off leftover rows
            db.add(EconomicEvent(title="old CPI", impact="high", currency="USD",
                                 event_time=utcnow() - timedelta(days=5)))
            db.commit()
            assert news_risk(db)[0] == "UNKNOWN"
            # the macro page carries a visible UNKNOWN banner…
            r = user_client.get("/macro")
            assert "News risk UNKNOWN" in r.text
            assert "Missing news" in r.text
            # …and the dashboard strip refuses the "nothing scheduled" claim
            r = user_client.get("/dashboard")
            assert "No high-impact news scheduled" not in r.text
            assert "UNKNOWN" in r.text
            # a LIVE feed with an upcoming event is not UNKNOWN
            db.add(EconomicEvent(title="NFP", impact="high", currency="USD",
                                 event_time=utcnow() + timedelta(minutes=30)))
            db.commit()
            assert news_risk(db)[0] == "HIGH"
    finally:
        db.close()

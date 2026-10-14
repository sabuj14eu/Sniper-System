"""v5.156 — the page-level news banner is USD's: an Australian HIGH print
must not head a USD macro page as "elevated news risk"."""
from datetime import timedelta

from app.database import SessionLocal
from app.models.user import utcnow


def test_the_banner_names_only_the_pages_currency(client, user_client):
    from app.models.trading import EconomicEvent
    from app.routers.workspace import news_risk, next_high_impact

    db = SessionLocal()
    titles = ["Unemployment Rate NB56 AUD", "Core PPI m/m NB56 USD"]
    try:
        db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
        db.add(EconomicEvent(title=titles[0], impact="high", currency="AUD", affected_symbols=["AUDUSD"],
                             event_time=utcnow() + timedelta(hours=2)))
        db.commit()
        ev = next_high_impact(db)
        assert ev is None or ev.currency == "USD"                     # the AUD print never heads the banner
        risk, nev = news_risk(db)
        assert not (nev is not None and nev.title == titles[0])
        page = user_client.get("/macro").text
        assert "Elevated news risk: Unemployment Rate NB56 AUD" not in page
        db.add(EconomicEvent(title=titles[1], impact="high", currency="USD", affected_symbols=["GOLD", "SILVER", "US100"],
                             event_time=utcnow() + timedelta(hours=2)))
        db.commit()
        risk, nev = news_risk(db)
        assert risk == "ELEVATED" and nev.currency == "USD"
        page = user_client.get("/macro").text
        assert "Elevated news risk:" in page and "(USD; other currencies are read per asset below)" in page
    finally:
        db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
        db.commit(); db.close()

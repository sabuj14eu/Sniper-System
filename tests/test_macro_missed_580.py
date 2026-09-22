"""v5.80 — NO_FIGURE says WHY: MISSED (no calendar post in the 7 days after
the release — the one-week feed can never fill it by itself) is a
different fact from NO ACTUAL (the feed posted and carried none). Shyam's
page showed 27 of 29 indicators with no figure after the crontab wipe."""
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import sessionmaker


def test_missed_versus_no_actual_and_the_claims_alias():
    from app.models.platform import WebhookLog
    from app.models.trading import EconomicEvent
    from app.services import macro_scorecard as ms
    from tests.test_schema_guard_526 import _fresh_engine

    eng, path = _fresh_engine()
    try:
        db = sessionmaker(bind=eng)()
        now = datetime.now(timezone.utc)
        db.add(EconomicEvent(title="Retail Sales m/m", impact="high", currency="USD",
                             affected_symbols=["GOLD"], previous="0.2%", expected="0.5%", actual=None,
                             event_time=now - timedelta(days=10)))                        # no post after → MISSED
        db.add(EconomicEvent(title="Unemployment Claims", impact="medium", currency="USD",
                             affected_symbols=["GOLD"], previous="231K", expected="235K", actual=None,
                             event_time=now - timedelta(days=3)))                         # posts after → NO ACTUAL
        db.add(WebhookLog(source="brain", endpoint="/webhooks/brain/news", payload={},
                          created_at=now - timedelta(days=2)))
        db.commit()
        b = ms.board(db, now=now)
        rows = {r["label"]: r for c in b["categories"] for r in c["rows"]}
        rs, cl = rows["Retail Sales MoM"], rows["Initial Jobless Claims"]
        assert rs["state"] == ms.NO_FIGURE and rs["why_kind"] == "MISSED" and "one week" in rs["why"]
        assert cl["state"] == ms.NO_FIGURE and cl["why_kind"] == "NO ACTUAL"          # the alias matched
        assert b["coverage"]["by_state"]["MISSED"] == 1
        db.close()
    finally:
        eng.dispose()
        os.remove(path)

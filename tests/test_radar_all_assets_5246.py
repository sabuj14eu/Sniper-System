"""5.246 — the Radar lists every symbol the platform holds candles for, not only those with a brain bias."""
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.trading import Candle, MarketBias

SYM = "ZZRADAR5246"


def test_a_symbol_with_candles_and_no_bias_has_a_row_that_says_so(user_client):
    db = SessionLocal()
    try:
        assert db.query(MarketBias).filter_by(symbol=SYM).first() is None
        t0 = datetime.now(timezone.utc).replace(second=0, microsecond=0) - timedelta(hours=60)
        for i in range(220):
            db.add(Candle(symbol=SYM, tf="15m", ts=t0 + timedelta(minutes=15 * i), open=10 + i * 0.01,
                          high=10.5 + i * 0.01, low=9.5 + i * 0.01, close=10.2 + i * 0.01, volume=5))
        db.commit()
        page = user_client.get("/radar")
        assert page.status_code == 200
        text = page.text
        assert SYM in text
        row = text[text.index(SYM):][:1500]
        assert "no brain bias" in row and "BUY ZONE" not in row and "SELL ZONE" not in row
    finally:
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.commit()
        db.close()

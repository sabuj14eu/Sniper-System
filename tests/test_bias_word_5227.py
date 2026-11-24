"""v5.227 — THE DESK'S BIAS WORD LEAVES THE ROUTE ONLY WHEN THE BIAS IS LIVE.

The bot side, 24 Nov: nine `lane-live-v3` candidates carry `bias_word 'neutral'`; the freshness beside the word was
not recorded on their side, so they could not say whether the platform's neutral was LIVE. This is the answer from
our side of the join, held by a test instead of by a sentence: `desk.bias` is the VALIDATED bias — a stale row has
already been turned into "no word" by `scanner.bias_freshness` before it reaches the payload. So

    word "neutral" (or bullish, bearish)  ⇒  freshness.bias == "LIVE"
    a bias that is not LIVE               ⇒  no word at all (null), never "neutral"

A stale bias is INVALID, not neutral (the Freshness Law). If this test ever fails, v7's `UNKNOWN` cell has gained a
third meaning and both sides must be told.
"""
from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal

SECRET = {"X-Brain-Secret": "test-brain-secret"}


def _set_bias(symbol, trend, age_h):
    from app.models.trading import MarketBias

    db = SessionLocal()
    row = db.query(MarketBias).filter_by(symbol=symbol).first() or MarketBias(symbol=symbol)
    row.trend, row.confidence = trend, 55.0
    row.updated_at = datetime.now(timezone.utc) - timedelta(hours=age_h)
    db.add(row)
    db.commit()
    db.close()


def _desk(client, symbol):
    r = client.get(f"/api/v1/market/desk?symbol={symbol}", headers=SECRET)
    assert r.status_code == 200, r.text[:200]
    desk = r.json()["desk"]
    return desk.get("bias"), (desk.get("freshness") or {}).get("bias")


@pytest.fixture()
def btc_bias_restored():
    """This test moves the seeded BTC bias through three states; other tests read that row. Put it back."""
    from app.models.trading import MarketBias

    db = SessionLocal()
    row = db.query(MarketBias).filter_by(symbol="BTC").first()
    before = (row.trend, row.confidence, row.updated_at) if row else None
    db.close()
    yield
    db = SessionLocal()
    row = db.query(MarketBias).filter_by(symbol="BTC").first()
    if before is None:
        if row is not None:
            db.delete(row)
    else:
        row.trend, row.confidence, row.updated_at = before
    db.commit()
    db.close()


@pytest.mark.parametrize("trend", ["neutral", "bullish", "bearish"])
def test_a_word_is_given_only_with_a_live_bias(client, btc_bias_restored, trend):
    symbol = "BTC"                                      # trades every day: the market clock is the wall clock
    _set_bias(symbol, trend, age_h=1)
    word, fresh = _desk(client, symbol)
    assert (word, fresh) == (trend, "LIVE")
    _set_bias(symbol, trend, age_h=24 * 5)              # five days old: stale on any clock
    word, fresh = _desk(client, symbol)
    assert word is None and fresh == "STALE"            # INVALID — and NOT "neutral"


def test_no_bias_row_is_unknown_and_wordless(client):
    from app.models.trading import MarketBias

    db = SessionLocal()
    db.query(MarketBias).filter_by(symbol="BIASNONE").delete()
    db.commit()
    db.close()
    word, fresh = _desk(client, "BIASNONE")
    assert word is None and fresh == "UNKNOWN"

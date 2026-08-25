"""v4.71 — the brain-bias coverage audit, asserted.

The report Shyam filed was "market radar not update — silver and usa100".
The radar was correct: v4.70 already says the two streams out loud, and
both symbols read `brain silent Nd` beside LIVE candles. What was missing
was a way to state the REMAINING problem as evidence rather than as a
screenshot — which symbols the v18 push stopped covering, and how long.

Proofs here:
- a symbol whose bias is inside the freshness window is not reported;
- a symbol whose bias is past BIAS_MAX_AGE_H is reported as BRAIN SILENT
  with its market-clock age, and lands in the relay paste;
- candle freshness is printed on its own line from its own source, so a
  silent brain never makes live candles look dead (or the reverse).

This module borrows two real symbols and PUTS THEM BACK exactly as it
found them. A test that deletes rows it did not create is a test that
breaks whichever suite runs after it — this file learned that from
test_scanner, which needs the bias rows its own neighbours created.
"""
from contextlib import contextmanager
from datetime import timedelta

from app.database import SessionLocal
from app.models.trading import MarketBias
from app.models.user import utcnow

_FIELDS = ("trend", "confidence", "council_decision", "risk_level",
           "updated_at", "trend_strength", "council_as_of", "source")


@contextmanager
def borrowed_bias(db, symbol: str, hours_old: float, trend: str = "bullish"):
    """Set one bias row's age, then restore it (or remove a row we made)."""
    row = db.query(MarketBias).filter_by(symbol=symbol).first()
    created = row is None
    saved = {} if created else {f: getattr(row, f) for f in _FIELDS}
    if created:
        row = MarketBias(symbol=symbol)
        db.add(row)
    row.trend = trend
    row.source = "market_engine"
    row.updated_at = utcnow() - timedelta(hours=hours_old)
    db.commit()
    try:
        yield row
    finally:
        if created:
            db.delete(row)
        else:
            for f, v in saved.items():
                setattr(row, f, v)
        db.commit()


def test_silent_symbols_are_named_with_their_age_and_fresh_ones_are_not(client, capsys):
    from scripts.bias_coverage import main

    db = SessionLocal()
    try:
        with borrowed_bias(db, "SILVER", 24 * 6), borrowed_bias(db, "GOLD", 1):
            main(["SILVER", "GOLD"])
        out = capsys.readouterr().out
        assert "SILVER" in out and "BRAIN SILENT" in out
        # the fresh one is listed as LIVE and never appears in the gap list
        assert "GOLD" in out
        gap = out.split("gone silent on")[-1]
        assert "SILVER" in gap and "GOLD" not in gap
        # the ask is a push question, not a backfill instruction
        assert "Do NOT backfill" in out
        # both clocks are printed, each from its own source
        assert "our candles:" in out and "bias_age=" in out
    finally:
        db.close()


def test_a_symbol_with_no_bias_row_says_so_rather_than_inventing_one(client, capsys):
    from scripts.bias_coverage import main

    main(["NOSUCHSYM"])
    out = capsys.readouterr().out
    assert "NO BIAS ROW AT ALL" in out

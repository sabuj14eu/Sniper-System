"""v4.56 — the final evidence audit before any distance rule is designed.

Proofs:
- the >3 ATR arithmetic table shows the EXACT resolved-filled division
  (ΣR ÷ n) per split, with wins/losses/TP1/SL/TIMEOUT counted, and its
  contamination status counted ON the expectancy population — no
  clean-row expectancy derived anywhere;
- the by-engine / by-symbol cuts use the same resolved-filled
  methodology and label thin cells instead of concluding from them;
- the population glossary renders on /desk so candidates and resolved
  trades can never again be read as one number;
- the NY card carries its refresh identity (as-of + latest closed 15m
  bar) and the position half is labelled as a position event, never as
  the session state.
"""
from datetime import timedelta

from app.models.user import utcnow

SYM = "FARSYM"


def _obs(symbol=SYM, engine="auto-v1", dist=4.0, outcome="TP1", r=1.5,
         decision="BUY", bias="bullish", created_at=None):
    from app.models.trading import LaneObservation

    now = utcnow()
    atr, entry = 10.0, 100.0
    return LaneObservation(
        symbol=symbol, engine=engine, tf="15m", lookback=77,  # audit marker
        bar_ts=now, created_at=created_at or now, decision=decision,
        entry=entry, sl=entry - 10, tp1=entry + 15, bias=bias,
        last_close=entry + dist * atr, atr=atr, entry_dist_atr=dist,
        outcome=outcome, outcome_r=r,
        evaluated_at=None if outcome == "PENDING" else now)


def _seed(db):
    from app.models.trading import LaneObservation

    # lookback=77 marks every row this file creates (incl. the GOLD one),
    # so cleanup can never touch another test's data — and always runs
    # first, so a rerun never double-seeds.
    db.query(LaneObservation).filter_by(lookback=77).delete()
    # with-trend resolved: +2.0, -1.0, -1.0  → Σ 0.0 ÷ 3 = 0.000
    db.add(_obs(outcome="TP1", r=2.0))
    db.add(_obs(outcome="SL", r=-1.0))
    db.add(_obs(outcome="TIMEOUT", r=-1.0, engine="scalp-v1"))
    # candidates that must be in NO expectancy:
    db.add(_obs(outcome="NO-FILL", r=None))
    db.add(_obs(outcome="PENDING", r=None))
    # against-bias resolved loss on another engine:
    db.add(_obs(outcome="SL", r=-1.0, decision="SELL", bias="bullish",
                engine="scalp-v1"))
    # a contaminated resolved row (GOLD, born in the incident window):
    from app.services.evidence_integrity import CONTAMINATION_START
    db.add(_obs(symbol="GOLD", outcome="SL", r=-1.0,
                created_at=CONTAMINATION_START + timedelta(hours=1)))
    db.commit()


def test_far_arithmetic_is_the_exact_resolved_filled_division(client):
    from app.database import SessionLocal
    from app.services.evidence_integrity import far_bucket_arithmetic

    db = SessionLocal()
    try:
        _seed(db)
        # scope to this symbol via engine-independent call, then read cells
        rows = far_bucket_arithmetic(db)
    finally:
        db.close()
    assert "fault" not in rows
    wt = rows["cells"]["WITH-TREND"]
    # our three with-trend resolved rows are in there (other tests may add
    # more, so assert on our own seeded floor):
    assert wt["resolved"] >= 3 and wt["candidates"] >= 5
    # the division is printed as ΣR ÷ n and reproduces:
    assert wt["expectancy_r"] == round(wt["sum_r"] / wt["resolved"], 3)
    assert wt["tp1"] + wt["sl"] + wt["timeout"] == wt["resolved"]
    assert wt["wins"] + wt["losses"] + wt["flat"] == wt["resolved"]
    # contamination counted on the RESOLVED population, clean = rest:
    assert wt["contaminated"] + wt["clean"] == wt["resolved"]


def test_censored_rows_are_in_no_far_expectancy(client):
    from app.database import SessionLocal
    from app.services.evidence_integrity import far_bucket_arithmetic

    db = SessionLocal()
    try:
        _seed(db)
        before = far_bucket_arithmetic(db)["cells"]["ALL"]
        # flood with NO-FILL and PENDING — expectancy must not move
        from app.models.trading import LaneObservation  # noqa: F401
        for _ in range(25):
            db.add(_obs(outcome="NO-FILL", r=None))
            db.add(_obs(outcome="PENDING", r=None))
        db.commit()
        after = far_bucket_arithmetic(db)["cells"]["ALL"]
    finally:
        db.close()
    assert after["expectancy_r"] == before["expectancy_r"]
    assert after["resolved"] == before["resolved"]
    assert after["candidates"] == before["candidates"] + 50


def test_engine_and_symbol_cuts_use_the_same_methodology(client):
    from app.database import SessionLocal
    from app.services.evidence_integrity import far_bucket_cuts

    db = SessionLocal()
    try:
        _seed(db)
        cuts = far_bucket_cuts(db)
    finally:
        db.close()
    assert "fault" not in cuts
    engines = {c["key"] for c in cuts["by_engine"]}
    assert {"auto-v1", "scalp-v1"} <= engines
    sym = next(c for c in cuts["by_symbol"] if c["key"] == SYM)
    assert sym["contaminated"] + sym["clean"] == sym["resolved"]
    # every cell carries a sample label; thin cells are labelled not blank
    for c in cuts["by_engine"] + cuts["by_symbol"]:
        assert c["strength"] in ("SMALL SAMPLE", "DEVELOPING SAMPLE",
                                 "MEASURED SAMPLE")


def _candles(db, symbol=SYM, n=30):
    from datetime import timedelta as _td

    from app.models.trading import Candle

    now = utcnow()
    for i in range(n):
        db.add(Candle(symbol=symbol, tf="15m",
                      ts=now - _td(minutes=15 * (n + 1 - i)),
                      open=100, high=101, low=99, close=100))
    db.commit()


def test_desk_renders_glossary_arithmetic_and_cuts(client, user_client):
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        _seed(db)
        _candles(db)
    finally:
        db.close()
    page = user_client.get("/evidence").text   # v5.11: moved off /desk
    assert "under the microscope" in page
    assert "RESOLVED FILLED" in page               # glossary
    assert "two denominators" in page              # populations note
    assert "By engine" in page and "By symbol" in page
    assert "EVIDENCE ONLY" in page
    assert "a split sample is a smaller sample" in page


def test_ny_card_carries_refresh_identity_and_separation(client, user_client):
    from app.database import SessionLocal
    from app.services.mgmt import ny_state

    db = SessionLocal()
    try:
        _candles(db)
        ny = ny_state(db, SYM)
    finally:
        db.close()
    # identity fields exist in every branch (state, fault, closed market)
    assert "as_of" in ny and "last_closed_bar_ts" in ny
    # v5.11 — the session state is LIVE and stayed on the desk; only the
    # research moved. Both halves are asserted so neither can quietly go.
    page = user_client.get("/desk?view=full&view=full").text
    assert "CURRENT SESSION STATE" in page
    assert "as of" in page
    assert "View Evidence Lab" in page         # and the research is reachable
    # the position half is labelled as an event, never the session state
    src = open("app/templates/dash/desk.html").read()
    assert "NOT the session state" in src


def test_birth_provenance_separates_replayed_rows(client):
    """v4.69 — 5,954 observations appeared in 23 minutes of wall clock
    and the >3 ATR verdict flipped sign in the same window. A row
    written long after its bar re-judged that bar with today's code and
    today's context: a different experiment. It is named, never pooled
    silently."""
    from datetime import timedelta as _td
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.services.evidence_integrity import birth_provenance

    db = SessionLocal()
    try:
        db.query(LaneObservation).filter_by(lookback=83).delete()
        now = utcnow()

        def row(lag_min, r, i=[0]):
            i[0] += 15
            bar = now - _td(minutes=i[0] + lag_min)
            return LaneObservation(
                symbol="BIRTHS", engine="auto-v1", tf="15m", lookback=83,
                bar_ts=bar, created_at=bar + _td(minutes=lag_min),
                decision="BUY", bias="bullish", entry=100.0, sl=90.0,
                tp1=115.0, last_close=140.0, atr=10.0, entry_dist_atr=4.0,
                outcome="TP1" if r > 0 else "SL", outcome_r=r,
                evaluated_at=now)
        for _ in range(25):
            db.add(row(15, -1.0))            # live-born, losing
        for _ in range(25):
            db.add(row(60 * 36, 2.0))        # replayed 36h later, winning
        db.commit()
        out = birth_provenance(db)
    finally:
        db.close()
    by = {b["bucket"]: b for b in out["buckets"]}
    assert by["LIVE"]["resolved"] >= 25
    assert by["REPLAYED"]["resolved"] >= 25
    # the two populations disagree, and the page shows them apart
    assert by["LIVE"]["far_expectancy_r"] < 0
    assert by["REPLAYED"]["far_expectancy_r"] > 0
    assert "MIXED POPULATION" in out["verdict"]
    assert "two experiments" in out["note"]

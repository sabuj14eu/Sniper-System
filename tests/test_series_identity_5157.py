"""v5.157 — ONE NAME, ONE INSTRUMENT (series-identity-v1), and three faults the
US10Y desk paste of 2026-10-15 showed.

The laws under test:
- a bar under a yield-named symbol is classified by TWO witnesses (level and
  provenance): YIELD / NOTE_PRICE / CONFLICT / UNKNOWN — never guessed;
- the 1d EMA200 on US10Y excludes the T-note PRICE bars by name and, left
  with 15 yield bars, says NO_DATA (it had said `trend DOWN` from 83.233);
- reaction-v1's yield leg refuses note-price bars (state NOTE_PRICE, direction
  UNKNOWN, prices kept as evidence) and a stored row that read OK on such bars
  is superseded once, never edited;
- macro-reactions-v2 writes no US10Y row from note-price bars, counts the
  refusal apart, and excludes stored foreign rows at read time by name;
- alignment-v1 counts a directional structure only on LIVE bars (US10Y's 1h
  LH/LL was counted on bars 49 days old);
- an UNKNOWN point size is None, never 1.0 (the panel read "spread 35655.9 %
  of risk");
- a RETIRED instrument plans nothing: INSTRUMENT_RETIRED, no box arithmetic,
  no HTF reference from its range;
- the sweep flags a seam and a cross-timeframe level disagreement for ANY
  symbol, and nothing for a clean one.
"""
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.user import utcnow

UTC = timezone.utc
YSRC = "us-treasury-par-yield-v1"


def _add(db, symbol, tf, start, n, price_fn, source="", spread=None):
    from app.models.trading import Candle

    step = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440}[tf]
    rows = []
    for i in range(n):
        p = float(price_fn(i))
        rows.append(Candle(symbol=symbol, tf=tf, ts=start + timedelta(minutes=step * i), open=p,
                           high=p * 1.001, low=p * 0.999, close=p, volume=1.0, spread=spread, source=source))
    db.add_all(rows)
    db.commit()


def _clean(db, *symbols):
    from app.models.trading import Candle, EconomicEvent, EventReaction, MacroReaction

    for s in symbols:
        db.query(Candle).filter(Candle.symbol == s).delete()
        db.query(EventReaction).filter(EventReaction.asset == s).delete()
        db.query(MacroReaction).filter(MacroReaction.asset == s).delete()
    db.commit()


def _midnight(days_ago: int) -> datetime:
    d = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    return d - timedelta(days=days_ago)


# ── 1. the classifier ────────────────────────────────────────────────

def test_bar_kind_uses_two_witnesses_and_never_guesses():
    from app.services.series_identity import (CONFLICT, NOTE_PRICE, PRICE, UNKNOWN, YIELD, bar_kind,
                                              is_yield_symbol, note_for, split)

    assert bar_kind("US10Y", 108.537) == NOTE_PRICE          # the paste's 15m close
    assert bar_kind("US10Y", 5.19) == YIELD                  # the paste's 1d prior day
    assert bar_kind("US10Y", 4.20, YSRC) == YIELD
    assert bar_kind("US10Y", 30.0) == UNKNOWN                # between the two ranges: not inferred
    assert bar_kind("US10Y", 108.5, YSRC) == CONFLICT        # the poster's stamp on a note price
    assert bar_kind("US10Y", None) == UNKNOWN
    assert bar_kind("GOLD", 4330.0) == PRICE and bar_kind("DXY", 98.6) == PRICE
    assert is_yield_symbol("us10y") and is_yield_symbol("US02Y") and not is_yield_symbol("GOLD")

    class R:  # a bar-shaped thing
        def __init__(self, c, s=""):
            self.close, self.source = c, s

    sp = split("US10Y", [R(108.4), R(108.6), R(4.1, YSRC), R(4.2, YSRC)])
    assert sp["excluded_n"] == 2 and [r.close for r in sp["kept"]] == [4.1, 4.2]
    assert sp["kinds"] == {NOTE_PRICE: 2, YIELD: 2}
    assert "NOT it" in note_for("US10Y", sp["kinds"]) and "never converted" in note_for("US10Y", sp["kinds"])
    sp = split("GOLD", [R(4330.0), R(4331.0)])
    assert sp["excluded_n"] == 0 and len(sp["kept"]) == 2


# ── 2. the 1d EMA200 ─────────────────────────────────────────────────

def test_ema200_on_us10y_excludes_note_price_bars_and_says_no_data(client):
    from app.services.trend_context import ema200_context

    db = SessionLocal()
    _clean(db, "US10Y")
    try:
        # 260 closed daily T-note PRICE bars (~108), ending 50 days ago …
        _add(db, "US10Y", "1d", _midnight(310), 260, lambda i: 108.0 + (i % 7) * 0.1, source="mt5:52834417")
        # … then 15 closed daily par-YIELD bars (~5), ending yesterday
        _add(db, "US10Y", "1d", _midnight(16), 15, lambda i: 5.10 + i * 0.006, source=YSRC)
        ctx = ema200_context(db, "US10Y", "1d")
        assert ctx["state"] == "UNKNOWN" and ctx["label"] == "UNKNOWN" and ctx["label_state"] == "NO_DATA"
        assert ctx["ema200"] is None                      # nothing is computed over a blend
        assert ctx["bars"] == 15 and ctx["excluded_bars"] == 260
        assert "another instrument" in ctx["reason"] and "15/200" in ctx["reason"]
        assert "never converted" in ctx["identity_note"]
    finally:
        _clean(db, "US10Y")
        db.close()


def test_ema200_on_an_ordinary_symbol_is_untouched(client):
    from app.services.trend_context import ema200_context

    db = SessionLocal()
    _clean(db, "SIDPLAIN")
    try:
        _add(db, "SIDPLAIN", "1h", utcnow() - timedelta(hours=621), 620, lambda i: 100.0 * (1.001 ** i))
        ctx = ema200_context(db, "SIDPLAIN", "1h")
        assert ctx["excluded_bars"] == 0 and ctx["identity_note"] == ""
        assert ctx["state"] == "OK" and ctx["label"] == "UP"
    finally:
        _clean(db, "SIDPLAIN")
        db.close()


# ── 3. reaction-v1's yield leg ───────────────────────────────────────

def test_reaction_yield_leg_refuses_note_price_bars_and_supersedes_an_old_ok_row(client):
    from app.models.trading import EconomicEvent, EventReaction
    from app.services import reaction

    db = SessionLocal()
    asset = "RXIDGOLD"
    _clean(db, asset, "DXY", "US10Y")
    now = utcnow().replace(second=0, microsecond=0)
    when = now - timedelta(hours=3)
    try:
        # pre-event flat bars, then the move: asset UP, DXY DOWN, note PRICE DOWN (= yield UP)
        for sym, first, step in ((asset, 100.0, 0.08), ("DXY", 98.6, -0.03), ("US10Y", 108.8, -0.10)):
            _add(db, sym, "15m", when - timedelta(minutes=15 * 30), 30, lambda i, f=first: f)
            _add(db, sym, "15m", when, 8, lambda i, f=first, s=step: f + s * i)
        ev = EconomicEvent(title="SID CPI m/m", impact="high", currency="USD", affected_symbols=[asset],
                           event_time=when, actual="0.4", expected="0.3")
        db.add(ev)
        db.commit()
        reaction.INVERSE_TO_DXY.add(asset)
        reaction.INVERSE_TO_Y10.add(asset)
        row = reaction.measure_event(db, ev, asset, now=now)
        assert row is not None
        # v5.159 (Shyam's decision): the note PRICE fell, so the yield ROSE — the exact inverse, named
        assert row.y10_state == "CONVERTED" and row.y10_dir == "UP"
        assert row.y10_base is not None and row.y10_base > 100          # the prices stay as evidence
        assert "T-note PRICE" in row.y10_note and "exact inverse" in row.y10_note and "CONVERTED" in row.y10_note
        # asset UP with DXY DOWN agrees; asset UP with yield UP conflicts → MIXED, the dollar channel
        assert row.legs_used == "DXY+US10Y" and row.verdict == "MIXED" and row.channel == "DOLLAR"
        # the row an earlier release would have written: OK on the same bars, graded with the yield's sign
        old = EventReaction(event_id=ev.id, event_title=ev.title, event_impact="high", event_currency="USD",
                            event_time=when, surprise="HIGHER", asset=asset, tf_used="15m",
                            h1_min=15, h2_min=30, h3_min=60, asset_dir="UP",
                            dxy_state="OK", dxy_dir="DOWN", dxy_base=98.6, dxy_h2=98.54,
                            y10_state="OK", y10_dir="DOWN", y10_base=108.8, y10_h2=108.7,
                            channel="DOLLAR+RATE", verdict="AGREE", legs_used="DXY+US10Y",
                            ruleset=reaction.RULESET)
        db.add(old)
        db.commit()
        # v5.158 — before any re-measure the read model already refuses to grade it
        st = reaction.reaction_stats(db, asset)
        assert st["n_total"] == 1 and st["y10_invalid"] == 1 and st["n_graded"] == 0
        assert st["y10_coverage"] == 0 and "inverse sign" in st["y10_invalid_note"]
        written = reaction.record_reactions(db, lookback_days=1, now=now)
        assert written >= 1
        st = reaction.reaction_stats(db, asset)
        assert st["n_superseded"] == 1 and st["n_total"] == 1 and st["y10_invalid"] == 0
        assert st["y10_coverage"] == 1 and st["y10_converted"] == 1 and st["y10_note_price"] == 0
        # and never twice: the fresh row is NOTE_PRICE already
        assert reaction.record_reactions(db, lookback_days=1, now=now) == 0
        health = {f["symbol"]: f for f in reaction.macro_feed_health(db, now=now)}
        assert health["US10Y"]["kind"] == "NOTE_PRICE" and "not the yield" in health["US10Y"]["note"]
    finally:
        reaction.INVERSE_TO_DXY.discard(asset)
        reaction.INVERSE_TO_Y10.discard(asset)
        db.query(EconomicEvent).filter(EconomicEvent.title == "SID CPI m/m").delete()
        _clean(db, asset, "DXY", "US10Y")
        db.close()


# ── 4. macro-reactions-v2 ────────────────────────────────────────────

def test_macro_reactions_write_nothing_under_us10y_from_note_price_bars_and_exclude_stored_ones(client):
    from app.models.trading import EconomicEvent, MacroReaction
    from app.services import macro_reactions as mr

    db = SessionLocal()
    t0 = datetime(2026, 2, 11, 13, 30, tzinfo=UTC)               # far from other tests' releases
    title = "SID Core CPI m/m"
    _clean(db, "US10Y")
    db.query(EconomicEvent).filter(EconomicEvent.title == title).delete()
    db.commit()
    try:
        _add(db, "US10Y", "15m", t0 - timedelta(hours=6), 44, lambda i: 108.5 - 0.004 * i, source="mt5:52834417")
        ev = EconomicEvent(title=title, impact="high", currency="USD", affected_symbols=["GOLD"],
                           expected="0.3", previous="0.2", actual="0.4", event_time=t0)
        db.add(ev)
        db.commit()
        later = t0 + timedelta(days=1)
        assert mr.measure(db, ev, "US10Y", None, now=later) is None
        rep = mr.record_all(db, now=later, lookback_days=2, assets=("US10Y",))
        assert rep["wrong_instrument"] >= 1 and rep["by_asset"].get("US10Y", 0) == 0
        # a row an earlier release stored under the name, from those bars
        db.add(MacroReaction(ruleset=mr.RULE, event_id=ev.id, event_title=title, family="CORE_CPI",
                             impact="high", release_at=t0, asset="US10Y", tf_used="15m", base_at=t0,
                             base_price=108.4, ret_60=-0.05, ret_240=-0.1, surprise_sign="HIGHER",
                             surprise=0.1, validated=True, coverage="FULL", overlap_n=0))
        db.commit()
        a = mr.analysis(db, "US10Y", now=later)
        assert a["wrong_instrument"] == 1 and a["n_rows"] == 0 and "never converted" in a["wrong_instrument_note"]
        # the confirmation leg skips it by name instead of grading the inverse sign
        rows = db.query(MacroReaction).filter(MacroReaction.ruleset == mr.RULE).all()
        gold_like = [r for r in rows if r.event_id == ev.id]       # stands in for the asset's rows
        conf = mr._confirmation(gold_like, rows, exp_usd=+1)
        # v5.159: the sign of a note-price move is inverted and counted (ret_60 −0.05 → yield up → agrees with +USD)
        assert conf["US10Y"] == {"n": 1, "agree": 1, "pct": 100, "wrong_instrument": 0, "converted": 1}
        cov = {(c["family"], c["asset"]): c for c in mr.coverage_report(db)["cells"]}
        assert cov[("CORE_CPI", "US10Y")]["wrong_instrument"] == 1
    finally:
        ids = [e.id for e in db.query(EconomicEvent).filter(EconomicEvent.title == title).all()]
        if ids:
            db.query(MacroReaction).filter(MacroReaction.event_id.in_(ids)).delete(synchronize_session=False)
        db.query(EconomicEvent).filter(EconomicEvent.title == title).delete()
        _clean(db, "US10Y")
        db.close()


# ── 5. alignment counts structure only on LIVE bars ─────────────────

def test_alignment_counts_a_structure_only_when_its_bars_are_live(client):
    from app.services.alignment import evidence_alignment

    db = SessionLocal()
    now = utcnow()
    try:
        def struct(fp_struct):
            a = evidence_alignment(db, "SIDALGN", now, lane="intraday", fp={"structure": {"1h": fp_struct}})
            return next(s for s in a["sources"] if s["name"] == "structure 1h")

        stale = struct({"state": "LH/LL", "freshness": "STALE", "age_min": 70762})
        assert stale["direction"] == "BEARISH" and stale["counted"] is False
        assert "Freshness Law" in stale["why_not"] and "1179h" in stale["why_not"]
        live = struct({"state": "LH/LL", "freshness": "LIVE", "age_min": 12})
        assert live["counted"] is True and live["why_not"] == ""
        silent = struct({"state": "HH/HL"})
        assert silent["counted"] is False and "never inferred from silence" in silent["why_not"]
        mixed = struct({"state": "MIXED", "freshness": "LIVE"})
        assert mixed["counted"] is False and "points nowhere" in mixed["why_not"]
    finally:
        db.close()


def test_the_fact_pack_states_each_structure_reads_freshness(client):
    """The freshness alignment reads is the lane's own word, carried on the
    fact pack — the same `freshness` tf_candidate has always returned."""
    from app.services.market_facts import fact_pack

    db = SessionLocal()
    _clean(db, "SIDFP")
    try:
        # 80 closed 1h bars ending 3 days ago: structure measurable, bars STALE
        _add(db, "SIDFP", "1h", utcnow() - timedelta(days=3, hours=81), 80, lambda i: 100.0 - 0.1 * i)
        fp = fact_pack(db, "SIDFP", now=utcnow())
        one_h = (fp.get("structure") or {}).get("1h") or {}
        assert one_h.get("freshness") == "STALE" and one_h.get("age_min", 0) > 60 * 24
        assert "freshness" in (fp.get("structure") or {}).get("15m", {})
    finally:
        _clean(db, "SIDFP")
        db.close()


# ── 6. an UNKNOWN point size is None ─────────────────────────────────

def test_spread_cost_is_unknown_without_a_point_size(client):
    from app.services.macro_reactions import point_size
    from app.services.setup_grade import spread_r_for

    db = SessionLocal()
    _clean(db, "SIDNOPOINT")
    try:
        _add(db, "SIDNOPOINT", "15m", utcnow() - timedelta(hours=10), 20, lambda i: 108.5, spread=72.0)
        p, note = point_size(db, "SIDNOPOINT")
        assert p is None and "UNKNOWN point size" in note
        sp, why = spread_r_for(db, "SIDNOPOINT", 0.202)
        assert sp is None and "UNKNOWN" in why and "72.0 pts" in why     # never 356.6 (35655.9 %)
        assert point_size(db, "GOLD")[0] == 0.01                            # the table still answers
    finally:
        _clean(db, "SIDNOPOINT")
        db.close()


# ── 7. a retired instrument plans nothing ────────────────────────────

def test_a_retired_instrument_plans_nothing_and_lends_no_reference(client):
    from app.services.desk import tf_candidate
    from app.services.legend import LANE_REASONS
    from app.services.structural_panel import htf_levels

    db = SessionLocal()
    _clean(db, "US10Y")
    try:
        # fresh-looking note-price bars under the retired name (the box's last 80 hours, replayed)
        _add(db, "US10Y", "1h", utcnow() - timedelta(hours=81), 80, lambda i: 108.5 + (i % 5) * 0.02 - 0.3 * (i > 40),
             source="mt5:52834417")
        c = tf_candidate(db, "US10Y", "1h", 24, "session-v1")
        assert c["decision"] == "WAIT" and c["reasons"][0] == "INSTRUMENT_RETIRED"
        assert c["retired"]["since"].startswith("2026-08-27") and "NO SUCCESSOR" in c["retired"]["why"]
        assert "entry" not in c
        assert "INSTRUMENT_RETIRED" in LANE_REASONS
        # the HTF card takes no range from a retired lane, and no prior-day bar of another instrument
        _add(db, "US10Y", "1d", _midnight(2), 1, lambda i: 5.19, source=YSRC)
        htf = htf_levels(db, "US10Y", close=108.537, atr15=0.0335)
        assert "1h" not in htf["ranges"] and "1d" not in htf["ranges"]
        htf_yield = htf_levels(db, "US10Y", close=5.2, atr15=0.02)
        assert "1d" in htf_yield["ranges"]                                   # same instrument: shown
    finally:
        _clean(db, "US10Y")
        db.close()


def test_an_ordinary_symbol_is_not_retired(client):
    from app.services.desk import tf_candidate

    db = SessionLocal()
    _clean(db, "SIDLIVE")
    try:
        _add(db, "SIDLIVE", "1h", utcnow() - timedelta(hours=81), 80, lambda i: 100.0 + 0.1 * i)
        c = tf_candidate(db, "SIDLIVE", "1h", 24, "session-v1")
        assert c.get("retired") is None and "INSTRUMENT_RETIRED" not in (c.get("reasons") or [])
    finally:
        _clean(db, "SIDLIVE")
        db.close()


# ── 8. the sweep, for every symbol ───────────────────────────────────

def test_sweep_flags_a_seam_and_a_timeframe_disagreement_and_clears_a_clean_series(client):
    from app.services.series_identity import identity, sweep

    db = SessionLocal()
    _clean(db, "SIDSEAM", "SIDCLEAN", "US10Y")
    try:
        _add(db, "SIDSEAM", "15m", utcnow() - timedelta(hours=10), 20, lambda i: 100.0)
        _add(db, "SIDSEAM", "1d", _midnight(12), 8, lambda i: 100.0)
        _add(db, "SIDSEAM", "1d", _midnight(4), 3, lambda i: 5.0)             # the seam, and the disagreement
        _add(db, "SIDCLEAN", "15m", utcnow() - timedelta(hours=10), 20, lambda i: 100.0 + 0.01 * i)
        _add(db, "SIDCLEAN", "1d", _midnight(12), 10, lambda i: 100.0 + 0.1 * i)
        _add(db, "US10Y", "15m", utcnow() - timedelta(days=49, hours=10), 20, lambda i: 108.5, source="mt5:52834417")
        _add(db, "US10Y", "1d", _midnight(4), 3, lambda i: 5.19, source=YSRC)
        by = {s["symbol"]: s for s in sweep(db, ["SIDSEAM", "SIDCLEAN", "US10Y"])}
        assert "SEAM" in by["SIDSEAM"]["flags"] and "TF_DISAGREE" in by["SIDSEAM"]["flags"]
        day = next(t for t in by["SIDSEAM"]["tfs"] if t["tf"] == "1d")
        assert day["seam"]["max_jump_pct"] == 95.0 and "100 → " in day["seam"]["at"]
        assert day["seam"]["kind"] == "SEAM" and day["seam"]["gap_bars"] == 1.0       # adjacent days
        assert by["SIDCLEAN"]["flags"] == [] and by["SIDCLEAN"]["verdict"] == "ONE INSTRUMENT"
        assert by["US10Y"]["yield_name"] and "TF_DISAGREE" in by["US10Y"]["flags"]
        assert identity(db, "US10Y", "15m")["verdict"] == "ONE INSTRUMENT"     # one kind per tf …
        assert identity(db, "US10Y", "15m")["kinds"] == {"NOTE_PRICE": 20}      # … and it is not the yield
    finally:
        _clean(db, "SIDSEAM", "SIDCLEAN", "US10Y")
        db.close()


def test_a_jump_across_a_hole_is_a_gap_not_a_seam(client):
    """v5.158 — the first box run flagged BTC 2013-11-14→17, ETH 2017-03-09→12 and
    OIL 2020-04-19→20: real history on both sides of a hole in the backfill. A
    jump between bars more than one timeframe apart is GAP, noted and not a
    CHECK; only an ADJACENT-bar jump is a SEAM."""
    from app.services.series_identity import sweep

    db = SessionLocal()
    _clean(db, "SIDGAP")
    try:
        _add(db, "SIDGAP", "1d", _midnight(40), 8, lambda i: 394.0)      # … then a three-day hole …
        _add(db, "SIDGAP", "1d", _midnight(29), 10, lambda i: 614.0)     # … and history continues
        _add(db, "SIDGAP", "15m", utcnow() - timedelta(hours=10), 20, lambda i: 614.0)
        s = next(x for x in sweep(db, ["SIDGAP"]))
        day = next(t for t in s["tfs"] if t["tf"] == "1d")
        assert day["seam"]["max_jump_pct"] == 55.84 and day["seam"]["kind"] == "GAP" and day["seam"]["gap_bars"] == 4.0
        assert day["flags"] == ["GAP"] and s["flags"] == ["GAP"]
        assert s["verdict"] == "ONE INSTRUMENT · GAP"                    # noted, never a CHECK
    finally:
        _clean(db, "SIDGAP")
        db.close()


def test_the_sweep_script_runs_and_prints_the_verdict(client, capsys):
    import scripts.series_identity as script

    db = SessionLocal()
    _clean(db, "SIDSCRIPT")
    try:
        _add(db, "SIDSCRIPT", "15m", utcnow() - timedelta(hours=10), 20, lambda i: 100.0)
        assert script.main(["--symbol=SIDSCRIPT"]) == 0
        out = capsys.readouterr().out
        assert "SIDSCRIPT" in out and "ONE INSTRUMENT" in out and "point size" in out
    finally:
        _clean(db, "SIDSCRIPT")
        db.close()

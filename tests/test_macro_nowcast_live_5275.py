"""v5.275 — MACRO NOWCAST, LIVE: our number is written BEFORE the release and judged after it.

Shyam's word, 10 Dec 2026: "build honest this number showing in system then i can see. It should not need
100% correct." The frozen family of 5.195 (same config hash) now makes a live call per release; the page
shows it beside the market's forecast, with the 6 Nov test's verdict on the same rule next to it.
"""
from __future__ import annotations

import ast
import pathlib
from datetime import date, datetime, timedelta, timezone

from tests.test_macro_nowcast_5195 import _month, _seed_prints, _wipe

ROOT = pathlib.Path(__file__).resolve().parents[1]
UTC = timezone.utc
LABEL = "Non-Farm Payrolls"
P = date(2020, 1, 1)                                   # the period after the 120 seeded months
RELEASE = datetime(2020, 2, 7, 13, 30, tzinfo=UTC)     # 7 days after the period's end
NOW = datetime(2020, 2, 5, 12, 0, tzinfo=UTC)
TITLE = "Non-Farm Employment Change"


def _event(db, at=RELEASE, expected="12K", previous="-8K", title=TITLE):
    from app.models.trading import EconomicEvent

    e = EconomicEvent(title=title, impact="high", currency="USD", expected=expected, previous=previous, event_time=at)
    db.add(e)
    db.commit()
    return e


def _clean(db):
    from app.models.trading import EconomicEvent

    _wipe(db)
    db.query(EconomicEvent).filter(EconomicEvent.event_time < datetime(2021, 1, 1, tzinfo=UTC),
                                   EconomicEvent.event_time > datetime(2019, 6, 1, tzinfo=UTC)).delete(synchronize_session=False)
    db.commit()


def _db():
    from app.database import SessionLocal

    return SessionLocal()


def _live(db, variant=None):
    from app.models.trading import MacroNowcast

    q = db.query(MacroNowcast).filter(MacroNowcast.kind == "live", MacroNowcast.indicator == LABEL)
    if variant:
        q = q.filter(MacroNowcast.variant == variant)
    return q.order_by(MacroNowcast.variant).all()


def test_a_call_is_made_before_the_release_from_what_was_known_then_and_is_never_remade(client):
    from app.services.macro_nowcast import CONFIG_HASH, store_first_prints
    from app.services.macro_nowcast_live import make_calls

    db = _db()
    try:
        _clean(db)
        _seed_prints(db)
        _event(db)
        out = make_calls(db, NOW)
        made = {r.variant: r for r in _live(db)}
        # the persistence rule has its two inputs; the leading rule waits for January's ADP and says so
        assert set(made) == {"persist", "claims"}, out
        waiting = [c for c in out["cells"] if c["indicator"] == LABEL and c["variant"] == "leading"][0]
        assert waiting["state"] == "WAITING FOR AN INPUT" and "ADPMNUSNERSA" in waiting["why"]
        r = made["persist"]
        assert r.for_period == P and r.config_hash == CONFIG_HASH and r.value is not None and r.actual is None
        assert r.release_at == RELEASE.date() and r.made_as_of == NOW.date() and r.n_fit >= 36
        assert r.consensus == 12.0 and r.baselines["persistence"] is not None and r.baselines["trailing12"] is not None
        first = r.value
        # ADP for January prints two days before the release: the leading call is made then, once
        store_first_prints(db, "ADPMNUSNERSA", [(P, 50123.0, date(2020, 2, 5))], source="TEST")
        make_calls(db, datetime(2020, 2, 6, 9, 0, tzinfo=UTC))
        made = {r.variant: r for r in _live(db)}
        assert set(made) == {"persist", "claims", "leading"}
        assert "ADPMNUSNERSA:diff:L0" in made["leading"].inputs
        # never re-made: a later run changes nothing that was written
        again = make_calls(db, datetime(2020, 2, 6, 15, 0, tzinfo=UTC))
        assert _live(db, "persist")[0].value == first and len(_live(db)) == 3
        assert all(c["state"] == "CALL MADE" for c in again["cells"] if c["indicator"] == LABEL)
    finally:
        _clean(db)
        db.close()


def test_no_call_is_written_late_stale_or_without_a_calendar_row_and_each_says_why(client):
    from app.services.macro_nowcast_live import make_calls

    db = _db()
    try:
        _clean(db)
        _seed_prints(db)
        # 1. no calendar row for the release
        out = make_calls(db, NOW)
        cell = [c for c in out["cells"] if c["indicator"] == LABEL and c["variant"] == "persist"][0]
        assert cell["state"] == "NOT IN THE CALENDAR" and not _live(db)
        # 2. the release is two hours away: too late to be a forecast
        _event(db)
        out = make_calls(db, RELEASE - timedelta(hours=2))
        cell = [c for c in out["cells"] if c["indicator"] == LABEL and c["variant"] == "persist"][0]
        assert cell["state"] == "TOO LATE" and "12 h" in cell["why"] and not _live(db)
        # 3. the calendar's next release is a month further on than the period after the newest stored print:
        #    a release is missing from the store, so the "next" period would be a number already published
        _clean(db)
        _seed_prints(db)
        _event(db, at=datetime(2020, 3, 6, 13, 30, tzinfo=UTC))
        out = make_calls(db, datetime(2020, 3, 2, 12, 0, tzinfo=UTC))
        cell = [c for c in out["cells"] if c["indicator"] == LABEL and c["variant"] == "persist"][0]
        assert cell["state"] == "FIRST PRINTS ARE STALE" and "2019-12" in cell["why"] and not _live(db)
    finally:
        _clean(db)
        db.close()


def test_the_print_scores_the_call_once_against_the_market_and_against_same_as_last(client):
    from app.services.macro_nowcast import store_first_prints, prints_of
    from app.services.macro_nowcast_live import make_calls, record_of, score_due

    db = _db()
    try:
        _clean(db)
        _seed_prints(db)
        _event(db)
        make_calls(db, NOW)
        assert score_due(db, NOW) == 0                      # nothing has printed
        last = prints_of(db, "PAYEMS")[-1].value
        store_first_prints(db, "PAYEMS", [(P, last + 20.0, date(2020, 2, 7))], source="TEST")
        assert score_due(db, datetime(2020, 2, 8, tzinfo=UTC)) == 2
        r = _live(db, "persist")[0]
        assert abs(r.actual - 20.0) < 1e-6 and abs(r.error - (r.value - r.actual)) < 1e-9 and r.scored_at is not None
        assert score_due(db, datetime(2020, 2, 9, tzinfo=UTC)) == 0    # filled once
        rec = record_of(db, LABEL, "persist")
        assert rec["n"] == 1 and rec["label"].startswith("UNPROVEN") and rec["with_consensus"] == 1
        assert abs(rec["mae_consensus"] - 8.0) < 1e-6                  # the market said 12, it printed 20
        assert rec["closer_than_consensus"] in (0, 1)
        # after the print, with no open call, the page row shows the rule that HAS a judged call
        from app.services.macro_nowcast_live import panel

        row = [x for x in panel(db, datetime(2020, 2, 8, tzinfo=UTC))["rows"] if x["label"] == LABEL][0]
        assert row["variant"] == "persist" and row["record"]["n"] == 1 and len(row["history"]) == 1
        assert row["history"][0]["actual"] == "20K" and row["history"][0]["closer"] in ("ours", "the market", "level")
        assert row["records"] == {"leading": 0, "claims": 1, "persist": 1}
        # the side against the market is not taken without a surprise history of its own
        assert r.side == "UNKNOWN" and "surprise" in r.note
    finally:
        _clean(db)
        db.close()


def test_the_panel_says_the_number_in_the_calendars_unit_with_the_tests_verdict_beside_it(client):
    from app.services.macro_nowcast import FAMILY
    from app.services.macro_nowcast_live import display, make_calls, panel

    assert display("Housing Starts", 1402.4, ["1.31M", "1.36M"]) == "1.40M"
    assert display("Initial Jobless Claims", 221500.0, ["220K"]) == "222K"
    assert display("CPI", 0.2963, ["0.3%"]) == "0.3%"
    assert display("CPI", 0.2963, []) == "0.30% (precision not from the calendar)"
    db = _db()
    try:
        _clean(db)
        _seed_prints(db)
        _event(db)
        make_calls(db, NOW)
        p = panel(db, NOW)
        assert [r["label"] for r in p["rows"]] == list(FAMILY)
        row = [r for r in p["rows"] if r["label"] == LABEL][0]
        assert row["state"] == "CALL MADE" and row["variant"] == "persist"          # leading still waits
        assert row["ours"].endswith("K") and row["market"] == "12K" and row["same_as_last"].endswith("K")
        assert "waiting" in row["variant_note"] and "ADPMNUSNERSA" in row["variant_note"]
        assert row["record"]["n"] == 0 and row["record"]["label"].startswith("UNPROVEN")
        assert "not in this database" in row["test_verdict"] or "NO ROBUST EDGE" in row["test_verdict"] \
            or "UNPROVEN" in row["test_verdict"] or "CANDIDATE" in row["test_verdict"]
        assert "UNPROVEN" in p["authority"] and "not a signal" in p["authority"]
        # one word must not carry two facts: a CHANGE here is first print to first print, not the headline
        assert "REVISED" in row["definition"] and row["same_measure"] is False
        unrate = [r for r in p["rows"] if r["label"] == "Unemployment Rate"][0]
        assert unrate["definition"] == "the figure as first published" and unrate["same_measure"] is True
        # rows with no stored first prints say so; nothing is invented for them
        other = [r for r in p["rows"] if r["label"] == "Housing Starts"][0]
        assert other["ours"] is None and other["state"] != "CALL MADE" and other["why"]
    finally:
        _clean(db)
        db.close()


def test_the_macro_page_shows_the_section_and_a_fault_is_said_not_hidden(client, user_client, monkeypatch):
    db = _db()
    try:
        _clean(db)
        _seed_prints(db)
        _event(db)
        from app.services.macro_nowcast_live import make_calls

        make_calls(db, NOW)
    finally:
        db.close()
    try:
        page = user_client.get("/macro").text
        assert 'id="nowcast"' in page and "Our number before the release" in page
        assert "Non-Farm Payrolls" in page and "UNPROVEN" in page
        import app.services.macro_nowcast_live as live

        monkeypatch.setattr(live, "panel", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
        page = user_client.get("/macro").text
        assert "our-number section unavailable" in page and "Macro scorecard" in page
    finally:
        db = _db()
        _clean(db)
        db.close()


def test_without_the_key_the_refresh_is_not_runnable_and_says_so(client, monkeypatch):
    from app.config import get_settings
    from app.services.macro_nowcast_live import refresh_first_prints

    monkeypatch.setattr(get_settings(), "fred_api_key", "", raising=False)
    db = _db()
    try:
        out = refresh_first_prints(db)
        assert out["state"].startswith("NOT RUNNABLE") and out["series"] == []
    finally:
        db.close()


def test_the_live_nowcast_reaches_no_executor_and_the_engines_do_not_read_it():
    forbidden = ("executor", "dispatch", "mt5", "order", "bridge", "broker")
    f = ROOT / "app/services/macro_nowcast_live.py"
    for node in ast.walk(ast.parse(f.read_text())):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ""] if isinstance(node, ast.ImportFrom) else []
        for n in names:
            assert not any(x in n.lower() for x in forbidden), f"{f.name} imports {n}"
    for name in ("macro_engine.py", "macro_scorecard.py", "desk.py", "evidence_board.py", "market_intel.py"):
        text = (ROOT / "app/services" / name).read_text()
        assert "macro_nowcast_live" not in text, f"{name} reads the live nowcast"
    # the frozen engine of 5.195 is used, not edited: same family, same hash
    from app.services.macro_nowcast import CONFIG_HASH

    assert CONFIG_HASH == "ca36271cefe6c159"


def test_the_sweeper_job_is_off_under_pytest_and_respects_its_interval(monkeypatch):
    from app.config import get_settings
    import app.services.macro_nowcast_live as live

    assert live.maybe_run(run=False) == "disabled"            # conftest turns it off
    monkeypatch.setattr(get_settings(), "nowcast_live_in_app", True, raising=False)
    live._state.update(last_started=None, running=False)
    t0 = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
    assert live.maybe_run(t0, run=False) == "started"
    assert live.maybe_run(t0 + timedelta(hours=1), run=False) == "skipped"
    assert live.maybe_run(t0 + timedelta(hours=7), run=False) == "started"
    live._state.update(last_started=None, running=False)


def test_month_helper_matches_the_seed():
    assert _month(120) == P


# ── v5.276 — the PREVIEW: a row with no written call still shows what the rule gives now ──────────────
def test_a_row_with_no_calendar_release_shows_a_preview_and_writes_nothing(client):
    from app.services.macro_nowcast_live import PREVIEW, panel

    db = _db()
    try:
        _clean(db)
        _seed_prints(db)                                    # no calendar row at all
        for _ in range(2):                                  # reading twice writes nothing
            row = [r for r in panel(db, NOW)["rows"] if r["label"] == LABEL][0]
        assert row["state"] == PREVIEW and row["preview"] is True and not _live(db)
        assert "K" in row["ours"] and "precision not from the calendar" in row["ours"]
        assert row["market"] is None and row["same_as_last"] and row["average_12"] and row["period"] == "Jan 2020"
        assert row["variant"] == "persist" and "ADPMNUSNERSA" in row["variant_note"]     # leading still waits
        assert "not written" in row["why"] and "not judged" in row["why"] and "calendar" in row["why"]
        # an older calendar row of the same indicator lends the preview its precision
        _event(db, at=datetime(2020, 1, 10, 13, 30, tzinfo=UTC), expected="15K", previous="-3K")
        row = [r for r in panel(db, NOW)["rows"] if r["label"] == LABEL][0]
        assert row["state"] == PREVIEW and row["ours"].endswith("K") and "precision" not in row["ours"]
    finally:
        _clean(db)
        db.close()


def test_no_preview_of_a_number_that_has_already_printed_or_is_overdue(client):
    from app.services.macro_nowcast_live import PREVIEW, panel

    db = _db()
    try:
        _clean(db)
        _seed_prints(db)
        # 1. the calendar shows the release of this period has PASSED and its first print is not stored yet
        _event(db)                                           # 7 Feb 13:30, the release of Jan 2020
        row = [r for r in panel(db, RELEASE + timedelta(hours=3))["rows"] if r["label"] == LABEL][0]
        assert row["state"] == "RELEASED — WAITING FOR ITS FIRST PRINT" and row["ours"] is None and not row["preview"]
        assert "07 Feb" in row["why"]
        # 2. no calendar row at all, and the release of this period is long overdue: the store is stale
        _clean(db)
        _seed_prints(db)
        row = [r for r in panel(db, datetime(2020, 4, 1, tzinfo=UTC))["rows"] if r["label"] == LABEL][0]
        assert row["state"] != PREVIEW and row["ours"] is None and "overdue" in row["why"]
    finally:
        _clean(db)
        db.close()


def test_a_written_call_replaces_the_preview_and_the_page_names_the_preview(client, user_client):
    from app.services.macro_nowcast_live import PREVIEW, make_calls, panel

    db = _db()
    try:
        _clean(db)
        _seed_prints(db)
        assert [r for r in panel(db, NOW)["rows"] if r["label"] == LABEL][0]["state"] == PREVIEW
        _event(db)
        make_calls(db, NOW)
        row = [r for r in panel(db, NOW)["rows"] if r["label"] == LABEL][0]
        assert row["state"] == "CALL MADE" and row["preview"] is False and row["market"] == "12K"
    finally:
        _clean(db)
        db.close()
    db = _db()
    try:
        # the real page, at the real clock: rows whose period is long overdue show no number; the words are there
        page = user_client.get("/macro").text
        assert "preview" in page.lower() and 'id="nowcast"' in page
    finally:
        db.close()

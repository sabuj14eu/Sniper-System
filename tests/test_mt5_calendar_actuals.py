"""MT5 calendar ACTUALS: MQL5 service -> CSV -> mt5_calendar_push.py -> POST /api/v1/calendar/mt5-actuals ->
stored beside the feed -> NEW keys on GET /api/v1/news/calendar.

Pinned here:
- ABSENT IS NOT ZERO: an empty cell is None all the way; "0" is a real zero and stays "0";
- A CLOCK NEEDS TWO WITNESSES: the row's own TimeGMT-TimeTradeServer offset is checked against the platform's broker
  calendar at the write instant; they disagree -> the row is stored with NO UTC time and is never shown or matched;
  an event on the other side of a clock change is converted by the calendar, not by the write-time scalar;
- the receiver says what it STORED (stored / unchanged / rejected / unverified clock);
- APPEND-ONLY: a changed value is a new row, the old one stays; an identical re-push stores nothing;
- matching is conservative: m/m is not y/y, another currency is not a match, two candidates is no match;
- the feed's own `actual` is never touched; news_state / news_lens never read this table.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.database import SessionLocal
from app.models.trading import EconomicEvent
from app.services import mt5_calendar as mc

U = timezone.utc
ROUTE = "/api/v1/calendar/mt5-actuals"
FEED = "/api/v1/news/calendar?hours_back=48&hours_ahead=96"
TAG = "T-MT5CAL "


def ep(*a) -> int:
    return int(datetime(*a, tzinfo=U).timestamp())


# ── parsing: absent is not zero ───────────────────────────────────────

def _raw(**over):
    r = {"value_id": "9001", "event_id": "5001", "time_server": str(ep(2026, 7, 15, 15, 30)),
         "written_server": str(ep(2026, 7, 15, 13, 0)), "written_gmt": str(ep(2026, 7, 15, 10, 0)),
         "gmt_offset_s": "-10800", "country": "US", "currency": "USD", "event": "CPI m/m",
         "importance": "HIGH", "unit": "PERCENT", "multiplier": "", "actual": "", "forecast": "0.3",
         "previous": "0.2", "revised_previous": ""}
    r.update(over)
    return r


def test_an_empty_cell_is_none_and_a_zero_is_a_zero():
    row, why = mc.parse_row(_raw(actual="0", forecast="", revised_previous=""))
    assert why is None
    assert row["actual"] == "0" and row["forecast"] is None and row["revised_previous"] is None
    assert row["previous"] == "0.2" and row["impact"] == "high" and row["value_id"] == "9001"


@pytest.mark.parametrize("over", [{"actual": "nan"}, {"forecast": "inf"}, {"previous": "abc"}, {"value_id": ""},
                                  {"time_server": "x"}, {"time_server": "5"}, {"gmt_offset_s": "999999"},
                                  {"written_gmt": ""}, {"currency": ""}, {"event": ""}])
def test_a_bad_row_is_refused_with_a_reason_never_repaired(over):
    row, why = mc.parse_row(_raw(**over))
    assert row is None and why


# ── the clock: two witnesses ───────────────────────────────────────────

def test_write_time_offset_agreeing_with_the_calendar_is_converted_and_marked_AGREE():
    utc, status, _ = mc.clock_for(ep(2026, 7, 15, 15, 30), -10800, ep(2026, 7, 15, 10, 0))
    assert status == "AGREE" and utc == datetime(2026, 7, 15, 12, 30, tzinfo=U)


def test_an_event_after_a_clock_change_is_converted_by_the_calendar_not_by_the_write_time_scalar():
    # written 30 Oct 2026 (server UTC+3); event 3 Nov 13:30 UTC when the server is UTC+2 -> wall 15:30.
    utc, status, note = mc.clock_for(ep(2026, 11, 3, 15, 30), -10800, ep(2026, 10, 30, 10, 0))
    assert utc == datetime(2026, 11, 3, 13, 30, tzinfo=U)            # a scalar -3h would say 12:30
    assert status == "CONVERTED_BY_CALENDAR" and "clock change" in note


def test_witnesses_that_disagree_give_no_utc_time_at_all():
    utc, status, note = mc.clock_for(ep(2026, 7, 15, 15, 30), -7200, ep(2026, 7, 15, 10, 0))
    assert utc is None and status == "UNVERIFIED" and "disagree" in note


def test_an_event_inside_the_clock_change_hour_is_undecided_not_guessed():
    # 1 Nov 2026 server wall 08:30 -> New York 01:30 on the change night: the stamp itself is the question.
    utc, status, _ = mc.clock_for(ep(2026, 11, 1, 8, 30), -10800, ep(2026, 10, 30, 10, 0))
    assert utc is None and status == "UNVERIFIED"


# ── matching: conservative ─────────────────────────────────────────────

def _mrow(title="CPI m/m", cur="USD", at=datetime(2026, 7, 15, 12, 30, tzinfo=U), vid="1"):
    return {"value_id": vid, "title": title, "currency": cur, "time_utc": at}


def _ev(title, cur="USD", at=datetime(2026, 7, 15, 12, 30, tzinfo=U), i=1):
    return types_ns(id=i, title=title, currency=cur, event_time=at)


def types_ns(**kw):
    import types
    return types.SimpleNamespace(**kw)


def test_same_name_same_currency_same_minute_matches():
    assert mc.match_event(_mrow("CPI m/m"), [_ev("CPI m/m")]).id == 1


def test_month_on_month_is_never_glued_to_year_on_year():
    assert mc.match_event(_mrow("CPI m/m"), [_ev("CPI y/y")]) is None
    assert mc.match_event(_mrow("Core CPI MoM"), [_ev("CPI m/m")]) is None       # core is a different event


def test_another_currency_or_a_far_time_is_no_match():
    assert mc.match_event(_mrow(), [_ev("CPI m/m", cur="EUR")]) is None
    assert mc.match_event(_mrow(), [_ev("CPI m/m", at=datetime(2026, 7, 15, 13, 30, tzinfo=U))]) is None


def test_two_equally_good_candidates_is_no_match():
    assert mc.match_event(_mrow(), [_ev("CPI m/m", i=1), _ev("CPI m/m", i=2)]) is None


def test_a_different_name_is_not_guessed_even_at_the_same_instant():
    assert mc.match_event(_mrow("Nonfarm Payrolls"), [_ev("Non-Farm Employment Change")]) is None


# ── receiver + feed overlay ────────────────────────────────────────────

@pytest.fixture(scope="module")
def keys(user_client):
    def key(label, perm):
        r = user_client.post("/api-access/keys/new", data={"label": label, "permissions": perm}, follow_redirects=False)
        return {"Authorization": "Bearer " + r.text.split("data-new-key>")[1].split("<")[0]}
    yield {"write": key("mt5cal-w", "write"), "read": key("mt5cal-r", "read")}
    from app.models.platform import ApiKey
    db = SessionLocal()
    db.query(ApiKey).filter(ApiKey.label.like("mt5cal-%")).delete(synchronize_session=False)
    db.commit(); db.close()


def _clean():
    from app.models.platform import Mt5CalendarValue, WebhookLog
    db = SessionLocal()
    db.query(Mt5CalendarValue).delete()
    db.query(WebhookLog).filter(WebhookLog.endpoint == mc.ENDPOINT).delete()
    db.query(EconomicEvent).filter(EconomicEvent.title.like(TAG + "%")).delete(synchronize_session=False)
    db.commit(); db.close()


@pytest.fixture()
def clean():
    _clean(); yield; _clean()


def _live(minutes_ahead=-60, **over):
    """A CSV row written 'now' by a box whose offset agrees with the platform's broker calendar."""
    from app.services import broker_clock as bc
    now = datetime.now(U).replace(microsecond=0)
    at = now + timedelta(minutes=minutes_ahead)
    off = bc.offset_s(now)
    r = _raw(time_server=str(int(at.timestamp()) + bc.offset_s(at)), written_gmt=str(int(now.timestamp())),
             written_server=str(int(now.timestamp()) + off), gmt_offset_s=str(-off), event=TAG + "CPI m/m")
    r.update(over)
    return r, at


def _push(client, keys, rows, **over):
    body = {"tool": "mt5_calendar_push", "tool_version": "1.0.0", "rows": rows}
    body.update(over)
    return client.post(ROUTE, json=body, headers=keys["write"])


def test_the_route_needs_a_write_key(client, keys, clean):
    assert client.post(ROUTE, json={"tool": "mt5_calendar_push", "rows": []}).status_code == 401
    assert client.post(ROUTE, json={"tool": "mt5_calendar_push", "rows": []}, headers=keys["read"]).status_code == 403


def test_the_receiver_says_what_it_stored_and_an_identical_push_stores_nothing(client, keys, clean):
    r1, _ = _live(value_id="9101")
    r2, _ = _live(value_id="9102", actual="0", event=TAG + "Other")
    bad = _raw(value_id="9103", actual="nan")
    body = _push(client, keys, [r1, r2, bad]).json()
    assert body["ok"] is True and body["received"] == 3 and body["stored"] == 2 and body["rejected"] == 1
    assert body["unchanged"] == 0 and body["unverified_clock"] == 0 and body["with_actual"] == 1
    assert body["rejected_reasons"] and "9103" in body["rejected_reasons"][0]
    again = _push(client, keys, [r1, r2]).json()
    assert again["stored"] == 0 and again["unchanged"] == 2


def test_a_changed_value_is_a_new_row_and_the_old_row_stays(client, keys, clean):
    from app.models.platform import Mt5CalendarValue
    r, _ = _live(value_id="9201")
    _push(client, keys, [r])
    changed = dict(r, actual="3.2")
    assert _push(client, keys, [changed]).json()["stored"] == 1
    db = SessionLocal()
    rows = db.query(Mt5CalendarValue).filter_by(value_id="9201").order_by(Mt5CalendarValue.id).all()
    db.close()
    assert [x.actual for x in rows] == [None, "3.2"] and all(x.source == "mt5" for x in rows)
    assert rows[1].received_at is not None and rows[1].server_epoch == int(r["time_server"])


def test_a_row_whose_clock_witnesses_disagree_is_stored_unverified_and_never_shown(client, keys, clean):
    r, _ = _live(value_id="9301", gmt_offset_s="-1800", actual="1.0")
    b = _push(client, keys, [r]).json()
    assert b["stored"] == 1 and b["unverified_clock"] == 1
    feed = client.get(FEED, headers=keys["write"]).json()
    assert not [e for e in feed["mt5_events"] if e["mt5_value_id"] == "9301"]
    assert feed["mt5"]["unverified_clock_in_last_push"] == 1


def test_a_stale_file_is_refused_whole(client, keys, clean):
    old = _raw(value_id="9401", written_gmt=str(int((datetime.now(U) - timedelta(days=3)).timestamp())))
    b = _push(client, keys, [old])
    assert b.status_code == 200 and b.json()["stored"] == 0 and b.json()["stale_file"] is True


def _feed_event(db, title, at, **kw):
    db.add(EconomicEvent(title=TAG + title, impact="high", currency="USD", affected_symbols=[], event_time=at, **kw))
    db.commit()


def test_a_matched_event_gets_new_keys_and_the_feeds_own_actual_is_untouched(client, keys, clean):
    r, at = _live(value_id="9501", actual="3.2", forecast="3.0", previous="2.9", revised_previous="3.0")
    db = SessionLocal(); _feed_event(db, "CPI m/m", at); db.close()
    _push(client, keys, [r])
    feed = client.get(FEED, headers=keys["write"]).json()
    ev = [e for e in feed["events"] if e["title"] == TAG + "CPI m/m"][0]
    assert ev["actual"] is None                                       # the feed's own key, untouched
    m = ev["mt5_actual"]
    assert (m["actual"], m["forecast"], m["previous"], m["revised_previous"]) == ("3.2", "3.0", "2.9", "3.0")
    assert m["source"] == "mt5" and m["actual_state"] == "RECEIVED" and m["mt5_event_name"] == TAG + "CPI m/m"
    assert m["received_at"] and m["age_s"] >= 0 and m["clock_status"] in ("AGREE", "CONVERTED_BY_CALENDAR")
    assert feed["mt5"]["state"] == "FRESH" and not feed["mt5_events"]


def test_absent_actual_is_not_received_never_zero(client, keys, clean):
    r, at = _live(value_id="9601")
    db = SessionLocal(); _feed_event(db, "CPI m/m", at); db.close()
    _push(client, keys, [r])
    ev = [e for e in client.get(FEED, headers=keys["write"]).json()["events"] if e["title"] == TAG + "CPI m/m"][0]
    assert ev["mt5_actual"]["actual"] is None and ev["mt5_actual"]["actual_state"] == "NOT_RECEIVED"


def test_an_unmatched_mt5_row_shows_under_its_own_name_and_is_not_glued(client, keys, clean):
    r, at = _live(value_id="9701", event=TAG + "Nonfarm Payrolls", actual="150")
    db = SessionLocal(); _feed_event(db, "Non-Farm Employment Change", at); db.close()
    _push(client, keys, [r])
    feed = client.get(FEED, headers=keys["write"]).json()
    ev = [e for e in feed["events"] if e["title"] == TAG + "Non-Farm Employment Change"][0]
    assert "mt5_actual" not in ev
    own = [e for e in feed["mt5_events"] if e["mt5_value_id"] == "9701"][0]
    assert own["title"] == TAG + "Nonfarm Payrolls" and own["actual"] == "150" and own["source"] == "mt5"


def test_without_any_mt5_push_the_feed_says_never_and_adds_no_event_key(client, keys, clean):
    feed = client.get(FEED, headers=keys["write"]).json()
    assert feed["mt5"]["state"] == "NEVER" and feed["mt5_events"] == []
    assert not [e for e in feed["events"] if "mt5_actual" in e]
    assert feed["rule"] == "news-calendar-v1"                          # append-only: nothing renamed


def test_no_gate_reads_the_mt5_table():
    root = Path(__file__).resolve().parents[1] / "app" / "services"
    for name in ("news_state.py", "news_lens.py", "news_map.py"):
        f = root / name
        if f.exists():
            t = f.read_text()
            assert "mt5_calendar" not in t and "Mt5CalendarValue" not in t, name


def test_both_calendar_files_are_served_with_a_matching_hash(client):
    import hashlib
    for url, disk in (("mt5-calendar-push.py", "agents/mt5_reporter/mt5_calendar_push.py"),
                      ("BBCalendarExport.mq5", "agents/mt5_reporter/mql5/BBCalendarExport.mq5")):
        body = client.get("/downloads/" + url)
        assert body.status_code == 200
        want = hashlib.sha256((Path(__file__).resolve().parents[1] / disk).read_bytes()).hexdigest()
        assert client.get("/downloads/" + url + ".sha256").text.strip() == want


def test_the_mql5_file_makes_no_network_call_and_places_no_order():
    t = (Path(__file__).resolve().parents[1] / "agents/mt5_reporter/mql5/BBCalendarExport.mq5").read_text()
    code = "\n".join(l for l in t.splitlines() if not l.strip().startswith("//"))
    for banned in ("WebRequest", "SocketCreate", "OrderSend", "CTrade", "PositionOpen", "http"):
        assert banned not in code, banned

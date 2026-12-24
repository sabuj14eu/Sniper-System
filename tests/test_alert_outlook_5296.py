"""v5.296 — the alert says where a RED is going, from the platform's own stored rows (Shyam, 23 Dec 2026, choosing
"automatic, no risk": "again i see then check then ask you that too much").

The first diagnoser reads `compare_reports` for `mt5_outside_witness`. What is held here:
  1. the reading: MAY CLEAR BY ITSELF / NEEDS A PERSON / NOT KNOWN, each from its own counts, never a guess
  2. the RED message and the reminder carry it; a watcher with no diagnoser gets no such line
  3. new evidence while RED is told ONCE, in place of the reminder; the same evidence never twice
  4. an acknowledged alert is told only when the outlook turns to NEEDS A PERSON
  5. WORDS ONLY: no verdict, no alert state, no report row is changed by an outlook
  6. the daily message and the page

Telegram is the recorder of `tests/test_watcher_alerts_5294.py`. This file empties `compare_reports` for each test
and puts every row back.
"""
from __future__ import annotations

from datetime import timedelta

import pytest

from app.models.platform import CompareReport, EngineeringCheck


def ev(r) -> str:
    return (f"comparison report #{r.id} ({r.n_differences} of 310 series, DIFFERENT {r.different}, MISSING {r.missing}, "
            f"EXTRA {r.extra}, SHIFTED {r.shifted})")
from app.services import watcher_alerts as W
from tests.test_watcher_alerts_5294 import (HOUR, MIN, PAGE, T0, _dicts, alerts, messages, prime, step,  # noqa: F401
                                            w)

RED = ("RED", "DIFFERENCES FOUND — MT5 52834417: 1 of 310 series differ")
LOGIN = "52834417"


@pytest.fixture()
def o(w):
    """`w`, an empty `compare_reports`, and `w.report(...)` to store one report as an admin's key would."""
    kept = _dicts(w.db, CompareReport)
    w.db.query(CompareReport).delete()
    w.db.commit()

    def report(n_diff, at, *, different=8, missing=0, extra=0, shifted=0, clock="AGREE", verdict=None, login=LOGIN,
               by_admin=True):
        r = CompareReport(received_at=at, user_id=w.admin.id, by_admin=by_admin, mt5_login=login, series=310,
                          n_match=310 - n_diff, n_differences=n_diff, bars_compared=304088, different=different,
                          missing=missing, extra=extra, shifted=shifted, clock_status=clock,
                          verdict=verdict or ("DIFFERENCES FOUND" if n_diff else "MATCH"))
        w.db.add(r)
        w.db.commit()
        return r

    w.report = report
    w.falling = lambda: [report(n, T0 - timedelta(days=d, hours=-1, minutes=-33)) for n, d in ((43, 4), (27, 3), (7, 2), (1, 1))]
    yield w
    w.db.rollback()
    w.db.query(CompareReport).delete()
    for row in kept:
        w.db.add(CompareReport(**row))
    w.db.commit()


# ── 1. the reading ────────────────────────────────────────────────────────────────────────────────────────────

def test_four_falling_reports_with_only_different_bars_may_clear_by_itself(o):
    last = o.falling()[-1]
    got = W.outlook(o.db, "mt5_outside_witness", T0)
    assert got["kind"] == W.MAY_CLEAR == "MAY CLEAR BY ITSELF" and got["evidence"] == ev(last) == f"comparison report #{last.id} (1 of 310 series, DIFFERENT 8, MISSING 0, EXTRA 0, SHIFTED 0)"
    assert got["text"] == (
        "MAY CLEAR BY ITSELF — series that differ fell 3 reports in a row (43 → 27 → 7 → 1); only DIFFERENT bars (8), "
        "none missing, extra or shifted, clock AGREE. That is the pattern of old bars leaving the compared range. "
        "Nothing to do now. The next daily report is expected about 02:14 UTC on 23 Dec; if it is not lower, the next "
        "message says so. Read from the stored counts, not from the bars: which bars differ is only in the tool's "
        "own file on the Windows box")


@pytest.mark.parametrize("kw, word", [(dict(missing=3), "MISSING 3"), (dict(extra=1), "EXTRA 1"),
                                      (dict(shifted=24), "SHIFTED 24"), (dict(clock="DISAGREE"), "clock DISAGREE"),
                                      (dict(clock=""), "clock not stated")])
def test_missing_extra_shifted_bars_or_a_clock_that_does_not_agree_need_a_person_even_when_falling(o, kw, word):
    for n, d in ((43, 4), (27, 3), (7, 2)):
        o.report(n, T0 - timedelta(days=d))
    o.report(1, T0 - timedelta(days=1), **kw)
    got = W.outlook(o.db, "mt5_outside_witness", T0)
    assert got["kind"] == "NEEDS A PERSON" and word in got["text"] and "do not go away" in got["text"]


def test_a_rising_count_needs_a_person(o):
    for n, d in ((7, 3), (1, 2), (5, 1)):
        o.report(n, T0 - timedelta(days=d))
    got = W.outlook(o.db, "mt5_outside_witness", T0)
    assert got["kind"] == "NEEDS A PERSON" and "RISING over the last 3 reports (7 → 1 → 5)" in got["text"]


@pytest.mark.parametrize("runs", [[1], [7, 1], [27, 7, 1], [7, 7, 7, 7], [43, 27, 27, 1], [1, 7, 7]])
def test_too_few_reports_or_no_steady_fall_is_not_known_and_never_a_promise(o, runs):
    for i, n in enumerate(runs):
        o.report(n, T0 - timedelta(days=len(runs) - i))
    got = W.outlook(o.db, "mt5_outside_witness", T0)
    assert got["kind"] == "NOT KNOWN" and "to expect anything" in got["text"] and "MAY CLEAR" not in got["text"]


def test_a_newest_report_that_matches_no_report_at_all_and_a_report_of_a_non_admin_key_give_no_outlook(o):
    assert W.outlook(o.db, "mt5_outside_witness", T0) is None, "no report"
    for n, d in ((43, 4), (27, 3), (7, 2), (1, 1)):
        o.report(n, T0 - timedelta(days=d), by_admin=False)
    assert W.outlook(o.db, "mt5_outside_witness", T0) is None, "not judged by the board: not read here either"
    o.falling()
    o.report(0, T0 - HOUR)
    assert W.outlook(o.db, "mt5_outside_witness", T0) is None, "the newest says MATCH: nothing to forecast"


def test_only_the_newest_five_reports_of_a_login_are_read_and_two_logins_are_each_read_alone(o):
    for i, n in enumerate((300, 200, 100, 43, 27, 7, 1)):
        o.report(n, T0 - timedelta(days=7 - i))
    assert "(100 → 43 → 27 → 7 → 1)" in W.outlook(o.db, "mt5_outside_witness", T0)["text"]
    o.report(2, T0 - HOUR, login="52901228", missing=4)
    got = W.outlook(o.db, "mt5_outside_witness", T0)
    assert got["kind"] == "NEEDS A PERSON", "the worst login decides"
    assert "MT5 52834417: series that differ fell" in got["text"] and "MT5 52901228: the newest report holds MISSING 4" in got["text"]
    assert got["evidence"].count("#") == 2


def test_a_watcher_without_a_diagnoser_has_no_outlook_and_a_diagnoser_that_fails_is_no_reading(o, monkeypatch):
    o.falling()
    assert set(W.DIAGNOSERS) == {"mt5_outside_witness"}
    assert W.outlook(o.db, "heartbeats", T0) is None and W.outlook(o.db, "no_such_watcher", T0) is None
    monkeypatch.setitem(W.DIAGNOSERS, "mt5_outside_witness", lambda db, now: 1 / 0)
    assert W.outlook(o.db, "mt5_outside_witness", T0) is None
    prime(o)
    out = step(o, T0, mt5_outside_witness=RED)
    assert out["queued"] == 1 and "fault" not in out and "Outlook:" not in o.tg.texts[0], "told all the same, without it"


# ── 2. the message carries it ─────────────────────────────────────────────────────────────────────────────────

def test_the_red_message_and_the_reminder_carry_the_outlook_and_its_evidence(o):
    last = o.falling()[-1]
    prime(o)
    step(o, T0, mt5_outside_witness=RED, heartbeats=("RED", "stale"))
    by = {t.split("\n")[0]: t.split("\n") for t in o.tg.texts}
    lines = by["🔴 <b>RED — mt5_outside_witness</b>"]
    i = next(n for n, x in enumerate(lines) if x.startswith("What to do: "))
    assert lines[i + 1].startswith("Outlook: MAY CLEAR BY ITSELF — series that differ fell 3 reports in a row (43 → 27 → 7 → 1)")
    assert lines[i + 2] == f"Evidence: {ev(last)}" and lines[i + 3].startswith("Occurrence: ")
    assert not any(x.startswith(("Outlook:", "Evidence:")) for x in by["🔴 <b>RED — heartbeats</b>"]), "no diagnoser, no line"
    step(o, T0 + 24 * HOUR + MIN, mt5_outside_witness=RED, heartbeats=("RED", "stale"))
    reminder = next(t for t in o.tg.texts if t.startswith("🔴 <b>STILL RED — mt5_outside_witness"))
    assert "\nOutlook: MAY CLEAR BY ITSELF — " in reminder and f"\nEvidence: {ev(last)}\n" in reminder


# ── 3. new evidence is told once ──────────────────────────────────────────────────────────────────────────────

def test_the_alert_already_open_on_the_box_gets_one_reading_and_each_new_report_one_more(o):
    prime(o)
    step(o, T0, mt5_outside_witness=RED)                      # told as 5.295 told it: no report read, no outlook
    assert len(o.tg.calls) == 1 and "Outlook:" not in o.tg.texts[0]
    last = o.falling()[-1]                                    # the update to 5.296: the reports are there to read
    out = step(o, T0 + 5 * MIN, mt5_outside_witness=RED)
    assert out["updated"] == 1 and len(o.tg.calls) == 2
    assert o.tg.texts[1].split("\n")[0] == "🟠 <b>STILL RED, GETTING BETTER — mt5_outside_witness (5 min)</b>"
    assert o.tg.texts[1].split("\n")[1].startswith("Outlook: MAY CLEAR BY ITSELF — ")
    assert o.tg.texts[1].split("\n")[2] == f"Evidence: {ev(last)}"
    assert "This message came because new evidence arrived, not because time passed." in o.tg.texts[1] and PAGE in o.tg.texts[1]
    assert messages(o.db)[-1].kind == "UPDATE"
    for i in range(6, 60):
        step(o, T0 + i * MIN, mt5_outside_witness=RED)
    assert len(o.tg.calls) == 2, "the same report is one message, however many sweeps read it"
    nxt = o.report(1, T0 + 2 * HOUR)                          # the next daily report: not lower
    step(o, T0 + 2 * HOUR + MIN, mt5_outside_witness=RED)
    assert len(o.tg.calls) == 3 and o.tg.texts[2].startswith("🔴 <b>STILL RED, NEW EVIDENCE — mt5_outside_witness")
    assert "Outlook: NOT KNOWN — " in o.tg.texts[2] and f"Evidence: {ev(nxt)}" in o.tg.texts[2]
    o.report(1, T0 + 2 * HOUR + 30 * MIN)                     # another report with the same counts: not news
    step(o, T0 + 2 * HOUR + 31 * MIN, mt5_outside_witness=RED)
    assert len(o.tg.calls) == 3, "the same counts and the same outlook under a new report number are not told again"
    o.report(3, T0 + 3 * HOUR, missing=2)                     # and one that is worse
    step(o, T0 + 3 * HOUR + MIN, mt5_outside_witness=RED)
    assert len(o.tg.calls) == 4 and o.tg.texts[3].startswith("🔴 <b>STILL RED, NEEDS YOU — mt5_outside_witness")
    step(o, T0 + 3 * HOUR + 2 * MIN, mt5_outside_witness=RED)
    assert len(o.tg.calls) == 4


def test_the_update_takes_the_reminders_place_and_the_interval_counts_from_it(o):
    o.falling()
    prime(o)
    step(o, T0, mt5_outside_witness=RED)
    o.report(1, T0 + 23 * HOUR)
    step(o, T0 + 23 * HOUR + MIN, mt5_outside_witness=RED)
    assert [m.kind for m in messages(o.db)] == ["OPEN", "UPDATE"]
    step(o, T0 + 24 * HOUR + MIN, mt5_outside_witness=RED)
    assert len(o.tg.calls) == 2, "24 h after the OPEN, but 1 h after the update: no reminder yet"
    step(o, T0 + 47 * HOUR + 2 * MIN, mt5_outside_witness=RED)
    assert [m.kind for m in messages(o.db)] == ["OPEN", "UPDATE", "REMINDER"] and alerts(o.db)[0].reminders == 1


def test_a_new_report_that_matches_ends_in_the_recovery_message_and_no_update(o):
    o.falling()
    prime(o)
    step(o, T0, mt5_outside_witness=RED)
    o.report(0, T0 + 2 * HOUR)
    step(o, T0 + 2 * HOUR + MIN, mt5_outside_witness="GREEN")
    step(o, T0 + 2 * HOUR + 2 * MIN, mt5_outside_witness="GREEN")
    assert [m.kind for m in messages(o.db)] == ["OPEN", "RECOVERED"] and o.tg.texts[1].startswith("🟢 <b>RECOVERED — mt5_outside_witness")


def test_with_no_recipient_nothing_is_queued_and_the_reading_is_told_when_one_appears(o):
    o.falling()
    prime(o)
    o.tgrow.verified = False
    o.db.commit()
    step(o, T0, mt5_outside_witness=RED)
    o.report(1, T0 + HOUR)
    step(o, T0 + HOUR + MIN, mt5_outside_witness=RED)
    assert o.tg.calls == [] and messages(o.db) == []
    o.tgrow.verified = True
    o.db.commit()
    step(o, T0 + 2 * HOUR, mt5_outside_witness=RED)
    assert [m.kind for m in messages(o.db)] == ["OPEN"] and "Outlook: " in o.tg.texts[0]
    step(o, T0 + 2 * HOUR + MIN, mt5_outside_witness=RED)
    assert len(o.tg.calls) == 1, "the OPEN message carried this evidence: no update for it"


# ── 4. acknowledged ───────────────────────────────────────────────────────────────────────────────────────────

def test_an_acknowledged_alert_is_told_new_evidence_only_when_it_now_needs_a_person(o):
    o.falling()
    prime(o)
    step(o, T0, mt5_outside_witness=RED)
    W.acknowledge(o.db, alerts(o.db)[0].id, o.admin, now=T0 + MIN)
    o.db.commit()
    o.report(1, T0 + HOUR)                                    # not lower: NOT KNOWN — acknowledged, so silent
    step(o, T0 + HOUR + MIN, mt5_outside_witness=RED)
    assert len(o.tg.calls) == 1
    o.report(1, T0 + 2 * HOUR, shifted=24)                    # now bars are SHIFTED: that is told
    step(o, T0 + 2 * HOUR + MIN, mt5_outside_witness=RED)
    assert len(o.tg.calls) == 2 and o.tg.texts[1].startswith("🔴 <b>STILL RED, NEEDS YOU — mt5_outside_witness")
    o.report(1, T0 + 3 * HOUR, shifted=24)                    # still needing a person: said already
    step(o, T0 + 3 * HOUR + MIN, mt5_outside_witness=RED)
    assert len(o.tg.calls) == 2


# ── 5. words only ─────────────────────────────────────────────────────────────────────────────────────────────

def test_an_outlook_changes_no_verdict_no_alert_state_and_no_report_row(o):
    o.falling()
    prime(o)
    step(o, T0, mt5_outside_witness=RED)
    before = (_dicts(o.db, CompareReport), [(r.name, r.status, r.detail) for r in o.db.query(EngineeringCheck).order_by(EngineeringCheck.name)])
    a = alerts(o.db)[0]
    state = (a.state, a.acked_at, a.clear_streak, a.recovered_at)
    for _ in range(3):
        assert W.outlook(o.db, "mt5_outside_witness", T0 + MIN)["kind"] == "MAY CLEAR BY ITSELF"
    W.panel(o.db, now=T0 + MIN)
    W.text_daily(o.db, "UTC", T0 + MIN)
    o.db.commit()
    a = alerts(o.db)[0]
    assert (a.state, a.acked_at, a.clear_streak, a.recovered_at) == state == ("OPEN", None, 0, None), "still RED, still open, not acknowledged"
    assert (_dicts(o.db, CompareReport), [(r.name, r.status, r.detail) for r in o.db.query(EngineeringCheck).order_by(EngineeringCheck.name)]) == before
    assert o.db.query(EngineeringCheck).filter_by(name="mt5_outside_witness").one().status == "RED", "MAY CLEAR is not GREEN"


# ── 6. the daily message and the page ─────────────────────────────────────────────────────────────────────────

def test_the_daily_message_names_the_outlook_and_says_when_an_episode_is_closing(o):
    o.falling()
    prime(o)
    step(o, T0, mt5_outside_witness=RED, heartbeats=("RED", "stale"), signal_volume=("RED", "0 today"))
    step(o, T0 + MIN, mt5_outside_witness=RED, heartbeats=("RED", "stale"), signal_volume="GREEN")
    text = W.text_daily(o.db, "UTC", T0 + 2 * MIN)
    assert "• mt5_outside_witness — RED now, opened 2 min ago — outlook: MAY CLEAR BY ITSELF" in text
    assert "• heartbeats — RED now, opened 2 min ago\n" in text, "no diagnoser: nothing is added"
    assert "• signal_volume — GREEN now, opened 2 min ago — no longer RED: closes at the next check if it stays so" in text


def test_the_page_shows_the_outlook_under_the_watcher(o, admin_client):
    o.falling()
    prime(o)
    step(o, T0, mt5_outside_witness=RED, heartbeats=("RED", "stale"))
    page = admin_client.get("/admin/engineering").text
    assert page.count("data-alert-outlook=") == 1 and 'data-alert-outlook="MAY CLEAR BY ITSELF"' in page
    assert "Outlook: MAY CLEAR BY ITSELF — series that differ fell 3 reports in a row (43 → 27 → 7 → 1)" in page

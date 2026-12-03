"""mt5_calendar_push.py -- the pure parsing, the age rule and the 'not delivered until the receiver says so' rule."""
import importlib.util
import json
from pathlib import Path

import pytest

P = Path(__file__).resolve().parents[1] / "agents" / "mt5_reporter" / "mt5_calendar_push.py"
spec = importlib.util.spec_from_file_location("mt5_calendar_push", P)
cp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cp)

HEADER = ",".join(cp.COLUMNS)
NOW = 1_800_000_000


def line(vid, actual="", event="CPI m/m", written=NOW - 60):
    return f'{vid},5,{NOW + 7200},{NOW + 100},{written},-10800,US,USD,"{event}",HIGH,PERCENT,,{actual},0.3,0.2,'


def csv_text(*lines):
    return "\n".join((HEADER,) + lines) + "\n"


def test_empty_cells_stay_empty_and_zero_stays_zero():
    rows, problems = cp.parse_csv(csv_text(line(1, actual="0"), line(2, actual="")))
    assert problems == [] and [r["actual"] for r in rows] == ["0", ""]
    assert rows[0]["revised_previous"] == "" and rows[0]["forecast"] == "0.3"
    assert cp.summarise(rows) == {"rows": 2, "with_actual": 1, "without_actual": 1}


def test_quoted_names_with_commas_survive():
    rows, _ = cp.parse_csv(csv_text(line(1, event='Fed Chair Powell, speech "Q&A"'.replace('"', '""'))))
    assert rows[0]["event"] == 'Fed Chair Powell, speech "Q&A"'


def test_a_missing_column_refuses_the_whole_file_not_reads_it_as_absent():
    rows, problems = cp.parse_csv("value_id,event\n1,x\n")
    assert rows == [] and "lacks" in problems[0]


def test_a_short_row_is_skipped_and_named():
    rows, problems = cp.parse_csv(csv_text(line(1), "2,only,three"))
    assert len(rows) == 1 and "line 3" in problems[0]


def test_utf16_with_bom_and_utf8_are_both_read():
    t = csv_text(line(1, event="Zinsentscheid \u00fcber"))
    for raw in (t.encode("utf-16"), b"\xef\xbb\xbf" + t.encode("utf-8"), t.encode("utf-8")):
        rows, _ = cp.parse_csv(cp.decode_csv_bytes(raw))
        assert rows[0]["event"].startswith("Zinsentscheid")


def test_file_age_is_from_the_written_stamp_and_unknown_without_it():
    rows, _ = cp.parse_csv(csv_text(line(1, written=NOW - 90)))
    assert cp.file_age_s(rows, NOW) == 90
    assert cp.file_age_s([{"written_gmt": ""}], NOW) is None


def test_merge_requires_every_chunk_to_report_a_stored_count():
    ok = {"ok": True, "received": 2, "stored": 1, "unchanged": 1, "rejected": 0, "unverified_clock": 0, "with_actual": 1}
    assert cp.merge_replies([ok, ok])["stored"] == 2 and cp.merge_replies([ok, ok])["ok"]
    assert cp.merge_replies([ok, {"ok": True}])["ok"] is False          # no stored count = not delivered
    assert cp.merge_replies([])["ok"] is False


class Resp:
    def __init__(self, code, body):
        self.status_code, self._b = code, body

    def json(self):
        return self._b


class Http:
    def __init__(self, code=200, body=None):
        self.code, self.body, self.posts = code, body, []

    def post(self, url, json=None, timeout=None):
        self.posts.append((url, json))
        n = len(json["rows"])
        return Resp(self.code, self.body or {"ok": True, "received": n, "stored": n, "unchanged": 0, "rejected": 0,
                                             "unverified_clock": 0, "with_actual": 0})


def _file(tmp_path, *lines):
    f = tmp_path / "c.csv"
    f.write_text(csv_text(*lines), encoding="utf-8")
    return str(f)


def test_dry_run_sends_nothing(tmp_path):
    out, http = [], Http()
    code = cp.run_once(_file(tmp_path, line(1)), "https://p", http, True, 30, now=NOW, out=out.append)
    assert code == 0 and http.posts == [] and any("DRY RUN" in x for x in out)


def test_a_stale_file_is_not_sent(tmp_path):
    out, http = [], Http()
    code = cp.run_once(_file(tmp_path, line(1, written=NOW - 3600)), "https://p", http, False, 30, now=NOW, out=out.append)
    assert code == 2 and http.posts == [] and any("too old" in x for x in out)


def test_a_missing_file_is_not_sent(tmp_path):
    out = []
    assert cp.run_once(str(tmp_path / "none.csv"), "https://p", Http(), False, 30, now=NOW, out=out.append) == 2


def test_a_push_prints_the_receivers_counts_and_posts_to_the_route(tmp_path):
    out, http = [], Http()
    code = cp.run_once(_file(tmp_path, line(1), line(2, actual="1.1")), "https://p", http, False, 30, now=NOW, out=out.append)
    assert code == 0 and http.posts[0][0] == "https://p/api/v1/calendar/mt5-actuals"
    assert http.posts[0][1]["tool"] == "mt5_calendar_push"
    assert any("STORED 2" in x for x in out)


def test_a_reply_without_a_stored_count_is_not_delivered(tmp_path):
    out = []
    code = cp.run_once(_file(tmp_path, line(1)), "https://p", Http(body={"ok": True}), False, 30, now=NOW, out=out.append)
    assert code == 2 and any("NOT STORED" in x for x in out)


def test_a_refused_key_is_named(tmp_path):
    out = []
    code = cp.run_once(_file(tmp_path, line(1)), "https://p", Http(code=403), False, 30, now=NOW, out=out.append)
    assert code == 2 and any("write scope" in x for x in out)


def test_the_default_path_comes_from_the_environment():
    assert cp.default_csv_path({"BB_CALENDAR_CSV": "X:/a.csv"}) == "X:/a.csv"
    assert cp.default_csv_path({"APPDATA": "C:/u"}).endswith("bb_calendar.csv")

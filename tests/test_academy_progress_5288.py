"""/admin/academy/practice progress (5.288): study progress kept in the reader's own
browser (localStorage). The server only marks what happened on the page it sends;
it stores nothing about answers and the answer is still absent until asked for."""
import re

from tests.test_academy_practice_5287 import academy_dir  # noqa: F401  (fixture)


def _box(html: str) -> str:
    m = re.search(r'<section class="rounded-2xl border border-slate-800 bg-slate-900 p-6"[^>]*>', html)
    assert m, "question box missing"
    return m.group(0)


def test_panel_and_its_data(admin_client, academy_dir):  # noqa: F811
    r = admin_client.get("/admin/academy/practice?section=A&q=A-001")
    assert 'id="p-progress"' in r.text and "My progress" in r.text and "Saved in this browser only" in r.text
    assert "data-counts='{\"A\": 2" in r.text and 'data-current="A"' in r.text
    assert "academyProgress.v1" in r.text and "localStorage" in r.text and "Reset progress" in r.text
    box = _box(r.text)
    assert 'data-qid="A-001"' in box and 'data-section="A"' in box and 'data-next="A-002"' in box
    assert "data-correct" not in box and "data-revealed" not in box
    assert "UNIQUE-EXPLANATION-ONE" not in r.text      # still no answer before asking


def test_marks_follow_what_happened(admin_client, academy_dir):  # noqa: F811
    right = _box(admin_client.get("/admin/academy/practice?section=A&q=A-001&pick=2").text)
    wrong = _box(admin_client.get("/admin/academy/practice?section=A&q=A-001&pick=0").text)
    shown = _box(admin_client.get("/admin/academy/practice?section=A&q=A-001&reveal=1").text)
    assert 'data-correct="yes"' in right and "data-revealed" not in right
    assert 'data-correct="no"' in wrong
    assert 'data-revealed="1"' in shown and "data-correct" not in shown


def test_last_question_has_no_next(admin_client, academy_dir):  # noqa: F811
    box = _box(admin_client.get("/admin/academy/practice?section=A&q=A-002").text)
    assert 'data-next=""' in box


def test_nothing_about_answers_is_sent_back(admin_client, academy_dir):  # noqa: F811
    r = admin_client.get("/admin/academy/practice?section=A&q=A-001&pick=2")
    script = r.text[r.text.index("academyProgress.v1") - 400:]
    for word in ("fetch(", "XMLHttpRequest", "sendBeacon", "method=\"post\"", "method=post"):
        assert word not in script, word
    assert admin_client.post("/admin/academy/practice").status_code in (404, 405)

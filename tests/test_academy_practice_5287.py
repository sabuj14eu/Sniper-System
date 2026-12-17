"""/admin/academy/practice (5.287): the book's own question bank, one question at a
time. The answer is not in the page until it is asked for; nothing is stored on
the server; the bank is read, never served raw; a broken question is skipped and
counted, never repaired."""
import json

import pytest

from app.config import get_settings
from app.routers import academy
from tests.test_academy_5277 import _install

BANK = {"note": "test bank", "questions": [
    {"id": "A-001", "section": "A", "difficulty": 2, "question": "Structure after LH and LL?",
     "options": ["Range", "Mixed", "Downtrend <b>x</b>", "Uptrend"], "answer_index": 2,
     "answer": "Downtrend", "explanation": "UNIQUE-EXPLANATION-ONE", "chart": None},
    {"id": "A-002", "section": "A", "difficulty": 1, "question": "Second question?",
     "options": ["w", "x", "y", "z"], "answer_index": 0, "answer": "w",
     "explanation": "UNIQUE-EXPLANATION-TWO", "chart": None},
    {"id": "C-001", "section": "C", "difficulty": 2, "question": "How many swing lows?",
     "options": ["4", "5", "3", "6"], "answer_index": 0, "answer": "4",
     "explanation": "UNIQUE-EXPLANATION-CHART", "chart": "CH-001"},
    {"id": "E-001", "section": "E", "question": "Missing chart?", "options": ["a", "b"], "answer_index": 1,
     "explanation": "E", "chart": "CH-404"},
    {"id": "A-BAD", "section": "A", "question": "broken", "options": ["a", "b"], "answer_index": 7},
    {"id": "Z-001", "section": "Z", "question": "unknown section", "options": ["a", "b"], "answer_index": 0},
]}
CHARTS = {"note": "SIMULATED", "series": [
    {"id": "CH-001", "symbol": "SIMULATED", "tf": "15m",
     "bars": [{"t": 1, "o": 10.0, "h": 11.0, "l": 9.5, "c": 10.8}, {"t": 2, "o": 10.8, "h": 10.9, "l": 10.0, "c": 10.1}]}]}


@pytest.fixture
def academy_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "academy_dir", str(tmp_path))
    _install(tmp_path)
    (tmp_path / "exercises").mkdir()
    (tmp_path / "exercises" / "question_bank.json").write_text(json.dumps(BANK))
    (tmp_path / "exercises" / "chart_data.json").write_text(json.dumps(CHARTS))
    return tmp_path


def test_tab_is_in_the_menu(admin_client, academy_dir):
    r = admin_client.get("/admin/academy")
    assert 'href="/admin/academy/practice"' in r.text and "Practice Questions" in r.text


def test_question_without_its_answer(admin_client, academy_dir):
    r = admin_client.get("/admin/academy/practice?section=A&q=A-001")
    assert r.status_code == 200
    assert "Structure after LH and LL?" in r.text and "question 1 of 2" in r.text
    assert "UNIQUE-EXPLANATION-ONE" not in r.text and "✓ answer" not in r.text
    assert "pick=2" in r.text and "Show answer" in r.text
    assert "&lt;b&gt;x&lt;/b&gt;" in r.text and "<b>x</b>" not in r.text   # option text is escaped


def test_right_pick(admin_client, academy_dir):
    r = admin_client.get("/admin/academy/practice?section=A&q=A-001&pick=2")
    assert "Correct — the answer is C." in r.text and "UNIQUE-EXPLANATION-ONE" in r.text
    assert 'data-correct="yes"' in r.text


def test_wrong_pick(admin_client, academy_dir):
    r = admin_client.get("/admin/academy/practice?section=A&q=A-001&pick=0")
    assert "Not correct — the answer is C." in r.text and "your pick" in r.text
    assert 'data-correct="no"' in r.text


def test_reveal_without_pick(admin_client, academy_dir):
    r = admin_client.get("/admin/academy/practice?section=A&q=A-001&reveal=1")
    assert "Answer shown — the answer is C." in r.text and "data-correct" not in r.text


def test_out_of_range_pick_is_ignored(admin_client, academy_dir):
    r = admin_client.get("/admin/academy/practice?section=A&q=A-001&pick=9")
    assert r.status_code == 200 and "UNIQUE-EXPLANATION-ONE" not in r.text


def test_navigation_and_unknown_input(admin_client, academy_dir):
    r = admin_client.get("/admin/academy/practice?section=A&q=A-001")
    assert "q=A-002" in r.text
    r = admin_client.get("/admin/academy/practice?section=Q&q=..%2F..%2Fetc%2Fpasswd")
    assert r.status_code == 200 and "Structure after LH and LL?" in r.text   # falls back to section A, question 1


def test_chart_is_drawn_from_the_bank_data(admin_client, academy_dir):
    r = admin_client.get("/admin/academy/practice?section=C")
    assert "<svg" in r.text and "Chart CH-001" in r.text and "SIMULATED" in r.text


def test_missing_chart_says_so(admin_client, academy_dir):
    r = admin_client.get("/admin/academy/practice?section=E")
    assert "CH-404 is not available" in r.text and "<svg" not in r.text


def test_broken_questions_skipped_and_counted(academy_dir):
    v = academy.practice_view(academy_dir, "A", None, None, False)
    assert v["p_total"] == 4 and v["p_skipped"] == 2 and v["p_counts"]["A"] == 2


def test_missing_bank(admin_client, academy_dir):
    (academy_dir / "exercises" / "question_bank.json").unlink()
    r = admin_client.get("/admin/academy/practice")
    assert "The question bank (exercises/question_bank.json) is not on this server yet" in r.text


def test_bank_is_not_served_raw(admin_client, academy_dir):
    for key in ("question_bank.json", "exercises%2Fquestion_bank.json", "bank"):
        assert admin_client.get(f"/admin/academy/file/{key}").status_code == 404


def test_practice_is_admin_only(user_client, academy_dir):
    r = user_client.get("/admin/academy/practice?section=A&q=A-001&reveal=1", follow_redirects=False)
    assert r.status_code in (302, 303, 401, 403)

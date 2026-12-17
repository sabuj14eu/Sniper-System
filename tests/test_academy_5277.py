"""/admin/academy (5.277; portal 5.278): admin-only, closed file list, nothing typed in,
FINAL only by a written human decision."""
import pytest

from app.config import get_settings
from app.routers import academy

EVIDENCE = """# Completion evidence — v2 round

## 1. Question bank — regenerated; checks passed
* ok

## 2. Sections A and B — practical
* ok

## 3. Chart reading test — PREPARED, NOT RUN
* not run

## 4. Terminology audit — MANUAL READ COMPLETE, OPEN ITEMS REMAIN
* Open: decimal places; a second, independent reader.
"""
SECTIONS = ["", "/book", "/evidence", "/terminology", "/source", "/practice", "/release"]


@pytest.fixture
def academy_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "academy_dir", str(tmp_path))
    return tmp_path


def _install(d, evidence=EVIDENCE):
    # two page objects plus the /Pages tree node, which must not count
    (d / "SignalMesh-Trading-Academy.pdf").write_bytes(b"%PDF-1.4 /Type /Pages /Type /Page /Type/Page")
    (d / "SignalMesh-Trading-Academy-source.zip").write_bytes(b"PK\x03\x04")
    (d / "docs").mkdir(exist_ok=True)
    (d / "docs" / "COMPLETION_EVIDENCE.md").write_text(evidence)
    (d / "docs" / "TERMINOLOGY_AUDIT.md").write_text("# Audit\n\n| Ch | Status |\n|---|---|\n| 01 | Fixed <script>x</script> |\n")


def test_menu_has_academy(admin_client):
    r = admin_client.get("/admin")
    assert r.status_code == 200
    assert 'href="/admin/academy"' in r.text and "Trading Academy" in r.text


def test_not_installed_every_section(admin_client, monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "academy_dir", str(tmp_path / "absent"))
    for s in SECTIONS:
        r = admin_client.get("/admin/academy" + s)
        assert r.status_code == 200 and "NOT INSTALLED" in r.text, s
    assert admin_client.get("/admin/academy/file/pdf").status_code == 404


def test_every_section_renders_with_top_tabs(admin_client, academy_dir):
    _install(academy_dir)
    for s in SECTIONS:
        r = admin_client.get("/admin/academy" + s)
        assert r.status_code == 200, s
        for label in ("Academy Overview", "Trading Academy Book", "Completion Evidence", "Terminology Audit",
                      "Source Files", "Acceptance &amp; Release Status"):
            assert label in r.text, (s, label)
        assert "SIGNALMESH TRADING ACADEMY" in r.text and "DRAFT — ACCEPTANCE PENDING" in r.text
        assert 'aria-label="Breadcrumb"' in r.text


def test_overview_rows_come_from_the_evidence(admin_client, academy_dir):
    _install(academy_dir)
    rows = academy.acceptance_rows(EVIDENCE)
    assert [(r["task"], r["status"]) for r in rows] == [
        ("Question bank", "Complete"), ("Sections A and B", "Recorded"),
        ("Chart reading test", "Pending"), ("Terminology audit", "In progress"),
        ("Second reader review", "Pending")]
    r = admin_client.get("/admin/academy")
    assert "Chart reading test" in r.text and "Second reader review" in r.text and "v2 round" in r.text


def test_unreadable_evidence_is_unknown_not_done(admin_client, academy_dir):
    _install(academy_dir)
    (academy_dir / "docs" / "COMPLETION_EVIDENCE.md").unlink()
    assert academy.acceptance_rows(None) == []
    r = admin_client.get("/admin/academy")
    assert "UNKNOWN" in r.text and "Complete</span>" not in r.text


def test_book_page_counts_pages_in_the_pdf(admin_client, academy_dir):
    _install(academy_dir)
    r = admin_client.get("/admin/academy/book")
    assert "Trading Academy — 2 Pages" in r.text
    assert "Open Book" in r.text and "Download PDF" in r.text and "Loading the book" in r.text


def test_documents_render_escaped(admin_client, academy_dir):
    _install(academy_dir)
    r = admin_client.get("/admin/academy/terminology")
    assert "<table" in r.text and "&lt;script&gt;" in r.text and "<script>x</script>" not in r.text


def test_files_served_and_download_switch(admin_client, academy_dir):
    _install(academy_dir)
    pdf = admin_client.get("/admin/academy/file/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert pdf.headers["content-disposition"].startswith("inline")
    dl = admin_client.get("/admin/academy/file/pdf?download=1")
    assert dl.status_code == 200 and dl.headers["content-disposition"].startswith("attachment")
    z = admin_client.get("/admin/academy/file/source")
    assert z.status_code == 200 and z.headers["content-disposition"].startswith("attachment")


@pytest.mark.parametrize("content,expected", [
    ("FINAL\naccepted 2026-12-12", "FINAL"),
    ("final", "DRAFT"),
    ("DRAFT", "DRAFT"),
    ("", "DRAFT"),
])
def test_release_status_needs_exact_final(academy_dir, content, expected):
    (academy_dir / "RELEASE_STATUS").write_text(content)
    assert academy.release_status(academy_dir) == expected


def test_missing_status_file_is_draft(academy_dir):
    assert academy.release_status(academy_dir) == "DRAFT"


def test_final_with_open_tasks_is_flagged(admin_client, academy_dir):
    _install(academy_dir)
    (academy_dir / "RELEASE_STATUS").write_text("FINAL")
    r = admin_client.get("/admin/academy/release")
    assert "RELEASE_STATUS says FINAL, but the completion evidence still lists 3 open task(s)" in r.text


def test_closed_file_list(admin_client, academy_dir):
    (academy_dir / "secret.env").write_text("SECRETVALUE=1")
    (academy_dir / "RELEASE_STATUS").write_text("FINAL")
    for key in ("secret.env", "RELEASE_STATUS", "..%2Fsecret.env", "..%2F..%2Fetc%2Fpasswd"):
        assert admin_client.get(f"/admin/academy/file/{key}").status_code == 404
    # a ".." segment is collapsed by the URL layer to the page itself: still no file content
    r = admin_client.get("/admin/academy/file/..")
    assert "SECRETVALUE" not in r.text and "root:" not in r.text


def test_admin_only(user_client, academy_dir):
    _install(academy_dir)
    for s in SECTIONS + ["/file/pdf", "/file/pdf?download=1"]:
        r = user_client.get("/admin/academy" + s, follow_redirects=False)
        assert r.status_code in (302, 303, 401, 403), s


def test_only_the_inline_pdf_may_be_framed_and_only_by_us(admin_client, academy_dir):
    """5.279: the app-wide X-Frame-Options DENY made browsers refuse the Book tab's preview."""
    _install(academy_dir)
    pdf = admin_client.get("/admin/academy/file/pdf")
    assert pdf.headers["x-frame-options"] == "SAMEORIGIN"
    assert pdf.headers["content-security-policy"] == "frame-ancestors 'self'"
    for path in ("/admin/academy/file/pdf?download=1", "/admin/academy/file/source",
                 "/admin/academy/file/evidence", "/admin/academy", "/admin/academy/book", "/admin"):
        assert admin_client.get(path).headers["x-frame-options"] == "DENY", path

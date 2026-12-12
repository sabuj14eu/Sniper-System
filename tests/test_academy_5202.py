"""v5.202 — /admin/academy: admin-only, closed file list, FINAL only by a written human decision."""
from pathlib import Path

import pytest

from app.config import get_settings
from app.routers import academy


@pytest.fixture
def academy_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "academy_dir", str(tmp_path))
    return tmp_path


def test_menu_has_academy(admin_client):
    r = admin_client.get("/admin")
    assert r.status_code == 200
    assert 'href="/admin/academy"' in r.text and "Trading Academy" in r.text


def test_not_installed(admin_client, monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "academy_dir", str(tmp_path / "absent"))
    r = admin_client.get("/admin/academy")
    assert r.status_code == 200 and "NOT INSTALLED" in r.text
    assert admin_client.get("/admin/academy/file/pdf").status_code == 404


def test_draft_by_default_and_files_served(admin_client, academy_dir):
    (academy_dir / "SignalMesh-Trading-Academy.pdf").write_bytes(b"%PDF-1.4 test")
    (academy_dir / "SignalMesh-Trading-Academy-source.zip").write_bytes(b"PK\x03\x04")
    r = admin_client.get("/admin/academy")
    assert r.status_code == 200
    assert "DRAFT — acceptance pending" in r.text and ">FINAL<" not in r.text
    pdf = admin_client.get("/admin/academy/file/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert pdf.headers["content-disposition"].startswith("inline")
    z = admin_client.get("/admin/academy/file/source")
    assert z.status_code == 200 and z.headers["content-disposition"].startswith("attachment")
    assert admin_client.get("/admin/academy/file/evidence").status_code == 404   # missing file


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


def test_closed_file_list(admin_client, academy_dir):
    (academy_dir / "secret.env").write_text("SECRETVALUE=1")
    (academy_dir / "RELEASE_STATUS").write_text("FINAL")
    for key in ("secret.env", "RELEASE_STATUS", "..%2Fsecret.env", "..%2F..%2Fetc%2Fpasswd"):
        assert admin_client.get(f"/admin/academy/file/{key}").status_code == 404
    # a ".." segment is collapsed by the URL layer to the page itself: still no file content
    r = admin_client.get("/admin/academy/file/..")
    assert "SECRETVALUE" not in r.text and "root:" not in r.text


def test_admin_only(user_client, academy_dir):
    (academy_dir / "SignalMesh-Trading-Academy.pdf").write_bytes(b"%PDF-1.4 test")
    assert user_client.get("/admin/academy", follow_redirects=False).status_code in (302, 303, 401, 403)
    assert user_client.get("/admin/academy/file/pdf", follow_redirects=False).status_code in (302, 303, 401, 403)

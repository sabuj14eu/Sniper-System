"""v5.202 — TRADING ACADEMY in the admin menu (/admin/academy).

Read-only. The built book is not in the image: it is placed on the box in
`settings.academy_dir` (mounted read-only by docker-compose) and this router
only SHOWS it. Nothing here writes, dispatches or routes.

Two rules carried from the book's own process:
- Only a closed list of file names is served (no path from the request ever
  reaches the filesystem), so the folder cannot be walked.
- The page never calls the book FINAL on its own. FINAL is a human decision,
  recorded by the person who accepts it as the first line of
  `RELEASE_STATUS` in that folder. Anything else — the file missing, empty,
  or saying something else — shows DRAFT, acceptance pending. Every file is
  shown with its size and modified time, so a stale copy is visible.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse

from app.config import get_settings
from app.deps import admin_user
from app.models.user import User
from app.templating import templates

router = APIRouter(prefix="/admin/academy", tags=["admin"])

# key -> (file name relative to academy_dir, media type, shown inline?, label)
FILES: dict[str, tuple[str, str, bool, str]] = {
    "pdf": ("SignalMesh-Trading-Academy.pdf", "application/pdf", True, "Book (PDF)"),
    "source": ("SignalMesh-Trading-Academy-source.zip", "application/zip", False, "Source (zip)"),
    "evidence": ("docs/COMPLETION_EVIDENCE.md", "text/plain; charset=utf-8", True, "Completion evidence"),
    "terminology": ("docs/TERMINOLOGY_AUDIT.md", "text/plain; charset=utf-8", True, "Terminology audit log"),
}
STATUS_FILE = "RELEASE_STATUS"


def _root() -> Path:
    return Path(get_settings().academy_dir)


def release_status(root: Path) -> str:
    """'FINAL' only when RELEASE_STATUS's first line is exactly FINAL; else 'DRAFT'."""
    try:
        first = (root / STATUS_FILE).read_text(encoding="utf-8").splitlines()[0].strip()
    except (OSError, IndexError, UnicodeDecodeError):
        return "DRAFT"
    return "FINAL" if first == "FINAL" else "DRAFT"


def _file_rows(root: Path) -> list[dict]:
    rows = []
    for key, (name, _mt, inline, label) in FILES.items():
        p = root / name
        if p.is_file():
            st = p.stat()
            rows.append({"key": key, "label": label, "name": name, "present": True, "inline": inline,
                         "size_kb": round(st.st_size / 1024, 1),
                         "modified": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")})
        else:
            rows.append({"key": key, "label": label, "name": name, "present": False, "inline": inline})
    return rows


@router.get("")
def academy_page(request: Request, user: User = Depends(admin_user)):
    root = _root()
    rows = _file_rows(root)
    return templates.TemplateResponse(request, "admin/academy.html", {
        "user": user, "active": "academy",
        "installed": root.is_dir(), "status": release_status(root),
        "files": rows, "has_pdf": any(r["key"] == "pdf" and r["present"] for r in rows),
    })


@router.get("/file/{key}")
def academy_file(key: str, user: User = Depends(admin_user)):
    if key not in FILES:
        raise HTTPException(404, "Unknown academy file")
    name, media_type, inline, _label = FILES[key]
    path = _root() / name
    if not path.is_file():
        raise HTTPException(404, "Academy file not installed")
    disposition = "inline" if inline else "attachment"
    return FileResponse(path, media_type=media_type, filename=Path(name).name,
                        content_disposition_type=disposition)

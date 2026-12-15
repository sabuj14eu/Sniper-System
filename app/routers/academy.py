"""TRADING ACADEMY in the admin menu (/admin/academy) — v5.277, portal v5.278.

Read-only. The built book is not in the image: it is placed on the box in
`settings.academy_dir` (mounted read-only by docker-compose) and this router
only SHOWS it. Nothing here writes, dispatches or routes.

The page is a small learning portal with its own top tabs (Overview, Book,
Completion Evidence, Terminology Audit, Source Files, Acceptance & Release);
the admin sidebar keeps one entry.

Rules carried from the book's own process:
- Only a closed list of four file names is served (no path from the request
  ever reaches the filesystem), so the folder cannot be walked.
- Nothing on the page is typed in by hand. Page count is counted in the PDF,
  dates are the files' own, and every acceptance row is READ from
  docs/COMPLETION_EVIDENCE.md. A row the page cannot read says UNKNOWN.
- The page never calls the book FINAL on its own. FINAL is a human decision,
  recorded as the first line of `RELEASE_STATUS` in that folder. If it says
  FINAL while the evidence still lists open tasks, the page says so.
"""
from __future__ import annotations

import hashlib
import html
import re
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from markupsafe import Markup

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

# key, url suffix, icon, label — the portal's top tabs
SECTIONS: list[tuple[str, str, str, str]] = [
    ("overview", "", "🎓", "Academy Overview"),
    ("book", "/book", "📘", "Trading Academy Book"),
    ("evidence", "/evidence", "📝", "Completion Evidence"),
    ("terminology", "/terminology", "📚", "Terminology Audit"),
    ("source", "/source", "📦", "Source Files"),
    ("release", "/release", "✅", "Acceptance & Release Status"),
]


def _root() -> Path:
    return Path(get_settings().academy_dir)


def release_status(root: Path) -> str:
    """'FINAL' only when RELEASE_STATUS's first line is exactly FINAL; else 'DRAFT'."""
    try:
        first = (root / STATUS_FILE).read_text(encoding="utf-8").splitlines()[0].strip()
    except (OSError, IndexError, UnicodeDecodeError):
        return "DRAFT"
    return "FINAL" if first == "FINAL" else "DRAFT"


# --- facts read from the files ----------------------------------------------

@lru_cache(maxsize=8)
def _pdf_facts(path: str, mtime: float, size: int) -> tuple[int | None, str]:
    """(page count, sha256[:12]). Cached per file version (path, mtime, size).
    Pages are the PDF's own page objects; None when they cannot be counted
    (e.g. compressed object streams) — shown as unknown, never guessed."""
    data = Path(path).read_bytes()
    pages = len(re.findall(rb"/Type\s*/Page(?![A-Za-z])", data)) or None
    return pages, hashlib.sha256(data).hexdigest()[:12]


def _stamp(p: Path) -> str:
    return datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _file_info(root: Path, key: str) -> dict:
    name, _mt, inline, label = FILES[key]
    p = root / name
    if not p.is_file():
        return {"key": key, "label": label, "name": name, "present": False, "inline": inline}
    st = p.stat()
    return {"key": key, "label": label, "name": name, "present": True, "inline": inline,
            "size_mb": round(st.st_size / 1_048_576, 1), "size_kb": round(st.st_size / 1024, 1),
            "modified": _stamp(p)}


def _read(root: Path, key: str) -> str | None:
    try:
        return (root / FILES[key][0]).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


_HEADING = re.compile(r"^##\s+(\d+)\.\s+(.+?)\s+[—-]\s+(.+?)\s*$")


def _classify(state: str) -> str:
    s = state.upper()
    if "NOT RUN" in s or "PENDING" in s or "NOT STARTED" in s:
        return "Pending"
    if "OPEN ITEM" in s or "IN PROGRESS" in s or "PARTIAL" in s:
        return "In progress"
    # matched as a pattern: the quoted word is retired platform-wide (services/legend.py)
    if re.search(r"\bPASS(ED)?\b|\bCOMPLETE\b|\bDONE\b", s):
        return "Complete"
    return "Recorded"


def acceptance_rows(evidence: str | None) -> list[dict]:
    """One row per numbered task heading in COMPLETION_EVIDENCE.md, its status
    word derived from the heading's own words; plus the second-reader review
    when the evidence lists it as open. Empty when the file is unreadable."""
    if not evidence:
        return []
    rows = []
    for line in evidence.splitlines():
        m = _HEADING.match(line)
        if m:
            rows.append({"n": m.group(1), "task": m.group(2), "said": m.group(3),
                         "status": _classify(m.group(3))})
    open_lines = [ln for ln in evidence.splitlines() if ln.lstrip("*- ").lower().startswith("open:")]
    if any(re.search(r"second\b.*\breader", ln, re.I) for ln in open_lines):
        rows.append({"n": "", "task": "Second reader review", "said": "listed as open in the evidence",
                     "status": "Pending"})
    return rows


def _edition(evidence: str | None) -> str | None:
    if not evidence:
        return None
    first = evidence.splitlines()[0] if evidence.splitlines() else ""
    m = re.match(r"#\s+.+?\s+[—-]\s+(.+)$", first)
    return m.group(1).strip() if m else None


# --- a small, safe Markdown renderer (escape first, then format) ------------

def _inline(text: str) -> str:
    t = html.escape(text, quote=False)
    t = re.sub(r"`([^`]+)`", r'<code class="px-1 rounded bg-slate-800 text-sky-300">\1</code>', t)
    t = re.sub(r"\*\*([^*]+)\*\*", r'<strong class="text-white">\1</strong>', t)
    return t


def render_md(text: str) -> Markup:
    out: list[str] = []
    para: list[str] = []
    in_list = False
    table: list[list[str]] = []

    def flush_para():
        if para:
            out.append('<p class="mb-3 leading-relaxed">' + " ".join(_inline(x) for x in para) + "</p>")
            para.clear()

    def flush_list():
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    def flush_table():
        if not table:
            return
        head, body = table[0], table[1:]
        h = "".join(f'<th class="text-left font-semibold text-slate-300 px-3 py-2">{_inline(c)}</th>' for c in head)
        rows = "".join("<tr class=\"border-t border-slate-800 align-top\">" +
                       "".join(f'<td class="px-3 py-2">{_inline(c)}</td>' for c in r) + "</tr>" for r in body)
        out.append('<div class="overflow-x-auto mb-4 rounded-xl border border-slate-800">'
                   f'<table class="w-full text-sm"><thead class="bg-slate-900"><tr>{h}</tr></thead>'
                   f"<tbody>{rows}</tbody></table></div>")
        table.clear()

    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("|"):
            flush_para(); flush_list()
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                table.append(cells)
            continue
        flush_table()
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            flush_para(); flush_list()
            lvl = len(m.group(1))
            cls = {1: "text-xl font-bold text-white mt-2 mb-3", 2: "text-lg font-semibold text-white mt-6 mb-2",
                   3: "font-semibold text-white mt-4 mb-2", 4: "font-semibold text-slate-200 mt-3 mb-1"}[lvl]
            out.append(f'<h{lvl + 1} class="{cls}">{_inline(m.group(2))}</h{lvl + 1}>')
            continue
        m = re.match(r"^\s*[*-]\s+(.*)$", line)
        if m:
            flush_para()
            if not in_list:
                out.append('<ul class="list-disc pl-5 mb-3 space-y-1">')
                in_list = True
            out.append(f"<li>{_inline(m.group(1))}</li>")
            continue
        if not line.strip():
            flush_para(); flush_list()
            continue
        if in_list and raw.startswith("  "):
            out[-1] = out[-1][:-5] + " " + _inline(line.strip()) + "</li>"
            continue
        flush_list()
        para.append(line.strip())
    flush_para(); flush_list(); flush_table()
    return Markup("\n".join(out))


# --- pages -------------------------------------------------------------------

def _context(request: Request, user: User, section: str) -> dict:
    root = _root()
    installed = root.is_dir()
    files = {k: _file_info(root, k) for k in FILES}
    pdf = files["pdf"]
    pages = fingerprint = None
    if pdf["present"]:
        p = root / FILES["pdf"][0]
        st = p.stat()
        try:
            pages, fingerprint = _pdf_facts(str(p), st.st_mtime, st.st_size)
        except OSError:
            pages = fingerprint = None
    evidence = _read(root, "evidence") if files["evidence"]["present"] else None
    rows = acceptance_rows(evidence)
    status = release_status(root)
    open_rows = [r for r in rows if r["status"] != "Complete" and r["status"] != "Recorded"]
    return {
        "user": user, "active": "academy", "section": section, "sections": SECTIONS,
        "section_label": next(lbl for k, _u, _i, lbl in SECTIONS if k == section),
        "installed": installed, "status": status, "files": files,
        "pages": pages, "fingerprint": fingerprint, "edition": _edition(evidence),
        "rows": rows, "open_rows": open_rows,
        "final_with_open": status == "FINAL" and bool(open_rows),
    }


def _render(request: Request, user: User, section: str, **extra):
    ctx = _context(request, user, section)
    ctx.update(extra)
    return templates.TemplateResponse(request, "admin/academy.html", ctx)


@router.get("")
def academy_overview(request: Request, user: User = Depends(admin_user)):
    return _render(request, user, "overview")


@router.get("/book")
def academy_book(request: Request, user: User = Depends(admin_user)):
    return _render(request, user, "book")


@router.get("/evidence")
def academy_evidence(request: Request, user: User = Depends(admin_user)):
    text = _read(_root(), "evidence")
    return _render(request, user, "evidence", doc=render_md(text) if text else None)


@router.get("/terminology")
def academy_terminology(request: Request, user: User = Depends(admin_user)):
    text = _read(_root(), "terminology")
    return _render(request, user, "terminology", doc=render_md(text) if text else None)


@router.get("/source")
def academy_source(request: Request, user: User = Depends(admin_user)):
    return _render(request, user, "source")


@router.get("/release")
def academy_release(request: Request, user: User = Depends(admin_user)):
    return _render(request, user, "release")


@router.get("/file/{key}")
def academy_file(key: str, download: int = 0, user: User = Depends(admin_user)):
    if key not in FILES:
        raise HTTPException(404, "Unknown academy file")
    name, media_type, inline, _label = FILES[key]
    path = _root() / name
    if not path.is_file():
        raise HTTPException(404, "Academy file not installed")
    disposition = "inline" if inline and not download else "attachment"
    resp = FileResponse(path, media_type=media_type, filename=Path(name).name,
                        content_disposition_type=disposition)
    if key == "pdf" and disposition == "inline":
        # The Book tab shows this PDF in a frame on OUR page. The app-wide
        # X-Frame-Options: DENY (main.security_headers, setdefault) made every
        # browser refuse it. Only this one response relaxes to same-origin;
        # every other page and file keeps DENY.
        resp.headers["X-Frame-Options"] = "SAMEORIGIN"
        resp.headers["Content-Security-Policy"] = "frame-ancestors 'self'"
    return resp

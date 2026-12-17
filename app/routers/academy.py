"""TRADING ACADEMY in the admin menu (/admin/academy) — v5.277, portal v5.278, practice v5.287.

Read-only. The built book is not in the image: it is placed on the box in
`settings.academy_dir` (mounted read-only by docker-compose) and this router
only SHOWS it. Nothing here writes, dispatches or routes.

The page is a small learning portal with its own top tabs (Overview, Book,
Completion Evidence, Terminology Audit, Source Files, Acceptance & Release);
the admin sidebar keeps one entry. Practice (5.287) shows the book's own
question bank one question at a time; the answer is not in the page until it
is asked for, and nothing about the reader's answers is stored on the server.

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
import json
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
    ("practice", "/practice", "🧪", "Practice Questions"),
    ("release", "/release", "✅", "Acceptance & Release Status"),
]

# Practice (5.287): read, never served raw. Fixed names; nothing from the request reaches a path.
BANK_FILE = "exercises/question_bank.json"
CHART_FILE = "exercises/chart_data.json"
PRACTICE_SECTIONS: dict[str, str] = {   # the bank's own note names the five sections
    "A": "Practical situations and calculations",
    "B": "Candles read in context",
    "C": "Chart reading (simulated charts)",
    "D": "The rule-set matrix",
    "E": "Smart Money Concepts (simulated charts)",
}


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


# --- practice (5.287) ---------------------------------------------------------

def _valid_question(q: object) -> bool:
    if not isinstance(q, dict):
        return False
    opts, ai = q.get("options"), q.get("answer_index")
    return (isinstance(q.get("id"), str) and q.get("section") in PRACTICE_SECTIONS
            and isinstance(q.get("question"), str) and isinstance(opts, list) and len(opts) >= 2
            and all(isinstance(o, str) for o in opts) and isinstance(ai, int) and not isinstance(ai, bool)
            and 0 <= ai < len(opts) and isinstance(q.get("explanation", ""), str)
            and (q.get("chart") is None or isinstance(q.get("chart"), str)))


@lru_cache(maxsize=4)
def _bank(path: str, mtime: float, size: int) -> tuple[tuple[dict, ...], int]:
    """(valid questions in file order, number skipped). A question that does not
    have the bank's shape is skipped and counted, never repaired or guessed."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    raw = data.get("questions") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        raise ValueError("no question list")
    good = tuple(q for q in raw if _valid_question(q))
    return good, len(raw) - len(good)


@lru_cache(maxsize=4)
def _charts(path: str, mtime: float, size: int) -> dict[str, list[dict]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out: dict[str, list[dict]] = {}
    for s in data.get("series", []) if isinstance(data, dict) else []:
        bars = s.get("bars") if isinstance(s, dict) else None
        if isinstance(s.get("id") if isinstance(s, dict) else None, str) and isinstance(bars, list):
            ok = [b for b in bars if isinstance(b, dict)
                  and all(isinstance(b.get(k), (int, float)) and not isinstance(b.get(k), bool) for k in "ohlc")]
            if ok and len(ok) == len(bars):
                out[s["id"]] = ok
    return out


def _cached(root: Path, name: str, loader):
    p = root / name
    try:
        st = p.stat()
        return loader(str(p), st.st_mtime, st.st_size)
    except (OSError, ValueError, UnicodeDecodeError, AttributeError):
        return None


def chart_svg(bars: list[dict]) -> Markup:
    """A plain candlestick drawing of SIMULATED bars. Only numbers reach the SVG."""
    n = len(bars)
    W, H, pad_l, pad_r, pad_t, pad_b = 900, 320, 8, 70, 10, 10
    hi, lo = max(b["h"] for b in bars), min(b["l"] for b in bars)
    span = (hi - lo) or 1.0
    step = (W - pad_l - pad_r) / max(n, 1)
    bw = max(1.0, step * 0.6)

    def y(v: float) -> float:
        return pad_t + (hi - v) / span * (H - pad_t - pad_b)

    parts = [f'<svg viewBox="0 0 {W} {H}" class="w-full h-auto" role="img" '
             f'aria-label="Simulated candlestick chart, {n} bars">',
             f'<rect x="0" y="0" width="{W}" height="{H}" fill="#020617"/>']
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        v = hi - frac * span
        yy = y(v)
        parts.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{W - pad_r}" y2="{yy:.1f}" stroke="#1e293b" stroke-width="1"/>')
        parts.append(f'<text x="{W - pad_r + 6}" y="{yy + 4:.1f}" fill="#94a3b8" font-size="12">{v:.2f}</text>')
    for i, b in enumerate(bars):
        x = pad_l + i * step + step / 2
        up = b["c"] >= b["o"]
        col = "#26a69a" if up else "#ef5350"
        top, bot = y(max(b["o"], b["c"])), y(min(b["o"], b["c"]))
        parts.append(f'<line x1="{x:.1f}" y1="{y(b["h"]):.1f}" x2="{x:.1f}" y2="{y(b["l"]):.1f}" stroke="{col}" stroke-width="1"/>')
        parts.append(f'<rect x="{x - bw / 2:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{max(bot - top, 1.0):.1f}" fill="{col}"/>')
    parts.append("</svg>")
    return Markup("".join(parts))


def practice_view(root: Path, section: str, qid: str | None, pick: int | None, reveal: bool) -> dict:
    """Everything the Practice tab shows. The answer and explanation are only in
    the result when the reader has picked an option or asked to see the answer."""
    bank = _cached(root, BANK_FILE, _bank)
    if bank is None:
        return {"practice_ok": False}
    questions, skipped = bank
    sec = section if section in PRACTICE_SECTIONS else "A"
    pool = [q for q in questions if q["section"] == sec]
    counts = {k: sum(1 for q in questions if q["section"] == k) for k in PRACTICE_SECTIONS}
    view = {"practice_ok": True, "p_sections": PRACTICE_SECTIONS, "p_counts": counts, "p_section": sec,
            "p_total": len(questions), "p_skipped": skipped, "p_q": None}
    if not pool:
        return view
    idx = next((i for i, q in enumerate(pool) if q["id"] == qid), 0)
    q = pool[idx]
    answered = pick is not None and 0 <= pick < len(q["options"])
    show = answered or reveal
    chart = None
    if q.get("chart"):
        charts = _cached(root, CHART_FILE, _charts)
        bars = charts.get(q["chart"]) if charts else None
        chart = {"id": q["chart"], "svg": chart_svg(bars) if bars else None}
    view.update({
        "p_q": {"id": q["id"], "question": q["question"], "options": q["options"],
                "difficulty": q.get("difficulty"), "chart": chart},
        "p_pos": idx + 1, "p_len": len(pool),
        "p_prev": pool[idx - 1]["id"] if idx > 0 else None,
        "p_next": pool[idx + 1]["id"] if idx + 1 < len(pool) else None,
        "p_pick": pick if answered else None,
        "p_show": show,
        "p_answer_index": q["answer_index"] if show else None,
        "p_explanation": q.get("explanation", "") if show else None,
        "p_correct": (pick == q["answer_index"]) if answered else None,
    })
    return view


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


@router.get("/practice")
def academy_practice(request: Request, section: str = "A", q: str | None = None, pick: int | None = None,
                     reveal: int = 0, user: User = Depends(admin_user)):
    return _render(request, user, "practice", **practice_view(_root(), section, q, pick, bool(reveal)))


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

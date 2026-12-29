"""Public marketing site: home, features, pricing, performance, FAQ, docs,
changelog, contact, blog, status page, legal."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import optional_user
from app.models.billing import Plan, ReferralClick
from app.models.platform import CMSPost, Ticket, TicketMessage
from app.models.trading import Signal
from app.models.user import User
from app.templating import templates

router = APIRouter(tags=["public"])


def page(request: Request, name: str, user: User | None, **ctx):
    return templates.TemplateResponse(request, f"public/{name}.html", {"user": user, **ctx})


@router.get("/")
def home(request: Request, ref: str = "", db: Session = Depends(get_db), user=Depends(optional_user)):
    if ref:
        db.add(ReferralClick(referral_code=ref, ip=request.client.host if request.client else ""))
        db.commit()
    banners = db.query(CMSPost).filter_by(type="banner", published=True).all()
    announcements = db.query(CMSPost).filter_by(type="announcement", published=True).order_by(CMSPost.id.desc()).limit(3).all()
    return page(request, "home", user, banners=banners, announcements=announcements, ref=ref)


@router.get("/features")
def features(request: Request, user=Depends(optional_user)):
    return page(request, "features", user)


@router.get("/pricing")
def pricing(request: Request, db: Session = Depends(get_db), user=Depends(optional_user)):
    plans = db.query(Plan).filter_by(is_public=True).order_by(Plan.sort_order).all()
    return page(request, "pricing", user, plans=plans)


@router.get("/performance")
def performance(request: Request, db: Session = Depends(get_db), user=Depends(optional_user)):
    signals = db.query(Signal).order_by(Signal.created_at.desc()).limit(20).all()
    total = db.query(Signal).count()
    approved = db.query(Signal).filter(Signal.status.in_(["approved", "executed"])).count()
    return page(request, "performance", user, signals=signals, total=total, approved=approved)


@router.get("/faq")
def faq(request: Request, db: Session = Depends(get_db), user=Depends(optional_user)):
    items = db.query(CMSPost).filter_by(type="faq", published=True).all()
    return page(request, "faq", user, items=items)


@router.get("/docs-site")
def documentation(request: Request, db: Session = Depends(get_db), user=Depends(optional_user)):
    docs = db.query(CMSPost).filter(CMSPost.type.in_(["documentation", "tutorial"]), CMSPost.published).all()
    return page(request, "documentation", user, docs=docs)


@router.get("/changelog")
def changelog(request: Request, db: Session = Depends(get_db), user=Depends(optional_user)):
    notes = db.query(CMSPost).filter_by(type="changelog", published=True).order_by(CMSPost.id.desc()).all()
    return page(request, "changelog", user, notes=notes)


@router.get("/blog")
def blog(request: Request, db: Session = Depends(get_db), user=Depends(optional_user)):
    posts = (
        db.query(CMSPost)
        .filter(CMSPost.type.in_(["blog", "news"]), CMSPost.published)
        .order_by(CMSPost.id.desc())
        .all()
    )
    return page(request, "blog", user, posts=posts)


@router.get("/blog/{slug}")
def blog_post(slug: str, request: Request, db: Session = Depends(get_db), user=Depends(optional_user)):
    post = db.query(CMSPost).filter_by(slug=slug, published=True).first()
    return page(request, "blog_post", user, post=post)


@router.get("/status")
def status_page(request: Request, db: Session = Depends(get_db), user=Depends(optional_user)):
    # UI-01 (v5.239): the page shows judged rows — a reported heartbeat
    # inside a staleness window, or STALE / UNKNOWN — never the stored word.
    from app.services import public_status

    return page(request, "status", user, **public_status.build(db))


@router.get("/contact")
def contact(request: Request, user=Depends(optional_user)):
    return page(request, "contact", user, sent=False)


@router.post("/contact")
def contact_post(
    request: Request,
    name: str = Form(""),
    email: str = Form(""),
    message: str = Form(...),
    db: Session = Depends(get_db),
    user=Depends(optional_user),
):
    label = name or email or "anonymous"
    ticket = Ticket(user_id=user.id if user else None, subject=f"Contact form: {label}", category="support")
    db.add(ticket)
    db.flush()
    db.add(TicketMessage(ticket_id=ticket.id, author_id=user.id if user else None, body=message))
    db.commit()
    return page(request, "contact", user, sent=True)


LEGAL_PAGES = {
    "terms": "Terms of Service",
    "privacy": "Privacy Policy",
    "risk-disclaimer": "Risk Disclaimer",
    "cookies": "Cookie Policy",
    "gdpr": "GDPR",
}


@router.get("/legal/{doc}")
def legal(doc: str, request: Request, db: Session = Depends(get_db), user=Depends(optional_user)):
    title = LEGAL_PAGES.get(doc, "Legal")
    post = db.query(CMSPost).filter_by(slug=f"legal-{doc}", published=True).first()
    return page(request, "legal", user, title=title, post=post, doc=doc)


@router.get("/downloads")
def downloads_public(request: Request, user=Depends(optional_user)):
    return page(request, "downloads", user)


# --- agent file downloads (v4.40) ------------------------------------------
# Browser downloads onto the Windows box cost three round-trips in one day
# (wrong filename, HTML saved as .py). So the platform serves the agent
# files itself, AND serves the SHA-256 of exactly the bytes it serves, so
# a one-command updater can fetch + verify and REFUSE on mismatch instead
# of deploying a corrupted file. The hash is computed from the file at
# request time — it can never drift from the download it describes.
# Filename on disk (repo) -> URL name. Only files committed to this repo
# are served; nothing is fetched or generated.
_AGENT_FILES = {
    "mt5-reporter.py": ("agents/mt5_reporter/mt5_reporter.py",
                        "mt5_reporter.py"),
    # The read-only MT5-against-platform comparison (audit acceptance
    # criterion 1). It sits beside the reporter on the Windows box, imports
    # it, and reaches the box the way the reporter does. No secret in it.
    "mt5-compare.py": ("agents/mt5_reporter/mt5_compare.py", "mt5_compare.py"),
    # v5.244 — the candle window repair's Windows half: reads MT5 like the
    # comparison, POSTs the window to /api/v1/market/candles/repair. Dry run
    # unless --apply --yes --actor --backup-file. No secret in it.
    "mt5-repair.py": ("agents/mt5_reporter/mt5_repair.py", "mt5_repair.py"),
    # v5.284 — the fill tool: adds the bars MT5 holds and the platform does not, through the reporter's own
    # route with `only_missing`. It cannot overwrite a held bar. Dry run unless --apply --yes. No secret in it.
    "mt5-fill.py": ("agents/mt5_reporter/mt5_fill.py", "mt5_fill.py"),
    # MT5 calendar ACTUALS: the Python half (CSV -> platform) and the MQL5 Service that writes the CSV. Neither
    # holds a secret; the MQL5 file makes no network call and trades nothing.
    "mt5-calendar-push.py": ("agents/mt5_reporter/mt5_calendar_push.py", "mt5_calendar_push.py"),
    "BBCalendarExport.mq5": ("agents/mt5_reporter/mql5/BBCalendarExport.mq5", "BBCalendarExport.mq5"),
    "sniper-executor.py": ("agents/sniper_executor/sniper_executor.py",
                           "sniper_executor.py"),
    # v5.227 — the second server's backup pull. The Windows box has no checkout;
    # a file reaches it the way the reporter does (the bot side, 24 Nov), and its
    # prepare block compares these bytes with the hash served beside them. The
    # script holds no secret: the address and the key's path are parameters.
    "offsite-pull.ps1": ("scripts/offsite_pull.ps1", "offsite_pull.ps1"),
    # v5.306 — the Trading Terminal's execution service and its acceptance run (`tt_accept.py`: the real-MetaTrader
    # test, read-only by construction unless the broker reports a DEMO account and the words are typed). The Windows
    # box has no checkout, so they reach it this way, each beside its hash. None holds a secret: the token, the key
    # and the password are typed or made ON that box and never leave it.
    "tt-bridge.py": ("agents/terminal_bridge/tt_bridge.py", "tt_bridge.py"),
    "tt-bridge-core.py": ("agents/terminal_bridge/tt_bridge_core.py", "tt_bridge_core.py"),
    "tt-fake-mt5.py": ("agents/terminal_bridge/fake_mt5.py", "fake_mt5.py"),
    "tt-accept.py": ("agents/terminal_bridge/tt_accept.py", "tt_accept.py"),
    "tt-requirements.txt": ("agents/terminal_bridge/requirements.txt", "requirements.txt"),
}
TT_AGENT_FILES = tuple(k for k in _AGENT_FILES if k.startswith("tt-"))


def _agent_path(url_name: str):
    """(path, disk_name, error). The error is served as PLAIN TEXT with
    the 404 — never the styled HTML error page, because the consumer is
    a script, and a script that saves an HTML body as a .py file is the
    exact failure this whole endpoint family exists to end."""
    from pathlib import Path

    rel, disk_name = _AGENT_FILES[url_name]
    path = Path(__file__).resolve().parents[2] / rel
    if not path.exists():
        return None, disk_name, (
            f"{disk_name} is not bundled in this build. The bot box sends "
            f"the file through the relay, it gets committed to the platform "
            f"repo under agents/, and this URL serves it from then on — "
            f"the platform never serves a file it has not versioned.")
    return path, disk_name, ""


def _agent_file(url_name: str):
    from fastapi.responses import FileResponse, PlainTextResponse

    path, disk_name, error = _agent_path(url_name)
    if error:
        return PlainTextResponse(error + "\n", status_code=404)
    media = "text/plain" if disk_name.endswith((".ps1", ".mq5", ".txt")) else "text/x-python"
    return FileResponse(path, media_type=media, filename=disk_name)


def _agent_sha256(url_name: str):
    import hashlib

    from fastapi.responses import PlainTextResponse

    path, _, error = _agent_path(url_name)
    if error:
        return PlainTextResponse(error + "\n", status_code=404)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return PlainTextResponse(digest + "\n")


def _serve_tt(name: str):
    # one pair of routes per file, made here so that a file added to the table above cannot be forgotten below
    router.add_api_route("/downloads/" + name, lambda: _agent_file(name), methods=["GET"], include_in_schema=False,
                         name="download_" + name.replace("-", "_").replace(".", "_"))
    router.add_api_route("/downloads/" + name + ".sha256", lambda: _agent_sha256(name), methods=["GET"], include_in_schema=False,
                         name="download_" + name.replace("-", "_").replace(".", "_") + "_sha256")


for _tt_name in TT_AGENT_FILES:
    _serve_tt(_tt_name)


@router.get("/downloads/mt5-reporter.py")
def download_reporter():
    """The MT5 reporter agent, served by the platform itself so VPS setup
    never needs GitHub access. Contains no secrets (config via env vars)."""
    return _agent_file("mt5-reporter.py")


@router.get("/downloads/mt5-reporter.py.sha256")
def download_reporter_sha256():
    return _agent_sha256("mt5-reporter.py")


@router.get("/downloads/mt5-compare.py")
def download_compare():
    """`agents/mt5_reporter/mt5_compare.py`: reads MT5, GETs the platform,
    compares. Read-only on both sides."""
    return _agent_file("mt5-compare.py")


@router.get("/downloads/mt5-compare.py.sha256")
def download_compare_sha256():
    return _agent_sha256("mt5-compare.py")


@router.get("/downloads/mt5-calendar-push.py")
def download_calendar_push():
    """`agents/mt5_reporter/mt5_calendar_push.py`: reads the calendar CSV the MQL5 service wrote and POSTs it
    to /api/v1/calendar/mt5-actuals. Never touches MT5."""
    return _agent_file("mt5-calendar-push.py")


@router.get("/downloads/mt5-calendar-push.py.sha256")
def download_calendar_push_sha256():
    return _agent_sha256("mt5-calendar-push.py")


@router.get("/downloads/BBCalendarExport.mq5")
def download_calendar_export():
    """`agents/mt5_reporter/mql5/BBCalendarExport.mq5`: the MQL5 Service that writes the calendar CSV."""
    return _agent_file("BBCalendarExport.mq5")


@router.get("/downloads/BBCalendarExport.mq5.sha256")
def download_calendar_export_sha256():
    return _agent_sha256("BBCalendarExport.mq5")


@router.get("/downloads/mt5-repair.py")
def download_repair():
    """`agents/mt5_reporter/mt5_repair.py`: reads MT5 (read-only calls), sends
    one window per series to the repair route. Dry run by default."""
    return _agent_file("mt5-repair.py")


@router.get("/downloads/mt5-repair.py.sha256")
def download_repair_sha256():
    return _agent_sha256("mt5-repair.py")


@router.get("/downloads/mt5-fill.py")
def download_fill():
    """`agents/mt5_reporter/mt5_fill.py`: reads MT5 (read-only calls) and adds
    to the platform only the bars it does not hold. Dry run by default."""
    return _agent_file("mt5-fill.py")


@router.get("/downloads/mt5-fill.py.sha256")
def download_fill_sha256():
    return _agent_sha256("mt5-fill.py")


@router.get("/downloads/sniper-executor.py")
def download_executor():
    """The bridge/executor for the bot box's one-command updater. 404s
    honestly until the file is committed under agents/sniper_executor/."""
    return _agent_file("sniper-executor.py")


@router.get("/downloads/sniper-executor.py.sha256")
def download_executor_sha256():
    return _agent_sha256("sniper-executor.py")


@router.get("/downloads/offsite-pull.ps1")
def download_offsite_pull():
    """The Windows box's backup pull (`scripts/offsite_pull.ps1`), plain ASCII.
    It can do nothing without a key that the Linux box ties to one program."""
    return _agent_file("offsite-pull.ps1")


@router.get("/downloads/offsite-pull.ps1.sha256")
def download_offsite_pull_sha256():
    return _agent_sha256("offsite-pull.ps1")

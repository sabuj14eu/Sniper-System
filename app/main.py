from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.deps import LoginRequired, login_redirect_handler
from app.routers import (
    account_misc,
    accounts,
    admin,
    api_v1,
    auth,
    billing,
    dashboard,
    public,
    settings_bot,
    trading,
    webhooks,
)
from app.templating import templates

app = FastAPI(
    title="Brother Bot Platform",
    version="1.0.0",
    docs_url="/api/docs" if not get_settings().is_production else None,
)

init_db()

app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")
app.add_exception_handler(LoginRequired, login_redirect_handler)


@app.middleware("http")
async def maintenance_gate(request: Request, call_next):
    """Super-admin maintenance mode: public + admin + webhooks stay reachable."""
    path = request.url.path
    exempt = path.startswith(("/admin", "/login", "/logout", "/static", "/webhooks", "/api/"))
    if not exempt:
        from app.models.platform import SystemSetting

        db = SessionLocal()
        try:
            row = db.query(SystemSetting).filter_by(key="maintenance_mode").first()
            if row and row.value == "on":
                return HTMLResponse(
                    "<h1 style='font-family:sans-serif;text-align:center;margin-top:20vh'>"
                    "🔧 Brother Bot is under maintenance</h1>"
                    "<p style='text-align:center;font-family:sans-serif'>We'll be back shortly.</p>",
                    status_code=503,
                )
        finally:
            db.close()
    return await call_next(request)


for module in (public, auth, dashboard, accounts, settings_bot, trading,
               billing, account_misc, admin, api_v1, webhooks):
    app.include_router(module.router)


@app.exception_handler(404)
async def not_found(request: Request, exc):
    if request.url.path.startswith(("/api/", "/webhooks/")):
        from fastapi.responses import JSONResponse

        return JSONResponse({"detail": "Not found"}, status_code=404)
    return templates.TemplateResponse(request, "public/404.html", {"user": None}, status_code=404)


@app.get("/healthz")
def healthz():
    # Liveness only. Iron Rule 5: a 200 here proves the process is up, nothing more.
    return {"ok": True}

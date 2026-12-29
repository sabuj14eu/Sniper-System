#!/usr/bin/env python3
"""Page timing — measure every dashboard GET page IN-PROCESS against the
real database, as a super-admin, and print the slow ones (v5.128).

Why: /evidence and /hits read 504 Gateway Time-out on the box while every
test passed, because the test database is small and the box's is not. A
page that is slow is found by measuring it where the data is, never by
reading the code. This script runs inside the app container:

    docker compose exec -T app python -m scripts.page_timing
    docker compose exec -T app python -m scripts.page_timing --limit 30   # seconds per page, default 90

READ-ONLY: GET pages only, no sweeper, no login (the auth dependency is
overridden with the first super-admin row for this process alone). Prints
one line per page: seconds, status, path — sorted slowest first — and a
verdict per the gateway's 60 s cut. Exit code 0 always; the table is the
finding.
"""
from __future__ import annotations

import argparse
import os
import sys
import time

os.environ.setdefault("BB_SWEEPER_ENABLED", "false")
os.environ.setdefault("BB_COT_PULL_IN_APP", "false")

SKIP_PREFIXES = ("/api/", "/webhooks", "/static", "/healthz", "/readyz", "/login", "/logout",
                 "/register", "/verify", "/reset", "/docs", "/redoc", "/openapi")
EXTRA = ["/desk?symbol=GOLD", "/desk?symbol=LTC", "/desk?symbol=BTC", "/news?symbol=GOLD",
         "/external?symbol=GOLD", "/hits?days=30", "/v7?days=30",
         # v5.255 — the desk is three pages; `view=full` is the old single page, kept so that before and after
         # are measured on the SAME box in the SAME run (the 6 Dec "before" was 14 s GOLD, 62 s BTC).
         "/desk/context?symbol=GOLD", "/desk/evidence?symbol=GOLD", "/desk?view=full&symbol=GOLD",
         "/desk/context?symbol=BTC", "/desk/evidence?symbol=BTC", "/desk?view=full&symbol=BTC"]
GATEWAY_S = 60.0


class _Found:
    """A page as `pages` reads it: its full path and its methods."""

    def __init__(self, path, methods):
        self.path, self.methods = path, methods


def _walk(routes):
    """Newer FastAPI keeps included routers as wrappers whose full-path
    routes are `effective_candidates`; older ones flatten into app.routes.
    Walk both so every page is found, however it was mounted."""
    for r in routes:
        ec = getattr(r, "effective_candidates", None)
        if ec is not None:
            ec = ec() if callable(ec) else ec
            yield from _walk(list(ec))
            continue
        orig = getattr(r, "original_route", None)
        if orig is not None and not hasattr(r, "path"):
            # 5.306 — FastAPI 0.170 hands back a CANDIDATE: the route is inside it (`original_route`) and the full
            # path, with the prefix given at include time, is `compiled_path[1]`. Read as a route it had no path and
            # no methods, so every page of every included router was dropped WITHOUT A WORD and the tool timed 14
            # addresses of about 190. Found 29 Dec 2026 by reading the one standing failure instead of living with it.
            cp = getattr(r, "compiled_path", None)
            full = cp[1] if isinstance(cp, (tuple, list)) and len(cp) > 1 and isinstance(cp[1], str) else getattr(orig, "path", "")
            yield _Found(full, getattr(orig, "methods", None))
            continue
        sub = getattr(r, "routes", None)
        if sub and not getattr(r, "path", None):
            yield from _walk(sub)
        else:
            yield r


def pages(app) -> list[str]:
    out = []
    for r in _walk(app.routes):
        path = getattr(r, "path", "")
        methods = getattr(r, "methods", None) or set()
        if "GET" not in methods or "{" in path or path.startswith(SKIP_PREFIXES) or path == "/":
            continue
        out.append(path)
    return sorted(set(out)) + EXTRA


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=float, default=90.0, help="seconds to allow a page before giving up on it")
    ap.add_argument("--only", default="", help="comma-separated path prefixes to time (default: every page)")
    ap.add_argument("--profile", default="", help="ONE page path: render it once under cProfile and print the "
                                                  "hottest app functions by cumulative time (where the seconds go)")
    ap.add_argument("--top", type=int, default=30, help="rows to print with --profile")
    a = ap.parse_args(argv)

    from fastapi.testclient import TestClient

    from app import deps
    from app.database import SessionLocal
    from app.main import app
    from app.models.user import User

    db = SessionLocal()
    try:
        admin = (db.query(User).filter(User.role == "superadmin").order_by(User.id.asc()).first()
                 or db.query(User).filter(User.role == "admin").order_by(User.id.asc()).first())
        if admin is None:
            print("REFUSED: no admin user in this database — nothing to time pages as")
            return 0
        uid = admin.id
    finally:
        db.close()

    def _as_admin():
        d = SessionLocal()
        try:
            return d.get(User, uid)
        finally:
            d.close()

    app.dependency_overrides[deps.current_user] = _as_admin
    app.dependency_overrides[deps.optional_user] = _as_admin
    try:
        client = TestClient(app, raise_server_exceptions=False)   # no context manager: no lifespan, no sweeper
        if a.profile:
            return _profile(client, a.profile, a.top, a.limit)
        return _time_all(client, app, a)
    finally:                                     # the override lives for this process' run only
        app.dependency_overrides.pop(deps.current_user, None)
        app.dependency_overrides.pop(deps.optional_user, None)


def _time_all(client, app, a) -> int:
    todo = [p for p in pages(app) if not a.only or p.startswith(tuple(a.only.split(",")))]
    rows = []
    print(f"timing {len(todo)} pages as the admin user · gateway cut {GATEWAY_S:.0f}s · per-page limit {a.limit:.0f}s", flush=True)
    for path in todo:
        t = time.perf_counter()
        try:
            r = client.get(path, timeout=a.limit)
            code = r.status_code
        except Exception as exc:                 # noqa: BLE001 — a timeout IS the finding
            code = f"{type(exc).__name__}"
        secs = time.perf_counter() - t
        rows.append((secs, code, path))
        print(f"  {secs:7.1f}s  {code!s:>5}  {path}", flush=True)
    rows.sort(reverse=True)
    print("\nSLOWEST FIRST")
    for secs, code, path in rows:
        verdict = ("504 AT THE GATEWAY" if secs >= GATEWAY_S else
                   "AT RISK (>20s: four workers and one slow DB make this a 504)" if secs >= 20 else
                   "slow" if secs >= 5 else "")
        bad = "" if str(code) == "200" else f"  <- status {code}"
        print(f"  {secs:7.1f}s  {code!s:>5}  {path}  {verdict}{bad}")
    worst = [r for r in rows if r[0] >= 20 or str(r[1]) != "200"]
    print(f"\n{len(worst)} page(s) need attention; {len(rows) - len(worst)} answer in under 20 s with 200.")
    return 0


def _profile(client, path: str, top: int, limit: float) -> int:
    """Where do the seconds go? One render under cProfile; rows limited to
    this repository's own files (app/, scripts/) so the SQL driver's noise
    does not bury the service that asked for the rows. Read-only."""
    import cProfile
    import io
    import pstats

    pr = cProfile.Profile()
    t = time.perf_counter()
    pr.enable()
    try:
        r = client.get(path, timeout=limit)
        code = r.status_code
    except Exception as exc:                     # noqa: BLE001
        code = type(exc).__name__
    finally:
        pr.disable()
    secs = time.perf_counter() - t
    print(f"{path} -> {code} in {secs:.1f}s · hottest repository functions by cumulative time:")
    buf = io.StringIO()
    st = pstats.Stats(pr, stream=buf).sort_stats("cumulative")
    st.print_stats(r"(app|scripts)[/\\]", top)
    for line in buf.getvalue().splitlines():
        if "/app/" in line or "/scripts/" in line or line.strip().startswith(("ncalls", "Ordered")):
            print("  " + line.replace("/home/user/Sniper-System/", "").replace("/app/app/", "app/"))
    print("\nread it top-down: the first app row is the page; the first SERVICE row under it that holds most of"
          " the seconds is the one to move off the request path (snapshot) or to query in one read instead of many.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

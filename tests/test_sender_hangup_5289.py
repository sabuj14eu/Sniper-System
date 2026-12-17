"""v5.289 — a sender that hangs up before its body arrives is ONE log line, not a Traceback.

Read on the box on 17 Dec 2026 (blocks R1 and R2): the six "Traceback" lines of the app's last 24 hours were one
moment, 15:17:10 UTC — the metal EA's and the crypto EA's posts each cut by their sender while the platform was
still reading the body (`starlette.requests.ClientDisconnect` at `await request.json()`). Nothing of the
platform's was at fault and nothing was stored, yet the log said "Exception in ASGI application" twice, and a
count of Tracebacks is what a reader of the box looks at first. These tests pin: the hang-up is named in ONE
warning with its method and path, no exception leaves the app, and a real fault is still a fault."""
from __future__ import annotations

import asyncio
import logging

import pytest

from tests.test_metal_analysis_5105 import H


def _post_and_hang_up(path: str) -> list:
    """POST `path` with the door's secret, then hang up before one byte of the body is sent."""
    from app.main import app

    sent: list = []

    async def receive():
        return {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)

    headers = [(k.lower().encode(), v.encode()) for k, v in H.items()] + [(b"content-type", b"application/json"), (b"content-length", b"64")]
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http",
             "path": path, "raw_path": path.encode(), "query_string": b"", "root_path": "", "headers": headers,
             "client": ("127.0.0.1", 50000), "server": ("testserver", 80)}
    asyncio.run(app(scope, receive, send))
    return sent


@pytest.mark.parametrize("path", ["/webhooks/metal/telemetry", "/webhooks/crypto/telemetry"])
def test_a_hang_up_is_one_warning_and_no_exception(path, caplog):
    with caplog.at_level(logging.WARNING, logger="brotherbot.hangup"):
        _post_and_hang_up(path)                                    # before the fix this raised ClientDisconnect out of the app
    lines = [r.getMessage() for r in caplog.records if r.name == "brotherbot.hangup"]
    assert len(lines) == 1, lines
    assert "POST" in lines[0] and path in lines[0] and "HUNG UP" in lines[0]


def test_a_real_fault_is_still_a_fault():
    """Only the sender's hang-up is renamed. Any other exception still leaves the app as before."""
    from starlette.requests import ClientDisconnect

    from app.main import app

    assert ClientDisconnect in app.exception_handlers
    assert Exception not in app.exception_handlers and 500 not in app.exception_handlers

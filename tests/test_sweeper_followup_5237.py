"""v5.237 — what the first paste after 5.236 showed (1 Dec, 14:02 UTC): the site healthy, and two faults of ours.

- Docker called the sweeper "unhealthy": the image's health check asks port 8000, and the sweeper serves none.
  A check that can only fail is switched off for that service.
- The sweep's memory reading blamed `live_opps.sweep` for +271 MB while a background snapshot thread
  (evidence-lab, 545 s) was computing in the same process. A gain now names the background threads alive with it.
- One SWEEP MEMORY line a sweep in the sweeper's own log, so a trend can be read without a release.
"""
import logging
import threading
from pathlib import Path

import pytest
import yaml

from app import sweeper_proc as P
from app.services import sweeper

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _schema(client):
    """The session's database is built by the `client` fixture."""


def test_the_sweeper_service_has_no_health_check_that_can_only_fail():
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]
    assert services["sweeper"]["healthcheck"] == {"disable": True}
    assert "healthcheck" not in services["app"]              # the web service keeps the image's own /readyz check


def test_a_memory_gain_names_the_background_thread_that_was_running():
    hold = threading.Event()

    def hog():
        blob = [bytearray(1024) for _ in range(30000)]       # about 30 MB
        hold.wait(0.15)
        return blob

    with sweeper.timed(sample_s=0.01):
        th = threading.Thread(target=hog, name="evidence-lab")
        th.start()
        th.join()
    labels = [k for k, _ in sweeper.LAST_SWEEP["grew"]]
    assert labels and all("[while " in k and "evidence-lab" in k for k in labels)


def test_each_sweep_writes_one_memory_line(monkeypatch, caplog):
    monkeypatch.setattr(sweeper, "run_sweep", lambda db: {})
    with caplog.at_level(logging.INFO, logger="brotherbot.sweeper"):
        P.run_once()
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("SWEEP MEMORY")]
    assert len(lines) == 1 and " MB -> " in lines[0] and "gained:" in lines[0]

"""5.283 — a container log has an end.

Docker's json-file log grows without limit unless a limit is written. On 16 Dec 2026 the box showed
`log=json-file map[]` on every platform container and the app writing about 70 MB a day; the file goes away only
when a release recreates the container, and the one-year goal is a year without releases. These tests hold the
limit in the compose file and hold it to the two containers an update recreates anyway."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
BOUNDED = {"app", "sweeper"}


def _services() -> dict:
    return yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]


def _bytes(size: str) -> int:
    unit = {"k": 1024, "m": 1024 ** 2, "g": 1024 ** 3}[size[-1].lower()]
    return int(size[:-1]) * unit


def test_app_and_sweeper_logs_are_bounded():
    for name in BOUNDED:
        log = _services()[name].get("logging")
        assert log, f"{name} has no logging block: its log file has no end"
        assert log["driver"] == "json-file"          # `docker compose logs` and the update block read this driver
        assert set(log["options"]) == {"max-size", "max-file"}


def test_the_options_are_strings_docker_accepts():
    # compose passes these to the daemon as text; a bare YAML number for max-file is refused by some versions
    for name in BOUNDED:
        opts = _services()[name]["logging"]["options"]
        assert isinstance(opts["max-size"], str) and isinstance(opts["max-file"], str)
        assert opts["max-size"][-1].lower() in "kmg" and opts["max-size"][:-1].isdigit()
        assert opts["max-file"].isdigit() and int(opts["max-file"]) >= 2      # 1 = no rotation kept at all


def test_the_cap_is_big_enough_to_read_back_and_small_enough_for_the_disk():
    for name in BOUNDED:
        opts = _services()[name]["logging"]["options"]
        total = _bytes(opts["max-size"]) * int(opts["max-file"])
        assert total >= 500 * 1024 ** 2, "under a week of the app's lines at 70 MB a day: too little to diagnose with"
        assert total <= 2 * 1024 ** 3, "the point of the limit is the disk"


def test_no_other_service_is_recreated_for_a_log_limit():
    # db wrote 0.1 MB in a day, redis and the hunters nothing (Y2, 16 Dec 2026). A logging block on them would
    # recreate the database at the next `up -d` for no gain. Widen BOUNDED only with a measurement that says so.
    with_block = {name for name, svc in _services().items() if isinstance(svc, dict) and svc.get("logging")}
    assert with_block == BOUNDED


def test_the_limit_is_one_shared_block_not_two_copies():
    text = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert text.count("x-bounded-logs: &bounded-logs") == 1
    assert text.count("logging: *bounded-logs") == len(BOUNDED)
    code = [line for line in text.splitlines() if not line.lstrip().startswith("#")]
    assert sum("max-size" in line for line in code) == 1 and sum("max-file" in line for line in code) == 1

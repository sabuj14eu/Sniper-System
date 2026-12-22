"""v5.293 — THE GATE IN THE REPO: an update block restarts `app` and `sweeper` TOGETHER.

Block U3 (19 Dec 2026) built and started `app` only, "no sweeper code changed". True, and it still broke the desk:
a snapshot row written by another code version is never served (5.144), so for three days the web workers read
nothing the sweeper refreshed (`services/version_split.py` is the gate on the box). Of the 17 update lines filed
in docs/BLOCKS_*.md up to 22 Dec, U3 is the only one that did this.

THE RULE. In one command line of a blocks file, the services that `docker compose build` names and the services
that `docker compose up` / `create` names must hold BOTH `app` and `sweeper`, or neither. (`up` with no service
name starts everything: both. `restart`, `stop` and `start` cannot change which code runs — the code is in the
image — and are not judged.)

HISTORY IS KEPT, NOT EXCUSED. U3 stays in its file word for word: it is what Shyam was given. It is exempt by the
sha256 of its own line, so no other line can borrow the exemption, and the list is closed: a block written from now
on has a new line, and a new line restarts both.
"""
from __future__ import annotations

import hashlib
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PAIR = {"app", "sweeper"}
# `docker compose` or `docker-compose`, any global options (-f file, --profile x, -p name), then the verb
_CMD = re.compile(r"docker[ -]compose((?:\s+--?[\w-]+(?:[= ](?!up\b|build\b|create\b)[^\s-]\S*)?)*)\s+(up|build|create)\b([^&;|\n)`]*)")
# CLOSED. sha256 of the offending line -> what it is. History does not grow: never add a line written after 22 Dec 2026.
FROZEN_HISTORY = {
    "51adad3668c6059131c68dfd60ecb879b0902571b5af1792bff4abc887bf96b9":
        "BLOCK U3 of 19 Dec 2026 (update to 5.291, built and started `app` only) — docs/BLOCKS_2026-12-17_RADAR_WINDOW.md",
}


def offences(text: str) -> list[tuple[int, str, str]]:
    """[(line number, what is wrong, the line)] for every line that builds or starts one of the pair without the other."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        named: dict[str, set] = {}
        for m in _CMD.finditer(line):
            verb = "start" if m.group(2) in ("up", "create") else "build"
            services = [t for t in m.group(3).split() if not t.startswith("-")]
            named.setdefault(verb, set()).update(services if services else PAIR)       # no name = every service
        for verb, services in sorted(named.items()):
            got = services & PAIR
            if len(got) == 1:
                only = next(iter(got))
                out.append((n, f"this line would {verb} `{only}` without `{(PAIR - got).pop()}`", line))
    return out


def _sha(line: str) -> str:
    return hashlib.sha256(line.strip().encode("utf-8")).hexdigest()


def test_the_rule_reads_the_commands_it_is_meant_to_read():
    """A gate that parses nothing passes everything: the parser is tried on the shapes the files hold."""
    bad = ["docker compose build --no-cache app && docker compose up -d app && sleep 90",                 # U3's shape
           "docker compose up -d --build app",
           "docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app",
           "docker compose build app && docker compose up -d app sweeper",                               # the old image starts again
           "docker compose up -d sweeper",
           "docker compose -f docker-compose.yml up -d app",
           "docker-compose --profile research up -d --force-recreate app cryptohunter",
           "x=$(docker compose create app)"]
    good = ["docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240",
            "docker compose build sweeper cryptohunter && docker compose build --no-cache app && docker compose up -d app sweeper cryptohunter",
            "docker compose up -d --build",
            "docker compose build && docker compose up -d",
            "docker compose up -d cryptohunter",
            "docker compose restart app",
            "docker compose exec -T app python -c 'import app; print(app.__version__)'",
            "docker compose logs --since 5m app 2>&1 | tail -3",
            "docker compose ps --format '{{.Service}}' app"]
    for line in bad:
        assert offences(line), line
    for line in good:
        assert offences(line) == [], (line, offences(line))
    assert [w for _, w, _ in offences(bad[0])] == ["this line would build `app` without `sweeper`", "this line would start `app` without `sweeper`"]


def test_every_update_block_filed_restarts_app_and_sweeper_together():
    files = sorted(DOCS.glob("BLOCKS_*.md"))
    assert len(files) >= 4, "the blocks files are the record of what Shyam was given: none is removed"
    found, commands = {}, 0
    for path in files:
        text = path.read_text(encoding="utf-8")
        commands += sum(1 for line in text.splitlines() if any(m.group(2) == "up" for m in _CMD.finditer(line)))
        for n, what, line in offences(text):
            found.setdefault(_sha(line), []).append(f"{path.name}:{n}: {what}")
    assert commands >= 17, f"only {commands} update lines were read: the parser has gone blind or history was cut"
    new = {sha: where for sha, where in found.items() if sha not in FROZEN_HISTORY}
    assert not new, ("an update block must build and start app AND sweeper in the same command "
                     "(docs/START_HERE.md, section 4; the fault of 19 to 22 Dec 2026): " + "; ".join(sum(new.values(), [])))
    gone = sorted(what for sha, what in FROZEN_HISTORY.items() if sha not in found)
    assert not gone, f"a block kept as history is no longer in its file (nothing is deleted): {gone}"


def test_the_history_list_is_closed_at_one_block():
    assert len(FROZEN_HISTORY) == 1, "history does not grow: a block written now restarts both services"
    (sha, what), = FROZEN_HISTORY.items()
    assert "U3" in what and "19 Dec 2026" in what
    text = (DOCS / "BLOCKS_2026-12-17_RADAR_WINDOW.md").read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if _sha(line) == sha]
    assert len(lines) == 1 and "5.291" in lines[0]
    before = text[:text.index(lines[0])]
    assert before.rstrip().splitlines()[-1].startswith("```"), "it is the command line of a fenced block"
    assert "## BLOCK U3 " in before and "## BLOCK U4 " not in before, "and that block is U3"


def test_start_here_keeps_the_rule_and_its_size():
    page = (DOCS / "START_HERE.md").read_bytes()
    assert b"app and sweeper are restarted TOGETHER on every update" in page
    assert len(page) <= 16000, "one page: replace a line, do not append (tests/test_start_here.py holds the same limit)"

"""docs/START_HERE.md is the one page a new window starts from. A page nobody checks goes stale, and a stale
start page is worse than none: on 16 Dec 2026 the handoff's own "paste this first" section still described 5.200
and told the next window to subscribe to pull requests, five weeks after Shyam forbade it. These tests make the
page's own promises mechanical: it moves with every release, it stays one page, its first block cannot write, and
the two files a new window is sure to open point at it."""
import re
from pathlib import Path

from app.version import VERSION

PAGE = Path("docs/START_HERE.md")
MAX_BYTES = 16000
BRANCH = "claude/quirky-davinci-8wvfxd"


def _page():
    return PAGE.read_text(encoding="utf-8")


def _block():
    lines = [ln for ln in _page().splitlines() if ln.startswith("cd /srv/brotherbot && echo \"== S0")]
    assert len(lines) == 1, "the page holds exactly one S0 block, on one physical line"
    return lines[0]


def test_the_page_names_the_version_of_this_repo():
    m = re.search(r"^Repo version when this page was last checked: (\S+)$", _page(), re.M)
    assert m, "the version line is missing"
    assert m.group(1) == VERSION, "a release moves this line with app/version.py; then re-read section 4"
    assert re.search(r"^Last checked: \d{4}-\d\d-\d\d \d\d:\d\d UTC", _page(), re.M)


def test_the_page_stays_one_page():
    assert len(PAGE.read_bytes()) <= MAX_BYTES, "replace lines, do not append: history belongs to the other files"


def test_his_rules_are_on_the_page_in_his_words():
    text = " ".join(_page().split())
    for words in ("one paste per step", "ONE physical line", "say NOT SEEN or NOT KNOWN",
                  "Never ask for a password or key in chat", "Merge only when I say merge",
                  "Please no auto subscription", "I do not want anything false",
                  "No production deployment without approval"):
        assert words in text, words


def test_the_page_names_the_branch_the_box_runs_and_never_tells_a_window_to_subscribe():
    text = _page()
    assert BRANCH in text
    assert "subscribe to nothing" in text
    assert "subscribe to it and END YOUR TURN" not in text


def test_the_first_block_is_one_line_named_and_ended():
    line = _block()
    assert line.endswith('echo "== S0 done =="')
    assert "READ-ONLY" in line.split(";")[0]
    assert "default_transaction_read_only=on" in line


def test_the_first_block_cannot_change_anything():
    line = _block()
    low = line.lower()
    for word in ("git pull", "git checkout", "git merge", "git reset", "git fetch", " up -d", "restart", " build",
                 "insert ", "update ", "delete ", "truncate", "drop ", "alter ", "create ",
                 "docker compose down", "docker compose stop", "chmod", "chown"):
        assert word not in low, word
    for command in ("rm", "mv", "cp", "tee", "kill", "sudo", "curl", "wget", "pip", "dd", "touch", "mkdir", "sed"):
        assert not re.search(r"(?<![a-z0-9_.-])" + command + r"(?![a-z0-9_.-])", low), command   # "platform --" is not "rm -"
    # no output is written to a file: the only ">" allowed are "2>&1", "<>" inside SQL and "< /dev/null"
    bare = line.replace("2>&1", "").replace("<>", "").replace("< /dev/null", "")
    assert ">" not in bare
    # every statement reaches the database through the read-only helper, and only with SELECT
    assert line.count("psql") == 1
    for sql in re.findall(r'P -Atc "(.*?)" 2>&1', line):
        assert sql.startswith("select "), sql[:40]
    assert len(re.findall(r"P -Atc", line)) == 3 == len(re.findall(r'P -Atc "(.*?)" 2>&1', line))


def test_every_repo_path_the_page_names_exists():
    named = set(re.findall(r"`((?:docs|app|tests|agents|scripts)/[A-Za-z0-9_./-]+)`", _page()))
    assert "docs/OPEN_ITEMS.md" in named and "app/version.py" in named
    for path in sorted(named):
        assert Path(path).exists(), path


def test_the_two_files_a_new_window_opens_point_here():
    assert "docs/START_HERE.md" in Path("CLAUDE.md").read_text(encoding="utf-8")
    head = "\n".join(Path("docs/HANDOFF_PLATFORM_SESSION.md").read_text(encoding="utf-8").splitlines()[:12])
    assert "docs/START_HERE.md" in head
    old = [ln for ln in Path("docs/HANDOFF_PLATFORM_SESSION.md").read_text(encoding="utf-8").splitlines()
           if ln.startswith("## 16. ")]
    assert len(old) == 1 and "SUPERSEDED" in old[0] and "START_HERE" in old[0]

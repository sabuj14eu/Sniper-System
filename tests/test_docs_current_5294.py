"""v5.294 — THE THREE DOCUMENTS A NEW WINDOW READS MAY NOT GO STALE AGAIN.

On 23 Dec 2026 Shyam wrote: "inspect these three documents first: docs/START_HERE.md, CLAUDE.md,
docs/OPEN_ITEMS.md — this all outdated. i do not want outdated anything". A check of the whole record found 66
stale sentences in them. They were corrected; these tests keep the corrections:

- `docs/OPEN_ITEMS.md` STARTS with one section, "OPEN TODAY", that names the version of this repo. A release that
  does not re-check that section fails here, the same way `tests/test_start_here.py` holds the start page.
- A sentence that the record proved false does not come back into CLAUDE.md or the start page.

A document says what was true when it was written; only the box says what is true now (LIVE BEFORE COMMAND).
These tests cannot make a document true. They make a window look at it at every release.
"""

import re
from pathlib import Path

from app.version import VERSION

ROOT = Path(__file__).resolve().parents[1]
OPEN = ROOT / "docs" / "OPEN_ITEMS.md"
START = ROOT / "docs" / "START_HERE.md"
CLAUDE = ROOT / "CLAUDE.md"


def _flat(path: Path) -> str:
    return re.sub(r"\s+", " ", path.read_text(encoding="utf-8"))


def _open_today() -> tuple[str, str]:
    """The first heading of the file, and the text of its section (up to the next `## ` heading)."""
    text = OPEN.read_text(encoding="utf-8")
    heads = [m.start() for m in re.finditer(r"^## ", text, re.M)]
    assert heads and heads[0] == 0, "docs/OPEN_ITEMS.md must START with its `## OPEN TODAY` heading"
    return text[: text.index("\n")], text[: heads[1]]


def test_open_items_starts_with_open_today_at_this_version():
    head, _ = _open_today()
    assert head.startswith("## OPEN TODAY"), "the first section is the checked list, not a dated entry"
    assert f"at repo {VERSION} " in head, "a release re-checks OPEN TODAY and moves the version in its heading"
    assert re.search(r"checked \d{4}-\d\d-\d\d \d\d:\d\d UTC", head), "the heading says when it was checked"


def test_open_today_has_its_parts_and_says_how_to_read_the_lines():
    _, section = _open_today()
    for n, words in ((1, "WAITS FOR SHYAM"), (2, "OWED BY THE PLATFORM WINDOW"), (3, "NOT SEEN"),
                     (4, "ANOTHER WINDOW"), (5, "CLOSED")):
        assert re.search(rf"^### {n}\. .*{words}", section, re.M), (n, words)
    assert "git show cb040b4:docs/OPEN_ITEMS.md" in section, "H:<line> must stay readable after the file grows"
    assert re.search(r"^\*\*5\.\d+ on the box:\*\*", section, re.M), "the section says whether this version is on the box"
    assert 'END OF "OPEN TODAY"' in section, "the border between the state and the history is written"


def test_open_today_is_a_list_and_not_a_second_history():
    """It is rewritten in place. If it doubles, somebody appended instead of re-checking."""
    _, section = _open_today()
    assert len(section.encode("utf-8")) <= 70_000, "replace lines in OPEN TODAY; history belongs below it"


def test_the_history_is_still_there():
    """Nothing was deleted to make the file current: the dated entries are below the first section."""
    text = OPEN.read_text(encoding="utf-8")
    assert len(re.findall(r"^## 2026-", text, re.M)) >= 150
    for old in ("2026-11-20 — ANALYST LEDGER", "5.293 IS ON THE BOX, WITNESSED", "BOT-P0-1"):
        assert old in text, old


STALE_IN_CLAUDE = (
    "nothing in the audit is approved yet",              # his word of 1 Dec approved the platform's items
    "while everything is DEMO",                           # C:\MT5_real trades real money (his word, 8 Dec)
    "The broker runs EET/EEST",                           # measured 21 Nov: New York + 7 h
    "currently **v18.12.x**",                             # the repo copy is BEHIND the sensor (18.13.1)
    "smoke tests over the full route surface",            # 3,200+ tests
    "It ends with the paste-ready opening prompt",        # the handoff's last section is SUPERSEDED
    "read this second, before OPEN_ITEMS",                # the reading order is START_HERE, OPEN TODAY, handoff §2
)


def test_claude_md_does_not_bring_back_a_sentence_the_record_proved_stale():
    flat = _flat(CLAUDE)
    for sentence in STALE_IN_CLAUDE:
        assert sentence not in flat, sentence


def test_claude_md_says_the_three_things_a_window_got_wrong():
    flat = _flat(CLAUDE)
    assert "Not everything is DEMO" in flat and "REAL money" in flat
    assert "NEW YORK + 7 HOURS" in flat
    assert "OPEN TODAY" in flat and "docs/START_HERE.md" in flat
    assert "CANNOT TELL from documents" in flat, "the v7 webhook secret: the record says both"


def test_the_start_page_does_not_call_an_old_release_undeployed():
    flat = _flat(START)
    assert "are NOT on the box" not in flat, "5.285 and 5.286 were deployed on 17 Dec"
    assert "NOT run on the box yet" not in flat, "S0 was pasted on 17 Dec"
    assert "wait for the deploy on the box" not in flat
    assert "OPEN TODAY" in flat, "the page sends a window to the checked list"
    assert "FIVE lines" in flat, "a release moves five lines; the fifth is the OPEN TODAY heading"

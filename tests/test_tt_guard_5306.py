"""The guard page of the Trading Terminal (his word, 29 Dec 2026: "make guard that another window not make mistake").

A page is words; these tests are what keeps the words true: the page stays one page and is pointed to from the two
files every window reads, no step of the real-MetaTrader record leaves NOT RUN without a report beside it, and every
Windows block filed for this module keeps its hands off the other MetaTraders and off the services.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "docs" / "TRADING_TERMINAL_GUARD.md"
ACCEPT = ROOT / "docs" / "TRADING_TERMINAL_ACCEPTANCE.md"
BLOCKS = ROOT / "docs" / "BLOCKS_2026-12-17_RADAR_WINDOW.md"
ONE_PAGE = 7000
BOTS = {"52834417", "52901228"}
RESULTS = {"NOT RUN", "PASS", "FAIL", "NOT KNOWN"}


def _text(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def _rows() -> dict[str, tuple[str, str]]:
    """Section 3 of the acceptance record: step -> (result, report)."""
    sec = _text(ACCEPT).split("## 3. REAL MT5 TESTS", 1)[1].split("\n## ", 1)[0]
    out = {}
    for line in sec.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 4 and re.match(r"R\d ", cells[0]):
            out[cells[0][:2]] = (cells[2], cells[3])
    return out


def _wtt_blocks() -> dict[str, str]:
    """Every block filed under '## BLOCK W-TT<n>': name -> the command itself."""
    out = {}
    for m in re.finditer(r"^## BLOCK (W-TT\d+)[^\n]*\n(.*?)(?=^## |^### |\Z)", _text(BLOCKS), re.S | re.M):
        fences = re.findall(r"```[a-z]*\n(.*?)```", m.group(2), re.S)
        assert len(fences) == 1, f"{m.group(1)}: one command per block, found {len(fences)}"
        out[m.group(1)] = fences[0].strip()
    return out


def test_the_guard_is_one_page_and_both_entry_files_point_to_it():
    assert GUARD.exists()
    assert len(GUARD.read_bytes()) < ONE_PAGE, "the guard is one page: rewrite in place, do not append"
    assert "docs/TRADING_TERMINAL_GUARD.md" in _text(ROOT / "CLAUDE.md")
    assert "docs/TRADING_TERMINAL_GUARD.md" in _text(ROOT / "docs" / "START_HERE.md")
    assert "TRADING_TERMINAL_GUARD.md" in _text(ACCEPT)


def test_the_guard_keeps_its_never_list():
    g = _text(GUARD)
    for must in ("MT5_real", "MT5_sensor", "MT5_v18", "pip install", "NOT RUN", "SIMULATED", "\"merge\"",
                 "trading_terminal_execution", "NOT BUILT", "/downloads/", "password"):
        assert must in g, f"the guard lost its line about {must}"


def test_no_step_leaves_not_run_without_a_report_beside_it():
    rows = _rows()
    assert sorted(rows) == [f"R{i}" for i in range(1, 9)], "section 3 keeps its eight steps"
    for step, (result, report) in rows.items():
        assert result in RESULTS, f"{step}: {result!r} is not a result this record knows"
        if result == "NOT RUN":
            assert report in ("—", "-", ""), f"{step}: NOT RUN carries no report"
        else:
            assert re.search(r"20\d\d-\d\d-\d\d \d\d:\d\d", report), f"{step}: {result} needs the report's own time"


def test_the_heading_and_the_guard_say_not_run_while_a_step_is_not_run():
    open_steps = [s for s, (r, _) in _rows().items() if r == "NOT RUN"]
    if len(open_steps) == 8:
        assert "ALL NOT RUN" in _text(ACCEPT)
    else:
        assert "ALL NOT RUN" not in _text(ACCEPT), "a step has a report: the heading must stop saying ALL NOT RUN"
    if open_steps:
        assert "NOT RUN" in _text(GUARD).split("## 2.", 1)[1].split("## 3.", 1)[0]


def test_every_windows_block_is_one_line_and_keeps_its_hands_off():
    blocks = _wtt_blocks()
    assert len(blocks) >= 5
    never = ("stop-process", "taskkill", "stop-service", "restart-service", "start-service", "set-service",
             "sc.exe", "pip install", "pip.exe", "mt5_real", "mt5_sensor", "mt5_v18", "--orders", "--live-monitor",
             "/mir", "/purge", "/mov", "start-process", "terminal64.exe /", "format-volume", "reg add")
    for name, cmd in blocks.items():
        assert "\n" not in cmd, f"{name} is more than one physical line"
        low = cmd.lower()
        for word in never:
            assert word not in low, f"{name} holds {word!r}"
        assert not re.search(r"nssm\s+(install|start|stop|restart|remove|set)\b", low), f"{name} commands a service"
        assert low.rstrip().endswith(f'"== {name.lower()} done =="'), f"{name} must end with its own done line"


def test_a_block_removes_only_what_this_module_made():
    """Two removals exist and no third: the download's own `_incoming` folder (W-TT1), and the acceptance run's
    leftover terminal copy (W-TT5; the tool's own report says "delete <work>\\accounts by hand"), which goes only
    when no MetaTrader runs from C:\\SignalMeshTerminal."""
    for name, cmd in _wtt_blocks().items():
        for m in re.finditer(r"Remove-Item([^;}]*)", cmd):
            what = m.group(1).strip()
            if what == "-Recurse -Force $t":
                assert "$t=Join-Path $b '_incoming'" in cmd, name
            elif what == "-Recurse -Force $w -ErrorAction SilentlyContinue":
                assert "$w='C:\\SignalMeshTerminal\\accept\\accounts'" in cmd, name
                assert cmd.count("$w=") == 1, f"{name} sets its folder twice"
                assert "$root='c:\\signalmeshterminal\\'" in cmd and "$_.Path.ToLower().StartsWith($root)" in cmd, name
                guard = cmd.index("if($mine.Count){")
                assert guard < m.start() and "} else { Remove-Item" in cmd[guard:m.end()], \
                    f"{name} removes without first asking whether a terminal of ours runs"
            else:
                raise AssertionError(f"{name} removes something else: {what!r}")


def test_the_template_block_copies_from_the_clean_install_only():
    cmd = _wtt_blocks()["W-TT4"]
    assert "$src='C:\\Program Files\\MetaTrader 5 IC Markets EU'" in cmd
    assert "$t='C:\\SignalMeshTerminal\\mt5_template'" in cmd
    assert cmd.count("robocopy $") == 1 and "robocopy $src $t /E " in cmd      # one copy, from $src, into $t
    for refused in ("accounts.dat", "common.ini", "terminal.ini", "<expert>", "already exists"):
        assert refused in cmd, f"W-TT4 no longer refuses on {refused}"
    # the only settings it carries over are numeric flags of [Experts]: no login, password or address fits the pattern
    assert "$sec -eq 'Experts' -and $l -match '^[A-Za-z]+=[-0-9]+$'" in cmd


def test_no_account_number_but_the_two_bots_is_in_these_pages():
    for p in (GUARD, ACCEPT):
        for n in re.findall(r"(?<![\w.])\d{7,10}(?![\w.])", _text(p)):
            assert n in BOTS, f"{p.name} holds the number {n}"
    for name, cmd in _wtt_blocks().items():
        for n in re.findall(r"(?<![\w.])\d{7,10}(?![\w.])", cmd):
            if int(n) % 1000 == 0:          # a size limit in bytes (4000000), not an account
                continue
            assert n in BOTS, f"{name} holds the number {n}"

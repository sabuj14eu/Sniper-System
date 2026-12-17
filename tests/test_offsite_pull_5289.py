"""v5.289 — the Windows backup pull judges an answer by its own content when ssh.exe ends badly, and asks again
when the answer is not proven.

Read on both boxes on 17 Dec 2026 (blocks R2 and W1): the first NIGHT of the scheduled task copied nothing. ssh.exe
delivered `last` whole (355 bytes there, 355 bytes in the door's log) and then ended with exit -1073741819, an
access violation while closing its socket; the script read the exit code as "LAST.json could not be read" and
stopped. `offsite_pull.ps1` cannot run in this suite (no Windows). What can be held here is its text: every call
goes through `Ask-Door` with a proof taken from the answer itself, the number of attempts is bounded, and the old
guards (the sha256 comparison, the three FAILED lines) are all still there. The behaviour itself was run under
PowerShell 7.4.6 with a stand-in ssh on 17 Dec (nine cases, docs/OPEN_ITEMS.md); it has not run on 5.1 here."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = (ROOT / "scripts" / "offsite_pull.ps1").read_text(encoding="utf-8").split("#>", 1)[1]


def test_every_call_through_the_door_is_asked_with_a_proof():
    asked = re.findall(r'Ask-Door "(\w+)" \{ Invoke-Door "(\w+)" [^}]*\} \{([^\n]*)\}\n', CODE)
    assert [(a, b) for a, b, _ in asked] == [("last", "last"), ("get", "get"), ("receipt", "receipt")]
    assert len(re.findall(r'Invoke-Door "', CODE)) == 3, "no call goes around Ask-Door"
    proof = {a: p for a, _, p in asked}
    assert "ConvertFrom-Json" in proof["last"] and "Properties['ok']" in proof["last"]            # one whole JSON object
    assert "Get-FileHash -Algorithm SHA256 -Path $part" in proof["get"] and "$last.sha256" in proof["get"]   # the sha256, computed there
    assert "receipt stored" in proof["receipt"]                                                  # the door's own answer


def test_attempts_are_bounded_and_every_failed_one_is_written_down():
    assert "[int]$Tries = 3" in CODE and "[int]$WaitS = 20" in CODE
    body = CODE.split("function Ask-Door", 1)[1].split("\n}\n", 1)[0]
    assert "foreach ($n in 1..$Tries)" in body and "if ($r.code -eq 0) { return $r }" in body
    says = [line for line in body.splitlines() if "Say " in line]
    assert len(says) == 2 and all("| Out-Host" in line for line in says), "a log line must never become the function's result"
    assert "AFTER its answer had arrived whole" in body and "asking again" in body
    assert "while" not in body.lower(), "no open-ended loop"


def test_the_old_guards_are_all_still_there():
    for must in ('Fail "LAST.json could not be read from $Remote',
                 'Fail "the dump $name could not be copied',
                 'Fail "the copy is held here, but the receipt was not taken',
                 'if ($sha -ne ([string]$last.sha256).ToLower()) { Remove-Item -Force $local; Fail "sha256 of the copy',
                 'if (-not $last.ok) { Fail "the last backup run on the Linux box failed'):
        assert must in CODE, must

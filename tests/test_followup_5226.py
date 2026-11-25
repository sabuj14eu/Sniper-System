"""v5.226 — what the box's pastes of 24 Nov (17:03–17:40 UTC) showed, each as a test.

  - `base_url` on the box was the example address, `https://app.yourdomain.com`: the verification must fail on it.
  - the one "wrong" signal was a v7 BUY sent already closed with its stop above its entry. 5.226 called it a moved stop
    and did not fail it; the bot side's journal (24 Nov) says it was PLACED there — 5.227 fails it again.
  - a sweep round took five to eight minutes and nothing recorded where: `sweeper.timed` and the watcher.
  - "manage with this 2 server": the off-site copy is the second server's RECEIPT, believed only when it matches.
"""
import json
import os
import re
import time
from datetime import datetime, timezone

import pytest

from app.database import SessionLocal


def test_the_verification_fails_on_an_address_that_is_not_the_platforms_own(client, capsys):
    from scripts import security_verify as sv

    sv.RESULTS.clear()
    sv.FAILS.clear()
    sv.main([])
    out = capsys.readouterr().out
    assert re.search(r"FAIL\s+the platform's own address \(BB_BASE_URL\) is a real HTTPS address — http://127\.0\.0\.1", out)
    text = open(sv.__file__).read()
    assert '"yourdomain" not in _host' in text and "approval e-mail's login link" in text


def test_a_stop_between_the_entry_and_the_target_fails_and_is_not_called_break_even(client, capsys):
    """The box, 24 Nov: `v7 BUY entry 1.32977 sl 1.33 tp1 1.33198`, a row sent already closed. 5.226 read it as a
    break-even stop and stopped failing it; this test then held that reading. The bot side's journal says the stop
    was 1.33 when the order was PLACED (rounded to two decimals) and that v7 never rewrites the reported stop — so
    from 5.227 the row fails again and the report must not offer the excuse. Both directions."""
    from app.models.trading import Signal
    from scripts import health_report as hr

    def run():
        hr.RESULTS.clear()
        hr.FAILS.clear()
        hr.main([])
        out = capsys.readouterr().out
        m = re.search(r"(\d+) signals carry all three levels; (\d+) have the stop", out)
        return int(m.group(1)) - int(m.group(2)), out

    before, _ = run()
    db = SessionLocal()
    rows = [Signal(signal_id="FOLLOWUP-BE-BUY", system="v7", symbol="GBPUSD", direction="BUY", entry=1.32977, sl=1.33, tp1=1.33198,
                   status="closed", created_at=datetime.now(timezone.utc)),
            Signal(signal_id="FOLLOWUP-BE-SELL", system="v7", symbol="GBPUSD", direction="SELL", entry=1.33, sl=1.3295, tp1=1.32,
                   status="closed", created_at=datetime.now(timezone.utc))]
    db.add_all(rows)
    db.commit()
    try:
        after, out = run()
        assert after == before + 2                                     # both are failures again
        fail = next(ln for ln in out.splitlines() if "signals carry all three levels" in ln)
        assert fail.split()[0] == "FAIL" and "FOLLOWUP-BE-" in fail
        line = next(ln for ln in out.splitlines() if "from v7 carry the stop BETWEEN the entry and the target" in ln)
        assert line.split()[0] == "INFO" and "FOLLOWUP-BE-BUY" in line and "FOLLOWUP-BE-SELL" in line
        assert "NOT a break-even" in line and "AS PLACED" in line and "MOVED INTO PROFIT" not in out
        # v5.229 — another sender's row is NOT described with v7's fact (the box, 24 Nov 22:16 UTC: an NQ-EA SELL,
        # entry 40.899, sl 40.882, printed under "v7 reports the stop AS PLACED"). It fails, and says what is not known.
        ea = Signal(signal_id="FOLLOWUP-EA-SELL", system="NQ-EA", symbol="SILVER", direction="SELL", entry=40.899, sl=40.882,
                    tp1=40.708, tp2=40.517, status="executed", created_at=datetime.now(timezone.utc))
        db.add(ea)
        db.commit()
        rows.append(ea)
        again, out2 = run()
        assert again == before + 3
        v7_line = next(ln for ln in out2.splitlines() if "from v7 carry the stop BETWEEN" in ln)
        ea_line = next(ln for ln in out2.splitlines() if "from NQ-EA carry the stop BETWEEN" in ln)
        assert "FOLLOWUP-EA-SELL" not in v7_line and "FOLLOWUP-EA-SELL" in ea_line
        assert "NOT established here" in ea_line and "AS PLACED and never rewrites" not in ea_line
        # v5.231 — the same EA row WITH its own `risk` (the box, W7: risk 0.191, armed with its stop at 41.09, then
        # `sl_moved` to 40.882): the row itself says the stop moved. Named as moved, not counted as wrong.
        ea.raw_payload = {"system": "NQ-EA", "event": "sl_moved", "risk": 0.191}
        db.commit()
        third, out3 = run()
        assert third == before + 2                                     # the two v7 rows; the EA's is no longer wrong
        moved = next(ln for ln in out3.splitlines() if "MOVED it after the plan was made" in ln)
        assert moved.split()[0] == "INFO" and "FOLLOWUP-EA-SELL" in moved and "the plan's own stop was 41.09" in moved
        assert "from NQ-EA carry the stop BETWEEN" not in out3
        # … but a `risk` that IS the distance shown proves nothing was moved: that row was sent wrong, and fails
        ea.raw_payload = {"system": "NQ-EA", "event": "armed", "risk": 0.017}
        db.commit()
        fourth, out4 = run()
        assert fourth == before + 3 and "from NQ-EA carry the stop BETWEEN" in out4
    finally:
        for r in rows:
            db.delete(r)
        db.commit()
        db.close()


def test_a_sweep_is_timed_and_the_time_is_put_on_the_step_that_took_it(monkeypatch):
    from app.services import engineering, sweeper

    def slow_step():
        time.sleep(0.5)

    def quick_step():
        time.sleep(0.05)

    def run_sweep():                       # the timer looks for this name on the stack, as in production
        quick_step()
        slow_step()

    monkeypatch.setattr(sweeper, "LAST_SWEEP", {})
    assert engineering.check_sweep_cadence(None)[0] == "UNKNOWN"        # never GREEN before a sweep was timed
    with sweeper.timed(sample_s=0.05):
        run_sweep()
    last = sweeper.LAST_SWEEP
    assert 0.5 <= last["seconds"] < 3 and last["where"][0][0].endswith(".slow_step") and last["where"][0][1] >= 0.3
    status, detail, specs = engineering.check_sweep_cadence(None)
    assert status == "GREEN" and "the previous sweep took" in detail and "slow_step" in detail and specs == []
    monkeypatch.setattr(sweeper, "SLOW_SWEEP_S", 0.2)
    status, detail, specs = engineering.check_sweep_cadence(None)
    assert status == "AMBER" and "runs that late" in detail and specs == []      # it reports; it opens no incident
    assert "sweeper.timed()" in open(os.path.join(os.path.dirname(sweeper.__file__), "..", "main.py")).read()


def _dir(tmp_path, receipt=None, age_h=3):
    d = tmp_path / "nightly"
    d.mkdir()
    p = d / "brotherbot-20261124-2222.dump"
    p.write_bytes(b"x" * 1_000_000)
    t = time.time() - age_h * 3600
    os.utime(p, (t, t))
    (d / (p.name + ".sha256")).write_text("abc123  " + p.name + "\n")
    (d / "LAST.json").write_text(json.dumps({"ok": True, "file": p.name, "offsite": "NOT CONFIGURED — this backup exists only on the server it backs up"}))
    if receipt is not None:
        (d / "OFFSITE.json").write_text(json.dumps(receipt))
    return d


@pytest.mark.parametrize("receipt, status, words", [
    (None, "AMBER", "No receipt from a second server yet"),
    ({"file": "brotherbot-20261124-2222.dump", "sha256": "ABC123", "host": "WIN-EXEC"}, "GREEN", "held on WIN-EXEC"),
    ({"file": "brotherbot-20261124-2222.dump", "sha256": "ffff", "host": "WIN-EXEC"}, "AMBER", "carries a sha256 that is not this dump's"),
    ({"file": "brotherbot-20261101-2222.dump", "sha256": "abc123", "host": "WIN-EXEC"}, "AMBER", "names a dump that is no longer here"),
])
def test_the_second_servers_copy_is_believed_only_on_a_receipt_that_matches(monkeypatch, tmp_path, receipt, status, words):
    """`A push is not delivered until the receiver says what it stored.` The other machine pulls the dump, checks the
    sha256 and writes OFFSITE.json back; the watcher goes GREEN only when that receipt names a dump still held here
    with that dump's own sha256."""
    from app.services import engineering

    monkeypatch.setenv(engineering.BACKUP_DIR_ENV, str(_dir(tmp_path, receipt)))
    got, detail, _ = engineering.check_backup_freshness(None)
    assert got == status and words in detail, (got, detail)


def test_a_receipt_for_a_dump_two_nights_old_is_not_green(monkeypatch, tmp_path):
    from app.services import engineering

    d = _dir(tmp_path, {"file": "brotherbot-20261124-2222.dump", "sha256": "abc123", "host": "WIN-EXEC"}, age_h=30)
    monkeypatch.setenv(engineering.BACKUP_DIR_ENV, str(d))
    assert engineering.check_backup_freshness(None)[0] == "AMBER"      # last night's run is missing — the age rule comes first

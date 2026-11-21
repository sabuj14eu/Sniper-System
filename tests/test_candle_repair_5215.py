"""v5.215 — the candle repair: a wrong-stamp row goes only when it is a PROVEN copy of a right-stamp row.

Why: after the broker's clock was understood (5.213) and the bot side back-filled on the corrected reporter,
each 4h and 1d series holds its bars on the right stamp and, beside them, old rows an hour early, an hour
late, or written with no offset. On the box, 2026-11-21: 24,055 proven copies before the back-fill.

Pinned: what counts as a copy (season decided, off the grid, a right-stamp partner at one of four distances,
five identical values); what never does (no partner; a partner with another value, which is named; a row
beside a clock change; anything on 1h and below); the script deletes nothing without --apply, --yes and a
fresh backup that mentions the symbol; right-stamp rows are never touched; a second run deletes nothing.
"""
from __future__ import annotations

import os
import pathlib
import time
from datetime import datetime, timedelta, timezone

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYM = "RP5215"
U = timezone.utc
H = timedelta(hours=1)


def _bar(db, ts, px, *, tf="1d", vol=100.0, symbol=SYM, source="t"):
    from app.models.trading import Candle

    row = Candle(symbol=symbol, tf=tf, ts=ts, open=px, high=px + 1, low=px - 1, close=px + 0.5, volume=vol,
                 source=source)
    db.add(row)
    return row


@pytest.fixture()
def db(client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    s.query(Candle).filter(Candle.symbol.in_((SYM, SYM + "B"))).delete(synchronize_session=False)
    s.commit()
    yield s
    s.query(Candle).filter(Candle.symbol.in_((SYM, SYM + "B"))).delete(synchronize_session=False)
    s.commit()
    s.close()


def _seed(db):
    """A daily series on the broker's grid (21:00Z in its summer, 22:00Z in its winter) with one of each
    kind of wrong-stamp row. Returns the rows by name."""
    r = {}
    winter = datetime(2026, 1, 12, 22, tzinfo=U)
    for i in range(5):
        r[f"w{i}"] = _bar(db, winter + timedelta(days=i), 200.0 + i)
    summer = datetime(2026, 6, 1, 21, tzinfo=U)
    for i in range(5):
        r[f"s{i}"] = _bar(db, summer + timedelta(days=i), 100.0 + i)
    gap = datetime(2026, 10, 27, 21, tzinfo=U)                     # US summer, EU winter: the broker is at +3h
    r["gap_right"] = _bar(db, gap, 300.0)
    r["gap_late"] = _bar(db, gap + H, 300.0, source="athens")      # what reporter 1.11.0 wrote
    r["winter_early"] = _bar(db, winter - H, 200.0, source="scalar")           # +3h subtracted in winter
    r["no_offset"] = _bar(db, summer + timedelta(days=1, hours=3), 101.0, source="zero")   # server midnight as UTC
    r["other_volume"] = _bar(db, winter + timedelta(days=2) - H, 202.0, vol=77.0)
    r["no_partner"] = _bar(db, winter + timedelta(days=20) - H, 500.0)
    r["beside_change"] = _bar(db, datetime(2026, 11, 1, 6, 30, tzinfo=U), 900.0)
    db.commit()
    return r


def _backup(tmp_path, *symbols, age_h=0.0, name="rows.csv"):
    p = tmp_path / name
    p.write_text("id,symbol,tf,ts,open,high,low,close,volume\n" + "\n".join(
        f"{i},{symbols[i % len(symbols)]},1d,2026-01-01,1,2,0,1,10" for i in range(400)) if symbols else "x" * 5000)
    if age_h:
        old = time.time() - age_h * 3600
        os.utime(p, (old, old))
    return str(p)


# ── 1. the proof ────────────────────────────────────────────────────────

def test_only_a_row_with_an_identical_right_stamp_partner_is_a_copy(db):
    from app.services.candle_audit import copy_proof

    r = _seed(db)
    rep = copy_proof(db, SYM, "1d")
    assert rep["right"] == 11 and rep["undecided"] == 1 and rep["wrong"] == 5
    assert sorted(rep["copies"]) == sorted([r["gap_late"].id, r["winter_early"].id, r["no_offset"].id])
    assert rep["not_copy"] == 2 and rep["state"] == "SOME_NOT_COPIES"
    assert rep["kinds"] == {
        "summer at 0: COPY of the bar -10800s away": 1,
        "summer at 79200: COPY of the bar -3600s away": 1,
        "winter at 75600: COPY of the bar +3600s away": 1,
        "winter at 75600: NO PARTNER": 1,
        "winter at 75600: PARTNER HAS ANOTHER VOLUME": 1}
    assert rep["differs"] == {"volume": 1}, "a partner that differs is named by WHICH value differs"
    right_ids = {v.id for k, v in r.items() if k[0] in "ws" and k[1:].isdigit()} | {r["gap_right"].id}
    assert not right_ids & set(rep["copies"]) and r["beside_change"].id not in rep["copies"]


def test_in_a_gap_week_it_is_the_late_row_that_goes_not_the_right_one(db):
    """The fault the first plan would have made permanent: under the European calendar the 22:00Z row of
    27 October was "right" and the 21:00Z row "wrong"."""
    from app.services.candle_audit import copy_proof

    gap = datetime(2026, 10, 27, 21, tzinfo=U)
    right = _bar(db, gap, 300.0)
    late = _bar(db, gap + H, 300.0)
    db.commit()
    rep = copy_proof(db, SYM, "1d")
    assert rep["copies"] == [late.id] and right.id not in rep["copies"] and rep["state"] == "ALL_COPIES"


def test_it_refuses_what_it_cannot_prove(db):
    from app.services.candle_audit import copy_proof

    for tf in ("1h", "15m", "1m"):
        with pytest.raises(ValueError) as exc:
            copy_proof(db, SYM, tf)
        assert "another bar's slot" in str(exc.value)
    with pytest.raises(ValueError):
        copy_proof(db, "", "1d")
    assert copy_proof(db, SYM, "4h")["state"] == "CLEAN", "an empty series is clean, not an error"


def test_four_hour_bars_are_proven_on_their_own_grid(db):
    from app.services.candle_audit import copy_proof

    w = datetime(2026, 1, 12, 22, tzinfo=U)                        # winter 4h grid: 02, 06, 10, 14, 18, 22 UTC
    rows = [_bar(db, w + timedelta(hours=4 * i), 50.0 + i, tf="4h") for i in range(6)]
    early = _bar(db, w + timedelta(hours=4) - H, 51.0, tf="4h")
    db.commit()
    rep = copy_proof(db, SYM, "4h")
    assert rep["right"] == 6 and rep["copies"] == [early.id]
    assert rep["kinds"] == {"winter at 3600: COPY of the bar +3600s away": 1}
    assert not {x.id for x in rows} & set(rep["copies"])


# ── 2. the script ───────────────────────────────────────────────────────

def _count(db):
    from app.models.trading import Candle

    db.expire_all()
    return db.query(Candle).filter(Candle.symbol == SYM).count()


def test_a_dry_run_deletes_nothing_and_says_what_it_would_do(db, capsys):
    from scripts.repair_candle_copies import main

    _seed(db)
    before = _count(db)
    assert main(["--symbols", SYM, "--tfs", "1d"]) == 0
    out = capsys.readouterr().out
    assert _count(db) == before
    assert "DRY RUN — nothing is deleted" in out and "proven copies     3" in out and "NOT a copy    2" in out
    assert "NOT YET — 2 wrong-stamp row(s)" in out and "TOTAL: deleted 0" in out


def test_apply_needs_yes_and_a_fresh_backup_that_names_the_symbol(db, capsys, tmp_path):
    from scripts.repair_candle_copies import main

    _seed(db)
    before = _count(db)
    assert main(["--symbols", SYM, "--tfs", "1d", "--apply"]) == 2
    assert "--apply needs --yes" in capsys.readouterr().out and _count(db) == before

    assert main(["--symbols", SYM, "--tfs", "1d", "--apply", "--yes"]) == 0                  # no backup at all
    assert "SKIPPED, NOTHING DELETED" in capsys.readouterr().out and _count(db) == before

    other = _backup(tmp_path, "SOMETHINGELSE", name="other.csv")                              # the wrong rows
    assert main(["--symbols", SYM, "--tfs", "1d", "--apply", "--yes", "--dump-file", other]) == 0
    assert "SKIPPED, NOTHING DELETED" in capsys.readouterr().out and _count(db) == before

    stale = _backup(tmp_path, SYM, age_h=9, name="stale.csv")                                 # yesterday's
    assert main(["--symbols", SYM, "--tfs", "1d", "--apply", "--yes", "--dump-file", stale]) == 0
    out = capsys.readouterr().out
    assert "older than 6 h" in out and "SKIPPED — no usable backup" in out and _count(db) == before


def test_apply_removes_exactly_the_proven_copies_and_a_second_run_removes_nothing(db, capsys, tmp_path):
    from app.models.trading import Candle
    from scripts.repair_candle_copies import main

    r = _seed(db)
    ids = {k: v.id for k, v in r.items()}
    before = _count(db)
    backup = _backup(tmp_path, SYM)
    assert main(["--symbols", SYM, "--tfs", "1d", "--apply", "--yes", "--dump-file", backup]) == 0
    out = capsys.readouterr().out
    assert "DELETED 3 proven copies" in out and "right-stamp rows unchanged" in out and "TOTAL: deleted 3" in out
    assert _count(db) == before - 3
    left = {x.id for x in db.query(Candle).filter(Candle.symbol == SYM).all()}
    assert not {ids["gap_late"], ids["winter_early"], ids["no_offset"]} & left
    assert {ids["gap_right"], ids["other_volume"], ids["no_partner"], ids["beside_change"]} <= left
    assert all(ids[k] in left for k in ids if k[0] in "ws" and k[1:].isdigit()), "every right-stamp bar is still there"
    assert "NOT YET — 2 wrong-stamp row(s)" in out and "1 row(s) beside a clock change untouched" in out

    assert main(["--symbols", SYM, "--tfs", "1d", "--apply", "--yes", "--dump-file", backup]) == 0
    assert "TOTAL: deleted 0" in capsys.readouterr().out and _count(db) == before - 3


def test_a_series_whose_wrong_rows_are_all_copies_ends_repaired(db, capsys, tmp_path):
    from scripts.repair_candle_copies import main

    gap = datetime(2026, 10, 27, 21, tzinfo=U)
    for i in range(3):
        _bar(db, gap + timedelta(days=i), 300.0 + i, symbol=SYM + "B")
        _bar(db, gap + timedelta(days=i) + H, 300.0 + i, symbol=SYM + "B")
    db.commit()
    assert main(["--symbols", SYM + "B", "--tfs", "1d"]) == 0
    assert "READY — every wrong-stamp row is a proven copy" in capsys.readouterr().out
    assert main(["--symbols", SYM + "B", "--tfs", "1d", "--apply", "--yes", "--dump-file",
                 _backup(tmp_path, SYM + "B")]) == 0
    out = capsys.readouterr().out
    assert "DELETED 3 proven copies" in out and "REPAIRED — every bar on one stamp" in out


def test_the_script_cannot_reach_a_fine_timeframe_or_delete_by_itself(capsys):
    from scripts.repair_candle_copies import main

    assert main(["--symbols", SYM, "--tfs", "1h"]) == 2
    assert "only 4h and 1d can be proven" in capsys.readouterr().out
    src = (ROOT / "scripts" / "repair_candle_copies.py").read_text()
    assert ".delete(" not in src and "purge_ids(db, rep[\"copies\"]" in src, "the one delete it uses takes proven ids"
    assert 'required=True' in src and "there is no 'all'" in src
    audit = (ROOT / "app" / "services" / "candle_audit.py").read_text()
    assert audit.count(".delete(") == 2, "no new delete path in the audit service"
    body = audit.split("def copy_proof(")[1].split("\ndef ")[0]
    assert ".commit(" not in body and "purge_ids" not in body, "the proof only reads"

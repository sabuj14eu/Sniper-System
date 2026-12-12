"""v5.221 — two clean-ups Shyam asked to be finished on 2026-11-22: DXY's wrong-stamp rows whose partner holds
another volume, and the series left under raw broker names (BNBUSD, DE40, DOTUSD).

Both are deletions, so both are a TOOL with a proof, a dry run and a backup gate — never a hand-written DELETE.
Pinned:

  * the repair's default rule is untouched: five identical values, exactly as 5.215;
  * `prices` also takes a wrong-stamp row whose right-stamp partner holds the same four prices and another
    volume; `partner` also takes one whose partner holds other prices, and RETURNS both rows' values so they
    are printed first; a row with NO partner is never taken under any rule;
  * a wider rule takes ONE symbol per run, and still deletes nothing without --apply, --yes and a backup;
  * a raw-name row goes only when the ingest folds that name into the canonical one AND the canonical series
    holds the same bar (same stamp, or one hour away on 1d / 4h); a raw-name row that is the only copy of its
    bar is LEFT; a name the ingest does not fold is REFUSED; the canonical series is never touched.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tests.test_candle_repair_5215 import SYM, _backup, _bar, _seed, db  # noqa: F401 — `db` is the fixture

U = timezone.utc
H = timedelta(hours=1)
CANON, RAW = "RP5221", "RP5221_Z6"          # the ingest strips a contract suffix: RP5221_Z6 folds into RP5221


def _add_dxy_like(db, r):
    """Beside 5.215's seed: a wrong-stamp row whose partner holds other PRICES (DXY's four dailies)."""
    from app.models.trading import Candle

    winter = datetime(2026, 1, 12, 22, tzinfo=U)
    row = Candle(symbol=SYM, tf="1d", ts=winter + timedelta(days=3) - H, open=203.4, high=204.0, low=201.7,
                 close=203.5, volume=55.0, source="u6")           # partner w3: open 203.0, low 202.0
    db.add(row)
    db.commit()
    return row


def test_the_default_rule_is_five_identical_values_exactly_as_before(db):
    from app.services.candle_audit import COPY_RULES, copy_proof

    r = _seed(db)
    other = _add_dxy_like(db, r)
    plain, named = copy_proof(db, SYM, "1d"), copy_proof(db, SYM, "1d", rule="five")
    assert plain["copies"] == named["copies"] and plain["kinds"] == named["kinds"] and plain["rule"] == "five"
    assert sorted(plain["copies"]) == sorted([r["gap_late"].id, r["winter_early"].id, r["no_offset"].id])
    assert r["other_volume"].id not in plain["copies"] and other.id not in plain["copies"]
    assert plain["superseded"] == [] and COPY_RULES == ("five", "prices", "partner")
    with pytest.raises(ValueError):
        copy_proof(db, SYM, "1d", rule="anything")


def test_prices_takes_another_volume_and_partner_takes_other_prices_and_nothing_takes_no_partner(db):
    from app.services.candle_audit import copy_proof

    r = _seed(db)
    other = _add_dxy_like(db, r)
    five = set(copy_proof(db, SYM, "1d")["copies"])
    prices = copy_proof(db, SYM, "1d", rule="prices")
    assert set(prices["copies"]) == five | {r["other_volume"].id}, "the same four prices, another tick count"
    assert other.id not in prices["copies"] and prices["superseded"] == []
    assert any("SAME PRICES" in k and "another volume (rule prices)" in k for k in prices["kinds"])
    partner = copy_proof(db, SYM, "1d", rule="partner")
    assert set(partner["copies"]) == five | {r["other_volume"].id, other.id}
    (sup,) = partner["superseded"]
    assert sup["differs"] == "open+low+volume" and sup["removed"][0] == 203.4 and sup["kept"][0] == 203.0, (
        "what is superseded is returned with both rows' values, to be printed before it is deleted")
    for rep in (prices, partner):
        assert r["no_partner"].id not in rep["copies"] and r["beside_change"].id not in rep["copies"]
        assert rep["right"] == 11, "a right-stamp row is never a candidate under any rule"
    assert partner["not_copy"] == 2 and partner["state"] == "SOME_NOT_COPIES"


def test_a_wider_rule_takes_one_symbol_and_still_needs_apply_yes_and_a_backup(db, tmp_path, capsys):
    from app.models.trading import Candle
    from scripts.repair_candle_copies import main

    r = _seed(db)
    other = _add_dxy_like(db, r)
    n = db.query(Candle).filter(Candle.symbol == SYM).count()
    ids = {k: v.id for k, v in r.items()} | {"other": other.id}        # read before anything is deleted
    assert main(["--symbols", f"{SYM},{SYM}B", "--tfs", "1d", "--rule", "partner"]) == 2
    assert "exactly ONE symbol" in capsys.readouterr().out
    assert main(["--symbols", SYM, "--tfs", "1d", "--rule", "partner"]) == 0            # dry run
    out = capsys.readouterr().out
    assert "DRY RUN" in out and "RULE PARTNER" in out and "superseded 2026-01-15 21:00Z" in out
    assert "(differs: open+low+volume)" in out and db.query(Candle).filter(Candle.symbol == SYM).count() == n
    assert main(["--symbols", SYM, "--tfs", "1d", "--rule", "partner", "--apply", "--yes"]) == 0   # no backup
    assert "SKIPPED, NOTHING DELETED" in capsys.readouterr().out
    assert db.query(Candle).filter(Candle.symbol == SYM).count() == n
    assert main(["--symbols", SYM, "--tfs", "1d", "--rule", "partner", "--apply", "--yes",
                 "--dump-file", _backup(tmp_path, SYM)]) == 0
    out = capsys.readouterr().out
    assert "DELETED 5 proven copies" in out and "right-stamp rows unchanged" in out
    db.expire_all()
    left = {c.id for c in db.query(Candle).filter(Candle.symbol == SYM)}
    assert ids["other"] not in left and ids["other_volume"] not in left and ids["gap_late"] not in left
    assert ids["no_partner"] in left and ids["beside_change"] in left and ids["w3"] in left
    assert len(left) == n - 5


@pytest.fixture()
def names(client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    s.query(Candle).filter(Candle.symbol.in_((CANON, RAW, "RP5221X"))).delete(synchronize_session=False)
    s.commit()
    day = datetime(2026, 6, 1, 21, tzinfo=U)
    for i in range(6):                                                        # the canonical daily series
        _bar(s, day + timedelta(days=i), 100.0 + i, symbol=CANON)
    for i in range(4):                                                        # four exact copies under the raw name
        _bar(s, day + timedelta(days=i), 100.0 + i, symbol=RAW)
    _bar(s, day + timedelta(days=4), 104.0, vol=33.0, symbol=RAW)             # same prices, another volume
    _bar(s, day + timedelta(days=5) + H, 105.0, symbol=RAW)                   # the bar one hour late (repaired stamp)
    _bar(s, day + timedelta(days=30), 130.0, symbol=RAW)                      # ONLY under the raw name
    q = datetime(2026, 6, 1, 12, tzinfo=U)
    _bar(s, q, 50.0, tf="15m", symbol=CANON)
    _bar(s, q, 50.0, tf="15m", symbol=RAW)                                    # a copy on a fine timeframe
    _bar(s, q + H, 51.0, tf="15m", symbol=CANON)
    _bar(s, q + H + H, 51.0, tf="15m", symbol=RAW)                            # an hour away on 15m is ANOTHER bar
    s.commit()
    yield s
    s.query(Candle).filter(Candle.symbol.in_((CANON, RAW, "RP5221X"))).delete(synchronize_session=False)
    s.commit()
    s.close()


def test_a_raw_name_row_is_a_copy_only_when_the_canonical_series_holds_the_same_bar(names):
    from app.services.candle_audit import raw_name_proof

    rep = raw_name_proof(names, RAW, CANON)
    by = {t["tf"]: t for t in rep["tfs"]}
    assert rep["refused"] == "" and rep["rows"] == 9 and rep["left"] == 3 and len(rep["ids"]) == 6
    assert by["1d"]["kinds"] == {"LEFT — ONLY UNDER THE RAW NAME (the canonical series has no such bar)": 1,
                                 "LEFT — the canonical bar holds another VOLUME": 1,
                                 "copy (same stamp, five values)": 4,
                                 "copy of the bar one hour away (the repaired stamp)": 1}
    assert by["15m"]["removable"] == 1 and by["15m"]["left"] == 1, (
        "on 15m a bar one hour away is another bar, never a copy")
    assert len(raw_name_proof(names, RAW, CANON, rule="prices")["ids"]) == 7
    # a name the ingest does not fold could be written again tomorrow: refused, with nothing to delete
    no = raw_name_proof(names, "RP5221X", CANON)
    assert "not an alias at all" in no["refused"] and no["ids"] == []
    wrong = raw_name_proof(names, RAW, "GOLD")
    assert f"folds {RAW} into {CANON}, not GOLD" in wrong["refused"] and wrong["ids"] == []
    with pytest.raises(ValueError):
        raw_name_proof(names, CANON, CANON)


def test_the_raw_name_tool_deletes_only_proven_copies_behind_a_backup_and_never_the_canonical(names, tmp_path, capsys):
    from app.models.trading import Candle
    from scripts.remove_raw_name_series import main

    count = lambda sym: names.query(Candle).filter(Candle.symbol == sym).count()      # noqa: E731
    pair = f"{RAW}:{CANON}"
    assert main(["--pairs", pair]) == 0
    out = capsys.readouterr().out
    assert "DRY RUN — nothing is deleted" in out and "6 row(s) are proven copies" in out
    assert "only under the raw name, e.g. 2026-07-01 21:00Z" in out and (count(RAW), count(CANON)) == (9, 8)
    assert main(["--pairs", pair, "--apply"]) == 2 and "needs --yes" in capsys.readouterr().out
    assert main(["--pairs", pair, "--apply", "--yes"]) == 0
    assert "SKIPPED, NOTHING DELETED" in capsys.readouterr().out and count(RAW) == 9
    assert main(["--pairs", pair, "--apply", "--yes", "--dump-file", _backup(tmp_path, RAW, age_h=9)]) == 0
    assert "take the backup again" in capsys.readouterr().out and count(RAW) == 9
    assert main(["--pairs", f"RP5221X:{CANON}", "--apply", "--yes", "--dump-file", _backup(tmp_path, "RP5221X")]) == 0
    assert "REFUSED" in capsys.readouterr().out and (count(RAW), count(CANON)) == (9, 8)
    assert main(["--pairs", pair, "--apply", "--yes", "--dump-file", _backup(tmp_path, RAW)]) == 0
    out = capsys.readouterr().out
    assert f"DELETED 6 rows under {RAW}" in out and f"{CANON} rows unchanged (8)" in out
    assert "NOT YET — 3 row(s) are not a proven copy" in out and "TOTAL: deleted 6 · rows left under a raw name: 3" in out
    names.expire_all()
    assert (count(RAW), count(CANON)) == (3, 8), "the only copy of a bar, and a bar with another value, stay"
    assert main(["--pairs", pair, "--apply", "--yes", "--dump-file", _backup(tmp_path, RAW)]) == 0     # a second run
    assert "TOTAL: deleted 0" in capsys.readouterr().out and count(RAW) == 3
    assert main(["--pairs", "RP5221"]) == 2 and "RAW:CANONICAL" in capsys.readouterr().out


# ── v5.222 — the only copy of a bar is MOVED to the canonical name, never deleted ─────────────────────

def test_a_stamp_is_safe_to_move_only_where_the_old_reporters_clock_and_the_brokers_agree():
    from app.services.candle_audit import stamp_is_calendar_safe

    at = lambda *a: datetime(*a, tzinfo=U)                                    # noqa: E731
    assert stamp_is_calendar_safe(at(2026, 6, 1, 12)) and stamp_is_calendar_safe(at(2026, 12, 1, 12))
    assert stamp_is_calendar_safe(at(2026, 9, 19, 11, 45)) and stamp_is_calendar_safe(at(2026, 11, 7, 10, 21))
    assert not stamp_is_calendar_safe(at(2026, 10, 27, 12)), "25 Oct - 1 Nov: Europe had changed, the US had not"
    assert not stamp_is_calendar_safe(at(2026, 3, 15, 12)), "8 - 29 March: the US had changed, Europe had not"
    assert stamp_is_calendar_safe(datetime(2026, 6, 1, 12)), "a naive stamp is read as UTC"


def test_the_only_copy_of_a_bar_takes_the_canonical_name_and_nothing_else_does(names, tmp_path, capsys):
    from app.models.trading import Candle
    from app.services.candle_audit import raw_name_proof
    from scripts.remove_raw_name_series import main

    _bar(names, datetime(2026, 10, 27, 12, tzinfo=U), 77.0, tf="15m", symbol=RAW)     # only copy, inside a gap week
    names.commit()
    count = lambda sym: names.query(Candle).filter(Candle.symbol == sym).count()      # noqa: E731
    rep = raw_name_proof(names, RAW, CANON)
    assert len(rep["ids"]) == 6 and rep["left"] == 4 and len(rep["movable"]) == 1, (
        "of four rows left, one may move: 15m, outside a gap week, no canonical bar on its stamp. "
        "Not the 1d row, not the gap-week row, not the row whose canonical bar holds another volume")
    pair = f"{RAW}:{CANON}"
    assert main(["--pairs", pair, "--move-only-copies"]) == 0                                    # dry run
    out = capsys.readouterr().out
    assert "DRY RUN" in out and "1 can be MOVED to RP5221 (--move-only-copies); 1 stay whatever the flag" in out
    assert (count(RAW), count(CANON)) == (10, 8)
    assert main(["--pairs", pair, "--move-only-copies", "--apply", "--yes"]) == 0                # no backup
    assert "SKIPPED, NOTHING DELETED" in capsys.readouterr().out and (count(RAW), count(CANON)) == (10, 8)
    assert main(["--pairs", pair, "--move-only-copies", "--apply", "--yes", "--dump-file", _backup(tmp_path, RAW)]) == 0
    out = capsys.readouterr().out
    assert f"DELETED 6 rows under {RAW}" in out and f"{CANON} rows unchanged (8)" in out
    assert f"MOVED 1 row(s) to {CANON} — each was the only copy of its bar" in out and f"{CANON} rows 8 -> 9 (+1)" in out
    assert "NOT YET — 3 row(s)" in out
    names.expire_all()
    assert (count(RAW), count(CANON)) == (3, 9)
    moved = names.query(Candle).filter(Candle.symbol == CANON, Candle.tf == "15m",
                                       Candle.ts == datetime(2026, 6, 1, 14, tzinfo=U)).one()
    assert moved.close == 51.5 and moved.source == "t", "the bar keeps its values and who wrote it"
    left = {(c.tf, c.close) for c in names.query(Candle).filter(Candle.symbol == RAW)}
    assert left == {("1d", 130.5), ("1d", 104.5), ("15m", 77.5)}
    assert main(["--pairs", pair, "--move-only-copies", "--apply", "--yes", "--dump-file", _backup(tmp_path, RAW)]) == 0
    assert "TOTAL: deleted 0" in capsys.readouterr().out and (count(RAW), count(CANON)) == (3, 9)


def test_a_move_onto_a_taken_stamp_moves_nothing(names):
    from app.models.trading import Candle
    from app.services.candle_audit import move_to_canonical, raw_name_proof

    rep = raw_name_proof(names, RAW, CANON)
    (rid,) = rep["movable"]
    _bar(names, datetime(2026, 6, 1, 14, tzinfo=U), 99.0, tf="15m", symbol=CANON)     # the stamp is taken since
    names.commit()
    assert move_to_canonical(names, [rid], CANON) == 0
    names.expire_all()
    assert names.get(Candle, rid).symbol == RAW, "the unique key refused; the row stays where it was"
    assert move_to_canonical(names, [], CANON) == 0

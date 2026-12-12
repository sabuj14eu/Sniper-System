"""🔎 BOX WITNESS for the v2-lane fence — proves, on the LIVE database at one instant, that no v1 read model reads a
v2-lane row, and CHANGES NOTHING.

tests/test_lane_readers_fence.py proves the fence on fixtures. This proves it on the real rows:

  1. open ONE session / transaction (REPEATABLE READ on PostgreSQL, so both readings see one snapshot);
  2. call every v1 reader of `lane_observations` that the fence test lists, keep a stable hash + short summary;
  3. INSIDE THE SAME TRANSACTION delete the rows whose engine is in lane_words.V2_LANE_ENGINES (counted), flush,
     expire the session, clear every in-process cache those readers use (and bypass the 60-second ttl_cache);
  4. call every reader again and compare;
  5. ALWAYS roll back (try / finally), then count the v2 rows again in a FRESH session and print that the count is
     unchanged.

Nothing is committed: a `before_commit` guard raises if any reader tries to commit (the delete would otherwise
become permanent), and the script REFUSES to run when the connection is in autocommit mode (there a delete cannot
be rolled back).  Limit, stated: a reader that opens its OWN session would see only committed rows, i.e. still the
v2 rows; every reader below takes the session it is given.

    cd /srv/brotherbot && docker compose exec -T app python -m scripts.v2_fence_witness [--symbol GOLD]

Exit codes: 0 fence holds / nothing to test · 1 leak · 2 refused (autocommit, or no readable database)
· 3 incomplete (no leak seen, but a reader errored or was unstable and could not be judged) · 4 rollback check failed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

from sqlalchemy import event, func

CACHE_BYPASS_ENV = "PYTEST_CURRENT_TEST"     # services/read_cache.ttl_cache is bypassed when this is set


def _plain(x) -> str:
    return json.dumps(x, sort_keys=True, default=str)


def build_readers(db, sym: str) -> dict:
    """name -> zero-argument callable. KEEP IN STEP with tests/test_lane_readers_fence._readers (a test compares
    the two key sets)."""
    from app.routers.api_evidence import evidence_lanes_feed
    from app.routers.workspace import radar_rows
    from app.services import adaptive_profile, collector, collector_v2, desk, evidence_integrity as ei
    from app.services import lane_cells, market_behaviour, source_cards

    sc = source_cards
    return {
        "desk.distance_confounders": lambda: desk.distance_confounders(db),
        "desk.fill_rate_by_distance": lambda: desk.fill_rate_by_distance(db),
        "ei.distance_funnel": lambda: ei.distance_funnel(db),
        "ei.contamination_report": lambda: ei.contamination_report(db),
        "ei.distance_consistency": lambda: ei.distance_consistency(db),
        "ei._far_rows": lambda: sorted(r.id for r in ei._far_rows(db)),
        "ei.news_cut": lambda: ei.news_cut(db),
        "ei.mfe_mae_report": lambda: ei.mfe_mae_report(db),
        "ei.birth_provenance": lambda: ei.birth_provenance(db),
        "ei.far_bucket_arithmetic": lambda: ei.far_bucket_arithmetic(db),
        "ei.far_bucket_cuts": lambda: ei.far_bucket_cuts(db),
        "market_behaviour.evidence": lambda: market_behaviour.evidence(db, sym, "TRENDING"),
        "lane_cells.compute": lambda: lane_cells.compute(db),
        "lane_cells.compute_plans": lambda: lane_cells.compute_plans(db),
        "source_cards._plan_rows": lambda: sorted(map(str, sc._plan_rows(db))),
        "source_cards._plans_proposed": lambda: sc._plans_proposed(db),
        "adaptive_profile.symbol_card": lambda: adaptive_profile.symbol_card(db, sym),
        # 5.253: only the lane-derived part. The whole row carries clock ages (candle age_min, bias stale_h) that
        # move between two calls on a live box (box run of 3 Dec: UNSTABLE); `adaptive` is what reads lane rows.
        "workspace.radar_rows": lambda: [{"symbol": r.get("symbol"), "adaptive": r.get("adaptive")}
                                         for r in radar_rows(db, [sym])],
        "collector.coverage": lambda: collector.coverage(db),
        "collector_v2.compare": lambda: collector_v2.compare(db),
        "api_evidence.feed": lambda: {k: v for k, v in evidence_lanes_feed(symbol=sym, db=db, who="witness",
                                                                            limit=1000).items() if k != "as_of"},
    }


def clear_caches() -> list[str]:
    """Empty every in-process cache the readers use. Returns the names cleared (printed, so a new cache that is
    not in this list is visible as a gap)."""
    cleared = []
    for mod, names in (("app.services.market_behaviour", ("_CACHE", "_EV_CACHE")),
                       ("app.services.lanes_v2", ("_BOARD_CACHE",)),
                       ("app.services.feed_clock", ("_CACHE",)),
                       ("app.services.position_card", ("_CACHE",))):
        try:
            m = __import__(mod, fromlist=["x"])
        except Exception:                                    # noqa: BLE001 — a missing module is not a cache
            continue
        for n in names:
            d = getattr(m, n, None)
            if isinstance(d, dict):
                d.clear()
                cleared.append(f"{mod.rsplit('.', 1)[-1]}.{n}")
    return cleared


def _digest(value) -> tuple[str, str, str]:
    s = _plain(value)
    h = hashlib.sha256(s.encode()).hexdigest()[:12]
    return s, h, f"{len(s)} chars"


def _short_diff(a: str, b: str) -> str:
    i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    lo = max(0, i - 25)
    return f"first difference at char {i}: before ...{a[lo:i + 35]!r}  after ...{b[lo:i + 35]!r}  (len {len(a)} -> {len(b)})"


_SAVEPOINT_RELEASE = {"on": False}


def _call(db, fn, nested: bool):
    """One reader call; on PostgreSQL inside a savepoint so one failing statement cannot poison the transaction."""
    if nested:
        # 5.252: RELEASING a savepoint fires SQLAlchemy's `before_commit` too, so the commit guard refused every
        # reader on PostgreSQL (first box run, 3 Dec: 21 of 21 NOT JUDGED). The guard is lifted ONLY for the
        # savepoint's own release; a reader's own commit happens inside fn(), where it is still refused.
        sp = db.begin_nested()
        try:
            result = _plain(fn())
        except BaseException:
            sp.rollback()
            raise
        _SAVEPOINT_RELEASE["on"] = True
        try:
            sp.commit()
        finally:
            _SAVEPOINT_RELEASE["on"] = False
        return result
    return _plain(fn())


def main(argv=None, session_factory=None, readers_factory=None, out=print) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--symbol", default="", help="symbol for the per-symbol readers (default: the symbol with most v2 rows)")
    args = ap.parse_args(argv)

    from app.models.trading import LaneObservation as L
    from app.services.lane_words import V2_LANE_ENGINES

    if session_factory is None:
        from app.database import SessionLocal as session_factory   # noqa: N813
    readers_factory = readers_factory or build_readers

    def count_v2(s, upto=None) -> int:
        q = s.query(func.count(L.id)).filter(L.engine.in_(V2_LANE_ENGINES))
        if upto is not None:
            q = q.filter(L.id <= upto)                         # only the rows that existed when the witness began
        return q.scalar() or 0

    db = session_factory()
    prior_env = os.environ.get(CACHE_BYPASS_ENV)
    rolled_back = False
    try:
        dialect = db.get_bind().dialect.name
        nested = dialect != "sqlite"
        conn = db.connection()
        iso = str(conn.get_isolation_level() or "").upper()
        opt = str(conn.get_execution_options().get("isolation_level") or "").upper()
        try:                                                  # the DBAPI connection's own flag (psycopg2 / psycopg3)
            raw_ac = bool(getattr(conn.connection.dbapi_connection, "autocommit", False) is True)
        except Exception:                                     # noqa: BLE001 — unreadable is not autocommit
            raw_ac = False
        if "AUTOCOMMIT" in (iso, opt) or raw_ac or getattr(db, "autocommit", False):
            out("REFUSED: the session is in AUTOCOMMIT mode - a delete could not be rolled back. Nothing was read or changed.")
            return 2
        if dialect == "postgresql":                           # one snapshot for both readings. Checked for autocommit
            db.rollback()                                     # FIRST (above, on the connection as configured); only then
            db.connection(execution_options={"isolation_level": "REPEATABLE READ"})   # is it switched, before any statement
        if not db.in_transaction():
            out("REFUSED: no open transaction. Nothing was read or changed.")
            return 2

        def _no_commit(_session):
            if _SAVEPOINT_RELEASE["on"]:
                return                                        # the witness's own savepoint release, not a commit
            raise RuntimeError("a reader tried to COMMIT inside the witness transaction - refused, rolling back")

        event.listen(db, "before_commit", _no_commit)
        os.environ[CACHE_BYPASS_ENV] = "v2_fence_witness"     # bypass the 60 s ttl_cache of the read models

        n_before_total = count_v2(db)
        max_id_before = db.query(func.max(L.id)).filter(L.engine.in_(V2_LANE_ENGINES)).scalar() or 0
        out(f"v2-lane fence witness · dialect {dialect} · isolation {'REPEATABLE READ (was ' + (iso or 'default') + ')' if dialect == 'postgresql' else (iso or 'default')} · engines {list(V2_LANE_ENGINES)}")
        out(f"v2 rows seen: {n_before_total}")
        if n_before_total == 0:
            out("VERDICT: NOTHING TO TEST — 0 v2 rows (is BB_LANES_V2_RECORD on and has one sweep run?)")
            return 0
        sym = args.symbol.strip().upper()
        if not sym:
            top = (db.query(L.symbol, func.count(L.id)).filter(L.engine.in_(V2_LANE_ENGINES))
                   .group_by(L.symbol).order_by(func.count(L.id).desc()).first())
            sym = top[0] if top else ""
        out(f"symbol for the per-symbol readers: {sym}")

        readers = readers_factory(db, sym)
        before, state = {}, {}
        cleared = clear_caches()
        for name, fn in readers.items():
            try:
                a, b = _call(db, fn, nested), _call(db, fn, nested)
            except Exception as exc:                          # noqa: BLE001 — a reader's fault is a state
                state[name] = f"ERROR {type(exc).__name__}: {str(exc)[:80]}"
                continue
            if a != b:
                state[name] = "UNSTABLE (two identical calls differ)"
                continue
            before[name] = a
        deleted = db.query(L).filter(L.engine.in_(V2_LANE_ENGINES)).delete(synchronize_session=False)
        db.flush()
        db.expire_all()
        cleared += clear_caches()
        out(f"deleted INSIDE the transaction (not committed): {deleted} v2 rows; caches cleared: {sorted(set(cleared))}")
        left = count_v2(db)
        if left:
            out(f"WARNING: {left} v2 rows still visible after the delete")

        same, leaks = [], []
        for name, fn in readers.items():
            if name in state:
                out(f"  {name:<34} NOT JUDGED  {state[name]}")
                continue
            try:
                after = _call(db, fn, nested)
            except Exception as exc:                          # noqa: BLE001
                state[name] = f"ERROR {type(exc).__name__}: {str(exc)[:80]}"
                out(f"  {name:<34} NOT JUDGED  {state[name]}")
                continue
            sb, hb, _ = _digest(json.loads(before[name]))
            sa, ha, _ = _digest(json.loads(after))
            if sb == sa:
                same.append(name)
                out(f"  {name:<34} SAME        {hb}  ({len(sb)} chars)")
            else:
                leaks.append(name)
                out(f"  {name:<34} DIFFERENT   {hb} -> {ha}  {_short_diff(sb, sa)}")
        n_judged = len(same) + len(leaks)
    except BaseException as exc:                              # noqa: BLE001 — report, then the finally rolls back
        out(f"FAULT: {type(exc).__name__}: {str(exc)[:200]} - rolling back")
        raise
    finally:
        try:
            db.rollback()
            rolled_back = True
        finally:
            db.close()
            if prior_env is None:
                os.environ.pop(CACHE_BYPASS_ENV, None)
            else:
                os.environ[CACHE_BYPASS_ENV] = prior_env

    fresh = session_factory()
    try:
        # 5.253: on a live box the sweeper records NEW v2 rows while the witness runs (box run of 3 Dec: 440 -> 454
        # read as a failed rollback). The rollback is judged on the rows that existed at the start; new ones are named.
        n_after = count_v2(fresh, upto=max_id_before)
        n_new = count_v2(fresh) - n_after
    finally:
        fresh.close()
    restored = rolled_back and n_after == n_before_total
    out(f"recorded by the sweeper while this ran (not touched by the witness): {n_new} new v2 rows")
    out(f"after ROLLBACK, counted in a fresh session: v2 rows {n_after} (before {n_before_total}) - "
        f"{'unchanged' if restored else 'NOT UNCHANGED'}")
    if not restored:
        out(f"VERDICT: ROLLBACK CHECK FAILED - v2 rows before {n_before_total}, after {n_after}; look at the database now")
        return 4
    tail = f"NOTHING WAS CHANGED (rolled back; v2 rows before {n_before_total}, after {n_after})"
    if leaks:
        out(f"VERDICT: LEAK in {', '.join(leaks)} - the output changed when {deleted} v2 rows were removed · {tail}")
        return 1
    if state:
        out(f"VERDICT: INCOMPLETE - {n_judged} readers identical with and without {deleted} v2 rows, but "
            f"{len(state)} could not be judged ({', '.join(sorted(state))}) · {tail}")
        return 3
    out(f"VERDICT: FENCE HOLDS — {n_judged} readers identical with and without {deleted} v2 rows · {tail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

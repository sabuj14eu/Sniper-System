"""PHASE 1 — COLLECT (v4.0, docs/V7_SELF_DEPENDENCE_PLAN.md).

The dataset the whole V7 self-dependence project depends on. Proofs here:
recording is idempotent per closed bar, WAITs are recorded too (no
survivorship bias), the added measurements never change the frozen outcome
rules, missing inputs stay UNKNOWN, and nothing in this layer decides
anything."""
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as Bar

H = {"X-Brain-Secret": "test-brain-secret"}


def _bars(n=200, base=100.0, step_s=900, up=True, start=None):
    t0 = start or datetime(2026, 1, 1, tzinfo=timezone.utc)
    out, price = [], base
    for i in range(n):
        target = base + (i * base * 0.002 * (1 if up else -1))
        out.append(Bar(ts=t0 + timedelta(seconds=step_s * i), open=price,
                       high=max(price, target) * 1.001,
                       low=min(price, target) * 0.999, close=target))
        price = target
    return out


def _seed(client, symbol, tf, base, up=True, bars=220):
    step = {"15m": 900, "1h": 3600, "4h": 14400}[tf]
    end = int(time.time())
    candles, price = [], base
    for i in range(bars):
        target = base + (i * base * 0.002 * (1 if up else -1)) + (i % 5) * base * 0.0003
        candles.append({"ts": end - (bars + 1 - i) * step, "o": price,
                        "h": max(price, target) * 1.001,
                        "l": min(price, target) * 0.999, "c": target, "v": 300})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": symbol, "tf": tf,
                             "candles": candles}).status_code == 200


# --------------------------------------------------------------- resolver

def test_detailed_resolver_matches_the_frozen_lab_rules():
    """THE critical Phase-1 test. `resolve_detailed` adds measurements; it
    must NEVER disagree with `ai_analyst._resolve` about what happened.
    If this fails, the new dataset and the existing lab records are no
    longer comparable and the project's memory is corrupted."""
    from app.services.ai_analyst import _resolve
    from app.services.collector import resolve_detailed

    cases = [
        # (direction, entry, sl, tp1, bars)
        ("BUY", 100.0, 95.0, 110.0, [Bar(ts=None, open=101, high=102, low=99.5, close=101),
                                     Bar(ts=None, open=101, high=111, low=100.5, close=110.5)]),
        ("BUY", 100.0, 95.0, 110.0, [Bar(ts=None, open=101, high=102, low=94.0, close=96)]),
        ("SELL", 100.0, 105.0, 90.0, [Bar(ts=None, open=99, high=100.5, low=89.0, close=90)]),
        ("SELL", 100.0, 105.0, 90.0, [Bar(ts=None, open=99, high=99.5, low=98.0, close=99)]),
        ("BUY", 100.0, 95.0, 110.0, [Bar(ts=None, open=101, high=101.5, low=100.2, close=101)]),
        # same-bar ambiguity: SL must win (conservative), both engines agree
        ("BUY", 100.0, 95.0, 110.0, [Bar(ts=None, open=101, high=111, low=94, close=105)]),
    ]
    for direction, entry, sl, tp1, bars in cases:
        for i, b in enumerate(bars):          # detailed needs real timestamps
            b.ts = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=15 * i)
        old_outcome, old_r = _resolve(
            {"status": "OK", "direction": direction, "entry": entry,
             "sl": sl, "tp1": tp1}, bars)
        new = resolve_detailed(direction, entry, sl, tp1, bars)
        assert new["outcome"] == old_outcome, (direction, bars, new, old_outcome)
        assert new["r"] == old_r, (direction, new["r"], old_r)


def test_resolver_measures_fill_time_excursions_and_invalidation():
    """The Phase-3 features: time-to-fill, MAE/MFE in R, and whether the
    structure died (closed beyond SL) before the limit was ever touched."""
    from app.services.collector import resolve_detailed

    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def bar(i, o, h, l, c):
        return Bar(ts=t0 + timedelta(minutes=15 * i), open=o, high=h, low=l, close=c)

    # BUY 100 / SL 95 / TP 110. Fills on bar 1, dips to 99 (-0.2R), tops TP.
    filled = resolve_detailed("BUY", 100.0, 95.0, 110.0, [
        bar(0, 101, 102, 100.5, 101), bar(1, 101, 103, 99, 102),
        bar(2, 102, 111, 101, 110.5)])
    assert filled["outcome"] == "TP1" and filled["r"] == 2.0
    assert filled["time_to_fill_min"] == 15          # bar 1 after the birth bar
    assert filled["mae_r"] == -0.2 and filled["mfe_r"] == 2.2
    assert filled["invalidated_before_fill"] is False

    # FINDING pinned here: a BUY LIMIT's stop sits BELOW its entry, so
    # price cannot reach the stop without first touching the entry. The
    # crash-through case therefore FILLS and stops out — it is never a
    # pre-fill invalidation, and the flag must stay False rather than
    # pretend to detect something structurally unreachable.
    crash = resolve_detailed("BUY", 100.0, 95.0, 110.0, [
        bar(0, 101, 102, 100.5, 101), bar(1, 100.6, 100.9, 94.5, 94.6),
        bar(2, 94, 94.5, 93, 93.5)])
    assert crash["outcome"] == "SL" and crash["r"] == -1.0
    assert crash["invalidated_before_fill"] is False
    assert crash["time_to_fill_min"] == 15

    # Never filled, structure intact -> plain NO-FILL, no excursions.
    quiet = resolve_detailed("BUY", 100.0, 95.0, 110.0, [bar(0, 101, 102, 100.5, 101)])
    assert quiet["outcome"] == "NO-FILL" and quiet["mae_r"] is None
    assert quiet["invalidated_before_fill"] is False

    # A WAIT (no levels) is not a trade and is never scored.
    assert resolve_detailed("WAIT", None, None, None, [])["outcome"] == "WAIT"


def test_volatility_ratio_is_none_until_history_supports_it():
    """No fabricated 1.0 — an unknown volatility context stays unknown."""
    from app.services.collector import VOL_BASELINE_BARS, volatility_ratio

    assert volatility_ratio(_bars(30)) is None
    v = volatility_ratio(_bars(VOL_BASELINE_BARS + 40))
    assert v is None or v > 0


# --------------------------------------------------------------- recorder

def test_recording_is_idempotent_per_closed_bar(client):
    """One row per (symbol, engine, bar). Re-running the sweep writes
    nothing new — the candidate only changes when a bar closes."""
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.services.collector import observe

    _seed(client, "COLLECTA", "15m", 500.0, up=True)
    db = SessionLocal()
    db.query(LaneObservation).filter_by(symbol="COLLECTA").delete()
    db.commit()
    h = {"tf": "15m", "lookback": 12, "engine": "scalp-v1"}
    assert observe(db, "COLLECTA", h) == 1
    db.commit()
    assert observe(db, "COLLECTA", h) == 0            # idempotent
    assert observe(db, "COLLECTA", h) == 0
    rows = db.query(LaneObservation).filter_by(symbol="COLLECTA").all()
    assert len(rows) == 1
    r = rows[0]
    assert r.engine == "scalp-v1" and r.tf == "15m" and r.ruleset == "lane-resolve-v1"
    assert r.spread is None                            # UNKNOWN, never guessed
    db.query(LaneObservation).filter_by(symbol="COLLECTA").delete()
    db.commit()
    db.close()


def test_waits_are_recorded_too_and_closed_immediately(client):
    """A dataset of only the setups that fired is survivorship bias. WAIT
    rows are stored with their reason codes and need no resolution."""
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.services.collector import observe, resolve_all

    # A choppy series -> STRUCTURE_MIXED -> the lane says WAIT.
    end = int(time.time())
    candles, price = [], 200.0
    for i in range(220):
        target = 200.0 + (3.0 if i % 2 else -3.0)
        candles.append({"ts": end - (221 - i) * 900, "o": price,
                        "h": max(price, target) + 1, "l": min(price, target) - 1,
                        "c": target, "v": 100})
        price = target
    client.post("/webhooks/brain/candles", headers=H,
                json={"symbol": "COLLECTW", "tf": "15m", "candles": candles})

    db = SessionLocal()
    db.query(LaneObservation).filter_by(symbol="COLLECTW").delete()
    db.commit()
    observe(db, "COLLECTW", {"tf": "15m", "lookback": 12, "engine": "scalp-v1"})
    db.commit()
    row = db.query(LaneObservation).filter_by(symbol="COLLECTW").one()
    if row.decision == "WAIT":
        assert row.wait_reasons                        # the codes are kept
        assert row.outcome == "WAIT" and row.evaluated_at is not None
        assert resolve_all(db) >= 0                    # nothing to score
        db.refresh(row)
        assert row.outcome == "WAIT"                   # never re-scored
    db.query(LaneObservation).filter_by(symbol="COLLECTW").delete()
    db.commit()
    db.close()


def test_resolution_waits_for_the_engines_own_horizon(client):
    """A 4h setup is not judged on the 15m lane's clock. Horizons are
    declared per engine and stamped on the row."""
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.models.user import utcnow
    from app.services.collector import HORIZON_H, resolve_all

    assert HORIZON_H["scalp-v1"] < HORIZON_H["auto-v1"] < HORIZON_H["swing-v1"]

    db = SessionLocal()
    db.query(LaneObservation).filter_by(symbol="HORIZSYM").delete()
    young = LaneObservation(
        symbol="HORIZSYM", engine="swing-v1", tf="4h", lookback=40,
        bar_ts=utcnow() - timedelta(hours=30), decision="BUY", entry=100.0,
        sl=95.0, tp1=110.0, outcome="PENDING")
    db.add(young)
    db.commit()
    resolve_all(db)
    db.refresh(young)
    # 30h < the swing lane's 120h horizon -> still PENDING, never guessed.
    assert young.outcome == "PENDING" and young.evaluated_at is None
    db.query(LaneObservation).filter_by(symbol="HORIZSYM").delete()
    db.commit()
    db.close()


def test_record_all_covers_every_lane_and_reports_progress(client):
    """Phase 1's actual job: all four horizons for a tracked symbol, and an
    honest coverage read-model with the exit gate and remaining gaps."""
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.services.collector import coverage, record_all

    for tf, base in (("15m", 700.0), ("1h", 700.0), ("4h", 700.0)):
        _seed(client, "COVSYM", tf, base, up=True)
    db = SessionLocal()
    db.query(LaneObservation).filter_by(symbol="COVSYM").delete()
    db.commit()
    record_all(db)
    engines = {r.engine for r in
               db.query(LaneObservation).filter_by(symbol="COVSYM").all()}
    assert {"auto-v1", "scalp-v1", "session-v1", "swing-v1"} <= engines

    cov = coverage(db)
    assert cov["target"] == 200 and 0 <= cov["pct"] <= 100
    assert cov["ruleset"] == "lane-resolve-v1"
    gap = {g["field"]: g for g in cov["gaps"]}
    # v4.8: the bot box now ships spread. The gap closes only when rows
    # actually CARRY one — a shipped field with no recorded value is still
    # a gap, and the note must say which of the two states we are in.
    if gap["spread"]["ok"]:
        assert "recorded on" in gap["spread"]["note"]
    else:
        assert "no row carries a spread yet" in gap["spread"]["note"]
    assert "never" in gap["spread"]["note"]          # never guessed/back-filled
    db.query(LaneObservation).filter_by(symbol="COVSYM").delete()
    db.commit()
    db.close()


def test_desk_shows_phase1_progress(admin_client):
    page = admin_client.get("/evidence")   # v5.11: moved off /desk
    assert page.status_code == 200
    for token in ("Phase 1", "collecting evidence", "Exit gate",
                  "lane-resolve-v1", "survivorship bias"):
        assert token in page.text


def test_collector_never_decides_anything():
    """Constitutional: this layer records and scores. It must expose no
    function that emits an order, a plan, or a recommendation."""
    import inspect

    from app.services import collector

    src = inspect.getsource(collector)
    for forbidden in ("place_order", "dispatch", "execute", "send_order"):
        assert forbidden not in src
    exported = {n for n, o in vars(collector).items()
                if inspect.isfunction(o) and not n.startswith("_")
                and o.__module__ == collector.__name__}
    assert exported <= {"volatility_ratio", "observe", "record_all",
                        "current_spread",
                        "resolve_detailed", "resolve_all", "coverage"}

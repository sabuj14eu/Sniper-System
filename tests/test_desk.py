"""v3.19 Trade Desk — ask ANY asset for its nearest levels, on demand.

Proofs: the desk never invents a level, a stale feed yields no entry, the
intraday lane agrees exactly with the shared snapshot (never a second
opinion for the same instant), the swing lane applies the SAME disclosed
rules on 4h, and distance is expressed in ATR so it means the same thing
on GOLD and EURUSD. Paper only — production levels stay the planner's."""
import time

H = {"X-Brain-Secret": "test-brain-secret"}


def _trend(client, symbol, tf, base, up=True, bars=200, stale_days=0):
    step = {"5m": 300, "15m": 900, "1h": 3600, "4h": 14400}[tf]
    end = int(time.time()) - stale_days * 86400
    candles, price = [], base
    for i in range(bars):
        target = base + (i * base * 0.002 * (1 if up else -1)) + (i % 5) * base * 0.0004
        candles.append({"ts": end - (bars + 1 - i) * step, "o": price,
                        "h": max(price, target) * 1.001,
                        "l": min(price, target) * 0.999,
                        "c": target, "v": 400})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": symbol, "tf": tf,
                             "candles": candles}).status_code == 200


def test_distance_is_measured_in_atr_not_raw_price():
    """'Nearest entry' must scale with the instrument: 5 points is nothing
    on GOLD and everything on EURUSD."""
    from app.services.desk import distance_note

    assert distance_note(4000.0, 4000.5, 10.0)["state"] == "AT ZONE"
    assert distance_note(4000.0, 4008.0, 10.0)["state"] == "NEAR"
    assert distance_note(4000.0, 4025.0, 10.0)["state"] == "APPROACHING"
    assert distance_note(4000.0, 4400.0, 10.0)["state"] == "FAR"
    far = distance_note(4000.0, 4400.0, 10.0)
    assert far["atr_away"] == 40.0 and far["pct_away"] == 10.0
    # Missing inputs are UNKNOWN, never a guessed distance.
    assert distance_note(None, 1.0, 1.0)["state"] == "UNKNOWN"
    assert distance_note(1.0, None, 1.0)["state"] == "UNKNOWN"
    assert distance_note(1.0, 1.0, None)["state"] == "UNKNOWN"


def test_swing_lane_needs_history_and_freshness(client):
    """No 4h history ⇒ NO_HISTORY. Stale 4h feed ⇒ DATA_STALE and no
    entry. Neither ever produces a manufactured level."""
    from app.database import SessionLocal
    from app.services.desk import MIN_BARS, swing_candidate

    db = SessionLocal()
    empty = swing_candidate(db, "NOSWINGSYM")
    assert empty["decision"] == "WAIT" and "NO_HISTORY" in empty["reasons"]
    assert str(MIN_BARS) in empty["note"]
    assert "entry" not in empty

    _trend(client, "SWINGSTALE", "4h", 100.0, up=True, stale_days=10)
    stale = swing_candidate(db, "SWINGSTALE")
    assert stale["decision"] == "WAIT" and "DATA_STALE" in stale["reasons"]
    assert stale.get("entry") is None
    db.close()


def test_swing_uses_the_same_rules_as_the_intraday_engine(client):
    """swing-v1 is auto-v1's arithmetic on 4h: BUY LIMIT at the structural
    low, SL exactly 1 ATR beyond it, TP at the opposite structural level."""
    from app.database import SessionLocal
    from app.services.autonomous import SL_ATR
    from app.services.desk import swing_candidate

    _trend(client, "SWINGUP", "4h", 500.0, up=True)
    db = SessionLocal()
    c = swing_candidate(db, "SWINGUP")
    assert c["engine"] == "swing-v1" and c["tf"] == "4h"
    if c["decision"] == "BUY":
        assert c["order_type"] == "BUY LIMIT"
        assert abs(c["entry"] - c["recent_low"]) < max(c["recent_low"] * 1e-6, 0.01)
        assert abs(c["sl"] - (c["entry"] - SL_ATR * c["atr"])) < max(c["atr"] * 0.02, 0.01)
        assert abs(c["tp1"] - c["recent_high"]) < max(c["recent_high"] * 1e-6, 0.01)
        assert c["rr1"] >= 1.0
        assert "distance" in c and c["distance"]["state"] in (
            "AT ZONE", "NEAR", "APPROACHING", "FAR")
    else:
        assert c["reasons"]                      # honest WAIT with codes
    db.close()


def test_desk_intraday_matches_the_shared_snapshot(client):
    """The desk must never be a second opinion: its intraday lane IS the
    autonomous candidate from the same DecisionSnapshot the other pages
    read, and the production plan travels beside it, clearly separate."""
    from app.database import SessionLocal
    from app.services.autonomous import autonomous_candidate
    from app.services.decision_snapshot import build_decision_snapshot
    from app.services.desk import desk_view

    _trend(client, "DESKSYM", "15m", 300.0, up=True)
    db = SessionLocal()
    v = desk_view(db, "DESKSYM")
    ds = build_decision_snapshot(db, "DESKSYM")
    expect = autonomous_candidate(ds)
    assert v["intraday"]["decision"] == expect["decision"]
    if expect.get("entry"):
        assert v["intraday"]["entry"] == expect["entry"]
    # Production plan is present and is NOT the paper candidate.
    assert "plan" in v and v["plan"].get("status") in (
        "READY", "WAIT", "NO TRADE", None)
    assert v["swing"]["engine"] == "swing-v1"
    db.close()


def test_desk_page_renders_all_horizons_with_why(admin_client, client):
    from app.database import SessionLocal
    from app.services.desk import tracked_symbols

    _trend(client, "PAGESYM", "15m", 200.0, up=True)
    _trend(client, "PAGESYM", "4h", 200.0, up=True)
    db = SessionLocal()
    assert "PAGESYM" in tracked_symbols(db)
    db.close()

    page = admin_client.get("/desk?symbol=PAGESYM")
    assert page.status_code == 200
    for token in ("Trade Desk", "Production plan", "⚡ Scalp", "🟩 Intraday",
                  "🕐 Session", "🟪 Swing", "PAGESYM", "PAPER",
                  "only executable", "nothing on this page places",
                  "never says a trade is good"):
        assert token in page.text
    # An unknown symbol falls back instead of 500ing or inventing data.
    assert admin_client.get("/desk?symbol=NOPE").status_code == 200


def test_validity_explains_why_and_never_calls_a_trade_good():
    """v3.20: the WHY block is auditable and honest — it names each
    condition, refuses R:R as evidence, flags a ratio inflated by a distant
    entry, and can never rank a setup above PLAUSIBLE."""
    from app.services.desk import validity

    far = {"decision": "BUY", "structure": "HH/HL", "tf": "15m",
           "freshness": "LIVE", "age_min": 3, "rr1": 6.78,
           "distance": {"state": "FAR", "atr_away": 6.24}}
    v = validity(far, news="LOW", bias="neutral",
                 history={"key": "HH/HL-BUY", "n": 0})
    assert v["verdict"] == "WATCH ONLY — not reachable now"
    joined = " ".join(v["warnings"])
    assert "INFLATED BY DISTANCE" in joined          # the real GOLD critique
    assert "never scored this setup class" in " ".join(
        c["detail"] for c in v["checks"])
    assert any("NOT evidence of quality" in c["detail"] for c in v["checks"])

    # Reachable + conditions hold, but no sample -> UNPROVEN, never "good".
    near = {**far, "rr1": 2.0, "distance": {"state": "NEAR", "atr_away": 0.6}}
    v2 = validity(near, news="LOW", bias="bullish",
                  history={"key": "HH/HL-BUY", "n": 3, "expectancy": 0.4,
                           "verdict": "LOW SAMPLE"})
    assert v2["verdict"].startswith("UNPROVEN")

    # A measured sample is the ONLY way to reach the top rung.
    v3 = validity(near, news="LOW", bias="bullish",
                  history={"key": "HH/HL-BUY", "n": 40, "expectancy": 0.3,
                           "verdict": "MODERATE SAMPLE"})
    assert v3["verdict"].startswith("PLAUSIBLE")
    for verdict in (v["verdict"], v2["verdict"], v3["verdict"]):
        assert "GOOD" not in verdict.upper() and "STRONG" not in verdict.upper()

    # A conflicting bias or HIGH news fails the conditions outright.
    v4 = validity(near, news="HIGH", bias="bearish",
                  history={"key": "HH/HL-BUY", "n": 40})
    assert v4["verdict"] == "CONDITIONS NOT MET"
    assert validity({"decision": "WAIT"})["verdict"] == "NO SETUP"


def test_every_horizon_uses_the_same_rules(client):
    """Scalp/session/swing are ONE engine at three lookbacks — a scalp is a
    nearer structure, never a different strategy."""
    from app.database import SessionLocal
    from app.services.autonomous import SL_ATR
    from app.services.desk import HORIZONS, tf_candidate

    for tf in ("15m", "1h", "4h"):
        _trend(client, "MULTISYM", tf, 1000.0, up=True)
    db = SessionLocal()
    for h in HORIZONS:
        c = tf_candidate(db, "MULTISYM", h["tf"], h["lookback"], h["engine"])
        assert c["engine"] == h["engine"] and c["tf"] == h["tf"]
        assert c["lookback"] == h["lookback"]
        if c.get("entry"):
            # identical arithmetic at every horizon
            assert abs(c["sl"] - (c["entry"] - SL_ATR * c["atr"])) < max(c["atr"] * 0.02, 0.01)
            assert c["rr1"] >= 1.0
        else:
            assert c["reasons"]
    db.close()


def test_entry_distance_is_recorded_for_later_measurement(client):
    """v3.21: every candidate stores the distance it was BORN at. Without
    that stored number, 'is 6 ATR too far?' can only be answered by
    opinion — and suppressing far candidates would delete the evidence."""
    from app.database import SessionLocal
    from app.services.autonomous import autonomous_candidate
    from app.services.decision_snapshot import build_decision_snapshot

    _trend(client, "DISTSYM", "15m", 800.0, up=True)
    db = SessionLocal()
    c = autonomous_candidate(build_decision_snapshot(db, "DISTSYM"))
    if c.get("entry"):
        assert c["entry_dist_atr"] is not None and c["entry_dist_atr"] >= 0
    db.close()


def test_fill_rate_by_distance_reads_the_phase1_dataset(client):
    """v4.11 REGRESSION LOCK. This table answers the far-entry question,
    and it read `decision_records` (~38 evaluated auto-lane rounds) while
    `lane_observations` already held 412 resolved candidates across four
    engines. The desk printed INSUFFICIENT DATA on every bucket with the
    answer sitting in another table. It must read the Phase-1 dataset.
    """
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.models.user import utcnow
    from app.services.desk import fill_rate_by_distance

    db = SessionLocal()
    db.query(LaneObservation).filter_by(symbol="DISTSYM").delete()
    db.commit()
    base = {b["label"]: b for b in fill_rate_by_distance(db)}
    assert ">3 ATR" in base and "≤0.5 ATR" in base
    for b in base.values():
        assert b["fill_pct"] is None or 0 <= b["fill_pct"] <= 100

    def obs(engine, dist, outcome, r=None):
        return LaneObservation(
            symbol="DISTSYM", engine=engine, tf="15m", lookback=40,
            bar_ts=utcnow(), decision="BUY", entry=100.0, sl=95.0, tp1=110.0,
            entry_dist_atr=dist, outcome=outcome, outcome_r=r,
            evaluated_at=utcnow())

    db.add_all([obs("auto-v1", 4.2, "NO-FILL"),
                obs("scalp-v1", 4.9, "SL", -1.0),
                obs("auto-v1", 0.3, "TP1", 2.0)])
    db.commit()

    got = {b["label"]: b for b in fill_rate_by_distance(db)}
    far = got[">3 ATR"]
    assert far["n"] == base[">3 ATR"]["n"] + 2
    assert far["no_fill"] == base[">3 ATR"]["no_fill"] + 1
    assert far["filled"] == base[">3 ATR"]["filled"] + 1     # the SL counts
    # engines are NOT pooled silently — their horizons differ
    assert far["engines"]["auto-v1"] >= 1 and far["engines"]["scalp-v1"] >= 1
    near = got["≤0.5 ATR"]
    assert near["n"] == base["≤0.5 ATR"]["n"] + 1

    # and a caller can isolate one engine, which is the honest comparison
    only = {b["label"]: b for b in fill_rate_by_distance(db, engine="scalp-v1")}
    assert only[">3 ATR"]["engines"].get("auto-v1") is None

    db.query(LaneObservation).filter_by(symbol="DISTSYM").delete()
    db.commit()
    db.close()


def test_invalidation_level_is_derived_not_invented():
    """v3.21: 'when does this setup die before filling?' comes from the
    stop level already computed — no new parameter, and display only."""
    from app.services.desk import invalidation_level

    buy = invalidation_level({"decision": "BUY", "sl": 100.0, "tf": "1h"})
    assert buy["level"] == 100.0 and buy["side"] == "below"
    assert "CLOSES below" in buy["note"] and "dead, not waiting" in buy["note"]
    sell = invalidation_level({"decision": "SELL", "sl": 200.0, "tf": "4h"})
    assert sell["side"] == "above"
    assert invalidation_level({"decision": "WAIT"}) is None


def test_the_original_auto_v1_maths_is_frozen(client):
    """v3.22 REGRESSION LOCK — the user's trusted numbers must never move.

    auto-v1's arithmetic is pinned here so no future feature can silently
    change the entry/SL/TP he has been reading. Adding lanes, wording or
    measurements is allowed; changing THESE four lines is not, except as a
    new engine version with its own record."""
    from app.database import SessionLocal
    from app.services.autonomous import MIN_RR, SL_ATR, autonomous_candidate
    from app.services.decision_snapshot import build_decision_snapshot

    assert SL_ATR == 1.0 and MIN_RR == 1.0          # the constants he knows

    _trend(client, "FROZEN", "15m", 4000.0, up=True)
    db = SessionLocal()
    ds = build_decision_snapshot(db, "FROZEN")
    c = autonomous_candidate(ds)
    lv = ds["market"]["levels"]
    if c.get("entry"):
        atr_v, hi, lo = lv["atr"], lv["recent_high"], lv["recent_low"]
        if c["decision"] == "BUY":
            assert c["entry"] == lo                      # entry = structural low
            assert abs(c["sl"] - (lo - SL_ATR * atr_v)) < max(atr_v * 0.02, 0.01)
            assert c["tp1"] == hi                        # TP = opposite level
        else:
            assert c["entry"] == hi
            assert abs(c["sl"] - (hi + SL_ATR * atr_v)) < max(atr_v * 0.02, 0.01)
            assert c["tp1"] == lo
        # R:R is still the raw, honest ratio — never "adjusted" or capped.
        risk = abs(c["entry"] - c["sl"])
        assert abs(c["rr1"] - round(abs(c["tp1"] - c["entry"]) / risk, 2)) < 0.01
    db.close()


def test_why_block_speaks_each_direction_correctly():
    """A SELL sells a bounce — it does not 'buy a pullback'."""
    from app.services.desk import validity

    sell = validity({"decision": "SELL", "structure": "LH/LL", "tf": "15m",
                     "freshness": "LIVE", "rr1": 2.0,
                     "distance": {"state": "NEAR", "atr_away": 0.5}},
                    news="LOW", history={"key": "LH/LL-SELL", "n": 0})
    line = next(c["detail"] for c in sell["checks"]
                if c["label"] == "With the structure")
    assert "sells a bounce" in line and "buys a pullback" not in line

    buy = validity({"decision": "BUY", "structure": "HH/HL", "tf": "15m",
                    "freshness": "LIVE", "rr1": 2.0,
                    "distance": {"state": "NEAR", "atr_away": 0.5}},
                   news="LOW", history={"key": "HH/HL-BUY", "n": 0})
    bline = next(c["detail"] for c in buy["checks"]
                 if c["label"] == "With the structure")
    assert "buys a pullback" in bline


def test_distance_is_hand_checkable_per_timeframe(client):
    """v3.23 — an auditor divided the 1h entry gap by the 15m ATR and got
    5.40 instead of 2.91. The maths was right; the PAGE was unverifiable.
    Every lane must carry the exact price and ATR its distance used."""
    from app.database import SessionLocal
    from app.services.desk import desk_view

    for tf in ("15m", "1h", "4h"):
        _trend(client, "AUDITSYM", tf, 60000.0, up=False)
    db = SessionLocal()
    v = desk_view(db, "AUDITSYM")
    for lane in v["lanes"]:
        c = lane["c"]
        if not c.get("entry"):
            continue
        # The published numbers must reproduce the published distance.
        assert c.get("atr") and c.get("last_close") and c.get("tf")
        recomputed = round(abs(c["last_close"] - c["entry"]) / c["atr"], 2)
        assert abs(recomputed - c["distance"]["atr_away"]) <= 0.02, (
            f'{lane["label"]}: {recomputed} vs {c["distance"]["atr_away"]}')
        # Each horizon uses its OWN ATR — never the 15m one for a 4h lane.
        if c["tf"] == "4h":
            assert abs(c["atr"] - (v["atr"] or 0)) > 1e-9 or v["atr"] is None
    db.close()


def test_freshness_states_its_tolerance(client):
    """'LIVE, last bar 387m old' is correct for a 4h lane (3 bars = 720m)
    but looked broken until the rule was printed beside it."""
    from app.services.desk import validity

    v4 = validity({"decision": "SELL", "structure": "LH/LL", "tf": "4h",
                   "freshness": "LIVE", "age_min": 387, "rr1": 2.0,
                   "distance": {"state": "NEAR", "atr_away": 0.9}},
                  news="LOW", history={"key": "LH/LL-SELL", "n": 0})
    line = next(c["detail"] for c in v4["checks"] if c["label"] == "Fresh data")
    assert "387m old" in line and "under 720m" in line and "3 bars" in line

    v1 = validity({"decision": "SELL", "structure": "LH/LL", "tf": "1h",
                   "freshness": "LIVE", "age_min": 87, "rr1": 2.0,
                   "distance": {"state": "NEAR", "atr_away": 0.9}},
                  news="LOW", history={"key": "LH/LL-SELL", "n": 0})
    assert "under 180m" in next(c["detail"] for c in v1["checks"]
                                if c["label"] == "Fresh data")


def test_the_shortlist_flags_a_plan_that_risks_more_than_it_targets(user_client):
    """v4.11: the TRIPLE-CHECK table is headed "your real-account
    pending-order candidates". A live grade-A plan arrived at R:R 1:0.85 —
    reward smaller than risk, needing >54% strike merely to break even.
    The sender's grade never consulted R:R, so the page must."""
    from pathlib import Path

    tpl = Path("app/templates/dash/three_lane.html").read_text()
    assert "risks more than it targets" in tpl
    assert "p.rr1 < 1" in tpl                    # the condition, not a label
    assert "break even" in tpl                   # the arithmetic is explained
    assert user_client.get("/three-lane").status_code == 200


def test_a_passed_limit_is_not_reported_as_far_away(client):
    """v4.36, caught on the live desk: a BUY LIMIT at 4472.83 with price
    at 4532.51 rendered

        FAR · 4.32 ATR away · more than 3 ATR away — not a today setup

    directly beside

        TRIGGERED (position open)

    Both from the same card, contradicting each other. `abs()` had thrown
    away the SIDE, and for a limit the same magnitude means opposite
    things: 4 ATR short of the entry is "may never reach it"; 4 ATR beyond
    it is "already blown through".

    v5.17 REVISION. v4.36's protection was right and its mechanics were
    backwards, so it fixed the symptom with an inverted test and a state
    called PASSED that then swallowed the whole distance vocabulary.

    A BUY LIMIT sits BELOW the market and fills when price falls TO it.
    So price ABOVE a buy limit is the ORDINARY awaiting-a-pullback state
    of every candidate this desk generates — v4.36 flagged exactly that
    as "blown through", which is why every lane in every screenshot read
    PASSED and why AT ZONE / NEAR / APPROACHING / FAR were unreachable
    past 0.25 ATR. The lane's own invalidation text on the same card
    ("...before the limit fills") contradicted the label beside it.

    The real finding cannot be fixed by picking the other side either:
    price alone CANNOT tell whether an order at a level filled. That is
    a broker fact. So the caveat is stated rather than inferred.
    """
    from app.services.desk import distance_note

    # v4.36's live case: BUY LIMIT below, price above. This is the
    # ordinary pending case — and its note must NOT bare-assert "not a
    # today setup" beside a possibly-open position.
    d = distance_note(4532.51, 4472.83, 13.8264, "BUY LIMIT")
    assert d["state"] == "FAR" and d["side"] == "AWAITING"
    assert d["beyond"] is False
    assert d["atr_away"] == 4.32          # magnitude unchanged
    assert "broker fact this distance cannot see" in d["note"]

    # Traded through: price has fallen BELOW the buy limit, so it would
    # have filled.
    d = distance_note(4413.0, 4472.83, 13.8264, "BUY LIMIT")
    assert d["state"] == "FAR" and d["side"] == "THROUGH"
    assert d["beyond"] is True
    assert "traded through" in d["side_note"]

    # Mirror image for a SELL LIMIT: it sits ABOVE the market and fills
    # when price rises to it.
    assert distance_note(4430.0, 4480.0, 13.8, "SELL LIMIT")["side"] == "AWAITING"
    assert distance_note(4530.0, 4480.0, 13.8, "SELL LIMIT")["side"] == "THROUGH"

    # The distance vocabulary is reachable again on both sides — this is
    # what PASSED was masking.
    assert distance_note(2382.97, 2377.70, 8.2414, "BUY LIMIT")["state"] == "NEAR"
    assert distance_note(2392.64, 2569.10, 38.72, "SELL LIMIT")["state"] == "FAR"

    # At the zone, side is irrelevant — a tick either way is still AT ZONE.
    d = distance_note(4473.0, 4472.83, 13.8264, "BUY LIMIT")
    assert d["state"] == "AT ZONE"


def test_the_evidence_table_measures_distance_at_decision_time(client):
    """The check that stops v4.36 from becoming a false alarm about the
    entry-distance evidence. `LaneObservation.entry_dist_atr` is recorded
    when the candidate is CREATED, where a limit's side is fixed by its
    direction (all lanes emit LIMIT orders, never STOPs), so the buckets
    in fill_rate_by_distance pool one geometry, not two."""
    import re
    from pathlib import Path

    src = Path("app/services/autonomous.py").read_text()
    assert re.search(r'order_type\s*=\s*"BUY LIMIT"', src)
    assert re.search(r'order_type\s*=\s*"SELL LIMIT"', src)
    assert 'order_type = "BUY STOP"' not in src, (
        "a STOP order would put the entry on the OPPOSITE side of price "
        "from a LIMIT at the same distance — entry_dist_atr would then "
        "pool two different fill mechanisms in one bucket, and "
        "fill_rate_by_distance would need the side too.")


def _obs(db, **kw):
    from app.models.trading import LaneObservation
    from app.models.user import utcnow

    base = dict(symbol="DCONF", engine="auto-v1", tf="15m", lookback=40,
                bar_ts=utcnow(), decision="BUY", order_type="BUY LIMIT",
                entry=100.0, sl=99.0, tp1=102.0, structure="HH/HL",
                atr=1.0, last_close=100.0, outcome="TP1",
                evaluated_at=utcnow())
    db.add(LaneObservation(**{**base, **kw}))


def _clean_obs(db):
    from app.models.trading import LaneObservation

    db.query(LaneObservation).filter_by(symbol="DCONF").delete()
    db.commit()


def test_the_far_bucket_is_split_by_side_and_by_alignment(client):
    """v4.37, the bot box's objection before any live gate moves: two
    confounders sit inside the LIMIT population.

    SIDE — a BUY LIMIT 3 ATR below needs the market to fall; a SELL LIMIT
    3 ATR above needs it to rise. ALIGNMENT — their journal's oldest
    finding is that counter-trend is the biggest loss driver, so if the
    far bucket is mostly counter-trend then -0.19R measures DIRECTION and
    a max-distance cap gates the wrong variable.

    Here: far bucket loses overall, but every loser is against-bias and
    the with-trend rows are positive. The verdict must name that."""
    from app.database import SessionLocal
    from app.services.desk import distance_confounders

    db = SessionLocal()
    _clean_obs(db)
    # 25 against-bias losers beyond 3 ATR (SELL into a bullish bias)…
    for _ in range(25):
        _obs(db, entry_dist_atr=4.0, decision="SELL", order_type="SELL LIMIT",
             bias="bullish", outcome="SL", outcome_r=-1.0)
    # …and 25 with-trend winners at the same distance.
    for _ in range(25):
        _obs(db, entry_dist_atr=4.0, decision="BUY", bias="bullish",
             outcome="TP1", outcome_r=0.8)
    db.commit()

    out = distance_confounders(db)
    far = next(c for c in out["cuts"] if c["bucket"] == ">3 ATR")
    assert far["all"]["n"] == 50
    assert far["by_side"]["SELL"]["avg_r"] == -1.0
    assert far["by_side"]["BUY"]["avg_r"] == 0.8
    assert far["by_alignment"]["AGAINST-BIAS"]["n"] == 25
    assert far["by_alignment"]["WITH-TREND"]["n"] == 25

    # The whole point: the pooled number is negative, the with-trend cut
    # is not, so the verdict must say direction — not distance.
    assert out["verdict"] == "LIKELY COUNTER-TREND"
    assert "gate the wrong variable" in out["note"]
    _clean_obs(db)
    db.close()


def test_distance_survives_when_with_trend_also_loses(client):
    """The other answer, which is equally worth having: if with-trend
    candidates beyond 3 ATR still lose, the far-bucket result is not
    counter-trend in disguise and distance is real."""
    from app.database import SessionLocal
    from app.services.desk import distance_confounders

    db = SessionLocal()
    _clean_obs(db)
    for _ in range(25):
        _obs(db, entry_dist_atr=4.0, decision="BUY", bias="bullish",
             outcome="SL", outcome_r=-0.4)
    db.commit()
    out = distance_confounders(db)
    assert out["verdict"] == "DISTANCE SURVIVES"
    assert "not merely counter-trend in disguise" in out["note"]
    _clean_obs(db)
    db.close()


def test_a_thin_split_refuses_to_conclude(client):
    """Splitting three ways turns a thin sample into an invisible one.
    Below the floor the answer is CANNOT SEPARATE — never a finding."""
    from app.database import SessionLocal
    from app.services.desk import SPLIT_FLOOR, distance_confounders

    db = SessionLocal()
    _clean_obs(db)
    for _ in range(SPLIT_FLOOR - 1):
        _obs(db, entry_dist_atr=4.0, decision="BUY", bias="bullish",
             outcome="SL", outcome_r=-0.4)
    db.commit()
    out = distance_confounders(db)
    assert out["verdict"] == "CANNOT SEPARATE"
    assert "cannot be attributed to distance OR to direction" in out["note"]
    _clean_obs(db)
    db.close()


def test_alignment_uses_the_bias_recorded_at_birth(client):
    """Never a bias inferred later — the one that mattered is the one that
    was true when the candidate was created, and it is already on the row."""
    from app.services.desk import _alignment

    assert _alignment("BUY", "bullish") == "WITH-TREND"
    assert _alignment("SELL", "bullish") == "AGAINST-BIAS"
    assert _alignment("SELL", "bearish") == "WITH-TREND"
    assert _alignment("BUY", "bearish") == "AGAINST-BIAS"
    # A stale or absent bias is UNKNOWN, never quietly counted as neutral
    # agreement (FRESHNESS LAW).
    for empty in ("", "UNKNOWN", "STALE", "neutral", None):
        assert _alignment("BUY", empty) == "UNKNOWN"

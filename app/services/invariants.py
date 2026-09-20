"""⛔ INVARIANTS — the consistency layer (v5.25, item 20)

WHY THIS EXISTS. The v5.24 GOLD desk rendered a plausible page whose
numbers could not all be true (RETEST at 3.06 ATR). Nothing on the
platform was positioned to notice: every surface rendered its own
values and no code path compared them. This module is that code path.

It runs over the MarketFactPack (services/market_facts) and returns the
list of broken invariants. In development and test (`BB_STRICT_INVARIANTS=1`
or under pytest) a broken invariant RAISES, so a contradiction fails the
build instead of shipping as a tidy screen. In production it never
raises: the failures ride on the pack as `invariants.failed` and every
page prints a red ⛔ INVARIANTS FAILED strip naming them — visible, never
silent, never a 500.

THE INVARIANTS (each one is a sentence from Shyam's v5.25 order):
  RETEST            → distance_atr ≤ 0.5
  explanation       → carries the same close / distance the facts hold
  session range     → its bars belong to the canonical pre-NY window
  MIXED/UNKNOWN     → no directional structural zone
  expectancy ≤ 0    → never POSITIVE / ✓ ; > 0 at floor → never NEGATIVE
  stale bias        → no fresh directional zone, gate input INVALID
  expired plan      → never the current production setup
  NO_SETUP          → no current bot levels
  position NONE     → no direction-specific POSITION OPEN card
  ATR-derived level → carries an ATR vintage
  latest closed bar → the state's bar IS the pack's latest closed bar
"""
from __future__ import annotations

import logging
import os

log = logging.getLogger("brotherbot.invariants")

RULE = "invariants-v1"


class InvariantError(AssertionError):
    """A page would have rendered a contradiction."""


def strict() -> bool:
    return (os.environ.get("BB_STRICT_INVARIANTS", "") == "1"
            or "PYTEST_CURRENT_TEST" in os.environ)


def _g(d, *path, default=None):
    cur = d
    for p in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(p)
        if cur is None:
            return default
    return cur


def check_pack(fp: dict) -> list[str]:
    """Every failing invariant, named. Empty = consistent."""
    bad: list[str] = []
    br = fp.get("breakout") or {}
    obs = br.get("facts") or {}

    # -- RETEST distance ---------------------------------------------------
    phase = obs.get("phase") or br.get("phase")
    da = obs.get("distance_atr")
    if phase in ("RETEST_UP", "RETEST_DOWN"):
        if da is None or da > (obs.get("retest_atr") or 0.5):
            bad.append(f"RETEST rendered with distance_atr={da} > 0.5")
    # -- explanation carries the facts ------------------------------------
    ex = str(obs.get("explanation") or "")
    if obs and obs.get("close") is not None and str(obs["close"]) not in ex:
        bad.append(f"state explanation does not carry the closed price {obs['close']}")
    if obs and da is not None and phase not in ("NO_BREAKOUT", None) \
            and f"{da:.2f} ATR" not in ex and phase in (
                "RETEST_UP", "RETEST_DOWN", "CONTINUATION_UP",
                "CONTINUATION_DOWN", "BACK_IN_RANGE"):
        bad.append(f"state explanation does not carry distance_atr {da:.2f}")
    # -- the state's bar is the pack's latest closed bar ------------------
    lcb = fp.get("latest_closed_bar") or {}
    if obs.get("bar_open_ts") and lcb.get("open_ts") \
            and obs["bar_open_ts"] != lcb["open_ts"] and br.get("phase") not in (
                "PRE_SESSION", "EXPIRED"):
        bad.append(f"session state judged bar {obs['bar_open_ts']} but the "
                   f"latest closed 15m bar is {lcb['open_ts']}")
    if obs.get("close") is not None and lcb.get("close") is not None \
            and br.get("phase") not in ("PRE_SESSION", "EXPIRED") \
            and abs(float(obs["close"]) - float(lcb["close"])) > 1e-9:
        bad.append("session state close differs from the latest closed 15m close")
    # -- session range bars belong to the window ---------------------------
    pr = fp.get("pre_session_range") or {}
    win = fp.get("session_window") or {}
    if pr.get("first_ts") and win.get("pre_start_ts") and pr["first_ts"] < win["pre_start_ts"]:
        bad.append("pre-NY range reaches before the canonical pre-window")
    if pr.get("last_ts") and win.get("open_ts") and pr["last_ts"] >= win["open_ts"]:
        bad.append("pre-NY range contains a bar from inside the session")
    # -- MIXED/UNKNOWN structure → no directional zone ---------------------
    st15 = _g(fp, "structure", "15m", "state")
    zone = fp.get("zone") or {}
    if st15 in ("MIXED", "UNKNOWN") and zone.get("directional"):
        bad.append(f"directional zone {zone.get('label')} from structure {st15}")
    # -- evidence verdicts follow the number -------------------------------
    for name, v in ((fp.get("evidence") or {}).get("verdicts") or {}).items():
        e, n, vd = v.get("expectancy_r"), v.get("n") or 0, v.get("verdict")
        if e is not None and e <= 0 and vd == "POSITIVE":
            bad.append(f"evidence {name}: expectancy {e} ≤ 0 rendered POSITIVE")
        if e is not None and e > 0 and n >= (v.get("floor") or 20) and vd == "NEGATIVE":
            bad.append(f"evidence {name}: expectancy {e} > 0 at n={n} rendered NEGATIVE")
        if n < (v.get("floor") or 20) and vd != "UNKNOWN":
            bad.append(f"evidence {name}: n={n} under the floor rendered {vd}")
    # -- stale bias → no directional zone, gate input INVALID --------------
    bias = fp.get("bias") or {}
    if bias.get("state") == "STALE":
        if zone.get("directional"):
            bad.append("stale bias but a directional zone was rendered")
        if bias.get("gate_input") not in ("INVALID", None):
            bad.append(f"stale bias with gate_input {bias.get('gate_input')}")
    # -- expired plan never the current setup ------------------------------
    sig = fp.get("signal") or {}
    plan = fp.get("production_plan") or {}
    if sig.get("state") == "EXPIRED" and plan.get("entry") is not None \
            and plan.get("signal_id") == sig.get("signal_id"):
        bad.append("expired plan rendered as the current production setup")
    # -- NO_SETUP → no bot levels ------------------------------------------
    bot = fp.get("bot") or {}
    if bot.get("entry_state") == "NO_SETUP" and (bot.get("candidate") or {}).get("entry"):
        bad.append("NO_SETUP but the bot carries entry levels")
    # -- position NONE → no POSITION OPEN card -----------------------------
    pos = fp.get("position") or {}
    cards = fp.get("cards") or {}
    if pos.get("state") == "NONE":
        for side, card in cards.items():
            if isinstance(card, dict) and "POSITION OPEN" in str(card.get("state", "")):
                bad.append(f"position NONE but the {side} card says POSITION OPEN")
    # -- ATR-derived levels carry a vintage --------------------------------
    for lvl in fp.get("ladder") or []:
        if lvl.get("distance_in_atr") is not None and not lvl.get("atr_vintage_ts"):
            bad.append(f"level {lvl.get('name')} has an ATR distance but no ATR vintage")
    for tf, a in (fp.get("atr") or {}).items():
        if isinstance(a, dict) and a.get("value") is not None and not a.get("vintage_ts"):
            bad.append(f"ATR({tf}) carries no vintage")
    return bad


def enforce(fp: dict) -> dict:
    """Attach the result to the pack; raise in strict mode."""
    failed = check_pack(fp)
    fp["invariants"] = {"rule": RULE, "state": "FAILED" if failed else "OK",
                        "failed": failed, "strict": strict(), "checked": 11}
    if failed:
        # production: the page prints ⛔ INVARIANTS FAILED and the box log
        # carries the same list, so a contradiction is never silent
        log.error("INVARIANTS FAILED for %s: %s", fp.get("symbol"), failed)
        if strict():
            raise InvariantError("; ".join(failed))
    return fp

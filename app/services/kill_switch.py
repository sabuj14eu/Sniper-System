"""Kill-switch card (kill-switch-card-v1, v5.161) — SHOWS and COUNTS, never clears.

WHY THIS EXISTS. "executor_ic_markets: 🛑 kill switch is ACTIVE" arrived on
Telegram every watchdog run for two days and nobody could tell from the
platform which trip it was, when it tripped, or what it would take to clear.
Shyam asked for reset buttons; Iron Rule 1 (nothing here instructs an
executor) and Iron Rule 3 (risk is never widened silently) say no, and the
executor's own author made reset a by-hand act on purpose. What the platform
CAN do is make the state visible and countable:

- the v18 executor's `/health` already publishes `kill_switch`, `kill_reason`
  and the day counters; the Windows reporter forwards it on the VPS heartbeat
  (`executor_health`, BB_EXECUTOR_HEALTH_URL) and the platform keeps ONE ROW
  PER CHANGE of the guard state in `executor_states` — the trip ledger;
- the card per account says KILLED / STOPPED / LIVE / UNKNOWN, the kind of
  trip (daily loss cap · reconciliation drift · admin halt · account
  mismatch), when it tripped and how long it has stood, whether THIS executor
  build re-arms a daily-loss trip at the next UTC day on its own or needs a
  hand, the trips of the last 30 days by kind, and — for a daily-loss trip —
  the account's closed tickets of that UTC day, which is the "why";
- v7's account reads v7's own heartbeat (hard_stopped / paused) through
  v7_view.status; its reset is v7's, on the Contabo box.

Freshness Law: a health older than FRESH_MIN is UNKNOWN with its age, never a
live KILLED or a live LIVE. Nothing here writes to an executor.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.platform import ExecutorState
from app.models.trading import MT5Account, Trade
from app.models.user import utcnow
from app.services.market_time import aware

RULE = "kill-switch-card-v1"
FRESH_MIN = 10            # the reporter posts every cycle (60 s); the sweeper's offline rule is 10 min
LEDGER_DAYS = 30
KINDS = {"daily_loss": "daily loss cap", "drift": "reconciliation drift",
         "admin": "admin halt", "account": "account mismatch", "": "unstated"}
MANUAL_RESET = ("on the Windows box: open executor_ic_markets\\logs\\state.json, read kill_reason, "
                "set kill_switch to false, restart the SniperExecutorV18 service — a person's act, by design")
AUTHORITY = "this card shows and counts; it never clears a switch (Iron Rule 1) and never widens a limit (Iron Rule 3)"


def infer_kind(reason: str | None) -> str:
    r = (reason or "").lower()
    if r.startswith("daily loss"):
        return "daily_loss"
    if r.startswith("reconciliation"):
        return "drift"
    if r.startswith("admin"):
        return "admin"
    if "account mismatch" in r:
        return "account"
    return ""


def _key(row: ExecutorState | None) -> tuple:
    if row is None:
        return ()
    return (bool(row.kill_switch), row.kill_kind or "", row.kill_reason or "", row.global_stop or "",
            row.git_commit or "", row.fetch_error or "")


def record_health(db: Session, user_id: int, health: dict | None, error: str = "",
                  now: datetime | None = None) -> ExecutorState | None:
    """One row per CHANGE of the guard state; the standing row's last_seen_at
    is bumped while nothing changed. Never edits history."""
    if not health and not error:
        return None
    now = now or utcnow()
    h = health or {}
    login = str(h.get("account_login") or "")
    kind = str(h.get("kill_kind") or "") or infer_kind(h.get("kill_reason"))
    latest = (db.query(ExecutorState).filter_by(user_id=user_id, account_login=login)
              .order_by(ExecutorState.id.desc()).first())
    fresh = ExecutorState(
        user_id=user_id, account_login=login, kill_switch=bool(h.get("kill_switch")),
        kill_kind=kind[:24], kill_reason=str(h.get("kill_reason") or "")[:255],
        kill_tripped_at=str(h.get("kill_tripped_at") or "")[:40],
        kill_rearmed_at=str(h.get("kill_rearmed_at") or "")[:40],
        global_stop=str(h.get("global_stop") or "")[:16],
        trades_today=int(h.get("trades_today") or 0),
        pnl_pct_today=(float(h["pnl_pct_today"]) if h.get("pnl_pct_today") is not None else None),
        git_commit=str(h.get("git_commit") or "")[:64],
        service_version=str(h.get("service_version") or "")[:64],
        fetch_error=str(error or "")[:255], payload=h, first_seen_at=now, last_seen_at=now)
    if latest is not None and _key(latest) == _key(fresh):
        latest.last_seen_at = now
        latest.trades_today, latest.pnl_pct_today = fresh.trades_today, fresh.pnl_pct_today
        latest.kill_rearmed_at = fresh.kill_rearmed_at or latest.kill_rearmed_at
        latest.payload = h
        return latest
    db.add(fresh)
    return fresh


def _parse(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _why_daily_loss(db: Session, account: MT5Account, day: datetime) -> list[dict]:
    """The account's closed tickets of the trip's UTC day — the losses that spent the cap."""
    d0 = day.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = (db.query(Trade).filter(Trade.account_id == account.id, Trade.status == "closed",
                                   Trade.close_time >= d0, Trade.close_time < d0 + timedelta(days=1))
            .order_by(Trade.close_time.asc()).all())
    return [{"ticket": t.ticket, "symbol": t.symbol, "direction": t.direction, "profit": round(t.profit or 0, 2),
             "closed_at": aware(t.close_time).strftime("%H:%M UTC") if t.close_time else "?"} for t in rows]


def _ledger(db: Session, user_id: int, login: str, now: datetime) -> dict:
    since = now - timedelta(days=LEDGER_DAYS)
    # a login is the broker's identity, whichever platform user's reporter saw it
    rows = (db.query(ExecutorState).filter(ExecutorState.account_login == login,
                                           ExecutorState.kill_switch.is_(True), ExecutorState.first_seen_at >= since)
            .order_by(ExecutorState.first_seen_at.asc()).all())
    by_kind: dict[str, int] = {}
    for r in rows:
        by_kind[r.kill_kind or ""] = by_kind.get(r.kill_kind or "", 0) + 1
    return {"days": LEDGER_DAYS, "trips": len(rows),
            "by_kind": {KINDS.get(k, k): n for k, n in sorted(by_kind.items(), key=lambda kv: -kv[1])},
            "rows": [{"at": aware(r.first_seen_at), "kind": KINDS.get(r.kill_kind or "", r.kill_kind),
                      "reason": r.kill_reason, "stood_h": round((aware(r.last_seen_at) - aware(r.first_seen_at)).total_seconds() / 3600, 1)}
                     for r in rows[-6:]]}


def card(db: Session, account: MT5Account, now: datetime | None = None) -> dict:
    """One account's guard card. Never raises past the caller: a fault is a state."""
    now = now or utcnow()
    base = {"rule": RULE, "account_id": account.id, "account_name": account.account_name or account.login,
            "login": account.login, "state": "UNKNOWN", "kind": "", "kind_label": "", "reason": "",
            "since": None, "standing_h": None, "fresh": False, "age_min": None, "rearm": "", "why": [],
            "ledger": {"days": LEDGER_DAYS, "trips": 0, "by_kind": {}, "rows": []}, "source": "",
            "manual_reset": MANUAL_RESET, "authority": AUTHORITY, "note": ""}
    latest = (db.query(ExecutorState).filter_by(account_login=account.login)
              .order_by(ExecutorState.id.desc()).first())          # by login: the broker's identity
    if latest is not None:
        age_min = int((now - aware(latest.last_seen_at)).total_seconds() // 60)
        fresh = age_min <= FRESH_MIN
        base.update(source="v18 executor /health via the Windows reporter (executor_health on the VPS heartbeat)",
                    age_min=age_min, fresh=fresh, ledger=_ledger(db, account.user_id, account.login, now))
        if latest.fetch_error and not latest.payload:
            base.update(state="UNKNOWN", note=f"the reporter could not read the executor's health: {latest.fetch_error}")
            return base
        held = "KILLED" if latest.kill_switch else ("STOPPED" if (latest.global_stop or "").upper() == "STOP" else "LIVE")
        kind = latest.kill_kind or ""
        base.update(kind=kind, kind_label=KINDS.get(kind, kind), reason=latest.kill_reason or "")
        if latest.kill_switch:
            tripped = _parse(latest.kill_tripped_at) or aware(latest.first_seen_at)
            base.update(since=tripped, standing_h=round((now - tripped).total_seconds() / 3600, 1))
            rearms_itself = "kill_kind" in (latest.payload or {})     # the re-arm build publishes the kind
            if kind == "daily_loss":
                base["rearm"] = ("re-arms itself at the next UTC day (00:00 UTC) — this executor build carries the "
                                 "daily-cap re-arm" if rearms_itself else
                                 "this executor build never re-arms a daily-loss trip — by hand, or deploy the "
                                 "re-arm build (brother-brain-v2 draft PR); " + MANUAL_RESET)
                base["why"] = _why_daily_loss(db, account, tripped)
            else:
                base["rearm"] = f"a {KINDS.get(kind, kind)} trip waits for a person by design — " + MANUAL_RESET
        if not fresh:
            base.update(state="UNKNOWN",
                        note=f"last executor health {age_min} min ago (it read {held} then) — this described the "
                             f"executor then, not now; absence of a fresh health is not LIVE")
        else:
            base.update(state=held,
                        note=("no trip standing — the executor accepts OPENs within its daily caps"
                              if held == "LIVE" else
                              "the GLOBAL stop file blocks every new OPEN on the box (ISO-16); cleared by hand"
                              if held == "STOPPED" else
                              f"{KINDS.get(kind, kind or 'unstated')} trip standing {base['standing_h']}h"))
        return base
    # v7's arm: its own heartbeat, its own guard
    try:
        from app.services.v7_view import status as v7_status

        st = v7_status(db)
        login = (st.get("account") or {}).get("login")
        if login and str(login) == str(account.login):
            age_s = st.get("age_s")
            base.update(source="v7 heartbeat (hard_stopped / paused — v7's EquityGuard)",
                        age_min=(int(age_s // 60) if age_s is not None else None),
                        fresh=(age_s is not None and age_s <= FRESH_MIN * 60),
                        state=st.get("state", "UNKNOWN"), reason=str(st.get("kill") or st.get("paused") or ""),
                        kind=("v7_hard_stop" if st.get("kill") else ("v7_paused" if st.get("paused") else "")),
                        kind_label=("v7 hard stop" if st.get("kill") else ("v7 paused" if st.get("paused") else "")),
                        manual_reset="v7's own reset, on the Contabo box (equity_guard.reset_hard_stop) — bot side",
                        rearm=("v7's EquityGuard re-arms by its own rules; the platform only reads its heartbeat"),
                        note=st.get("note", ""))
            return base
    except Exception as exc:  # noqa: BLE001 — a card never takes the dashboard down
        base["note"] = f"v7 status unreadable: {str(exc)[:120]}"
        return base
    base["note"] = ("no executor health is reported for this login — the reporter running beside the executor "
                    "needs BB_EXECUTOR_HEALTH_URL=http://127.0.0.1:8080/health (reporter 1.10.0); until then the "
                    "watchdog's Telegram line is the only witness")
    return base


def cards(db: Session, accounts: list[MT5Account], now: datetime | None = None) -> list[dict]:
    out = []
    for a in accounts:
        try:
            out.append(card(db, a, now))
        except Exception as exc:  # noqa: BLE001
            out.append({"rule": RULE, "account_id": a.id, "account_name": a.account_name or a.login, "login": a.login,
                        "state": "FAULT", "note": str(exc)[:160], "kind": "", "kind_label": "", "reason": "",
                        "since": None, "standing_h": None, "fresh": False, "age_min": None, "rearm": "", "why": [],
                        "ledger": {"days": LEDGER_DAYS, "trips": 0, "by_kind": {}, "rows": []}, "source": "",
                        "manual_reset": MANUAL_RESET, "authority": AUTHORITY})
    return out

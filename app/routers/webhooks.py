"""Inbound read-only mirror from the v18 brain (and market context feeds).

The brain POSTs a copy of every council decision here for display, journaling
and notifications. APPEND-ONLY contract (Iron Rule 2): the raw payload is
stored verbatim; known fields are indexed, unknown fields pass through.
Nothing received here is ever forwarded to an executor."""
from __future__ import annotations

import hmac
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.platform import WebhookLog
from app.models.trading import (
    BrainArtifact,
    Candle,
    DecisionEvent,
    EconomicEvent,
    MarketBias,
    Outlook,
    Signal,
    SignalEvent,
)

# MT5/broker symbol names -> platform canonical names, applied on ingest.
# Signal.status vocabulary. APPEND here when a sender legitimately adds a
# word — never let a new one be dropped in silence (v4.18 lesson: 202
# backfilled v7 trades arrived as status="closed", every row stored, every
# status silently discarded by the old inline whitelist).
KNOWN_SIGNAL_STATUSES = ("pending", "approved", "rejected", "cancelled",
                         "executed", "closed")

SYMBOL_ALIASES = {
    "XAUUSD": "GOLD", "XAGUSD": "SILVER", "NAS100": "US100", "USTEC": "US100",
    "US30CASH": "US30", "WTICOUSD": "OIL", "XTIUSD": "OIL", "USOIL": "OIL",
    "BTCUSD": "BTC", "ETHUSD": "ETH", "DX": "DXY",
    # v3.13 macro tickers: the macro panel reads exactly DXY/US10Y/OIL/VIX,
    # so a row pushed under a broker/TradingView alias landed unmapped and
    # the panel honestly said "no data" while the data existed.
    "DX1!": "DXY", "USDX": "DXY", "DXY.I": "DXY",
    "TNX": "US10Y", "US10YR": "US10Y", "US10": "US10Y",
    "USB10YUSD": "US10Y", "US10Y.I": "US10Y",
    # v3.15 — the broker's actual CFD names (dated, so the _U6 suffix is
    # stripped first): "UST10Y_U6" = US T-Note 10YR. NOTE the collision
    # hazard: UST30Y is the 30-YEAR BOND, NOT the US30 Dow index — they
    # must never share a row, so the bond gets its own symbol.
    # 5.281 (Shyam, 15 Dec 2026: "Build us10Y") — the T-note PRICE has its OWN name, UST10Y. Until here it
    # folded onto US10Y, a name that means the Treasury YIELD (series-identity-v1): two instruments that move
    # inversely under one name. `UST10Y_H7` now strips to UST10Y and stays there. Yield tickers (TNX ...) keep
    # US10Y. Nothing stored is renamed or moved: the old note-price bars under US10Y stay, excluded by name.
    "UST10YR": "UST10Y", "USTNOTE10Y": "UST10Y",
    "UST30Y": "US30Y", "UST30YR": "US30Y", "USTBOND30Y": "US30Y",
    "VIX1!": "VIX", "VX1!": "VIX", "VIX.I": "VIX",
    # v5.199 — the v7 reporter on IC Markets (52834417) pushes these broker names
    # (bot side, 2026-11-10). Append-only; USTEC and NAS100 stay on US100 as before
    # so one index never becomes two series. VIX_Z6 / DXY_Z6 already fold through
    # the contract-suffix strip above the alias lookup.
    "DE40": "GER40", "BNBUSD": "BNB", "DOTUSD": "DOT",
    "WTI": "OIL", "CL1!": "OIL", "USOIL.I": "OIL",
    # v4.12 altcoins. The bot box reports XRP and LTC are already wired
    # under the broker's WORD names — "RIPPLE", "LITECOIN" — which would
    # arrive here unmapped and open a second, silent row per coin (the
    # exact failure the v3.13 macro tickers had). SOL/ADA/LINK are staged
    # bot-side; their aliases land now so nothing is unmapped on day one.
    "RIPPLE": "XRP", "XRPUSD": "XRP", "RIPPLEUSD": "XRP",
    "LITECOIN": "LTC", "LTCUSD": "LTC", "LITECOINUSD": "LTC",
    "SOLANA": "SOL", "SOLUSD": "SOL", "SOLANAUSD": "SOL",
    "CARDANO": "ADA", "ADAUSD": "ADA", "CARDANOUSD": "ADA",
    "CHAINLINK": "LINK", "LINKUSD": "LINK", "CHAINLINKUSD": "LINK",
    # v4.13, caught in the user's own v7 Desk screenshot: v7 speaks in WORD
    # names — its cards read ETHEREUM, BITCOIN, RIPPLE, LITECOIN. RIPPLE and
    # LITECOIN reaching the bridge unmapped is what killed every v7 XRP/LTC
    # order at MT5. The same two names are already aliased above; ETHEREUM
    # and BITCOIN were NOT, so the moment v7 starts posting to the platform
    # they would open fresh rows and split v7's history away from the BTC
    # and ETH the rest of the platform records. USTEC was already mapped.
    "ETHEREUM": "ETH", "BITCOIN": "BTC",
    # v5.08 — NVDA, ALIAS BEFORE FEED (bot side, 2026-09-02). Pine alerts
    # arrive as NASDAQ:NVDA and already canonicalize to NVDA; the reporter
    # will push candles under the BROKER name "NVDA.NAS-24" ("NVIDIA Corp
    # 24/5 CFD"). Without this line that is a SECOND LINEAGE for one
    # instrument — signals under NVDA, candles under NVDA.NAS-24, neither
    # able to see the other — and the v5.03 naming contract refuses to
    # merge lineages after the fact, because merging invents history that
    # was never measured. So the alias lands BEFORE the reporter's symbol
    # list changes, which is the only ordering that costs nothing.
    "NVDA.NAS-24": "NVDA", "NVDA.NAS": "NVDA", "NVDAUSD": "NVDA",
    # v5.211 — APPLE and ANTHROPIC, ALIAS BEFORE FEED again (bot side, on
    # Shyam's instruction, 2026-11-20). The v7 reporter will send each
    # company's 24/5 CFD and nothing else: "AAPL.NAS-24" and "ANT.NAS-24",
    # witnessed tradable on the v7 terminal. The alias lands first; the
    # reporter refuses to send until /api/v1/news/state answers rows named
    # AAPL and ANT (the 2026-11-10 lesson: DE40, BNBUSD and DOTUSD sat under
    # raw names because the feed arrived before the alias).
    #
    # DELIBERATELY ABSENT: "AAPL.NAS", the regular-hours CFD of the same
    # company (5,000 dailies from 2007). Folding a regular-hours series and
    # a 24/5 series onto one name is two clocks under one key — the US100
    # fault found that same morning, where one index held two stamps of the
    # same bars. ONE WRITER, ONE SERIES: if AAPL.NAS is ever sent it is
    # stored under its own raw name, visible and separate, never merged.
    # (NVDA.NAS above predates this rule; nobody sends it — see OPEN_ITEMS.)
    "AAPL.NAS-24": "AAPL", "ANT.NAS-24": "ANT",
}


# Dated futures contracts roll: DXY_U6 becomes DXY_Z6 in December. Without
# this the macro row silently moves to a new symbol at every roll and the
# panel goes dark again (v3.14). Month codes are the CME set.
_FUTURES_SUFFIX = __import__("re").compile(r"_([FGHJKMNQUVXZ])(\d{1,2})$")


def canonical_symbol(symbol: str) -> str:
    s = symbol.upper().split(":")[-1]
    if s in SYMBOL_ALIASES:
        return SYMBOL_ALIASES[s]
    base = _FUTURES_SUFFIX.sub("", s)          # DXY_U6 -> DXY, US30_Z6 -> US30
    return SYMBOL_ALIASES.get(base, base)


def normalize_system(system: str) -> str:
    """Collapse brain self-labels onto the platform's two stream names, so
    Decision Lab filters and Data Health tiles match regardless of whether
    the sender says 'v7', 'BSv7', 'v18' or 'BSv18ULTIMATE'."""
    s = (system or "").lower()
    # v5.132 — the MT5 sensor (BSmt5, Shyam's decision 2026-10-11) is the
    # THIRD arm: Pine's successor on the brain's door, its own population,
    # never pooled with v18 Pine rows. Checked first so no spelling of it
    # can fall into the v18 bucket.
    if "mt5" in s:
        return "mt5"
    if "v7" in s:
        return "v7"
    if "18" in s:
        return "v18"
    return (system or "v18")[:16]


def parse_event_ts(value):
    """Best-effort payload timestamp -> aware UTC datetime (None if unusable).
    Accepts epoch seconds (int/float) and ISO-8601 strings."""
    from datetime import datetime as _dt, timezone as _tz

    try:
        if isinstance(value, (int, float)) and value > 1_000_000_000:
            v = float(value)
            # v5.00 (PLAT-MIRROR-1) — EPOCH MILLISECONDS. Pine/TradingView
            # stamps in ms; every ms value is > 1e12, was read as SECONDS,
            # overflowed the year range and came back None. A timestamp
            # that silently becomes None is worse than one that is
            # missing: the row still stores, wearing the ingest clock.
            if v > 1e12:
                v /= 1000.0
            return _dt.fromtimestamp(v, tz=_tz.utc)
        if isinstance(value, str) and value:
            dt = _dt.fromisoformat(value.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=_tz.utc)
    except (ValueError, OSError, OverflowError):
        pass
    return None
from app.models.user import utcnow
from app.services.market_time import TF_SECONDS
from app.services.notify import format_signal_message, notify_user

log = logging.getLogger(__name__)


# v5.00 (PLAT-MIRROR-1) — ONE TIMEFRAME VOCABULARY. The mirror forwards
# Pine's own label ("15", "15m", "60", "1H", "240", "D"); the platform
# stores, groups and cuts by its own canonical set. Unrecognised values
# pass through TRIMMED, never guessed into a neighbour — an unknown
# timeframe is unknown, not "probably 15m".
_TF_CANON = {
    "1": "1m", "1m": "1m", "m1": "1m",
    "5": "5m", "5m": "5m", "m5": "5m",
    "15": "15m", "15m": "15m", "m15": "15m",
    "30": "30m", "30m": "30m", "m30": "30m",
    "60": "1h", "1h": "1h", "h1": "1h", "60m": "1h",
    "240": "4h", "4h": "4h", "h4": "4h", "240m": "4h",
    "1440": "1d", "1d": "1d", "d": "1d", "d1": "1d", "daily": "1d",
}


def normalize_tf(value) -> str:
    raw = str(value or "").strip().lower()
    return _TF_CANON.get(raw, raw[:16])


# v4.99 — "no bias has EVER been posted for this symbol". A row created
# by a spread-only push must not read as a fresh neutral opinion, so its
# bias clock starts here and every freshness gate calls it INVALID.
NEVER_POSTED = datetime(1970, 1, 1, tzinfo=timezone.utc)
router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _find_candle(db: Session, symbol: str, tf: str, ts):
    """Lookup extracted so the race-recovery path below is testable: the
    test simulates losing the race by making this miss once while the
    row exists."""
    return db.query(Candle).filter_by(symbol=symbol, tf=tf, ts=ts).first()


SECRET_KEYS = ("secret", "webhook_secret", "x-brain-secret", "x_brain_secret", "token")


def _redact_secret(payload):
    """v5.146 — a secret carried in a BODY (the brain's door reads one there;
    the MT5 EA's input is named for one) must never reach `raw_payload` or
    the webhook log (Iron Rule 4). The key stays, so the shape is kept
    (append-only), the value becomes ***. Lists are redacted item by item."""
    if isinstance(payload, list):
        return [_redact_secret(x) for x in payload]
    if not isinstance(payload, dict):
        return payload
    out = dict(payload)
    for k in list(out.keys()):
        if str(k).lower() in SECRET_KEYS and out[k] not in (None, ""):
            out[k] = "***"
    return out


def _check_secret(secret: str | None) -> None:
    expected = get_settings().brain_webhook_secret
    if not secret or not hmac.compare_digest(secret, expected):
        raise HTTPException(401, "Bad webhook secret")


@router.post("/brain/signal")
async def brain_signal(
    request: Request,
    db: Session = Depends(get_db),
    x_brain_secret: str | None = Header(None),
):
    _check_secret(x_brain_secret)
    payload = await request.json()
    payload = _redact_secret(payload)
    # 5.306 — TWO POSTS UNDER ONE NEW ID AT THE SAME MOMENT. The app runs four workers. Both read "this id is not
    # stored", both insert, the UNIQUE index lets one through; the other was answered 500 and its payload was kept
    # nowhere, not even in the door log (seen on the box: block L1, 29 Dec 2026, nine times in 36 hours). The post
    # that lost reads again — the winner's row is committed by then, that is what the database waited for — and is
    # stored as it would have been a moment later: the same signal updated, or its own row for another arm or
    # symbol (identity-v1). Three tries, then the error is raised as before: a read that stays wrong is another fault.
    for attempt in (1, 2, 3):
        try:
            return await _mirror_signal(db, payload)
        except _LostTheInsert as lost:
            db.rollback()                        # nothing of this post was committed; it is stored whole or not at all
            if attempt == 3:
                raise lost.error
            # WARNING, not info: the web workers print nothing below it, and a lost insert must be countable on the box
            log.warning("brain signal %r: another worker stored this id first; reading again (try %d of 3)",
                        str(payload.get("signal_id", ""))[:64], attempt + 1)


class _LostTheInsert(Exception):
    """This post's INSERT of a new signal row met a row another worker had just stored under the same key."""

    def __init__(self, error):
        super().__init__("lost the insert of a new signal row")
        self.error = error


async def _mirror_signal(db: Session, payload: dict):
    from sqlalchemy.exc import IntegrityError

    def num(key):
        try:
            return float(payload[key]) if payload.get(key) not in (None, "") else None
        except (TypeError, ValueError):
            return None

    signal_id = str(payload.get("signal_id", ""))
    if not signal_id:
        raise HTTPException(422, "signal_id required")

    # v5.257 (identity-v1) — ONE SIGNAL = ARM + SIGNAL ID + SYMBOL. An id holds no symbol, so two symbols firing
    # on one bar arrive under one id; the later post used to overwrite the earlier row in place (58 ids, 60 signals
    # with no row of their own, counted on the box 6 Dec 2026). A post under a known id for ANOTHER arm or symbol
    # now gets its own row; `sent_id` stays the sender's, verbatim, in the answer and in raw_payload.
    from app.services import signal_identity

    sent_id = signal_id
    sig, signal_id, shares_with = signal_identity.locate(db, sent_id, payload)
    duplicate_of = None
    if sig is None and shares_with is None:
        # v3.3 (audit item 8): ingest idempotency by Pine identity. The brain
        # historically minted a RANDOM signal_id per delivery, so a restart or
        # TradingView retry re-sent the same Pine signal under a new id and
        # the platform stored a twin. The stable identity is pine_signal_id +
        # arm + symbol: same key within 48h ⇒ update the SAME row, never
        # create a second one. Raw payloads stay append-only via SignalEvent.
        pid = payload.get("pine_signal_id")
        if pid not in (None, ""):
            from datetime import timedelta as _td

            arm = normalize_system(str(payload.get("system", "v18")))
            sym = canonical_symbol(str(payload.get("symbol", "")))
            recent = (db.query(Signal)
                      .filter(Signal.symbol == sym,
                              Signal.created_at >= utcnow() - _td(hours=48))
                      .order_by(Signal.created_at.desc()).limit(200).all())
            # v5.37 — the v7 arm keys some ids as EXCHANGE:SYMBOL:PINE_ID;
            # compare the bare id so a prefixed re-delivery is still the
            # same Pine signal (join/dedupe only; the payload stays verbatim).
            from app.services.fingerprint import pine_key

            sig = next((c for c in recent
                        if pine_key((c.raw_payload or {}).get("pine_signal_id"))
                        == pine_key(pid) and normalize_system(c.system) == arm), None)
            if sig is not None:
                duplicate_of = signal_id      # the re-minted id, for the audit trail
                signal_id = sig.signal_id     # keep the first-seen identity
    created = sig is None
    if created:
        sig = Signal(signal_id=signal_id)
        db.add(sig)
    # what the sender is answered with: its own id (or, on a Pine re-delivery, the first-seen id, as since v3.3)
    answer_id = sent_id if duplicate_of is None else signal_id
    # v5.257 — `row` is added to the answer ONLY when this signal was stored under its own row key (the id was
    # already held by another arm or symbol); every other answer is byte-for-byte what it was.
    row_word = {"row": signal_id} if shares_with is not None else {}
    prev_status = None if created else sig.status

    # v3.2 (audit PLAT-P0-1): the brain sends Pine's own label ("BSv18",
    # "BSv18ULTIMATE"); normalize at ingest so every arm/lane consumer
    # downstream agrees. raw_payload keeps the verbatim label (append-only).
    sig.system = normalize_system(str(payload.get("system", sig.system or "v18")))
    # v4.20: a NULL symbol used to become the literal string "NONE"
    # (`str(None)`), which is how a phantom "NONE" market appeared on the
    # v7 desk — v4.15 filtered it off the page, treating the symptom. The
    # cause is here. An orphan close (a close row with no matching open)
    # legitimately has no symbol; we still accept and store it, because
    # the sender halts on any non-2xx and one refused row would stop a
    # whole backfill — but it is recorded as EMPTY and flagged, never
    # invented and never disguised as a market called NONE.
    raw_symbol = payload.get("symbol", sig.symbol or "")
    # v5.37 — "UNKNOWN" joins the missing set: the 1–6 Sep reconstruction
    # posts rows whose witnesses name no instrument, and a market called
    # UNKNOWN would be the v4.20 "NONE" market again.
    symbol_missing = (raw_symbol in (None, "", "None", "NONE", "null")
                      or str(raw_symbol).strip().upper() == "UNKNOWN")
    sig.symbol = "" if symbol_missing else canonical_symbol(str(raw_symbol))
    sig.tf = normalize_tf(payload.get("tf", sig.tf or ""))
    # v5.00 — Pine's own fire time, now that the mirror forwards it. Kept
    # BESIDE created_at (ingest time), never instead of it: one is when
    # the sensor spoke, the other when we heard it, and the gap between
    # them is exactly what birth_provenance measures.
    _fired = parse_event_ts(payload.get("fired_at"))
    if _fired is not None:
        sig.fired_at = _fired
    sig.direction = str(payload.get("direction", payload.get("signal", sig.direction or ""))).upper()
    sig.entry, sig.sl = num("entry"), num("sl")
    sig.tp1 = num("tp1") if payload.get("tp1") is not None else num("tp")
    sig.tp2, sig.rr = num("tp2"), num("rr")
    sig.grade = str(payload.get("grade", sig.grade or ""))
    sig.ai_score = num("ai_score")
    sig.confidence = num("confidence")
    if isinstance(payload.get("council"), dict):
        sig.council_votes = payload["council"]
    # v4.18: "closed" joined the vocabulary when the v7 journal backfill
    # shipped 202 finished trades. The old whitelist SILENTLY dropped any
    # unknown status — the row stored, the column stayed "pending", and
    # nobody could see why. Silent vocabulary drops are the bug class;
    # an unrecognized status is now recorded as a visible SignalEvent so
    # the next new word fails loudly instead of vanishing.
    unrecognized_status = None
    if payload.get("status") in KNOWN_SIGNAL_STATUSES:
        sig.status = payload["status"]
    elif payload.get("status") not in (None, "", sig.status):
        unrecognized_status = str(payload["status"])
    sig.reason = str(payload.get("reason", sig.reason or ""))
    sig.market_structure = str(payload.get("market_structure", sig.market_structure or ""))
    if payload.get("outcome") in ("win", "loss", "be", "open"):
        sig.outcome = payload["outcome"]
    sig.raw_payload = payload  # verbatim, append-only

    db.add(WebhookLog(source="brain", endpoint="/webhooks/brain/signal", payload=payload))
    try:
        db.flush()
    except IntegrityError as e:
        if created:
            raise _LostTheInsert(e) from e       # 5.306: the caller rolls back and reads again
        raise
    # v5.34 — if this mirror row names the executor's ticket, it is a
    # mapping too (same append-only contract as /brain/decision).
    if created and shares_with is not None:
        # Visible on BOTH timelines, once per new row: an id that names two signals is a fact a reader must see.
        db.add(SignalEvent(
            signal_id=sig.id, stage="shared_id",
            detail=f"the sender's id {sent_id!r} was already stored for {shares_with.system} "
                   f"{shares_with.symbol or '(no symbol)'}; this {sig.system} {sig.symbol} signal is kept as its "
                   f"OWN row ({signal_identity.RULE}: one signal = arm + id + symbol) — nothing was overwritten",
            payload={"sent_signal_id": sent_id, "row": sig.signal_id, "other_row": shares_with.signal_id}))
        db.add(SignalEvent(
            signal_id=shares_with.id, stage="shared_id",
            detail=f"the sender's id {sent_id!r} arrived again for {sig.system} {sig.symbol}; that signal is kept "
                   f"as its own row {sig.signal_id!r} ({signal_identity.RULE}) — this row was not changed",
            payload={"sent_signal_id": sent_id, "row": shares_with.signal_id, "other_row": sig.signal_id}))
    if payload.get("ticket") and payload.get("executor_account"):
        from app.services.attribution import ingest_decision

        ingest_decision(db, {**payload, "signal_id": sig.signal_id})

    if symbol_missing and "symbol" in payload:
        # Visible, not silent — same rule as an unknown status. Whether
        # these rows are skipped at source or marked partial is the bot
        # box's decision; the platform never invents a symbol for them.
        db.add(SignalEvent(
            signal_id=sig.id, stage="symbol_missing",
            detail=f"sender posted symbol={payload.get('symbol')!r} — stored "
                   f"with an EMPTY symbol, never as a market named 'NONE'. "
                   f"Likely an orphan close (a close with no matching open).",
            payload={"symbol": payload.get("symbol")}))

    if unrecognized_status:
        # Loud, not fatal: the row is stored and raw_payload keeps the
        # verbatim value, but the mismatch is on the timeline where a human
        # (and the next audit) will actually see it.
        db.add(SignalEvent(
            signal_id=sig.id, stage="status_unrecognized",
            detail=f"sender status {unrecognized_status!r} is not in the "
                   f"platform vocabulary {sorted(KNOWN_SIGNAL_STATUSES)} — "
                   f"column kept {sig.status!r}; verbatim value preserved "
                   f"in raw_payload",
            payload={"status": unrecognized_status}))

    if duplicate_of:
        db.add(SignalEvent(signal_id=sig.id, stage="duplicate_ingest",
                           detail=f"same pine_signal_id re-delivered as {duplicate_of} "
                                  f"— merged into {sig.signal_id} (idempotent)",
                           payload=payload))

    # Decision-replay timeline (append-only).
    if created:
        db.add(SignalEvent(signal_id=sig.id, stage="alert_received",
                           detail=f"{sig.system} alert for {sig.symbol} {sig.direction}", payload=payload))
        db.add(SignalEvent(
            signal_id=sig.id, stage="council_decision",
            detail=f"{sig.status} — council {sig.council_votes.get('approve', '?')}/"
                   f"{sig.council_votes.get('total', '?')}; {sig.reason[:200]}",
            payload={"council": sig.council_votes, "ai_score": sig.ai_score,
                     "confidence": sig.confidence, "grade": sig.grade,
                     "macro": payload.get("macro"), "truth_layer": payload.get("truth_layer")},
        ))
    elif prev_status != sig.status:
        db.add(SignalEvent(signal_id=sig.id, stage="status_change",
                           detail=f"{prev_status} → {sig.status}", payload=payload))
    if payload.get("outcome") in ("win", "loss", "be"):
        db.add(SignalEvent(signal_id=sig.id, stage="outcome", detail=payload["outcome"]))

    # Normalize into the unified decision stream (Decision Lab) alongside
    # the signal record — raw payload preserved verbatim on both. A replayed
    # signal whose Signal row predates the decision stream (stored by an old
    # build) has no DecisionEvent yet — repair it instead of deduping it away.
    needs_event = created or prev_status != sig.status
    if not needs_event:
        needs_event = (db.query(DecisionEvent.id)
                       .filter(DecisionEvent.signal_ref == sig.signal_id)
                       .first() is None)
    if needs_event:
        event_time = parse_event_ts(payload.get("ts") or payload.get("timestamp"))
        event = DecisionEvent(
            system=normalize_system(sig.system), symbol=sig.symbol, tf=sig.tf,
            direction=sig.direction,
            status=sig.status, reason=sig.reason, score=sig.ai_score,
            session=str(payload.get("session", "")), regime=str(payload.get("regime", "")),
            gates={"council": sig.council_votes, "confidence": sig.confidence, "grade": sig.grade},
            signal_ref=sig.signal_id, raw_payload=payload, event_time=event_time,
        )
        if payload.get("backfill") and event_time:
            event.created_at = event_time  # historical replay keeps its real date
        db.add(event)
    db.commit()

    # Fan out Telegram alerts to users who opted in, on approved signals only.
    # v5.257 — and ONE watch-only message for a new MT5 sensor EA signal (Shyam's ask, 6 Dec 2026): its own
    # Telegram switch (`sensor_watch`), its own first line, never the words of an approved plan.
    from app.services.notify import sensor_watch_message

    watch_text = sensor_watch_message(sig, payload, sent_id) if sig.status != "approved" else None
    if watch_text and not created:
        # ONE message per row, whichever post is the fire: the EA's journal writes several lines per signal and
        # the first one stored need not be `fired`. A row that already has its watch record gets no second.
        # The record must name THIS row's key: an event is tied to a row by number only, and the key is what
        # says it is this signal's.
        if any((e.payload or {}).get("telegram_event") == "sensor_watch"
               and (e.payload or {}).get("row") == sig.signal_id for e in
               db.query(SignalEvent).filter(SignalEvent.signal_id == sig.id,
                                            SignalEvent.stage.like("telegram_%"))):
            watch_text = None
    if (created and sig.status == "approved") or watch_text:
        from app.models.user import User

        event = "sensor_watch" if watch_text else ("buy" if sig.direction == "BUY" else "sell")
        recipients = db.query(User).filter_by(is_banned=False, is_suspended=False,
                                              approval_status="APPROVED").all()   # v5.223: approved accounts only
        # v5.239 (audit TG-02) — the record says what happened, per send. It
        # used to read "telegram_sent — alert fan-out to N users" where N was
        # the approved accounts, whatever Telegram answered (403, 400, 429, a
        # timeout) and even when nobody had a bot. "sent" is now written only
        # when every attempted send was accepted by the Bot API.
        # v5.240 (audit TG-01) — STALE SIGNAL ≠ current opportunity. A backfill
        # or a replay is stored above exactly as before, but it is not a new
        # alert: `alert_freshness` reads the signal's OWN time from the payload.
        fresh = alert_freshness(payload, sig.created_at)
        if not fresh["alert"]:
            db.add(SignalEvent(signal_id=sig.id, stage="telegram_skipped",
                               detail=f"not alerted (no in-app alert, no Telegram) — {fresh['why']}",
                               payload={"recipients": len(recipients), "attempted": 0, "accepted": 0,
                                        "failed": 0, "not_attempted": len(recipients), "failures": {},
                                        "freshness": fresh, "telegram_event": event, "row": sig.signal_id}))
            db.commit()
            return {"ok": True, "signal_id": answer_id, "stored": True, **row_word}
        if watch_text:
            outcomes = [notify_user(db, u.id, "system", f"WATCH ONLY - NOT TRADED · {sig.direction} {sig.symbol}",
                                    watch_text, telegram_event=event, commit=False)
                        for u in recipients]
        else:
            outcomes = [notify_user(db, u.id, "trade_opened", f"{sig.direction} {sig.symbol}",
                                    format_signal_message(sig), telegram_event=event, commit=False)
                        for u in recipients]
        stage, detail, counts = telegram_fanout_record(len(recipients), outcomes)
        db.add(SignalEvent(signal_id=sig.id, stage=stage,
                           detail=(("WATCH ONLY message (sensor_watch) — " if watch_text else "")
                                   + f"{detail} · {fresh['why']}"),
                           payload={**counts, "freshness": fresh, "telegram_event": event, "row": sig.signal_id}))
        db.commit()

    return {"ok": True, "signal_id": answer_id, "stored": True, **row_word}


# v5.240 (audit TG-01) — the payload keys that carry a signal's OWN time, in
# the order they are believed. `fired_at` is when the sensor spoke (Pine via
# the v18 mirror; the EAs); `ts` / `timestamp` is the sender's event time, the
# same key this ingest already reads as `DecisionEvent.event_time` (the brain's
# re-mirror tool sets it to the ORIGINAL decision time, the v7 backfill to the
# trade's). The v7 live mirror sends none of them.
OWN_TIME_KEYS = ("fired_at", "ts", "timestamp")


def alert_freshness(payload: dict, received_at) -> dict:
    """Is this newly stored approved signal a CURRENT opportunity that may be
    alerted as new? (audit TG-01; Freshness Law: STALE SIGNAL ≠ current
    opportunity.) Decides the alert only — never what is stored.

    * own time older than the platform's one signal lifecycle
      (`planner.SIGNAL_FRESH_H`, read here, never re-decided) → no alert;
    * the sender marks the row `backfill` (the same reading of that key as the
      DecisionEvent re-dating in `brain_signal`) → no alert: history by the
      sender's own word;
    * NO own time in the payload → alerted exactly as before, and the record
      says the age was not checked. A missing time is never guessed.

    KNOWN CLOCK FAULT (audit EA-03 / DB-16): the EA senders stamp `fired_at`
    with broker server wall-clock labelled as UTC — 2-3 h AHEAD of the truth.
    A fresh signal therefore reads 2-3 h "in the future" (a negative age: not
    stale, alerted), and a 2-3 h error in either direction is far inside the
    12 h window, so the skew cannot suppress a genuinely fresh alert. The
    price is the other edge: a row stamped ahead is refused 2-3 h later than
    its true age. The stamp is NOT corrected here — that would be guessing
    an offset from one witness (A CLOCK NEEDS TWO WITNESSES)."""
    from app.routers.planner import SIGNAL_FRESH_H
    from app.services.market_time import aware

    received = aware(received_at) if received_at is not None else utcnow()
    own, field = None, ""
    for key in OWN_TIME_KEYS:
        own = parse_event_ts(payload.get(key))
        if own is not None:
            field = key
            break
    backfill = bool(payload.get("backfill"))
    age_h = None if own is None else round((received - own).total_seconds() / 3600, 2)
    out = {"alert": True, "own_time": own.isoformat() if own else None, "own_time_field": field,
           "received_at": received.isoformat(), "age_h": age_h, "fresh_h": SIGNAL_FRESH_H,
           "backfill": backfill}
    stamps = (f"{field} {own:%Y-%m-%d %H:%M} UTC, received {received:%Y-%m-%d %H:%M} UTC"
              if own else f"received {received:%Y-%m-%d %H:%M} UTC")
    if own is not None and age_h > SIGNAL_FRESH_H:
        out["alert"] = False
        out["why"] = (f"the signal fired {age_h:.1f} h before it was received ({stamps}); a signal "
                      f"older than {SIGNAL_FRESH_H} h is stored as history, not alerted as new"
                      + (" · the sender marked it backfill" if backfill else ""))
    elif backfill:
        out["alert"] = False
        out["why"] = ("the sender marked it backfill: stored as history, not alerted as new ("
                      + (f"fired {age_h:.1f} h before receipt; " if own else "no fire time of its own in the payload; ")
                      + stamps + ")")
    elif own is None:
        out["why"] = ("the sender gave no fire time of its own (no fired_at, ts or timestamp): "
                      f"age not checked, alerted on receipt ({stamps})")
    else:
        out["why"] = f"signal fired {age_h:.1f} h before receipt ({stamps}; alerted while ≤ {SIGNAL_FRESH_H} h)"
    return out


def telegram_fanout_record(recipients: int, outcomes: list) -> tuple[str, str, dict]:
    """(stage, detail, counts) for the timeline row of one alert fan-out.
    Stage: telegram_sent (every attempt accepted) · telegram_partial (some
    failed) · telegram_failed (none accepted) · telegram_skipped (no send was
    attempted). `outcomes` are `notify_user` results; a stand-in that returns
    nothing counts as not attempted, never as sent."""
    got = [o if isinstance(o, dict) else {} for o in outcomes]
    accepted = sum(1 for o in got if o.get("telegram") == "sent")
    failures: dict[str, int] = {}
    for o in got:
        if o.get("telegram") == "failed":
            why = str(o.get("why") or "refused")
            failures[why] = failures.get(why, 0) + 1
    failed = sum(failures.values())
    attempted = accepted + failed
    counts = {"recipients": recipients, "attempted": attempted, "accepted": accepted,
              "failed": failed, "not_attempted": recipients - attempted, "failures": failures}
    head = f"in-app alert to {recipients} approved user{'' if recipients == 1 else 's'} · Telegram: "
    if not attempted:
        return ("telegram_skipped",
                head + "0 attempted (no recipient has a verified bot with this alert switched on)", counts)
    text = f"{attempted} attempted, {accepted} accepted by Telegram, {failed} failed"
    if failures:
        text += " (" + ", ".join(f"{why} ×{n}" for why, n in sorted(failures.items())) + ")"
    stage = "telegram_sent" if not failed else ("telegram_partial" if accepted else "telegram_failed")
    return stage, head + text, counts


DECISION_STATUSES = {"accepted", "executed", "rejected", "blocked", "filtered",
                     "skipped", "paused", "ignored", "approved", "cancelled", "ok",
                     "error", "refused"}
# v5.145 — an EXECUTOR refusal (v7 daab31b: status "error", gate=EXECUTOR-*,
# stage=executor, executor_http) is a verdict too: the arm decided to trade
# and the bridge said no. Filed as "rejected" (one status vocabulary); the
# bot's own word stays in raw_payload, and the gate/stage/HTTP code are
# read from there by the v7 page. Until 2026-10-14 these rows never
# existed on either side — Telegram was their only witness.
EXECUTOR_STATUSES = {"error": "rejected", "refused": "rejected"}


def decision_identity(item: dict) -> tuple | None:
    """v5.38 — the identity of a decision row that may be RE-POSTED: the
    executor-outcome cron re-sends every 10 minutes and a reconstruction
    can be replayed. Rows without an identity (live gate decisions) stay
    append-only as before — a gate that says rejected twice said it twice.
      executor_outcome → (signal_id, "executor_outcome", ticket)
      backfill row     → (signal_id, status, ts)
    """
    sid = str(item.get("signal_id") or "")
    if not sid:
        return None
    if str(item.get("kind") or "") == "executor_outcome":
        # v5.42 — a re-post flagged exec_update (the executor's placed levels
        # for a close stored before 15 Sep 19:17Z) is a NEW row, never an
        # overwrite: readers take the newest, history keeps the first.
        kind = "executor_outcome_update" if item.get("exec_update") else "executor_outcome"
        return (sid, kind, str(item.get("ticket") or ""))
    if item.get("backfill"):
        status = str(item.get("status", item.get("reject_status", item.get("action", "")))).lower()
        return (sid, status, str(item.get("ts") or item.get("timestamp") or ""))
    # v5.44 — v7 rows carry decision_id (16 hex of sha256 over
    # login:signal_id:status:msg:ts, computed once per record). The same
    # record re-posted keeps its id → ONE row. A second evaluation carries
    # a new ts, so a new id → two rows, and dimension 4 names the finding.
    did = str(item.get("decision_id") or "")
    if did:
        return (sid, "decision", str(item.get("system") or ""), did)
    return None


def _decision_seen(db: Session, ident: tuple) -> bool:
    sid = ident[0]
    for row in db.query(DecisionEvent).filter(DecisionEvent.signal_ref == sid).all():
        if decision_identity(row.raw_payload or {}) == ident:
            return True
    return False


@router.post("/brain/decision")
async def brain_decision(request: Request, db: Session = Depends(get_db),
                         x_brain_secret: str | None = Header(None)):
    """Unified decision ingest for v7 gate decisions (accepts/rejects/blocks)
    and any other decision-shaped record. Accepts one object or a batch list.
    Normalized columns for querying; raw payload verbatim (append-only)."""
    _check_secret(x_brain_secret)
    payload = await request.json()
    payload = _redact_secret(payload)
    items = payload if isinstance(payload, list) else [payload]
    stored, skipped = 0, 0
    # `_decision_seen` asks the DATABASE and the session does not autoflush: an identity repeated INSIDE one
    # batch was stored once per repeat (213 exact twins in 90 days on the box, 3 Dec 2026). The identities
    # stored so far in THIS request are remembered here.
    in_batch: set[tuple] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        symbol = canonical_symbol(str(item.get("symbol", "")))
        status = str(item.get("status", item.get("reject_status", item.get("action", "")))).lower()
        if not symbol or status not in DECISION_STATUSES:
            continue
        # v5.38 — a re-posted outcome or reconstruction row is ONE row.
        ident = decision_identity(item)
        if ident is not None and (ident in in_batch or _decision_seen(db, ident)):
            skipped += 1
            continue
        if ident is not None:
            in_batch.add(ident)
        if status == "ok":
            status = "accepted"
        status = EXECUTOR_STATUSES.get(status, status)
        event_time = parse_event_ts(item.get("ts") or item.get("timestamp") or item.get("time"))
        score = item.get("score", item.get("ai_score"))
        try:
            score = float(score) if score is not None else None
        except (TypeError, ValueError):
            score = None
        # v5.34 — the brain's mirror carries ticket + executor_account from
        # the executor's reply (None until dispatched). The mapping is the
        # join for v18 broker rows; nothing here reads symbol or direction.
        from app.services.attribution import ingest_decision

        ingest_decision(db, item)
        db.add(DecisionEvent(
            system=normalize_system(str(item.get("system", "v7"))),
            symbol=symbol,
            tf=normalize_tf(item.get("tf", "")),
            direction=str(item.get("direction", item.get("signal", "")))[:8].upper(),
            status=status,
            reason=str(item.get("reason", item.get("reject_reason", "")))[:2000],
            session=str(item.get("session", ""))[:24],
            regime=str(item.get("regime", ""))[:24],
            score=score,
            gates=item.get("gates") or item.get("score_breakdown") or item.get("breakdown") or {},
            signal_ref=str(item.get("signal_id", ""))[:64],
            raw_payload=item,
            event_time=event_time,
        ))
        stored += 1
    db.add(WebhookLog(source="brain", endpoint="/webhooks/brain/decision",
                      payload={"batch": len(items), "stored": stored, "skipped": skipped}))
    db.commit()
    return {"ok": True, "stored": stored, "skipped": skipped}


@router.post("/brain/artifact")
async def brain_artifact(request: Request, db: Session = Depends(get_db),
                         x_brain_secret: str | None = Header(None)):
    """Scorecards / edge reports / backtest results, stored verbatim."""
    _check_secret(x_brain_secret)
    payload = await request.json()
    payload = _redact_secret(payload)
    kind = str(payload.get("kind", "other"))[:32]
    from datetime import datetime as _dt

    generated_at = None
    if isinstance(payload.get("generated_at"), str):
        try:
            generated_at = _dt.fromisoformat(payload["generated_at"])
        except ValueError:
            pass
    db.add(BrainArtifact(
        kind=kind, title=str(payload.get("title", kind))[:255],
        system=str(payload.get("system", ""))[:16],
        payload=payload, generated_at=generated_at,
    ))
    attributed = 0
    if kind == "v7_heartbeat":
        # v5.34 — every open slot's (comment, signal_id) is a mapping; the
        # reporter's rows with that comment join to the decision.
        from app.services.attribution import ingest_v7_heartbeat

        attributed = ingest_v7_heartbeat(db, payload)
    db.commit()
    return {"ok": True, "kind": kind, "attributed": attributed}


@router.post("/brain/bridge-config")
async def brain_bridge_config(request: Request, db: Session = Depends(get_db),
                              x_brain_secret: str | None = Header(None)):
    """v4.23 — the bot box provisions the live-chart bridge credentials.

    USER DECISION: "take key from system automatic. if i put then always
    mistake." A 48-character secret retyped into a production `.env` fails
    as a plain 401 that looks exactly like a network fault. So it travels
    the channel that already exists and is already authenticated, and no
    human types it.

    Body: `{"url": "http://host:5001", "key": "...", "note": "..."}`.
    The key is stored ENCRYPTED and is never returned, rendered or logged
    — the reply carries only its FINGERPRINT (first 8 hex of SHA-256), so
    both sides can confirm they hold the same secret without printing it.
    Idempotent: safe to re-post on every bot-box deploy.

    Iron Rule 1 is untouched: this configures a READ path. There is no
    field here that can cause an order.
    """
    _check_secret(x_brain_secret)
    payload = await request.json()
    payload = _redact_secret(payload)
    if not isinstance(payload, dict):
        raise HTTPException(400, "expected a JSON object")
    from app.services.bridge_config import provision

    out = provision(db, str(payload.get("url") or ""),
                    str(payload.get("key") or ""),
                    str(payload.get("note") or ""))
    return {"ok": True, **out}


def repair_signal_statuses(db: Session) -> int:
    """v4.18 repair, idempotent (v2.4.1 backfill precedent). The 202
    backfilled v7 journal trades arrived as status="closed" before that
    word was in the vocabulary: every row was stored, every status was
    silently dropped, and the column stayed "pending".

    Because raw_payload is verbatim (Iron Rule 2), the truth never left
    the database — this re-reads it and fixes the normalized column. No
    re-send, no cursor deletion, no bot-side work. Touches ONLY rows whose
    raw status is now a known word and disagrees with the column; each
    repair leaves a SignalEvent so the correction itself is on the
    timeline, not silent."""
    # Two repair rules, both reading the verbatim raw_payload (the latest
    # payload received for the row):
    #   a) column "pending" + any known raw status  -> the backfill-created
    #      rows the old whitelist left at the default (v4.18).
    #   b) raw status "closed" + column anything else -> the MATCHED rows.
    #      The bot box's recount caught these: the backfill updated 27
    #      existing rows (25 approved, 2 rejected), overwrote raw_payload
    #      with status="closed", and the old whitelist dropped the column
    #      change — while the first repair's pending-only filter walked
    #      right past them. "closed" is terminal, so this is never a
    #      downgrade; no other raw value may overwrite a non-pending
    #      column here (a stale raw "pending" must not undo "approved").
    fixed = 0
    for sig in db.query(Signal).filter(Signal.status != "closed").all():
        raw = str((sig.raw_payload or {}).get("status") or "")
        if raw not in KNOWN_SIGNAL_STATUSES or raw == sig.status:
            continue
        if not (sig.status == "pending" or raw == "closed"):
            continue
        db.add(SignalEvent(
            signal_id=sig.id, stage="status_change",
            detail=f"{sig.status} → {raw} (v4.19 repair: status was in "
                   f"raw_payload all along; the old whitelist dropped it)",
            payload={"repair": "v4.19", "from": sig.status, "to": raw}))
        sig.status = raw
        fixed += 1
    if fixed:
        db.commit()
    return fixed


def upsert_candles(db: Session, symbol: str, tf: str, rows: list[dict],
                   source: str = "") -> int:
    """Back-compatible wrapper: returns only the stored count."""
    return upsert_candles_report(db, symbol, tf, rows, source)["stored"]


def _ts_key(ts) -> int:
    from datetime import timezone as _tz

    if ts.tzinfo is None:                        # sqlite hands naive UTC back
        ts = ts.replace(tzinfo=_tz.utc)
    return int(ts.timestamp())


def _find_candles(db: Session, symbol: str, tf: str, ts_list: list) -> dict:
    """v5.129 — ONE read for the whole batch (the per-row lookup cost a
    500-bar push ~1500 round trips and 10 s on the box). Keyed by epoch
    second so sqlite's naive stamps and Postgres' aware ones meet."""
    out: dict = {}
    for i in range(0, len(ts_list), 500):
        chunk = ts_list[i:i + 500]
        if not chunk:
            continue
        for row in (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf, Candle.ts.in_(chunk)).all()):
            out[_ts_key(row.ts)] = row
    return out


def _apply_candle(row, o, h, l, cl, c: dict, source: str) -> bool:
    """Write the bar's values onto the row; True when anything changed.
    An identical re-push (the live cycle re-sends its recent closed bars
    every minute) issues NO UPDATE — stored means present with these
    values, and the quiet path is the common one."""
    vol = float(c.get("v", c.get("volume", 0)) or 0)
    spread = float(c["spread"]) if c.get("spread") is not None else row.spread
    src = source if source else row.source
    changed = (row.open, row.high, row.low, row.close, row.volume, row.spread, row.source) != (o, h, l, cl, vol, spread, src)
    if changed:
        row.open, row.high, row.low, row.close, row.volume, row.spread = o, h, l, cl, vol, spread
        if source:
            row.source = source
    return changed


def _bar_fault(o: float, h: float, l: float, cl: float, c: dict) -> str | None:
    """Audit MD-01 — why this bar cannot be a real bar, or None.

    Until now the only value check was `float()`, and `float()` accepts
    NaN, inf and anything a sender types: bars read back as (1, 0.5, 2, -3),
    (1, 1, 1, NaN) and (inf, 1, 1, 1). One such row poisons ATR, structure,
    MFE/MAE and every backtest verdict built on the series, and the five
    zero-low crypto bars found live (MD-15) came in through this door.

    The OHLC rule is the one `backtest.validate_candles` already reports
    after the fact (low <= open, close <= high) — applied here BEFORE the
    write, so a refused bar is counted in the reply instead of discovered
    in a report. Volume 0 is legal (a quiet bar); a missing volume or
    spread stays what it was. No timestamp-grid rule lives here: the 4h/1d
    grid is seasonal (two grids, see candle_audit) and no module defines a
    refusal grid, so the grid stays the audit's business, not the door's.
    """
    import math

    if not all(math.isfinite(x) for x in (o, h, l, cl)):
        return "non_finite"
    if min(o, h, l, cl) <= 0:
        return "non_positive"
    if h < l:
        return "high_below_low"
    if not (l <= o <= h and l <= cl <= h):
        return "outside_high_low"
    try:
        vol = float(c.get("v", c.get("volume", 0)) or 0)      # the same read as _apply_candle
    except (TypeError, ValueError):
        return "bad_volume"
    if not math.isfinite(vol) or vol < 0:
        return "bad_volume"
    if c.get("spread") is not None:
        try:
            spread = float(c["spread"])
        except (TypeError, ValueError):
            return "bad_spread"
        if not math.isfinite(spread) or spread < 0:
            return "bad_spread"
    return None


def upsert_candles_report(db: Session, symbol: str, tf: str, rows: list[dict],
                          source: str = "", only_missing: bool = False) -> dict:
    """Idempotent candle upsert. Returns a REPORT, not just a count.

    v4.41 (the 2026-08-20 offset incident): every rejection below used to
    be a bare `continue`. The agent logged "1200 candles pushed" from what
    it SENT, the platform stored fewer, and nobody could see the gap — so
    a reporter with a one-hour clock error looked exactly like a healthy
    one. Rejections are now COUNTED, returned to the caller, and logged
    server-side. A future-dated batch is a clock bug at the agent and is
    the loudest of the three, because it is the signature of precisely
    the failure that put a shifted parallel series in this table.

    v5.129 — the batch is read in ONE query and written only where new or
    changed (page_timing's slow-page log caught the reporter's push at
    10–11 s per 500 bars: a savepoint, a SELECT and a write per bar). The
    v4.48 race recovery is kept: new rows go in under one savepoint, and
    if a concurrent writer wins one of them the whole set falls back to
    the per-row path, which updates the winner's row instead of crashing
    the batch. Same values either way; the report is unchanged.

    Audit MD-01 — a bar whose VALUES cannot be a bar (non-finite, <= 0,
    high below low, open/close outside high..low, a negative or
    non-numeric volume/spread) is REFUSED, never stored, and never applied
    to a row already held. The report is extended append-only:
    `rejected_malformed` counts it (the reporter already reads and logs
    that key, so the gap between sent and stored is explained without an
    agent release), `rejected_invalid` is that share of it, and
    `rejected_reasons` / `rejected_examples` say why and which.

    v5.284 — `only_missing` (the fill tool, `agents/mt5_reporter/mt5_fill.py`):
    a bar is stored ONLY where no row is held at its time. A row already
    held is left exactly as it is — values and source — and counted in
    `skipped_existing` with its time in `skipped_existing_ts`; it is not in
    `stored`. The guarantee is made here, at the receiver, and not by the
    sender's promise: a row another writer stores between the tool's read
    and its write is skipped too (both the batch path and the race path).
    The reply carries those keys and `only_missing: true` only for such a
    call; every other caller's reply is unchanged.
    """
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz

    from sqlalchemy.exc import IntegrityError

    symbol = canonical_symbol(symbol)
    stored = 0
    rejected_future = rejected_forming = rejected_bad = 0
    rejected_invalid = 0
    reasons: dict = {}                           # why -> count, over everything in rejected_malformed
    examples: list = []                          # the first few refused bars, by ts — never their values
    first_future_ts = None
    # Integrity guard: a candle stamped in the future is a timezone bug at
    # the source (MT5 sends broker-server time). Refuse it — bad clocks must
    # be fixed at the agent (BB_BROKER_UTC_OFFSET), never stored.
    now = _dt.now(_tz.utc)
    max_ts = now + _td(minutes=3)
    # Closed-bar guard: ts is the bar's OPEN time, so the bar is closed only
    # once ts + tf has passed. A forming bar is a repainting hazard — even if
    # an agent pushes it, the canonical store refuses it. Idempotent upserts
    # mean the same bar is accepted on the next push after it closes.
    tf_sec = TF_SECONDS.get(tf, 0)
    parsed: dict = {}                            # ts-key -> (ts, o, h, l, cl, c); last word in a batch wins
    for c in rows:
        ts_raw = c.get("ts") or c.get("time")
        try:
            if isinstance(ts_raw, (int, float)):
                ts = _dt.fromtimestamp(ts_raw, tz=_tz.utc)
            else:
                ts = _dt.fromisoformat(str(ts_raw))
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=_tz.utc)
            o, h, l, cl = (float(c[k]) for k in ("o", "h", "l", "c"))
        except (KeyError, TypeError, ValueError, OverflowError, OSError, AttributeError):
            rejected_bad += 1
            reasons["unparseable"] = reasons.get("unparseable", 0) + 1
            continue
        if ts > max_ts:
            rejected_future += 1        # clock bug at the agent
            if first_future_ts is None:
                first_future_ts = ts
            continue
        if tf_sec and ts + _td(seconds=tf_sec) > now:
            rejected_forming += 1       # still forming -> closed bars only
            continue
        fault = _bar_fault(o, h, l, cl, c)
        if fault:
            rejected_bad += 1           # MD-01: refused by value, counted, named
            rejected_invalid += 1
            reasons[fault] = reasons.get(fault, 0) + 1
            if len(examples) < 5:
                examples.append({"ts": ts.isoformat(), "why": fault})
            continue
        parsed[_ts_key(ts)] = (ts, o, h, l, cl, c)

    existing = _find_candles(db, symbol, tf, [v[0] for v in parsed.values()]) if parsed else {}
    fresh = []
    skipped: list = []                           # only_missing: times already held, left untouched
    for key, (ts, o, h, l, cl, c) in parsed.items():
        row = existing.get(key)
        if row is not None:
            if only_missing:
                skipped.append(ts)               # held: left exactly as it is
                continue
            _apply_candle(row, o, h, l, cl, c, source)
            stored += 1
        else:
            fresh.append((ts, o, h, l, cl, c))

    def _per_row(ts, o, h, l, cl, c):
        # the v4.48 path: one savepoint per bar; on losing the race, update the winner's row.
        # True stored, False refused, None left alone (only_missing and a row is held).
        try:
            with db.begin_nested():
                row = _find_candle(db, symbol, tf, ts)
                if row is None:
                    row = Candle(symbol=symbol, tf=tf, ts=ts, open=o, high=h, low=l, close=cl)
                    db.add(row)
                elif only_missing:
                    return None
                _apply_candle(row, o, h, l, cl, c, source)
        except IntegrityError:
            row = _find_candle(db, symbol, tf, ts)
            if row is None:                      # pragma: no cover
                return False
            if only_missing:
                return None                      # the other writer's row stands
            _apply_candle(row, o, h, l, cl, c, source)
        return True

    if fresh:
        try:
            with db.begin_nested():
                for ts, o, h, l, cl, c in fresh:
                    row = Candle(symbol=symbol, tf=tf, ts=ts, open=o, high=h, low=l, close=cl)
                    db.add(row)
                    _apply_candle(row, o, h, l, cl, c, source)
                db.flush()
            stored += len(fresh)
        except IntegrityError:
            # a concurrent writer won at least one of these bars between our
            # read and our write (the 2026-08-21 race): recover row by row
            log.info("candle ingest %s %s: lost an insert race on a %d-bar set; recovering per row",
                     symbol, tf, len(fresh))
            for ts, o, h, l, cl, c in fresh:
                done = _per_row(ts, o, h, l, cl, c)
                if done:
                    stored += 1
                elif done is None:
                    skipped.append(ts)
                else:
                    rejected_bad += 1
                    reasons["lost_race"] = reasons.get("lost_race", 0) + 1

    if rejected_future:
        # LOUD on purpose: this is the shifted-clock signature.
        log.warning(
            "candle ingest %s %s: REJECTED %s future-dated bar(s) (first at "
            "%s, now %s) — the agent's broker-time offset is wrong. Pin "
            "BB_BROKER_UTC_OFFSET on the reporter box; bars already stored "
            "from a wrong offset need scripts/audit_candle_offsets.py.",
            symbol, tf, rejected_future, first_future_ts, now)
    if rejected_invalid:
        log.warning(
            "candle ingest %s %s (source %r): REFUSED %s bar(s) whose values "
            "cannot be a bar — %s; first at %s. Nothing was stored for them "
            "and no held bar was changed.",
            symbol, tf, source, rejected_invalid, reasons, examples[0]["ts"])
    report = {"stored": stored, "rejected_future": rejected_future,
              "rejected_forming": rejected_forming,
              "rejected_malformed": rejected_bad,
              "received": len(rows),
              "rejected_invalid": rejected_invalid,
              "rejected_reasons": reasons,
              "rejected_examples": examples}
    if only_missing:
        report.update(only_missing=True, skipped_existing=len(skipped),
                      skipped_existing_ts=[t.isoformat() for t in sorted(skipped)])
    return report


@router.post("/brain/candles")
async def brain_candles(request: Request, db: Session = Depends(get_db),
                        x_brain_secret: str | None = Header(None)):
    """Market-data ingest from the brain box: {symbol, tf, candles: [...]}."""
    _check_secret(x_brain_secret)
    payload = await request.json()
    payload = _redact_secret(payload)
    symbol = str(payload.get("symbol", ""))
    tf = str(payload.get("tf", "")).lower()
    candles = payload.get("candles", [])
    if not symbol or not tf or not isinstance(candles, list):
        raise HTTPException(422, "symbol, tf, candles[] required")
    rep = upsert_candles_report(db, symbol, tf, candles,
                                source=str(payload.get("source", "brain"))[:64])
    db.commit()
    return {"ok": True, **rep}


@router.post("/brain/bias")
async def brain_bias(request: Request, db: Session = Depends(get_db),
                     x_brain_secret: str | None = Header(None)):
    _check_secret(x_brain_secret)
    payload = await request.json()
    payload = _redact_secret(payload)
    items = payload if isinstance(payload, list) else [payload]
    stored, refused = 0, []
    for item in items:
        # v4.99 (#1) — ONE BAD ITEM MUST NOT KILL THE BATCH. A malformed
        # confidence raised inside the loop, so the whole request 500'd,
        # nothing committed, and every OTHER symbol in that push was lost
        # — the feed stalled on one typo. Bad items are now refused BY
        # NAME in the reply; the good ones store.
        if not isinstance(item, dict):
            refused.append({"item": str(item)[:40], "why": "not an object"})
            continue
        symbol = canonical_symbol(str(item.get("symbol", "")))
        if not symbol:
            refused.append({"symbol": "?", "why": "missing symbol"})
            continue
        # v4.99 (#2) — FRESHNESS LAW VIOLATION, reproduced live: a
        # spread-only post for a NEW symbol created a row whose trend was
        # the literal string "None" (str(bias.trend) on an unflushed
        # row), which every zone reader treats as not-bullish and renders
        # SELL ZONE / BEAR TREND — with a FRESH clock, for 24h. A post
        # that carries no bias never states a direction, so none is
        # stored: the row exists for its spread, its trend is neutral,
        # and its bias clock starts at NEVER so every consumer reads
        # INVALID rather than a fresh opinion nobody sent.
        _bias_content = {"trend", "trend_strength", "confidence",
                         "council_decision", "council_as_of", "risk_level",
                         "as_of"}
        has_bias = bool(_bias_content & set(map(str, item)))
        bias = db.query(MarketBias).filter_by(symbol=symbol).first()
        if bias is None:
            bias = MarketBias(symbol=symbol, trend="neutral")
            if not has_bias:
                bias.updated_at = NEVER_POSTED
            db.add(bias)
        raw_trend = item.get("trend")
        if raw_trend is not None:
            t = str(raw_trend).strip().lower()
            if t in ("bullish", "bearish", "neutral"):
                bias.trend = t
            else:
                refused.append({"symbol": symbol,
                                "why": f"unknown trend {raw_trend!r} — "
                                       f"kept the previous value"})
        # v3.11: trend_strength (0-100) is the market engine's own number,
        # recomputed at push time. Only overwrite confidence when the sender
        # actually supplies it — silently keeping an old confidence beside a
        # freshly stamped trend displayed a stale number as current.
        if item.get("trend_strength") is not None:
            try:
                bias.trend_strength = float(item["trend_strength"])
            except (TypeError, ValueError):
                pass
        if item.get("confidence") is not None:
            try:
                bias.confidence = float(item["confidence"])
            except (TypeError, ValueError):
                refused.append({"symbol": symbol,
                                "why": f"bad confidence "
                                       f"{item['confidence']!r} — kept the "
                                       f"previous value"})
        elif bias.trend_strength is not None and not bias.confidence:
            bias.confidence = bias.trend_strength
        if item.get("source"):
            bias.source = str(item["source"])[:32]
        # The council verdict carries its OWN age, never the market clock.
        c_as_of = parse_event_ts(item.get("council_as_of"))
        if c_as_of:
            bias.council_as_of = c_as_of
        bias.council_decision = str(item.get("council_decision", bias.council_decision))
        bias.risk_level = str(item.get("risk_level", bias.risk_level))
        # Freshness Law: staleness derives from WHEN THE DECISION WAS MADE,
        # not when it was posted. The bias push re-posts within 7 days with
        # the true decision timestamp in `as_of` — using post time here
        # would dress a 5-day-old bias as fresh.
        # v4.55 — SPREAD-ONLY PUSHES MUST NOT REFRESH THE BIAS CLOCK. The
        # periodic spread sampler (OPEN_ITEMS spec for the bot box) posts
        # {symbol, spread, spread_points, spread_source, spread_at} with
        # no bias content; stamping updated_at from such a post would
        # dress a days-old bias as fresh — the exact lie the Freshness
        # Law exists to prevent. Only a post carrying bias content moves
        # the bias clock.
        if has_bias:
            bias.updated_at = parse_event_ts(item.get("as_of")) or utcnow()
        # v4.8 SPREAD AT DECISION TIME (bot box, mt5_tick_at_decision).
        # Stored with its OWN timestamp: a spread is meaningful for
        # minutes, so consumers judge its age themselves rather than
        # inheriting the bias clock. Absent stays absent — never 0.0.
        sp = item.get("spread")
        if sp is not None:
            try:
                bias.spread = float(sp)
            except (TypeError, ValueError):
                bias.spread = None
            spp = item.get("spread_points")
            try:
                bias.spread_points = float(spp) if spp is not None else None
            except (TypeError, ValueError):
                bias.spread_points = None
            bias.spread_source = str(item.get("spread_source", ""))[:32]
            bias.spread_at = (parse_event_ts(item.get("spread_at"))
                              or parse_event_ts(item.get("as_of")) or utcnow())
            # v5.29 (A5) — the sample also goes to the append-only history,
            # stamped with the tier/session AT THE SAMPLE MOMENT. The
            # newest-sample columns above keep their exact meaning.
            if bias.spread is not None:
                from app.services.spread_history import record_sample

                record_sample(db, bias.symbol, bias.spread, bias.spread_points,
                              bias.spread_source, bias.spread_at)
        stored += 1
    db.commit()
    # refusals are NAMED, never swallowed: a sender must be able to see
    # which item it got wrong without reading our logs.
    return {"ok": True, "updated": stored, "refused": refused}


@router.post("/brain/news")
async def brain_news(request: Request, db: Session = Depends(get_db),
                     x_brain_secret: str | None = Header(None)):
    _check_secret(x_brain_secret)
    payload = await request.json()
    payload = _redact_secret(payload)
    # Accept all sender shapes: bare list, single event, or {"events": [...]}
    # envelope — an event silently dropped is a Freshness Law violation
    # (missing news pretending to be low risk).
    if isinstance(payload, dict) and isinstance(payload.get("events"), list):
        items = payload["events"]
    else:
        items = payload if isinstance(payload, list) else [payload]
    stored = 0
    for item in items:
        title = str(item.get("title", ""))
        when = item.get("event_time")
        if not title or not when:
            continue
        from datetime import datetime

        try:
            event_time = datetime.fromisoformat(when)
        except ValueError:
            continue
        # Near-duplicate guard: the feed refines schedules by minutes
        # between hourly fetches (09:33 → 09:34). Same title within ±30min
        # is the SAME event — update its time, never store a twin.
        from datetime import timedelta as _td

        near = (db.query(EconomicEvent)
                .filter(EconomicEvent.title == title,
                        EconomicEvent.event_time >= event_time - _td(minutes=30),
                        EconomicEvent.event_time <= event_time + _td(minutes=30))
                .order_by(EconomicEvent.id).all())
        # WHICH row, when more than one is near: the one AT this time if there is one (then nothing is
        # retimed), else the first stored. It was `.first()` with no order — the database's choice — and it
        # could retime an earlier row onto the minute a later row already held: two rows, one key.
        from app.services.market_time import aware as _aware

        exists = next((e for e in near if _aware(e.event_time) == _aware(event_time)), near[0] if near else None)
        def _econ(key, *alts):
            for k in (key, *alts):
                v = item.get(k)
                if v not in (None, ""):
                    return str(v)[:32]
            return None

        if exists:
            if exists.event_time != event_time:
                exists.event_time = event_time
            # v2.9: the hourly re-post is how ACTUAL arrives after release
            # (and expected/previous refinements) — update, never duplicate.
            for field, val in (("expected", _econ("expected", "forecast")),
                               ("previous", _econ("previous")),
                               ("actual", _econ("actual"))):
                if val is not None:
                    setattr(exists, field, val)
            continue
        currency = str(item.get("currency", "USD"))
        affected = item.get("affected_symbols") or []
        if affected:
            # Canonicalize feed names (XAUUSD→GOLD, BTCUSD→BTC …): every
            # per-symbol filter and the planner news gate match on the
            # platform's canonical symbols — a raw broker name here would
            # make a HIGH event invisible to the gate.
            affected = list(dict.fromkeys(canonical_symbol(str(s)) for s in affected))
            mapping_note = "from feed"
        else:
            # P0.1: feed didn't say which markets — derive from fixed rules
            # and record the rule, so the mapping is auditable, not guessed.
            from app.services.news_map import map_event

            affected, mapping_note = map_event(currency, title)
        db.add(EconomicEvent(
            title=title,
            impact=str(item.get("impact", "medium")),
            currency=currency,
            affected_symbols=affected,
            mapping_note=mapping_note,
            expected=_econ("expected", "forecast"),
            previous=_econ("previous"),
            actual=_econ("actual"),
            event_time=event_time,
        ))
        # The session does not autoflush: without this the existence check above cannot see an event stored
        # earlier in the SAME batch, and one event posted twice in one batch became two rows.
        db.flush()
        stored += 1
    # v5.43 — the FETCH clock: news_state reads when the calendar last
    # posted, not only when its events are; a feed that stops posting
    # reads UNKNOWN after FEED_MAX_AGE_H even while its rows look fresh.
    # v5.131 — a pusher that re-posts a CACHED feed (ForexFactory answered
    # 429) says so with `feed_fetched_at`; the receipt keeps it so the
    # calendar clock is the FETCH, never the post (append-only envelope key).
    receipt = {"batch": len(items), "stored": stored}
    if isinstance(payload, dict) and payload.get("feed_fetched_at"):
        receipt["feed_fetched_at"] = str(payload["feed_fetched_at"])[:40]
        if payload.get("feed_source"):
            receipt["feed_source"] = str(payload["feed_source"])[:40]
    db.add(WebhookLog(source="brain", endpoint="/webhooks/brain/news", payload=receipt))
    db.commit()
    return {"ok": True, "stored": stored, **({"feed_fetched_at": receipt["feed_fetched_at"]}
                                             if "feed_fetched_at" in receipt else {})}


@router.post("/brain/geonews")
async def brain_geonews(request: Request, db: Session = Depends(get_db),
                        x_brain_secret: str | None = Header(None)):
    """🌍 v5.50 — geopolitical headlines, the news the calendar cannot carry.

    Body: {"items": [{"headline": "...", "source": "Reuters World",
                      "url": "https://...", "published_at": "ISO8601"}]}

    Posted by `scripts/push_geonews.py` from a fixed publisher list. Stored,
    classified deterministically, deduped by URL. It gates nothing and
    reaches no executor — display and evidence only.
    """
    _check_secret(x_brain_secret)
    from app.services.geo_news import store

    body = await request.json()
    body = _redact_secret(body)
    items = body.get("items") or body.get("events") or []
    if not isinstance(items, list):
        raise HTTPException(400, "items must be a list")
    counts = store(db, items[:200])
    db.add(WebhookLog(source="brain", endpoint="/webhooks/brain/geonews",
                      payload={"batch": len(items), **counts}))
    db.commit()
    return {"ok": True, **counts}


@router.post("/brain/external")
async def brain_external(request: Request, db: Session = Depends(get_db),
                         x_brain_secret: str | None = Header(None)):
    """🧭 v5.76 — external technical views (KOG first), the door the
    storage had been waiting for since v5.63 (work order, build order 3).

    Body: {"source": "KOG", "items": [{
        "instrument" | "symbol": "GOLD",
        "published_at": "ISO8601 — the AUTHOR's timestamp, never the ingest time",
        "reported_at": "ISO8601, only if different from published_at",
        "author": "…", "horizon": "4H | 1H | 15M | DAILY | WEEKLY | MONTHLY | INTRADAY",
        "directional_statement" | "stated_bias": "BULLISH | BEARISH | NEUTRAL",
        "title": "…", "summary": "…", "url": "…",
        "levels" | "support" | "resistance": [{"price": 4180, "kind": "support", "note": "…"}]
    }]}

    EXTERNAL EVIDENCE, never an order: stored, dated, judged fresh
    against its OWN horizon, shown on the desk and counted by the
    alignment only when fresh for the lane. It creates no entry, stop or
    target and reaches no planner, council or executor (tests over the
    import graph). Author and reported_at ride in `ingest_note`
    (append-only, no schema change). A report with no published_at or no
    instrument is SKIPPED and counted, never guessed.
    """
    _check_secret(x_brain_secret)
    from app.services.external import store

    body = await request.json()
    body = _redact_secret(body)
    items = body.get("items") or body.get("reports") or []
    if not isinstance(items, list):
        raise HTTPException(400, "items must be a list")
    source = str(body.get("source") or "KOG")[:32]
    norm = []
    for it in items[:100]:
        if not isinstance(it, dict):
            continue
        levels = list(it.get("levels") or [])
        for kind in ("support", "resistance"):
            for lv in it.get(kind) or []:
                levels.append({**lv, "kind": kind} if isinstance(lv, dict) else {"price": lv, "kind": kind})
        note_bits = [f"author={it['author']}" for _ in [0] if it.get("author")]
        if it.get("reported_at") and it.get("reported_at") != it.get("published_at"):
            note_bits.append(f"reported_at={it['reported_at']}")
        norm.append({
            "symbol": canonical_symbol(str(it.get("instrument") or it.get("symbol") or "")),
            "published_at": it.get("published_at"), "horizon": it.get("horizon"),
            "stated_bias": it.get("directional_statement") or it.get("stated_bias"),
            "title": it.get("title") or it.get("headline") or "", "summary": it.get("summary") or "",
            "url": it.get("url") or "", "levels": levels, "external_id": it.get("external_id"),
            "ingest_note": "; ".join(note_bits + ["status=EXTERNAL EVIDENCE"]),
        })
    counts = store(db, norm, source=source)
    db.add(WebhookLog(source="brain", endpoint="/webhooks/brain/external",
                      payload={"batch": len(items), "source": source, **counts}))
    db.commit()
    return {"ok": True, "source": source, **counts}


@router.post("/metal/telemetry")
async def metal_telemetry(request: Request, db: Session = Depends(get_db),
                          x_brain_secret: str | None = Header(None)):
    """🥇 v5.105 — the NRTR Gold/Silver EA's ANALYSIS ONLY heartbeat
    (`NRTR_QML_MetalScalper` 1.6.0, a DEMO data witness on the Windows
    box). Body: the EA's snapshot, `{"system":"NQ-EA","kind":"telemetry",
    "mode":"ANALYSIS_ONLY","symbol":"XAUUSD","metal":"GOLD", …}` — stored
    VERBATIM (append-only; unknown keys pass through) under the platform's
    own receipt clock, and read back only by `services/metal_analysis`
    for the /metal page.

    NOT A SIGNAL DOOR: nothing here touches `Signal`, a lane, a plan, a
    gate, a threshold or an executor, and a body whose `mode` is not
    ANALYSIS_ONLY or whose `kind` is not telemetry is refused (400) rather
    than reinterpreted. The receiver reports what it stored, so both ends
    can compare (a push is not delivered until the receiver says so).
    """
    _check_secret(x_brain_secret)
    from app.services.metal_analysis import store

    body = await request.json()
    body = _redact_secret(body)
    if not isinstance(body, dict):
        raise HTTPException(400, "body must be a JSON object")
    try:
        result = store(db, body, utcnow())
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    db.add(WebhookLog(source="nrtr-ea", endpoint="/webhooks/metal/telemetry",
                      payload={"symbol": result["symbol"], "account_mode": result["account_mode"],
                               "skew_sec": result["skew_sec"], "pruned": result["pruned"]}))
    db.commit()
    return {"ok": True, **result}


@router.post("/crypto/telemetry")
async def crypto_telemetry(request: Request, db: Session = Depends(get_db),
                           x_brain_secret: str | None = Header(None)):
    """🪙 v5.107 — the NRTR crypto EA's ANALYSIS ONLY heartbeat
    (`NRTR_QML_CryptoScalper`, the metal EA's derived twin, a DEMO data
    witness). The same snapshot as the metal door plus `asset_class:
    crypto` and `coin`; stored VERBATIM under a canonical coin ticker and
    rule `crypto-analysis-v1`, read back only by `services/crypto_analysis`
    for the /crypto page. A metal, a forex pair or a body without
    `asset_class: crypto` is refused (400) — the two doors never
    reinterpret each other's asset class. NOT A SIGNAL DOOR: nothing here
    touches `Signal`, a lane, a plan, a gate, a threshold or an executor.
    """
    _check_secret(x_brain_secret)
    from app.services.crypto_analysis import store

    body = await request.json()
    body = _redact_secret(body)
    if not isinstance(body, dict):
        raise HTTPException(400, "body must be a JSON object")
    try:
        result = store(db, body, utcnow())
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    db.add(WebhookLog(source="nrtr-ea", endpoint="/webhooks/crypto/telemetry",
                      payload={"symbol": result["symbol"], "account_mode": result["account_mode"],
                               "skew_sec": result["skew_sec"], "pruned": result["pruned"]}))
    db.commit()
    return {"ok": True, **result}


@router.post("/forex/telemetry")
async def forex_telemetry(request: Request, db: Session = Depends(get_db),
                          x_brain_secret: str | None = Header(None)):
    """💱 v5.115 — the NRTR forex EA's ANALYSIS ONLY heartbeat
    (`NRTR_QML_ForexScalper`, the metal engine with a forex asset layer,
    a DEMO data witness). The same snapshot as the metal door plus
    `asset_class: forex`, `pair_class`, `base`, `quote` and `strength`;
    stored VERBATIM under the canonical six-letter pair and rule
    `forex-analysis-v1`, read back only by `services/forex_analysis` for
    the /forex page. A metal, a coin or a body without `asset_class:
    forex` is refused (400) — the three doors never reinterpret each
    other's asset class. NOT A SIGNAL DOOR: nothing here touches
    `Signal`, a lane, a plan, a gate, a threshold or an executor.
    """
    _check_secret(x_brain_secret)
    from app.services.forex_analysis import store

    body = await request.json()
    body = _redact_secret(body)
    if not isinstance(body, dict):
        raise HTTPException(400, "body must be a JSON object")
    try:
        result = store(db, body, utcnow())
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    db.add(WebhookLog(source="nrtr-ea", endpoint="/webhooks/forex/telemetry",
                      payload={"symbol": result["symbol"], "account_mode": result["account_mode"],
                               "skew_sec": result["skew_sec"], "pruned": result["pruned"]}))
    db.commit()
    return {"ok": True, **result}


@router.post("/brain/incident")
async def brain_incident(request: Request, db: Session = Depends(get_db),
                         x_brain_secret: str | None = Header(None)):
    """v5.00 — the bot-side agent reports what it FOUND and what it
    CHANGED on an incident this platform opened (observability milestone
    Part 1 §4).

    Body: {"public_id": "INC-0007",           # required, must exist
           "root_cause": "...", "fix_ref": "branch or commit",
           "tests_summary": "...", "status": "PATCH_PROPOSED"?}

    It may move an incident to INVESTIGATING or PATCH_PROPOSED — the two
    states that mean "work is happening". It may NOT approve, reject or
    resolve: those are the human's buttons in the UI, and a fixer
    marking its own fix approved is exactly the review this system
    exists to keep.
    """
    _check_secret(x_brain_secret)
    payload = await request.json()
    payload = _redact_secret(payload)
    if not isinstance(payload, dict):
        raise HTTPException(400, "expected a JSON object")
    from app.models.platform import Incident

    # THE CONTRACT, and why it now accepts two names (v5.04). The bot
    # side sends `incident_id`; this route read only `public_id`, so the
    # id arrived empty and the lookup 404'd on '' — an error that named
    # the symptom and hid the cause, and cost a round trip to diagnose.
    # Accepting a second key is an ADDITION, never a rename, so the
    # append-only contract holds. (This is not the "silent alias patch"
    # refused for SYMBOL names: a request field has no stored history to
    # merge, while a symbol alias fuses two data lineages into one row.)
    pid = str(payload.get("public_id")
              or payload.get("incident_id") or "").strip()
    if not pid:
        raise HTTPException(400, "missing incident id — send 'public_id' "
                                 "(canonical) or 'incident_id', e.g. "
                                 "'INC-0001'. Keys seen: "
                                 + ", ".join(sorted(map(str, payload))[:12]))
    row = db.query(Incident).filter_by(public_id=pid).first()
    if row is None:
        raise HTTPException(404, f"no incident {pid!r} — ids are stable, "
                                 f"allocated once and never renumbered by a "
                                 f"rebuild; check the id, not the deploy")
    for field in ("root_cause", "fix_ref", "tests_summary"):
        if payload.get(field) is not None:
            setattr(row, field, str(payload[field])[:4000])
    asked = str(payload.get("status", "")).strip().upper()
    refused = None
    if asked:
        if asked in ("INVESTIGATING", "PATCH_PROPOSED"):
            row.status = asked
        else:
            refused = (f"{asked} refused — an agent may report work "
                       f"(INVESTIGATING / PATCH_PROPOSED); APPROVED, "
                       f"REJECTED and RESOLVED are the human's buttons")
    row.updated_at = utcnow()
    db.add(WebhookLog(source="brain", endpoint="/webhooks/brain/incident",
                      payload={"public_id": pid, "status": row.status}))
    db.commit()
    return {"ok": True, "public_id": pid, "status": row.status,
            "refused": refused}


@router.post("/brain/scenario")
async def brain_scenario(request: Request, db: Session = Depends(get_db),
                         x_brain_secret: str | None = Header(None)):
    """v4.84 — LIVE SCENARIO STATE ingest (Week-2 autonomy collection).

    The bot box's auto_live engine logs per-symbol scenario states
    (⚪/🟡/🟢/🔴/⛔) to its own journal and POSTs each STATE CHANGE here
    — the platform never scrapes the box. One item or a list:

        {"symbol": "SILVER", "state": "🟢 ARMED",
         "as_of": "<UTC ISO of the STATE CHANGE, never the post time>",
         "detail": "retest held at 68.90", "scenario_id": "...?"}

    Contract, same laws as every ingest:
    - symbol canonicalized like everywhere else;
    - `as_of` REQUIRED — a state without its own clock cannot pass the
      Freshness Law, and the display refuses to age it off post time;
    - the item is stored VERBATIM (append-only journal row, kind
      "scenario"); unknown keys pass through and are never renamed;
    - the platform renders the state's OWN words and emoji — it colours
      nothing, judges nothing, and no code path here can reach a bot.
    """
    _check_secret(x_brain_secret)
    payload = await request.json()
    payload = _redact_secret(payload)
    items = payload if isinstance(payload, list) else [payload]
    stored, rejected = 0, []
    for item in items:
        if not isinstance(item, dict):
            rejected.append({"item": str(item)[:60], "why": "not an object"})
            continue
        sym = canonical_symbol(str(item.get("symbol", "")))
        state = str(item.get("state", "")).strip()
        as_of_raw = item.get("as_of")
        missing = [k for k, v in (("symbol", sym), ("state", state),
                                  ("as_of", as_of_raw)) if not v]
        if missing:
            rejected.append({"symbol": sym or "?",
                             "why": f"missing {', '.join(missing)}"})
            continue
        try:
            as_of = datetime.fromisoformat(str(as_of_raw).replace("Z", "+00:00"))
        except ValueError:
            rejected.append({"symbol": sym, "why": f"bad as_of {as_of_raw!r}"})
            continue
        db.add(BrainArtifact(kind="scenario", system="v7",
                             title=f"{sym} {state}"[:255],
                             payload={**item, "symbol": sym},
                             generated_at=as_of))
        stored += 1
    db.commit()
    return {"stored": stored, "rejected": rejected}


@router.post("/brain/outlook")
async def brain_outlook(request: Request, db: Session = Depends(get_db),
                        x_brain_secret: str | None = Header(None)):
    """v4.39 — Row 2 ingest: a weekly or monthly outlook with its
    scenario map. Human/bot-box AUTHORED; the platform only renders it
    against measured price and expires it loudly.

    Body: {"symbol": "GOLD", "horizon": "weekly"|"monthly",
           "thesis": "...", "source": "bot box",
           "scenarios": [{"when": "above"|"below", "level": 4500.0,
                          "reading": "bullish acceptance"}, ...],
           "valid_hours": 168?}  # default weekly 168h / monthly 720h

    TWO REFUSALS ARE THE CONTRACT:
    - "confidence"/"probability"/"chance" keys are REJECTED BY NAME,
      anywhere in the payload. A confidence label with no arithmetic is
      a probability wearing an adjective; the counted context rendered
      beside the board is the only confidence this platform shows.
    - Unrecognised keys are NAMED in the reply (`ignored_keys`), never
      swallowed — an accepted-but-ignored field is how the macro feed
      stayed dark for a week.
    Append-only: every post is a NEW row; there is no update path.
    """
    _check_secret(x_brain_secret)
    payload = await request.json()
    payload = _redact_secret(payload)
    if not isinstance(payload, dict):
        raise HTTPException(400, "expected a JSON object")

    from app.services.outlook import DEFAULT_VALID_H, HORIZONS

    banned = {"confidence", "probability", "chance"}
    hit = sorted(banned & {str(k).lower() for k in payload})
    for s in payload.get("scenarios") or []:
        if isinstance(s, dict):
            hit += sorted(banned & {str(k).lower() for k in s})
    if hit:
        raise HTTPException(400, (
            f"refusing field(s) {hit}: a confidence/probability label "
            f"with no arithmetic behind it is a probability wearing an "
            f"adjective. The desk computes counted context (timeframes "
            f"agreeing, macro legs known/unknown) and shows the inputs — "
            f"send levels and readings, not certainty."))

    # v4.59 — canonicalize like every other ingest (bias, candles,
    # signals already do). Without this, XAUUSD and GOLD would be two
    # outlook identities: the poster's alias stores under one name, the
    # desk queries another, and the page reads ABSENT while the row
    # exists. One symbol, one identity, at the door.
    symbol = canonical_symbol(str(payload.get("symbol") or ""))
    horizon = str(payload.get("horizon") or "").lower().strip()
    thesis = str(payload.get("thesis") or "").strip()
    source = str(payload.get("source") or "").strip()
    if not symbol:
        raise HTTPException(400, "symbol is required")
    if horizon not in HORIZONS:
        raise HTTPException(400, f"horizon must be one of {list(HORIZONS)}, "
                                 f"got {horizon!r}")
    if not thesis:
        raise HTTPException(400, "thesis is required — an outlook with no "
                                 "thesis is a blank wearing an envelope")
    if not source:
        raise HTTPException(400, "source is required — every outlook names "
                                 "its author (a person or the bot box)")

    scenarios = payload.get("scenarios", [])
    if not isinstance(scenarios, list):
        raise HTTPException(400, "scenarios must be a list")
    clean = []
    for i, s in enumerate(scenarios):
        if not isinstance(s, dict):
            raise HTTPException(400, f"scenario[{i}] must be an object")
        when = str(s.get("when") or "").lower()
        reading = str(s.get("reading") or "").strip()
        level = s.get("level")
        if when not in ("above", "below"):
            raise HTTPException(400, f"scenario[{i}].when must be 'above' "
                                     f"or 'below', got {s.get('when')!r}")
        if not isinstance(level, (int, float)) or isinstance(level, bool):
            raise HTTPException(400, f"scenario[{i}].level must be a number, "
                                     f"got {level!r}")
        if not reading:
            raise HTTPException(400, f"scenario[{i}].reading is required — "
                                     f"a level with no meaning is noise")
        clean.append({"when": when, "level": float(level), "reading": reading})

    try:
        valid_hours = int(payload.get("valid_hours") or DEFAULT_VALID_H[horizon])
    except (TypeError, ValueError):
        raise HTTPException(400, "valid_hours must be an integer")
    valid_hours = max(1, min(valid_hours, 24 * 90))

    known = {"symbol", "horizon", "thesis", "source", "scenarios",
             "valid_hours"}
    ignored = sorted(set(map(str, payload)) - known)

    from datetime import timedelta as _td

    row = Outlook(symbol=symbol, horizon=horizon, thesis=thesis[:4000],
                  scenarios=clean, source=source[:48],
                  valid_until=utcnow() + _td(hours=valid_hours))
    db.add(row)
    db.commit()
    return {"ok": True, "id": row.id, "symbol": symbol, "horizon": horizon,
            "scenarios": len(clean), "valid_until": row.valid_until.isoformat(),
            "ignored_keys": ignored,
            "note": "append-only: a changed mind is a new POST, not an edit"}

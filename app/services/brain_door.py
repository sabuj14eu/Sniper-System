"""🚪 WHICH DOOR DID THIS ROW COME THROUGH — the brain's mirror, or the sender's own post (v5.255, brain-door-v1;
v5.256 adds the shadow witness, shadow-v1).

WHY THIS EXISTS. Until 6 Dec 2026 the platform answered "is this the brain's row?" with one comparison:
`system == "v18"`. That was true while TradingView was the only sender the brain judged. It stops being true the
day EA18 (the v18 Expert Advisor on MT5, label `BSmt5`) becomes the sender: the brain judges an EA18 alert exactly
like a Pine alert and mirrors its decision here with `system: "BSmt5"` passed through (the brain's
`platform_mirror.build_platform_payload`), and this platform files every label containing "mt5" under the arm
`mt5` (`webhooks.normalize_system`, v5.132). So on that day:

  - the planner (5.254) and the brain view (5.234) would find NO brain plan for any symbol, because they read
    `v18` rows only, while a brain-approved EA18 plan sat beside them as "another sender's row";
  - the row itself would be captioned "not judged by the council" and its door "EA journal posted straight to
    the platform" — the opposite of what happened to it.

And the arm `mt5` already holds a second, different thing: the EA's OWN journal (label `BS-MT5`,
`kind: "event"`, events fired / placed / executed / rejected / closed), posted straight to this platform and
judged by nobody (OPEN_ITEMS 2026-10-14 17:10Z). One word carrying two facts.

THE RULE. The door is read from what the row CARRIES, never from its arm alone and never from silence:

  BRAIN         a `v18` row (unchanged), or an `mt5` row whose stored payload carries the two keys only the
                brain's mirror writes — `council` (a dict) and `executor_account` — and is not an event.
  SELF_POSTED   an `mt5` row with `kind: "event"`, or one that carries the twin EA's own label `BS-MT5` and no
                mirror key: the EA's own journal line.
  UNKNOWN       an `mt5` row that is neither shape. It is not called the brain's and not called the EA's.
  OTHER_SENDER  every other arm (`v7`, `NQ-EA`, ...): its own sender, as before.

A BRAIN row from EA18 is the brain's decision on ANOTHER CALCULATOR's alert. It may stand as "the brain's plan",
and it is NEVER counted with the TradingView rows: the sender is named on the row (`sender_name`), and every
population cut stays by arm (`v18` vs `mt5`).

SHADOW WITNESS (v5.256, shadow-v1). The brain can take a sender's alerts in SHADOW (its `SHADOW_SYSTEMS`): each
alert is journaled and mirrored here and refused before any council spend and before any dispatch, with
`decision_path: "gate:ShadowGate"` (bot window, 6 Dec 2026 14:17 UTC; spelling confirmed on the mirror row 15:08
UTC). `rejected_by: "ShadowGate"` is NOT the test: since 2 Sep a SHADOW SYMBOL (NVDA) row carries that word too,
and that row WAS judged — its path is `council` or `grade_path`, its reason holds the verdict — and is only not
dispatched. It stays an ordinary brain row here. One word, two facts; the path separates them. Such a row
DID pass the brain's door, so its door stays BRAIN — and it is NOT a decision on merit. Read as an ordinary row it
would do two false things: (1) stand as "the brain's newest row" for its symbol and HIDE an approved plan from
another sender printed minutes earlier — the 5.254 masking again; (2) be counted as a rejection. So: `is_shadow`
names it from what the row carries, the newest-row readers below step over it, and every count keeps it apart.
`decision_path` is the brain's own word for who decided (council / grade_path / manage / gate:<Name> / unknown),
passed through verbatim; a row without the key says None, never a guess.

NOT A GATE. Display and read models only; nothing here sends, approves or routes anything (Iron Rule 1).
"""
from __future__ import annotations

RULE = "brain-door-v1"
BRAIN, SELF_POSTED, UNKNOWN, OTHER_SENDER = "BRAIN", "SELF_POSTED", "UNKNOWN", "OTHER_SENDER"
BRAIN_SYSTEM, EA_SYSTEM = "v18", "mt5"
# The keys `platform_mirror.build_platform_payload` always writes and the EA's own journal never does.
MIRROR_KEYS = ("council", "executor_account")
EA_JOURNAL_LABEL = "BS-MT5"
# How many of the EA arm's newest rows are read to find one the brain decided. The EA's journal writes a handful
# of event rows per signal; the caller is told when the read was cut (`scan_cut`).
LOOK = 1000

PATH_KEY, SHADOW_RULE = "decision_path", "shadow-v1"
SHADOW_PATH = "gate:shadowgate"                                     # compared lower-case; printed as sent
SHADOW_WORDS = ("witnessed in SHADOW — journaled and mirrored, refused before the council and before any dispatch; "
                "not a refusal on merit and never a plan")

DOOR_WORDS = {
    BRAIN: "decided by the brain",
    SELF_POSTED: "the EA's own journal line, posted straight to the platform — decided by nobody here",
    UNKNOWN: "door UNKNOWN — the row carries neither the brain's mirror keys nor the EA's journal shape",
    OTHER_SENDER: "another sender's own row — not the brain's",
}


def door(system: str | None, raw_payload) -> str:
    """BRAIN / SELF_POSTED / UNKNOWN / OTHER_SENDER for one stored signal row. Pure; never raises."""
    if system == BRAIN_SYSTEM:
        return BRAIN
    if system != EA_SYSTEM:
        return OTHER_SENDER
    rp = raw_payload if isinstance(raw_payload, dict) else {}
    if str(rp.get("kind") or "").strip().lower() == "event":
        return SELF_POSTED
    if isinstance(rp.get("council"), dict) and all(k in rp for k in MIRROR_KEYS):
        return BRAIN
    # the twin EA's own label (hyphenated — OPEN_ITEMS 2026-10-14 17:10Z, pinned by test_mt5_label_5146): a row
    # that says it and carries no mirror key is the EA's journal even when `kind` was not copied onto it
    if str(rp.get("system") or "").strip().upper().replace("_", "-") == EA_JOURNAL_LABEL:
        return SELF_POSTED
    return UNKNOWN


def decision_path(raw_payload) -> str | None:
    """The brain's own word for who decided this row, verbatim (trimmed, at most 64 characters). None when the
    row carries no such key — an older row, or another sender's. Never inferred from the council object."""
    rp = raw_payload if isinstance(raw_payload, dict) else {}
    v = rp.get(PATH_KEY)
    if v in (None, "") or isinstance(v, (dict, list, bool)):
        return None
    return str(v).strip()[:64] or None


def is_shadow(raw_payload) -> bool:
    """True when the row says the brain only WITNESSED it (shadow-v1): `decision_path` is gate:ShadowGate.
    `rejected_by: ShadowGate` alone is not enough — a shadow SYMBOL row carries it and was judged. Pure."""
    return str(decision_path(raw_payload) or "").lower() == SHADOW_PATH


def _newest_decided(q):
    """The first row of `q` (already newest-first) that is not a shadow witness. One row read while the newest
    row is an ordinary one — the common case; a bounded walk only when it is a witness."""
    first = q.first()
    if first is None or not is_shadow(first.raw_payload):
        return first
    return next((r for r in q.limit(LOOK) if not is_shadow(r.raw_payload)), None)


def is_brain_row(sig) -> bool:
    return sig is not None and door(getattr(sig, "system", None), getattr(sig, "raw_payload", None)) == BRAIN


def newest_brain_signal(db, symbol: str, *filters):
    """The brain's newest row for `symbol` under the caller's own filters: the newest `v18` row, or an EA18 row
    the brain decided when one is newer. One indexed read, and a second only over EA rows NEWER than the first
    answer — so while no EA18 row exists this costs what `system == "v18"` cost."""
    from app.models.trading import Signal

    base = db.query(Signal).filter(Signal.symbol == symbol, *filters)
    pine = _newest_decided(base.filter(Signal.system == BRAIN_SYSTEM).order_by(Signal.created_at.desc()))
    q = base.filter(Signal.system == EA_SYSTEM)
    if pine is not None:
        q = q.filter(Signal.created_at > pine.created_at)
    for row in q.order_by(Signal.created_at.desc()).limit(LOOK):
        # v5.256 — a shadow witness is never "the brain's newest row": it would hide the plan beneath it
        if door(row.system, row.raw_payload) == BRAIN and not is_shadow(row.raw_payload):
            return row
    return pine


def newest_brain_signals(db, symbols) -> dict:
    """{symbol: the brain's newest row} for MANY symbols — the Radar's read. Same answer as `newest_brain_signal`
    per symbol (a test compares them), from one grouped read plus one keyed fetch per symbol that has a row.

    Why not the per-symbol read in a loop: `WHERE symbol = :s AND system = 'v18' ORDER BY created_at DESC LIMIT 1`
    is answered by walking the `created_at` index backwards until a row matches. For a symbol that has other
    senders' rows and NO `v18` row (the forex pairs and LTC the NRTR EAs journal) that walk is the whole table —
    measured here on PostgreSQL 16, 433,000 rows: 50 ms for ONE such symbol, against 18 ms for this grouped read
    over thirty symbols. Not measured on the box."""
    from sqlalchemy import func

    from app.models.trading import Signal

    symbols = [s for s in dict.fromkeys(symbols or ()) if s]
    if not symbols:
        return {}
    stamps = dict(db.query(Signal.symbol, func.max(Signal.created_at))
                  .filter(Signal.system == BRAIN_SYSTEM, Signal.symbol.in_(symbols)).group_by(Signal.symbol).all())
    out = {}
    for sym in symbols:
        stamp = stamps.get(sym)
        pine = (db.query(Signal).filter(Signal.symbol == sym, Signal.system == BRAIN_SYSTEM, Signal.created_at == stamp)
                .order_by(Signal.id.desc()).first()) if stamp is not None else None
        if pine is not None and is_shadow(pine.raw_payload):       # v5.256 — step over a witness, as the single read does
            pine = _newest_decided(db.query(Signal).filter(Signal.symbol == sym, Signal.system == BRAIN_SYSTEM)
                                   .order_by(Signal.created_at.desc()))
        q = db.query(Signal).filter(Signal.symbol == sym, Signal.system == EA_SYSTEM)
        if pine is not None:
            q = q.filter(Signal.created_at > pine.created_at)
        row = next((r for r in q.order_by(Signal.created_at.desc()).limit(LOOK)
                    if door(r.system, r.raw_payload) == BRAIN and not is_shadow(r.raw_payload)), pine)
        if row is not None:
            out[sym] = row
    return out


def newest_other_signal(db, symbol: str, *filters, system: str | None = None):
    """The newest row for `symbol` that is NOT the brain's (optionally of one arm): a `v7` or `NQ-EA` row, or an
    `mt5` row the brain did not decide. Bounded like `newest_brain_signal`."""
    from app.models.trading import Signal

    q = db.query(Signal).filter(Signal.symbol == symbol, Signal.system != BRAIN_SYSTEM, *filters)
    if system is not None:
        q = q.filter(Signal.system == system)
    for row in q.order_by(Signal.created_at.desc()).limit(LOOK):
        if door(row.system, row.raw_payload) != BRAIN:
            return row
    return None

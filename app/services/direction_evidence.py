"""📏 DIRECTION EVIDENCE LEDGER (v5.108) — how far the measured population
behind `VALIDATED_DIRECTIONS` has got, so the alignment card's "news
direction (validated)" row says WHY it is UNKNOWN in numbers rather than
reading `n=0` forever.

Shyam, 2026-10-03: "this 3 line all time unknown … so you need to update
this 3 data." The row was UNKNOWN because the direction registry is empty
on purpose (news_facts: an entry is a claim backed by a measured,
out-of-sample population, and a test keeps it empty until one exists).
The INSTRUMENT that measures that population already runs: the EVENT
REACTION recorder (reaction-v1) writes one immutable row per past event
and asset — where the asset went over the window, and whether it moved
the way the stated convention expected (AGREE / CONFLICT / MIXED). This
module only COUNTS those rows per event family, splits them by time into
the first 80 % (search) and the newest 20 % (holdout, Quant Lab law),
and reports n against the Evidence Law floors. It outputs NO direction:
the registry stays empty until a human promotes a cell with its
population named, in code and in a test. A ledger is not a verdict.

Reads `event_reactions` only. Imports no decider; no decider imports it.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.trading import EventReaction
from app.services.market_time import aware

RULE = "direction-ledger-v1"
REACTION_RULESET = "reaction-v1"
N_BELIEVE = 20      # Evidence Law: below this a cell is luck
N_JUDGE = 100       # ~100 to judge
HOLDOUT_SHARE = 0.2 # the newest 20 % of each family is the holdout (spent once, never re-armed)
GRADED = ("AGREE", "CONFLICT", "MIXED")

# v5.273 — "Nonfarm Productivity" is not payrolls: named first, so the NFP words never see it
_FAMILY_WORDS = (("PRODUCTIV", "OTHER"),
                 ("NON-FARM", "NFP"), ("NONFARM", "NFP"), ("PAYROLL", "NFP"), ("CPI", "CPI"), ("PCE", "PCE"),
                 ("PPI", "PPI"), ("FOMC", "FOMC"), ("FED ", "FOMC"), ("RATE DECISION", "RATE"), ("GDP", "GDP"),
                 ("RETAIL", "RETAIL"), ("UNEMPLOY", "JOBS"), ("JOBLESS", "JOBS"), ("CLAIMS", "JOBS"), ("ISM", "ISM"),
                 ("PMI", "PMI"), ("ECB", "ECB"), ("BOE", "BOE"), ("BOJ", "BOJ"), ("TREASURY", "AUCTION"))


def family_of(title: str) -> str:
    """A coarse event family from the title — grouping only, never a direction."""
    t = (title or "").upper()
    for word, fam in _FAMILY_WORDS:
        if word in t:
            return fam
    return "OTHER"


def _current_rows(db: Session, asset: str) -> list[EventReaction]:
    rows = (db.query(EventReaction)
              .filter(EventReaction.ruleset == REACTION_RULESET, EventReaction.asset == asset.upper())
              .order_by(EventReaction.event_time.desc(), EventReaction.created_at.desc()).all())
    seen, current = set(), []
    for r in rows:                         # newest measurement per (event, asset) is current, the rest superseded
        key = (r.event_id, r.asset)
        if key in seen:
            continue
        seen.add(key)
        if r.verdict in GRADED:
            current.append(r)
    return current


def _cell(rows: list[EventReaction]) -> dict:
    n = len(rows)
    agree = sum(1 for r in rows if r.verdict == "AGREE")
    conflict = sum(1 for r in rows if r.verdict == "CONFLICT")
    return {"n": n, "agree": agree, "conflict": conflict, "mixed": n - agree - conflict,
            "agree_pct": (round(100.0 * agree / n) if n else None)}


def ledger(db: Session, asset: str, now: datetime | None = None) -> dict:
    """Counts only. `qualifies` is False until a family's HOLDOUT cell alone
    clears N_BELIEVE — and even then nothing here writes the registry."""
    now = aware(now) if now else datetime.now(timezone.utc)
    rows = _current_rows(db, asset)
    by_family: dict[str, list[EventReaction]] = {}
    for r in rows:
        by_family.setdefault(family_of(r.event_title), []).append(r)
    fams = []
    for fam, frs in sorted(by_family.items(), key=lambda kv: -len(kv[1])):
        ordered = sorted(frs, key=lambda r: aware(r.event_time))           # oldest first: the split is by time
        k = max(1, int(round(len(ordered) * HOLDOUT_SHARE))) if len(ordered) >= 5 else 0
        search, holdout = (ordered[:-k], ordered[-k:]) if k else (ordered, [])
        fams.append({"family": fam, "all": _cell(ordered), "search": _cell(search), "holdout": _cell(holdout),
                     "newest": aware(ordered[-1].event_time), "oldest": aware(ordered[0].event_time),
                     "tier": ("luck" if len(ordered) < N_BELIEVE else "early" if len(ordered) < N_JUDGE else "judgeable"),
                     "holdout_clears_floor": len(holdout) >= N_BELIEVE})
    n = len(rows)
    top = fams[0] if fams else None
    if n == 0:
        line = "measured so far: n=0 graded event reactions for this asset — the recorder needs candle coverage around past events"
    else:
        parts = ", ".join(f"{f['family']} {f['all']['n']}" for f in fams[:4])
        line = (f"measured so far: n={n} graded reactions ({parts}) — floor {N_BELIEVE} to believe, ~{N_JUDGE} to judge; "
                f"agree with convention {sum(f['all']['agree'] for f in fams)}/{n}; holdout cells: "
                + ", ".join(f"{f['family']} {f['holdout']['n']}" for f in fams[:4]))
    return {"rule": RULE, "asset": asset.upper(), "as_of": now, "n": n, "floor": N_BELIEVE, "judge": N_JUDGE,
            "families": fams, "top_family": top["family"] if top else "", "qualifies": False,
            "line": line,
            "what_would_qualify": (f"one family whose HOLDOUT cell (newest {int(HOLDOUT_SHARE * 100)} %) alone reaches "
                                   f"n>={N_BELIEVE} with one sign — then a human names that population in "
                                   "news_facts.VALIDATED_DIRECTIONS and in its test; nothing here does it")}

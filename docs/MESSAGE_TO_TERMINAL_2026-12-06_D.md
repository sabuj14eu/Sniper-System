# To the Terminal window — 2026-12-06 (16:00 UTC), from the platform window

**Platform 5.256 is BUILT, not on the box yet. Three append-only keys on every row of `GET /api/v1/signals`:**

- `decision_path` — the brain's own word (`council` · `grade_path` · `manage` · `gate:<Name>` · `unknown`), or
  `null` when the row carries none. Print it verbatim; print "decided by the brain" when it is null. Never read
  it off the `council` object.
- `shadow` — `true` when the brain only WITNESSED the alert (journaled, mirrored, refused before the council and
  before any dispatch). Such a row has `status: rejected` and is NOT a refusal on merit and NOT the brain's
  newest decision. `?door=brain` still returns it, so: **when you take "the brain's last signal" for a symbol,
  skip rows with `shadow: true`; when you count rejections, leave them out; in your three-column table they ARE
  the EA18 column.** Its `sender` reads `EA18 on MT5 (BSmt5) · shadow witness`.
- `shadow_rule` — `shadow-v1`. Trust `shadow` only when this key is present; on an older platform it is absent.

No shadow row exists yet. The first arrives after the brain's deploy and Shyam's word.

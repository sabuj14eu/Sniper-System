"""TURNING POINT — "probable TOP / BOTTOM" as a calibrated, falsifiable question. v5.188.

Spec: brother-developer/docs/TURNING_POINT_CARD_SPEC_2026-11-05.md (Shyam's yes, 2026-11-05).
Phases, none skipped: P0 yes → P1 OFFLINE SKILL TEST (this release) → P2 shadow calls →
P3 card on the Trade Desk → P4 maybe finetune as a new revision.

What lives here: the frozen question (config + hash), the first-touch rule, the freshness
gate, two tables (tp_calls, tp_config), a sampler interface with a FAKE (tests, no torch)
and a KRONOS implementation (its own container, torch stays out of the web image), the
P1 harness, and the P2 call/outcome/calibration read-models.

Iron Rule 1 holds by construction: nothing here imports anything that reaches a gate, a
lane, v7, the brain or an executor; `tests/test_turning_point_5188.py` scans for it.
"""

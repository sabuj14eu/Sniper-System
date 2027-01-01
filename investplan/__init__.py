"""INVESTMENT PLAN (5.321) — research support for holding an asset for weeks to months.

Pure functions over stored, CLOSED daily bars: the grade of the data, where the price stands in its own
history, what that history did over a chosen holding time (with its independent sample count), and the
arithmetic of a buying plan from the user's own numbers. It is not advice. Nothing here reads a signal,
places an order, reaches a broker or calls a model; `tests/test_investplan_guard_5321.py` keeps that true.
Design: docs/superpowers/specs/2027-01-01-investment-plan-design.md
"""

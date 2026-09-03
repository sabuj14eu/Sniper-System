"""Build identity, shown on every page (v4.33).

WHY THIS EXISTS. Debugging the NY block cost a round-trip that opened
with "Shyam is confirming the deployed commit" — nobody could tell from
the screen which code was running. A version the user can read aloud
turns "is it deployed?" from an investigation into a glance.

Bump VERSION in the same commit as the release it names. It is the
CODE's identity, not git's: the container has no .git, so a SHA cannot
be read at runtime, and a version that lies is worse than none.
"""

VERSION = "5.25.3"

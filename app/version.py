"""Build identity, shown on every page (v4.33).

WHY THIS EXISTS. Debugging the NY block cost a round-trip that opened
with "Shyam is confirming the deployed commit" — nobody could tell from
the screen which code was running. A version the user can read aloud
turns "is it deployed?" from an investigation into a glance.

Bump VERSION in the same commit as the release it names. It is the
CODE's identity, not git's: the container has no .git, so a SHA cannot
be read at runtime, and a version that lies is worse than none.

IT LIED FOR FIVE RELEASES. 5.48 through 5.52 all shipped without this
line moving, so every page read "v5.47" while the box ran something
else — the precise failure the paragraph above describes, committed by
the releases that came after it. An instruction in a docstring is not a
control; `tests/test_version_marker_552.py` now ties this string to the
newest heading in docs/CHANGELOG.md, which a release cannot skip.

`app.__version__` is an alias of this. One number, two names, never two
numbers.
"""

VERSION = "5.140"

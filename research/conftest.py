"""Research code is NOT part of the platform's test run.

`research/` holds offline studies (their own Python environment, their own data, nothing imported by `app`, and no
Dockerfile copies this folder into an image). The platform's `pytest -q` must not collect them: they need numpy and
market files that are not in the repository. To run a study's own tests on purpose, set P1_TESTS=1 (see its README).
"""
import os

collect_ignore_glob = [] if os.environ.get("P1_TESTS") else ["*"]

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /srv/brotherbot

# v5.312 — THE IMAGE INSTALLS THE LOCK, NOT "THE NEWEST". `requirements.txt` used to say `fastapi>=0.111`, so every
# build took whatever was newest that day and the box ran a web framework no test had run (0.170.6, then 0.170.7 with
# starlette 1.11.2, against 0.170.3 with 1.7.0 in the tests). requirements.lock names every package at one version with
# its hashes; `--require-hashes` makes pip refuse a file that is not the one that was tested.
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock

# CONFIG IS CODE'S DATA AND MUST SHIP WITH IT. It was missing for one
# release and the failure was silent in the worst way: `crypto_sources`
# caught the read error, returned an empty registry, and every publisher
# became tier UNKNOWN — so the rule barring social posts from
# corroborating an event was simply OFF in production while every test
# passed, because tests read the file from the repo.
# `tests/test_config_ships_569.py` asserts every config path the code
# reads is copied here.
COPY config ./config
COPY app ./app
COPY scripts ./scripts
COPY agents ./agents
# v5.25.3 — Brother Developer Phase 1 (read-only intelligence) rides in the image
COPY tools ./tools
# v5.162 — STOCK HUNTER, the separate research service (its own compose service runs
# `python -m stockhunter.run`; the app only reads its tables)
COPY stockhunter ./stockhunter
# v5.185 — CRYPTO HUNTER, the second separate research service (compose service `cryptohunter`
# runs `python -m cryptohunter.run`; the app only reads its ch_* tables)
COPY cryptohunter ./cryptohunter
# v5.188 — TURNING POINT: the app imports its two tables, so the package ships; the model code
# under turning_point/kronos_vendor is imported only by the separate research image
COPY turning_point ./turning_point
# v5.321 — INVESTMENT PLAN: the app imports its two tables and its page logic at start, so the package ships
# (`tests/test_investplan_guard_5321.py` fails when a package app/ imports is not copied here)
COPY investplan ./investplan
# v5.167 — the Stock Hunter verification runs its lifecycle tests inside the container (sqlite test db)
COPY tests ./tests
# v5.257 — /admin/engineering shows what the last window wrote down: the two record files ship with the build
COPY docs/OPEN_ITEMS.md docs/CHANGELOG.md ./docs/

# STATE IS NOT CONFIG AND MUST OUTLIVE THE IMAGE. Feed verification
# results are what THIS MACHINE FOUND, and v5.68 wrote them to
# `config/feed_state.yaml` — inside the container's writable layer,
# which a rebuild throws away. Nine verified feeds became zero on the
# next deploy, silently, and the platform correctly reported NO
# COVERAGE for a pipe nobody had broken. The directory is created here
# so the named volume in docker-compose.yml inherits its ownership;
# a volume mounted over a path the image does not have comes up
# root-owned and the app cannot write to it.
RUN mkdir -p /srv/brotherbot/state
RUN useradd -m brotherbot && chown -R brotherbot /srv/brotherbot
USER brotherbot

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import httpx; httpx.get('http://127.0.0.1:8000/readyz', timeout=4).raise_for_status()"

# v4.82 — DEPLOYMENT.md's own scaling note: multiple workers so one slow
# request cannot queue the whole site. The sweeper elects a single worker
# via flock (app/main.py), so N workers never sweep N times.
# v5.236 — `--timeout-worker-healthcheck 30` (uvicorn's default is 5). The supervisor KILLS a worker that does not
# answer its ping in that time, and with it every request the worker holds. On 1 Dec 2026 that was the 504s: the
# worker running the sweep paused longer than 5 s and was killed about eight times in six hours. The sweep has
# left the web workers (app/sweeper_proc.py); 30 s is the margin for a heavy page, still far under "hung".
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--timeout-worker-healthcheck", "30", "--proxy-headers", "--forwarded-allow-ips", "*"]

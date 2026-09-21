FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /srv/brotherbot

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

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

RUN useradd -m brotherbot && chown -R brotherbot /srv/brotherbot
USER brotherbot

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import httpx; httpx.get('http://127.0.0.1:8000/readyz', timeout=4).raise_for_status()"

# v4.82 — DEPLOYMENT.md's own scaling note: multiple workers so one slow
# request cannot queue the whole site. The sweeper elects a single worker
# via flock (app/main.py), so N workers never sweep N times.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--proxy-headers", "--forwarded-allow-ips", "*"]

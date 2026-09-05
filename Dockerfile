FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /srv/brotherbot

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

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

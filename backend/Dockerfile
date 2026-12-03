# syntax=docker/dockerfile:1
#
#   docker build -t alune-api backend/
#   docker run --env-file backend/.env -p 8000:8000 alune-api
#
# APP_ENV=prod: the app refuses to start without Postgres (DATABASE_URL=postgresql+psycopg://...)
#
# Multi-stage: the runtime image has the virtualenv and the code only (no pip, no
# compilers, no tests), runs as an unprivileged user and reports its own health.

ARG PYTHON_VERSION=3.12

# ---- builder: install the pinned dependencies and the package into a virtualenv ----
FROM python:${PYTHON_VERSION}-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /build
COPY pyproject.toml requirements-lock.txt ./
COPY alune ./alune
# vieneu: the Vietnamese voice (TTS_ENGINE=vieneu, ~700 MB RAM, fine on a 2 GB instance).
# Installed under the same pins, so a conflict fails the build instead of changing a version.
RUN pip install -c requirements-lock.txt . \
    && pip install -c requirements-lock.txt vieneu==3.8.5 \
    && python -m pip uninstall -y pip

# ---- runtime ----
FROM python:${PYTHON_VERSION}-slim AS runtime

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_ENV=prod \
    ML_IMPL=real \
    PORT=8000

# LightGBM needs the OpenMP runtime, which the slim image does not have
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --create-home --uid 10001 app
WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
# Demo database and model artifacts, when they exist (built by scripts, see README)
COPY --chown=app:app data ./data

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os,sys,urllib.request; sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/api/health', timeout=4).status == 200 else 1)"

# Hosting platforms (Railway, Render) choose the port through $PORT.
# Render Free (default):   WORKERS=1 — single worker, 0.1 vCPU shared
# Render Starter ($7):     WORKERS=1 — 0.5 vCPU, semaphore handles concurrency
# Render Standard ($25):   WORKERS=2 — 1 vCPU dedicated
# Scale further:           horizontal via Render's "instances" slider (no code change)
# Behind a proxy (Render, Caddy) the client IP is in X-Forwarded-For. Uvicorn only trusts it
# from FORWARDED_ALLOW_IPS; without it every user shares the proxy IP and one rate limit.
CMD ["sh", "-c", "exec uvicorn alune.main:app --host 0.0.0.0 --port ${PORT} --workers ${WORKERS:-1} --proxy-headers --forwarded-allow-ips \"${FORWARDED_ALLOW_IPS:-127.0.0.1}\""]

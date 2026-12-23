# API image (Linux). Build from the repository root: docker build -f backend/Dockerfile .
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CAE_ENV=production \
    CAE_LOG_FORMAT=json

WORKDIR /srv/backend

# git copies repositories in the worker (ADR-0017). The API serves from the same image.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Dependencies first, so this layer is cached until the lock file changes.
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt

COPY backend/gunicorn.conf.py ./gunicorn.conf.py
COPY backend/app ./app
# For `docker compose run api python -m alembic upgrade head`; never run automatically.
COPY backend/alembic.ini ./
COPY backend/migrations ./migrations

# Run as an unprivileged user.
RUN useradd --system --no-create-home --shell /usr/sbin/nologin cae
USER cae

# 8000 locally; a host such as Render supplies its own PORT, which gunicorn.conf.py binds.
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request as u; u.urlopen('http://127.0.0.1:%s/api/v1/health' % os.environ.get('PORT', '8000'), timeout=2)"]

CMD ["gunicorn", "--config", "gunicorn.conf.py", "app.wsgi:app"]

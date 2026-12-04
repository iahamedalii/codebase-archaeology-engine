# API image (Linux). Build from the repository root: docker build -f backend/Dockerfile .
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CAE_ENV=production \
    CAE_LOG_FORMAT=json

WORKDIR /srv/backend

# Dependencies first, so this layer is cached until the lock file changes.
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt

COPY backend/app ./app

# Run as an unprivileged user.
RUN useradd --system --no-create-home --shell /usr/sbin/nologin cae
USER cae

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=2)"]

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-", "app.wsgi:app"]

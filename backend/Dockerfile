FROM python:3.11-slim-bookworm

WORKDIR /app

# System dependencies:
#   libmagic1                     — python-magic (resume MIME detection)
#   libcairo2/libpango/...        — WeasyPrint (PDF export)
#   shared-mime-info              — WeasyPrint MIME lookup
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libmagic1 \
        libcairo2 \
        libpango-1.0-0 \
        libpangocairo-1.0-0 \
        libgdk-pixbuf2.0-0 \
        libffi-dev \
        shared-mime-info \
    && rm -rf /var/lib/apt/lists/*

# Pinned dev lockfile (regenerate: see backend/requirements-dev.lock header)
COPY requirements-dev.lock .
RUN pip install --no-cache-dir -r requirements-dev.lock

COPY . .

CMD ["python", "-m", "app.bootstrap", "--", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

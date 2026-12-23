# One image for the API (uvicorn) and the worker (celery): same code, same contracts.
# Build context = repository root (see docker-compose.yml).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

# WeasyPrint (PDF) needs Pango/HarfBuzz; fonts for accents and Arabic
RUN apt-get update && apt-get install -y --no-install-recommends \
        libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core fonts-noto-core curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY contracts/ /app/contracts/
COPY data-engine/ /app/data-engine/
COPY llm/ /app/llm/
COPY agents/ /app/agents/
COPY backend/ /app/backend/
RUN pip install --upgrade pip && pip install -e /app/contracts -e "/app/data-engine[test]" -e /app/llm -e /app/agents -e "/app/backend[test]" \
    && playwright install --with-deps chromium

WORKDIR /app/backend
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

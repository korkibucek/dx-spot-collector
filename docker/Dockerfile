FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN adduser --disabled-password --gecos "" appuser

COPY pyproject.toml README.md ./
COPY spotcollector ./spotcollector

RUN pip install --no-cache-dir .

COPY config ./config

USER appuser

CMD ["python", "-m", "spotcollector.search_service"]


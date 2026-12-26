# python 3.12-slim-bookworm; update the digest deliberately
FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --root-user-action=ignore -r requirements.txt

# run by the PR checks; not part of the final image
FROM base AS test
RUN pip install -q --no-cache-dir --root-user-action=ignore ruff==0.16.5 pip-audit
COPY . .
RUN ruff check app tests && ruff format --check app tests && pytest tests/ -q && pip-audit -r requirements.txt

FROM base
COPY app ./app
RUN useradd --create-home --uid 10001 appuser
USER appuser
EXPOSE 8080
# the timeout keeps an open event stream from holding up a deploy
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers", "--timeout-graceful-shutdown", "5"]

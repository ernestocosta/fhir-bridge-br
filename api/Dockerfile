# Contexto de build: raiz do repositório
#   runtime: docker build -f api/Dockerfile --target runtime .
#   testes:  docker build -f api/Dockerfile --target test .

FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN useradd --create-home --uid 10001 app

FROM base AS build
WORKDIR /build
COPY api/pyproject.toml api/pyproject.toml
COPY api/app api/app
RUN pip wheel --wheel-dir /wheels ./api

# Testes: unitários + integração contra o Postgres do compose (TEST_DATABASE_URL)
FROM base AS test
WORKDIR /src
COPY seed seed
COPY db db
COPY api api
RUN pip install "./api[dev]" ./seed && chown -R app:app /src
USER app
WORKDIR /src/api
CMD ["pytest", "-q", "--cov=app", "--cov-report=term-missing"]

FROM base AS runtime
COPY --from=build /wheels /wheels
RUN pip install /wheels/* && rm -rf /wheels
WORKDIR /app
USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
  CMD python -c "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status == 200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-access-log"]

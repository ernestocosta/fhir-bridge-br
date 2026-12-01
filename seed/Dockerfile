# Contexto de build: raiz do repositório (precisa de db/ para as migrations)
# docker build -f seed/Dockerfile .

FROM python:3.12-slim AS build
WORKDIR /build
COPY seed/pyproject.toml seed/pyproject.toml
COPY seed/synthgen seed/synthgen
RUN pip wheel --no-cache-dir --wheel-dir /wheels ./seed

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 app
COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels
WORKDIR /app
COPY db/ db/
COPY seed/entrypoint.sh /app/entrypoint.sh
# remove CRLF caso o repositório tenha sido clonado no Windows com autocrlf
RUN sed -i 's/\r$//' /app/entrypoint.sh && chmod 755 /app/entrypoint.sh
USER app
ENTRYPOINT ["/app/entrypoint.sh"]

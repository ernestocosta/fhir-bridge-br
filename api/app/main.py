"""Aplicação FastAPI: FHIR R4 somente leitura + endpoint de mapeamento da demo."""

from __future__ import annotations

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response

from app import __version__
from app.config import Settings, get_settings
from app.fhir.outcome import FhirError, outcome_response
from app.observability import HeadAsGetMiddleware, RequestMiddleware, configure_logging
from app.routers import fhir, health, mapping, schema
from app.sources import SourceRepository, build_source

logger = logging.getLogger("fhir_bridge")

_CODIGOS_HTTP = {404: "not-found", 405: "not-supported", 400: "invalid", 401: "login", 403: "forbidden"}


def create_app(settings: Settings | None = None, source: SourceRepository | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.source = source or build_source(settings)
        logger.info("startup", extra={"extra_fields": {"source": settings.source_kind, "version": __version__}})
        try:
            yield
        finally:
            await app.state.source.close()

    app = FastAPI(
        title="fhir-bridge-br",
        version=__version__,
        summary="Gateway HL7 FHIR R4 (somente leitura) sobre um ERP hospitalar sintético",
        description="Dados 100% sintéticos. Projeto educacional, sem vínculo com o Ministério da Saúde.",
        lifespan=lifespan,
    )
    app.state.settings = settings

    app.add_middleware(
        RequestMiddleware,
        rate_limit_per_minute=settings.rate_limit_per_minute,
        cdn_cache_seconds=settings.cdn_cache_seconds,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_list,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    app.add_middleware(HeadAsGetMiddleware)

    @app.exception_handler(FhirError)
    async def _fhir_error(_: Request, exc: FhirError) -> Response:
        return outcome_response(exc.status_code, exc.code, exc.diagnostics, exc.expression)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> Response:
        return outcome_response(400, "invalid", f"requisição inválida: {exc.errors()}")

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> Response:
        return outcome_response(exc.status_code, _CODIGOS_HTTP.get(exc.status_code, "processing"), str(exc.detail))

    @app.exception_handler(Exception)
    async def _inesperado(request: Request, exc: Exception) -> Response:
        logger.exception("erro inesperado", extra={"extra_fields": {"path": request.url.path}})
        return outcome_response(500, "exception", "erro interno no servidor")

    app.include_router(health.router)
    app.include_router(mapping.router)
    # fora do computador de quem desenvolve a rota nem é criada; VERCEL é definida pela própria plataforma
    if settings.schema_view and not os.environ.get("VERCEL"):
        app.include_router(schema.router)
    app.include_router(fhir.router)
    return app


app = create_app()

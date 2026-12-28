"""URL de provedores gerenciados e cache da CDN."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.observability import RequestMiddleware


@pytest.mark.parametrize(
    ("entrada", "saida"),
    [
        ("postgres://u:p@h/db", "postgresql+asyncpg://u:p@h/db"),
        (
            "postgresql://u:p%40x@h/db?sslmode=require&channel_binding=require",
            "postgresql+asyncpg://u:p%40x@h/db?ssl=require",
        ),
        ("postgresql+asyncpg://u:p@h/db", "postgresql+asyncpg://u:p@h/db"),
    ],
)
def test_database_url_vira_asyncpg(entrada, saida) -> None:
    assert Settings(database_url=entrada).database_url == saida


@pytest.mark.parametrize(("segundos", "esperado"), [(60, "public, max-age=60"), (0, None)])
async def test_cdn_guarda_so_respostas_boas_da_api(segundos, esperado) -> None:
    app = FastAPI()
    app.add_middleware(RequestMiddleware, cdn_cache_seconds=segundos)

    @app.get("/fhir/x")
    @app.get("/health")
    async def ok() -> dict[str, bool]:
        return {"ok": True}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        assert (await c.get("/fhir/x")).headers.get("cdn-cache-control") == esperado
        assert "cdn-cache-control" not in (await c.get("/fhir/nada")).headers
        assert "cdn-cache-control" not in (await c.get("/health")).headers
